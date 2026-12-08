/* slow_server：监听 9000，accept 一条连接，然后每次读 16 KB、睡 5 毫秒，一直读到 EOF 或出错。
 * 最后打印一行：server_total=<读到的字节数> server_end=<eof|ECONNRESET|errno=N> server_secs=<秒>
 * 用法：slow_server <端口> */
#include <arpa/inet.h>
#include <errno.h>
#include <netinet/in.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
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
	int port = argc > 1 ? atoi(argv[1]) : 9000;
	int one = 1;
	char buf[16384];
	size_t total = 0;
	const char *end = "eof";
	char errbuf[32];
	double t0, t1;

	alarm(100); /* 时间上限 */
	int ls = socket(AF_INET, SOCK_STREAM, 0);
	setsockopt(ls, SOL_SOCKET, SO_REUSEADDR, &one, sizeof one);
	struct sockaddr_in a = { .sin_family = AF_INET, .sin_port = htons(port), .sin_addr.s_addr = htonl(INADDR_ANY) };
	if (bind(ls, (struct sockaddr *)&a, sizeof a) < 0 || listen(ls, 8) < 0) {
		perror("bind/listen");
		return 1;
	}
	printf("listening\n");
	fflush(stdout);
	int fd = accept(ls, NULL, NULL);
	if (fd < 0) {
		perror("accept");
		return 1;
	}
	t0 = now();
	for (;;) {
		ssize_t n = read(fd, buf, sizeof buf);
		if (n > 0) {
			total += n;
			usleep(5000);
			continue;
		}
		if (n == 0)
			break;
		if (errno == ECONNRESET) {
			end = "ECONNRESET";
		} else {
			snprintf(errbuf, sizeof errbuf, "errno=%d", errno);
			end = errbuf;
		}
		break;
	}
	t1 = now();
	printf("server_total=%zu server_end=%s server_secs=%.3f\n", total, end, t1 - t0);
	fflush(stdout);
	close(fd);
	close(ls);
	return 0;
}
