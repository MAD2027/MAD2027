# MAD 자율주행

ROS 2 Humble(Ubuntu 22.04) + Python/C++ + 아두이노 자율주행 프로젝트. 카메라·GPS·라이다·제어 4개 팀이 저장소 하나에서 함께 개발합니다.

- 차량: **Jetson AGX Orin**(arm64)에 ROS 2 를 직접 설치해서 실행합니다.
- 노트북(우분투, 윈도우 WSL2): **개발 컨테이너** 안에서 개발합니다. 모두 같은 이미지를 받으므로 환경이 같습니다.
- 외울 명령은 `./mad` 하나입니다.

```
./mad dev               개발 컨테이너에 들어간다 (노트북, 내 PC 터미널에서)
./mad new <폴더> <패키지>  새 패키지 만들기 (노드·런치·설정·테스트가 들어 있어 바로 실행된다. 없던 폴더도 된다)
./mad topic             폴더 사이의 토픽 목록 보기, 추가 (./mad topic add)
./mad build [패키지]    빌드 (패키지를 주면 그 패키지와 의존 패키지만)
./mad test [패키지]     빌드 후 테스트, 결과 요약
./mad run [이름]        실행. 이름이 없으면 전체, 폴더나 패키지 이름을 적으면 그것만
./mad record [이름]     공통 토픽을 bags/ 에 mcap 으로 녹화
                        --only 토픽... 을 붙이면 적은 토픽만 녹화 (예: ./mad record test --only /gps/fix)
./mad check             런치 전 하드웨어 점검 (센서 연결, GPS RTK 상태 등)
./mad devices           센서 장치 설정 설치 (처음 한 번)
```

`dev`·`devices` 는 내 PC 터미널(또는 Orin)에서, `new`·`topic`·`check` 는 어디서나, 나머지는 컨테이너 안이나 Orin 에서 실행합니다. 잘못된 곳에서 실행하면 어디서 하라고 알려 줍니다.

---

## 1. 설치

처음 한 번만 합니다. 이미지 받는 데 시간이 걸리니 빠른 네트워크에서 하세요. 아래 우분투·윈도우 설치 명령(`apt`, `curl`, `wsl`, `git config`)은 어느 폴더에서 실행해도 됩니다.

### 우분투 22.04 노트북

```bash
sudo apt update && sudo apt install -y git curl
curl -fsSL https://get.docker.com | sh
sudo usermod -aG docker $USER
```

로그아웃 후 다시 로그인하고 `docker run hello-world` 가 되는지 확인합니다.

### 윈도우 10/11 노트북 (WSL2)

