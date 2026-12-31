"""1/5 스케일카 제어 노드.

/control/cmd (ackermann_msgs/AckermannDriveStamped: speed [m/s], steering_angle [rad, 왼쪽 +]) 를 받아
ESC·서보 펄스로 바꿔 아두이노(firmware/arduino/scale5_controller)에 send_rate_hz 로 보낸다.

안전:
- 명령이 cmd_timeout_sec 넘게 안 오면 구동을 중립(정지)으로 보낸다. 조향은 마지막 값을 유지한다.
- 노드가 죽으면 보드가 300 ms 뒤 스스로 중립으로 세운다 (보드 워치독).
- use_sim_time 인데 /clock 이 없거나, 멈췄거나, 한 걸음씩·아주 느리게 가면 중립을 보낸다 (sim_clock_stopped).
  --clock 없이 녹화를 재생하면 녹화된 명령이 나와도 구동하지 않는다. 시각이 제대로 가면 0 부터 가속한다.
- 보드가 명령대로 움직이는 중임이 확인되지 않으면 (미연결, 워치독 = 1, 상태 줄 끊김) 중립을 보내고, 풀리면 0 부터 가속한다.
- 실행 중 파라미터 변경은 검증해서 적용하거나 이유와 함께 거부한다. 안전 한계는 시작 값보다 늘릴 수 없다.
- 종료(Ctrl+C, SIGTERM, 터미널 닫힘 SIGHUP) 때는 중립을 보내고 끝낸다. 종료 중에 다시 받은 신호는 무시한다.
- 런치로 띄운 경우(launch_pid), 런치 프로세스가 사라지면 중립을 보내고 끝낸다. `ros2 run` 등으로 따로 띄우면 보지 않는다.
- 급할 때는 이 노드가 아니라 차량의 비상정지(전원 차단)를 쓴다.

시리얼 시각과 타이머는 bag 재생·벽시계 변경과 무관하게 실제 시간(monotonic)으로 잰다.
"""

from __future__ import annotations

import math
import os
import signal
import termios
import threading
import time
from dataclasses import asdict

import rclpy
import serial
from ackermann_msgs.msg import AckermannDriveStamped
from mad_interfaces.msg import NodeStatus
from rcl_interfaces.msg import SetParametersResult
from rclpy.clock import Clock, ClockType
from rclpy.node import Node

from control_driver.ports import candidate_ports
from control_driver.protocol import (
    HELLO_REQUEST,
    PROTOCOL_VERSION,
    BoardStatus,
    encode_command,
    parse_hello,
    parse_status,
)
from control_driver.vehicle_model import DEFAULTS, ScaleModel

BOOT_WAIT_S = 2.0  # 포트를 열면 아두이노가 리셋된다. 부팅을 기다린다
HELLO_TIMEOUT_S = 3.0
RETRY_S = 2.0
STATUS_TIMEOUT_S = 0.5  # 상태 줄(50 ms 마다)이 이보다 오래 없으면 보드 상태를 모르는 것으로 본다
# 주행 중 쓰기 제한. 한 줄은 13 바이트라 쓰기가 막히는 것은 버퍼가 가득 찰 때까지 보드가 읽지 않았다는 뜻이다.
# 넘으면 끊고 다시 연결한다 (그 사이 노드가 멈춰 있지 않게)
WRITE_TIMEOUT_S = 1.0
SHUTDOWN_WRITE_TIMEOUT_S = 0.2  # 종료할 때 중립 줄을 기다리는 시간. 못 보내면 보드 워치독이 세운다
_interrupted = threading.Event()  # 종료 신호를 받았는지

# USB 가 빠지면 나는 오류들. termios.error 는 OSError 가 아니고, 다른 스레드가 닫는 중에 읽고 쓰면 TypeError 가 난다
PORT_ERRORS = (serial.SerialException, OSError, termios.error, TypeError)

