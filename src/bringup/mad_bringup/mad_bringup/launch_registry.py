"""통합 런치에 넣을 패키지 찾기. 각 패키지가 자기 package.xml 의 <export> 에 적은 선언을 읽는다 (ROS 의존성 없음).

  <mad_launch area="planning" file="planning.launch.py" auto="false" hardware="false"/>

  area      only:= 로 함께 고를 이름 (src/ 아래 폴더 이름)
  file      패키지의 launch/ 안 파일 이름
  auto      true 면 ./mad run 에 저절로 들어간다. false 면 only:=<패키지> 로 고를 때만 뜬다
  hardware  true 면 차를 실제로 움직인다. rosbag 재생·source:=sim·fake:=true 때 이름으로 고르지 않으면 띄우지 않는다

선언이 없는 패키지는 통합 런치가 띄우지 않는다. hardware 를 빠뜨리거나 잘못 적으면 안전한지 알 수 없으므로 오류로 멈춘다.
"""

from __future__ import annotations

import os
import sys
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

TAG = "mad_launch"
EXAMPLE = '<mad_launch area="폴더" file="폴더.launch.py" auto="true" hardware="false"/>'


@dataclass(frozen=True)
class TeamLaunch:
    package: str
    area: str
    file: str
    auto: bool
    hardware: bool


def parse_manifest(text: str, where: str) -> TeamLaunch | None:
    """package.xml 내용 → 선언. 선언이 없으면 None."""
    if f"<{TAG}" not in text:  # 설치된 ROS 패키지 수백 개를 모두 해석하지 않는다
        return None
    try:
        root = ET.fromstring(text)
    except ET.ParseError as error:
        raise ValueError(f"{where}: XML 문법 오류 (열고 닫는 표시를 확인하세요): {error}") from error
    tags = root.findall(f"export/{TAG}")
    if not tags:  # 주석 안에만 있거나 <export> 밖에 적음
        if root.find(f".//{TAG}") is not None:
            raise ValueError(f"{where}: <{TAG}> 는 <export> 안에 적습니다")
        return None
    if len(tags) > 1:
        raise ValueError(f"{where}: <{TAG}> 는 패키지마다 하나만 적습니다. 런치를 나누려면 런치 파일 안에서 include 하세요")
    attrs = tags[0].attrib
    if unknown := set(attrs) - {"area", "file", "auto", "hardware"}:
        raise ValueError(f"{where}: <{TAG}> 에 모르는 항목: {', '.join(sorted(unknown))}. 예) {EXAMPLE}")
    for key in ("area", "file"):
        if not attrs.get(key):
            raise ValueError(f"{where}: <{TAG}> 에 {key} 가 없습니다. 예) {EXAMPLE}")
    if os.path.basename(attrs["file"]) != attrs["file"]:
        raise ValueError(f"{where}: <{TAG}> 의 file 은 launch/ 안 파일 이름만 적습니다: {attrs['file']}")
    for key in ("auto", "hardware"):
        if attrs.get(key) not in ("true", "false"):
            raise ValueError(f"{where}: <{TAG}> 의 {key} 는 true 나 false 로 적습니다 (지금: {attrs.get(key)}). 예) {EXAMPLE}")
    return TeamLaunch((root.findtext("name") or "").strip(), attrs["area"], attrs["file"], attrs["auto"] == "true", attrs["hardware"] == "true")


def discover(shares: list[str]) -> tuple[list[TeamLaunch], dict[str, str]]:
    """share/<패키지> 폴더 목록 → (선언한 패키지 목록(이름 순), {선언이 잘못된 패키지: 이유}).

    한 사람의 실수로 모두의 ./mad run 이 막히지 않게 잘못된 것은 따로 돌려준다. 그 패키지는 띄우지 않는다.
    """
    found, broken = [], {}
    for share in shares:
        path = os.path.join(share, "package.xml")
        if os.path.isfile(path):
            package = os.path.basename(share)
            try:
                item = parse_manifest(Path(path).read_text(encoding="utf-8"), f"{package}/package.xml")
                if item and not os.path.isfile(os.path.join(share, "launch", item.file)):
                    raise ValueError(f"{package}/package.xml: file 에 적은 launch/{item.file} 이 설치되지 않았습니다 (이름 오타, 또는 setup.py·CMakeLists.txt 의 launch 폴더 설치 확인)")
            except ValueError as error:
                broken[package] = str(error)
                continue
            if item:
                found.append(item)
    return sorted(found, key=lambda item: item.package), broken


