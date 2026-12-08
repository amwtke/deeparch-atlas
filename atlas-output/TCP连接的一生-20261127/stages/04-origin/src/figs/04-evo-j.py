#!/usr/bin/env python3
"""§14 连接身上的定时器：从 1983 到今天变了几次。写出 pics/04-evo-j.svg。
内容取自 src/parts/14-j.md 和 14-j.extra.md 的"图的规格"。用法：python3 figs/04-evo-j.py
"""
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("figlib", HERE.parent / "04-figlib.py")
L = importlib.util.module_from_spec(_sp)
_sp.loader.exec_module(L)
LIGHT, EDGE, GREY, DIM, WHITE = L.LIGHT, L.EDGE, L.GREY, L.DIM, L.WHITE

ROW_H = 180
s, ys = L.evo_canvas(
    "§14 连接身上的定时器：从 1983 到今天变了几次",
    "每一行是一个时期。左块是一条连接自己带的定时器，右块是全机共用的定时器，同一样东西每行在同一位置。"
    "绿标签是新加的，灰的没变，红虚线是删的",
    8, ROW_H, gap=40,
    legend_extra=[("red", "一条连接自己带的定时器(1983 行是计数器)"), ("orange", "全机共用的定时器"),
                  ("purple", "各对象自带(握到一半的记录、关闭后留下的小记录)")])

# ---- 固定位置 ----
CW, CG, CH, CY = 75, 4, 100, 38          # 自带块每格宽、间距、高、距行顶
OX = 290                                 # 自带块起点
GX, GW, GG = 932, 75, 4                  # 全机块起点、每格宽、间距
DIV_X = 925


def ox(i):
    return OX + i * (CW + CG)


def gx(i):
    return GX + i * (GW + GG)


def card(x, y, w, color, title, lines, state=None, tag=None):
    """state: None 正常 / new,chg 正常加绿标签 / same 调暗 / del 红虚线框加红标签"""
    if state == "same":
        with s.dim():
            s.card(x, y, w, CH, color, title, [(LIGHT[color], t) for t in lines], align="middle", size=13)
    elif state == "del":
        s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{CH}" rx="11" fill="{L.C["red"][0]}" fill-opacity="0.16" '
              f'stroke="{L.C["red"][1]}" stroke-width="1.8" stroke-dasharray="7,5"/>')
        s._card_text(x, y, w, title, lines, None, 13, "middle", tfill="#c4cedc", lfill="#8892a0")
        s.tag(x + w + 4, y, tag, "del")
    else:
        s.card(x, y, w, CH, color, title, [(LIGHT[color], t) for t in lines], align="middle", size=13)
        if state in ("new", "chg") and tag:
            s.tag(x + w + 4, y, tag, "new")


# 自带块的格：0 重发 1 询问 2 延迟确认 3 保活 4 TIME_WAIT 5 半连接 6 发送节奏 7 确认压缩
RETX = ["包没被确认", "到点重发"]
RETX3 = ["重发和询问", "共用一个", "字段记用途"]
ASK = ["对方窗口", "为 0 时问"]
DACK = ["确认晚点", "再回"]
KEEP = ["闲着时", "探测对方"]

