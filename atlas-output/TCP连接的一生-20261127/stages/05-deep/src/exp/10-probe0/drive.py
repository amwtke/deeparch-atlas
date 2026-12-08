#!/usr/bin/env python3
# 指挥一次实验。client 在 client 命名空间里写 4 MiB，server 先不读；
# client 写不动（窗口为 0）并稳定 1 秒以后：在 router 上丢掉 server->client 的包，
# 让 server 把数据全读完（它会发出"窗口开了"的通知，被丢掉），0.8 秒后恢复。
# 然后最多再等 60 秒，看 client 能不能把数据写完。
# 用法：python3 drive.py <标签>
import os, re, subprocess, sys, time

label = sys.argv[1]
PORT = 9000
SIZE = 4 << 20
STALL_QUIET = 1.0      # client 的进度这么久不动，就当作已经停在零窗口
DROP_SECS = 0.8        # 丢 server->client 的包的时长
LONG = label.endswith("long")   # 标签以 long 结尾：观察 240 秒（只在改过的内核上看卡住以后会怎样）
OBSERVE = 240.0 if LONG else 60.0   # 恢复网络以后最多等多久
LIMIT = 400 if LONG else 150        # server / client 自己的最长秒数（超过就自己退出）
logdir = "logs"
os.makedirs(logdir, exist_ok=True)
LOG = None


def begin(name):
    global LOG
    LOG = open("%s/%s-%s.log" % (logdir, label, name), "w")
    kr = subprocess.run(["uname", "-r"], capture_output=True, text=True).stdout.strip()
    LOG.write("# uname -r: %s\n" % kr)
    LOG.flush()


def note(msg):
    LOG.write("# %s\n" % msg)
    LOG.flush()


def cmd(c):
    LOG.write("$ %s\n" % c)
    LOG.flush()
    r = subprocess.run(c, shell=True, capture_output=True, text=True)
    LOG.write(r.stdout + r.stderr)
    LOG.flush()
    return r.stdout


def sh(c):
    return subprocess.run(c, shell=True, capture_output=True, text=True).stdout


def last_line(path, key):
    try:
        lines = [l for l in open(path).read().splitlines() if l.startswith(key)]
    except FileNotFoundError:
        return None
    return lines[-1] if lines else None


def tval(line):
    m = re.search(r"\bt=([0-9.]+)", line or "")
    return float(m.group(1)) if m else None


def nval(line, key):
    m = re.search(key + r"=(\d+)", line or "")
    return int(m.group(1)) if m else 0


def winprobe():
    out = sh("ip netns exec client nstat -asz TcpExtTCPWinProbe")
    m = re.search(r"TcpExtTCPWinProbe\s+(\d+)", out)
    return int(m.group(1)) if m else 0


go = "go.flag"
if os.path.exists(go):
    os.remove(go)
sout, cout = "%s/%s-server.out" % (logdir, label), "%s/%s-client.out" % (logdir, label)
sp = subprocess.Popen("exec ip netns exec server python3 zwserver.py %s %d %d > %s 2>&1" % (go, PORT, LIMIT, sout), shell=True)
time.sleep(0.5)
cp = subprocess.Popen("exec ip netns exec client python3 zwclient.py %d %d %d > %s 2>&1" % (PORT, SIZE, LIMIT, cout), shell=True)

begin("1-stall")
note("client 写 %d 字节，server 接收缓冲区 64 KiB 且 accept 以后不读" % SIZE)
# 等 client 的进度稳定
t_start = time.monotonic()
last_n, last_change = -1, time.monotonic()
while True:
    time.sleep(0.05)
    n = nval(last_line(cout, "sent="), "sent")
    if n != last_n:
        last_n, last_change = n, time.monotonic()
    if last_n > 0 and time.monotonic() - last_change >= STALL_QUIET:
        break
    if time.monotonic() - t_start > 30:
        note("30 秒内没有停住，放弃")
        break
t_stall = tval(last_line(cout, "sent="))
note("client 停住：已写 %d 字节，最后一次写成功的时刻 t=%.6f" % (last_n, t_stall or 0))
ss_stall = cmd("ip netns exec client ss -tnoi dst 10.0.2.2:%d" % PORT)
persist_seen = 1 if "timer:(persist" in ss_stall else 0
note("client 一侧 ss 里有没有 persist 定时器：%d" % persist_seen)
cmd("ip netns exec server ss -tnmi src 10.0.2.2:%d" % PORT)
wp0 = winprobe()
cmd("ip netns exec client nstat -asz TcpExtTCPWinProbe")

