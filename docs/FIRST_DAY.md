# 첫날: 설치부터 첫 PR 까지 (윈도우 + VS Code)

이 한 쪽만 위에서 아래로 따라 하면 됩니다. 다른 문서는 **오늘 읽지 않아도 됩니다.**
(우분투 노트북은 [DEV_ENV.md](DEV_ENV.md#우분투-노트북) 로 설치한 뒤 3번부터 같습니다.)

> ⚠️ 아직 윈도우 새 노트북에서 처음부터 끝까지 따라 해 본 사람이 없습니다. 막히면 화면을 그대로 팀 채팅에 올리고, 4번의 첫 PR 기록에도 적어 주세요.

**터미널은 세 가지입니다.** 각 단계의 제목에 적힌 곳에서만 입력합니다.

| 이름 | 여는 법 | 모양 |
|---|---|---|
| PowerShell | 시작 메뉴 → PowerShell → **관리자 권한으로 실행** | `PS C:\...>` |
| 우분투 | 시작 메뉴 → **Ubuntu 22.04** | `이름@PC:~$` |
| 컨테이너 | VS Code 메뉴 **터미널 → 새 터미널** (2번을 끝낸 뒤) | `ubuntu@...:/ws$` |

## 0. 시작 전 준비
- GitHub 계정을 만들어 아이디를 관리자에게 알리고, [Organization 초대](https://github.com/orgs/MAD2027/invitation)를 수락합니다.
- 관리자가 나를 **팀(`team-...`)에 넣었는지** 확인합니다 (넣지 않으면 4번에서 올리기가 거절됩니다).
- 관리자에게 **내 팀**과 **ROS_DOMAIN_ID 번호**를 받습니다 ([번호 범위](TEAM_GUIDE.md#ros_domain_id-배정)).
- 충전기를 연결하고, 빠른 와이파이를 씁니다. 약 4GB 를 내려받습니다.

## 1. 설치

**1-1. [PowerShell]** 우분투를 설치하고 **재부팅**합니다. 재부팅 뒤 열리는 우분투 창에서 사용자 이름과 비밀번호를 만듭니다.
```powershell
wsl --install -d Ubuntu-22.04
```

**1-2. 윈도우에** [VS Code](https://code.visualstudio.com/) 를 설치하고, 왼쪽 확장(네모 아이콘)에서 **WSL** 과 **Dev Containers** 를 설치합니다.

**1-3. [우분투]** 자동 설치를 실행합니다. 이름·GitHub 이메일·팀·번호를 묻고, 브라우저가 열리면 화면의 코드를 입력해 승인합니다.
```bash
bash <(curl -fsSL https://raw.githubusercontent.com/MAD2027/MAD2027/main/scripts/installer/setup-host.sh)
```
`✅ 설치 완료` 가 나오면 됩니다. 중간에 멈추면 메시지를 읽고 **같은 명령을 다시** 실행합니다 (끝난 단계는 건너뜁니다).

**1-4. [PowerShell]** 설정이 적용되도록 우분투를 껐다 켭니다. 그다음 우분투를 새로 엽니다.
```powershell
wsl --shutdown
```

## 2. 개발 환경 열기

**[우분투]** VS Code 는 **우분투 터미널에서** 엽니다 (윈도우 시작 메뉴에서 열지 않습니다).
```bash
code ~/mad2027
```
VS Code 오른쪽 아래의 **Reopen in Container** 를 누릅니다 (안 보이면 `F1` → `Dev Containers: Reopen in Container`). 설정을 고르라고 하면 **MAD ROS2 (공용 이미지)** 를 고릅니다. 처음에는 몇 분 걸리고, `✅ 설정 완료` 가 나오면 끝입니다.

## 3. 확인 (두 가지 모두 통과해야 다음으로)

**3-1. [컨테이너]** GitHub 연결. 처음에 `Are you sure ...?` 라고 물으면 `yes`.
```bash
ssh -T git@github.com
```
✅ `Hi <내 아이디>! You've successfully authenticated` → 통과.
❌ `Permission denied` → VS Code 를 모두 닫고, PowerShell 에서 `wsl --shutdown` 을 실행한 뒤, 우분투를 새로 열어 2번부터 다시.

**3-2. [컨테이너]** 빌드·테스트 전체 (몇 분).
```bash
./scripts/check.sh
```
✅ 마지막 줄이 `모든 검사 통과` → 통과.

## 4. 첫 PR (연습이지만 실제로 병합합니다)

**4-1. 번호 찾기**: GitHub 저장소의 **Issues** 에서 `🧹 자잘한 수정 (이번 달)` 이슈의 번호를 확인합니다. 아래의 `83` 을 그 번호로, `hong` 을 내 이름(영문 소문자)으로 바꿉니다.

**4-2. [컨테이너]** 내 작업 갈래(브랜치)를 만듭니다.
```bash
./scripts/start_task.sh docs 83 first-day-hong
```

**4-3.** VS Code 왼쪽 파일 목록에서 `docs` 폴더를 오른쪽 클릭 → **새 파일** → 이름에 `first-day/hong.md` (내 이름). 아래 두 줄을 내 말로 쓰고 저장(`Ctrl+S`)합니다.
```markdown
- 날짜:
- 가장 오래 걸리거나 헷갈린 곳:
```

**4-4. 커밋** (VS Code 버튼)
1. 왼쪽 **소스 제어** 아이콘(갈라진 선 모양)을 누릅니다.
2. `hong.md` 옆의 **+** 를 누릅니다.
3. 위 입력칸에 `첫날 기록 추가` 를 쓰고 **커밋(Commit)** 을 누릅니다. (팀과 이슈 번호는 자동으로 붙어 `docs: 첫날 기록 추가 (#83)` 로 기록됩니다)

**4-5. 올리기**: 같은 자리에 생긴 **게시 브랜치(Publish Branch)** 를 누릅니다.

**4-6. PR 만들기**: [저장소 페이지](https://github.com/MAD2027/MAD2027)를 열고 노란 **Compare & pull request** 를 누릅니다.
- `Closes #` 를 **`Refs #83`** 으로 고칩니다. (`Closes` 로 두면 병합할 때 이번 달 묶음 이슈가 닫혀 버립니다)
- 변경 내용에 한 줄 쓰고, AI 도구 칸은 쓴 것에 체크합니다 (안 썼으면 `사용 안 함`).
- **Create pull request** 를 누릅니다.

**4-7. 병합**: PR 화면에서 `CI 통과` 가 초록색이 되면 **Squash and merge** 를 누릅니다.

**4-8. [컨테이너]** 정리합니다. 이것으로 첫날 끝입니다. 🎉
```bash
git switch main && git pull --ff-only
```

## 5. 막혔을 때

| 증상 | 해결 |
|---|---|
| `ros2: command not found`, `❌ ... 컨테이너 밖` 안내 | 컨테이너가 아닌 곳입니다 → VS Code 의 터미널에서 실행 (`ubuntu@...:/ws$`). 커밋에서 나왔으면 2번의 **Reopen in Container** 부터 |
| 커밋을 눌렀는데 오류 창 | **명령 출력 표시(Show Command Output)** 를 눌러 읽습니다. 파일이 자동으로 고쳐졌으면 **+** 를 다시 누르고 커밋. `커밋 메시지 형식` 이면 4-2 로 브랜치를 만들었는지 확인 |
| 게시/올리기에서 `Permission denied (publickey)` | 3-1 부터 다시 |
| 게시/올리기에서 `Permission to MAD2027/MAD2027.git denied to <아이디>` | 아직 팀에 들어가지 않은 것입니다 → 관리자에게 팀 추가를 요청 (설치 문제가 아님) |
| 3-1 에서 `Connection timed out` | 학교·회사 와이파이가 SSH(22번)를 막은 것입니다 → 휴대폰 핫스팟 등 다른 네트워크에서 다시 하고, 팀 채팅에 알립니다 |
| 4-2 에서 `커밋하지 않은 변경이 있습니다` | 파일을 고치기 전에 브랜치를 만들어야 합니다. 팀 채팅에 문의 |
| 4-6 에서 노란 버튼이 없음 | 저장소의 **Pull requests → New pull request** 에서 내 브랜치를 고릅니다 |
| 그 밖 | 오류 메시지 **전체**를 복사해 팀 채팅이나 이슈에 올립니다 |

**다음에 필요할 때**: 용어와 실습 [BEGINNER.md](BEGINNER.md) · 작업 규칙 [CONTRIBUTING.md](CONTRIBUTING.md) · 설치 상세 [DEV_ENV.md](DEV_ENV.md)

첫날 기록은 [first-day/](first-day/) 폴더에 사람마다 파일 하나씩 쌓입니다 (한 파일을 같이 고치지 않아서 충돌이 나지 않습니다).
