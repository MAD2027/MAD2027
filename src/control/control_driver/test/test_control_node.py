"""control_node 를 실제로 띄우고 가짜 보드(pty)에 연결해 안전 동작을 확인한다 (ROS2 환경에서만)."""

import os
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

pytest.importorskip("rclpy", reason="ROS2 환경(컨테이너/CI)에서만 실행")

import rclpy  # noqa: E402
from ackermann_msgs.msg import AckermannDriveStamped  # noqa: E402
from control_driver import control_node  # noqa: E402
from fake_board import NEUTRAL_US, FakeBoard  # noqa: E402
from mad_interfaces.msg import NodeStatus  # noqa: E402
from rcl_interfaces.msg import Parameter as ParameterMsg  # noqa: E402
from rcl_interfaces.srv import GetParameters, SetParameters  # noqa: E402
from rclpy.clock import Clock, ClockType  # noqa: E402
from rclpy.context import Context  # noqa: E402
from rclpy.executors import SingleThreadedExecutor  # noqa: E402
from rclpy.parameter import Parameter  # noqa: E402
from rosgraph_msgs.msg import Clock as Clock_  # noqa: E402
from ros_domain import claim_domain  # noqa: E402

PKG = Path(__file__).resolve().parent.parent
FULL_US = 1710  # config/scale5.yaml 에서 3 m/s


def wait_until(cond, timeout: float) -> bool:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(0.01)
    return False


def stop_reading(board: FakeBoard) -> None:
    board._stop.set()
    board._thread.join()


def resume_reading(board: FakeBoard) -> None:
    """밀린 데이터(잘린 줄 포함)는 버리고 다시 읽는다."""
    try:
        while os.read(board.master, 4096):
            pass
    except BlockingIOError:
        pass
    board._stop.clear()
    board._thread = threading.Thread(target=board._run, daemon=True)
    board._thread.start()


