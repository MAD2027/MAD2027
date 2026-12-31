# src/gps

`gps` 팀의 ROS 2 패키지를 이 폴더 아래에 둡니다.

새 패키지 만들기 (`./mad new` 가 노드·런치·설정·테스트를 만들어 준다):

```bash
./mad new gps gps_localization      # 패키지 이름은 gps_기능
./mad test gps_localization
```

`❌ 이미 있는 패키지입니다` 가 나오면 `gps_localization` 이 벌써 있는 것이므로 `./mad new` 줄을 건너뛰고 `./mad test` 부터 합니다. 다른 패키지를 새로 만들 때는 다른 이름(예: `gps_ntrip`)을 씁니다.

고칠 곳과 노드를 추가하는 방법, C++ 패키지는 루트 [README](../../README.md) 3장 "새 패키지 만들기" 를 본다.
