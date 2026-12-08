#!/usr/bin/env python3
"""读 tcpdump -w 写的 pcap（以太网），统计 client->server 方向的数据包。
用法： pcap_stats.py <pcap> <前缀> [端口]
输出 key=value 行，key 以前缀开头；最后一段 "# " 开头的是包长分布。
只用标准库。"""
import struct
import sys
from collections import Counter

ETH, IP_BASE_TCP = 14, 20


def main():
    path, prefix = sys.argv[1], sys.argv[2]
    port = int(sys.argv[3]) if len(sys.argv) > 3 else 9000
    data = open(path, "rb").read()
    magic = data[:4]
    if magic in (b"\xd4\xc3\xb2\xa1", b"\x4d\x3c\xb2\xa1"):
        end = "<"
    elif magic in (b"\xa1\xb2\xc3\xd4", b"\xa1\xb2\x3c\x4d"):
        end = ">"
    else:
        print("# bad pcap magic")
        sys.exit(1)
    nano = magic in (b"\x4d\x3c\xb2\xa1", b"\xa1\xb2\x3c\x4d")
    link = struct.unpack(end + "I", data[20:24])[0]
    if link != 1:
        print("# unexpected linktype %d" % link)
        sys.exit(1)
    off = 24
    pkts = 0          # client->server 带数据的包
    payload = 0
    wire = 0
    acks = 0          # server->client 纯 ACK 包
    mx = 0
    sizes = Counter()
    first = last = None
    gaps = []
    while off + 16 <= len(data):
        ts_s, ts_f, caplen, origlen = struct.unpack(end + "IIII", data[off:off + 16])
        pkt = data[off + 16:off + 16 + caplen]
        off += 16 + caplen
        if len(pkt) < ETH + IP_BASE_TCP or pkt[12:14] != b"\x08\x00":
            continue
        ihl = (pkt[ETH] & 0x0F) * 4
        if pkt[ETH + 9] != 6:
            continue
        tot = struct.unpack(">H", pkt[ETH + 2:ETH + 4])[0]
        t = ETH + ihl
        sport, dport = struct.unpack(">HH", pkt[t:t + 4])
        doff = (pkt[t + 12] >> 4) * 4
        plen = tot - ihl - doff
        ts = ts_s + ts_f / (1e9 if nano else 1e6)
        if dport == port and plen > 0:
            pkts += 1
            payload += plen
            wire += origlen
            mx = max(mx, plen)
            sizes[plen] += 1
            if last is not None:
                gaps.append(ts - last)
            if first is None:
                first = ts
            last = ts
        elif sport == port and plen == 0:
            acks += 1
    print("%s_data_pkts=%d" % (prefix, pkts))
    print("%s_payload_bytes=%d" % (prefix, payload))
    print("%s_wire_bytes=%d" % (prefix, wire))
    print("%s_avg_payload=%.1f" % (prefix, payload / pkts if pkts else 0))
    print("%s_max_payload=%d" % (prefix, mx))
    print("%s_pure_acks=%d" % (prefix, acks))
    print("%s_data_span_ms=%.0f" % (prefix, (last - first) * 1000 if pkts > 1 else 0))
    if gaps:
        gaps.sort()
        print("%s_gap_median_ms=%.2f" % (prefix, gaps[len(gaps) // 2] * 1000))
    # 包长分布：最常见的 8 种
    for sz, n in sizes.most_common(8):
        print("# %s 包长 %d 字节的包有 %d 个" % (prefix, sz, n))


if __name__ == "__main__":
    main()