class Rig:
    """control_node 프로세스 + 가짜 보드 + 50 Hz 명령 발행자."""

    def __init__(self, tmp_path: Path, params: tuple[str, ...] = (), code: str = "", launch: bool = False) -> None:
        self.port = str(tmp_path / "port")
        self.log_path = tmp_path / "node.log"
        self.board: FakeBoard | None = None
        self.speed: float | None = None  # None 이면 명령을 보내지 않는다
        self.publish_period = 0.0  # 0 이면 타이머(20 ms)마다 보낸다
        self.last_publish = 0.0
        domain_id, self.domain_lock = claim_domain()
        os.environ["ROS_LOCALHOST_ONLY"] = "1"  # 노드와 이 프로세스가 같아야 서로 찾는다
        env = dict(os.environ, ROS_DOMAIN_ID=str(domain_id), PYTHONUNBUFFERED="1")
        args = ["--ros-args", "--params-file", str(PKG / "config" / "scale5.yaml"), "-p", f"port:={self.port}"]
        for param in params:
            args += ["-p", param]
        program = ["-c", code] if code else ["-m", "control_driver.control_node"]
        command = [sys.executable, *program, *args]
        if launch:  # 실제 런치 파일로 띄운다 (설치된 패키지를 쓴다)
            command = ["ros2", "launch", str(PKG / "launch" / "control.launch.py"), f"port:={self.port}"]
        with open(self.log_path, "w", encoding="utf-8") as log:
            # 잠금을 노드에도 넘긴다: 시험이 강제 종료돼 노드가 남으면 그 도메인은 계속 잠겨 있다
            self.proc = subprocess.Popen(
                command,
                cwd=PKG,
                env=env,
                stdout=log,
                stderr=log,
                pass_fds=(self.domain_lock.fileno(),),
                start_new_session=launch,  # 남은 자식까지 한 번에 정리할 수 있게
            )
        self.context = Context()
        rclpy.init(context=self.context, domain_id=domain_id)
        self.node = rclpy.create_node("control_test", context=self.context)
        self.pub = self.node.create_publisher(AckermannDriveStamped, "/control/cmd", 10)
        self.set_cli = self.node.create_client(SetParameters, "/control_node/set_parameters")
        self.get_cli = self.node.create_client(GetParameters, "/control_node/get_parameters")
        # 벽시계가 뒤로 가도 명령 발행이 멈추지 않게
        self.node.create_timer(0.02, self._publish, clock=Clock(clock_type=ClockType.STEADY_TIME))
        self.executor = SingleThreadedExecutor(context=self.context)
        self.executor.add_node(self.node)
        self.thread = threading.Thread(target=self.executor.spin, daemon=True)
        self.thread.start()

    def _publish(self) -> None:
        speed = self.speed
        now = time.monotonic()
        if speed is None or now - self.last_publish < self.publish_period:
            return
        self.last_publish = now
        msg = AckermannDriveStamped()
        msg.header.stamp = self.node.get_clock().now().to_msg()
        msg.drive.speed = speed
        self.pub.publish(msg)

    def block_writes(self) -> None:
        """보드가 포트를 열어 둔 채 읽기를 멈추고, 노드의 쓰기가 막혀 서비스에 답하지 못할 때까지 기다린다."""
        stop_reading(self.board)
        assert self.get_cli.wait_for_service(5.0)
        deadline = time.monotonic() + 30.0
        while True:
            future = self.get_cli.call_async(GetParameters.Request(names=["baud"]))
            if not wait_until(future.done, 0.4):
                return
            assert time.monotonic() < deadline, "쓰기가 막히지 않음"

    def plug(self, **kwargs) -> FakeBoard:
        self.board = FakeBoard(self.port, **kwargs)
        return self.board

    def log(self) -> str:
        return self.log_path.read_text(encoding="utf-8")

    def port_opened(self) -> bool:
        """노드 프로세스가 포트를 열었는지 (연결 확인 전 단계를 잡는다)."""
        target, fd_dir = os.path.realpath(self.port), f"/proc/{self.proc.pid}/fd"
        for fd in os.listdir(fd_dir):
            try:
                if os.readlink(f"{fd_dir}/{fd}") == target:
                    return True
            except OSError:
                pass
        return False

    def wait_drive(self, us: int, timeout: float = 10.0) -> None:
        """보드가 받은 마지막 구동 펄스가 us 가 될 때까지 기다린다."""
        ok = wait_until(lambda: self.board.drives()[-1:] and self.board.drives()[-1][1] == us, timeout)
        assert ok, f"구동 {us}µs 가 오지 않음. 마지막 {self.board.drives()[-3:]}\n{self.log()}"

    def _call(self, client, request):
        assert client.wait_for_service(10.0), self.log()
        future = client.call_async(request)
        assert wait_until(future.done, 5.0), self.log()
        return future.result()

    def set_param(self, name: str, value):
        request = SetParameters.Request(parameters=[Parameter(name, value=value).to_parameter_msg()])
        return self._call(self.set_cli, request).results[0]

    def get_param(self, name: str):
        value = self._call(self.get_cli, GetParameters.Request(names=[name])).values[0]
        return Parameter.from_parameter_msg(ParameterMsg(name=name, value=value)).value

    def close(self) -> None:
        if self.proc.poll() is None:
            self.proc.kill()
        self.proc.wait()
        if self.board is not None:
            self.board.unplug()
        self.executor.shutdown()
        self.thread.join(5.0)
        self.node.destroy_node()
        rclpy.shutdown(context=self.context)
        self.domain_lock.close()  # 노드와 이 프로세스의 ROS 를 모두 내린 뒤에 도메인을 내놓는다


@pytest.fixture
def rig(tmp_path):
    r = Rig(tmp_path)
    yield r
    r.close()


@pytest.fixture(scope="module")
def running(tmp_path_factory):
    """3 m/s 로 주행 중인 노드. 거부되는 파라미터 시험들이 함께 쓴다 (상태를 바꾸지 않으므로)."""
    r = Rig(tmp_path_factory.mktemp("running"))
    r.plug()
    r.speed = 3.0
    yield r
    r.close()


