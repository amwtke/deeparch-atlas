/* 最小的 echo 服务端：在 9000 端口等连接，收到什么就原样发回去。
 * 一次只服务一个连接。可选参数：接受连接后先睡几秒再开始读（§3.5 用）。 */
#include <arpa/inet.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/socket.h>
#include <unistd.h>

static void die(const char *what) { perror(what); exit(1); }

int main(int argc, char **argv) {
    int delay = argc > 1 ? atoi(argv[1]) : 0;

    int lfd = socket(AF_INET, SOCK_STREAM, 0);          /* 要一个 TCP socket */
    if (lfd < 0) die("socket");

    struct sockaddr_in addr = {0};
    addr.sin_family = AF_INET;
    addr.sin_addr.s_addr = htonl(INADDR_ANY);           /* 本机任何一个 IP 都收 */
    addr.sin_port = htons(9000);                        /* 端口 9000 */
    if (bind(lfd, (struct sockaddr *)&addr, sizeof addr) < 0) die("bind");
    if (listen(lfd, 16) < 0) die("listen");             /* 开始接受连接 */

    for (;;) {
        int cfd = accept(lfd, NULL, NULL);              /* 等一个连接，拿到新的 fd */
        if (cfd < 0) die("accept");
        if (delay > 0) sleep(delay);

        char buf[1024];
        ssize_t n;
        while ((n = read(cfd, buf, sizeof buf)) > 0)    /* 读到多少 */
            if (write(cfd, buf, n) != n) die("write");  /* 就写回多少 */
        close(cfd);                                     /* 对方关了，这边也关 */
    }
}
