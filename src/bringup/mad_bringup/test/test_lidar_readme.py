"""src/lidar/README.md 의 좌표 변환 예제를 ./mad new lidar 의 노드에 글자 그대로 넣어 본다.

틀(templates/new_package.py)이나 예제 한쪽만 바꾸면, 변환한 좌표가 덮어써지는 것 같은 어긋남이 생긴다.
"""

import importlib
import importlib.util
import math
import re
import sys
from pathlib import Path

import rclpy
from geometry_msgs.msg import TransformStamped
from rclpy.parameter import Parameter
from sensor_msgs_py import point_cloud2
from std_msgs.msg import Header

ROOT = Path(__file__).resolve().parents[4]
NAME = "lidar_readme_check"


def make_node_file(tmp_path: Path) -> None:
    spec = importlib.util.spec_from_file_location("new_package", ROOT / "templates" / "new_package.py")
    new_package = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(new_package)
    path = new_package.create(tmp_path, "lidar", NAME) / NAME / f"{NAME}_node.py"
    code = path.read_text(encoding="utf-8")

    readme = (ROOT / "src" / "lidar" / "README.md").read_text(encoding="utf-8")
    example = readme.split("## 센서 좌표 → base_link", 1)[1].split("```python\n", 1)[1].split("```", 1)[0]
    _, imports, init, process = re.split(r"^# (?:노드 파일 위쪽|__init__ 안|process\(\) 안).*\n", example, flags=re.MULTILINE)

    def indent(block: str) -> str:
        return "".join(f"        {line}\n" if line else "\n" for line in block.strip().splitlines())

    # 예제대로: import 는 위에, __init__ 줄은 안에, 틀의 좌표계 if 는 예제의 if 로 바꾼다
    code = code.replace("import rclpy\n", imports + "import rclpy\n", 1)
    code = code.replace("        self.last_input = None", indent(init) + "        self.last_input = None", 1)
    code, count = re.subn(r"        if msg\.header\.frame_id != self\.frame_id:\n(?: {12}.*\n)+", lambda _: indent(process), code)
    assert count == 1, "틀에서 좌표계 if 를 찾지 못했습니다"
    assert "        # TODO:" in code
    path.write_text(code.replace("        # TODO:", "        self.seen_xyz = xyz  # 시험용\n        # TODO:"), encoding="utf-8")


def test_transformed_points_reach_todo(tmp_path, monkeypatch):
    make_node_file(tmp_path)
    monkeypatch.syspath_prepend(str(tmp_path / "src" / "lidar" / NAME))
    module = importlib.import_module(f"{NAME}.{NAME}_node")
    rclpy.init()
    try:
        node = module.LidarReadmeCheckNode(parameter_overrides=[Parameter("fake", value=True)])
        transform = TransformStamped()
        transform.header.frame_id, transform.child_frame_id = "base_link", "os_lidar"
        transform.transform.translation.x, transform.transform.translation.z = 1.0, 2.0
        node.tf_buffer.set_transform_static(transform, "test")
        msg = point_cloud2.create_cloud_xyz32(Header(frame_id="os_lidar"), [(5.0, 0.0, -1.5), (math.nan,) * 3])

        out = node.process(msg)

        assert out.header.frame_id == "base_link"
        assert node.seen_xyz.tolist() == [[6.0, 0.0, 0.5]]
        node.destroy_node()
    finally:
        rclpy.shutdown()
        for name in [name for name in sys.modules if name.startswith(NAME)]:
            del sys.modules[name]
