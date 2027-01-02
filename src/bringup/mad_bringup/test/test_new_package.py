"""./mad new (templates/new_package.py): 자유로운 폴더·패키지 이름, 프리셋, 안내."""

import ast
import importlib.util
from pathlib import Path

import pytest

from mad_bringup.launch_registry import parse_manifest

SCRIPT = Path(__file__).resolve().parents[4] / "templates" / "new_package.py"
spec = importlib.util.spec_from_file_location("new_package", SCRIPT)
new_package = importlib.util.module_from_spec(spec)
spec.loader.exec_module(new_package)


@pytest.fixture
def root(tmp_path):
    for area in ("camera", "gps", "control"):
        (tmp_path / "src" / area).mkdir(parents=True)
    return tmp_path


@pytest.mark.parametrize("argv", [[], ["gps"]])
def test_missing_arguments_print_korean_usage(argv, capsys):
    assert new_package.main(argv) == 2
    err = capsys.readouterr().err
    assert "사용법: ./mad new <폴더> <패키지>" in err
    assert "예) ./mad new" in err
    for name in ("camera", "gps", "lidar", "control"):
        assert name in err


@pytest.mark.parametrize("area, package", [("planning", "path_planner"), ("camera", "my_node"), ("parking2", "parking2_main")])
def test_any_name_works_and_touches_only_its_folder(root, area, package):
    assert new_package.main([area, package], root) == 0
    made = [p for p in root.rglob("*") if p.is_file()]
    assert made and all(p.is_relative_to(root / "src" / area / package) for p in made)
    for path in made:
        text = path.read_text(encoding="utf-8")
        assert not new_package.re.search(r"@[A-Z_]+@", text), path
        if path.suffix == ".py":
            ast.parse(text)


@pytest.mark.parametrize("preset", new_package.presets())
def test_new_package_does_not_start_by_itself(root, preset):
    folder = new_package.create(root, "planning", "path_planner", preset)
    item = parse_manifest((folder / "package.xml").read_text(encoding="utf-8"), "x")
    assert (item.package, item.area, item.auto) == ("path_planner", "planning", False)
    assert item.hardware == (preset == "control")
    assert (folder / "launch" / item.file).is_file()


def test_tab_completed_path_and_unknown_preset(root, capsys):
    assert new_package.main(["src/camera/", "camera_x"], root) == 0
    assert (root / "src/camera/camera_x/package.xml").is_file()
    assert new_package.main(["camera", "camera_y", "--like", "radar"], root) == 1
    assert "generic" in capsys.readouterr().err


def test_like_uses_other_preset(root):
    assert new_package.main(["parking", "rear_view", "--like", "camera"], root) == 0
    assert "/camera/image_raw" in (root / "src/parking/rear_view/config/parking.yaml").read_text(encoding="utf-8")


def test_typo_of_existing_folder_is_asked_back(root, capsys):
    assert new_package.main(["camra", "camera_lane"], root) == 1
    assert "camera" in capsys.readouterr().err
    assert not (root / "src/camra").exists()
    assert new_package.main(["camra", "camera_lane", "--new-area"], root) == 0


@pytest.mark.parametrize("area, package", [("Camera", "x_y"), ("camera", "내패키지"), ("camera", "a-b"), ("camera", "json"), ("camera", "numpy"), ("camera", "pytest"), ("../x", "abc")])
def test_bad_names_are_rejected(root, area, package):
    before = list(root.rglob("*"))
    assert new_package.main([area, package], root) == 1
    assert list(root.rglob("*")) == before


def test_same_package_name_in_another_folder_is_rejected(root, capsys):
    assert new_package.main(["planning", "path_planner"], root) == 0
    assert new_package.main(["camera", "path_planner"], root) == 1
    assert "src/planning/path_planner" in capsys.readouterr().err


def test_folder_that_moves_the_car_defaults_to_hardware(root, capsys):
    """제어 폴더에 범용 틀로 만들어도 가짜 입력·재생 때 저절로 뜨지 않는 쪽이 기본이다."""
    assert new_package.main(["brake", "brake_board"], root) == 0
    manifest = root / "src/brake/brake_board/package.xml"
    assert "hardware 를 꼭 true" in capsys.readouterr().out
    manifest.write_text(manifest.read_text(encoding="utf-8").replace('hardware="false"/>', 'hardware="true"/>'), encoding="utf-8")
    assert new_package.main(["brake", "brake_tool"], root) == 0
    assert 'hardware="true"/>' in (root / "src/brake/brake_tool/package.xml").read_text(encoding="utf-8")
    assert "표시했습니다 (hardware" in capsys.readouterr().out


def test_shared_folder_gets_a_warning(root, capsys):
    assert new_package.main(["bringup", "my_feature"], root) == 0
    assert "모두가 함께 쓰는 폴더" in capsys.readouterr().out
    assert new_package.main(["planning", "path_planner"], root) == 0
    assert "모두가 함께 쓰는 폴더" not in capsys.readouterr().out


def test_package_cannot_have_the_folder_name(root, capsys):
    assert new_package.main(["brake", "brake"], root) == 1
    assert "brake_node" in capsys.readouterr().err and not (root / "src/brake").exists()
