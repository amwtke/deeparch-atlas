#!/usr/bin/env python3
"""pics/05-07-fastrexmit-path.svg：§11 丢了的包，是怎么被发现的（源码里的那条路）。"""
import importlib.util
from pathlib import Path
HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "05-figlib.py")
L = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(L)

W, H = 1200, 1000
s = L.Fig(W, H, "§11 丢了的包，是怎么被发现的",
          "左半是处理确认时从收包走到标丢再到重发，右半是重发定时器到点；红色的是这次改的那个判断，过了它的包才会被标成“丢了”")

REDB, REDT = "#e05050", "#ffb0b0"
PAD = 14


def blk(x, y, w, color, items, h=None, edge=None, sw=1.4):
    """渐变卡片，自动排版。items: ('t',标题) ('b',白话) ('f',函数名) ('g',灰小字) ('r',红字) ('hi',强调) ('sp',留白)。返回底边 y。"""
    inner = w - 2 * PAD
    out, cy = [], y + 26
    for kind, txt in items:
        if kind == "sp":
            cy += txt
            continue
        size = {"t": 14, "b": 12, "f": 11.5, "g": 11.5, "r": 12, "hi": 12}[kind]
        col = {"t": L.WHITE, "b": L.GREY, "f": L.LIGHT[color], "g": "#8a95a5", "r": REDT, "hi": L.WHITE}[kind]
        wt = "bold" if kind in ("t", "hi") else None
        gap = {"t": 22, "b": 17, "f": 16, "g": 16, "r": 17, "hi": 17}[kind]
        for ln in L.wrap(txt, size, inner):
            out.append((cy, ln, col, size, wt))
            cy += gap
    need = cy - y + 2
    hh = max(h or 0, need)
    s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{hh}" rx="11" fill="url(#g-{color})" '
          f'stroke="{edge or L.EDGE[color]}" stroke-width="{sw}" filter="url(#sh)"/>')
    for ty, ln, col, size, wt in out:
        s.text(x + PAD, ty, ln, col, size, weight=wt)
    return y + hh


# ================= 底板 =================
PY0, PH = 84, 884
LX, LW = 20, 770
RX0, RW0 = 810, 370
s.panel(LX, PY0, LW, PH, "软中断（包到的时候）", strong=True)
s.panel(RX0, PY0, RW0, PH, "定时器", strong=True)

# ================= 左半：主路 =================
CX, CW = 40, 450      # 主路卡片
SX, SW = 510, 270     # 右侧一列
ORB = L.EDGE["orange"]

# 谁在动
s.raw(f'<rect x="{CX + 2}" y="118" width="22" height="16" rx="4" fill="url(#g-orange)" stroke="{ORB}" stroke-width="1.3"/>')
s.raw(f'<path d="M{CX + 5},123 L{CX + 13},128 L{CX + 21},123" fill="none" stroke="{ORB}" stroke-width="1.2"/>')
s.text(CX + 34, 132, "谁在动：收包的软中断（程序占着连接记录时，是程序放锁时）", L.LIGHT["orange"], 12.5, weight="bold")

AX = CX + 40          # 主路竖箭头的 x
# 箭头 0：确认可疑
s.vl(AX, 142, 197, color="orange", sw=2.6)
for i, ln in enumerate(["确认可疑：没确认新数据、带拥塞提示、", "或连接不在 Open 状态", "（tcp_ack 里，net/ipv4/tcp_input.c:4382）"]):
    s.text(AX + 14, 156 + i * 16, ln, L.LIGHT["orange"], 11.5)

# 卡片 1
C1Y = 199
b1 = blk(CX, C1Y, CW, "blue", [("t", "按拥塞状态分支"), ("f", "tcp_fastretrans_alert  net/ipv4/tcp_input.c:3328"),
                               ("b", "Recovery、Loss、其余状态，三个分支各调一次判丢包")], h=80)
s.badge(CX + CW - 22, C1Y + 22, 1, "blue", r=11)
# 1 -> 2
C2Y = 312
s.vl(AX, b1 + 1, C2Y - 2, color="orange", sw=2.6)
s.text(AX + 14, (b1 + C2Y) / 2 + 4, "三个分支各调一次", L.GREY, 11.5)

