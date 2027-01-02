"""폴더 사이에 주고받는 토픽 목록 (ROS 없이 동작). 원본은 src/<폴더>/topics.yaml 이고 폴더마다 자기가 내는 토픽만 적는다.

  ./mad topic                                       목록 보기
  ./mad topic add <폴더> <토픽> <타입> [옵션]       src/<폴더>/topics.yaml 에 추가하고 문서를 고친다
       예) ./mad topic add planning /planning/goal geometry_msgs/PoseStamped --sub control --rate 10Hz
  ./mad topic sync                                  topics.yaml 을 직접 고친 뒤 docs/INTERFACES.md 의 표·흐름도를 다시 만든다

./mad record 의 녹화 목록도 여기서 나온다 (+ fusion_inputs.yaml 의 입력 + 환경 변수 EXTRA_TOPICS).
"""

from __future__ import annotations

import argparse
import difflib
import json
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("❌ PyYAML 이 없습니다. 개발 컨테이너 안(./mad dev)에서 실행하거나 sudo apt install python3-yaml 로 설치하세요.")

REPO = Path(__file__).resolve().parents[4]
FUSION_INPUTS = "src/fusion/mad_fusion/config/fusion_inputs.yaml"
DOC = "docs/INTERFACES.md"
BEGIN = "<!-- topics:begin (./mad topic sync 가 만든다. 직접 고치지 않는다) -->"
END = "<!-- topics:end -->"

CONFLICT_RE = re.compile(r"^(<{7}|>{7}) ", re.MULTILINE)
TOPIC_RE = re.compile(r"(/[a-zA-Z_][a-zA-Z0-9_]*)+")
TYPE_RE = re.compile(r"[a-z][a-z0-9_]*/msg/[A-Z][A-Za-z0-9]*")
KEYS = {"topic", "type", "pub", "sub", "rate", "status", "record", "note"}
STATUSES = ("초안", "사용 중")
RECORDS = (True, False, "raw")  # 늘 녹화 / 녹화 안 함 / ./mad record --raw 일 때만 (원본 영상·점군)


@dataclass(frozen=True)
class Topic:
    area: str
    topic: str
    type: str  # 패키지/msg/타입
    pub: tuple[str, ...]
    sub: tuple[str, ...]
    rate: str
    status: str
    record: bool | str
    note: str


def full_type(text: str) -> str:
    """'nav_msgs/Path' → 'nav_msgs/msg/Path'. 이미 긴 형식이면 그대로."""
    return re.sub(r"^([^/]+)/([^/]+)$", r"\1/msg/\2", text)


def _names(value, default: list[str]) -> tuple[str, ...]:
    if value is None:
        value = default
    return tuple(str(v) for v in (value if isinstance(value, list) else [value]))


def parse(area: str, item: dict, where: str) -> Topic:
    if not isinstance(item, dict) or not {"topic", "type"} <= set(item):
        raise ValueError(f"{where}: topic 과 type 을 적어야 합니다: {item}")
    if unknown := set(item) - KEYS:
        raise ValueError(f"{where}: {item['topic']} 에 모르는 항목: {', '.join(sorted(map(str, unknown)))} (쓸 수 있는 것: {', '.join(sorted(KEYS))})")
    if not TOPIC_RE.fullmatch(str(item["topic"])):
        raise ValueError(f"{where}: 토픽은 / 로 시작하고 영어·숫자·_ 만 씁니다: {item['topic']}")
    if not TYPE_RE.fullmatch(msg_type := full_type(str(item["type"]))):
        raise ValueError(f"{where}: {item['topic']} 의 타입 형식 오류: {item['type']} (예: nav_msgs/msg/Path)")
    status, record = item.get("status", STATUSES[0]), item.get("record", True)
    if status not in STATUSES:
        raise ValueError(f"{where}: {item['topic']} 의 status 는 {' / '.join(STATUSES)} 중 하나입니다: {status}")
    if record not in RECORDS:
        raise ValueError(f"{where}: {item['topic']} 의 record 는 true / false / raw 중 하나입니다: {record}")
    return Topic(area, item["topic"], msg_type, _names(item.get("pub"), [area]), _names(item.get("sub"), []),
                 str(item.get("rate", "-")), status, record, str(item.get("note", "")))


def _read(path: Path) -> dict:
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as error:
        raise ValueError(f"{path}: YAML 문법 오류\n{error}") from error


