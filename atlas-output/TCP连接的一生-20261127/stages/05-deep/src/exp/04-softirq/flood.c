/* 灌包：往 dst:port 连着发小 UDP 包，发 secs 秒（单调时钟）就停，钉在指定的 CPU 上。
 * 用法：flood <dst> <port> <payload字节> <秒数> <cpu> */
#define _GNU_SOURCE
#include <arpa/inet.h>
#include <errno.h>
#include <sched.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <time.h>
#include <unistd.h>

static double now_s(void)
{
	struct timespec ts;
	clock_gettime(CLOCK_MONOTONIC, &ts);
	return ts.tv_sec + ts.tv_nsec / 1e9;
}

int main(int argc, char **argv)
{
	if (argc != 6) {
		fprintf(stderr, "usage: %s dst port payload secs cpu\n", argv[0]);
		return 2;
	}
	int payload = atoi(argv[3]);
	double secs = atof(argv[4]);
	int cpu = atoi(argv[5]);
	if (payload < 1 || payload > 1400 || secs <= 0 || secs > 20) {
		fprintf(stderr, "bad payload or secs (secs max 20)\n");
		return 2;
	}
	cpu_set_t set;
	CPU_ZERO(&set);
	CPU_SET(cpu, &set);
	if (sched_setaffinity(0, sizeof(set), &set))
		perror("sched_setaffinity");

	int fd = socket(AF_INET, SOCK_DGRAM, 0);
	if (fd < 0) { perror("socket"); return 1; }
	struct sockaddr_in a = { .sin_family = AF_INET, .sin_port = htons(atoi(argv[2])) };
	inet_pton(AF_INET, argv[1], &a.sin_addr);
	if (connect(fd, (struct sockaddr *)&a, sizeof(a))) { perror("connect"); return 1; }

	char buf[1500];
	memset(buf, 'x', sizeof(buf));
	unsigned long long sent = 0, err = 0;
	double t0 = now_s(), end = t0 + secs;
	for (;;) {
		for (int i = 0; i < 256; i++) {
			if (send(fd, buf, payload, MSG_DONTWAIT) < 0)
				err++;
			else
				sent++;
		}
		if (now_s() >= end)
			break;
	}
	double el = now_s() - t0;
	printf("sent=%llu err=%llu secs=%.3f pps=%.0f\n", sent, err, el, sent / el);
	return 0;
}