# 卡片 2（被改的判断）
C2H = 120
s.raw(f'<rect x="{CX - 5}" y="{C2Y - 5}" width="{CW + 10}" height="{C2H + 10}" rx="13" fill="{REDB}" fill-opacity="0.22"/>')
s.raw(f'<rect x="{CX}" y="{C2Y}" width="{CW}" height="{C2H}" rx="10" fill="#5f1e1e" stroke="{REDB}" stroke-width="3" filter="url(#sh)"/>')
s.text(CX + PAD, C2Y + 26, "判丢包的总入口", "#ffffff", 14, weight="bold")
s.text(CX + PAD, C2Y + 48, "tcp_identify_packet_loss", REDT, 12, weight="bold")
s.text(CX + PAD, C2Y + 65, "net/ipv4/tcp_input.c:3297", "#c88888", 11.5)
s.text(CX + PAD, C2Y + 90, "先过右边这一问；过了，才交给", L.GREY, 12)
s.text(CX + PAD, C2Y + 107, "NewReno 或 RACK 去标丢", L.GREY, 12)
s.badge(CX + CW - 22, C2Y + 22, 2, "red", r=11)
s.tag(CX + CW - 8, C2Y, "这次改的", "del")

# 红色标签：改的判断（挨着卡片 2）
s.raw(f'<rect x="{SX}" y="{C2Y}" width="{SW}" height="{C2H}" rx="10" fill="{REDB}" fill-opacity="0.16" stroke="{REDB}" stroke-width="2.2"/>')
s.text(SX + 12, C2Y + 24, "改的判断（补丁）：同时成立就返回", REDT, 12, weight="bold")
s.text(SX + 12, C2Y + 46, "1  不是初始命名空间", L.WHITE, 12)
s.text(SX + 12, C2Y + 66, "2  icsk_ca_state 不是 Loss", L.WHITE, 12)
# 绿勾
gx, gy = SX + SW - 26, C2Y + 62
s.raw(f'<circle cx="{gx}" cy="{gy}" r="9" fill="#1e5f3a" stroke="{L.EDGE["green"]}" stroke-width="1.2"/>')
s.raw(f'<path d="M{gx - 4},{gy} L{gx - 1},{gy + 3.5} L{gx + 5},{gy - 4}" fill="none" stroke="{L.LIGHT["green"]}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>')
s.text(SX + 12, C2Y + 90, "Loss 状态放行：超时之后的恢复照旧", L.LIGHT["green"], 11.5, weight="bold")
s.text(SX + 12, C2Y + 110, "两条都成立：直接返回，不标任何包", REDT, 12, weight="bold")
# 2 与标签的连线
s.hl(CX + CW + 6, SX - 2, C2Y + C2H / 2, color="red", sw=2.2, head=False)

# 2 -> 3：过了
C3Y = 484
s.vl(AX, C2Y + C2H + 1, C3Y - 2, color="orange", sw=2.6)
s.text(AX + 14, C2Y + C2H + 20, "过了：没被拦住", L.LIGHT["orange"], 12, weight="bold")
s.text(AX + 14, C2Y + C2H + 36, "（原来的内核都走这里）", L.GREY, 11.5)

# 卡片 3
C3H = 172
b3 = blk(CX, C3Y, CW, "blue", [("t", "按发送时间判丢包"), ("f", "tcp_rack_mark_lost  net/ipv4/tcp_recovery.c:95"), ("sp", 4),
                               ("b", "沿 tsorted_sent_queue 从最早发的包往后看；"),
                               ("b", "等过“往返时间加乱序窗口”的包，标上"),
                               ("b", "TCPCB_LOST")], h=C3H)
s.badge(CX + CW - 22, C3Y + 22, 3, "blue", r=11)
qx, qy = CX + PAD, C3Y + C3H - 36
s.slots(qx, qy, "rrppppp", 15, 4)
s.text(qx + 7 * 19 + 8, qy + 12, "最早发 → 最近发", L.GREY, 11.5)
s.text(qx, qy + 30, "红格：标上 TCPCB_LOST", REDT, 11.5)
s.text(qx + 7 * 19 + 8 + 128, qy + 30, "", L.GREY, 11.5)

