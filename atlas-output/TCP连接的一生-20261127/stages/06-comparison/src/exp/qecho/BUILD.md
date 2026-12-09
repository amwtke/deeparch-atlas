# qecho 的编译

两个程序 `qecho_server.rs`、`qecho_client.rs` 是 quiche 的 example，放进 quiche 源码的 `quiche/examples/` 里，用 cargo 的 examples 编。

## 环境

实验机 tcp-lab2：arm64，4 核，4 GiB，Ubuntu 26.04，内核 7.0.0-38-generic。

用 apt 装的包（apt-get install）和版本：

| 包 | 版本 |
|---|---|
| cargo | 1.93.1ubuntu1 |
| rustc | 1.93.1ubuntu1 |
| cmake | 4.2.3-2ubuntu2 |
| g++ | 4:15.2.0-5ubuntu1 |
| clang | 1:21.1.6-71 |
| pkg-config | 2.5.1-4 |
| git | 1:2.53.0-1ubuntu1.2 |
| golang-go | 2:1.26~1 |
| perl | 5.40.1-7ubuntu0.5 |
| tcpdump | 4.99.6-1 |
| strace | 6.19+ds-0ubuntu5 |
| bc | 1.07.1-4build1 |

```
$ rustc --version
rustc 1.93.1 (01f6ddf75 2026-02-11) (built from a source tarball)
$ cargo --version
cargo 1.93.1 (083ac5135 2025-12-15) (built from a source tarball)
```

apt 里的 Rust 够新，没有换装法。quiche 的 TLS 用 cargo 默认的 `boring` 库（boring v5.6.1，自带 BoringSSL 源码，由 cmake 和 C++ 编译器编出来），所以没有单独取 BoringSSL 子模块。

## 取 quiche 的源码

说明里要求在实验机里 `git clone https://github.com/cloudflare/quiche.git` 再 `git checkout 499e8a28828880b43b9c1b4d4a8f9a85c5a98e39`。
这台实验机连不上 github.com（443 端口超时，crates.io 能连），所以克隆没成功。
实际做法：把本机上同一个提交（499e8a28828880b43b9c1b4d4a8f9a85c5a98e39）的工作副本打成 tar 包，用 `limactl copy` 送进实验机，解压到 `/lab/cmp/quiche`。
实验机里 `git log -1 --format=%H` 的输出是 499e8a28828880b43b9c1b4d4a8f9a85c5a98e39。
（打包时符号链接被展开，所以 `git status` 里有几项文件类型变化，对源码没有影响。）

## 编

```
cp qecho_server.rs qecho_client.rs /lab/cmp/quiche/quiche/examples/
cd /lab/cmp/quiche/quiche
cargo build --release --examples
```

编出来的程序在 `/lab/cmp/quiche/target/release/examples/qecho_server` 和 `qecho_client`。这次一次编过，用时约 50 秒（编译日志里没有 error）。

## 用法

```
qecho_server [证书目录]                     # 监听 10.0.2.2:9000，证书目录里要有 cert.crt、cert.key，默认 examples
qecho_client <服务端地址:端口> <本地地址:端口>   # 标准输入一行一行读；"!migrate 10.0.1.3:0" 表示迁移
```

证书用 `quiche/examples/cert.crt`、`cert.key`（自签），客户端不验证。ALPN 是 `qecho`。

## 做法上的几点说明

- 整个连接只用一条双向流，流号 0。客户端每行发一次 `stream_send`，不关流。
- 服务端不做 Retry（不发地址验证令牌），直接接受第一个 Initial，连接 ID 用 HMAC 派生，和 quiche-server 的做法一样。
- 两边都把 `active_connection_id_limit` 设成 8，`disable_active_migration` 设成 false，空闲超时 60 秒。
- 服务端的"连接 ID 到连接"表是 `HashMap<ConnectionId, u64>`（键是连接 ID，值是连接编号），每加减一个键打一行 `TABLE` 记录。
- 记录里的时间是 CLOCK_REALTIME 的 Unix 秒数（6 位小数），和 `tcpdump -tt`、`strace -ttt`、`date +%s.%N` 是同一把尺子。
- 客户端读标准输入用一个单独的线程，通过 `mio::Waker` 叫醒主循环。