def assert_ramps_from_neutral(drives: list[tuple[float, int]]) -> None:
    """첫 줄이 중립이고, 이후 가속 제한(2 m/s², 60 µs per m/s, 불감대 30 µs)을 넘지 않는다."""
    assert drives[0][1] == NEUTRAL_US, f"첫 줄부터 구동: {drives[:3]}"
    start = drives[0][0]
    for t, us in drives:
        limit = NEUTRAL_US + 30 + 60 * (2.0 * (t - start) + 0.3)  # 0.3 m/s 는 수신 시각 오차 여유
        assert us <= limit, f"{t - start:.2f}s 에 {us}µs (허용 {limit:.0f})"


# ── 가속 제한 ──
def test_reconnect_ramps_from_neutral(rig):
    """명령이 이어지는 중 USB 가 다시 붙어도 0 부터 가속하고, 결국 명령 속도에 닿는다."""
    rig.plug()
    rig.speed = 3.0
    rig.wait_drive(FULL_US)
    rig.board.unplug()
    time.sleep(0.5)
    rig.plug()
    rig.wait_drive(FULL_US)
    assert_ramps_from_neutral(rig.board.drives())


def test_watchdog_release_ramps_from_neutral(rig):
    """보드가 워치독·비상정지로 세운 동안 중립을 보내고, 풀리면 0 부터 가속한다."""
    rig.plug()
    rig.speed = 3.0
    rig.wait_drive(FULL_US)
    rig.board.estop = True
    rig.wait_drive(NEUTRAL_US, 1.0)
    time.sleep(0.5)
    released = time.monotonic()
    rig.board.estop = False
    rig.wait_drive(FULL_US)
    assert_ramps_from_neutral(rig.board.drives(released - 0.05))  # 풀리기 직전 중립 줄부터


def test_silent_board_gets_neutral(rig):
    """연결은 됐지만 상태 줄이 멈추면 보드 상태를 모르므로 중립을 보낸다."""
    rig.plug()
    rig.speed = 3.0
    rig.wait_drive(FULL_US)
    rig.board.send_status = False
    rig.wait_drive(NEUTRAL_US, 2.0)


# ── 연결 도중 뽑힘 ──
@pytest.mark.parametrize("stage", ["boot", "hello"])
def test_unplug_while_connecting_recovers(rig, stage):
    """부팅 대기·연결 확인 중 USB 가 빠져도 다시 꽂으면 연결된다."""
    board = rig.plug(answer_hello=False)
    if stage == "boot":
        assert wait_until(rig.port_opened, 10.0), rig.log()
        time.sleep(0.3)
        assert not board.lines, "이미 부팅 대기가 끝남"
    else:
        assert wait_until(lambda: any(line == "?" for _, line in board.lines), 15.0), rig.log()
    board.unplug()
    time.sleep(0.5)
    rig.plug()
    assert wait_until(lambda: rig.board.drives(), 15.0), f"다시 연결되지 않음\n{rig.log()}"
    assert "Traceback" not in rig.log()


def test_unplug_while_scanning_recovers(tmp_path, monkeypatch):
    """port:=auto 로 찾는 중 USB 가 빠져 sysfs 읽기가 실패해도 연결 스레드가 살아 있다."""
    port, calls = str(tmp_path / "port"), []

    def scan():
        calls.append(1)
        if len(calls) == 1:
            raise FileNotFoundError("idVendor")
        return [port]

    monkeypatch.setattr(control_node, "candidate_ports", scan)
    board = FakeBoard(port)
    link = control_node.SerialLink("auto", 115200, rclpy.logging.get_logger("control_test"))
    try:
        assert wait_until(lambda: link.connected, 10.0)
    finally:
        link.close()
        board.unplug()


# ── 실행 중 파라미터 변경 ──
def test_lowering_speed_limit_applies_while_driving(rig):
    rig.plug()
    rig.speed = 3.0
    rig.wait_drive(FULL_US)
    result = rig.set_param("max_speed_mps", 0.5)
    assert result.successful, result.reason
    rig.wait_drive(1560, 1.0)  # 불감대 30 + 0.5 m/s × 60
    result = rig.set_param("max_speed_mps", 3.0)
    assert not result.successful, "주행 중에 상한을 다시 올림"


