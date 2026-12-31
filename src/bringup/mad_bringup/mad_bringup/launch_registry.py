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
import xml.etree.ElementTree as ET
from dataclasses import dataclass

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
    root = ET.fromstring(text)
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


def discover(shares: list[str]) -> list[TeamLaunch]:
    """share/<패키지> 폴더 목록 → 선언한 패키지 목록 (패키지 이름 순)."""
    found = []
    for share in shares:
        path = os.path.join(share, "package.xml")
        if os.path.isfile(path):
            with open(path, encoding="utf-8") as f:
                item = parse_manifest(f.read(), path)
            if item:
                found.append(item)
    return sorted(found, key=lambda item: item.package)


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
    for item in items:
        named = item.package in only
        if only and not named and item.area not in only:
            continue
        if not item.auto and not named:
            skipped.append((item, f"auto=false (띄우려면 only:={item.package}, 늘 띄우려면 package.xml 의 auto 를 true 로)"))
        elif item.hardware and no_hardware and not named:  # 폴더 이름만으로는 그 안에 차를 움직이는 것이 있는지 모를 수 있다
            skipped.append((item, f"차를 움직이는 패키지 (필요하면 only:={item.package})"))
        else:
            run.append(item)
    return run, skipped
