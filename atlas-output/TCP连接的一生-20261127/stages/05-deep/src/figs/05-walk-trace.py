#!/usr/bin/env python3
"""pics/05-walk-trace.svg：§3.6 实测，10 个包各是谁处理的。"""
import importlib.util
from pathlib import Path
HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "05-figlib.py")
L = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(L)

RED = "#e05050"
COLS = [(24, 156), (180, 270), (450, 262), (712, 200), (912, 264)]   # (x, w)
HEAD = ["包号和标志", "发它的系统调用", "收包入口（软中断里，comm 是谁）", "当场处理还是进待办队列", "实际处理它的是谁"]
RH, RG = 56, 5
TOPY = 138
ROWS = [  # 包号, 标志, 方向, 发的系统调用, comm, 借的, 当场/进队列, 备注, 谁处理, 备注
    (1, "S", "客户端到服务端", "客户端的 connect", "echo_client", "客户端 connect", False, "", "软中断", ""),
    (2, "S.", "服务端到客户端", "服务端一侧的软中断发出，在客户端的 connect 里到达", "echo_client", "客户端 connect", True,
     "tcp_add_backlog", "客户端的程序，在 connect 里放锁时", "（__release_sock 之后）"),
    (3, ".", "客户端到服务端", "客户端的 connect", "echo_client", "客户端 connect", False, "（在 tcp_check_req 里）", "软中断", ""),
    (4, "P. 6 字节", "客户端到服务端", "客户端的 write", "echo_client", "客户端 write", False, "", "软中断", ""),
    (5, ".", "服务端到客户端", "客户端的 write", "echo_client", "客户端 write", True, "", "客户端的程序，在 write 里放锁时", ""),
    (6, "P. 6 字节", "服务端到客户端", "服务端的 write", "echo_server", "服务端 write", False, "", "软中断", ""),
    (7, ".", "客户端到服务端", "服务端的 write", "echo_server", "服务端 write", True, "", "服务端的程序，在 write 里放锁时", ""),
    (8, "F.", "客户端到服务端", "客户端的 close", "echo_client", "客户端 close", False, "", "软中断", ""),
    (9, "F.", "服务端到客户端", "服务端的 close", "echo_server", "服务端 close", False, "", "软中断", ""),
    (10, ".", "客户端到服务端", "服务端的 close", "echo_server", "服务端 close", True, "", "服务端的程序，在 close 里放锁时", ""),
]
H = TOPY + len(ROWS) * (RH + RG) + 120
s = L.Fig(1200, H, "真跑一遍：10 个包各是谁处理的",
          "每行一个包；红色的 4 行进了待办队列，由程序在系统调用里处理。")
s.text(600, 92, "跟踪了 71 个函数，60 个命中，11 个被内联；这张表 3 遍都一样。", L.GREY, 12.5, "middle")
for (x, w), t in zip(COLS, HEAD):
    s.text(x + 10, TOPY - 14, t, L.WHITE, 12.5, weight="bold")
s.raw(f'<line x1="24" y1="{TOPY - 6}" x2="1176" y2="{TOPY - 6}" stroke="#ffffff" stroke-opacity="0.25"/>')

def put(x, y, lines, fills, sizes=None):
    for i, ln in enumerate(lines):
        s.text(x, y + i * 15, ln, fills[i] if isinstance(fills, list) else fills, (sizes or [12] * 9)[i])

for i, (n, flag, direc, sysc, comm, borrow, bq, n4, who, n5) in enumerate(ROWS):
    y = TOPY + i * (RH + RG)
    if bq:
        s.raw(f'<rect x="24" y="{y}" width="1152" height="{RH}" rx="10" fill="url(#g-red)" stroke="{RED}" stroke-width="1.6" filter="url(#sh)"/>')
        main, sub = L.WHITE, "#ffd0d0"
    else:
        s.raw(f'<rect x="24" y="{y}" width="1152" height="{RH}" rx="10" fill="#1e5f3a" fill-opacity="0.16" '
              f'stroke="#40c060" stroke-opacity="0.35" stroke-width="1"/>')
        main, sub = "#aab4c2", "#8d97a6"
    for (x, w) in COLS[1:]:
        s.raw(f'<line x1="{x}" y1="{y + 8}" x2="{x}" y2="{y + RH - 8}" stroke="#ffffff" stroke-opacity="{0.22 if bq else 0.10}"/>')
    cy0 = y + RH / 2
    # 列 1
    s.text(COLS[0][0] + 10, cy0 - 2, f"包 {n}  {flag}", main if not bq else "#ffffff", 14, weight="bold")
    s.text(COLS[0][0] + 10, cy0 + 15, direc, sub, 11.5)
    # 列 2
    ls = L.wrap(sysc, 12, COLS[1][1] - 20)
    assert len(ls) <= 3
    put(COLS[1][0] + 10, cy0 + 4 - (len(ls) - 1) * 7.5, ls, main)
    # 列 3
    c3 = [("tcp_v4_rcv，在软中断里", main), (f"comm 是 {comm}", main), (f"借{borrow} 的时间", sub)]
    for j, (t, c) in enumerate(c3):
        assert L.tw(t, 12) <= COLS[2][1] - 20, t
        s.text(COLS[2][0] + 10, cy0 - 11 + j * 15, t, c, 12 if j < 2 else 11.5)
    # 列 4
    x4 = COLS[3][0] + 10
    if bq:
        s.text(x4, cy0 - (3 if n4 else -4), "进待办队列", "#ffffff", 14, weight="bold")
        if n4:
            s.text(x4, cy0 + 15, n4, "#ffd0d0", 11.5)
        s.slots(COLS[3][0] + COLS[3][1] - 30, cy0 - 7, "r", 14, 4)
    else:
        s.text(x4, cy0 - (3 if n4 else -4), "当场处理", main, 13, weight="bold")
        if n4:
            s.text(x4, cy0 + 15, n4, sub, 11.5)
    # 列 5
    x5, w5 = COLS[4]
    if bq:
        s.raw(f'<rect x="{x5 + 6}" y="{y + 7}" width="{w5 - 14}" height="{RH - 14}" rx="8" fill="url(#g-blue)" stroke="{L.EDGE["blue"]}" stroke-width="1.4"/>')
        ls = L.wrap(who, 12, w5 - 36) + ([n5] if n5 else [])
        assert len(ls) <= 2, ls
        put(x5 + 16, cy0 + 4 - (len(ls) - 1) * 7.5, ls, L.WHITE)
    else:
        s.text(x5 + 10, cy0 + 4, who, main, 12)

yb = TOPY + len(ROWS) * (RH + RG) + 14
s.text(600, yb + 10, "10 个包没有一个是 ksoftirqd 收的，软中断里的 comm 都是发包的程序", L.WHITE, 13, "middle", "bold")
s.text(600, yb + 44, "同一台机器、同一个 CPU 上的次序；两台机器上没有量", L.GREY, 12.5, "middle")
s.save("05-walk-trace.svg")
