import subprocess
import sys
import uuid
from pathlib import Path

from ros_domain import claim_domain

CHILD = "import sys; from ros_domain import claim_domain; print(claim_domain(int(sys.argv[1]), sys.argv[2])[0])"


def child_claim(start: int, prefix: str) -> int:
    out = subprocess.check_output([sys.executable, "-c", CHILD, str(start), prefix], cwd=Path(__file__).parent)
    return int(out)


def test_two_processes_get_different_domains():
    """시작 번호가 같아도(프로세스 번호 % 70 이 같은 경우) 다른 프로세스는 다른 도메인을 받는다."""
    prefix = f"mad_test_{uuid.uuid4().hex}"  # 동시에 도는 다른 시험의 잠금과 섞이지 않는 이름
    domain, lock = claim_domain(5, prefix)
    try:
        assert child_claim(5, prefix) != domain
    finally:
        lock.close()
    assert child_claim(5, prefix) == domain  # 반납하면 다시 쓸 수 있다
