import csv

from mad_metrics.cli import append_csv, parse_conditions


def test_append_csv_adds_columns(tmp_path):
    path = str(tmp_path / "runs.csv")
    append_csv(path, {"bag": "a", "cte_rms": 0.1})
    append_csv(path, {"bag": "b", "cte_rms": 0.2, "source": "sim"})
    with open(path, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert [r["bag"] for r in rows] == ["a", "b"]
    assert rows[0]["source"] == "" and rows[1]["source"] == "sim"


def test_parse_conditions():
    assert parse_conditions(["source=real", "target_kmh = 20"]) == {"source": "real", "target_kmh": "20"}
