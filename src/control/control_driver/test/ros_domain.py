"""시험마다 겹치지 않는 ROS_DOMAIN_ID 를 고른다 (Linux 전용).

잠금은 추상 이름공간의 유닉스 소켓이다. 파일이 없고 네트워크 이름공간을 따라가므로, DDS 가 서로 섞일 수 있는
범위(터미널 두 개, 네트워크를 공유하는 컨테이너)에서 함께 보이고, 프로세스가 죽으면 저절로 풀린다.
이 잠금을 쓰지 않는 프로세스(직접 띄운 노드 등)가 쓰는 도메인은 알 수 없다.
"""

import errno
import itertools
import os
import socket

FIRST, COUNT = 30, 70  # 30~99. 0 은 실제 차량, 102 이상은 DDS 포트가 Linux 임시 포트와 겹칠 수 있다
_next = itertools.count(os.getpid())  # 같은 프로세스에서도 방금 쓴 도메인을 바로 다시 쓰지 않게


def claim_domain(start: int | None = None, prefix: str = "mad_test_ros_domain") -> tuple[int, socket.socket]:
    """(도메인, 잠금). 다 쓸 때까지 잠금을 열어 두고, close() 하면 반납한다."""
    start = next(_next) if start is None else start
    for n in range(start, start + COUNT):
        domain = FIRST + n % COUNT
        lock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            lock.bind(f"\0{prefix}_{domain}")
        except OSError as e:
            lock.close()
            if e.errno != errno.EADDRINUSE:
                raise
            continue
        return domain, lock
    raise RuntimeError(f"ROS_DOMAIN_ID {FIRST}~{FIRST + COUNT - 1} 를 다른 시험이 모두 쓰고 있습니다")
