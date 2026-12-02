/* §3.5 用的客户端：连上以后连续 write 三次，每次 2 个字节，
 * 然后等服务端把 6 个字节都发回来，再关闭连接。 */
#include <arpa/inet.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/socket.h>
#include <unistd.h>

static void die(const char *what) { perror(what); exit(1); }

int main(int argc, char **argv) {
    if (argc < 2) { fprintf(stderr, "用法: %s <服务端IP>\n", argv[0]); return 2; }

    int fd = socket(AF_INET, SOCK_STREAM, 0);
    if (fd < 0) die("socket");

    struct sockaddr_in addr = {0};
    addr.sin_family = AF_INET;
    addr.sin_port = htons(9000);
    if (inet_pton(AF_INET, argv[1], &addr.sin_addr) != 1) die("inet_pton");
    if (connect(fd, (struct sockaddr *)&addr, sizeof addr) < 0) die("connect");

    if (write(fd, "ab", 2) != 2) die("write");          /* 第 1 次 */
    if (write(fd, "cd", 2) != 2) die("write");          /* 第 2 次 */
    if (write(fd, "ef", 2) != 2) die("write");          /* 第 3 次 */

    char buf[64];
    int got = 0;
    while (got < 6) {                                   /* 等 6 个字节都回来 */
        ssize_t n = read(fd, buf + got, sizeof buf - got);
        if (n <= 0) die("read");
        got += n;
    }
    printf("echo: %.*s\n", got, buf);
    close(fd);
    return 0;
}
