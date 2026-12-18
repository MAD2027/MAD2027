from pathlib import Path

import pytest

from mad_bringup.vehicle import available, load_vehicle, load_vehicle_file

VEHICLE_DIR = Path(__file__).resolve().parent.parent / "config" / "vehicle"
STATIC_TF_DIR = Path(__file__).resolve().parent.parent / "config" / "static_tf"


def test_every_static_tf_vehicle_has_spec():
    # vehicle:= 로 고를 수 있는 차량마다 제원 파일이 있어야 한다
    assert {p.stem for p in STATIC_TF_DIR.glob("*.yaml")} <= set(available(str(VEHICLE_DIR)))


@pytest.mark.parametrize("name", ["scale5", "xe26"])
def test_shipped_vehicle_valid(name):
    v = load_vehicle(name, str(VEHICLE_DIR))
    assert v.name == name
    assert v.body["length"] > v.wheelbase_m  # 차체가 휠베이스보다 길다


def test_scale5_and_xe26_are_different():
    small, real = (load_vehicle(n, str(VEHICLE_DIR)) for n in ("scale5", "xe26"))
    assert small.wheelbase_m == pytest.approx(0.73)
    assert real.wheelbase_m == pytest.approx(1.25)
    assert real.get("mass_kg") is None  # 실측 전


def write(tmp_path, name, text):
    path = tmp_path / f"{name}.yaml"
    path.write_text(text, encoding="utf-8")
    return str(path)


BODY = "body: {length: 1, width: 1, height: 1, rear_overhang: 0.1}\n"


def test_name_must_match_file(tmp_path):
    path = write(tmp_path, "car", "name: other\nwheelbase_m: 1\nmax_steer_rad: 0.3\nmax_speed_mps: 2\n" + BODY)
    with pytest.raises(ValueError, match="파일 이름"):
        load_vehicle_file(path)


def test_required_positive(tmp_path):
    path = write(tmp_path, "car", "name: car\nwheelbase_m: null\nmax_steer_rad: 0.3\nmax_speed_mps: 2\n" + BODY)
    with pytest.raises(ValueError, match="wheelbase_m"):
        load_vehicle_file(path)


def test_body_required(tmp_path):
    path = write(tmp_path, "car", "name: car\nwheelbase_m: 1\nmax_steer_rad: 0.3\nmax_speed_mps: 2\n")
    with pytest.raises(ValueError, match="body"):
        load_vehicle_file(path)


def test_unknown_vehicle(tmp_path):
    with pytest.raises(ValueError, match="쓸 수 있는 값"):
        load_vehicle("nope", str(VEHICLE_DIR))
