# src/camera

`camera` 팀의 ROS 2 패키지를 이 폴더 아래에 둡니다.

새 패키지 만들기 (`./mad new` 가 노드·런치·설정·테스트를 만들어 준다):

```bash
./mad new camera camera_lane      # 패키지 이름은 camera_기능
./mad test camera_lane
```

`❌ 이미 있는 패키지입니다` 가 나오면 `camera_lane` 이 벌써 있는 것이므로 `./mad new` 줄을 건너뛰고 `./mad test` 부터 합니다. 다른 패키지를 새로 만들 때는 다른 이름(예: `camera_stopline`)을 씁니다.

고칠 곳과 노드를 추가하는 방법, C++ 패키지는 루트 [README](../../README.md) 3장 "새 패키지 만들기" 를 본다.
