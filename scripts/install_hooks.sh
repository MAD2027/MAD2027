#!/usr/bin/env bash
# git 훅 설치 (pre-commit) + 컨테이너 밖에서 커밋·push 했을 때의 한글 안내 (#93).
#   ./scripts/install_hooks.sh [pre-commit install 옵션]     (setup.sh, check.sh 가 부른다)
# 훅 파일은 저장소 폴더 안(.git/hooks)이라 컨테이너와 내 PC 가 같이 쓴다. 내 PC 에는 pre-commit 이 없어서
# 안내 없이는 "No module named pre_commit" 만 나온다.
set -euo pipefail
cd "$(dirname "$0")/.."

pre-commit install "$@"

python3 - "$(git rev-parse --git-path hooks)" <<'PY'
import sys
from pathlib import Path

GUARD = """# >>> MAD guard >>>
if ! { [ -x "$INSTALL_PYTHON" ] && "$INSTALL_PYTHON" -c 'import pre_commit' 2>/dev/null; } &&
   ! command -v pre-commit >/dev/null; then
    echo '❌ 공용 개발 컨테이너 밖에서 커밋/push 했습니다. 컨테이너 안에서 다시 하세요.' >&2
    echo '   VS Code: F1 → Dev Containers: Reopen in Container 후 다시' >&2
    echo '   터미널:  ./scripts/dev.sh 로 들어간 뒤 다시' >&2
    exit 1
fi
# <<< MAD guard <<<
"""
MARK = "# end templated\n"

for name in ("pre-commit", "commit-msg", "pre-push"):
    hook = Path(sys.argv[1]) / name
    if not hook.is_file():
        continue
    text = hook.read_text(encoding="utf-8")
    if "# >>> MAD guard >>>" in text:
        continue
    if MARK not in text:
        print(f"⚠️  {hook}: pre-commit 훅 모양이 달라 안내를 넣지 못했습니다 (검사는 그대로 동작).")
        continue
    hook.write_text(text.replace(MARK, MARK + "\n" + GUARD, 1), encoding="utf-8")
PY
