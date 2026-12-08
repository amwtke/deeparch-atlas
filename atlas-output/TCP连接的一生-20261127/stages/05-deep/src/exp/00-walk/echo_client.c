/* 最小的 echo 客户端：连到 <服务端IP>:9000，从标准输入每读一行就发过去，
 * 再把服务端发回来的内容打印出来。标准输入结束时关闭连接。 */
#include <arpa/inet.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>

static void die(const char *what) { perror(what); exit(1); }

int main(int argc, char **argv) {
    if (argc < 2) { fprintf(stderr, "用法: %s <服务端IP>\n", argv[0]); return 2; }

    int fd = socket(AF_INET, SOCK_STREAM, 0);           /* 要一个 TCP socket */
    if (fd < 0) die("socket");

    struct sockaddr_in addr = {0};
    addr.sin_family = AF_INET;
    addr.sin_port = htons(9000);
    if (inet_pton(AF_INET, argv[1], &addr.sin_addr) != 1) die("inet_pton");
    if (connect(fd, (struct sockaddr *)&addr, sizeof addr) < 0) die("connect");

    char line[1024], buf[1024];
    while (fgets(line, sizeof line, stdin)) {           /* 每读到一行 */
        size_t len = strlen(line);
        if (write(fd, line, len) != (ssize_t)len) die("write");   /* 发过去 */
        ssize_t n = read(fd, buf, sizeof buf);          /* 等服务端发回来 */
        if (n <= 0) die("read");
        printf("echo: %.*s", (int)n, buf);
        fflush(stdout);
    }
    close(fd);                                          /* 关闭连接 */
    return 0;
}