1. PowerShell 을 관리자 권한으로 열고 `wsl --install -d Ubuntu-22.04` → 재부팅 → 우분투 창에서 사용자 이름·비밀번호를 만듭니다.

   > ⚠️ **막혔을 때 (새 PC 에서 흔함)**: 윈도우에 들어 있는 WSL 이 오래된 버전이면 `잘못된 배포 이름: 'Ubuntu-22.04'` 오류가 나거나, `wsl --update` 가 업데이트 없이 도움말만 출력합니다. 이때는 WSL 부터 최신으로 설치합니다.
   >
   > ```powershell
   > wsl --install --no-distribution --web-download
   > ```
   >
   > - 설치율이 `0.0%` 에서 몇 분째 멈추면 `Ctrl+C` 로 끊고 위 명령(`--web-download`)을 다시 실행합니다. 그래도 안 되면 [WSL 릴리스 페이지](https://github.com/microsoft/WSL/releases/latest)에서 `wsl.<버전>.x64.msi` 를 받아 직접 설치합니다.
   > - 설치 후 **재부팅**하고 `wsl --update` → `wsl --list --online` 으로 `Ubuntu-22.04` 가 목록에 있는지 확인한 뒤 `wsl --install -d Ubuntu-22.04` 를 다시 실행합니다.
   > - 학교·회사 네트워크나 VPN 이 Microsoft 서버를 막으면 멈출 수 있으니 휴대폰 핫스팟으로 바꿔 보세요. BIOS 에서 가상화(Intel VT-x / AMD SVM)가 켜져 있어야 하고, 윈도우 10 은 버전 2004(빌드 19041) 이상이어야 합니다.
   > - 그래도 안 되면 Microsoft Store 에서 **Ubuntu 22.04.5 LTS** 를 직접 설치해도 됩니다.
2. [Docker Desktop](https://www.docker.com/products/docker-desktop/) 을 설치하고 Settings → WSL integration 에서 **Ubuntu-22.04** 를 켭니다. (예전 버전은 Settings → Resources → WSL Integration)

   > ⚠️ **주의**: Settings → General → **Start Docker Desktop when you sign in to your computer** 도 켭니다. 꺼져 있으면 VS Code 가 Docker 보다 먼저 열려 개발 컨테이너 연결에 실패합니다. 이 설정은 윈도우 PC 마다 직접 켜야 합니다 (컨테이너 이미지에는 담을 수 없습니다). 로그인 직후에는 Docker 가 다 켜진 뒤 VS Code 를 여세요. Docker Desktop 이 꺼져 있으면 VS Code 가 대신 켜게 두지 말고 **시작 메뉴에서 직접** 켜세요. VS Code 가 켠 Docker 는 VS Code 창을 닫을 때 함께 꺼질 수 있습니다.

3. 이후 명령은 모두 시작 메뉴의 **Ubuntu 22.04** 터미널에서 합니다. 저장소는 반드시 리눅스 홈(`~`)에 받습니다. `C:\`(`/mnt/c`) 아래에 받으면 매우 느립니다.
   ```bash
   git config --global core.autocrlf input
   ```
4. (선택) 다른 PC·차량과 토픽을 주고받으려면 `%UserProfile%\.wslconfig` 에 아래를 넣고 PowerShell 에서 `wsl --shutdown` (Windows 11 22H2 이상).
   ```ini
   [wsl2]
   networkingMode=mirrored
   ```
5. (선택) WSL 이 메모리를 너무 많이 쓰면 상한을 정합니다. 정하지 않으면 PC 메모리의 50% 까지 쓸 수 있습니다. `%UserProfile%\.wslconfig` 의 `[wsl2]` 아래에 한 줄을 넣습니다 (4번에서 만든 `[wsl2]` 가 있으면 그 아래에).
   ```ini
   [wsl2]
   memory=8GB
   ```

   - 적용: 작업을 저장하고 Docker Desktop 을 종료한 뒤 PowerShell 에서 `wsl --shutdown`. 열려 있는 WSL 터미널과 컨테이너가 모두 종료됩니다.
   - 32GB 노트북에서 VS Code C++ 색인과 빌드·테스트가 겹쳤을 때 5.3GB 까지 썼습니다. 6GB 이하로 낮추면 느려지거나 빌드가 중단될 수 있습니다.
   - 작업이 끝난 뒤 같은 방법으로 종료하면 WSL 이 쓰던 메모리가 바로 반환됩니다.

### NVIDIA GPU 가 있는 노트북 (선택)

GPU 를 컨테이너에서 쓰려면 우분투는 [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html) 을 설치합니다. 윈도우는 NVIDIA 드라이버와 Docker Desktop 만 있으면 됩니다. 설치되어 있으면 `./mad dev` 가 GPU 를 자동으로 연결합니다.

윈도우(WSL)에서 rviz2 가 GPU 로 그려지는지 확인하려면, 컨테이너에서 `rviz2` 를 켜 둔 채 다른 컨테이너 터미널에서 실행합니다. `1` 이상이면 GPU, `0` 이면 CPU 입니다.

```bash
grep -c libd3d12 /proc/$(pgrep -x rviz2)/maps
```

내장 GPU 와 NVIDIA GPU 가 둘 다 있으면 내장 GPU 로 그릴 수 있습니다. NVIDIA 를 쓰려면 **Ubuntu 22.04** 터미널에서 아래를 실행하고 컨테이너를 새로 만듭니다 (`./mad dev` 는 모두 나갔다가 다시 실행, VS Code 는 창을 모두 닫고 다시 연 뒤 `F1` → **Dev Containers: Rebuild Container**).

```bash
echo 'export MESA_D3D12_DEFAULT_ADAPTER_NAME=NVIDIA' >> ~/.bashrc && source ~/.bashrc
```

### Jetson AGX Orin (차량)

Orin 은 컨테이너를 쓰지 않습니다. JetPack 6(Ubuntu 22.04)을 설치한 뒤:

```bash
git clone https://github.com/MAD2027/MAD2027.git ~/mad2027
cd ~/mad2027
./orin/setup_orin.sh
```

> ⚠️ **준비 중**: `orin/setup_orin.sh` 는 아직 main 에 없습니다. Orin 실기 확인 뒤 [PR #110](https://github.com/MAD2027/MAD2027/pull/110) 으로 들어올 예정입니다 ([#118](https://github.com/MAD2027/MAD2027/issues/118)). 그 전에는 위 마지막 줄이 `No such file or directory` 로 실패하니, Orin 설치는 담당자에게 문의하세요.

설치 후에는 노트북의 컨테이너 안과 똑같이 `./mad build`, `./mad run` 을 씁니다 (`~/mad2027` 에서).

### 센서 장치 설정 (센서를 꽂을 컴퓨터만, 처음 한 번)

Orin, 그리고 센서를 직접 꽂아 시험할 우분투 노트북에서 **내 PC 터미널**(컨테이너 밖)로 실행합니다. 저장소를 받은 뒤(노트북은 2장, Orin 은 위의 `git clone`) 실행합니다.

```bash
cd ~/mad2027                       # 저장소 폴더
./mad devices                      # 라이다를 꽂지 않는 컴퓨터
./mad devices --lidar-iface eno1   # 라이다(Ouster) 유선 LAN 고정 IP 도 설정. LAN 이름은 ip -br link 로 확인
```

- USB 센서에 고정 이름을 붙입니다: `/dev/gps`(u-blox), `/dev/imu`(iAHRS), `/dev/camera`(See3CAM_CU31). `/dev/ttyACM0` 같은 번호는 꽂는 순서에 따라 바뀌므로 코드·설정에는 고정 이름을 씁니다. 규칙 파일: `orin/devices/99-mad-sensors.rules`
- 카메라 원본 영상(한 장 4 MB)이 유실되지 않도록 수신 버퍼를 늘립니다 (`orin/devices/60-mad-dds.conf`).
- 장치 권한 그룹(dialout, video)에 넣습니다. 로그아웃 후 다시 로그인해야 적용됩니다.
- 라이다: 센서 192.168.6.11, PC 192.168.6.100/24 (2026 라이다 백서).
- 다른 센서를 쓰면 `lsusb` 로 VID:PID 를 확인해 규칙 파일에 한 줄 추가하는 PR 을 올립니다.
- 컨테이너는 내 PC 의 `/dev` 를 그대로 쓰므로 컨테이너 안에서는 따로 설정하지 않습니다. 윈도우(WSL2)는 USB 장치를 usbipd 로 연결해야 하고 고정 이름이 만들어지지 않을 수 있습니다.

---

## 2. 저장소 받기와 첫 빌드 (노트북)

GitHub 에 push 하려면 SSH 키를 등록합니다 (PC 마다 한 번). 내 PC 터미널(윈도우는 **Ubuntu 22.04**)의 어느 폴더에서 실행해도 됩니다.

```bash
git config --global user.name "홍길동"
git config --global user.email "github-가입-이메일"
git config --global pull.rebase false   # git pull 이 "divergent branches" 오류 없이 병합하도록
ssh-keygen -t ed25519            # 질문에는 모두 Enter
cat ~/.ssh/id_ed25519.pub        # 출력된 한 줄을 GitHub → Settings → SSH and GPG keys → New SSH key 에 붙여 넣기
ssh -T git@github.com            # 처음 묻는 질문에 yes. "Hi <내아이디>!" 가 나오면 성공
```

GitHub 아이디를 팀장에게 알려 저장소(MAD2027/MAD2027)에 초대를 받아야 push 할 수 있습니다. 초대 메일의 **Accept** 를 누릅니다.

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
cd ~/mad2027     # 내 PC 터미널, 저장소 폴더에서 시작
./mad dev        # 처음에는 이미지(수 GB)를 받는다. 프롬프트가 ubuntu@mad-dev:/ws$ 로 바뀌면 컨테이너 안
./mad build
./mad test       # "✅ 테스트 통과" 가 나오면 준비 끝
./mad run        # 전체 시스템 실행 (Ctrl+C 로 종료). 센서·보드가 없으면 "보드 미연결", "입력 없음/지연" 이 계속 나오는 것이 정상
exit             # 컨테이너에서 나가기
```

- 터미널을 하나 더 열어 `./mad dev` 를 다시 실행하면 같은 컨테이너에 들어갑니다 (예: 한쪽은 `./mad run`, 다른 쪽은 `ros2 topic list`).
- 저장소 폴더는 컨테이너 안의 `/ws` 와 같은 폴더입니다. 코드는 내 PC 의 편집기로 고치고, git 도 내 PC 터미널에서 합니다.
- USB 장치(센서, 아두이노)와 화면(rviz2)은 자동으로 연결됩니다.
- VS Code 를 쓰면 저장소 폴더를 열고 `F1` → **Dev Containers: Reopen in Container** 로도 같은 컨테이너 환경을 씁니다.

---

## 3. 작업 흐름: 이슈 → 브랜치 → PR → main

터미널 대신 VS Code 버튼으로 하는 방법은 [docs/VSCODE_GIT.md](docs/VSCODE_GIT.md) 를 보세요.

```bash
# 1) GitHub 에서 이슈를 만든다 (예: #12). Assignees 에 나를 지정
# 2) 최신 main 에서 브랜치를 만든다. 이름은 팀/짧은설명 (내 PC 터미널)
cd ~/mad2027
git switch main && git pull
git switch -c camera/lane-info
# 3) 코드를 고치고 컨테이너 안(/ws)에서 확인
./mad test camera_lane
# 4) 커밋하고 올린다 (내 PC 터미널, ~/mad2027)
git add -A && git commit -m "camera: 차선 정보 발행 (#12)"
git push -u origin HEAD
# 5) 출력된 링크로 PR 을 만들고 양식을 채운다
```

위 명령의 `camera_lane`, `camera/lane-info`, `#12` 는 예시입니다. 내 패키지 이름·브랜치·이슈 번호로 바꿔 씁니다. 아래는 단계별 자세한 설명입니다.

**터미널은 두 개를 띄워 두면 편합니다.**

| 터미널 | 프롬프트 | 하는 일 |
|---|---|---|
| 내 PC 터미널 | `이름@내PC:~/mad2027$` | git (브랜치, 커밋, push), 편집기 열기 |
| 컨테이너 터미널 (`./mad dev`) | `ubuntu@mad-dev:/ws$` | `./mad build`, `./mad test`, `./mad run`, `ros2 ...` |

두 터미널은 같은 폴더를 보므로, PC 편집기에서 저장한 내용이 컨테이너에 바로 보입니다.

**차를 움직이는 런치는 `Ctrl+C` 로 끝낸 뒤 창을 닫습니다.** 제어 노드는 창 닫힘(SIGHUP)을 받으면 정지 명령(중립)을 보내고 끝나지만, 창을 연 방식에 따라서는 닫힘이 노드까지 가지 않거나 컨테이너가 먼저 사라져 보드 워치독에만 의존할 수 있기 때문입니다.

- `./mad dev` 로 연 **둘째 창부터**: 창을 닫으면 그 창에서 실행하던 것이 함께 끝납니다. `nohup`·`setsid` 로 띄운 것은 남습니다.
- 컨테이너를 띄운 **첫 창**: 닫으면 컨테이너가 사라져, `nohup` 으로 띄운 것과 다른 창에서 실행하던 것까지 모두 끝납니다. 녹화를 걸어 둔 동안에는 첫 창을 닫지 않습니다.
- `docker exec` 를 직접 쓴 터미널, 편집기의 컨테이너 연결 터미널: 창을 닫아도 런치가 계속 돌 수 있습니다.
- `docker stop`: `./mad dev` 로 띄운 컨테이너는 안에서 도는 것에 종료 신호를 먼저 보내, 제어 노드가 중립을 보내고 끝납니다 (이 기능이 생기기 전에 띄운 컨테이너는 다시 띄워야 합니다). 그래도 차를 세우는 방법으로 쓰지 않습니다.
- **`docker kill`, `docker rm -f`, 전원 차단은 중립 없이 끊깁니다.** 보드 워치독과 비상정지에만 의존합니다. VS Code 개발 컨테이너(`F1` → Reopen in Container)에는 `docker stop` 대비 기능이 없습니다.

**명령은 저장소 폴더에서 실행합니다.**

- **내 PC 터미널**: 윈도우는 **Ubuntu 22.04** 터미널입니다 (PowerShell 이 아닙니다). 먼저 `cd ~/mad2027` 로 이동합니다. 다른 위치에 받았다면 그 폴더로 이동합니다.
- **컨테이너 터미널**: 저장소 폴더는 `/ws` 입니다. 다른 폴더로 옮겼다면 `cd /ws` 로 돌아옵니다.
- `not a git repository` 나 `./mad: No such file or directory` 가 나오면 폴더가 틀린 것입니다. `pwd` 로 확인합니다.

### 이슈 만들기 (1단계 자세히)

1. GitHub 저장소 페이지 → **Issues** → **New issue** → **작업 / 버그** 양식을 고릅니다.
2. 제목은 할 일을 한 줄로 씁니다. 예: `차선 정보를 /camera/lane_info 로 발행`
3. **종류**(기능 개발 / 버그 / 팀 간 메시지 변경), **담당 폴더**, **내용**, **완료 조건**을 채웁니다.
4. 오른쪽 **Assignees** 에서 나를 지정하고 **Create** 를 누릅니다.
5. 제목 옆에 생긴 번호(예: `#12`)를 기억해 둡니다. 커밋 메시지와 PR 에 씁니다.

이슈 하나는 PR 하나로 끝낼 수 있는 크기(며칠 안)로 나눕니다. 크면 여러 이슈로 쪼갭니다.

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

- **이름 규칙**: `팀/짧은설명`. 팀은 `src/` 아래 폴더 이름(공용 영역은 `shared`), 설명은 영어 소문자와 `-` 로 짧게 씁니다. 예: `gps/ntrip-reconnect`, `control/pid-gain`. 이슈 번호는 브랜치 이름이 아니라 커밋 메시지(`... (#12)`)에 씁니다.
- 브랜치는 **내 PC 에만** 만들어집니다. GitHub 에는 4단계 `git push -u origin HEAD` 를 할 때 올라갑니다.
- ②에서 바꾼 파일이 남아 있다고 나오면, 이전 작업을 먼저 커밋하거나 `git stash` 로 치워 둔 뒤 진행합니다. 잘 모르겠으면 팀원에게 묻습니다.
- 이미 만든 브랜치로 돌아갈 때는 `-c` 없이 `git switch camera/lane-info` 입니다.
- `main` 에서 바로 고치고 커밋하지 않습니다. 실수로 `main` 에서 파일을 고쳤다면 커밋하기 전에 `git switch -c 팀/짧은설명` 을 실행하면 고친 내용이 그대로 새 브랜치로 따라옵니다.

### 코드 고치고 확인하기 (3단계 자세히)

#### 새 패키지 만들기

폴더(`src/camera` 등)에 아직 패키지가 없으면 먼저 만듭니다. 이름은 자유지만 저장소 안에서 겹치면 안 되므로 `폴더_기능` 을 권합니다 (예: `camera_lane`, `gps_localization`).

```bash
# 컨테이너 터미널 (/ws)
./mad new camera camera_lane
./mad test camera_lane                                 # 만든 그대로 "✅ 테스트 통과" 가 나온다
source /ws/install/setup.bash                          # 새 패키지를 처음 빌드한 터미널에서 한 번
./mad run camera_lane fake:=true                       # 센서 없이 가짜 입력으로 실행
ros2 topic echo /camera/lane_info                      # 다른 컨테이너 터미널에서 확인
```

`./mad new` 를 쳤을 때 `❌ 이미 있는 패키지입니다` 가 나오면 팀에 그 패키지가 벌써 있는 것입니다. 그때는 `./mad new` 줄만 건너뛰고 다음 줄부터 이어서 합니다. 다른 패키지를 새로 만들려면 다른 이름(예: `camera_stopline`)을 씁니다.

**없던 폴더도 그대로 만들 수 있습니다.** 따로 등록할 곳은 없습니다.

```bash
./mad new planning path_planner                 # src/planning/path_planner/ (범용 틀)
./mad new parking rear_view --like camera       # 다른 폴더에서 카메라용 틀 쓰기 (camera, gps, lidar, control, generic)
./mad topic add planning /planning/goal geometry_msgs/PoseStamped --sub control   # 다른 폴더에 보내는 토픽 등록
```

만들어진 파일 중 고칠 곳은 아래와 같습니다 (`src/camera/camera_lane/` 기준).

| 파일 | 하는 일 |
|---|---|
| `camera_lane/logic.py` | 계산. ROS 없이 테스트할 수 있게 여기에 알고리즘을 쓴다 |
| `camera_lane/camera_lane_node.py` | 노드. `process()` 의 TODO 에서 결과 메시지를 채우고, 완성하면 `PROCESS_DONE` 을 `True` 로 바꾼다 (그 전에는 상태가 WARN) |
| `config/camera.yaml` | 토픽 이름, 좌표계 등 파라미터. 실수는 `30` 이 아니라 `30.0` 으로 쓴다 |
| `launch/camera.launch.py` | 런치. 센서 드라이버는 여기에 추가한다 |
| `test/` | 테스트. `test_node.py` 는 메시지 필드 오타처럼 실행해야 드러나는 실수를 잡는다. `if` 로 갈라지는 곳은 경우마다 테스트를 추가한다. `docs/INTERFACES.md` 표의 토픽에 다른 타입을 발행하면 실패한다. `test_bad_input.py` 는 빈 입력·NaN·깨진 입력을 버리는지 본다. 버릴 조건이 늘면 `BAD_INPUTS` 에 한 줄 추가한다 |
| `setup.py`, `package.xml` | 설치할 파일과 노드 이름, 의존성, 통합 런치 등록(`<mad_launch>`) |

- **control 패키지**: 설정값을 바꿔 커밋할 때마다 `config/control.yaml` 의 `param_version` 을 올립니다 (`v1` → `v2`, [docs/DATA_RULES.md](docs/DATA_RULES.md)).
- **새 패키지와 노드 추가 중 고르기**: 내보내는 결과가 다른 기능(예: 차선과 신호등)은 새 패키지로 만듭니다. 같은 기능을 여러 노드로 나누는 경우(계산 코드·설정을 함께 씀)는 있던 패키지에 노드를 추가합니다.
- **노드를 하나 더 만들 때**: `camera_lane/새노드.py` 를 만들고 `setup.py` 의 `entry_points` 에 `"새노드 = camera_lane.새노드:main",` 을 추가한 뒤 `./mad build camera_lane`. 새로 쓰지 말고 `camera_lane_node.py` 를 복사해 고치면 Ctrl+C 종료 처리(`main`)와 상태 보고까지 갖춰집니다. 빠뜨리면 `ros2 run` 이 `No executable found` 라고 합니다.
  - `entry_points` 말고도 함께 고칩니다: `launch/camera.launch.py` 에 `Node(...)` 한 줄(빠뜨리면 런치를 띄워도 새 노드만 안 뜸), `config/camera.yaml` 에 노드 이름(`super().__init__("...")` 에 쓴 이름)으로 된 최상위 항목(다른 노드 항목의 값은 적용되지 않음), 새로 `import` 하는 패키지가 있으면 `package.xml`.
- **메시지 필드 보기**: `ros2 interface show mad_interfaces/msg/LaneInfo`. 배열 안의 메시지는 직접 봅니다 (`.../Obstacle`).
- **C++ 패키지**: `cd /ws/src/lidar && ros2 pkg create lidar_filter --build-type ament_cmake --license Apache-2.0 --dependencies rclcpp mad_interfaces`. `src/filter_node.cpp` 를 만들고 `CMakeLists.txt` 의 `ament_package()` 위에 추가합니다.
  ```cmake
  add_executable(filter_node src/filter_node.cpp)
  ament_target_dependencies(filter_node rclcpp mad_interfaces)
  install(TARGETS filter_node DESTINATION lib/${PROJECT_NAME})
  install(DIRECTORY launch DESTINATION share/${PROJECT_NAME})
  ```
  런치는 `launch/lidar.launch.py` 로 만들고(다른 패키지의 것을 복사해 고칩니다), `package.xml` 의 `<export>` 안에 `<mad_launch area="lidar" file="lidar.launch.py" auto="false" hardware="false"/>` 를 넣으면 `./mad run lidar_filter` 로 실행됩니다.
  테스트의 `uncrustify` 형식 오류는 `ament_uncrustify --reformat src/lidar/lidar_filter` 로 자동 정리합니다.
- `ros2 pkg create` 로 만든 Python 패키지에는 이 저장소와 기준이 다른 형식 검사(`test_flake8.py`, `test_pep257.py`, `test_copyright.py`)가 들어 있어 `./mad test` 가 실패할 수 있습니다. Python 은 `./mad new` 를 쓰세요.
- **패키지를 지우거나 이름을 바꿨을 때**: `rm -rf build/<옛이름> install/<옛이름>` 도 해야 이전 결과가 남지 않습니다.

고친 뒤에는 **컨테이너 터미널**에서 확인합니다.

```bash
cd /ws
./mad build camera_lane      # 내 패키지와 의존 패키지만 빌드 (빠름)
./mad test camera_lane       # 빌드 + 테스트. "✅ 테스트 통과" 가 나와야 한다
./mad test                   # PR 올리기 전에 한 번은 전체 테스트 (CI 와 같은 검사)
```

- 실패하면 `❌` 위에 출력된 내용을 읽습니다. 자세한 기록은 `log/latest_test` 에 있습니다.
- 새로 만든 노드를 직접 돌려 보려면 `ros2 run camera_lane <노드이름>` (처음 빌드한 터미널이면 먼저 `source /ws/install/setup.bash`), 다른 터미널에서 `ros2 topic list`, `ros2 topic echo <토픽>` 으로 확인합니다.
- 센서를 꽂아 시험할 때는 먼저 `./mad check` 로 연결을 확인하고 런치를 띄웁니다. 센서가 없으면 `fake:=true` 를 붙입니다. 내 것만 띄우려면 `./mad run <패키지>` (자세히는 [docs/INTEGRATION.md](docs/INTEGRATION.md) "필요한 것만 실행하기").
- 전체 시스템에 넣을 준비가 되면 내 패키지의 `package.xml` 에서 `<mad_launch>` 의 `auto` 를 `true` 로 바꿉니다. 그 전에는 `./mad run` 에 저절로 들어가지 않습니다. 차를 실제로 움직이는 패키지면 `hardware` 도 `true` 여야 합니다. 자세한 절차는 [docs/INTEGRATION.md](docs/INTEGRATION.md).
- 테스트를 지우거나 건너뛰게 만들어서 통과시키지 않습니다.

### 커밋하고 올리기 (4단계 자세히)

**내 PC 터미널**의 저장소 폴더(`~/mad2027`)에서 합니다.

```bash
# ⓪ 저장소 폴더로 이동
cd ~/mad2027

# ① 무엇이 바뀌었는지 확인. 올리면 안 되는 파일(개인 설정, 큰 데이터)이 없는지 본다
git status
git diff

# ② 모두 담고 커밋. 메시지 형식: <팀>: <무엇을 했는지> (#이슈)
git add -A
git commit -m "camera: 차선 정보 발행 (#12)"

# ③ GitHub 에 올린다. 처음 한 번만 -u origin HEAD, 그다음부터는 git push 만
git push -u origin HEAD
```

- 팀 자리에는 `camera`, `gps`, `lidar`, `control`, `fusion`, 공용 영역이면 `shared` 를 씁니다.
- 커밋은 의미 있는 단위로 여러 번 해도 됩니다. 각각 `(#12)` 를 붙입니다.
- `build/`, `install/`, `log/`, `bags/`, `*.mcap` 등은 `.gitignore` 에 있어 자동으로 빠집니다. 녹화 파일은 저장소가 아니라 공유 드라이브에 올립니다.
- `git push --force` 는 쓰지 않습니다.
- push 가 `rejected` 로 거절되면 GitHub 쪽 내 브랜치에 내가 없는 커밋이 있는 것입니다. `git pull` 로 받은 뒤 다시 `git push` 합니다.

### PR 만들기 (5단계 자세히)

1. push 하면 터미널에 `remote: https://github.com/MAD2027/MAD2027/pull/new/camera/lane-info` 같은 링크가 나옵니다. 그 링크를 엽니다. (놓쳤으면 저장소 페이지 위쪽의 **Compare & pull request** 버튼)
2. 위쪽이 `base: main` ← `compare: camera/lane-info` 인지 확인합니다.
3. 제목은 커밋 메시지처럼 `camera: 차선 정보 발행 (#12)` 로 씁니다.
4. 본문 양식을 채웁니다.
   - **연결된 이슈**: `Closes #12`. 이렇게 쓰면 PR 이 병합될 때 이슈가 자동으로 닫힙니다.
   - **변경 내용**: 무엇을 왜 바꿨는지 짧게.
   - **테스트 방법**: 실행한 명령(`./mad test camera_lane`, bag 재생 등)과 결과.
   - **다른 팀 영향**: 새로 발행하거나 바꾼 토픽·메시지. 없으면 "없음" 에 체크.
5. 아직 작업 중이면 **Create pull request** 옆 화살표 → **Create draft pull request**, 다 됐으면 **Create pull request**. 드래프트는 나중에 **Ready for review** 로 바꿉니다.

PR 을 만든 뒤:

- PR 아래쪽 **빌드·테스트** 검사가 초록색 ✅ 이 될 때까지 기다립니다 (수 분).
- 빨간색 ❌ 이면 **Details** 를 눌러 어느 단계(의존성 설치 / ROS 빌드 / ROS 테스트 / 아두이노 컴파일)에서 실패했는지 봅니다. 내 PC 에서 고쳐 커밋·push 하면 같은 PR 에 자동으로 추가되고 검사가 다시 돌아갑니다. 새 PR 을 만들 필요는 없습니다.
- 내 PC 에서는 통과하는데 CI 만 실패하면, 대개 `package.xml` 이나 `requirements.txt` 에 의존성을 안 적은 경우입니다 (4장 참고).
- **`This branch is out-of-date with the base branch`** 가 나오면 내 PR 을 만든 뒤 다른 PR 이 먼저 병합된 것입니다. **Update branch** 를 누르면 main 의 새 내용이 내 브랜치에 들어오고 검사가 다시 돕니다 (약 5분). 최신 main 으로 검사를 통과해야 병합할 수 있습니다. 누른 뒤에 더 고칠 것이 있으면 내 PC 터미널에서 `git pull` 부터 합니다.
- 리뷰 대화가 남아 있으면 병합 버튼이 막힙니다. 답하거나 고친 뒤 **Resolve conversation** 을 누릅니다.
- ✅ 이 되면 **Squash and merge** 로 병합합니다. 이 저장소는 이 방식만 쓰며, 브랜치의 커밋들이 main 에 커밋 하나로 들어갑니다. GitHub 의 브랜치는 병합하면 자동으로 지워집니다.

병합한 뒤 내 PC 터미널에서 정리합니다.

```bash
cd ~/mad2027
git switch main
git pull
git branch -D camera/lane-info     # 다 쓴 로컬 브랜치 삭제 (squash 병합이라 -d 대신 -D)
```

병합한 브랜치에 이어서 커밋하지 않습니다. 추가 작업은 최신 main 에서 새 브랜치를 만듭니다.

다음 작업은 다시 1단계(이슈)부터 시작합니다.

### main 의 새 내용 받기와 충돌 해결

작업이 하루를 넘기면 매일 main 을 내 브랜치에 받아 둡니다. 늦게 받을수록 충돌이 커집니다.

```bash
cd ~/mad2027                    # 내 PC 터미널
git switch camera/lane-info     # 내 브랜치에서
git pull origin main
```

`CONFLICT (content): Merge conflict in <파일>` (한국어 우분투는 `충돌 (내용)`) 이 나오면:

1. `git status` 에서 `both modified`(`양쪽에서 수정`) 로 표시된 파일을 엽니다.
2. `<<<<<<<`, `=======`, `>>>>>>>` 로 표시된 부분에서 남길 내용을 골라 정리하고, 표시 줄 세 개는 지웁니다. `=======` 위가 내 것, 아래가 main 것입니다. 표시 줄이 남아 있으면 테스트가 `SyntaxError` 로 실패합니다. (VS Code 는 **Accept Current / Incoming / Both** 버튼으로 고를 수 있습니다.)
3. 컨테이너에서 `./mad test` 로 확인한 뒤 PC 터미널에서:
   ```bash
   cd ~/mad2027
   git add <고친 파일>
   git commit                  # 메시지는 자동으로 채워진다. 저장하고 닫기
   git push
   ```
4. `docs/INTERFACES.md` 가 충돌했으면 고르지 말고 `./mad topic sync` 를 실행합니다. 목록이 양쪽 토픽을 모두 넣어 다시 만들어집니다.
5. 다른 팀 파일과 충돌했으면 그 팀에 물어보고 고칩니다. 되돌리고 싶으면 `git merge --abort` 로 받기 전으로 돌아갑니다.

### 그 밖의 규칙

- `main` 에는 PR 로만 병합합니다. CI(**빌드·테스트**)가 통과해야 병합할 수 있습니다. 다른 팀원 리뷰는 필수가 아닙니다.
- 다른 팀에 보내는 토픽·메시지가 생기거나 바뀌면 PR 에 적습니다. 팀 간 메시지는 [docs/INTERFACES.md](docs/INTERFACES.md), 융합·통합 절차는 [docs/INTEGRATION.md](docs/INTEGRATION.md).
- 다른 팀 폴더와 공용 영역(`src/interfaces`, `src/bringup`, `src/sim`, `src/tools`, `docker/`, `.github/`, `mad`)은 그 팀·담당자와 이야기한 뒤 고칩니다.
- 버전 표시가 필요하면 사람이 내 PC 터미널(`~/mad2027`)에서 태그를 답니다: `git tag v0.1.0 && git push origin v0.1.0`

---

## 4. 저장소 구조

```
mad                      유일한 명령 스크립트
docker/Dockerfile        노트북용 개발 이미지 (GitHub 이 만들어 ghcr.io/mad2027/mad-dev:humble 에 올림)
templates/               ./mad new 가 쓰는 패키지 틀 (presets/ 에 파일을 추가하면 틀이 늘어난다)
orin/setup_orin.sh       Orin 설치 스크립트 (준비 중, #110)
requirements.txt         pip 패키지 (버전 고정, 노트북·Orin 공통)
src/<폴더>/              팀·기능별 ROS 2 패키지 (camera, gps, lidar, control …). 자유롭게 추가
src/<폴더>/topics.yaml   그 폴더가 다른 폴더로 내는 토픽 목록 (./mad topic)
src/fusion/              센서 융합·판단 (4팀 공동)
src/sim/                 시뮬레이터 연동 (mad_sim, 지금은 빈 패키지)
src/tools/               공통 도구 (mad_metrics: 실차·시뮬레이션 공통 지표)
src/interfaces/          팀 간 공용 메시지 (mad_interfaces)
src/bringup/             통합 런치, 노드 상태 감시, 차량 제원·센서 장착 위치 (mad_bringup)
firmware/arduino/        아두이노 스케치
docs/                    INTEGRATION(융합·통합 절차), INTERFACES(팀 간 메시지), DATA_RULES(시간·파라미터·녹화·지표 규칙)
docs/plan/               41번 계획서 원문 (인지·판단·제어 통합 검증 시스템 개발 계획)
AGENTS.md / CLAUDE.md     AI 코딩 도구 지침 (본문은 AGENTS.md, CLAUDE.md 는 그 링크. src/<팀>/ 에도 같은 쌍)
```

의존성을 추가할 때는 apt·ROS 패키지는 그 패키지의 `package.xml`, pip 패키지는 `requirements.txt` 에 `이름==버전` 으로 적습니다. main 에 병합되면 새 이미지가 만들어지고 다음 `./mad dev` 때 자동으로 받습니다.

```xml
<!-- 예: src/camera/camera_lane/package.xml -->
<depend>cv_bridge</depend>          <!-- ROS 패키지: ros-humble- 를 뺀 이름 -->
<depend>sensor_msgs</depend>
<exec_depend>python3-opencv</exec_depend>  <!-- apt 패키지: rosdep 이름 -->
<exec_depend>python3-numpy</exec_depend>
```

```text
# 예: requirements.txt (apt·ROS 에 없는 것만)
ultralytics==8.3.40
```

- OpenCV, cv_bridge, numpy 는 개발 이미지에 이미 있습니다. `package.xml` 에 적기만 하면 됩니다. pip 로 `opencv-python` 이나 `numpy` 를 설치하면 cv_bridge 와 버전이 맞지 않아 깨질 수 있습니다. 이들을 함께 끌고 오는 pip 패키지를 추가할 때는 설치 후 `cv_bridge` 가 동작하는지 확인합니다.
- `package.xml` 에 적을 이름은 컨테이너에서 `rosdep resolve python3-opencv` 처럼 확인합니다. 오류 없이 설치할 apt 패키지가 나오면 맞는 이름입니다.
- 의존성을 빠뜨려도 내 컨테이너와 CI 에서는 다른 패키지 덕분에 통과할 수 있습니다. 코드에서 `import` 하는 것은 모두 적었는지 직접 확인합니다.
- `apt install`, `pip install` 을 직접 실행해서 내 컨테이너에서만 되게 하고 끝내지 않습니다. 컨테이너를 다시 열면 사라지고, CI 와 Orin 에서는 실패합니다. 시험 삼아 설치했다면 위 파일에도 꼭 적습니다.
- 병합 전 내 PR 에서 시험할 때는 컨테이너 안 `/ws` 에서 `rosdep install --from-paths src --ignore-src -y` 와 `pip install -r requirements.txt` 로 설치합니다.

### 아두이노 (`firmware/arduino`)

스케치는 `firmware/arduino/<이름>/<이름>.ino` 에 두고, 같은 폴더의 `sketch.yaml` 에 보드와 버전을 고정합니다. 새 스케치를 만들 때는 `motor_controller/sketch.yaml` 을 복사합니다. `sketch.yaml` 이 없으면 CI 가 컴파일하지 않습니다. 개발 컨테이너에는 `arduino-cli` 가 들어 있습니다.

```bash
# 컨테이너 터미널에서
cd /ws
arduino-cli compile firmware/arduino/motor_controller                    # 컴파일 (CI 와 같은 검사)
arduino-cli board list                                                   # 보드를 꽂고 포트 확인 (예: /dev/ttyACM0)
arduino-cli upload -p /dev/ttyACM0 firmware/arduino/motor_controller     # 보드에 올리기
arduino-cli monitor -p /dev/ttyACM0 -c baudrate=115200                   # 시리얼 출력 보기 (속도는 스케치에 맞춘다)
```

라이브러리가 필요하면 `sketch.yaml` 의 `libraries` 에 `- 이름 (버전)` 으로 추가합니다.

## 5. 문제가 생기면

| 증상 | 해결 |
|---|---|
| `permission denied ... docker.sock` | `sudo usermod -aG docker $USER` 후 로그아웃·로그인 |
| VS Code 개발 컨테이너 연결에서 `failed to connect to the docker API` 또는 `Cannot connect to the Docker daemon` (윈도우) | VS Code 창을 모두 닫고, 시작 메뉴에서 **Docker Desktop** 을 켜서 다 뜬 뒤 VS Code 를 다시 연다. 1장 윈도우 설치의 주의도 확인 |
| `./mad build` 가 "컨테이너 안에서 실행" 이라고 함 | 먼저 `./mad dev` 로 들어간다 |
| 다른 사람 토픽이 보임 | `echo $ROS_DOMAIN_ID` 를 확인하고 내 번호로 바꾼 뒤 컨테이너를 다시 연다 |
| rviz2 화면이 안 뜸 (우분투) | 내 PC 터미널에서 `xhost +local:` 후 `cd ~/mad2027 && ./mad dev` |
| rviz2 가 느림 (윈도우) | CPU 로 그리는지 확인한다 (1장 NVIDIA GPU). 저장소를 최신으로 받은 뒤 컨테이너를 새로 만든다 |
| 이상하게 빌드가 꼬임 | 컨테이너 안에서 `cd /ws && rm -rf build install log` 후 `./mad build` |
| `git push` 가 `Invalid username or token` / `Password authentication is not supported` | GitHub 는 계정 비밀번호를 받지 않는다. `git remote -v` 로 주소 확인. SSH 주소 사용을 권장 (2장). HTTPS 를 계속 쓰면 `Password:` 칸에 토큰(PAT)을 넣는다 |
| `git push` 가 `Permission denied (publickey)` | SSH 키를 GitHub 에 등록했는지 확인하고 `ssh -T git@github.com` 으로 시험 (2장). VS Code 컨테이너 창에서만 실패하면 [VS Code 편](docs/VSCODE_GIT.md#컨테이너-창에서도-push-하기-선택)의 ssh-agent 설정을 한다 |
| `git push` 가 `Permission to MAD2027/MAD2027.git denied` / `Repository not found` | 저장소 초대를 받고 수락했는지 확인 |
| `git push` 가 `rejected ... protected branch` | `main` 에서 push 한 것. `git switch -c 팀/짧은설명` 으로 브랜치를 만들어 그 브랜치로 push |
| `git pull` 이 `divergent branches` 오류 | `git config --global pull.rebase false` 후 다시 `git pull` |
| `git switch` 가 `Your local changes ... would be overwritten` | 고친 파일을 먼저 커밋하거나 `git stash` 로 치운 뒤 다시 (나중에 `git stash pop` 으로 꺼냄) |
| `ros2 run` 이 `Package '...' not found` | 컨테이너 안에서 `./mad build <패키지>` 후 새 터미널을 열거나 `source /ws/install/setup.bash` |
| `ros2 run` 이 `No executable found` | `setup.py` 의 `entry_points`(C++ 은 `CMakeLists.txt` 의 `install(TARGETS ...)`)에 노드를 추가하고 `./mad build <패키지>` (3장 "새 패키지 만들기") |
| `ros2 launch` 가 `file '...launch.py' was not found in the share directory` | `setup.py` 의 `data_files` 에 `launch/*.launch.py` 가 있는지 확인하고 `./mad build <패키지>` |
| 노드가 `InvalidParameterTypeException ... expecting type 'DOUBLE'` 로 종료 | 실수 파라미터에 정수를 준 것. `30` → `30.0` |
| `ros2 topic echo` 는 되는데 융합이 입력을 못 받음 | QoS 가 다른 것 (`ros2 topic hz` 는 항상 `sensor_data`(BEST_EFFORT)로 받으므로 정상으로 보인다. `/system/status` 에 `QoS 불일치` 로 표시된다). 팀 결과는 `create_publisher(타입, 토픽, 10)` 으로 발행한다. 단 한 번 발행하고 남겨 두는 토픽(`/gps/route`)은 발행도 `TRANSIENT_LOCAL` 로 하고, 센서 드라이버를 직접 받는 입력은 `fusion_inputs.yaml` 에 `qos: sensor_data` 로 적는다 ([INTERFACES](docs/INTERFACES.md) 공통 규칙) |
| `./mad dev` 가 "다른 폴더의 개발 컨테이너가 떠 있습니다" | 그 컨테이너의 터미널에서 모두 `exit` 한 뒤 다시 실행 |
| 아두이노 업로드가 `Permission denied: /dev/ttyACM0` / 포트가 안 보임 | 보드를 다시 꽂고 `arduino-cli board list`. 그래도 없으면 컨테이너를 나갔다가 `./mad dev` 로 다시 들어간다 |
| PR 검사는 ✅ 인데 병합 버튼이 막힘 | `out-of-date` 문구가 있으면 **Update branch** 를 누르고 검사를 다시 기다린다. 열린 리뷰 대화가 있으면 **Resolve conversation** (3장 5단계) |
| PR 의 **빌드·테스트** 가 ❌ | **Details** 에서 실패한 단계를 확인하고 고쳐서 같은 브랜치에 push (3장 5단계) |
