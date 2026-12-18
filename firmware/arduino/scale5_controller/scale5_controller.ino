// 1/5 스케일카 제어 보드 (아두이노 우노). ROS 노드 control_driver/control_node 와 짝이다.
// 규약은 src/control/control_driver/control_driver/protocol.py 에 있다. 한쪽을 바꾸면 다른 쪽도 바꾼다.
//
//   PC → 보드  C,<구동µs>,<조향µs>\n   ?\n (연결 확인)
//   보드 → PC  S,<구동µs>,<조향µs>,<워치독 0|1>\n (50 ms 마다)   H,MAD_SCALE5,<규약버전>\n
//
// 배선 (가정, 차량 제원이 정해지면 확인):
//   D9  → ESC 신호선 (구동)      D10 → 조향 서보 신호선
//   GND 는 ESC/서보와 공통으로 묶는다. 서보 전원은 아두이노 5V 가 아니라 ESC BEC 나 별도 전원에서.
//   (선택) D2 ← 비상정지 스위치 (눌리면 GND). USE_ESTOP 을 1 로 바꿔 쓴다.
//
// 안전: 켜질 때와 WATCHDOG_MS 동안 명령이 없을 때 구동은 중립(정지)이다. 조향은 마지막 값을 유지한다.

#include <Servo.h>

const int PROTOCOL_VERSION = 1;
const int PIN_DRIVE = 9;
const int PIN_STEER = 10;
const int PIN_ESTOP = 2;
#define USE_ESTOP 0

const int PULSE_MIN = 800;   // protocol.py 의 PULSE_MIN/MAX 와 같게
const int PULSE_MAX = 2200;
const int DRIVE_NEUTRAL_US = 1500;  // ESC 중립 (켜질 때·워치독 때 내보냄)
const int STEER_CENTER_US = 1500;

const unsigned long WATCHDOG_MS = 300;
const unsigned long STATUS_MS = 50;

Servo drive;
Servo steer;
int driveUs = DRIVE_NEUTRAL_US;
int steerUs = STEER_CENTER_US;
bool watchdog = true;  // 첫 명령 전까지는 정지 상태
unsigned long lastCommandMs = 0;
unsigned long lastStatusMs = 0;

char line[32];
uint8_t lineLen = 0;
bool lineOverflow = false;

int clampPulse(long us) {
  if (us < PULSE_MIN) return PULSE_MIN;
  if (us > PULSE_MAX) return PULSE_MAX;
  return (int)us;
}

bool estopPressed() {
#if USE_ESTOP
  return digitalRead(PIN_ESTOP) == LOW;
#else
  return false;
#endif
}

// "C,1590,1420" 해석. 형식이 틀리면 무시한다 (워치독이 지킨다).
void handleCommand(const char *s) {
  char *end;
  long d = strtol(s + 2, &end, 10);
  if (*end != ',') return;
  long st = strtol(end + 1, &end, 10);
  if (*end != '\0') return;
  driveUs = clampPulse(d);
  steerUs = clampPulse(st);
  lastCommandMs = millis();
  watchdog = false;
}

void handleLine(const char *s) {
  if (s[0] == 'C' && s[1] == ',') {
    handleCommand(s);
  } else if (s[0] == '?' && s[1] == '\0') {
    Serial.print(F("H,MAD_SCALE5,"));
    Serial.println(PROTOCOL_VERSION);
  }
}

void readSerial() {
  while (Serial.available() > 0) {
    char c = (char)Serial.read();
    if (c == '\r') continue;
    if (c == '\n') {
      line[lineLen] = '\0';
      if (!lineOverflow && lineLen > 0) handleLine(line);
      lineLen = 0;
      lineOverflow = false;
    } else if (lineLen < sizeof(line) - 1) {
      line[lineLen++] = c;
    } else {
      lineOverflow = true;  // 너무 긴 줄은 버린다
    }
  }
}

void setup() {
#if USE_ESTOP
  pinMode(PIN_ESTOP, INPUT_PULLUP);
#endif
  drive.writeMicroseconds(DRIVE_NEUTRAL_US);  // attach 전에 값을 정해 두면 첫 펄스부터 중립
  steer.writeMicroseconds(STEER_CENTER_US);
  drive.attach(PIN_DRIVE, PULSE_MIN, PULSE_MAX);
  steer.attach(PIN_STEER, PULSE_MIN, PULSE_MAX);
  Serial.begin(115200);
  Serial.println(F("# scale5_controller start"));  // PC 는 ascii 로 읽는다
}

void loop() {
  readSerial();
  unsigned long now = millis();
  if (now - lastCommandMs > WATCHDOG_MS || estopPressed()) {
    watchdog = true;
  }
  drive.writeMicroseconds(watchdog ? DRIVE_NEUTRAL_US : driveUs);
  steer.writeMicroseconds(steerUs);

  if (now - lastStatusMs >= STATUS_MS) {
    lastStatusMs = now;
    Serial.print(F("S,"));
    Serial.print(watchdog ? DRIVE_NEUTRAL_US : driveUs);
    Serial.print(',');
    Serial.print(steerUs);
    Serial.print(',');
    Serial.println(watchdog ? 1 : 0);
  }
}
