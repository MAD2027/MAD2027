# shellcheck shell=bash
# 틀린 터미널에서 실행했을 때 어디서 다시 할지 알려 준다 (#93). 다른 스크립트가 source 해서 쓴다.
#   MAD_IN_CONTAINER=1 / 0 으로 판정을 덮어쓸 수 있다 (Docker 가 아닌 환경, 검사용).

mad_in_container() {
  case "${MAD_IN_CONTAINER:-}" in
    1) return 0 ;;
    0) return 1 ;;
  esac
  [ -f /.dockerenv ] || [ -f /run/.containerenv ]
}

require_container() {
  mad_in_container && return 0
  {
    echo "❌ 이 명령은 공용 개발 컨테이너 안에서 실행합니다. 지금은 컨테이너 밖(내 PC 의 터미널)입니다."
    echo "   VS Code:  F1 → Dev Containers: Reopen in Container → 터미널 → 새 터미널"
    echo "   터미널:   ./scripts/dev.sh 로 들어간 뒤 같은 명령을 다시 실행"
    echo "   프롬프트가 ubuntu@...:/ws\$ 이면 컨테이너 안입니다."
  } >&2
  exit 1
}

require_host() {
  mad_in_container || return 0
  {
    echo "❌ 이 명령은 내 PC 의 터미널(컨테이너 밖)에서 실행합니다. 지금은 이미 컨테이너 안입니다."
    echo "   컨테이너 안에 계속 있으려면 이 명령은 필요 없습니다. 밖으로 나가려면: exit (VS Code 는 새 우분투 터미널)"
  } >&2
  exit 1
}
