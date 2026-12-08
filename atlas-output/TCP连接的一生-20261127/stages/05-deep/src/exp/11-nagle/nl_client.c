/* 小客户端：按固定间隔写 N 次、每次 1 字节。用法：
 *   nl_client <ip> <port> <次数> <间隔微秒> <nodelay 0|1> <写完后等多久毫秒>
 * 用 CLOCK_MONOTONIC 的绝对时刻自旋等待，避免 sleep 把 100 微秒睡成几百微秒。
 * 最后打印 key=value 行。 */
#define _GNU_SOURCE
#include <arpa/inet.h>
#include <netinet/in.h>
#include <netinet/tcp.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <time.h>
#include <unistd.h>

static long long now_ns(void)
{
	struct timespec ts;
	clock_gettime(CLOCK_MONOTONIC, &ts);
	return (long long)ts.tv_sec * 1000000000LL + ts.tv_nsec;
}

int main(int argc, char **argv)
{
	if (argc != 7) {
		fprintf(stderr, "usage: %s ip port count interval_us nodelay linger_ms\n", argv[0]);
		return 2;
	}
	int port = atoi(argv[2]);
	long count = atol(argv[3]);
	long long interval = atoll(argv[4]) * 1000LL;
	int nodelay = atoi(argv[5]);
	long linger_ms = atol(argv[6]);

	int fd = socket(AF_INET, SOCK_STREAM, 0);
	if (fd < 0) { perror("socket"); return 1; }
	struct sockaddr_in a;
	memset(&a, 0, sizeof a);
	a.sin_family = AF_INET;
	a.sin_port = htons(port);
	inet_pton(AF_INET, argv[1], &a.sin_addr);
	if (connect(fd, (struct sockaddr *)&a, sizeof a) < 0) { perror("connect"); return 1; }
	if (nodelay) {
		int one = 1;
		if (setsockopt(fd, IPPROTO_TCP, TCP_NODELAY, &one, sizeof one) < 0)
			perror("TCP_NODELAY");
	}

	long long t0 = now_ns(), maxlate = 0, sumlate = 0;
	long written = 0;
	for (long i = 0; i < count; i++) {
		long long due = t0 + i * interval;
		long long t;
		while ((t = now_ns()) < due)
			;
		if (t - due > maxlate) maxlate = t - due;
		sumlate += t - due;
		if (write(fd, "x", 1) != 1) { perror("write"); break; }
		written++;
	}
	long long t1 = now_ns();
	printf("client_written=%ld\n", written);
	printf("client_loop_ms=%lld\n", (t1 - t0) / 1000000LL);
	printf("client_write_late_max_us=%lld\n", maxlate / 1000LL);
	printf("client_write_late_avg_us=%lld\n", written ? sumlate / written / 1000LL : 0);
	fflush(stdout);
	/* 写完后留一会儿，让还没发出去的数据靠 ACK 或定时器发完，再正常 close */
	struct timespec ts = { linger_ms / 1000, (linger_ms % 1000) * 1000000L };
	nanosleep(&ts, NULL);
	close(fd);
	return 0;
}
