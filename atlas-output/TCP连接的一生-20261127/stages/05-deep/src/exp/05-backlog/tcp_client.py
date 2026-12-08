#!/usr/bin/env python3
"""tcp_client.py <server_ip> <server_port> <total_sec> [switch_sec small_bytes]

守规矩的发送方：一条正常建立的 TCP 连接，用普通 send() 写数据，写多快由内核的
窗口和拥塞控制决定。
  - 默认：每次写 64 KiB，写 total_sec 秒。
  - 给了 switch_sec 和 small_bytes：switch_sec 秒以后，打开 TCP_NODELAY，
    改成每次只写 small_bytes 字节（每个小包占的内存比它带的字节大得多）。
send 设了 1 秒超时，窗口满了写不进去时不会一直卡住。
时间用 time.monotonic()。结束时打印发出的字节数。
"""
import socket
import sys
import time


def main():
    ip, port, total = sys.argv[1], int(sys.argv[2]), float(sys.argv[3])
    switch = float(sys.argv[4]) if len(sys.argv) > 4 else None
    small = int(sys.argv[5]) if len(sys.argv) > 5 else 0

    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.connect((ip, port))
    s.settimeout(1.0)
    print("local_port=%d" % s.getsockname()[1], flush=True)

    big = b"A" * 65536
    tiny = b"B" * small if small else b""
    t0 = time.monotonic()
    sent = 0
    switched = False
    while True:
        el = time.monotonic() - t0
        if el >= total:
            break
        if switch is not None and not switched and el >= switch:
            s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            switched = True
            print("switch to small writes at %.2fs" % el, flush=True)
        data = tiny if switched else big
        try:
            sent += s.send(data)
        except socket.timeout:
            pass
        except OSError as e:
            print("send failed: %s" % e, flush=True)
            break
    print("sent=%d elapsed=%.2f" % (sent, time.monotonic() - t0), flush=True)
    s.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
