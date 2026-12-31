"""./mad new 를 인자 없이/덜 넣고 쳤을 때의 안내 (templates/new_package.py)."""

import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[4] / "templates" / "new_package.py"


@pytest.mark.parametrize("argv", [[], ["gps"]])
def test_missing_arguments_print_korean_usage(argv, capsys):
    spec = importlib.util.spec_from_file_location("new_package", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    assert module.main(argv) == 2
    err = capsys.readouterr().err
    assert "사용법: ./mad new <팀> <패키지>" in err
    assert "예) ./mad new" in err
    for team in module.TEAMS:
        assert team in err