def _read_area(path: Path, where: str) -> dict:
    """src/<폴더>/topics.yaml. 잘못 적으면 그 폴더의 토픽이 문서와 녹화에서 조용히 빠지므로 여기서 멈춘다."""
    if CONFLICT_RE.search(path.read_text(encoding="utf-8")):
        raise ValueError(f"{where}: 병합 충돌 표시가 남아 있습니다. 양쪽 줄을 모두 남기고 <<<<<<<, =======, >>>>>>> 줄만 지운 뒤 ./mad topic sync 를 실행하세요")
    data = _read(path)
    # YAML 은 같은 항목이 두 번 있으면 말없이 뒤의 것만 쓴다 (두 파일을 이어 붙여 병합한 경우)
    if len(re.findall(r"^topics:", path.read_text(encoding="utf-8"), re.MULTILINE)) > 1:
        raise ValueError(f"{where}: topics: 가 두 번 있습니다. 하나로 합치세요")
    if not isinstance(data, dict) or (unknown := set(data) - {"title", "topics"}):
        extra = f" (모르는 항목: {', '.join(sorted(map(str, unknown)))})" if isinstance(data, dict) else ""
        raise ValueError(f"{where}: 맨 바깥에는 title 과 topics 만 적습니다{extra}")
    if not isinstance(data.get("topics") or [], list):
        raise ValueError(f"{where}: topics 는 '- {{topic: ..., type: ...}}' 목록이어야 합니다")
    return data


def load(root: Path = REPO) -> list[Topic]:
    """모든 폴더의 토픽 (폴더 이름 순, 파일에 적힌 순)."""
    result: dict[str, Topic] = {}
    for path in sorted(root.glob("src/*/topics.yaml")):
        where = str(path.relative_to(root))
        for item in _read_area(path, where).get("topics") or []:
            topic = parse(path.parent.name, item, where)
            if topic.topic in result:
                raise ValueError(f"{where}: {topic.topic} 은 src/{result[topic.topic].area}/topics.yaml 에 이미 있습니다. 한 곳에만 적습니다 (병합한 뒤라면 양쪽 줄 중 맞는 것 하나만 남기세요)")
            result[topic.topic] = topic
    return list(result.values())


def check_message(root: Path, msg_type: str) -> str | None:
    """메시지 정의가 없으면 이유. ROS 가 없는 내 PC 터미널에서는 mad_interfaces 만 확인할 수 있다."""
    package, _, name = msg_type.split("/")
    path = f"src/interfaces/mad_interfaces/msg/{name}.msg"
    if package == "mad_interfaces" and not (root / path).is_file():
        return f"메시지 정의가 없습니다: {path} 를 먼저 만드세요 (CMakeLists.txt 는 고치지 않아도 된다)"
    prefixes = ros_prefixes()
    if package == "mad_interfaces" or not prefixes or list(root.glob(f"src/**/{package}/msg/{name}.msg")):
        return None
    folders = [folder for prefix in prefixes if (folder := prefix / "share" / package / "msg").is_dir()]
    if not folders:
        return f"메시지 패키지가 설치되어 있지 않습니다: {package}"
    names = [p.stem for folder in folders for p in folder.glob("*.msg")]
    if name in names:
        return None
    close = difflib.get_close_matches(name, names, n=1)
    return f"{package} 에 {name} 메시지가 없습니다." + (f" 혹시 {package}/{close[0]} 인가요?" if close else "")


def ros_prefixes() -> list[Path]:
    paths = [Path(p) for p in os.environ.get("AMENT_PREFIX_PATH", "").split(":") if p]
    return [p for p in dict.fromkeys([*paths, *Path("/opt/ros").glob("*")]) if (p / "share").is_dir()]


def unmatched_configs(root: Path, area: str, topic: str) -> list[str]:
    """폴더 안 설정의 output_topic 이 있는데 이 토픽과 같은 것이 하나도 없으면 그 파일들. 이름이 다르면 아무도 받지 못한다."""
    found = {}
    for path in sorted(root.glob(f"src/{area}/*/config/*.yaml")):
        if match := re.search(r"^\s*output_topic:\s*[\"']?([^\s\"'#]+)", path.read_text(encoding="utf-8"), re.MULTILINE):
            found[str(path.relative_to(root))] = match.group(1)
    return [] if topic in found.values() else [f"{path} (지금 {name})" for path, name in found.items()]


