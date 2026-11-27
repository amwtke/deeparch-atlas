"""生成系列总览图 pics/series-map.svg。
做完一部后：把它的编号加进 DONE，把 NEXT 改成下一部，然后运行  python3 gen_map.py
"""
import os
DONE = set()          # 已做完的编号，例如 {"F01", "F02"}
NEXT = "F01"          # 下一部要做的编号
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pics", "series-map.svg")
W, X0, LX = 1200, 20, 170
BW, BH, AG = 230, 58, 30
C = {"done": ("#1e5f3a", "#40c060", "#88ff88"),
     "todo": ("#1e3a5f", "#4080c0", "#88c0ff"),
     "first": ("#5f3a1e", "#c08040", "#ffaa55")}
layers = [
 ("基础", "已经做完的", None, [
   ("done", "glibc 的 malloc", "用户态怎么管理内存"),
   ("done", "Linux 进程全链路", "进程从出生到退出"),
   ("done", "Linux 文件 IO 全链路", "一次读写经过的五层"),
   ("done", "docker", "namespace 与镜像")],
  "下面四层都建立在这几部之上"),
 ("第 1 层", "应用直接调用的接口", "调了系统调用，内核替我做了什么", [
   ("todo", "F01·TCP 连接的一生", "建连、缓冲区、关闭"),
   ("todo", "F02·epoll", "一个线程等一万个连接"),
   ("todo", "F03·信号与 ptrace", "进程之间怎么干预"),
   ("todo", "F04·虚拟内存", "缺页、写时复制、大页")],
  "缺页、epoll 回调、握手都不是进程调用的，这些内核代码是谁触发的？"),
 ("第 2 层", "内核内部的驱动机制", "谁触发内核代码，多核下怎么不乱", [
   ("todo", "F05·中断与时间", "内核代码被谁触发"),
   ("todo", "F06·网络包的收发路径", "从网卡到 socket"),
   ("todo", "F07·netfilter 与 conntrack", "路径上的过滤和地址转换"),
   ("todo", "F08·锁：从关中断到 RCU", "多核下保护共享数据")],
  "前两层都默认要内存时就有内存，资源用光了内核怎么办？"),
 ("第 3 层", "资源不够时的取舍", "不够分时先牺牲谁", [
   ("done", "进程调度器", "CPU 不够时让谁先运行"),
   ("done", "cgroup 核心原理", "给每组进程划定上限"),
   ("todo", "F09·内存回收与 OOM", "内存不够时先收回什么"),
   ("todo", "F10·脏页回写与 fsync", "数据什么时候真正到盘上")],
  "这些现象在线上怎么确认？写死在内核里的策略不合适时怎么换？"),
 ("第 4 层", "观测与可编程", "怎么看见内核，怎么改它的策略", [
   ("todo", "F11·内核的观测手段", "从 /proc 到 kprobe"),
   ("todo", "F12·eBPF", "把用户的程序放进内核"),
   ("todo", "F13·sched_ext", "用 eBPF 写调度策略"),
   ("todo", "F14·io_uring", "用共享队列代替系统调用")],
  "各个子系统都认识了，它们是按什么顺序启动起来的？"),
]
s = ['<defs><marker id="a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="#8b949e"/></marker></defs>']
s.append('<text x="600" y="38" text-anchor="middle" font-size="22" fill="#e6edf3">Linux 内核大电影系列 第一期：15 部，4 层递进</text>')
s.append('<text x="600" y="62" text-anchor="middle" font-size="13" fill="#8b949e">同一层里从左到右，每一部回答上一部留下的问题；层与层之间的问题写在两层中间</text>')
y = 86
def box(x, y, w, key, t1, t2):
    if t1[:3] in DONE: key = "done"
    elif t1[:3] == NEXT: key = "first"
    f, st, t = C[key]
    s.append(f'<rect x="{x}" y="{y}" width="{w}" height="{BH}" rx="5" fill="{f}" stroke="{st}"/>')
    s.append(f'<text x="{x+w/2}" y="{y+24}" text-anchor="middle" font-size="14" fill="{t}">{t1}</text>')
    s.append(f'<text x="{x+w/2}" y="{y+44}" text-anchor="middle" font-size="11.5" fill="#b1bac4">{t2}</text>')
def handoff(y, text):
    cx = LX + (4*BW + 3*AG) / 2
    s.append(f'<line x1="{cx}" y1="{y+4}" x2="{cx}" y2="{y+16}" stroke="#8b949e" marker-end="url(#a)"/>')
    s.append(f'<text x="{cx}" y="{y+34}" text-anchor="middle" font-size="12.5" fill="#ffaa55">{text}</text>')
    s.append(f'<line x1="{cx}" y1="{y+42}" x2="{cx}" y2="{y+54}" stroke="#8b949e" marker-end="url(#a)"/>')
    return y + 60
for name, sub, q, boxes, ho in layers:
    s.append(f'<text x="{X0}" y="{y+22}" font-size="16" fill="#c088ff">{name}</text>')
    s.append(f'<text x="{X0}" y="{y+42}" font-size="11.5" fill="#b1bac4">{sub}</text>')
    for i, (key, t1, t2) in enumerate(boxes):
        x = LX + i * (BW + AG)
        box(x, y, BW, key, t1, t2)
        if i < len(boxes) - 1 and name != "基础":
            s.append(f'<line x1="{x+BW+3}" y1="{y+BH/2}" x2="{x+BW+AG-3}" y2="{y+BH/2}" stroke="#8b949e" marker-end="url(#a)"/>')
    y += BH
    y = handoff(y, ho)
s.append(f'<text x="{X0}" y="{y+22}" font-size="16" fill="#c088ff">收尾</text>')
s.append(f'<text x="{X0}" y="{y+42}" font-size="11.5" fill="#b1bac4">把前面串起来</text>')
box(LX, y, 4*BW + 3*AG, "todo", "F15·开机过程", "从上电到服务开始监听端口，按启动顺序把前面各部讲过的子系统过一遍")
y += BH + 24
lx = LX
for key, text in [("done", "已做完"), ("todo", "待做"), ("first", "下一部要做")]:
    f, st, t = C[key]
    s.append(f'<rect x="{lx}" y="{y}" width="18" height="18" rx="3" fill="{f}" stroke="{st}"/>')
    s.append(f'<text x="{lx+26}" y="{y+14}" font-size="12" fill="{t}">{text}</text>')
    lx += 60 + 14 * len(text)
H = y + 18 + 22
head = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
        f'font-family="JetBrains Mono, Consolas, \'Noto Sans SC\', \'PingFang SC\', monospace">\n'
        f'<rect width="{W}" height="{H}" fill="#0a0c10"/>\n')
open(out, "w").write(head + "\n".join(s) + "\n</svg>\n")
print(H)
