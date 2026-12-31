"""GPS 시리얼 포트의 NMEA 원문을 /gps/nmea_sentence 로 발행한다.

nmea_navsat_driver 2.0.1 의 nmea_topic_serial_reader 는 bytes 를 문자열 필드에 그대로 넣어 첫 문장에서
종료된다 ("The 'sentence' field must be of type 'str'"). 그 노드 대신 쓴다. 원문 → /gps/fix 는
nmea_navsat_driver 의 nmea_topic_driver 가 맡는다 (docs/INTEGRATION.md "GPS 드라이버 띄우기").

  ros2 run mad_bringup nmea_reader --ros-args -p port:=/dev/gps
"""

from __future__ import annotations

import signal
import threading

import rclpy
import serial
from mad_interfaces.msg import NodeStatus
from nmea_msgs.msg import Sentence
from rclpy._rclpy_pybind11 import RCLError
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node

RETRY_S = 2.0
DATA_TIMEOUT_S = 2.0


def decode_sentence(data: bytes) -> str | None:
    """시리얼에서 읽은 한 줄 → NMEA 문장. 문장이 아니면(빈 줄, 앞이 잘린 줄) None."""
    text = data.decode("ascii", errors="replace").strip()
    return text if text.startswith("$") else None


class NmeaReader(Node):
    def __init__(self) -> None:
        super().__init__("nmea_reader")
        self.port = self.declare_parameter("port", "/dev/gps").value
        self.baud = self.declare_parameter("baud", 115200).value
        self.frame_id = self.declare_parameter("frame_id", "gps_link").value
        self.error = ""
        self.last_time = None  # 마지막 문장을 받은 시각
        self.pub = self.create_publisher(Sentence, "/gps/nmea_sentence", 10)
        self.status_pub = self.create_publisher(NodeStatus, "/system/status", 10)
        self.create_timer(1.0, self.publish_status)
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def _run(self) -> None:
        """포트를 읽는다. 끊기면 RETRY_S 마다 다시 연다."""
        while not self.stop.is_set():
            try:
                with serial.Serial(self.port, self.baud, timeout=0.5) as ser:
                    self.error = ""
                    self.get_logger().info(f"GPS 연결: {self.port}")
                    while not self.stop.is_set():
                        self._publish(ser.readline())
            except (serial.SerialException, OSError) as e:
                if not self.error:
                    self.get_logger().warn(f"GPS 포트를 읽을 수 없음. {RETRY_S:g} 초마다 다시 시도: {e}")
                self.error = f"{self.port} 를 읽을 수 없음 ({e})"
                self.stop.wait(RETRY_S)

    def _publish(self, data: bytes) -> None:
        text = decode_sentence(data)
        if text is None:
            return
        self.last_time = self.get_clock().now()
        msg = Sentence()
        msg.header.stamp = self.last_time.to_msg()  # 드라이버가 측정 시각을 주지 않으므로 수신 직후 시각
        msg.header.frame_id = self.frame_id
        msg.sentence = text
        self.pub.publish(msg)

    def publish_status(self) -> None:
        now = self.get_clock().now()
        silent = self.last_time is None or (now - self.last_time).nanoseconds / 1e9 > DATA_TIMEOUT_S
        msg = NodeStatus()
        msg.header.stamp = now.to_msg()
        msg.team, msg.node_name = "gps", self.get_name()
        if self.error:
            msg.level, msg.message = NodeStatus.ERROR, self.error
        elif silent:
            msg.level, msg.message = NodeStatus.WARN, f"{self.port} 에서 NMEA 문장이 오지 않음"
        else:
            msg.level, msg.message = NodeStatus.OK, f"{self.port} 수신 중"
        self.status_pub.publish(msg)

    def close(self) -> None:
        self.stop.set()
        self.thread.join(timeout=RETRY_S)


def main() -> None:
    rclpy.init()
    node = NmeaReader()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        # ros2 launch 는 Ctrl+C 를 한 번 더 보낼 수 있다. 종료 처리 중에 받으면 exit -2 오류로 보이므로 무시한다
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        node.close()
        node.destroy_node()
        try:
            rclpy.try_shutdown()
        except RCLError:
            # Ctrl+C 를 받으면 rclpy 의 신호 처리 스레드도 shutdown 한다. 그쪽이 먼저 닫았으면 할 일이 없다
            if rclpy.ok():
                raise


if __name__ == "__main__":
    main()
