#!/usr/bin/env python3
# 接收端：把接收缓冲区设得很小，accept 以后不读，等到 go 文件出现才开始读，读到对方关连接为止。
# 用法：python3 zwserver.py <go文件> <端口> <最长秒数>
import os, socket, sys, time

go, port, limit = sys.argv[1], int(sys.argv[2]), float(sys.argv[3])
t0 = time.monotonic()
ls = socket.socket()
ls.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
ls.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 65536)   # 在 listen 之前设，连接继承它
ls.bind(("10.0.2.2", port))
ls.listen(4)
print("listening t=%.6f" % time.monotonic(), flush=True)
ls.settimeout(limit)
c, _ = ls.accept()
print("accepted t=%.6f" % time.monotonic(), flush=True)
while not os.path.exists(go):
    if time.monotonic() - t0 > limit:
        print("gave_up_waiting_go t=%.6f" % time.monotonic(), flush=True)
        sys.exit(1)
    time.sleep(0.002)
print("start_read t=%.6f" % time.monotonic(), flush=True)
c.settimeout(limit)
total = 0
mark = 0
try:
    while True:
        b = c.recv(65536)
        if not b:
            break
        total += len(b)
        if True:
            mark = total
            print("recv=%d t=%.6f" % (total, time.monotonic()), flush=True)
except socket.timeout:
    print("recv_timeout", flush=True)
print("eof recv=%d t=%.6f" % (total, time.monotonic()), flush=True)
c.close()
