#!/usr/bin/env python3
# 把一个标签下各个情况的 json 和计数汇成 logs/<标签>-summary.txt（一行一个，名字=数值）
import json, os, re, sys
label = sys.argv[1]
cases = sys.argv[2:]
out = []
for c in cases:
    def rd(p):
        try:
            return open(p).read()
        except OSError:
            return ""
    try:
        cj = json.loads(rd("out/%s-%s-client.json" % (label, c)))
    except ValueError:
        cj = {}
    try:
        sj = json.loads(rd("out/%s-%s-server.json" % (label, c)))
    except ValueError:
        sj = {}
    out.append("%s_done=%s" % (c, cj.get("done", "NA")))
    out.append("%s_elapsed_s=%s" % (c, cj.get("elapsed", "NA")))
    out.append("%s_client_sent_bytes=%s" % (c, cj.get("sent", "NA")))
    out.append("%s_server_recv_bytes=%s" % (c, sj.get("bytes", "NA")))
    for line in rd("out/%s-%s.cnt" % (label, c)).splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            out.append("%s_%s=%s" % (c, k, v))
    ss = rd("logs/%s-%s-ss.log" % (label, c))
    rtos = [int(x) for x in re.findall(r"(?<![\w_])rto:(\d+)", ss)]
    cw = [int(x) for x in re.findall(r"(?<![\w_])cwnd:(\d+)", ss)]
    out.append("%s_ss_max_rto_ms=%s" % (c, max(rtos) if rtos else "NA"))
    out.append("%s_ss_samples=%s" % (c, len(rtos)))
    out.append("%s_ss_max_cwnd=%s" % (c, max(cw) if cw else "NA"))
    out.append("%s_errors=%s" % (c, rd("out/%s-%s.err" % (label, c)).strip().replace("\n", ",") or "none"))
    out.append("%s_netem_drops=%s" % (c, rd("out/%s-%s.drops" % (label, c)).strip() or "NA"))
open("logs/%s-summary.txt" % label, "w").write("\n".join(out) + "\n")
print("\n".join(out))
