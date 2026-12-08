#!/usr/bin/env python3
"""08 cwnd 实验用的传输程序，只用标准库。
  xfer.py server PORT NCONN            收 NCONN 条连接，每条读到对方关写端，再关掉
  xfer.py client HOST PORT NCONN NBYTES  同时开 NCONN 条连接，每条发 NBYTES 字节
时间都用 time.monotonic()。客户端的"用时"是从所有连接同时开始，到最后一条连接读到
服务端关闭(也就是服务端把数据全部收完)为止。超过 DEADLINE 秒还没发完就停，记成没完成。
"""
import socket, sys, threading, time

DEADLINE = 100.0
CHUNK = 256 * 1024


def server(port, nconn):
    ls = socket.socket()
    ls.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    ls.bind(("0.0.0.0", port))
    ls.listen(16)
    ls.settimeout(DEADLINE + 10)
    print("ready", flush=True)
    res = {}

    def serve(i, c):
        c.settimeout(DEADLINE + 10)
        n = 0
        t_first = None
        try:
            while True:
                b = c.recv(1 << 20)
                if not b:
                    break
                if t_first is None:
                    t_first = time.monotonic()
                n += len(b)
        except OSError as e:
            print("conn %d error %s" % (i, e), flush=True)
        t_end = time.monotonic()
        res[i] = (n, (t_end - t_first) if t_first else 0.0)
        try:
            c.close()
        except OSError:
            pass

    ths = []
    try:
        for i in range(nconn):
            c, _ = ls.accept()
            t = threading.Thread(target=serve, args=(i, c))
            t.start()
            ths.append(t)
    except OSError as e:
        print("accept error %s" % e, flush=True)
    for t in ths:
        t.join()
    for i in sorted(res):
        print("srv conn=%d bytes=%d read_secs=%.3f" % (i, res[i][0], res[i][1]), flush=True)


def client(host, port, nconn, nbytes):
    res = {}
    barrier = threading.Barrier(nconn)
    buf = b"x" * CHUNK
    t_begin = []

    def one(i):
        s = socket.socket()
        s.connect((host, port))
        s.settimeout(1.0)
        barrier.wait()
        t0 = time.monotonic()
        if i == 0:
            t_begin.append(t0)
        sent = 0
        done = False
        while sent < nbytes:
            if time.monotonic() - t0 > DEADLINE:
                break
            want = min(CHUNK, nbytes - sent)
            try:
                sent += s.send(buf[:want])
            except socket.timeout:
                continue
            except OSError as e:
                print("conn %d send error %s" % (i, e), flush=True)
                break
        if sent >= nbytes:
            try:
                s.shutdown(socket.SHUT_WR)
                while time.monotonic() - t0 <= DEADLINE + 5:
                    try:
                        if not s.recv(4096):
                            done = True
                            break
                    except socket.timeout:
                        continue
            except OSError:
                pass
        res[i] = (sent, time.monotonic() - t0, done)
        s.close()

    ths = [threading.Thread(target=one, args=(i,)) for i in range(nconn)]
    for t in ths:
        t.start()
    for t in ths:
        t.join()
    all_done = all(r[2] for r in res.values())
    total = sum(r[0] for r in res.values())
    secs = max(r[1] for r in res.values())
    for i in sorted(res):
        print("cli conn=%d sent=%d secs=%.3f done=%d" % (i, res[i][0], res[i][1], int(res[i][2])), flush=True)
    print("RESULT total_bytes=%d secs=%.3f goodput_mbit=%.3f done=%d"
          % (total, secs, total * 8 / secs / 1e6, int(all_done)), flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "server":
        server(int(sys.argv[2]), int(sys.argv[3]))
    else:
        client(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5]))
