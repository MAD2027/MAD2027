import numpy as np
import pytest

from mad_metrics.alignment import Segment, arc_length, load_segments, project, resample_by_s

L_PATH = np.array([[0.0, 0.0], [10.0, 0.0], [10.0, 10.0]])  # 직진 10 m 후 왼쪽으로 10 m


def test_arc_length():
    assert arc_length(L_PATH).tolist() == [0.0, 10.0, 20.0]
    with pytest.raises(ValueError):
        arc_length([[0.0, 0.0]])


def test_project_station_and_side():
    s, lat = project(L_PATH, [[5.0, 1.0], [5.0, -2.0], [9.0, 5.0]])
    assert s[:2] == pytest.approx([5.0, 5.0])
    assert lat[0] == pytest.approx(1.0)  # 진행 방향 왼쪽 +
    assert lat[1] == pytest.approx(-2.0)
    assert s[2] == pytest.approx(15.0)
    assert lat[2] == pytest.approx(1.0)  # 북쪽으로 갈 때 x 가 작으면 왼쪽


def test_resample_by_s_drops_backward_samples():
    s = [0.0, 1.0, 0.9, 2.0]
    v = [0.0, 1.0, 99.0, 2.0]
    out = resample_by_s(s, v, [0.5, 1.5, 3.0])
    assert out[0] == pytest.approx(0.5)
    assert out[1] == pytest.approx(1.5)
    assert np.isnan(out[2])


def test_segment_mask():
    seg = Segment("c1", "curve", 10.0, 20.0)
    assert seg.mask([9.9, 10.0, 19.9, 20.0]).tolist() == [False, True, True, False]


def test_load_segments(tmp_path):
    p = tmp_path / "s.yaml"
    p.write_text("segments:\n  - {name: a, kind: straight, s_start: 0, s_end: 5}\n", encoding="utf-8")
    assert load_segments(str(p)) == [Segment("a", "straight", 0.0, 5.0)]
    p.write_text("segments:\n  - {name: b, s_start: 5, s_end: 5}\n", encoding="utf-8")
    with pytest.raises(ValueError):
        load_segments(str(p))


def test_example_segments_file_is_valid():
    from pathlib import Path

    path = Path(__file__).resolve().parents[1] / "config" / "segments_example.yaml"
    assert len(load_segments(str(path))) == 4
