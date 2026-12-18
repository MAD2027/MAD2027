import pytest

from mad_bringup.resources import (
    OK,
    WARN,
    Resources,
    existing_parent,
    free_gb,
    judge,
    max_temp_c,
    parse_load,
    parse_mem_used,
)

MEMINFO = "MemTotal:       16000000 kB\nMemFree:         1000000 kB\nMemAvailable:    4000000 kB\n"


def test_parse_load_and_mem():
    assert parse_load("6.00 5.0 4.0 2/300 1234\n", 12) == pytest.approx(0.5)
    assert parse_mem_used(MEMINFO) == pytest.approx(0.75)
    assert parse_mem_used("MemTotal: 0 kB\n") is None


def test_max_temp(tmp_path):
    for i, value in enumerate(["45000", "61500", "garbage"]):
        zone = tmp_path / f"thermal_zone{i}"
        zone.mkdir()
        (zone / "temp").write_text(value, encoding="ascii")
    assert max_temp_c(str(tmp_path)) == pytest.approx(61.5)
    assert max_temp_c(str(tmp_path / "none")) is None


def test_free_gb_on_missing_folder(tmp_path):
    missing = tmp_path / "bags" / "not_yet"
    assert existing_parent(str(missing)) == str(tmp_path)
    assert free_gb(str(missing)) > 0


def test_judge_ok_and_warnings():
    level, text = judge(Resources(free_gb=300, temp_c=50, load=0.3, mem_used=0.4), 100, 85)
    assert level == OK and "녹화 공간 300GB" in text
    level, text = judge(Resources(free_gb=80, temp_c=90), 100, 85)
    assert level == WARN
    assert text.startswith("녹화 공간 80GB < 100GB") and "온도 90°C" in text
    assert judge(Resources(), 100, 85) == (OK, "정보 없음")
