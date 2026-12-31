/* 시험용 (test_control_node.py): LD_PRELOAD 로 넣은 프로세스만 CLOCK_REALTIME 이 SKEW_FILE 에 적은 초만큼 달라진다.
   컴퓨터의 시계는 바꾸지 않는다. */
#include <stdio.h>
#include <stdlib.h>
#include <sys/syscall.h>
#include <time.h>
#include <unistd.h>

int clock_gettime(clockid_t id, struct timespec *ts) {
  int r = syscall(SYS_clock_gettime, id, ts);
  const char *path = getenv("SKEW_FILE");
  if (r == 0 && id == CLOCK_REALTIME && path) {
    FILE *f = fopen(path, "r");
    double offset = 0;
    if (f) {
      if (fscanf(f, "%lf", &offset) != 1) offset = 0;
      fclose(f);
    }
    long long ns = ts->tv_sec * 1000000000LL + ts->tv_nsec + (long long)(offset * 1e9);
    ts->tv_sec = ns / 1000000000LL;
    ts->tv_nsec = ns % 1000000000LL;
  }
  return r;
}
