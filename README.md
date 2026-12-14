# MAD 자율주행

ROS 2 Humble(Ubuntu 22.04) + Python/C++ + 아두이노 자율주행 프로젝트. 카메라·GPS·라이다·제어 4개 팀이 저장소 하나에서 함께 개발합니다.

- 차량: **Jetson AGX Orin**(arm64)에 ROS 2 를 직접 설치해서 실행합니다.
- 노트북(우분투, 윈도우 WSL2): **개발 컨테이너** 안에서 개발합니다. 모두 같은 이미지를 받으므로 환경이 같습니다.
- 외울 명령은 `./mad` 하나입니다.

```
./mad dev               개발 컨테이너에 들어간다 (노트북, 내 PC 터미널에서)
./mad build [패키지]    빌드 (패키지를 주면 그 패키지와 의존 패키지만)
./mad test [패키지]     빌드 후 테스트, 결과 요약
./mad run [이름]        실행. 기본은 전체 시스템 (mad_bringup/launch/<이름>.launch.py)
./mad record [이름]     공통 토픽을 bags/ 에 mcap 으로 녹화
```

`dev` 는 내 PC 터미널에서, 나머지는 컨테이너 안이나 Orin 에서 실행합니다. 잘못된 곳에서 실행하면 어디서 하라고 알려 줍니다.

---

## 1. 설치

처음 한 번만 합니다. 이미지 받는 데 시간이 걸리니 빠른 네트워크에서 하세요.

### 우분투 22.04 노트북

```bash
sudo apt update && sudo apt install -y git curl
curl -fsSL https://get.docker.com | sh
sudo usermod -aG docker $USER
```

로그아웃 후 다시 로그인하고 `docker run hello-world` 가 되는지 확인합니다.

### 윈도우 10/11 노트북 (WSL2)