def test_calibration_applies_when_stopped(rig):
    rig.plug()
    rig.speed = 0.0
    rig.wait_drive(NEUTRAL_US)
    result = rig.set_param("drive_deadband_us", 50.0)
    assert result.successful, result.reason
    assert rig.set_param("max_speed_mps", 0.5).successful
    assert rig.set_param("max_speed_mps", 1.0).successful  # 멈춘 상태에서는 시작 값까지 다시 올릴 수 있다
    rig.speed = 3.0
    rig.wait_drive(1610)  # 불감대 50 + 1.0 m/s × 60


def test_shorter_cmd_timeout_applies(rig):
    rig.plug()
    rig.publish_period = 0.1  # 기본 timeout(0.3 s)보다는 짧고, 바꿀 값보다는 훨씬 길게
    rig.speed = 0.5
    rig.wait_drive(1560)
    since = time.monotonic()
    time.sleep(0.5)
    assert {us for _, us in rig.board.drives(since)} == {1560}, "바꾸기 전에는 명령 사이에서 끊기지 않아야 한다"
    assert rig.set_param("cmd_timeout_sec", 0.02).successful
    rig.wait_drive(NEUTRAL_US, 1.0)  # 다음 명령 전에 끊긴 것으로 본다 (발행·전송 시점과 무관)


@pytest.mark.parametrize(
    "name, value",
    [
        ("max_speed_mps", -5.0),
        ("max_speed_mps", float("nan")),
        ("max_speed_mps", 10.0),  # 시작 값보다 크게
        ("cmd_timeout_sec", 0.0),
        ("cmd_timeout_sec", float("nan")),
        ("cmd_timeout_sec", 3600.0),
        ("allow_reverse", True),
        ("drive_forward_max_us", 400.0),
        ("drive_us_per_mps", 30.0),  # 주행 중 보정값 변경
        ("drive_invert", True),
        ("drive_neutral_us", 1510.0),  # 재시작해야 바뀌는 값
        ("send_rate_hz", 100.0),
        ("port", "/dev/null"),
    ],
)
def test_unsafe_param_is_rejected(running, name, value):
    running.wait_drive(FULL_US)
    before = running.get_param(name)
    since = time.monotonic()
    result = running.set_param(name, value)
    assert not result.successful, f"{name}={value} 를 받아들임"
    assert result.reason
    assert running.get_param(name) == before
    time.sleep(0.1)
    assert {us for _, us in running.board.drives(since)} == {FULL_US}


# ── 유지해야 하는 정지 동작 ──
def test_wall_clock_going_back_does_not_stop_sending(tmp_path, monkeypatch):
    """벽시계가 뒤로 가도 (NTP·GPS 시간 맞추기) 명령 줄과 상태 보고가 끊기지 않는다. 노드의 시계만 옮긴다."""
    lib, skew = tmp_path / "skew_clock.so", tmp_path / "skew"
    source = Path(__file__).with_name("skew_clock.c")
    subprocess.run(["gcc", "-shared", "-fPIC", "-o", str(lib), str(source)], check=True)
    skew.write_text("0")
    monkeypatch.setenv("LD_PRELOAD", str(lib))
    monkeypatch.setenv("SKEW_FILE", str(skew))
    r = Rig(tmp_path)
    try:
        stamps: list[tuple[float, float]] = []  # (받은 monotonic 시각, header.stamp)

        def on_status(msg):
            stamps.append((time.monotonic(), msg.header.stamp.sec + msg.header.stamp.nanosec * 1e-9))

        r.node.create_subscription(NodeStatus, "/system/status", on_status, 10)
        r.plug()
        r.speed = 3.0
        r.wait_drive(FULL_US)
        assert wait_until(lambda: stamps, 5.0), r.log()
        since, count = time.monotonic(), len(stamps)
        skew.write_text("-5")
        time.sleep(3.0)
        times = [since] + [t for t, _ in r.board.drives(since)] + [time.monotonic()]
        assert max(b - a for a, b in zip(times, times[1:])) < 0.3, "보드 워치독 시간 넘게 명령 줄이 끊김"
        assert {us for _, us in r.board.drives(since)} == {FULL_US}
        assert len(stamps) - count >= 2, "상태 보고(1 Hz)가 멈춤"
        assert stamps[-1][1] < stamps[count - 1][1], "노드의 시계가 옮겨지지 않아 시험이 되지 않음"
    finally:
        r.close()


