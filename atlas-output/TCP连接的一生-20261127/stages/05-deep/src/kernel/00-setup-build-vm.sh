#!/bin/bash
# 第五篇：准备编内核的环境。在一台专门编内核的 Linux 虚拟机里以 root 运行一次（arm64，Ubuntu 26.04，8 核 12 GiB）。
# 做四件事：装编译要的包；取 kernel.org 的 linux-7.0 并校验；解出一份不动的原样（/build/pristine）和一份用来编的（/build/linux-7.0）；
# 配置取自发行版 7.0 内核的配置，再按当前加载的模块裁剪。最后编出没改过的 7.0.0-lab00。
set -eux
mkdir -p /build && cd /build
export DEBIAN_FRONTEND=noninteractive
apt-get -o DPkg::Lock::Timeout=600 update -q
apt-get -o DPkg::Lock::Timeout=600 install -y -q --no-install-recommends build-essential bc bison flex \
  libssl-dev libelf-dev libdw-dev zlib1g-dev dwarves openssl zstd xz-utils cpio kmod python3 rsync curl ca-certificates gawk file patch
[ -f linux-7.0.tar.xz ] || curl -fL --retry 3 -sS -o linux-7.0.tar.xz https://cdn.kernel.org/pub/linux/kernel/v7.x/linux-7.0.tar.xz
curl -fsSL -o sha256sums.asc https://cdn.kernel.org/pub/linux/kernel/v7.x/sha256sums.asc
grep " linux-7.0.tar.xz$" sha256sums.asc | sha256sum -c -
[ -d linux-7.0 ] || tar xf linux-7.0.tar.xz
mkdir -p pristine && [ -d pristine/linux-7.0 ] || tar xf linux-7.0.tar.xz -C pristine
cd linux-7.0
# 实验要用到、但开机时不一定加载的模块，先加载上，裁剪配置时才会留下
for m in veth tun ifb dummy bridge sch_netem sch_tbf sch_htb sch_fq sch_fq_codel sch_prio sch_sfq sch_ingress \
         cls_u32 cls_bpf cls_matchall act_mirred act_gact nf_tables nft_ct nft_reject_inet nft_reject_ipv4 nft_limit \
         nft_chain_nat nft_numgen nft_log nft_masq nft_nat nft_redir nft_queue nfnetlink_queue nf_conntrack \
         tcp_diag udp_diag inet_diag raw_diag unix_diag netlink_diag af_packet_diag tcp_bbr tcp_dctcp tcp_vegas pktgen; do
  modprobe $m 2>/dev/null || echo "NOMOD $m"
done
lsmod > /build/lsmod.txt
cp /boot/config-$(uname -r) .config
make olddefconfig
yes "" | make LSMOD=/build/lsmod.txt localmodconfig
scripts/config --set-str SYSTEM_TRUSTED_KEYS "" --set-str SYSTEM_REVOCATION_KEYS "" \
  --set-str LOCALVERSION "-lab00" --disable LOCALVERSION_AUTO --disable MODULE_SIG_ALL --enable MODULE_ALLOW_BTF_MISMATCH
make olddefconfig
cp .config /build/config-lab00
bash "$(dirname "$0")/build-variant.sh" 00
