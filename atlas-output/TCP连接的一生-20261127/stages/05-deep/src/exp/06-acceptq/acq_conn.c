/* 向 <ip>:<port> 非阻塞地建 <count> 条连接，建成的一直开着不关。
 * 每 <tick_ms> 毫秒发起 <batch> 个 connect（tick_ms=0 表示不等，尽快发）。
 * 最多等 <window> 秒；全部有结果就提前结束。结束后打印 name=value 行，然后挂着，等外面杀。
 * 用法：acq_conn <ip> <port> <count> <window_s> <batch> <tick_ms> */
#define _GNU_SOURCE
#include <arpa/inet.h>
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/epoll.h>
#include <sys/resource.h>
#include <sys/socket.h>
#include <time.h>
#include <unistd.h>

static double now(void)
{
	struct timespec t;
	clock_gettime(CLOCK_MONOTONIC, &t);
	return t.tv_sec + t.tv_nsec / 1e9;
}

int main(int argc, char **argv)
{
	if (argc < 7) { fprintf(stderr, "usage: %s ip port count window batch tick_ms\n", argv[0]); return 2; }
	const char *ip = argv[1];
	int port = atoi(argv[2]), count = atoi(argv[3]);
	double window = atof(argv[4]);
	int batch = atoi(argv[5]);
	double tick = atof(argv[6]) / 1000.0;

	struct rlimit rl = { count + 256, count + 256 };
	if (setrlimit(RLIMIT_NOFILE, &rl) < 0) perror("setrlimit");

	struct sockaddr_in a = { .sin_family = AF_INET, .sin_port = htons(port) };
	inet_pton(AF_INET, ip, &a.sin_addr);

	int ep = epoll_create1(0);
	struct epoll_event evs[1024];
	int *fds = calloc(count, sizeof(int));
	long issued = 0, connected = 0, failed = 0, connect_err = 0;
	double t0 = now(), next_issue = t0, last_ok = 0, first_ok = -1;
	int first_errno = 0;
	setvbuf(stdout, NULL, _IOLBF, 0);

	while (now() - t0 < window && connected + failed < count) {
		double t = now();
		if (issued < count && t >= next_issue) {
			for (int i = 0; i < batch && issued < count; i++, issued++) {
				int fd = socket(AF_INET, SOCK_STREAM | SOCK_NONBLOCK, 0);
				if (fd < 0) { if (!first_errno) first_errno = errno; failed++; continue; }
				fds[issued] = fd;
				int r = connect(fd, (struct sockaddr *)&a, sizeof a);
				if (r == 0) {
					connected++;
				} else if (errno == EINPROGRESS) {
					struct epoll_event ev = { .events = EPOLLOUT, .data.u32 = (unsigned)issued };
					epoll_ctl(ep, EPOLL_CTL_ADD, fd, &ev);
				} else {
					if (!first_errno) first_errno = errno;
					connect_err++; failed++; close(fd);
				}
			}
			next_issue = tick > 0 ? next_issue + tick : t;
		}
		int wait_ms = 100;
		if (issued < count) {
			double dt = next_issue - now();
			wait_ms = dt <= 0 ? 0 : (int)(dt * 1000) + 1;
			if (tick <= 0) wait_ms = 0;
		}
		int n = epoll_wait(ep, evs, 1024, wait_ms);
		for (int i = 0; i < n; i++) {
			int fd = fds[evs[i].data.u32];
			int err = 0; socklen_t l = sizeof err;
			getsockopt(fd, SOL_SOCKET, SO_ERROR, &err, &l);
			epoll_ctl(ep, EPOLL_CTL_DEL, fd, NULL);
			if (err == 0) {
				connected++;
				last_ok = now() - t0;
				if (first_ok < 0) first_ok = last_ok;
			} else {
				if (!first_errno) first_errno = err;
				failed++; close(fd);
			}
		}
	}
	printf("issued=%ld\n", issued);
	printf("client_connected=%ld\n", connected);
	printf("client_failed=%ld\n", failed);
	printf("client_pending=%ld\n", issued - connected - failed);
	printf("connect_err=%ld\n", connect_err);
	printf("first_errno=%d\n", first_errno);
	printf("first_ok_s=%.3f\n", first_ok);
	printf("last_ok_s=%.3f\n", last_ok);
	printf("elapsed_s=%.3f\n", now() - t0);
	printf("done=1\n");
	for (;;)
		sleep(1);
}
