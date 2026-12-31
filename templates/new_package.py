"""새 패키지 만들기 (./mad new). ROS 없이 표준 라이브러리만 쓰므로 어디서나 실행된다.

  ./mad new camera camera_lane              # src/camera/camera_lane/ 생성
  ./mad new planning path_planner           # 없던 폴더도 된다. src/planning/path_planner/ 생성
  ./mad new parking rear_view --like camera # 다른 폴더에서 카메라용 틀로 생성

templates/python_package/ 의 *.tmpl 을 복사하면서 @이름@ 을 프리셋(templates/presets/<이름>.py)의 값으로 바꾼다.
폴더와 이름이 같은 프리셋이 있으면 그것을, 없으면 generic 을 쓴다. 프리셋을 늘리려면 파일 하나를 추가하면 된다.
만든 패키지는 고치지 않아도 빌드·테스트·실행된다 (CI 가 프리셋마다 만들어서 확인한다).
"""

from __future__ import annotations

import argparse
import difflib
import importlib.util
import re
import runpy
import sys
from pathlib import Path

TEMPLATE = Path(__file__).resolve().parent / "python_package"
PRESET_DIR = TEMPLATE.parent / "presets"
REPO = TEMPLATE.parent.parent
GENERIC = "generic"
COMMON_MODULES = {"cv2", "matplotlib", "numpy", "pandas", "pytest", "scipy", "serial", "torch", "torchvision", "ultralytics", "yaml"}
NAME_RE = re.compile(r"[a-z][a-z0-9]*(_[a-z0-9]+)*")

# 프리셋에 없어도 되는 항목의 기본값
DEFAULTS = {
    "DRIVER": [], "IMPORTS": [], "DEPENDS": [], "SKIP_INPUT": "", "FAKE_INPUT": "", "BAD_STDLIB": "", "BAD_IMPORTS": "",
    "GOOD_INPUT_TEST": "", "EXTRA_TEST": "", "HARDWARE": "false",
    "PV_IMPORT": "", "PV_DEPEND": "", "PV_DECLARE": "", "PV_METHOD": "", "PV_FILL": "", "PV_CONFIG": "", "PV_TEST": "",
}

# 입력을 받고도 버리면 상태 문구("입력 없음")에 이유를 붙인다
STATUS_NOTE = """        if not ok and getattr(self, "skip_reason", None):
            text = f"{text} ({self.skip_reason})"
"""

# 쓸 수 있는 입력이 오면 옛 이유를 지운다 (나중에 입력이 끊겼을 때 관계없는 이유가 붙지 않게)
CLEAR_SKIP_REASON = "        self.skip_reason = None\n"


def presets() -> list[str]:
    """프리셋 이름 목록. 범용은 맨 뒤."""
    return sorted((p.stem for p in PRESET_DIR.glob("*.py")), key=lambda name: (name == GENERIC, name))


def areas(root: Path) -> list[str]:
    """지금 있는 src/ 아래 폴더."""
    return sorted(p.name for p in (root / "src").glob("*") if p.is_dir() and NAME_RE.fullmatch(p.name))


def check_name(area: str, package: str, known_areas: list[str]) -> str | None:
    """이름이 규칙에 맞지 않으면 이유를, 맞으면 None."""
    for label, name in (("폴더", area), ("패키지", package)):
        if not NAME_RE.fullmatch(name):
            return f"{label} 이름은 영어 소문자·숫자·_ 만 씁니다 (소문자로 시작): {name}"
    if package == area:
        return f"패키지 이름은 폴더 이름과 다르게 짓습니다 (./mad run {area} 가 폴더인지 패키지인지 구분되지 않음). 예: {area}_node"
    if package in sys.stdlib_module_names:
        return f"{package} 은 Python 표준 모듈 이름이라 쓸 수 없습니다. 예: {area}_{package}"
    if list(Path("/opt/ros").glob(f"*/share/{package}/package.xml")):
        return f"{package} 은 설치된 ROS 패키지 이름이라 쓸 수 없습니다. 예: {area}_{package}"
    # 같은 이름의 라이브러리를 가려 다른 팀 노드까지 import 오류로 죽는다. 목록은 라이브러리가 없는 내 PC 터미널용
    if package in COMMON_MODULES or installed_module(package):
        return f"{package} 은 Python 라이브러리 이름이라 쓸 수 없습니다. 예: {area}_{package}"
    if area not in known_areas and (close := difflib.get_close_matches(area, known_areas, n=1, cutoff=0.8)):
        return f"src/{area} 폴더가 없습니다. 혹시 {close[0]} 인가요? 정말 새 폴더면 --new-area 를 붙이세요"
    return None


