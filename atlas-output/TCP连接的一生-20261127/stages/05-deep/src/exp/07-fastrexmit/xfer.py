#!/usr/bin/env python3
# 07 的传文件小程序。server：收到连接后一直读到对方关闭写端，再回 1 个字节 K。
#                    client：连上以后写一个"已连上"标记文件，等 run.sh 放行（等它把丢包加上去），
#                            再发 SIZE_MB 兆字节，发完关闭写端，等到 K。
# 用法：xfer.py server PORT OUTJSON TIMEOUT_S
#       xfer.py client HOST PORT SIZE_MB TIMEOUT_S OUTJSON MARKER GOFILE
import json, os, socket, sys, time

def now():
    return time.monotonic()

def server(port, outjson, timeout):
    t_end = now() + timeout
    ls = socket.socket()
    ls.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    ls.bind(("0.0.0.0", port))
    ls.listen(4)
    ls.settimeout(max(0.1, t_end - now()))
    res = {"bytes": 0, "done": 0, "elapsed": None}
    try:
        c, _ = ls.accept()
    except socket.timeout:
        json.dump(res, open(outjson, "w")); return
    first = None
    total = 0
    try:
        while True:
            left = t_end - now()
            if left <= 0:
                break
            c.settimeout(left)
            b = c.recv(1 << 20)
            if not b:
                res["done"] = 1
                break
            if first is None:
                first = now()
            total += len(b)
        if res["done"]:
            c.sendall(b"K")
    except socket.timeout:
        pass
    except OSError:
        pass
    res["bytes"] = total
    res["elapsed"] = None if first is None else round(now() - first, 3)
    json.dump(res, open(outjson, "w"))
    try:
        c.close()
    except OSError:
        pass

def client(host, port, size_mb, timeout, outjson, marker, gofile):
    total = size_mb * 1024 * 1024
    s = socket.socket()
    s.settimeout(10)
    s.connect((host, port))
    open(marker, "w").write("connected\n")
    t_wait = now() + 10
    while not os.path.exists(gofile) and now() < t_wait:
        time.sleep(0.01)
    t0 = now()
    t_end = t0 + timeout
    chunk = b"x" * 65536
    sent = 0
    res = {"sent": 0, "done": 0, "elapsed": None, "send_elapsed": None}
    try:
        while sent < total:
            left = t_end - now()
            if left <= 0:
                raise socket.timeout()
            s.settimeout(left)
            n = s.send(chunk[:min(len(chunk), total - sent)])
            sent += n
        res["send_elapsed"] = round(now() - t0, 3)
        s.shutdown(socket.SHUT_WR)
        left = t_end - now()
        s.settimeout(max(0.1, left))
        b = s.recv(1)
        if b == b"K":
            res["done"] = 1
    except (socket.timeout, OSError):
        pass
    res["sent"] = sent
    res["elapsed"] = round(now() - t0, 3)
    json.dump(res, open(outjson, "w"))
    s.close()

if __name__ == "__main__":
    m = sys.argv[1]
    if m == "server":
        server(int(sys.argv[2]), sys.argv[3], float(sys.argv[4]))
    else:
        client(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), float(sys.argv[5]),
               sys.argv[6], sys.argv[7], sys.argv[8])
