/* bulk_client：连上 server，一口气 write 指定字节数，read 之前量一下发送队列，马上 close，
 * 然后保持进程活着几秒（让脚本在"进程还在、连接记录已经没人管"的时候去看 ss）。
 * 用法：bulk_client <ip> <端口> <字节数> <close 之后保持的秒数>
 * 发送缓冲区用 SO_SNDBUFFORCE 开到 4 MB（root 才行，不受 net.core.wmem_max 限制），
 * 这样 write 一次就把全部数据收下，不会因为缓冲区满而等对方读。 */
#include <arpa/inet.h>
#include <errno.h>
#include <linux/sockios.h>
#include <netinet/in.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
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
	if (argc < 5) {
		fprintf(stderr, "usage: %s ip port bytes hold_secs\n", argv[0]);
		return 2;
	}
	size_t want = strtoull(argv[3], NULL, 10), done = 0;
	int hold = atoi(argv[4]);
	int sndbuf = 4 * 1024 * 1024;
	static char buf[65536];
	int outq = -1, nsd = -1;
	double t0, t1, t2;

	alarm(100); /* 时间上限 */
	memset(buf, 'x', sizeof buf);
	int fd = socket(AF_INET, SOCK_STREAM, 0);
	if (setsockopt(fd, SOL_SOCKET, SO_SNDBUFFORCE, &sndbuf, sizeof sndbuf) < 0)
		perror("SO_SNDBUFFORCE");
	struct sockaddr_in a = { .sin_family = AF_INET, .sin_port = htons(atoi(argv[2])) };
	inet_pton(AF_INET, argv[1], &a.sin_addr);
	if (connect(fd, (struct sockaddr *)&a, sizeof a) < 0) {
		perror("connect");
		return 1;
	}
	t0 = now();
	while (done < want) {
		size_t chunk = want - done < sizeof buf ? want - done : sizeof buf;
		ssize_t n = write(fd, buf, chunk);
		if (n < 0) {
			perror("write");
			break;
		}
		done += n;
	}
	t1 = now();
	ioctl(fd, SIOCOUTQ, &outq);    /* write_seq - snd_una：还没被对方确认的 */
	ioctl(fd, SIOCOUTQNSD, &nsd);  /* write_seq - snd_nxt：还没发出去的 */
	printf("client_written=%zu client_write_ms=%.2f client_outq_at_close=%d client_notsent_at_close=%d\n",
	       done, (t1 - t0) * 1e3, outq, nsd);
	close(fd);
	t2 = now();
	printf("client_close_us=%.0f\n", (t2 - t1) * 1e6);
	printf("CLOSED\n");
	fflush(stdout);
	sleep(hold);
	return 0;
}