def installed_module(name: str) -> bool:
    """이 저장소 밖에 설치된 Python 모듈인지 (이 저장소의 패키지는 아래에서 따로 거른다)."""
    spec = importlib.util.find_spec(name)
    places = [*(spec.submodule_search_locations or []), spec.origin or ""] if spec else []
    return any(place and Path(place).is_absolute() and REPO not in Path(place).resolve().parents for place in places)


def render(text: str, table: dict[str, str]) -> str:
    return re.sub(r"@([A-Z_]+)@", lambda m: table[m.group(1)], text)


def values(area: str, package: str, preset: str) -> dict[str, str]:
    names = {"TEAM": area, "PACKAGE": package}
    spec = DEFAULTS | runpy.run_path(str(PRESET_DIR / f"{preset}.py"))["PRESET"]
    # 프리셋 안에서도 @TEAM@, @PACKAGE@ 를 쓸 수 있다
    spec = {k: [render(x, names) for x in v] if isinstance(v, list) else render(v, names) for k, v in spec.items()}

    messages: dict[str, set[str]] = {}  # 메시지 패키지 → import 할 타입
    for msg_package, msg_type in ((spec["IN_PKG"], spec["IN_TYPE"]), (spec["OUT_PKG"], spec["OUT_TYPE"]), ("mad_interfaces", "NodeStatus")):
        messages.setdefault(msg_package, set()).add(msg_type)
    imports = [line for line in spec["IMPORTS"] if line.startswith("import ")]
    imports += sorted([line for line in spec["IMPORTS"] if not line.startswith("import ")]
                      + [f"from {p}.msg import {', '.join(sorted(types))}" for p, types in messages.items()])
    depend = "".join(f"\n  <depend>{p}</depend>" for p in sorted(messages) if p != "mad_interfaces")
    depend += "".join(f"\n  <exec_depend>{name}</exec_depend>" for name in spec["DEPENDS"])
    return {
        **spec, **names, "IMPORTS": "\n".join(imports), "IN_DEPEND": depend,
        "CLASS": "".join(w.capitalize() for w in package.split("_")) + "Node",
        "DRIVER": "\n".join(f"            #   {line}" for line in spec["DRIVER"]),
        "SKIP_INPUT": spec["SKIP_INPUT"] + CLEAR_SKIP_REASON,
        "STATUS_NOTE": STATUS_NOTE,
    }


def topic_users(root: Path, topic: str) -> list[str]:
    """이미 이 출력 토픽을 쓰는 패키지 이름 (같은 토픽을 둘이 발행하는 실수 방지)."""
    files = root.glob("src/*/*/config/*.yaml")
    return sorted({f.parent.parent.name for f in files if f'output_topic: "{topic}"' in f.read_text(encoding="utf-8")})


SHARED = ("bringup", "interfaces", "sim", "tools")  # 기능 폴더가 아니라 모두가 함께 쓰는 폴더


def moves_the_car(root: Path, area: str) -> bool:
    """이 폴더에 차를 움직이는 패키지가 이미 있는지."""
    return any(re.search(r'<mad_launch [^>]*hardware="true"', p.read_text(encoding="utf-8")) for p in root.glob(f"src/{area}/*/package.xml"))


def create(root: Path, area: str, package: str, preset: str | None = None) -> Path:
    dest = root / "src" / area / package
    table = values(area, package, preset or (area if area in presets() else GENERIC))
    if moves_the_car(root, area):  # 빠뜨리면 가짜 입력·재생 때 차가 움직일 수 있으니 안전한 쪽을 기본으로 한다
        table["HARDWARE"] = "true"
    for src in sorted(TEMPLATE.rglob("*.tmpl")):
        out = dest / render(str(src.relative_to(TEMPLATE)), table).removesuffix(".tmpl")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(render(src.read_text(encoding="utf-8"), table), encoding="utf-8")
    for empty in (dest / package / "__init__.py", dest / "resource" / package):
        empty.parent.mkdir(parents=True, exist_ok=True)
        empty.touch()
    return dest