1. PowerShell 을 관리자 권한으로 열고 `wsl --install -d Ubuntu-22.04` → 재부팅 → 우분투 창에서 사용자 이름·비밀번호를 만듭니다.
2. [Docker Desktop](https://www.docker.com/products/docker-desktop/) 을 설치하고 Settings → Resources → WSL Integration 에서 **Ubuntu-22.04** 를 켭니다.
3. 이후 명령은 모두 시작 메뉴의 **Ubuntu 22.04** 터미널에서 합니다. 저장소는 반드시 리눅스 홈(`~`)에 받습니다. `C:\`(`/mnt/c`) 아래에 받으면 매우 느립니다.
   ```bash
   git config --global core.autocrlf input
   ```
4. (선택) 다른 PC·차량과 토픽을 주고받으려면 `%UserProfile%\.wslconfig` 에 아래를 넣고 PowerShell 에서 `wsl --shutdown` (Windows 11 22H2 이상).
   ```ini
   [wsl2]
   networkingMode=mirrored
   ```

### NVIDIA GPU 가 있는 노트북 (선택)

GPU 를 컨테이너에서 쓰려면 우분투는 [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html) 을 설치합니다. 윈도우는 NVIDIA 드라이버와 Docker Desktop 만 있으면 됩니다. 설치되어 있으면 `./mad dev` 가 GPU 를 자동으로 연결합니다.

### Jetson AGX Orin (차량)

Orin 은 컨테이너를 쓰지 않습니다. JetPack 6(Ubuntu 22.04)을 설치한 뒤:

```bash
git clone https://github.com/MAD2027/MAD2027.git ~/mad2027
cd ~/mad2027
./orin/setup_orin.sh
```

설치 후에는 노트북의 컨테이너 안과 똑같이 `./mad build`, `./mad run` 을 씁니다.

---

## 2. 저장소 받기와 첫 빌드 (노트북)

GitHub 에 push 하려면 SSH 키를 등록합니다 (PC 마다 한 번).

```bash
git config --global user.name "홍길동"
git config --global user.email "github-가입-이메일"
ssh-keygen -t ed25519            # 질문에는 모두 Enter
cat ~/.ssh/id_ed25519.pub        # 출력된 한 줄을 GitHub → Settings → SSH and GPG keys → New SSH key 에 붙여 넣기
```

저장소를 받고 ROS 번호(ROS_DOMAIN_ID)를 정합니다. 같은 와이파이의 다른 사람과 토픽이 섞이지 않도록 사람마다 다른 번호를 씁니다.

```bash
git clone git@github.com:MAD2027/MAD2027.git ~/mad2027
cd ~/mad2027
echo 'export ROS_DOMAIN_ID=12' >> ~/.bashrc && source ~/.bashrc
```

| ROS_DOMAIN_ID | 누가 |
|---|---|
| `0` | 실제 차량, 여러 명이 함께 하는 통합 테스트 |
| `10~19` / `20~29` / `30~39` / `40~49` | 카메라 / GPS / 라이다 / 제어 팀 개인 (팀 안에서 겹치지 않게) |
| `50~59` | 융합 작업 |

컨테이너에 들어가서 빌드·테스트합니다.

```bash
./mad dev        # 처음에는 이미지(수 GB)를 받는다. 프롬프트가 ubuntu@mad-dev:/ws$ 로 바뀌면 컨테이너 안
./mad build
./mad test       # "✅ 테스트 통과" 가 나오면 준비 끝
./mad run        # 전체 시스템 실행 (Ctrl+C 로 종료)
exit             # 컨테이너에서 나가기
```

- 터미널을 하나 더 열어 `./mad dev` 를 다시 실행하면 같은 컨테이너에 들어갑니다 (예: 한쪽은 `./mad run`, 다른 쪽은 `ros2 topic list`).
- 저장소 폴더는 컨테이너 안의 `/ws` 와 같은 폴더입니다. 코드는 내 PC 의 편집기로 고치고, git 도 내 PC 터미널에서 합니다.
- USB 장치(센서, 아두이노)와 화면(rviz2)은 자동으로 연결됩니다.
- VS Code 를 쓰면 저장소 폴더를 열고 `F1` → **Dev Containers: Reopen in Container** 로도 같은 컨테이너 환경을 씁니다.

---

## 3. 작업 흐름: 이슈 → 브랜치 → PR → main

```bash
# 1) GitHub 에서 이슈를 만든다 (예: #12). Assignees 에 나를 지정
# 2) 최신 main 에서 브랜치를 만든다. 이름은 팀/짧은설명
git switch main && git pull
git switch -c camera/lane-info
# 3) 코드를 고치고 컨테이너 안에서 확인
./mad test camera_lane
# 4) 커밋하고 올린다 (내 PC 터미널)
git add -A && git commit -m "camera: 차선 정보 발행 (#12)"
git push -u origin HEAD
# 5) 출력된 링크로 PR 을 만들고 양식을 채운다
```

### 브랜치 만들기 (2단계 자세히)

브랜치는 **내 PC 터미널(컨테이너 밖)** 에서 만듭니다. 프롬프트가 `ubuntu@mad-dev:/ws$` 이면 컨테이너 안이므로 `exit` 로 나옵니다. 코드 수정과 `./mad test` 는 브랜치를 만든 뒤에 합니다.

```bash
# ① 저장소 폴더로 이동 (2장에서 받은 위치)
cd ~/mad2027

# ② 작업 중이던 변경이 없는지 확인. "nothing to commit, working tree clean" 이 나와야 한다
git status

# ③ main 으로 이동해서 GitHub 의 최신 내용을 받는다
git switch main
git pull

# ④ 새 브랜치를 만들고 바로 그 브랜치로 이동한다 (이름: 팀/짧은설명)
git switch -c camera/lane-info

# ⑤ 지금 어느 브랜치인지 확인한다. camera/lane-info 가 나오면 성공
git branch --show-current
```

- **이름 규칙**: `팀/짧은설명`. 팀은 `camera`, `gps`, `lidar`, `control`, `fusion` 중 하나, 설명은 영어 소문자와 `-` 로 짧게 씁니다. 예: `gps/ntrip-reconnect`, `control/pid-gain`. 이슈 번호는 브랜치 이름이 아니라 커밋 메시지(`... (#12)`)에 씁니다.
- 브랜치는 **내 PC 에만** 만들어집니다. GitHub 에는 4단계 `git push -u origin HEAD` 를 할 때 올라갑니다.
- ②에서 바꾼 파일이 남아 있다고 나오면, 이전 작업을 먼저 커밋하거나 `git stash` 로 치워 둔 뒤 진행합니다. 잘 모르겠으면 팀원에게 묻습니다.
- 이미 만든 브랜치로 돌아갈 때는 `-c` 없이 `git switch camera/lane-info` 입니다.
- `main` 에서 바로 고치고 커밋하지 않습니다. 실수로 `main` 에서 파일을 고쳤다면 커밋하기 전에 `git switch -c 팀/짧은설명` 을 실행하면 고친 내용이 그대로 새 브랜치로 따라옵니다.

- `main` 에는 PR 로만 병합합니다. CI(**빌드·테스트**)가 통과해야 병합할 수 있습니다. 다른 팀원 리뷰는 필수가 아닙니다.
- 작업이 하루를 넘기면 매일 main 을 받아 둡니다: `git pull origin main`
- 다른 팀에 보내는 토픽·메시지가 생기거나 바뀌면 PR 에 적습니다. 팀 간 메시지는 [docs/INTERFACES.md](docs/INTERFACES.md), 융합·통합 절차는 [docs/INTEGRATION.md](docs/INTEGRATION.md).
- 버전 표시가 필요하면 사람이 태그를 답니다: `git tag v0.1.0 && git push origin v0.1.0`

---

## 4. 저장소 구조

```
mad                      유일한 명령 스크립트
docker/Dockerfile        노트북용 개발 이미지 (GitHub 이 만들어 ghcr.io/mad2027/mad-dev:humble 에 올림)
orin/setup_orin.sh       Orin 설치 스크립트
requirements.txt         pip 패키지 (버전 고정, 노트북·Orin 공통)
src/camera|gps|lidar|control/   팀별 ROS 2 패키지
src/fusion/              센서 융합·판단 (4팀 공동)
src/interfaces/          팀 간 공용 메시지 (mad_interfaces)
src/bringup/             통합 런치, 노드 상태 감시 (mad_bringup)
firmware/arduino/        아두이노 스케치
CLAUDE.md                AI 코딩 도구 지침
```

의존성을 추가할 때는 apt·ROS 패키지는 그 패키지의 `package.xml`, pip 패키지는 `requirements.txt` 에 `이름==버전` 으로 적습니다. main 에 병합되면 새 이미지가 만들어지고 다음 `./mad dev` 때 자동으로 받습니다.

## 5. 문제가 생기면

| 증상 | 해결 |
|---|---|
| `permission denied ... docker.sock` | `sudo usermod -aG docker $USER` 후 로그아웃·로그인 |
| `./mad build` 가 "컨테이너 안에서 실행" 이라고 함 | 먼저 `./mad dev` 로 들어간다 |
| 다른 사람 토픽이 보임 | `echo $ROS_DOMAIN_ID` 를 확인하고 내 번호로 바꾼 뒤 컨테이너를 다시 연다 |
| rviz2 화면이 안 뜸 (우분투) | 내 PC 터미널에서 `xhost +local:` 후 `./mad dev` |
| 이상하게 빌드가 꼬임 | 컨테이너 안에서 `rm -rf build install log` 후 `./mad build` |
