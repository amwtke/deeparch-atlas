/* 第五篇 02：服务端。监听一个端口，把所有连上来的连接都接下来，谁发来字节就原样回给谁。
 * 用法：lk_server <端口>
 * 收到 SIGTERM 就退出；所有连接设成 SO_LINGER 0，退出时靠 RST 收掉，不走四次挥手。 */
#define _GNU_SOURCE
#include <arpa/inet.h>
#include <errno.h>
#include <fcntl.h>
#include <netinet/in.h>
#include <netinet/tcp.h>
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
	struct timespec ts;
	clock_gettime(CLOCK_MONOTONIC, &ts);
	return ts.tv_sec + ts.tv_nsec / 1e9;
}

int main(int argc, char **argv)
{
	if (argc < 2) {
		fprintf(stderr, "usage: %s <port>\n", argv[0]);
		return 2;
	}
	int port = atoi(argv[1]);
	struct rlimit rl = { 200000, 200000 };
	if (setrlimit(RLIMIT_NOFILE, &rl) != 0)
		perror("setrlimit");
	setvbuf(stdout, NULL, _IOLBF, 0);

	int ls = socket(AF_INET, SOCK_STREAM | SOCK_NONBLOCK, 0);
	int one = 1;
	setsockopt(ls, SOL_SOCKET, SO_REUSEADDR, &one, sizeof(one));
	struct sockaddr_in a = { .sin_family = AF_INET, .sin_port = htons(port) };
	a.sin_addr.s_addr = htonl(INADDR_ANY);
	if (bind(ls, (struct sockaddr *)&a, sizeof(a)) != 0) { perror("bind"); return 1; }
	if (listen(ls, 65535) != 0) { perror("listen"); return 1; }

	int ep = epoll_create1(0);
	struct epoll_event ev = { .events = EPOLLIN, .data.fd = ls };
	epoll_ctl(ep, EPOLL_CTL_ADD, ls, &ev);

	long accepted = 0;
	double t0 = now();
	struct epoll_event evs[256];
	char buf[256];
	for (;;) {
		int n = epoll_wait(ep, evs, 256, -1);
		for (int i = 0; i < n; i++) {
			int fd = evs[i].data.fd;
			if (fd == ls) {
				for (;;) {
					int c = accept4(ls, NULL, NULL, SOCK_NONBLOCK);
					if (c < 0)
						break;
					struct linger lg = { 1, 0 };
					setsockopt(c, SOL_SOCKET, SO_LINGER, &lg, sizeof(lg));
					setsockopt(c, IPPROTO_TCP, TCP_NODELAY, &one, sizeof(one));
					struct epoll_event cev = { .events = EPOLLIN, .data.fd = c };
					epoll_ctl(ep, EPOLL_CTL_ADD, c, &cev);
					accepted++;
					if (accepted % 1000 == 0)
						printf("ACC n=%ld t=%.3f\n", accepted, now() - t0);
				}
			} else {
				ssize_t r = read(fd, buf, sizeof(buf));
				if (r > 0) {
					if (write(fd, buf, r) < 0 && errno != EAGAIN)
						close(fd);
				} else if (r == 0 || (errno != EAGAIN && errno != EINTR)) {
					close(fd);
				}
			}
		}
	}
}
