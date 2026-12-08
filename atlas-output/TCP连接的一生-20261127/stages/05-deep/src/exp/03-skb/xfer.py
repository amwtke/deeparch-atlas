#!/usr/bin/env python3
"""Bulk transfer for the skb experiment.
  xfer.py server PORT READYFILE      accept one connection, read to EOF, answer 1 byte
  xfer.py client HOST PORT MBYTES    send MBYTES MiB, wait for the answer byte
Prints key=value lines. Time uses time.monotonic(); CPU comes from /proc/stat
(whole machine, so it includes softirq work done in the sender's context)."""
import os, resource, socket, sys, time

CHUNK = 1 << 20
SEND_DEADLINE = 90.0   # stop sending after this many seconds, report what was sent


def cpu_times():
    f = open('/proc/stat').readline().split()[1:]
    v = [int(x) for x in f]
    hz = os.sysconf('SC_CLK_TCK')
    user, nice, system, idle, iowait, irq, softirq, steal = v[:8]
    busy = user + nice + system + irq + softirq + steal
    return busy / hz, softirq / hz, system / hz, user / hz


def server(port, ready):
    ls = socket.socket()
    ls.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    ls.bind(('0.0.0.0', port))
    ls.listen(4)
    open(ready, 'w').write('1')
    ls.settimeout(110)
    c, _ = ls.accept()
    c.settimeout(110)
    buf = bytearray(CHUNK)
    mv = memoryview(buf)
    total = 0
    t0 = time.monotonic()
    while True:
        n = c.recv_into(mv)
        if n == 0:
            break
        total += n
    c.sendall(b'x')
    r = resource.getrusage(resource.RUSAGE_SELF)
    print('server_bytes=%d' % total)
    print('server_utime_s=%.3f' % r.ru_utime)
    print('server_stime_s=%.3f' % r.ru_stime)
    c.close()


def client(host, port, mbytes):
    total_want = mbytes << 20
    s = socket.socket()
    s.connect((host, port))
    s.settimeout(110)
    buf = bytes(CHUNK)
    mv = memoryview(buf)
    b0 = cpu_times()
    r0 = resource.getrusage(resource.RUSAGE_SELF)
    t0 = time.monotonic()
    sent = 0
    while sent < total_want and time.monotonic() - t0 < SEND_DEADLINE:
        n = min(CHUNK, total_want - sent)
        s.sendall(mv[:n])
        sent += n
    s.shutdown(socket.SHUT_WR)
    s.recv(1)
    t1 = time.monotonic()
    b1 = cpu_times()
    r1 = resource.getrusage(resource.RUSAGE_SELF)
    wall = t1 - t0
    print('sent_bytes=%d' % sent)
    print('wall_s=%.3f' % wall)
    print('goodput_gbit_s=%.3f' % (sent * 8 / wall / 1e9))
    print('cpu_busy_s=%.2f' % (b1[0] - b0[0]))
    print('cpu_softirq_s=%.2f' % (b1[1] - b0[1]))
    print('cpu_system_s=%.2f' % (b1[2] - b0[2]))
    print('cpu_user_s=%.2f' % (b1[3] - b0[3]))
    print('sender_utime_s=%.3f' % (r1.ru_utime - r0.ru_utime))
    print('sender_stime_s=%.3f' % (r1.ru_stime - r0.ru_stime))
    s.close()


if __name__ == '__main__':
    if sys.argv[1] == 'server':
        server(int(sys.argv[2]), sys.argv[3])
    else:
        client(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]))
