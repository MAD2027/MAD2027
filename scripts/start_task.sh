#!/usr/bin/env bash
# 이슈 작업 시작: 최신 main 에서 규칙에 맞는 브랜치를 만든다.
#   ./scripts/start_task.sh <팀id> <이슈번호> <짧은-설명>
#   예) ./scripts/start_task.sh camera 12 lane-offset
#       ./scripts/start_task.sh shared 15 lane-info-msg     (공용 영역: 인터페이스/통합 런치 등)
#   팀 id 외 접두사: shared, docs, chore, hotfix (.github/workflows/pr-automation.yml 의 브랜치 규칙과 같음)
set -euo pipefail
cd "$(dirname "$0")/.."

if [ $# -lt 3 ]; then
  echo "사용법: ./scripts/start_task.sh <팀id> <이슈번호> <짧은-설명(영문 소문자, 하이픈)>"
  echo "예)     ./scripts/start_task.sh camera 12 lane-offset"
  echo "        ./scripts/start_task.sh docs 83 fix-typo        (작은 변경: 그 달의 묶음 이슈 번호)"
  echo "팀 id:  $(python3 scripts/teams.py list 2>/dev/null | tr '\n' ' ')shared docs chore hotfix"
  exit 1
fi
team=$1; issue=$2; desc=$3
prefixes=$(python3 scripts/teams.py list; printf '%s\n' shared docs chore hotfix)
if ! grep -qx "$team" <<< "$prefixes"; then
  echo "알 수 없는 팀/접두사: $team"; echo "$prefixes"; exit 1
fi
if ! [[ "$issue" =~ ^[0-9]+$ && "$desc" =~ ^[a-z0-9._-]+$ ]]; then
  echo "이슈 번호는 숫자, 설명은 영문 소문자/숫자/하이픈만: $issue $desc"; exit 1
fi
branch="$team/$issue-$desc"

if [ -n "$(git status --porcelain)" ]; then
  echo "커밋하지 않은 변경이 있습니다. 먼저 커밋하거나 git stash 하세요."; exit 1
fi
git fetch origin main
# --no-track: upstream 을 origin/main 으로 두면 git push 가 "upstream 이름이 다르다" 며 실패하고,
# VS Code 가 "Publish Branch" 대신 "Sync Changes" 를 보여 준다 (#91)
git switch -c "$branch" --no-track origin/main
echo "✅ $branch 브랜치에서 작업을 시작하세요. 첫 push 후 Draft PR 을 열면 팀원이 진행 상황을 볼 수 있습니다."