# 右侧：被拦住（虚线框），红箭头从标签引出
BXY, BXH = 458, 96
s.vl(SX + SW - 40, C2Y + C2H + 1, BXY - 2, color="red", sw=3)
s.text(SX + SW - 28, C2Y + C2H + 18, "没过", REDT, 12, weight="bold")
s.raw(f'<rect x="{SX}" y="{BXY}" width="{SW}" height="{BXH}" rx="10" fill="#ffffff" fill-opacity="0.04" '
      f'stroke="#8a95a5" stroke-width="1.8" stroke-dasharray="7,5"/>')
for i, ln in enumerate(["被拦住：确认里的信息", "不再标丢，lost_out 保持 0，", "连接停在 Open 或 Disorder，", "不重发"]):
    s.text(SX + 12, BXY + 24 + i * 18, ln, REDT if i == 0 else L.WHITE, 12, weight="bold" if i == 0 else None)

# NewReno 小字卡（挨着卡片 3）
NY, NH = 560, 96
s.raw(f'<rect x="{SX}" y="{NY}" width="{SW}" height="{NH}" rx="9" fill="url(#g-blue)" fill-opacity="0.6" stroke="{L.EDGE["blue"]}" stroke-width="1" stroke-dasharray="4,3"/>')
for i, (ln, col) in enumerate([("不带选择确认的连接走", L.WHITE), ("tcp_newreno_mark_lost", L.LIGHT["blue"]), ("net/ipv4/tcp_recovery.c:142", "#8a95a5"),
                               ("sacked_out 达到 reordering（3）", L.GREY), ("就把队首的包标丢", L.GREY)]):
    s.text(SX + 12, NY + 21 + i * 17, ln, col, 11.5 if i != 0 else 12)
s.flow(f"M {CX + CW + 2} {NY + 48} H {SX - 2}", color="d", sw=1.8, dash="5,4", head=False)

# 3 -> 4
C4Y = 688
s.vl(AX, C3Y + C3H + 1, C4Y - 2, color="orange", sw=2.6)
s.text(AX + 14, C3Y + C3H + 28, "有包被标成丢了", L.LIGHT["orange"], 12, weight="bold")

# 卡片 4
b4 = blk(CX, C4Y, CW, "blue", [("t", "有包被标丢，进恢复状态"), ("f", "tcp_enter_recovery  net/ipv4/tcp_input.c:3177"),
                               ("b", "lost_out 不是 0 才进；TCPSackRecovery 加一"),
                               ("g", "（tcp_time_to_recover，tcp_input.c:2716）")], h=100)
s.badge(CX + CW - 22, C4Y + 22, 4, "blue", r=11)

# 4 -> 5
C5Y = 818
s.vl(AX, b4 + 1, C5Y - 2, color="orange", sw=2.6)
s.text(AX + 14, (b4 + C5Y) / 2 + 4, "接着重发", L.GREY, 11.5)

b5 = blk(CX, C5Y, CW, "blue", [("t", "把标了丢的包重发"), ("f", "tcp_xmit_retransmit_queue  net/ipv4/tcp_output.c:3727"),
                               ("b", "不在 Loss 状态：重发的包记进 TCPFastRetrans"),
                               ("b", "在 Loss 状态：记进 TCPSlowStartRetrans"),
                               ("g", "net/ipv4/tcp_output.c:3764-3774")], h=112)
s.badge(CX + CW - 22, C5Y + 22, 5, "blue", r=11)
# 终点：绿色小圆点
s.raw(f'<circle cx="{AX}" cy="{b5 + 16}" r="6" fill="{L.EDGE["green"]}"/>')
s.vl(AX, b5 + 1, b5 + 8, color="orange", sw=2.2, head=False)
s.text(AX + 14, b5 + 20, "没被拦住时，标丢的包就这样重发出去", L.LIGHT["green"], 12)

# 连接记录（紫色）：卡片 4 读 lost_out
STY, STH = 688, 214
s.raw(f'<rect x="{SX}" y="{STY}" width="{SW}" height="{STH}" rx="11" fill="url(#g-purple)" stroke="{L.EDGE["purple"]}" stroke-width="1.4" filter="url(#sh)"/>')
s.text(SX + 12, STY + 24, "连接记录里用到的字段", L.WHITE, 13, weight="bold")
fields = [("lost_out", "被标成丢了的包数"), ("sacked_out", "对方说收到的包数"), ("reordering", "乱序程度，初值 3"),
          ("icsk_ca_state", "拥塞状态"), ("tsorted_sent_queue", "按发送时间排的包")]