# ── 문서 ──
def flow(topics: list[Topic]) -> str:
    """발행 → 구독 흐름도(mermaid). 스스로도 토픽을 내는 구독자만 그린다 (앱·녹화까지 그리면 선이 너무 많다)."""
    publishers = {name for t in topics for name in t.pub}
    edges: dict[tuple[str, str], list[str]] = {}
    for t in topics:
        for pub in t.pub:
            for sub in t.sub:
                if sub in publishers and sub != pub:
                    edges.setdefault((pub, sub), []).append(t.topic)
    # 번호를 매기면 하나를 추가할 때 다른 줄까지 바뀌어 여러 팀의 PR 이 충돌한다
    ids = {name: "n_" + re.sub(r"\W", "_", name) for name in sorted({n for edge in edges for n in edge})}
    lines = ["```mermaid", "flowchart LR"]
    lines += [f'  {node}["{name}"]' for name, node in ids.items()]
    lines += [f'  {ids[a]} -->|"{"<br/>".join(names)}"| {ids[b]}' for (a, b), names in edges.items()]
    return "\n".join([*lines, "```"])


def tables(topics: list[Topic], titles: dict[str, str]) -> str:
    out = []
    for area in dict.fromkeys(t.area for t in topics):
        title = titles.get(area)
        out += [f"### `src/{area}`" + (f": {title}" if title else ""), "",
                "| 토픽 | 메시지 | 발행 | 구독 | 주기 | 녹화 | 상태 | 설명 |", "|---|---|---|---|---|---|---|---|"]
        for t in topics:
            if t.area == area:
                record = {True: "O", False: "-", "raw": "`--raw`"}[t.record]
                cells = [f"`{t.topic}`", f"`{t.type.replace('/msg/', '/')}`", ", ".join(t.pub), ", ".join(t.sub) or "-", t.rate, record, t.status, t.note]
                out.append("| " + " | ".join(" ".join(c.split()).replace("|", "\\|") for c in cells) + " |")
        out.append("")
    return "\n".join(out)


def render_doc(text: str, root: Path = REPO) -> str:
    """문서의 표시 구간을 지금의 topics.yaml 내용으로 바꾼 글."""
    if text.count(BEGIN) != 1 or text.count(END) != 1:
        raise ValueError(f"{DOC} 에서 자동 생성 구간 표시를 찾지 못했습니다: {BEGIN} … {END}")
    topics = load(root)
    titles = {p.parent.name: str(_read_area(p, str(p.relative_to(root))).get("title") or "") for p in root.glob("src/*/topics.yaml")}
    head, rest = text.split(BEGIN)
    return f"{head}{BEGIN}\n\n{flow(topics)}\n\n{tables(topics, titles)}\n{END}{rest.split(END)[1]}"


def sync(root: Path = REPO) -> None:
    doc = root / DOC
    text = render_doc(doc.read_text(encoding="utf-8"), root)
    if CONFLICT_RE.search(text):  # 목록 안의 충돌은 다시 만들어 풀렸고, 사람이 쓴 글의 충돌만 남았다
        raise ValueError(f"{DOC} 의 목록 밖에 병합 충돌 표시가 남아 있습니다. 그 부분을 고친 뒤 다시 실행하세요")
    doc.write_text(text, encoding="utf-8")


# ── 추가 ──
def add(root: Path, area: str, item: dict) -> Path:
    path = root / "src" / area / "topics.yaml"
    if not path.parent.is_dir():
        known = ", ".join(sorted(p.name for p in (root / "src").iterdir() if p.is_dir() and p.name[0] not in "_."))
        raise ValueError(f"src/{area} 폴더가 없습니다 (있는 폴더: {known}). 새 폴더면 ./mad new {area} <패키지> 로 먼저 만드세요")
    new = parse(area, item, str(path.relative_to(root)))
    if old := next((t for t in load(root) if t.topic == new.topic), None):
        raise ValueError(f"{new.topic} 은 src/{old.area}/topics.yaml 에 이미 있습니다 ({old.type}). 그 파일을 고치고 ./mad topic sync 를 실행하세요")
    if error := check_message(root, new.type):
        raise ValueError(error)
    # 주석을 지키려고 파일을 다시 쓰지 않고 끝에 한 줄만 붙인다. JSON 값은 그대로 올바른 YAML 이다
    before = path.read_text(encoding="utf-8") if path.is_file() else f"# src/{area} 가 내는 토픽. 고친 뒤 ./mad topic sync\ntopics:\n"
    text = re.sub(r"^topics:\s*\[\]\s*$", "topics:", before, flags=re.MULTILINE).rstrip("\n") + "\n"
    text += "  - {" + ", ".join(f"{k}: {json.dumps(v, ensure_ascii=False)}" for k, v in item.items()) + "}\n"
    existed = path.is_file()
    path.write_text(text, encoding="utf-8")
    try:
        if new not in load(root):
            raise ValueError(f"{path.relative_to(root)} 의 끝에 붙이지 못했습니다. topics: 목록이 파일의 마지막에 오게 고치세요")
        sync(root)
    except (ValueError, yaml.YAMLError):
        path.write_text(before, encoding="utf-8") if existed else path.unlink()
        raise
    return path