# 시작할 때만 읽는 파라미터. drive_neutral_us 는 보드 워치독의 중립과 짝이고, 바꾸는 순간 정지 펄스가 바뀐다
RESTART_PARAMS = {"port", "baud", "cmd_topic", "send_rate_hz", "drive_neutral_us", "launch_pid"}
# /clock 이 실제 시간의 이 비율보다 느리면 멈춘 것으로 본다
MIN_SIM_RATE = 0.25
# 안전 한계. 실행 중에는 시작 값 이하로만 바꾸고, 주행 중에는 낮추기만 한다
LIMIT_PARAMS = {
    "cmd_timeout_sec",
    "max_speed_mps",
    "max_accel_mps2",
    "drive_forward_max_us",
    "drive_reverse_max_us",
    "allow_reverse",
}


class SerialLink:
    """보드 탐색·연결 확인·재연결을 맡는 백그라운드 스레드. 보드가 없어도 노드는 뜬다."""

    def __init__(self, port: str, baud: int, logger) -> None:
        self.port_param, self.baud, self.log = port, baud, logger
        self.ser: serial.Serial | None = None
        self.port = ""
        self.status: BoardStatus | None = None
        self.status_time = 0.0
        self.lock = threading.Lock()
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    @property
    def connected(self) -> bool:
        return self.ser is not None

    def fresh_status(self, now: float) -> BoardStatus | None:
        """지금 연결에서 최근에 받은 보드 상태. 미연결이거나 상태 줄이 끊겼으면 None."""
        status = self.status
        if not self.connected or status is None or now - self.status_time > STATUS_TIMEOUT_S:
            return None
        return status

    def _ports(self) -> list[str]:
        return candidate_ports() if self.port_param == "auto" else [self.port_param]

    def _try_open(self, port: str) -> serial.Serial | None:
        """포트를 열고 우리 보드인지 확인한다. 아니거나 도중에 USB 가 빠지면 닫고 None."""
        ser = None
        try:
            ser = serial.Serial(port, self.baud, timeout=0.1, write_timeout=WRITE_TIMEOUT_S, exclusive=True)
            if self._handshake(ser, port):
                return ser
        except PORT_ERRORS as e:
            if ser is None:
                self.log.debug(f"{port} 열기 실패: {e}")
            else:
                self.log.warning(f"{port} 연결 확인 중 끊김, 다시 시도합니다: {e}")
        if ser is not None:
            self._close(ser)
        return None

    def _handshake(self, ser: serial.Serial, port: str) -> bool:
        time.sleep(BOOT_WAIT_S)
        ser.reset_input_buffer()
        ser.write(HELLO_REQUEST.encode())
        end = time.monotonic() + HELLO_TIMEOUT_S
        while time.monotonic() < end and not self.stop.is_set():
            version = parse_hello(ser.readline().decode("ascii", errors="replace"))
            if version is None:
                continue
            if version != PROTOCOL_VERSION:
                self.log.error(f"{port}: 보드 규약 v{version}, 노드는 v{PROTOCOL_VERSION}. 스케치를 다시 올리세요")
            return version == PROTOCOL_VERSION
        return False

    @staticmethod
    def _close(ser: serial.Serial) -> None:
        try:
            ser.close()
        except PORT_ERRORS:
            pass

    def _connect(self) -> bool:
        try:
            ports = [p for p in self._ports() if os.path.exists(p)]
        except OSError as e:  # 포트를 찾는 중 USB 가 빠지면 sysfs 읽기가 실패한다
            self.log.debug(f"포트 찾기 실패: {e}")
            return False
        for port in ports:
            ser = self._try_open(port)
            if ser is not None:
                with self.lock:
                    self.status = None  # 이전 연결의 상태로 판단하지 않는다
                    self.ser, self.port = ser, port
                self.log.info(f"보드 연결: {port}")
                return True
        return False

    def _run(self) -> None:
        while not self.stop.is_set():
            ser = self.ser  # 한 번만 읽는다: 쓰기 쪽 _drop() 이 언제든 None 으로 바꿀 수 있다
            if ser is None:
                if not self._connect():
                    self.stop.wait(RETRY_S)
                continue
            try:
                line = ser.readline().decode("ascii", errors="replace")
            except PORT_ERRORS as e:
                self._drop(f"읽기 오류: {e}")
                continue
            status = parse_status(line)
            if status is not None:
                self.status_time = time.monotonic()  # 상태보다 먼저: 새 상태를 옛 시각으로 판단하지 않게
                self.status = status

    def _drop(self, why: str) -> None:
        with self.lock:
            if self.ser is not None:
                self.log.warning(f"보드 연결 끊김 ({self.port}): {why}")
                self._close(self.ser)
            self.ser = None

    def write(self, line: str, timeout: float | None = None) -> None:
        with self.lock:
            ser = self.ser
        if ser is None:
            return
        try:
            if timeout is not None:
                ser.write_timeout = timeout
            ser.write(line.encode("ascii"))
        except PORT_ERRORS as e:
            self._discard_output(ser)
            self._drop(f"쓰기 오류: {e}")

    @staticmethod
    def _discard_output(ser: serial.Serial) -> None:
        """못 나간 데이터를 버린다 (남아 있으면 닫을 때 오래 기다릴 수 있다)."""
        try:
            ser.reset_output_buffer()
        except PORT_ERRORS:
            pass

    def close(self) -> None:
        self.stop.set()
        self.thread.join(timeout=HELLO_TIMEOUT_S + BOOT_WAIT_S + 1.0)
        self._drop("종료")


