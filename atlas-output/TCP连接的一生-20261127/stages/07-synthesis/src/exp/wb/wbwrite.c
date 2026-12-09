/* wbwrite: 往一个文件里顺序写，量每次 write 的耗时。
 * 用法: wbwrite <文件> <总字节数> <每次 write 字节数> <exit|fsync>
 * 所有记录打到标准错误，时间都是相对开始的毫秒（CLOCK_MONOTONIC）；
 * START / LAST_WRITE_RETURN / FSYNC_RETURN / EXIT 另带一个 boot_s（CLOCK_BOOTTIME，
 * 和 /proc/uptime 同一个时钟），好和采样脚本的时间对上。 */
#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <fcntl.h>
#include <unistd.h>
#include <errno.h>
#include <time.h>

static double now_ms(clockid_t c) {
    struct timespec ts;
    clock_gettime(c, &ts);
    return ts.tv_sec * 1000.0 + ts.tv_nsec / 1e6;
}

int main(int argc, char **argv) {
    if (argc != 5) {
        fprintf(stderr, "usage: %s file total_bytes write_bytes exit|fsync\n", argv[0]);
        return 2;
    }
    const char *path = argv[1];
    long long total = atoll(argv[2]);
    long chunk = atol(argv[3]);
    int do_fsync = strcmp(argv[4], "fsync") == 0;
    if (!do_fsync && strcmp(argv[4], "exit") != 0) {
        fprintf(stderr, "mode must be exit or fsync\n");
        return 2;
    }

    char *buf = malloc(chunk);
    if (!buf) return 1;
    memset(buf, 'x', chunk);

    int fd = open(path, O_WRONLY | O_CREAT | O_TRUNC, 0644);
    if (fd < 0) { perror("open"); return 1; }

    double t0 = now_ms(CLOCK_MONOTONIC);
    fprintf(stderr, "START total=%lld chunk=%ld mode=%s boot_s=%.3f\n",
            total, chunk, argv[4], now_ms(CLOCK_BOOTTIME) / 1000.0);

    long long done = 0, next_report = 16LL << 20;
    double max_ms = 0, slow_total = 0;
    long nwrites = 0, slow_cnt = 0, slow150_cnt = 0;

    while (done < total) {
        long n = chunk;
        if (total - done < n) n = (long)(total - done);
        double a = now_ms(CLOCK_MONOTONIC);
        ssize_t r = write(fd, buf, n);
        double b = now_ms(CLOCK_MONOTONIC);
        if (r < 0) { if (errno == EINTR) continue; perror("write"); return 1; }
        done += r;
        nwrites++;
        double d = b - a;
        if (d > max_ms) max_ms = d;
        if (d > 150.0) slow150_cnt++;
        if (d > 10.0) { slow_cnt++; slow_total += d; }
        if (done >= next_report) {
            fprintf(stderr, "PROGRESS bytes=%lld t_ms=%.1f\n", done, b - t0);
            next_report += 16LL << 20;
        }
    }
    fprintf(stderr, "LAST_WRITE_RETURN t_ms=%.1f boot_s=%.3f\n",
            now_ms(CLOCK_MONOTONIC) - t0, now_ms(CLOCK_BOOTTIME) / 1000.0);

    if (do_fsync) {
        fprintf(stderr, "FSYNC_START t_ms=%.1f\n", now_ms(CLOCK_MONOTONIC) - t0);
        if (fsync(fd) < 0) perror("fsync");
        fprintf(stderr, "FSYNC_RETURN t_ms=%.1f boot_s=%.3f\n",
                now_ms(CLOCK_MONOTONIC) - t0, now_ms(CLOCK_BOOTTIME) / 1000.0);
    }
    close(fd);
    fprintf(stderr, "STATS writes=%ld max_write_ms=%.3f slow_over_10ms_count=%ld slow_over_10ms_total_ms=%.1f slow_over_150ms_count=%ld\n",
            nwrites, max_ms, slow_cnt, slow_total, slow150_cnt);
    fprintf(stderr, "EXIT t_ms=%.1f boot_s=%.3f\n",
            now_ms(CLOCK_MONOTONIC) - t0, now_ms(CLOCK_BOOTTIME) / 1000.0);
    return 0;
}