def publish_clock(r: Rig):
    """/clock 발행기. state['step'] 초씩 나아간다 (0 이면 같은 시각을 계속 보냄 = 일시정지, None 이면 안 보냄).

    state['every'] 는 몇 번에 한 번 보낼지 (한 번 = 0.02 초).
    """
    state = {"now": 100.0, "step": 0.02, "every": 1, "count": 0, "loop": None}  # loop: 이 시각을 넘으면 100 초로 돌아감
    pub = r.node.create_publisher(Clock_, "/clock", 10)

    def tick():
        state["count"] += 1
        if state["step"] is None or state["count"] % state["every"]:
            return
        state["now"] += state["step"]
        if state["loop"] and state["now"] > state["loop"]:
            state["now"] = 100.0
        msg = Clock_()
        msg.clock.sec = int(state["now"])
        msg.clock.nanosec = int((state["now"] % 1) * 1e9)
        pub.publish(msg)

    r.node.create_timer(0.02, tick, clock=Clock(clock_type=ClockType.STEADY_TIME))
    return state


def assert_stays_neutral(r: Rig, seconds: float = 1.0) -> None:
    """명령이 계속 가는 동안 중립 줄만, 끊기지 않고 온다."""
    since = time.monotonic()
    time.sleep(seconds)
    drives = r.board.drives(since)
    assert len(drives) > 20 * seconds, "중립 줄을 보내지 않음"
    assert {us for _, us in drives} == {NEUTRAL_US}


def test_no_drive_without_sim_clock(tmp_path):
    """use_sim_time 인데 /clock 이 없으면 (--clock 없이 녹화 재생) 명령이 와도 구동하지 않는다."""
    r = Rig(tmp_path, params=("use_sim_time:=true",))
    try:
        r.plug()
        r.speed = 3.0
        assert wait_until(lambda: r.board.drives(), 10.0), r.log()
        assert_stays_neutral(r, 1.5)
        assert {us for _, us in r.board.drives()} == {NEUTRAL_US}
    finally:
        r.close()


@pytest.mark.parametrize("step", [0.0, None], ids=["paused", "silent"])
def test_stopped_sim_clock_stops_and_ramps_again(tmp_path, step):
    """/clock 이 멈추면 명령이 와도 cmd_timeout_sec 안팎에 서고, 다시 가면 0 부터 가속한다."""
    r = Rig(tmp_path, params=("use_sim_time:=true",))
    try:
        clock = publish_clock(r)
        r.plug()
        r.speed = 3.0
        r.wait_drive(FULL_US)
        clock["step"] = step
        stopped = time.monotonic()
        r.wait_drive(NEUTRAL_US, 2.0)
        first = next(t for t, us in r.board.drives(stopped) if us == NEUTRAL_US)
        assert first - stopped < 0.6  # cmd_timeout_sec 0.3 + 여유
        assert_stays_neutral(r)
        resumed = time.monotonic()
        clock["step"] = 0.02
        r.wait_drive(FULL_US)
        assert_ramps_from_neutral(r.board.drives(resumed - 0.05))  # 다시 가기 직전 중립 줄부터
    finally:
        r.close()


@pytest.mark.parametrize(
    ("step", "every"),
    [(0.02, 50), (1.0, 50), (0.001, 1), (0.02, 10)],
    ids=["one_step_per_second", "clock_1hz", "rate_0.05", "quick_steps"],
)
def test_no_drive_while_sim_clock_is_not_running(tmp_path, step, every):
    """한 걸음씩 넘기기, 뜸한 /clock, 아주 느린 재생에서는 시각이 바뀌어도 명령대로 구동하지 않는다."""
    r = Rig(tmp_path, params=("use_sim_time:=true",))
    try:
        clock = publish_clock(r)
        clock.update(step=step, every=every)
        r.plug()
        r.speed = 3.0
        assert wait_until(lambda: r.board.drives(), 10.0), r.log()
        assert_stays_neutral(r, 4.0)
        clock.update(step=0.02, every=1)  # 제대로 가면 구동한다 (시험이 다른 이유로 통과한 것이 아님)
        r.wait_drive(FULL_US)
    finally:
        r.close()


