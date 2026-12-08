/* 第五篇 02：客户端。从标准输入读命令，一行一条，做完打印一行 DONE。
 *   grow <总数> <时限秒>      连到总数为止，或者到时限、端口用完、内存涨了 1.5 GB 就停
 *   pingpong <old|mid|new|编号> <次数> <标签>
 *                            在某一条连接上发 1 个字节、等回 1 个字节，量每一趟的往返时间
 *   quit
 * 输出里 "KV 名字=数值" 的行，由 run.sh 汇进 summary。
 * 用法：lk_client <服务端地址> <端口> */
#define _GNU_SOURCE
#include <arpa/inet.h>
#include <errno.h>
#include <netinet/in.h>
#include <netinet/tcp.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/resource.h>
#include <sys/socket.h>
#include <time.h>
#include <unistd.h>

#define MAXCONN 200000
#define MEM_CAP_KB (1500L * 1024)

static int *fds;
static int nconn;
static struct sockaddr_in srv;

static double now(void)
{
	struct timespec ts;
	clock_gettime(CLOCK_MONOTONIC, &ts);
	return ts.tv_sec + ts.tv_nsec / 1e9;
}

static long memavail_kb(void)
{
	FILE *f = fopen("/proc/meminfo", "r");
	char line[256];
	long v = -1;
	if (!f)
		return -1;
	while (fgets(line, sizeof(line), f))
		if (sscanf(line, "MemAvailable: %ld kB", &v) == 1)
			break;
	fclose(f);
	return v;
}

static int cmp_d(const void *a, const void *b)
{
	double x = *(const double *)a, y = *(const double *)b;
	return x < y ? -1 : x > y;
}

static void do_grow(int target, double deadline)
{
	double t0 = now(), last = t0, ms_last = -1;
	long mem0 = memavail_kb();
	int start = nconn;
	const char *why = "reached";
	int one = 1;
	struct linger lg = { 1, 0 };

	if (target > MAXCONN)
		target = MAXCONN;
	while (nconn < target) {
		if (now() - t0 > deadline) { why = "deadline"; break; }
		int fd = socket(AF_INET, SOCK_STREAM, 0);
		if (fd < 0) { why = strerror(errno); break; }
		setsockopt(fd, IPPROTO_TCP, TCP_NODELAY, &one, sizeof(one));
		setsockopt(fd, SOL_SOCKET, SO_LINGER, &lg, sizeof(lg));
		if (connect(fd, (struct sockaddr *)&srv, sizeof(srv)) != 0) {
			why = strerror(errno);
			close(fd);
			break;
		}
		fds[nconn++] = fd;
		if (nconn % 1000 == 0) {
			double t = now();
			ms_last = (t - last) * 1000.0 / 1000.0;
			printf("STEP n=%d ms_per_conn=%.3f\n", nconn, ms_last);
			last = t;
			if (mem0 > 0 && mem0 - memavail_kb() > MEM_CAP_KB) { why = "mem"; break; }
		}
	}
	double dt = now() - t0;
	int made = nconn - start;
	printf("KV grow_reached=%d\n", nconn);
	printf("KV grow_stop=%s\n", why);
	printf("KV grow_seconds=%.3f\n", dt);
	if (made > 0)
		printf("KV grow_ms_per_conn_avg=%.3f\n", dt * 1000.0 / made);
	if (ms_last >= 0)
		printf("KV grow_ms_per_conn_last1000=%.3f\n", ms_last);
	long m1 = memavail_kb();
	if (mem0 > 0 && m1 > 0)
		printf("KV grow_mem_used_mb=%ld\n", (mem0 - m1) / 1024);
}

static void do_pingpong(const char *pos, int count, const char *label)
{
	int idx;
	if (nconn == 0) { printf("# no connection\n"); return; }
	if (!strcmp(pos, "old")) idx = 0;
	else if (!strcmp(pos, "mid")) idx = nconn / 2;
	else if (!strcmp(pos, "new")) idx = nconn - 1;
	else idx = atoi(pos);
	if (idx < 0 || idx >= nconn) { printf("# bad index\n"); return; }
	int fd = fds[idx];
	double *v = malloc(sizeof(double) * count);
	char b = 'x';
	for (int i = -200; i < count; i++) {	/* 前 200 趟热身，不记 */
		double t = now();
		if (write(fd, &b, 1) != 1) { printf("# write failed\n"); free(v); return; }
		if (read(fd, &b, 1) != 1) { printf("# read failed\n"); free(v); return; }
		if (i >= 0)
			v[i] = (now() - t) * 1e6;
	}
	qsort(v, count, sizeof(double), cmp_d);
	double sum = 0;
	for (int i = 0; i < count; i++) sum += v[i];
	printf("# pingpong conn_index=%d of %d\n", idx, nconn);
	printf("KV rtt_%s_p50_us=%.1f\n", label, v[count / 2]);
	printf("KV rtt_%s_p90_us=%.1f\n", label, v[count * 9 / 10]);
	printf("KV rtt_%s_p99_us=%.1f\n", label, v[count * 99 / 100]);
	printf("KV rtt_%s_mean_us=%.1f\n", label, sum / count);
	printf("KV rtt_%s_max_us=%.1f\n", label, v[count - 1]);
	free(v);
}

int main(int argc, char **argv)
{
	if (argc < 3) {
		fprintf(stderr, "usage: %s <server-ip> <port>\n", argv[0]);
		return 2;
	}
	struct rlimit rl = { 200000, 200000 };
	if (setrlimit(RLIMIT_NOFILE, &rl) != 0)
		perror("setrlimit");
	fds = malloc(sizeof(int) * MAXCONN);
	srv.sin_family = AF_INET;
	srv.sin_port = htons(atoi(argv[2]));
	inet_pton(AF_INET, argv[1], &srv.sin_addr);
	setvbuf(stdout, NULL, _IOLBF, 0);

	char line[256];
	while (fgets(line, sizeof(line), stdin)) {
		char c1[64] = "", c2[64] = "", c3[64] = "", cmd[64] = "";
		int n = sscanf(line, "%63s %63s %63s %63s", cmd, c1, c2, c3);
		if (n < 1)
			continue;
		if (!strcmp(cmd, "grow") && n >= 3)
			do_grow(atoi(c1), atof(c2));
		else if (!strcmp(cmd, "pingpong") && n >= 4)
			do_pingpong(c1, atoi(c2), c3);
		else if (!strcmp(cmd, "quit"))
			break;
		else
			printf("# unknown command\n");
		printf("DONE\n");
	}
	return 0;
}
