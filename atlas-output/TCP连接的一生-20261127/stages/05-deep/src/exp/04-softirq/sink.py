# 在当前网络命名空间里占住一个 UDP 端口，不读数据。
# 用途：没有程序绑定时，内核对每个包回一个"端口不可达"，会多出一条反方向的流量，把实验搅乱。
import socket, sys, time
port = int(sys.argv[1]); secs = float(sys.argv[2])
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
s.bind(("0.0.0.0", port))
time.sleep(secs)