rows = [
    dict(period="1983", ver="4.2BSD(1983-07)",
         left=["每条连接 4 个计数器，不是内核定时器", "两个全机函数驱动它们"],
         own_n="4 个计数器", glob_n="2 个函数",
         own=[(0, "重发", ["计数器", "管重发"], None, None),
              (1, "询问", ["计数器", "窗口为 0", "时的询问"], None, None),
              (3, "保活", ["计数器", "管保活"], None, None),
              (4, "2MSL", ["计数器", "关闭后等的", "安静期"], None, None)],
         glob=[(0, "慢函数", ["每 500", "毫秒一次", "走所有连接"], None, None),
               (1, "快函数", ["每 200 毫秒", "只看延迟", "确认标记"], None, None)],
         note=["两个函数不管有没有事，每次走过全部连接；计数器每秒递减 2 次，所以最小单位半秒"]),
    dict(period="1992", ver="Linux 0.98(1992-09-29)",
         left=["第一次进内核的网络代码", "每个连接记录带一项定时器"],
         own_n="1 个", glob_n=None,
         own=[(0, "1 个定时器 + 原因字段", ["按到点时间排成一条链表", "只给链表头设一个网络定时器", "到点看“原因”字段"], None, None, 5)],
         glob=[],
         note=["头文件常数：保活 720000，注释写约 2 小时；关闭后等 6000，注释写约 60 秒(单位代码里没写)"]),
    dict(period="1996-06", ver="2.0(1996-06-09)",
         left=["连接记录里 4 个定时器", "“为什么设”仍记在一个字段里"],
         own_n="4 个", glob_n=None,
         own=[(0, "重发", RETX, "new", "2.0"), (2, "延迟确认", DACK, "new", "2.0"),
              (3, "保活", KEEP, "new", "2.0"), (4, "TIME_WAIT", ["和接收超时", "共用一个"], "new", "2.0")],
         glob=[], note=[]),
    dict(period="1996-11", ver="2.1.8(1996-11-09)",
         left=["重发、延迟确认、询问各一个", "保活改由全机慢定时器扫"],
         own_n="3 个", glob_n="1 个",
         own=[(0, "重发", RETX, "same", None), (1, "询问", ASK, "new", "2.1.8"),
              (2, "延迟确认", DACK, "same", None),
              (3, "保活", ["改由全机", "慢定时器扫"], "del", "删 2.1.8"),
              (4, "TIME_WAIT", ["改由全机", "慢定时器扫"], "del", "删 2.1.8")],
         glob=[(0, "慢定时器", ["每 75 秒", "扫所有连接", "的保活等"], "new", "2.1.8")],
         note=["保活的三个数首次出现：最多探测 9 次；75 秒是全机扫一遍的周期；闲多久才开始写成 180*60*HZ，注释却写两小时"]),
    dict(period="1999 到 2000-01", ver="2.3.15pre3 到 2.3.41pre2",
         left=["1999：保活改回自己管；", "2000-01 之前：全机慢定时器拿掉；", "握手重发归监听记录，", "TIME_WAIT 归一个全机定时器"],
         own_n="4 个", glob_n="2 个",
         own=[(0, "重发", RETX, "same", None), (1, "询问", ASK, "same", None),
              (2, "延迟确认", DACK, "same", None), (3, "保活", KEEP, "new", "2.3.15pre3")],
         glob=[(0, "慢定时器", ["握手重发、", "TIME_WAIT", "清理移走"], "del", "删 2.3.41pre2"),
               (1, "监听定时器", ["整条监听", "共用一个", "管握手重发"], "new", "2.3.41pre2"),
               (2, "TIME_WAIT", ["全机一个", "清理关闭后", "留下的记录"], "new", "2.3.41pre2")],
         note=["孤儿连接等对方 FIN 的时长：3 分钟改成 60 秒(为了和 TIME_WAIT 定时器合在一起)",
               "握手重发次数上限(2.3.41pre2)：服务端 5 次，客户端 5 次"]),
    dict(period="2000-08", ver="2.4.0-test7pre1(2000-08-09)",
         left=["零窗口询问并入重发定时器", "用一个字段记当前是哪种用途"],
         own_n="3 个", glob_n="2 个",
         own=[(0, "重发", RETX3, "chg", "2.4.0"), (1, "询问", ["并入重发"], "del", "删 2.4.0"),
              (2, "延迟确认", DACK, "same", None), (3, "保活", KEEP, "same", None)],
         glob=[(1, "监听定时器", ["整条监听", "共用一个", "管握手重发"], "same", None),
               (2, "TIME_WAIT", ["全机一个", "清理关闭后", "留下的记录"], "same", None)],
         note=[]),
    dict(period="2015", ver="4.1(2015-06-21)",
         left=["握手重发、TIME_WAIT 各自带定时器", "全机共用的两个都拿掉"],
         own_n="3 个", glob_n="0 个(拿掉 2 个)", extra_label=True,
         own=[(0, "重发", RETX3, "same", None), (2, "延迟确认", DACK, "same", None), (3, "保活", KEEP, "same", None),
              (4, "TIME_WAIT", ["每个小记录", "各一个", "多 64 字节"], "new", "4.1"),
              (5, "半连接", ["握到一半的", "记录各一个", "管 SYN-ACK"], "new", "4.1")],
         glob=[(1, "监听定时器", ["占着锁", "别的 CPU", "等几百毫秒"], "del", "删 4.1"),
               (2, "TIME_WAIT", ["常见延迟", "30 毫秒"], "del", "删 4.1")],
         note=["握手重发(提交说明里的测量)：一条监听上 400 多万个握到一半的记录、每秒约 20 万个 SYN 时，每秒发出约 83 万个 SYN-ACK，约为改之前的 100 倍",
               "TIME_WAIT：每个小记录多 64 字节；200 个并发 netperf：改之前 419594、437171，改之后 810442、800992(没写单位)"]),
    dict(period="2017 到 2026", ver="4.11、4.13、4.18 到 7.0",
         left=["4.11：乱序等待借用重发定时器", "4.13：发送节奏(4.18 换软中断版)", "4.18：确认压缩", "7.0(2026-04-12)：5 个"],
         own_n="5 个", glob_n=None, extra_label=True,
         own=[(0, "重发", ["重发、询问", "超时前试探", "乱序等待"], "chg", "4.11"),
              (2, "延迟确认", DACK, "same", None), (3, "保活", KEEP, "same", None),
              (4, "TIME_WAIT", ["每个小记录", "各一个", "多 64 字节"], "same", None),
              (5, "半连接", ["握到一半的", "记录各一个", "管 SYN-ACK"], "same", None),
              (6, "发送节奏", ["下个包最早", "何时能发", "高精度"], "new", "4.13"),
              (7, "确认压缩", ["乱序时把", "SACK 晚发", "高精度"], "new", "4.18")],
         glob=[],
         note=["默认值：保活闲 7200 秒、每 75 秒探测一次、最多 9 次；TIME_WAIT 固定 60 秒；握手重发：客户端最多 10 次、服务端最多 5 次",
               "确认压缩的等待：往返时间的 33%、不超过 1 毫秒(6.19 起比例可调，原来是 5%)；发送节奏的间隔由发送速率定"]),
]

