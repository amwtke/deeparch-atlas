/* stuck_reader.c <port> <phase1_sec> <small_rcvbuf> <hold_sec> <after_sec> [restore_rcvbuf]
 *
 * 服务端，用普通 TCP socket，分四段：
 *  1) accept 一条连接，正常读 phase1_sec 秒（读到的字节丢掉）。这一段让接收缓冲区
 *     自己长大，通告出大窗口。
 *  2) small_rcvbuf > 0 时，用 setsockopt(SO_RCVBUF) 把接收缓冲区改成这个值
 *     （内核会翻倍；太小会被抬到下限）。0 表示不改。
 *  3) 用 poll 等到接收队列里有数据，然后调一次 recv，往一块 userfaultfd 登记过、
 *     但没有人应答缺页的内存里收。recv 在拷贝第一页时卡住，这期间 tcp_recvmsg
 *     一直占着这条连接的锁（lock_sock 到 release_sock 之间）。
 *     hold_sec 秒以后，另一个线程关掉 userfaultfd，卡住的缺页因此继续，recv 返回。
 *  4) recv 返回后，给了 restore_rcvbuf 就先把接收缓冲区改回这个值，再继续正常读
 *     after_sec 秒（每秒报一次读到多少字节），然后退出。
 *
 * 全部时间用 CLOCK_MONOTONIC，输出带 "t=" 毫秒（相对 accept 的时刻）。
 * userfaultfd 需要 root。
 */
#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <stdint.h>
#include <time.h>
#include <poll.h>
#include <pthread.h>
#include <sys/socket.h>
#include <sys/syscall.h>
#include <sys/mman.h>
#include <sys/ioctl.h>
#include <fcntl.h>
#include <netinet/in.h>
#include <netinet/tcp.h>
#include <arpa/inet.h>
#include <linux/userfaultfd.h>

#define MEMSZ (1024 * 1024)

static struct timespec T0;
static double now_ms(void)
{
	struct timespec t;
	clock_gettime(CLOCK_MONOTONIC, &t);
	return (t.tv_sec - T0.tv_sec) * 1e3 + (t.tv_nsec - T0.tv_nsec) / 1e6;
}
#define LOGF(...) do { printf("t=%.1fms ", now_ms()); printf(__VA_ARGS__); fflush(stdout); } while (0)

static int g_uffd = -1;
static int g_hold_sec;
static void *releaser(void *arg)
{
	(void)arg;
	struct timespec ts = { .tv_sec = g_hold_sec, .tv_nsec = 0 };
	nanosleep(&ts, NULL);
	LOGF("release: close(uffd)\n");
	close(g_uffd);
	return NULL;
}

static long drain(int fd, double sec, int *err)  /* 读 sec 秒，返回读到的字节数 */
{
	static char buf[256 * 1024];
	long total = 0;
	double end = now_ms() + sec * 1000;
	while (now_ms() < end) {
		struct pollfd p = { .fd = fd, .events = POLLIN };
		int r = poll(&p, 1, 100);
		if (r <= 0) continue;
		ssize_t n = recv(fd, buf, sizeof(buf), 0);
		if (n <= 0) { if (err) *err = (n < 0); break; }
		total += n;
	}
	return total;
}

int main(int argc, char **argv)
{
	if (argc < 6) {
		fprintf(stderr, "usage: %s port phase1_sec small_rcvbuf hold_sec after_sec\n", argv[0]);
		return 2;
	}
	int port = atoi(argv[1]);
	double p1 = atof(argv[2]);
	int small = atoi(argv[3]);
	g_hold_sec = atoi(argv[4]);
	double after = atof(argv[5]);
	int restore = argc > 6 ? atoi(argv[6]) : 0;

	int lfd = socket(AF_INET, SOCK_STREAM, 0);
	int one = 1;
	setsockopt(lfd, SOL_SOCKET, SO_REUSEADDR, &one, sizeof(one));
	struct sockaddr_in a = { .sin_family = AF_INET, .sin_port = htons(port) };
	if (bind(lfd, (void *)&a, sizeof(a)) < 0 || listen(lfd, 8) < 0) { perror("bind/listen"); return 1; }
	printf("listening on %d pid=%d\n", port, (int)getpid()); fflush(stdout);
	int cfd = accept(lfd, NULL, NULL);
	if (cfd < 0) { perror("accept"); return 1; }
	clock_gettime(CLOCK_MONOTONIC, &T0);
	LOGF("accepted\n");

	/* userfaultfd 和内存先准备好，不影响连接 */
	g_uffd = syscall(SYS_userfaultfd, O_CLOEXEC);
	if (g_uffd < 0) { perror("userfaultfd"); return 1; }
	struct uffdio_api api = { .api = UFFD_API, .features = 0 };
	if (ioctl(g_uffd, UFFDIO_API, &api) < 0) { perror("UFFDIO_API"); return 1; }
	void *mem = mmap(NULL, MEMSZ, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
	struct uffdio_register reg = { .range = { (unsigned long)mem, MEMSZ }, .mode = UFFDIO_REGISTER_MODE_MISSING };
	if (ioctl(g_uffd, UFFDIO_REGISTER, &reg) < 0) { perror("UFFDIO_REGISTER"); return 1; }

	/* 1) 正常读 */
	int err = 0;
	long n1 = drain(cfd, p1, &err);
	int rb;
	socklen_t l = sizeof(rb);
	getsockopt(cfd, SOL_SOCKET, SO_RCVBUF, &rb, &l);
	LOGF("phase1 done: read %ld bytes, SO_RCVBUF=%d\n", n1, rb);

	/* 2) 改小接收缓冲区 */
	if (small > 0) {
		setsockopt(cfd, SOL_SOCKET, SO_RCVBUF, &small, sizeof(small));
		getsockopt(cfd, SOL_SOCKET, SO_RCVBUF, &rb, &l);
		LOGF("set SO_RCVBUF=%d -> now %d\n", small, rb);
	}

	/* 3) 等队列里有数据，再进卡住的 recv */
	struct pollfd p = { .fd = cfd, .events = POLLIN };
	poll(&p, 1, 5000);
	pthread_t th;
	pthread_create(&th, NULL, releaser, NULL);
	LOGF("recv into uffd memory (expected to hang for %d s)\n", g_hold_sec);
	ssize_t n = recv(cfd, mem, MEMSZ, 0);
	LOGF("recv returned %zd\n", n);
	pthread_join(th, NULL);

	/* 4) 放手以后正常读，每秒报一次读到多少字节 */
	if (restore > 0) {
		setsockopt(cfd, SOL_SOCKET, SO_RCVBUF, &restore, sizeof(restore));
		getsockopt(cfd, SOL_SOCKET, SO_RCVBUF, &rb, &l);
		LOGF("restore SO_RCVBUF=%d -> now %d\n", restore, rb);
	}
	long n2 = 0;
	for (int k = 1; k <= (int)after; k++) {
		long b = drain(cfd, 1.0, &err);
		n2 += b;
		LOGF("after second %d: read %ld bytes\n", k, b);
	}
	LOGF("after: read %ld bytes in total\n", n2);
	return 0;
}