def main(argv: list[str] | None = None, root: Path = REPO) -> int:
    parser = argparse.ArgumentParser(prog="./mad new", description="새 패키지 만들기")
    parser.add_argument("area", metavar="폴더", help="src/ 아래 폴더. 없으면 새로 만든다 (예: camera, planning)")
    parser.add_argument("package", metavar="패키지", help="패키지 이름 (예: camera_lane)")
    parser.add_argument("--like", metavar="틀", help="쓸 틀. 기본은 폴더와 같은 이름, 없으면 generic")
    parser.add_argument("--new-area", action="store_true", help="비슷한 이름의 폴더가 있어도 새 폴더를 만든다")
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) < 2 and not {"-h", "--help"} & set(argv):
        print(
            "❌ 폴더와 패키지 이름을 모두 적어야 합니다.\n"
            "사용법: ./mad new <폴더> <패키지>\n"
            f"  폴더: src/ 아래 이름. 지금 있는 것: {', '.join(areas(root))}. 없는 이름을 적으면 새로 만듭니다\n"
            "  패키지: 영어 소문자·숫자·_\n"
            f"  틀: 폴더 이름이 {', '.join(p for p in presets() if p != GENERIC)} 이면 그 전용 틀, 아니면 범용 틀 (--like 로 고를 수 있음)\n"
            "  예) ./mad new camera camera_lane\n"
            "  예) ./mad new planning path_planner",
            file=sys.stderr,
        )
        return 2
    args = parser.parse_args(argv)
    area, package = args.area.removeprefix("src/").rstrip("/"), args.package  # 탭으로 완성한 src/lidar/ 도 받는다
    if args.like and args.like not in presets():
        print(f"❌ {args.like} 틀이 없습니다. 쓸 수 있는 틀: {', '.join(presets())}", file=sys.stderr)
        return 1
    known = areas(root)
    if error := check_name(area, package, [*known, area] if args.new_area else known):
        print(f"❌ {error}", file=sys.stderr)
        return 1
    if taken := [p for p in root.glob(f"src/**/{package}/package.xml")]:
        print(f"❌ 이미 있는 패키지입니다: {taken[0].parent.relative_to(root)}", file=sys.stderr)
        return 1
    preset = args.like or (area if area in presets() else GENERIC)
    topic = values(area, package, preset)["OUT_TOPIC"]
    users = topic_users(root, topic)
    rel = create(root, area, package, preset).relative_to(root)

    print(f"✅ {rel} 를 만들었습니다 (틀: {preset}). 컨테이너 터미널(/ws)에서 그대로 실행해 볼 수 있습니다.\n")
    if area not in known:
        print(f"📁 새 폴더 src/{area} 도 만들었습니다. 따로 등록할 곳은 없습니다.\n")
    if area in SHARED:
        print(f"⚠️  src/{area} 는 모두가 함께 쓰는 폴더입니다. 팀 기능이라면 다른 폴더 이름으로 만드세요 (이 패키지를 지우려면: rm -r {rel}).\n")
    if users:
        print(f"⚠️  {topic} 은 {', '.join(users)} 가 이미 발행합니다. 그대로 실행하면 두 노드가 같은 토픽을 발행합니다.")
        print(f"   {rel}/config/{area}.yaml 의 output_topic 과 노드의 메시지 타입을 이 패키지에 맞게 바꾸세요 (docs/INTERFACES.md).\n")
    hardware = 'hardware="true"' in (root / rel / "package.xml").read_text(encoding="utf-8").split("<mad_launch ")[-1]
    if hardware:
        print("🚗 차를 움직이는 패키지로 표시했습니다 (hardware=\"true\"): 가짜 입력·재생 때 저절로 뜨지 않습니다. 아니면 package.xml 에서 false 로 바꾸세요.\n")
    else:
        print("🚗 차를 움직이지 않는 패키지로 표시했습니다. 바퀴·조향·브레이크를 움직이면 package.xml 의 hardware 를 꼭 true 로 바꾸세요.\n")
    print(f"  ./mad test {package}")
    print(f"  ./mad run {package} fake:=true   # 센서 없이 가짜 입력으로")
    print("  source /ws/install/setup.bash        # 새 패키지를 처음 빌드한 터미널에서 한 번 (ros2 명령을 쓸 때)")
    print(f"  ros2 topic echo {topic}   # 다른 터미널에서\n")
    print("고칠 곳:")
    print(f"  {rel}/{package}/logic.py          계산 (ROS 없이 테스트)")
    print(f"  {rel}/{package}/{package}_node.py   process() 의 TODO. 완성하면 PROCESS_DONE = True")
    print(f"  {rel}/package.xml          description 을 한 줄 설명으로. 전체 실행(./mad run)에 넣을 준비가 되면 <mad_launch> 의 auto 를 true 로")
    print(f"  {rel}/config/{area}.yaml          입력·출력 토픽 이름")
    print("  다른 폴더와 주고받는 토픽은 ./mad topic add 로 등록, 노드를 더 만들면 setup.py 에도 한 줄 (README 3장)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
