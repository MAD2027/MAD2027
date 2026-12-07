#!/usr/bin/env bash
# 초보자가 처음 쓰는 스크립트를 임시 저장소에서 처음부터 끝까지 실행해 본다 (CI 의 onboarding job 과 같은 스크립트).
#   ./scripts/dev.sh -- ./scripts/ci_onboarding_smoke.sh      # 로컬에서는 공용 컨테이너 안에서
# 현재 작업 폴더(커밋하지 않은 변경 포함)를 임시 폴더로 복사해서 쓰므로 내 작업 폴더는 건드리지 않는다.
#   1) start_task.sh   브랜치 이름이 규칙대로 만들어지는가
#   2) check.sh        스타일 → 빌드 → 테스트 → 아두이노 (전체)
#   3) new_package.sh  python / cpp 새 패키지가 만들어지고, 빌드·테스트·스타일 검사를 통과하는가
set -euo pipefail
cd "$(dirname "$0")/.."
src=$PWD

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
work=$tmp/ws
remote=$tmp/remote.git

step() { printf '\n\033[1m=== %s ===\033[0m\n' "$*"; }
fail() { printf '\033[31m실패: %s\033[0m\n' "$*" >&2; exit 1; }

step "0. 작업 폴더를 임시 저장소로 복사"
mkdir -p "$work"
git ls-files -co --exclude-standard -z | xargs -0 cp --parents -t "$work"
export GIT_AUTHOR_NAME=ci GIT_AUTHOR_EMAIL=ci@example.com GIT_COMMITTER_NAME=ci GIT_COMMITTER_EMAIL=ci@example.com
git init -q --bare "$remote"
cd "$work"
git init -q -b main
git remote add origin "$remote"
git add -A
git -c core.hooksPath=/dev/null commit -q -m "ci smoke base"
git push -q origin main
echo "복사한 파일 수: $(git ls-files | wc -l) ($src → $work)"

step "0-1. 틀린 터미널·빠진 인자 안내 (#93)"
expect_hint() {  # expect_hint <기대 문구> <명령...> : 실패하면서 그 문구를 보여 줘야 한다
  local want=$1 out
  shift
  if out=$("$@" 2>&1); then fail "$* 가 성공했습니다 (안내하고 멈춰야 함)"; fi
  grep -qF -- "$want" <<< "$out" || fail "$* 안내에 '$want' 가 없습니다: $out"
}
for s in check.sh finish_task.sh record_all.sh "new_package.sh camera x"; do
  # shellcheck disable=SC2086
  expect_hint "컨테이너 안에서 실행합니다" env MAD_IN_CONTAINER=0 ./scripts/$s
done
expect_hint "이미 컨테이너 안입니다" env MAD_IN_CONTAINER=1 ./scripts/dev.sh
expect_hint "사용법:" ./scripts/start_task.sh
expect_hint "사용법:" ./scripts/new_package.sh

step "0-2. 저장 시 정리 도구의 버전 = 커밋 검사 버전 (#97)"
same_version() {  # same_version <pip 이름> <pre-commit 저장소 이름>
  local pip hook
  pip=$(sed -n "s/^$1==//p" requirements-dev.txt)
  hook=$(grep -A1 "repo: .*/$2\$" .pre-commit-config.yaml | sed -n 's/^ *rev: v//p')
  [ -n "$pip" ] && [ "$pip" = "$hook" ] || fail "$1 버전이 다릅니다: requirements-dev.txt=$pip, .pre-commit-config.yaml=$hook"
}
same_version ruff ruff-pre-commit
same_version clang-format mirrors-clang-format

