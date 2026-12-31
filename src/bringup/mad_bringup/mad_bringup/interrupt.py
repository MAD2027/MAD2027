"""메시지를 받는 중에 Ctrl+C 를 눌러도 정상 종료하게 한다.

rclpy 가 메시지를 꺼내는 중에 SIGINT 를 받으면 KeyboardInterrupt 대신 RuntimeError 가 올라온다.
예외만 보고는 진짜 오류와 가릴 수 없어서, 신호를 받았는지 따로 적어 둔다.
"""

import signal
import threading

import rclpy

_interrupted = threading.Event()  # SIGINT 를 받았는지


def _on_sigint(signum, frame) -> None:
    _interrupted.set()
    raise KeyboardInterrupt


def watch_sigint() -> None:
    """rclpy.init 보다 먼저 부른다 (rclpy 가 이 처리기를 이어서 부른다). 무시하도록 띄운 SIGINT 는 그대로 둔다."""
    if signal.getsignal(signal.SIGINT) is signal.default_int_handler:
        signal.signal(signal.SIGINT, _on_sigint)


def spin(node) -> None:
    """rclpy.spin 과 같다. SIGINT 를 받은 뒤에 난 RuntimeError 만 KeyboardInterrupt 로 바꾼다."""
    try:
        rclpy.spin(node)
    except RuntimeError as error:
        if not _interrupted.is_set():
            raise
        raise KeyboardInterrupt from error