for y, r in zip(ys, rows):
    L.evo_left(s, y, ROW_H, r["period"], r["ver"], r["left"])
    s.text(OX + 6, y + 20, f"一条连接自己带的定时器：{r['own_n']}", GREY, 12, weight="bold")
    s.text(GX + 4, y + 20, "全机共用的定时器" + (f"：{r['glob_n']}" if r["glob_n"] else ""), GREY, 12, weight="bold")
    s.raw(f'<line x1="{DIV_X}" y1="{y + 30}" x2="{DIV_X}" y2="{y + CY + CH + 4}" stroke="#ffffff" stroke-opacity="0.12"/>')
    if r.get("extra_label"):
        s.text(ox(4) + 2, y + 20, "各对象自带，不算左边的个数", GREY, 12)
    for o in r["own"]:
        i, title, lines, st, tag = o[:5]
        w = CW if len(o) < 6 else o[5] * CW + (o[5] - 1) * CG
        card(ox(i), y + CY, w, "purple" if i in (5,) and r["period"] in ("2015", "2017 到 2026") or
             (i == 4 and r["period"] in ("2015", "2017 到 2026")) else "red", title, lines, st, tag)
    for i, title, lines, st, tag in r["glob"]:
        card(gx(i), y + CY, GW, "orange", title, lines, st, tag)
    if not any(g[3] != "del" for g in r["glob"]) and r["period"] != "1996-06" and not r["glob"]:
        s.text(gx(1) + GW / 2 + 2, y + CY + 58, "没有", DIM, 20, "middle", "bold")
    elif r["period"] == "1996-06":
        s.text(gx(1) + GW / 2 + 2, y + CY + 56, "没有查到", DIM, 14, "middle")
    elif r["glob_n"] and r["glob_n"].startswith("0 个"):
        s.text(gx(0) + GW / 2, y + CY + 58, "没有", DIM, 20, "middle", "bold")
    ny = y + 158
    for t in r["note"]:
        if L.tw(t, 12) > 870:
            print("警告：注释超宽", round(L.tw(t, 12)), t[:12])
        s.text(OX + 6, ny, t, GREY, 12)
        ny += 15

L.evo_between(s, ys, 0, ROW_H, "没找到为什么这样选")
L.evo_between(s, ys, 1, ROW_H, "没找到为什么改")
L.evo_between(s, ys, 2, ROW_H, "没找到为什么改")
L.evo_between(s, ys, 3, ROW_H, "TIME_WAIT 太占内存")
L.evo_between(s, ys, 4, ROW_H, "合并的理由没找到")
L.evo_between(s, ys, 5, ROW_H, "多 CPU、几百万连接")
L.evo_between(s, ys, 6, ROW_H, "要发送节奏、确认太多")
s.save("04-evo-j.svg")