# ── 녹화 ──
def record_topics(raw: bool = False, extra: str = "", root: Path = REPO) -> list[str]:
    names = [t.topic for t in load(root) if t.record is True or (raw and t.record == "raw")]
    inputs = root / FUSION_INPUTS
    if inputs.is_file():
        names += [str(i["topic"]) for i in _read(inputs).get("inputs") or []]
    return list(dict.fromkeys(names + extra.split()))


def main(argv: list[str] | None = None, root: Path = REPO) -> int:
    parser = argparse.ArgumentParser(prog="./mad topic", description="폴더 사이에 주고받는 토픽 목록 (원본: src/<폴더>/topics.yaml)")
    commands = parser.add_subparsers(dest="command", metavar="명령")
    commands.add_parser("list", help="목록 보기 (기본)")
    commands.add_parser("sync", help=f"{DOC} 의 표와 흐름도를 다시 만든다")
    p = commands.add_parser("add", help="토픽 추가")
    p.add_argument("area", metavar="폴더", help="토픽을 내는 src/ 아래 폴더")
    p.add_argument("topic", metavar="토픽", help="예: /planning/goal")
    p.add_argument("type", metavar="타입", help="예: geometry_msgs/PoseStamped")
    p.add_argument("--pub", nargs="+", action="extend", metavar="이름", help="발행하는 노드·폴더 (기본: 폴더 이름)")
    p.add_argument("--sub", nargs="+", action="extend", metavar="이름", help="구독하는 노드·폴더")
    p.add_argument("--rate", metavar="주기", help="예: 20Hz")
    p.add_argument("--note", metavar="설명")
    p.add_argument("--status", choices=STATUSES, help="기본: 초안")
    p.add_argument("--record", choices=("yes", "no", "raw"), default="yes", help="./mad record 녹화: yes(기본) / no / raw(--raw 일 때만)")
    p = commands.add_parser("record", help="녹화할 토픽 이름만 출력 (./mad record 가 쓴다)")
    group = p.add_mutually_exclusive_group()
    group.add_argument("--raw", action="store_true", help="원본 영상·점군도 넣는다")
    group.add_argument("--only", nargs="+", metavar="토픽", help="적은 토픽만 녹화한다")
    args = parser.parse_args(argv)

    try:
        if args.command == "add":
            item = {"topic": args.topic, "type": full_type(args.type)}
            item |= {k: v for k in ("pub", "sub", "rate", "status", "note") if (v := getattr(args, k))}
            if args.record != "yes":
                item["record"] = "raw" if args.record == "raw" else False
            path = add(root, args.area, item)
            print(f"✅ {args.topic} 을 {path.relative_to(root)} 에 추가하고 {DOC} 를 고쳤습니다.")
            if not args.pub and (configs := unmatched_configs(root, args.area, args.topic)):
                print(f"⚠️  {args.topic} 으로 발행하는 설정이 아직 없습니다. 아래 노드가 낼 토픽이면 output_topic 을 맞추세요 (다른 노드가 내면 그대로 둡니다): {', '.join(configs)}")
            if not ros_prefixes() and not args.type.startswith("mad_interfaces/"):
                print(f"ℹ️  여기에는 ROS 가 없어 {full_type(args.type)} 이 있는지 확인하지 못했습니다. 컨테이너의 ./mad test 가 확인합니다.")
            print(f"   융합이 받아야 하면 {FUSION_INPUTS} 에도 추가하세요 (필수 여부·끊김 시간은 받는 쪽이 정한다).")
        elif args.command == "sync":
            before = (root / DOC).read_text(encoding="utf-8")
            sync(root)
            changed = (root / DOC).read_text(encoding="utf-8") != before
            print(f"✅ {DOC} 를 고쳤습니다." if changed else f"✅ {DOC} 는 이미 최신입니다.")
        elif args.command == "record":
            if args.only and (bad := [t for t in args.only if not t.startswith("/")]):
                parser.error(f"토픽은 / 로 시작해야 합니다: {' '.join(bad)}")
            print("\n".join(dict.fromkeys(args.only) if args.only else record_topics(args.raw, os.environ.get("EXTRA_TOPICS", ""), root)))
        else:
            topics = load(root)
            width = max((len(t.topic) for t in topics), default=0)
            for area in dict.fromkeys(t.area for t in topics):
                print(f"src/{area}")
                for t in topics:
                    if t.area == area:
                        print(f"  {t.topic:<{width}}  {t.type.replace('/msg/', '/')}  → {', '.join(t.sub) or '-'}")
    except (ValueError, yaml.YAMLError) as error:
        print(f"❌ {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
