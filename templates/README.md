# templates

`./mad new` 가 쓰는 틀입니다. `python_package/` 의 `@이름@` 자리를 `presets/<이름>.py` 의 값으로 채웁니다.

**틀을 늘리는 방법**: `presets/` 의 파일 하나를 복사해 `presets/<이름>.py` 로 저장하고 값을 바꿉니다. 다른 곳은 고치지 않습니다. `./mad new <이름> ...` 과 `--like <이름>` 에서 바로 쓸 수 있고, CI 가 새 틀로 만든 패키지를 시험합니다.

| 항목 | 뜻 |
|---|---|
| `IN_PKG`, `IN_TYPE`, `IN_TOPIC` / `OUT_PKG`, `OUT_TYPE`, `OUT_TOPIC` | 입력·출력 메시지와 토픽. 두 메시지 모두 `header` 가 있어야 한다 |
| `FRAME`, `RATE` | 결과 좌표계, 가짜 입력 주기(실수) |
| `BAD_INPUTS` | `test_bad_input.py` 의 사례: 정상 가짜 입력에서 바꿀 필드와 값 |
| `SKIP_INPUT`, `FAKE_INPUT` | `process()` 에서 버릴 입력, 가짜 입력 만들기 |
| `IMPORTS`, `DEPENDS`, `BAD_STDLIB`, `BAD_IMPORTS` | 위 코드가 쓰는 import 와 `package.xml` 의존성 |
| `DRIVER` | 런치에 주석으로 넣을 드라이버 예시 |
| `GOOD_INPUT_TEST`, `EXTRA_TEST` | 덧붙일 시험 |
| `HARDWARE` | 차를 실제로 움직이는 틀이면 `"true"` |
| `PV_...` | 파라미터 버전 관련 코드 (제어용, `docs/DATA_RULES.md`) |

`BAD_INPUTS` 까지는 필수이고 나머지는 없어도 됩니다. 값 안에서도 `@PACKAGE@`, `@TEAM@`(폴더 이름)을 쓸 수 있습니다.
