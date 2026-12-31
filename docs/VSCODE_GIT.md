# MAD2027 GitHub 사용법: VS Code 편

흐름은 [README](../README.md) 3장과 같습니다. **이슈 → 브랜치 → 수정·테스트 → 커밋 → push → PR → Squash 병합**

터미널 명령과 VS Code 중 편한 쪽을 쓰면 됩니다. 섞어 써도 됩니다.

## 0. 처음 한 번

1. SSH 키 등록과 저장소 clone 을 먼저 끝냅니다 ([README](../README.md) 2장).
2. VS Code 를 설치합니다. 윈도우는 **윈도우에** 설치하고 확장 **WSL** 을 추가합니다.
3. 저장소 폴더를 엽니다. 윈도우는 **Ubuntu 22.04** 터미널에서 실행합니다.
   ```bash
   cd ~/mad2027
   code .
   ```
4. 윈도우는 왼쪽 아래에 **WSL: Ubuntu-22.04** 가 보이는지 확인합니다. 안 보이면 SSH 키를 못 찾아 push 가 실패합니다.

### git 은 어느 창에서 하나

- **Reopen in Container 를 누르지 않은 창**에서 합니다.
- 빌드·테스트는 같은 창의 터미널(`Ctrl`+`` ` ``)에서 `./mad dev` 로 컨테이너에 들어가 실행합니다.
- 컨테이너 창에서는 SSH 키가 없어 push 가 `Permission denied (publickey)` 로 실패할 수 있습니다. 컨테이너 창에서도 push 하려면 아래 설정을 합니다.

### 컨테이너 창에서도 push 하기 (선택)

SSH 키는 WSL 에만 있습니다. WSL 에서 `ssh-agent` 가 실행 중이면 VS Code 가 컨테이너 창에서도 그 키를 쓸 수 있게 연결해 줍니다. 키 파일은 컨테이너에 복사되지 않습니다.

1. **Ubuntu 22.04** 터미널에서 `code ~/.bashrc` 로 파일을 열고 맨 끝에 붙여 넣은 뒤 저장합니다.
   ```bash
   # ssh-agent 자동 실행: VS Code 컨테이너 창에서 GitHub SSH 키를 쓰기 위함
   if [ -z "$SSH_AUTH_SOCK" ]; then
     export SSH_AUTH_SOCK="$HOME/.ssh/agent.sock"
     ssh-add -l >/dev/null 2>&1
     if [ $? -eq 2 ]; then  # 실행 중인 agent 가 없음
       rm -f "$SSH_AUTH_SOCK"
       ssh-agent -a "$SSH_AUTH_SOCK" >/dev/null
     fi
     ssh-add -l >/dev/null 2>&1 || ssh-add -q "$HOME/.ssh/id_ed25519" </dev/null 2>/dev/null
   fi
   ```
2. VS Code 창을 모두 닫고 컨테이너를 다시 엽니다.
3. 컨테이너 창의 터미널에서 `ssh-add -l` 에 내 키가 나오고 `git fetch` 가 오류 없이 끝나면 성공입니다.

- 원격 주소가 SSH(`git@github.com:...`)여야 합니다. `git remote -v` 로 확인합니다.
- 키에 암호를 걸었다면 WSL 을 새로 켤 때마다 Ubuntu 터미널에서 `ssh-add` 를 직접 실행합니다.
- `./mad dev` 로 들어간 컨테이너에는 적용되지 않습니다. git 은 컨테이너 밖에서 합니다.
- 연결된 동안에는 컨테이너 안의 프로그램도 이 키로 GitHub 에 접속할 수 있습니다.

## 1. 명령어 ↔ VS Code 대응표

**Source Control** 화면은 `Ctrl`+`Shift`+`G` 로 엽니다. `F1` 은 명령 검색창입니다.

| 하는 일 | 터미널 | VS Code |
|---|---|---|
| 바뀐 파일 보기 | `git status` | Source Control 의 **Changes** 목록 |
| 바뀐 내용 보기 | `git diff` | 목록에서 파일 클릭 |
| 담기 | `git add <파일>` | 파일 옆 **+** |
| 커밋 | `git commit -m "..."` | 메시지 입력 → **✓ Commit** |
| 처음 push | `git push -u origin HEAD` | **Publish Branch** |
| 이후 push | `git push` | **…** → **Push** |
| 받기 | `git pull` | **…** → **Pull** |
| 브랜치 이동 | `git switch <브랜치>` | 왼쪽 아래 브랜치 이름 클릭 → 선택 |

**Sync Changes** 버튼은 pull 과 push 를 한 번에 합니다.

## 2. 작업 순서

### ① 이슈 만들기
GitHub 웹 → **Issues** → **New issue** → **작업 / 버그**. **Assignees** 에 나를 지정하고 번호(예: `#12`)를 기억합니다.

### ② 브랜치 만들기
1. Source Control 의 **Changes** 가 비어 있는지 확인합니다.
2. 왼쪽 아래 브랜치 이름 클릭 → `main` 선택.
3. **…** → **Pull**.
4. 브랜치 이름 클릭 → **Create new branch...** → `camera/lane-info` 입력.

이름 규칙: `팀/짧은설명`. 팀은 `camera`, `gps`, `lidar`, `control`, `fusion`, 설명은 영어 소문자와 `-`.

`main` 에서 이미 파일을 고쳤다면 커밋하기 전에 4번만 하면 고친 내용이 새 브랜치로 따라옵니다.

### ③ 수정하고 테스트
왼쪽 아래가 내 브랜치인지 확인하고 코드를 고칩니다. VS Code 터미널에서:

```bash
./mad dev
./mad test camera_lane
exit
```

### ④ 커밋
1. Source Control 에서 파일을 하나씩 눌러 바뀐 내용을 확인합니다.
2. 올릴 파일만 **+** 로 담습니다.
3. 메시지: `camera: 차선 정보 발행 (#12)` (`팀: 내용 (#이슈)`, 공용 영역은 `shared`)
4. **✓ Commit**.

- 아무것도 담지 않고 Commit 하면 "전부 담을까요?"라고 묻습니다. 목록을 확인한 뒤 답합니다.
- 파일 일부만 담기: 비교 화면에서 줄 선택 → 우클릭 → **Stage Selected Ranges**

### ⑤ push
**Publish Branch** 를 누릅니다. 원격 저장소를 물으면 `origin` 을 고릅니다. 그다음 커밋부터는 **Sync Changes** 를 누릅니다.

### ⑥ PR 만들기

**방법 A: 웹**
`github.com/MAD2027/MAD2027` → 위쪽 **Compare & pull request**

**방법 B: VS Code 안에서**
1. 확장 **GitHub Pull Requests** 설치 → **Sign in** (SSH 키와 별개로 한 번 로그인).
2. Source Control 위쪽의 **Create Pull Request** 아이콘 클릭.
3. base `main` ← 내 브랜치인지 확인 → **Create**. 작업 중이면 Draft 로 만듭니다.

본문 양식:

| 칸 | 쓰는 것 |
|---|---|
| 연결된 이슈 | `Closes #12` |
| 변경 내용 | 무엇을 왜 바꿨는지 |
| 테스트 방법 | 실행한 명령과 결과, `./mad test` 통과 체크 |
| 다른 팀 영향 | 바뀐 토픽·메시지. 없으면 "없음" 체크 |

### ⑦ 검사와 병합
1. PR 의 **빌드·테스트** 가 초록색이 될 때까지 기다립니다.
2. 빨간색이면 고치고 → 커밋 → **Sync Changes**. 같은 PR 에 반영됩니다.
3. `This branch is out-of-date` 가 나오면 **Update branch** 를 누르고 검사를 다시 기다립니다. 더 고칠 것이 있으면 VS Code 에서 **Pull** 부터 합니다.
4. 초록색이면 **Squash and merge**.

### ⑧ 정리
1. 브랜치 이름 클릭 → `main`
2. **…** → **Pull**
3. **…** → **Branch** → **Delete Branch...** → 다 쓴 브랜치 선택

"not fully merged" 경고가 나오면 GitHub 에서 병합된 것을 **확인한 뒤** 강제 삭제를 누릅니다 (Squash 병합이라 나오는 경고).

## 3. main 새 내용 받기와 충돌

내 브랜치에서:

1. **…** → **Pull, Push** → **Fetch**
2. **…** → **Branch** → **Merge...** → `origin/main`

충돌이 나면:

1. **Merge Changes** 목록의 파일을 엽니다.
2. **Accept Current**(내 것) / **Accept Incoming**(main 것) / **Accept Both** 중에서 고릅니다.
3. 저장 → **+** → `./mad test` → **✓ Commit** → **Sync Changes**

되돌리려면 터미널에서 `git merge --abort`. 다른 팀 파일이 충돌했으면 그 팀에 먼저 묻습니다.

## 4. 문제가 생기면

| 증상 | 해결 |
|---|---|
| `Permission denied (publickey)` | 왼쪽 아래 **WSL** 표시 확인 → 터미널에서 `ssh -T git@github.com`. 컨테이너 창에서만 실패하면 [ssh-agent 설정](#컨테이너-창에서도-push-하기-선택) |
| `protected branch` 로 거절 | `main` 에서 push 한 것. 새 브랜치를 만들고, 이미 커밋했다면 팀에 문의 |
| 브랜치를 옮길 수 없음 | 먼저 커밋하거나 **…** → **Stash** (꺼낼 때 **Pop Stash**) |
| `divergent branches` | 터미널에서 `git config --global pull.rebase false` |

`git push --force` 는 쓰지 않습니다.

> VS Code 버전과 언어 팩에 따라 메뉴 이름이 조금 다를 수 있습니다. 못 찾으면 `F1` 에서 `Git:` 으로 검색합니다.