def test_slow_replay_loop_does_not_drive(tmp_path):
    """아주 느린 재생을 되풀이할 때, 시각이 뒤로 뛴 크기를 빠르기로 착각해 잠깐 구동하지 않는다."""
    r = Rig(tmp_path, params=("use_sim_time:=true",))
    try:
        publish_clock(r).update(step=0.001, loop=100.15)  # 0.05 배속, 약 3 초마다 처음으로
        r.plug()
        r.speed = 3.0
        assert wait_until(lambda: r.board.drives(), 10.0), r.log()
        assert_stays_neutral(r, 7.0)
    finally:
        r.close()


def test_replay_loop_stops_briefly_and_drives_again(tmp_path):
    """보통 속도로 되풀이하면 처음으로 돌아갈 때 잠깐 서고, 0 부터 다시 가속한다."""
    r = Rig(tmp_path, params=("use_sim_time:=true",))
    try:
        clock = publish_clock(r)
        r.plug()
        r.speed = 3.0
        r.wait_drive(FULL_US)
        looped = time.monotonic()
        clock["now"] = 100.0
        r.wait_drive(NEUTRAL_US, 1.0)
        stopped = next(t for t, us in r.board.drives(looped) if us == NEUTRAL_US)
        r.wait_drive(FULL_US)
        assert_ramps_from_neutral(r.board.drives(stopped))
    finally:
        r.close()


def test_use_sim_time_changed_while_driving(rig):
    """주행 중 use_sim_time 을 켜면 /clock 이 없으니 서고, 끄면 0 부터 다시 가속한다."""
    rig.plug()
    rig.speed = 3.0
    rig.wait_drive(FULL_US)
    assert rig.set_param("use_sim_time", True).successful
    rig.wait_drive(NEUTRAL_US, 1.0)
    assert_stays_neutral(rig)
    released = time.monotonic()
    assert rig.set_param("use_sim_time", False).successful
    rig.wait_drive(FULL_US)
    assert_ramps_from_neutral(rig.board.drives(released - 0.05))


def test_command_loss_stops(rig):
    rig.plug()
    rig.speed = 3.0
    rig.wait_drive(FULL_US)
    rig.speed = None
    stopped = time.monotonic()
    rig.wait_drive(NEUTRAL_US, 2.0)
    first = next(t for t, us in rig.board.drives(stopped) if us == NEUTRAL_US)
    assert first - stopped < 0.6  # cmd_timeout_sec 0.3 + 여유


@pytest.mark.parametrize("sig", [signal.SIGINT, signal.SIGTERM])
def test_shutdown_sends_neutral(rig, sig):
    rig.plug()
    rig.speed = 3.0
    rig.wait_drive(FULL_US)
    rig.proc.send_signal(sig)
    rig.proc.wait(15.0)
    time.sleep(0.1)
    assert rig.board.drives()[-1][1] == NEUTRAL_US


# 첫 Ctrl+C 뒤, 종료 처리의 여러 지점에서 한 번 더 받는 상황을 만든다
SECOND_SIGINT = """
import os, signal, rclpy
from control_driver import control_node

def again():
    os.kill(os.getpid(), signal.SIGINT)
    os.kill(os.getpid(), signal.SIGTERM)
    os.kill(os.getpid(), signal.SIGHUP)

spin, shutdown = rclpy.spin, control_node.ControlNode.shutdown

def spin_then_again(node):
    try:
        spin(node)
    except KeyboardInterrupt:
        if WHERE == "unwinding":
            again()
        if WHERE == "wrapped":  # rclpy 가 메시지를 꺼내는 중이었으면 이렇게 바뀌어 올라온다
            raise RuntimeError("Unable to convert call argument to Python object")
        raise

def shutdown_with_again(node):
    if WHERE == "before_neutral":
        again()
    shutdown(node)
    again()

rclpy.spin, control_node.ControlNode.shutdown = spin_then_again, shutdown_with_again
control_node.main()
"""


