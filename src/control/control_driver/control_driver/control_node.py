"""1/5 스케일카 제어 노드.

/control/cmd (ackermann_msgs/AckermannDriveStamped: speed [m/s], steering_angle [rad, 왼쪽 +]) 를 받아
ESC·서보 펄스로 바꿔 아두이노(firmware/arduino/scale5_controller)에 send_rate_hz 로 보낸다.

안전:
- 명령이 cmd_timeout_sec 넘게 안 오면 구동을 중립(정지)으로 보낸다. 조향은 마지막 값을 유지한다.
- 노드가 죽으면 보드가 300 ms 뒤 스스로 중립으로 세운다 (보드 워치독).
- 급할 때는 이 노드가 아니라 차량의 비상정지(전원 차단)를 쓴다.

시리얼 시각은 bag 재생과 무관하게 실제 시간(time.monotonic)으로 잰다.
"""

from __future__ import annotations

import os
import threading
import time

import rclpy
import serial
from ackermann_msgs.msg import AckermannDriveStamped
from mad_interfaces.msg import NodeStatus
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

    def _ports(self) -> list[str]:
        return candidate_ports() if self.port_param == "auto" else [self.port_param]

    def _try_open(self, port: str) -> serial.Serial | None:
        try:
            ser = serial.Serial(port, self.baud, timeout=0.1, exclusive=True)
        except (serial.SerialException, OSError) as e:
            self.log.debug(f"{port} 열기 실패: {e}")
            return None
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
                break
            return ser
        ser.close()
        return None

    def _run(self) -> None:
        while not self.stop.is_set():
            if self.ser is None:
                for port in self._ports():
                    if not os.path.exists(port):
                        continue
                    ser = self._try_open(port)
                    if ser is not None:
                        with self.lock:
                            self.ser, self.port = ser, port
                        self.log.info(f"보드 연결: {port}")
                        break
                else:
                    self.stop.wait(RETRY_S)
                continue
            ser = self.ser
            try:
                line = ser.readline().decode("ascii", errors="replace")
            except (serial.SerialException, OSError, TypeError) as e:  # 닫히는 중 읽으면 TypeError
                self._drop(f"읽기 오류: {e}")
                continue
            status = parse_status(line)
            if status is not None:
                self.status, self.status_time = status, time.monotonic()

    def _drop(self, why: str) -> None:
        with self.lock:
            if self.ser is not None:
                self.log.warning(f"보드 연결 끊김 ({self.port}): {why}")
                try:
                    self.ser.close()
                except (serial.SerialException, OSError):
                    pass
            self.ser = None

    def write(self, line: str) -> None:
        with self.lock:
            ser = self.ser
        if ser is None:
            return
        try:
            ser.write(line.encode("ascii"))
        except (serial.SerialException, OSError) as e:
            self._drop(f"쓰기 오류: {e}")

    def close(self) -> None:
        self.stop.set()
        self.thread.join(timeout=HELLO_TIMEOUT_S + BOOT_WAIT_S + 1.0)
        self._drop("종료")


class ControlNode(Node):
    def __init__(self) -> None:
        super().__init__("control_node")
        port = self.declare_parameter("port", "auto").value  # auto 또는 /dev/ttyACM0 등
        baud = int(self.declare_parameter("baud", 115200).value)
        cmd_topic = self.declare_parameter("cmd_topic", "/control/cmd").value
        self.cmd_timeout = float(self.declare_parameter("cmd_timeout_sec", 0.3).value)
        rate = float(self.declare_parameter("send_rate_hz", 50.0).value)
        if rate <= 0:
            raise ValueError(f"send_rate_hz 는 0 보다 커야 합니다 (현재 {rate})")
        self.model = ScaleModel.from_dict({k: self.declare_parameter(k, v).value for k, v in DEFAULTS.items()})

        self.cmd_speed, self.cmd_steer, self.cmd_time = 0.0, 0.0, None
        self.speed_out, self.last_tick = 0.0, time.monotonic()
        self.link = SerialLink(port, baud, self.get_logger())

        self.create_subscription(AckermannDriveStamped, cmd_topic, self.on_cmd, 10)
        self.status_pub = self.create_publisher(NodeStatus, "/system/status", 10)
        self.create_timer(1.0 / rate, self.on_send)
        self.create_timer(1.0, self.publish_status)
        self.get_logger().info(f"명령 {cmd_topic} → 보드 (port={port}, {rate:g}Hz, 끊김 {self.cmd_timeout}s)")

    def on_cmd(self, msg: AckermannDriveStamped) -> None:
        self.cmd_speed = float(msg.drive.speed)
        self.cmd_steer = float(msg.drive.steering_angle)
        self.cmd_time = time.monotonic()

    def cmd_fresh(self, now: float) -> bool:
        return self.cmd_time is not None and now - self.cmd_time <= self.cmd_timeout

    def on_send(self) -> None:
        now = time.monotonic()
        dt, self.last_tick = now - self.last_tick, now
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
        st = self.link.status
        if not self.link.connected:
            msg.level, msg.message = NodeStatus.ERROR, "보드 미연결 (USB·스케치 확인)"
        elif st is None or now - self.link.status_time > 0.5:
            msg.level, msg.message = NodeStatus.WARN, f"보드 상태 줄 없음 ({self.link.port})"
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
        self.link.write(encode_command(round(self.model.drive_neutral_us), self.model.steer_us(self.cmd_steer)))
        self.link.close()


def main() -> None:
    rclpy.init()
    node = ControlNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.shutdown()
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    main()
