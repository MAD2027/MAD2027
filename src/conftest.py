"""패키지마다 다른 ROS_DOMAIN_ID 에서 시험한다 (`colcon test` 는 패키지를 동시에 돌린다).

같은 도메인이면 한 패키지의 노드가 사라지는 순간 다른 패키지의 FastDDS 가 드물게 세그폴트로 죽는다.
켜 둔 노드의 도메인은 피하고, 시험 토픽이 다른 PC 로 나가지 않게 localhost 로만 통신한다.
"""

import importlib.util
import os
from pathlib import Path

# 제어 시험과 같은 잠금을 써야 서로 다른 번호를 고른다
_path = Path(__file__).parent / "control" / "control_driver" / "test" / "ros_domain.py"
if _path.is_file():
    _spec = importlib.util.spec_from_file_location("mad_ros_domain", _path)
    _module = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(_module)
    _domain, _lock = _module.claim_domain()  # _lock 은 시험이 끝날 때까지 쥐고 있는다
    if str(_domain) == os.environ.get("ROS_DOMAIN_ID", "0"):  # 지금 쓰는 도메인이 뽑히면 다음 번호
        _other = _module.claim_domain()
        _lock.close()
        _domain, _lock = _other
    os.environ["ROS_DOMAIN_ID"] = str(_domain)
    os.environ["ROS_LOCALHOST_ONLY"] = "1"
