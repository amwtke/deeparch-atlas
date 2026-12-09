#!/usr/bin/env python3
"""pics/06-b-exp-migrate.svg：§5.6 实验二，连接中途换掉客户端的地址。
版面部件在 06-b-exp-kill.py 里，这里载入它。"""
import importlib.util
from pathlib import Path
HERE = Path(__file__).resolve().parent
_sp = importlib.util.spec_from_file_location("expkill", HERE / "06-b-exp-kill.py")
K = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(K)
L, Card, Big, Wire, GREYT = K.L, K.Card, K.Big, K.Wire, K.GREYT


def build():
    rows = [
        (["之前"], True,
         [Card("blue", "连接已建好，收发过 hello", ["服务端连接记录 1 条"])],
         [Card("blue", "连接已建好，收发过 hello", ["服务端程序的表里 8 个连接 ID"])]),
        (["换地址"], True,
         [Card("red", "加 10.0.1.3，删 10.0.1.2", frac=0.62)],
         [Card("red", "加 10.0.1.3，删 10.0.1.2", frac=0.62)]),
        (["换完后", "第一件事"], False,
         [Card("blue", "在旧连接上写 are you there", ["14 字节"]),
          Card("purple", "client 的连接记录", ["本地地址一直是 10.0.1.2", "已经不在任何网卡上",
                                             "发送队列 14 字节，backoff 涨到 6"])],
         [Card("blue", "程序收到迁移命令", ["!migrate 10.0.1.3:0"]),
          Card("blue", "程序自己新开一个 UDP socket", ["绑在 10.0.1.3:34356（第一遍）",
                                                    "叫库探测新路径 probe_path",
                                                    "库没有自己发现地址变了"])]),
        (["接着"], False,
         [Wire("client 网卡上一个包也没有", "orange", empty=True),
          Big("red", "20 秒，0 字节，0 个包出网卡", []),
          Card("red", "IpOutNoRoutes 0 → 7", ["TcpOutSegs 4 → 11", "TcpRetransSegs 0", "TcpExtTCPTimeouts 0"])],
         [Wire("探测包，1 个来回", "orange"),
          Big("orange", "约 1 毫秒", ["路径验证通过：PATH Validated"])]),
        (["结果"], False,
         [Big("red", "服务端读到 0 字节", ["旧连接发不出去，也改不了地址"]),
          Big("grey", "读 7.0 源码得到的解释", ["第一次发就在 IP 层找不到路由", "包留在发送队列里；后面再试的",
                                             "是零窗口询问用的定时器", "不是重发定时器",
                                             "没有用跟踪验证"])],
         [Card("green", "MIGRATE ok", ["从发迁移命令到迁移完成", "两遍都是 3.0 毫秒"]),
          Big("orange", "3.0 毫秒迁移完成", []),
          Card("purple", "客户端的目的连接 ID", ["c644b245… → 5bc91853…", "换成服务端事先给的备用 ID"]),
          Card("purple", "服务端表里的键", ["迁移前后都是 8 个，没有增减"]),
          Big("blue", "服务端没有新建连接", ["NEW 只出现一次，始终是 conn#1"])]),
        (["新的数据"], False,
         [Card("blue", "另起一条新连接", ["只能从 10.0.1.3 出去", "三次握手成功"]),
          Card("purple", "服务端两条互不相干的记录", ["10.0.1.2 加端口", "10.0.1.3 加端口"]),
          Card("red", "新连接上的 hello2 没有回声", ["echo_server 一次只处理一条连接", "7 字节在接收队列里没人读",
                                                    "Recv-Q 是 7，原因不在网络"])],
         [Card("blue", "迁移完成后 1 秒", ["写 are you there"]),
          Wire("源地址 10.0.1.3:34356", "orange"),
          Big("orange", "1.7 毫秒回声回来", ["第二遍 2.8 毫秒"]),
          Big("grey", "server 网卡上看到的", ["迁移前的源地址是 10.0.1.2:48311",
                                           "服务端发往旧地址的一个", "43 字节的包没有解码"])]),
        (["结论"], False,
         [Card("red", "TCP 凭四个数认连接", ["本端地址是其中一个", "地址没了，旧连接既发不出去", "也改不了"])],
         [Card("green", "QUIC 凭连接 ID 认连接", ["地址只是路径", "验证新路径，同一条连接接着用", "没有重新握手"])]),
    ]

    Y0 = 444
    Y1 = Y0 + 46 + sum(K.row_heights(rows)) + 14
    H = Y1 + 110
    s = L.Fig(1200, H, "实验二：连接中途换掉客户端的地址，TCP 的旧连接发不出去，QUIC 接着用",
              "上半是三个命名空间和换地址的做法；下半左 TCP、右 QUIC，时间从上往下；两遍的数一致，ID 和端口是第一遍的值")

    # ---- 上半：拓扑 ----
    PY, PH = 84, 286
    s.panel(20, PY, 380, PH, strong=True)
    s.panel(500, PY, 200, PH, strong=True)
    s.panel(800, PY, 380, PH, strong=True)
    s.text(36, PY + 24, "client", L.LIGHT["blue"], 14, weight="bold")
    s.text(516, PY + 24, "router", L.LIGHT["blue"], 14, weight="bold")
    s.text(816, PY + 24, "server，10.0.2.2，端口 9000", L.LIGHT["blue"], 14, weight="bold")
    # client：网卡 + 两个地址
    s.card(34, PY + 38, 112, 56, "orange", "网卡", ["eth0"])
    s.pill(160, PY + 40, "10.0.1.2", "red", w=88)
    s.text(256, PY + 57, "删掉", L.LIGHT["red"], 12.5, weight="bold")
    s.pill(160, PY + 68, "10.0.1.3", "blue", w=88)
    s.text(256, PY + 85, "加上", L.LIGHT["blue"], 12.5, weight="bold")
    ty, qy = PY + 108, PY + 108 + 84 + 10
    s.pill(34, ty + 30, "TCP", "blue", w=48)
    s.card(90, ty, 300, 84, "blue", "echo_client", ["旧连接", "另起的 echo_client 是新连接"])
    s.pill(34, qy + 22, "QUIC", "orange", w=48)
    s.card(90, qy, 300, 70, "orange", "qecho_client", ["连接记录在进程里"])
    # server
    s.pill(814, ty + 30, "TCP", "blue", w=48)
    s.card(870, ty, 300, 84, "blue", "echo_server", ["一次只处理一条连接"])
    s.pill(814, qy + 22, "QUIC", "orange", w=48)
    s.card(870, qy, 300, 70, "orange", "qecho_server", ["进程里存「连接 ID 到连接」的表"])
    # router
    s.card(516, PY + 38, 168, 70, "orange", "转发", ["一直开着"])
    for x1, x2, ip in ((400, 500, "10.0.1.0/24"), (700, 800, "10.0.2.0/24")):
        cx = (x1 + x2) / 2
        s.raw(f'<path d="M {x1} {PY + 72} H {x2}" stroke="#7a8595" stroke-width="2.6"/>')
        s.text(cx, PY + 54, "veth", L.GREY, 12, "middle")
        s.text(cx, PY + 94, ip, L.GREY, 12, "middle")
    s.note(22, PY + PH + 22, [
        "换地址的做法：先 sysctl net.ipv4.conf.eth0.promote_secondaries=1",
        "（否则删掉主地址时，同网段的第二个地址会一起被删），",
        "再加 10.0.1.3，再删 10.0.1.2。默认路由没有丢。实验机内核 7.0.0-38-generic。"], GREYT, 12, 18)

    # ---- 下半 ----
    K.column_frame(s, Y0, Y1, "TCP（tcp-readdr）", "QUIC（quic-migrate）")
    K.draw_rows(s, Y0 + 46, rows)

    # ---- 最下面 ----
    s.text(30, Y1 + 38, "服务端一侧「TCP 的包换了源地址发到，也对不上原来那条记录」是按第五篇 §6 的查表办法读出来的；",
           GREYT, 12)
    s.text(30, Y1 + 56, "这次实验里包根本没出网卡，没有量到。也没有试「客户端不通知库、直接换一个 socket 发」的情形。",
           GREYT, 12)
    s.text(30, Y1 + 92, "TCP 凭四个数认连接，地址没了连接就用不了；QUIC 凭连接 ID 认连接，地址只是路径，验证后接着用。",
           L.WHITE, 14.5)
    s.save("06-b-exp-migrate.svg")


if __name__ == "__main__":
    build()