@pytest.mark.parametrize("first", [signal.SIGINT, signal.SIGTERM, signal.SIGHUP])
@pytest.mark.parametrize("where", ["unwinding", "before_neutral", "wrapped"])
def test_second_signal_does_not_cut_shutdown(tmp_path, where, first):
    rig = Rig(tmp_path, code=f"WHERE = {where!r}\n{SECOND_SIGINT}")
    try:
        rig.plug()
        rig.speed = 3.0
        rig.wait_drive(FULL_US)
        rig.proc.send_signal(first)
        assert rig.proc.wait(15.0) == 0, rig.log()
        time.sleep(0.1)
        assert rig.board.drives()[-1][1] == NEUTRAL_US
    finally:
        rig.close()


@pytest.mark.parametrize("sig", [signal.SIGINT, signal.SIGTERM, signal.SIGHUP])
def test_one_signal_ends_node_when_board_stops_reading(tmp_path, sig):
    """쓰기가 막힌 상태에서도 신호 한 번으로 끝난다 (두 번째는 무시하므로 종료가 막히면 안 된다)."""
    rig = Rig(tmp_path, params=("send_rate_hz:=2000.0",))  # 포트 버퍼를 빨리 채운다
    try:
        board = rig.plug()
        rig.speed = 3.0
        rig.wait_drive(FULL_US)
        rig.block_writes()
        rig.proc.send_signal(sig)
        assert rig.proc.wait(5.0) == 0, rig.log()
    finally:
        rig.board = None  # 위에서 멈춘 보드는 unplug 가 아무것도 하지 않는다
        rig.close()


# ── 시작할 때 검사 ──
@pytest.mark.parametrize("name", ["cmd_timeout_sec", "send_rate_hz"])
@pytest.mark.parametrize("value", [".nan", ".inf", "0.0", "-1.0"])
def test_bad_timing_param_stops_startup(tmp_path, name, value):
    rig = Rig(tmp_path, params=(f"{name}:={value}",))
    try:
        assert wait_until(lambda: rig.proc.poll() is not None, 10.0), f"{name}={value} 로 실행됨"
        assert rig.proc.returncode != 0
        assert f"{name} 는 0 보다 큰 유한한 값" in rig.log()
    finally:
        rig.close()


# ── 런치가 사라지면 끝나기 ──
def test_stops_when_launch_process_dies(tmp_path):
    """launch_pid 가 사라지면(좀비 포함) 중립을 보내고 끝난다. 부모가 아니어도 살아 있으면 계속 달린다."""
    launcher = subprocess.Popen(["sleep", "60"])  # 노드의 부모가 아님 = launch-prefix 로 감싼 경우
    rig = Rig(tmp_path, params=(f"launch_pid:={launcher.pid}",))
    try:
        rig.plug()
        rig.speed = 3.0
        rig.wait_drive(FULL_US)
        time.sleep(0.5)
        assert rig.proc.poll() is None, rig.log()
        launcher.kill()  # wait 하지 않아 좀비로 남는다
        assert rig.proc.wait(5.0) == 0, rig.log()
        time.sleep(0.1)
        assert rig.board.drives()[-1][1] == NEUTRAL_US
    finally:
        launcher.kill()
        launcher.wait()
        rig.close()


def test_exits_if_launch_already_gone(tmp_path):
    launcher = subprocess.Popen(["true"])
    launcher.wait()
    rig = Rig(tmp_path, params=(f"launch_pid:={launcher.pid}",))
    try:
        assert wait_until(lambda: rig.proc.poll() is not None, 10.0), rig.log()
        assert rig.proc.returncode == 0, rig.log()
    finally:
        rig.close()