begin("2-drop-and-read")
note("在 router 上丢 server->client 的包，然后让 server 开始读")
cmd("ip netns exec router nft add table ip lab")
cmd("ip netns exec router nft add chain ip lab dropc '{ type filter hook forward priority 0 ; }'")
cmd("ip netns exec router nft add rule ip lab dropc ip saddr 10.0.2.2 tcp sport %d counter drop" % PORT)
t_drop = time.monotonic()
open(go, "w").close()
t_go = time.monotonic()
note("go 文件已建，t_go=%.6f" % t_go)
time.sleep(DROP_SECS)
cmd("ip netns exec router nft list ruleset")
cmd("ip netns exec router nft flush chain ip lab dropc")
t_restore = time.monotonic()
note("已恢复，t=%.6f，丢包持续 %.3f 秒" % (t_restore, t_restore - t_drop))

begin("3-observe")
note("最多等 %d 秒看 client 能不能写完" % OBSERVE)
done = False
next_snap = time.monotonic()
while time.monotonic() - t_restore < OBSERVE:
    if last_line(cout, "done"):
        done = True
        break
    if time.monotonic() >= next_snap:
        cmd("ip netns exec client ss -tnoi dst 10.0.2.2:%d" % PORT)
        cmd("ip netns exec server ss -tnoi src 10.0.2.2:%d" % PORT)
        note("距恢复 %.1f 秒，client 已写 %d，server 已收 %d" % (
            time.monotonic() - t_restore, nval(last_line(cout, "sent="), "sent"),
            nval(last_line(sout, "recv="), "recv")))
        next_snap += 5.0
    time.sleep(0.05)
t_end = time.monotonic()
cmd("ip netns exec client nstat -asz TcpExtTCPWinProbe")
cmd("ip netns exec client nstat -asz TcpExtTCPTimeouts TcpExtTCPLossProbes")
cmd("ip netns exec server ss -tnmi src 10.0.2.2:%d" % PORT)

resume_t = None
for l in open(cout).read().splitlines():
    if l.startswith("sent=") and nval(l, "sent") > last_n:
        resume_t = tval(l)
        break
sent_total = nval(last_line(cout, "sent="), "sent")
t_done = tval(last_line(cout, "done"))
srv_eof = last_line(sout, "eof")
srv_recv = nval(srv_eof, "recv") or nval(last_line(sout, "recv="), "recv")
if last_line(cout, "Traceback") or "timed out" in open(cout).read():
    note("client 自己的 socket 超时退出了（脚本设的上限，不是内核干的）")
wp1 = winprobe()
with open("%s/%s-summary.txt" % (logdir, label), "w") as f:
    f.write("kernel=%s\n" % subprocess.run(["uname", "-r"], capture_output=True, text=True).stdout.strip())
    f.write("size_bytes=%d\n" % SIZE)
    f.write("stall_sent_bytes=%d\n" % last_n)
    f.write("persist_timer_seen_at_stall=%d\n" % persist_seen)
    f.write("drop_secs=%.3f\n" % (t_restore - t_drop))
    f.write("recovered=%d\n" % (1 if done else 0))
    f.write("recover_secs_after_go=%s\n" % ("%.3f" % (t_done - t_go) if done and t_done else "none"))
    f.write("first_progress_secs_after_go=%s\n" % ("%.3f" % (resume_t - t_go) if resume_t else "none"))
    f.write("stall_to_go_secs=%.3f\n" % (t_go - t_stall if t_stall else -1))
    f.write("final_sent_bytes=%d\n" % sent_total)
    f.write("server_recv_bytes=%d\n" % srv_recv)
    f.write("win_probes=%d\n" % (wp1 - wp0))
    f.write("win_probes_before_drop=%d\n" % wp0)
    f.write("win_probes_total=%d\n" % wp1)
    f.write("observed_secs=%.1f\n" % (t_end - t_restore))

# 收尾
for p in (cp, sp):
    p.kill()
for n in ("client", "server"):
    sh("ip netns exec %s ss -K -t" % n)
if os.path.exists(go):
    os.remove(go)
