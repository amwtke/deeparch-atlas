/* 小服务端：收到 EOF 为止只读不回。用法： nl_server <port> <quickack 0|1> <总时限秒> [accept 之后先不读，睡多少毫秒，默认 0]
 * quickack=1：每次 read 返回后都对这条连接再设一次 TCP_QUICKACK，
 * 让接收方不做延迟确认（这个选项不是永久的，内核会自己清掉，所以要每次设）。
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

#ifndef TCP_QUICKACK
#define TCP_QUICKACK 12
#endif

static long long now_ns(void)
{
	struct timespec ts;
	clock_gettime(CLOCK_MONOTONIC, &ts);
	return (long long)ts.tv_sec * 1000000000LL + ts.tv_nsec;
}

int main(int argc, char **argv)
{
	if (argc != 4 && argc != 5) {
		fprintf(stderr, "usage: %s port quickack limit_s [hold_ms]\n", argv[0]);
		return 2;
	}
	int port = atoi(argv[1]);
	int quickack = atoi(argv[2]);
	long long limit = atoll(argv[3]) * 1000000000LL;

	int ls = socket(AF_INET, SOCK_STREAM, 0);
	int one = 1;
	setsockopt(ls, SOL_SOCKET, SO_REUSEADDR, &one, sizeof one);
	struct sockaddr_in a;
	memset(&a, 0, sizeof a);
	a.sin_family = AF_INET;
	a.sin_port = htons(port);
	a.sin_addr.s_addr = htonl(INADDR_ANY);
	if (bind(ls, (struct sockaddr *)&a, sizeof a) < 0) { perror("bind"); return 1; }
	listen(ls, 8);
	int fd = accept(ls, NULL, NULL);
	if (fd < 0) { perror("accept"); return 1; }

	if (argc == 5)
		usleep(atoi(argv[4]) * 1000);   /* 这段时间内应用不 read，确认只能靠内核自己的延迟确认定时器 */
	long long t0 = now_ns(), tfirst = 0, tlast = 0;
	long total = 0, reads = 0;
	char buf[65536];
	while (now_ns() - t0 < limit) {
		ssize_t n = read(fd, buf, sizeof buf);
		if (n <= 0) break;
		if (!tfirst) tfirst = now_ns();
		tlast = now_ns();
		total += n;
		reads++;
		if (quickack)
			setsockopt(fd, IPPROTO_TCP, TCP_QUICKACK, &one, sizeof one);
	}
	printf("server_bytes=%ld\n", total);
	printf("server_reads=%ld\n", reads);
	printf("server_first_to_last_ms=%lld\n", tfirst ? (tlast - tfirst) / 1000000LL : 0);
	fflush(stdout);
	close(fd);
	close(ls);
	return 0;
}