@pytest.mark.parametrize("sig", [signal.SIGTERM, signal.SIGHUP, signal.SIGKILL])
def test_launch_death_stops_node(tmp_path, sig):
    """launch 만 죽어도 노드가 남아 계속 달리지 않는다."""
    rig = Rig(tmp_path, launch=True)
    try:
        rig.plug()
        rig.speed = 3.0
        rig.wait_drive(FULL_US, 20.0)
        rig.proc.send_signal(sig)
        rig.proc.wait(10.0)
        rig.wait_drive(NEUTRAL_US, 2.0)
        time.sleep(0.5)
        since = time.monotonic()
        time.sleep(0.3)
        assert not rig.board.drives(since), "노드가 남아 계속 보냄"
    finally:
        try:
            os.killpg(rig.proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        rig.close()


# ── SIGHUP 을 무시하고 띄운 경우 (nohup) ──
def test_ignored_hangup_stays_ignored(tmp_path):
    code = "import signal; signal.signal(signal.SIGHUP, signal.SIG_IGN); from control_driver import control_node; control_node.main()"
    rig = Rig(tmp_path, code=code)
    try:
        rig.plug()
        rig.speed = 3.0
        rig.wait_drive(FULL_US)
        rig.proc.send_signal(signal.SIGHUP)
        time.sleep(1.0)
        assert rig.proc.poll() is None, rig.log()
        assert rig.board.drives()[-1][1] == FULL_US
    finally:
        rig.close()


# ── 주행 중 막힌 쓰기 ──
def test_blocked_write_reconnects_and_ramps(tmp_path):
    rig = Rig(tmp_path, params=("send_rate_hz:=2000.0",))
    try:
        board = rig.plug()
        rig.speed = 3.0
        rig.wait_drive(FULL_US)
        rig.block_writes()
        assert wait_until(lambda: "쓰기 오류" in rig.log(), 5.0), rig.log()
        assert rig.get_param("baud") == 115200  # 다시 답한다
        board.lines.clear()  # 막히기 전에 받은 줄은 빼고 본다
        resume_reading(board)
        rig.wait_drive(FULL_US, 20.0)
        assert_ramps_from_neutral(rig.board.drives())
    finally:
        rig.close()


def test_launch_death_while_write_blocked_ends_node(tmp_path):
    launcher = subprocess.Popen(["sleep", "60"])
    rig = Rig(tmp_path, params=("send_rate_hz:=2000.0", f"launch_pid:={launcher.pid}"))
    try:
        rig.plug()
        rig.speed = 3.0
        rig.wait_drive(FULL_US)
        rig.block_writes()
        launcher.kill()
        assert rig.proc.wait(12.0) == 0, rig.log()
    finally:
        launcher.kill()
        launcher.wait()
        rig.board = None  # 읽기를 멈춘 보드는 unplug 가 아무것도 하지 않는다
        rig.close()


@pytest.mark.parametrize("pause, survives", [(0.4, True), (2.0, False)])
def test_write_waits_for_short_pause_only(tmp_path, pause, survives):
    """정상 보드가 잠깐 못 읽는 것으로는 끊지 않고, 오래 안 읽으면 끊는다."""
    port = str(tmp_path / "port")
    board = FakeBoard(port)
    link = control_node.SerialLink(port, 115200, rclpy.logging.get_logger("control_test"))
    try:
        assert wait_until(lambda: link.connected, 10.0)
        stop_reading(board)
        writer = threading.Thread(target=link.write, args=("#\n" * 100_000,), daemon=True)  # 버퍼보다 크게
        writer.start()
        time.sleep(pause)
        assert writer.is_alive() == survives, "0.4 s 에는 기다리는 중, 2 s 에는 이미 포기했어야 함"
        if survives:
            resume_reading_keeping_data(board)
        writer.join(5.0)
        assert not writer.is_alive()
        assert link.connected == survives
    finally:
        link.close()
        board.unplug()


def resume_reading_keeping_data(board: FakeBoard) -> None:
    board._stop.clear()
    board._thread = threading.Thread(target=board._run, daemon=True)
    board._thread.start()
