/* 量"晚醒了多久"：钉在指定 CPU 上，每 period_us 微秒醒一次（按绝对时间睡），
 * 记每次实际醒来比应醒的时刻晚了多少。醒不过来的那些次数记为 missed。
 * 用法：ticker <cpu> <秒数> <周期微秒> <前缀>   输出一行 "<前缀>_xxx=数值 ..." 风格的多行 key=value */
#define _GNU_SOURCE
#include <sched.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/prctl.h>
#include <time.h>

static int64_t now_ns(void)
{
	struct timespec ts;
	clock_gettime(CLOCK_MONOTONIC, &ts);
	return (int64_t)ts.tv_sec * 1000000000LL + ts.tv_nsec;
}

static int cmp(const void *x, const void *y)
{
	int64_t a = *(const int64_t *)x, b = *(const int64_t *)y;
	return a < b ? -1 : a > b;
}

int main(int argc, char **argv)
{
	if (argc != 5) {
		fprintf(stderr, "usage: %s cpu secs period_us prefix\n", argv[0]);
		return 2;
	}
	int cpu = atoi(argv[1]);
	double secs = atof(argv[2]);
	int64_t period = (int64_t)atoi(argv[3]) * 1000;
	const char *pre = argv[4];
	if (secs <= 0 || secs > 30 || period < 100000) {
		fprintf(stderr, "bad secs (max 30) or period (min 100us)\n");
		return 2;
	}
	cpu_set_t set;
	CPU_ZERO(&set);
	CPU_SET(cpu, &set);
	if (sched_setaffinity(0, sizeof(set), &set))
		perror("sched_setaffinity");
	prctl(PR_SET_TIMERSLACK, 1UL, 0, 0, 0);

	int64_t cap = (int64_t)(secs * 1e9) / period + 16;
	int64_t *late = malloc(cap * sizeof(*late));
	if (!late) return 1;
	int64_t n = 0, missed = 0;
	int64_t t0 = now_ns(), end = t0 + (int64_t)(secs * 1e9);
	int64_t target = t0 + period;
	while (target < end && n < cap) {
		struct timespec ts = { .tv_sec = target / 1000000000LL, .tv_nsec = target % 1000000000LL };
		clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &ts, NULL);
		int64_t now = now_ns();
		late[n++] = now - target;
		target += period;
		if (target <= now) {
			int64_t k = (now - target) / period + 1;
			missed += k;
			target += k * period;
		}
	}
	int64_t mx = 0, o2 = 0, o5 = 0, o50 = 0;
	for (int64_t i = 0; i < n; i++) {
		if (late[i] > mx) mx = late[i];
		if (late[i] > 2000000) o2++;
		if (late[i] > 5000000) o5++;
		if (late[i] > 50000000) o50++;
	}
	qsort(late, n, sizeof(*late), cmp);
	printf("%s_ticks=%lld\n%s_missed=%lld\n%s_late_max_us=%lld\n%s_late_p50_us=%lld\n%s_late_p99_us=%lld\n"
	       "%s_late_gt2ms=%lld\n%s_late_gt5ms=%lld\n%s_late_gt50ms=%lld\n",
	       pre, (long long)n, pre, (long long)missed, pre, (long long)(mx / 1000),
	       pre, (long long)(n ? late[n / 2] / 1000 : 0), pre, (long long)(n ? late[n * 99 / 100] / 1000 : 0),
	       pre, (long long)o2, pre, (long long)o5, pre, (long long)o50);
	return 0;
}
