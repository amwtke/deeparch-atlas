# S6 的驱动: 启动命令, 固定延迟后 SIGKILL, 记录结果。用法: python3 -I 07-btrfs-s6.py <snap|cp> <MNT> <源子卷名> <延迟毫秒,逗号分隔> <每个延迟重复次数>
import os, signal, subprocess, sys, time

mode, mnt, src, delays, reps = sys.argv[1], sys.argv[2], sys.argv[3], [float(x) for x in sys.argv[4].split(',')], int(sys.argv[5])

def count(path):
    nf = nd = z = 0
    for root, dirs, files in os.walk(path):
        nd += len(dirs)
        for f in files:
            nf += 1
            try:
                if os.lstat(os.path.join(root, f)).st_size == 0:
                    z += 1
            except OSError:
                pass
    return nf, nd, z

srcpath = os.path.join(mnt, src)
sf, sd, sz = count(srcpath)
print("源 %s: 文件 %d 目录 %d 空文件 %d" % (src, sf, sd, sz))
k = 0
for d in delays:
    for r in range(reps):
        k += 1
        if mode == 'snap':
            dst = os.path.join(mnt, 'k-snap-%d' % k)
            cmd = ['btrfs', 'subvolume', 'snapshot', srcpath, dst]
        else:
            dst = os.path.join(mnt, 'k-cp-%d' % k)
            cmd = ['cp', '-a', '--reflink=always', srcpath, dst]
        t0 = time.monotonic()
        p = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(d / 1000.0)
        t_kill = time.monotonic()
        try:
            p.send_signal(signal.SIGKILL)
        except ProcessLookupError:
            pass
        rc = p.wait()
        t_end = time.monotonic()
        if os.path.exists(dst):
            nf, nd, z = count(dst)
            left = "存在: 文件 %d / %d, 目录 %d / %d, 空文件 %d" % (nf, sf, nd, sd, z)
        else:
            left = "目标不存在"
        print("run %2d 延迟 %5.1f ms: kill 发出于启动后 %6.2f ms, 进程在 %6.2f ms 结束, 返回码 %s(-9=被 SIGKILL 杀死, 0=已正常结束); %s" %
              (k, d, (t_kill - t0) * 1000, (t_end - t0) * 1000, rc, left))