for i, (nm, tx) in enumerate(fields):
    yy = STY + 54 + i * 31
    s.text(SX + 12, yy, nm, L.LIGHT["purple"], 12, weight="bold")
    s.text(SX + 14, yy + 14, tx, L.GREY, 11.5)
s.flow(f"M {CX + CW + 2} {C4Y + 40} H {SX - 2}", color="purple", sw=2.4)

# ================= 右半：定时器 =================
RCX, RCW = 826, 338
s.text(RCX, 118, "谁在动：定时器（和左边的收包互不相干）", L.LIGHT["orange"], 12.5, weight="bold") if False else None
# 紫色：超时前的试探
TY = 138
bt = blk(RCX, TY, RCW, "purple", [("t", "超时前的试探"),
                                  ("b", "tcp_early_retrans 取 3 或 4，带选择确认、状态是 Open 或 CWR 时才挂试探定时器"),
                                  ("f", "到点调 tcp_send_loss_probe"),
                                  ("sp", 4),
                                  ("hi", "本实验里一次也没有到点（TCPLossProbes 0）"),
                                  ("g", "试探不标任何包，只是多发一个")])

# 卡片 6
C6Y = 532
b6 = blk(RCX, C6Y, RCW, "orange", [("t", "重发定时器到点"), ("f", "tcp_retransmit_timer  net/ipv4/tcp_timer.c:534"),
                                   ("g", "由 tcp_write_timer_handler 分派"), ("g", "net/ipv4/tcp_timer.c:694"), ("sp", 4),
                                   ("b", "发出队首的包，记进 TCPTimeouts"), ("g", "net/ipv4/tcp_timer.c:602"),
                                   ("b", "这一个包不记进上面两个重发计数")], h=130)
s.badge(RCX + RCW - 22, C6Y + 22, 6, "orange", r=11)
# 卡片 7
C7Y = 748
b7 = blk(RCX, C7Y, RCW, "orange", [("t", "进 Loss 状态"), ("f", "tcp_enter_loss  net/ipv4/tcp_input.c:2553"), ("sp", 4),
                                   ("b", "窗口缩到在途包数加 1"), ("g", "net/ipv4/tcp_input.c:2573"),
                                   ("b", "队首和已等够时间的包标丢"),
                                   ("g", "tcp_timeout_mark_lost  tcp_input.c:2523")])
s.badge(RCX + RCW - 22, C7Y + 22, 7, "orange", r=11)
s.vl(RCX + 60, b6 + 1, C7Y - 2, color="orange", sw=2.6)
s.text(RCX + 74, (b6 + C7Y) / 2 + 4, "超时先进 Loss 状态", L.LIGHT["orange"], 12, weight="bold")

# 被拦住 -> 卡片 6 上沿
s.flow(f"M {SX + SW + 2} {BXY + BXH / 2} H {RCX + RCW / 2} V {C6Y - 3}", color="d", sw=2.4, dash="7,5")
s.text(RCX - 4, BXY + BXH / 2 - 10, "丢了的包只能等定时器", L.GREY, 12, weight="bold")

# 卡片 7 回指卡片 1（虚线，走两块底板之间的缝）
GAPX = 800
ry = C1Y + 22
s.flow(f"M {RCX - 2} {C7Y + 64} H {GAPX} V {ry} H {CX + CW + 3}", color="d", sw=2.4, dash="7,5")
for i, ln in enumerate(["之后的确认仍走左边这条路，", "在 Loss 状态里放行", "（net/ipv4/tcp_input.c:3403）"]):
    s.text(SX, ry + 18 + i * 16, ln, L.GREY, 11.5)

# 右下：硬条件小字
cy_ = 350
s.text(RCX, cy_, "对应的硬条件", L.GREY, 12, weight="bold")
for i, ln in enumerate(["C1·发包带上指纹：丢了没人通知，", "只能自己判断",
                        "C2·到的次序不保证：个数的门槛", "reordering 和乱序窗口",
                        "C3·延迟不可预知：按往返时间比较，", "定时器下限 200 毫秒"]):
    s.text(RCX, cy_ + 20 + i * 16 + (i // 2) * 4, ln, L.GREY if i % 2 else L.WHITE, 11.5)

s.save("05-07-fastrexmit-path.svg")
