/* listen(backlog)，一直不 accept；收到 SIGUSR1 后一次把队列里的连接 accept 光并统计，然后继续挂着。
 * 用法：acq_listen <port> <backlog> */
#define _GNU_SOURCE
#include <arpa/inet.h>
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <time.h>
#include <unistd.h>

static volatile sig_atomic_t drain;
static void on_usr1(int s) { (void)s; drain = 1; }

static double now(void)
{
	struct timespec t;
	clock_gettime(CLOCK_MONOTONIC, &t);
	return t.tv_sec + t.tv_nsec / 1e9;
}

int main(int argc, char **argv)
{
	if (argc < 3) { fprintf(stderr, "usage: %s port backlog\n", argv[0]); return 2; }
	int port = atoi(argv[1]), backlog = atoi(argv[2]);
	int fd = socket(AF_INET, SOCK_STREAM, 0);
	int one = 1;
	setsockopt(fd, SOL_SOCKET, SO_REUSEADDR, &one, sizeof one);
	struct sockaddr_in a = { .sin_family = AF_INET, .sin_port = htons(port) };
	a.sin_addr.s_addr = htonl(INADDR_ANY);
	if (bind(fd, (struct sockaddr *)&a, sizeof a) < 0) { perror("bind"); return 1; }
	if (listen(fd, backlog) < 0) { perror("listen"); return 1; }
	struct sigaction sa = { .sa_handler = on_usr1 };
	sigaction(SIGUSR1, &sa, NULL);
	setvbuf(stdout, NULL, _IOLBF, 0);
	printf("listening port=%d backlog=%d\n", port, backlog);

	while (!drain)
		sleep(1);

	fcntl(fd, F_SETFL, fcntl(fd, F_GETFL) | O_NONBLOCK);
	long n = 0;
	double t0 = now();
	for (;;) {
		int c = accept(fd, NULL, NULL);
		if (c < 0) {
			if (errno == EINTR) continue;
			break;	/* EAGAIN：队列空了 */
		}
		close(c);
		n++;
	}
	printf("drained=%ld drain_ms=%.1f\n", n, (now() - t0) * 1000);
	for (;;)
		sleep(1);
}