def check(src: Path) -> list[str]:
    """src/ 안 package.xml 의 실수. 빌드는 통과하지만 ./mad run 에서 빠지는 것들."""
    problems, items = [], []
    for path in sorted(src.glob("**/package.xml")):
        where, area = f"src/{path.relative_to(src)}", path.relative_to(src).parts[0]
        try:
            text = path.read_text(encoding="utf-8")
            ET.fromstring(text)  # XML 이 깨지면 colcon 은 말없이 그 패키지를 빼고 빌드한다
            item = parse_manifest(text, where)
        except ET.ParseError as error:
            problems.append(f"{where}: XML 문법 오류라 빌드에서 빠집니다: {error}")
            continue
        except ValueError as error:
            problems.append(str(error).replace("폴더", area) if EXAMPLE in str(error) else str(error))
            continue
        if item:
            items.append((item, path.parent, where))
        if item and item.area != area:
            problems.append(f'{where}: area="{item.area}" 는 src/ 아래 폴더 이름과 같게 적습니다: area="{area}"')
        if item and not (path.parent / "launch" / item.file).is_file():
            problems.append(f"{where}: file 에 적은 launch/{item.file} 이 없습니다")
    # 런치를 거쳐 띄우면 재생·sim·fake 때 차를 움직이는 노드를 막는 장치가 듣지 않는다
    movers = [item.package for item, _, _ in items if item.hardware]
    for item, folder, where in items:
        if item.hardware:
            if item.package == item.area:
                problems.append(f"{where}: 차를 움직이는 패키지는 폴더({item.area})와 다른 이름이어야 합니다. 같으면 재생·sim·fake 때 이름으로 골라 띄울 수 없습니다")
            continue
        # 런치가 부르는 함수가 다른 파일에 있을 수도 있어 시험 코드만 빼고 모두 본다
        files = {*folder.glob("launch/*"), *folder.glob("**/*.py")}
        text = "".join(p.read_text(encoding="utf-8", errors="ignore") for p in sorted(files) if p.is_file() and "test" not in p.relative_to(folder).parts)
        problems += [f'{where}: 차를 움직이는 {name} 을 띄우는 것으로 보입니다. 그렇다면 hardware="true" 로 적습니다' for name in movers if f'"{name}"' in text or f"'{name}'" in text]
    return problems


def select(items: list[TeamLaunch], only: set[str], no_hardware: bool) -> tuple[list[TeamLaunch], list[tuple[TeamLaunch, str]]]:
    """(띄울 것, [(건너뛴 것, 이유)]). only 가 비면 전체에서 auto 인 것."""
    if unknown := only - {item.area for item in items} - {item.package for item in items}:
        raise ValueError(
            f"모르는 이름: {', '.join(sorted(unknown))}\n"
            f"  쓸 수 있는 폴더 이름: {', '.join(sorted({item.area for item in items})) or '없음'}\n"
            f"  쓸 수 있는 패키지 이름: {', '.join(item.package for item in items) or '없음'}\n"
            f"  새 패키지라면 ./mad build 를 했는지, package.xml 의 <export> 안에 이 줄이 있는지 확인하세요: {EXAMPLE}"
        )
    run, skipped = [], []
    areas = {item.area for item in items}
    for item in items:
        named = item.package in only
        if only and not named and item.area not in only:
            continue
        if not item.auto and not named:
            skipped.append((item, f"auto=false (띄우려면 only:={item.package}, 늘 띄우려면 package.xml 의 auto 를 true 로)"))
        elif item.hardware and no_hardware and not (named and item.package not in areas):  # 폴더 이름(패키지와 같은 이름 포함)만으로는 띄우지 않는다
            skipped.append((item, f"차를 움직이는 패키지 (필요하면 only:={item.package})"))
        else:
            run.append(item)
    return run, skipped


if __name__ == "__main__":
    for problem in check(Path(sys.argv[1])):
        print(f"⚠️  {problem}", file=sys.stderr)
