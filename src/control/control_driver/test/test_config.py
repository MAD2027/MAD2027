"""배포하는 차량 설정 파일이 노드가 아는 파라미터만 담고, 그대로 쓸 수 있는 값인지."""

import glob
import os

import pytest
import yaml
from control_driver.vehicle_model import DEFAULTS, ScaleModel

CONFIG_DIR = os.path.join(os.path.dirname(__file__), "..", "config")
NODE_PARAMS = {"port", "baud", "cmd_topic", "cmd_timeout_sec", "send_rate_hz", "use_sim_time"}
CONFIGS = sorted(glob.glob(os.path.join(CONFIG_DIR, "*.yaml")))


def load(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)["control_node"]["ros__parameters"]


def test_scale5_shipped():
    assert os.path.join(CONFIG_DIR, "scale5.yaml") in CONFIGS


@pytest.mark.parametrize("path", CONFIGS, ids=os.path.basename)
def test_config_is_valid(path):
    params = load(path)
    unknown = set(params) - NODE_PARAMS - set(DEFAULTS)
    assert not unknown, f"노드가 모르는 파라미터: {unknown}"
    ScaleModel.from_dict({k: v for k, v in params.items() if k in DEFAULTS})
    assert params["cmd_timeout_sec"] > 0 and params["send_rate_hz"] > 0
    # ROS 파라미터는 처음 선언한 타입을 바꿀 수 없다: 기본값과 타입이 같아야 한다
    for key, default in DEFAULTS.items():
        if key in params:
            assert type(params[key]) is type(default), f"{key}: {params[key]!r} 는 {type(default).__name__} 로 적는다"