step "1. start_task.sh"
./scripts/start_task.sh camera 1 ci-smoke
[ "$(git branch --show-current)" = "camera/1-ci-smoke" ] || fail "start_task.sh 가 camera/1-ci-smoke 브랜치를 만들지 않았습니다"
# 새 브랜치는 upstream 이 없어야 한다 (origin/main 을 따라가면 push / VS Code Publish Branch 가 막힘, #91)
if git rev-parse --abbrev-ref '@{u}' >/dev/null 2>&1; then fail "start_task.sh 브랜치가 upstream 을 갖고 있습니다"; fi
# 처음 올리기(= VS Code 의 Publish Branch) 뒤에는 git push 만으로 올라가야 한다
git -c core.hooksPath=/dev/null commit -q --allow-empty -m "camera: ci smoke (#1)"
git push -q -u origin HEAD
git -c core.hooksPath=/dev/null commit -q --allow-empty -m "camera: ci smoke 2 (#1)"
git -c push.default=simple push -q || fail "두 번째 git push 가 실패했습니다"
[ "$(git rev-parse --abbrev-ref '@{u}')" = "origin/camera/1-ci-smoke" ] || fail "upstream 이 같은 이름의 원격 브랜치가 아닙니다"
# 잘못된 입력은 거절해야 한다 (이름 규칙을 어긴 설명)
if ./scripts/start_task.sh camera 2 "Bad Name" >/dev/null 2>&1; then fail "start_task.sh 가 잘못된 설명을 받아들였습니다"; fi

# 이 저장소의 브랜치/커밋 규칙 검사(no-commit-to-branch 등)는 CI 의 lint job 이 따로 한다.
export SKIP=no-commit-to-branch

step "2. check.sh (전체)"
./scripts/check.sh
for h in pre-commit commit-msg pre-push; do
  grep -q "MAD guard" ".git/hooks/$h" || fail "git 훅 $h 에 컨테이너 밖 안내가 없습니다"
done

step "2-1. 커밋 메시지 자동 채움 (#95)"
expect_subject() {  # expect_subject <쓴 메시지> <기록돼야 하는 제목>
  git commit -q --allow-empty -m "$1" || fail "'$1' 커밋이 막혔습니다"
  [ "$(git log -1 --format=%s)" = "$2" ] || fail "'$1' → '$(git log -1 --format=%s)' (기대: '$2')"
}
expect_subject "차선 계산 추가" "camera: 차선 계산 추가 (#1)"
expect_subject "gps: 좌표 수정" "gps: 좌표 수정 (#1)"
expect_subject "경로 정리 (#7)" "camera: 경로 정리 (#7)"
expect_subject "lidar: 그대로 (#9)" "lidar: 그대로 (#9)"
# 브랜치 이름에서 알 수 없으면(AI 기본 브랜치 등) 지금처럼 막는다
git switch -q -c claude/ci-smoke
if git commit -q --allow-empty -m "형식 없는 메시지" >/dev/null 2>&1; then fail "claude/ 브랜치에서 형식 없는 메시지가 통과했습니다"; fi
git switch -q camera/1-ci-smoke

# shellcheck disable=SC1091
set +u
source "/opt/ros/${ROS_DISTRO}/setup.bash"
source install/setup.bash
set -u

for spec in "camera ci_smoke_py python" "lidar ci_smoke_cpp cpp"; do
  read -r team pkg lang <<< "$spec"
  step "3. new_package.sh $team $pkg $lang"
  ./scripts/new_package.sh "$team" "$pkg" "$lang"
  [ -f "src/$team/$pkg/launch/$team.launch.py" ] || fail "$pkg: 팀 런치 파일이 만들어지지 않았습니다"
  [ -f "src/$team/$pkg/config/$pkg.yaml" ] || fail "$pkg: 파라미터 파일이 만들어지지 않았습니다"
  colcon build --symlink-install --packages-select "$pkg"
  set +u
  source install/setup.bash
  set -u
  colcon test --packages-select "$pkg"
  colcon test-result --verbose --test-result-base "build/$pkg"
  # new_package.sh 가 만든 파일이 첫 커밋에서 스타일 검사(pre-commit)에 걸리지 않는지
  mapfile -t files < <(find "src/$team/$pkg" -type f)
  pre-commit run --files "${files[@]}"
done

step "초보자 경로 검사 통과"