def check_positive(name: str, value: float) -> None:
    if not (math.isfinite(value) and value > 0):
        raise ValueError(f"{name} 는 0 보다 큰 유한한 값이어야 합니다 (받은 값 {value})")


class LaunchGone(Exception):
    """노드를 띄운 런치 프로세스가 사라졌다."""


def process_start_time(pid: int) -> str | None:
    """살아 있는 프로세스의 시작 시각(/proc). 없거나 좀비면 None. 시작 시각까지 봐서 번호가 다시 쓰인 것과 구분한다."""
    try:
        with open(f"/proc/{pid}/stat", encoding="ascii", errors="replace") as f:
            fields = f.read().rsplit(")", 1)[1].split()
    except OSError:
        return None
    return None if fields[0] in ("Z", "X") else fields[19]


def _ignore_signals() -> None:
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    signal.signal(signal.SIGHUP, signal.SIG_IGN)


def _interrupt_once(signum, frame) -> None:
    """첫 종료 신호는 KeyboardInterrupt, 그 뒤의 것은 무시한다 (종료하며 중립을 보내는 동안 끊기지 않게)."""
    _ignore_signals()
    _interrupted.set()
    raise KeyboardInterrupt


class ControlNode(Node):
    def __init__(self) -> None:
        super().__init__("control_node")
        port = self.declare_parameter("port", "auto").value  # auto 또는 /dev/ttyACM0 등
        baud = int(self.declare_parameter("baud", 115200).value)
        cmd_topic = self.declare_parameter("cmd_topic", "/control/cmd").value
        self.cmd_timeout = float(self.declare_parameter("cmd_timeout_sec", 0.3).value)
        rate = float(self.declare_parameter("send_rate_hz", 50.0).value)
        check_positive("cmd_timeout_sec", self.cmd_timeout)
        check_positive("send_rate_hz", rate)
        # 런치 파일이 넘긴다 (0 = 보지 않음). 부모 번호(getppid)가 아니라 그 프로세스를 봐야 launch-prefix 로 감싸도 맞다
        self.launch_pid = int(self.declare_parameter("launch_pid", 0).value)
        self.launch_start = process_start_time(self.launch_pid) if self.launch_pid else None
        self.model = ScaleModel.from_dict({k: self.declare_parameter(k, v).value for k, v in DEFAULTS.items()})
        start = {**asdict(self.model), "cmd_timeout_sec": self.cmd_timeout}
        self.limits = {name: start[name] for name in LIMIT_PARAMS}  # 실행 중 변경의 상한 = 시작 값

        self.cmd_speed, self.cmd_steer, self.cmd_time = 0.0, 0.0, None
        self.speed_out, self.last_tick = 0.0, time.monotonic()
        self.sim_ns, self.sim_moved = None, 0.0  # 마지막으로 본 sim 시각, 그 값이 바뀐 monotonic 시각
        self.sim_window, self.sim_running = (0.0, 0), False  # 빠르기를 재는 구간의 시작 (monotonic, sim), 직전 구간의 판정
        self.link = SerialLink(port, baud, self.get_logger())

        self.add_on_set_parameters_callback(self.on_set_parameters)
        self.create_subscription(AckermannDriveStamped, cmd_topic, self.on_cmd, 10)
        self.status_pub = self.create_publisher(NodeStatus, "/system/status", 10)
        # 타이머의 기본 ROS 시계는 벽시계(또는 /clock)라, 뒤로 가거나 멈추면 그동안 보내지 않는다
        steady = Clock(clock_type=ClockType.STEADY_TIME)
        self.create_timer(1.0 / rate, self.on_send, clock=steady)
        self.create_timer(1.0, self.publish_status, clock=steady)
        self.get_logger().info(f"명령 {cmd_topic} → 보드 (port={port}, {rate:g}Hz, 끊김 {self.cmd_timeout}s)")

    def on_set_parameters(self, params) -> SetParametersResult:
        """ros2 param set. 모두 받아들일 수 있을 때만 한 번에 적용하고, 아니면 아무것도 바꾸지 않는다."""
        current = {**asdict(self.model), "cmd_timeout_sec": self.cmd_timeout}
        changes = {p.name: p.value for p in params if p.name in current or p.name in RESTART_PARAMS}
        try:
            for name, value in changes.items():
                self.check_change(name, value, current.get(name))
            values = {**current, **changes}
            cmd_timeout = values.pop("cmd_timeout_sec")
            model = ScaleModel.from_dict(values)
        except ValueError as e:
            self.get_logger().warning(f"파라미터 변경 거부: {e}")
            return SetParametersResult(successful=False, reason=str(e))
        self.model, self.cmd_timeout = model, cmd_timeout
        if changes:
            self.get_logger().info(f"파라미터 적용: {changes}")
        return SetParametersResult(successful=True)

    def check_change(self, name: str, value, current) -> None:
        """실행 중에 바꿔도 되는 값인지. 안 되면 ValueError."""
        if name in RESTART_PARAMS:
            raise ValueError(f"{name} 은(는) 실행 중에 바꿀 수 없습니다. 설정 파일을 고치고 노드를 다시 시작하세요")
        if type(value) is not type(current):
            raise ValueError(f"{name} 의 타입은 {type(current).__name__} 여야 합니다")
        if name == "cmd_timeout_sec":
            check_positive(name, value)
        if name in LIMIT_PARAMS and value > self.limits[name]:
            raise ValueError(f"{name} 은(는) 시작 값 {self.limits[name]} 보다 늘릴 수 없습니다. 설정 파일을 고치고 다시 시작하세요")
        lowering = name in LIMIT_PARAMS and value <= current
        if self.speed_out != 0.0 and not lowering:
            raise ValueError(f"{name}: 주행 중에는 안전 한계를 낮추는 변경만 됩니다. 멈춘 뒤 바꾸세요")

    def on_cmd(self, msg: AckermannDriveStamped) -> None:
        self.cmd_speed = float(msg.drive.speed)
        self.cmd_steer = float(msg.drive.steering_angle)
        self.cmd_time = time.monotonic()

    def cmd_fresh(self, now: float) -> bool:
        return self.cmd_time is not None and now - self.cmd_time <= self.cmd_timeout

    def sim_clock_stopped(self, now: float) -> bool:
        """use_sim_time 인데 /clock 이 제대로 가고 있지 않은지. 벽시계를 쓸 때는 늘 False (벽시계가 튀어도 상관없다).

        cmd_timeout_sec 동안 끊김 없이 MIN_SIM_RATE 이상으로 나아간 것을 본 뒤에만 가는 것으로 본다.
        시각이 바뀐 것만 보면 한 걸음씩 넘기거나 /clock 이 뜸할 때 그때마다 잠깐 구동한다.
        """
        clock = self.get_clock()
        if not clock.ros_time_is_active:
            self.sim_ns, self.sim_running = None, False
            return False
        ns = clock.now().nanoseconds
        if ns != self.sim_ns:
            # 처음 보았거나, 멈췄다가 바뀌었거나, 뒤로 갔으면 (녹화 되풀이) 새로 잰다
            if not self.sim_ns or ns < self.sim_ns or now - self.sim_moved > self.cmd_timeout:
                self.sim_window, self.sim_running = (now, ns), False
            self.sim_ns, self.sim_moved = ns, now
        if ns == 0 or now - self.sim_moved > self.cmd_timeout:
            self.sim_running = False
            return True
        start, start_ns = self.sim_window
        if now - start >= self.cmd_timeout:
            self.sim_running = ns - start_ns >= MIN_SIM_RATE * (now - start) * 1e9
            self.sim_window = (now, ns)
        return not self.sim_running

    def on_send(self) -> None:
        if self.launch_pid and (self.launch_start is None or process_start_time(self.launch_pid) != self.launch_start):
            raise LaunchGone  # main() 의 종료 처리가 중립을 보낸다
        now = time.monotonic()
        dt, self.last_tick = now - self.last_tick, now
        board = self.link.fresh_status(now)
        if self.sim_clock_stopped(now) or board is None or board.watchdog:
            # 바퀴가 서 있는데 speed_out 만 올라가면 풀리는 순간 급가속한다.
            # 중립 줄은 계속 보낸다 (보드는 C 줄을 받아야 워치독을 푼다)
            self.speed_out = 0.0
        else:
            target = self.model.limit_speed(self.cmd_speed) if self.cmd_fresh(now) else 0.0
            self.speed_out = self.model.ramp(self.speed_out, target, dt)
        line = encode_command(self.model.drive_us(self.speed_out), self.model.steer_us(self.cmd_steer))
        self.link.write(line)

    def publish_status(self) -> None:
        now = time.monotonic()
        msg = NodeStatus()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.team = "control"
        msg.node_name = self.get_name()
        st = self.link.fresh_status(now)
        if not self.link.connected:
            msg.level, msg.message = NodeStatus.ERROR, "보드 미연결 (USB·스케치 확인)"
        elif st is None:
            msg.level, msg.message = NodeStatus.WARN, f"보드 상태 줄 없음 → 정지 중 ({self.link.port})"
        elif self.sim_clock_stopped(now):
            msg.level, msg.message = NodeStatus.WARN, "/clock 없음·멈춤·너무 느림 (use_sim_time) → 정지 중"
        elif not self.cmd_fresh(now):
            msg.level, msg.message = NodeStatus.WARN, "명령 없음 → 정지 중"
        elif st.watchdog:
            msg.level, msg.message = NodeStatus.WARN, "보드 워치독 동작 (명령이 보드에 닿지 않음)"
        else:
            msg.level = NodeStatus.OK
            msg.message = f"{self.speed_out:.2f} m/s, 구동 {st.drive_us}µs 조향 {st.steer_us}µs"
        self.status_pub.publish(msg)

    def shutdown(self) -> None:
        """끝나기 전에 중립 줄을 직접 보낸다 (보드 워치독을 기다리지 않고 바로 선다)."""
        line = encode_command(round(self.model.drive_neutral_us), self.model.steer_us(self.cmd_steer))
        self.link.write(line, timeout=SHUTDOWN_WRITE_TIMEOUT_S)
        self.link.close()


def main() -> None:
    # rclpy.init 보다 먼저: rclpy 가 이 처리기를 이어서 부른다. 무시하도록 띄운 신호는 그대로 둔다
    if signal.getsignal(signal.SIGINT) is signal.default_int_handler:
        signal.signal(signal.SIGINT, _interrupt_once)
    for signum in (signal.SIGTERM, signal.SIGHUP):  # nohup 은 SIGHUP 을 무시한 채로 띄우므로 계속 산다
        if signal.getsignal(signum) is signal.SIG_DFL:
            signal.signal(signum, _interrupt_once)
    rclpy.init()
    node = ControlNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    except LaunchGone:
        node.get_logger().error("런치 프로세스가 사라져 정지하고 끝냅니다")
    except RuntimeError:
        # rclpy 가 메시지를 꺼내는 중에 신호를 받으면 KeyboardInterrupt 대신 RuntimeError 가 올라온다
        if not _interrupted.is_set():
            raise
    finally:
        _ignore_signals()  # ros2 launch 는 신호를 한 번 더 보낼 수 있다
        node.shutdown()
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    main()
