"""보드 스케치를 PC 용으로 컴파일해 명령 해석을 확인한다 (서보·시리얼은 빈 대역)."""

import os
import shutil
import subprocess

import pytest

SKETCH = os.path.join(
    os.path.dirname(__file__), "..", "..", "..", "..", "firmware", "arduino", "scale5_controller", "scale5_controller.ino"
)

STUB = """
#include <cstdio>
#include <cstdlib>
#include <cstdint>
struct Servo { void attach(int, int, int) {} void writeMicroseconds(int) {} };
struct FakeSerial {
  void begin(long) {} int available() { return 0; } int read() { return -1; }
  template <class T> void print(T) {} template <class T> void println(T) {}
} Serial;
unsigned long millis() { return 1000; }
#define F(s) s
"""

MAIN = """
#include SKETCH
int main(int, char **argv) {
  handleLine(argv[1]);
  printf("%d %d %d", driveUs, steerUs, watchdog);
}
"""


@pytest.fixture(scope="module")
def board(tmp_path_factory):
    if not os.path.isfile(SKETCH) or not shutil.which("g++"):
        pytest.skip("스케치나 g++ 이 없음")
    d = tmp_path_factory.mktemp("sketch")
    (d / "Servo.h").write_text(STUB)
    (d / "main.cpp").write_text(MAIN)
    exe = str(d / "board")
    subprocess.run(["g++", f"-I{d}", f'-DSKETCH="{os.path.abspath(SKETCH)}"', str(d / "main.cpp"), "-o", exe], check=True)
    return lambda line: subprocess.run([exe, line], capture_output=True, text=True, check=True).stdout


def test_valid_command_is_applied(board):
    assert board("C,1590,1420") == "1590 1420 0"


@pytest.mark.parametrize(
    "line",
    [
        "C,1590,1420",
        "C,1?",
        "C,1710,15?",
        "C,1710,142",
        "C,1710",
        "C,",
        "C,1710,1500,9",
        "C,1710 ,1500",
        "C, +1710, 1500",
        "C,1710,1500 ",
        "C,1_710,1500",
        "C,-5,99999",
    ],
)
def test_fake_board_reads_lines_like_sketch(board, line):
    fake_board = pytest.importorskip("fake_board", reason="pty 가 있는 ROS2 환경에서만")
    command = fake_board.parse_command(line)
    assert board(line) == ("1500 1500 1" if command is None else f"{command[0]} {command[1]} 0")
