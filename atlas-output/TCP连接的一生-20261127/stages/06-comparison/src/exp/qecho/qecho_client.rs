// QUIC 回声客户端（基于 quiche）。
// 用法(在 quiche 源码目录里)：qecho_client <服务端地址:端口> <本地地址:端口>
// 整个连接只用一条双向流(流号 0)。标准输入一行一行读：
//   普通一行        -> 在流 0 上发出去，收到回声往标准输出打 "echo: ..."
//   !migrate <地址> -> 新开一个 UDP socket 绑到该地址(例如 10.0.1.3:0)，
//                      probe_path 探测，验证通过后 migrate
// 往标准错误打带时间的记录，时间是 CLOCK_REALTIME 的 Unix 秒数(6 位小数)。

use std::io::{BufRead, Write};
use std::net::SocketAddr;
use std::sync::{mpsc, Arc};
use std::time::{SystemTime, UNIX_EPOCH};

use ring::rand::*;

const MAX_DATAGRAM_SIZE: usize = 1350;
const STREAM: u64 = 0;

fn ts() -> String {
    let d = SystemTime::now().duration_since(UNIX_EPOCH).unwrap();
    format!("{}.{:06}", d.as_secs(), d.subsec_micros())
}

macro_rules! rec {
    ($($arg:tt)*) => { eprintln!("{} {}", ts(), format!($($arg)*)) };
}

fn hex(b: &[u8]) -> String {
    b.iter().map(|x| format!("{x:02x}")).collect()
}

fn main() {
    let mut args = std::env::args().skip(1);
    let peer_addr: SocketAddr = args.next().expect("server addr").parse().unwrap();
    let bind_addr: SocketAddr = args.next().expect("local addr").parse().unwrap();

    let mut buf = [0; 65535];
    let mut out = [0; MAX_DATAGRAM_SIZE];

    let mut poll = mio::Poll::new().unwrap();
    let mut events = mio::Events::with_capacity(1024);

    // sockets[0] 是起初的，sockets[1] 是迁移时新开的
    let mut sockets: Vec<mio::net::UdpSocket> = Vec::new();
    let mut s0 = mio::net::UdpSocket::bind(bind_addr).unwrap();
    poll.registry()
        .register(&mut s0, mio::Token(0), mio::Interest::READABLE)
        .unwrap();
    sockets.push(s0);

    // 读标准输入的线程，用 Waker 叫醒主循环
    let waker = Arc::new(mio::Waker::new(poll.registry(), mio::Token(2)).unwrap());
    let (tx, rx) = mpsc::channel::<String>();
    {
        let waker = waker.clone();
        std::thread::spawn(move || {
            let stdin = std::io::stdin();
            for line in stdin.lock().lines() {
                let Ok(line) = line else { break };
                if tx.send(line).is_err() {
                    break;
                }
                waker.wake().ok();
            }
        });
    }

    let mut config = quiche::Config::new(quiche::PROTOCOL_VERSION).unwrap();
    config.verify_peer(false); // 实验用自签证书，不验证
    config.set_application_protos(&[b"qecho"]).unwrap();
    config.set_max_idle_timeout(60_000);
    config.set_max_recv_udp_payload_size(MAX_DATAGRAM_SIZE);
    config.set_max_send_udp_payload_size(MAX_DATAGRAM_SIZE);
    config.set_initial_max_data(10_000_000);
    config.set_initial_max_stream_data_bidi_local(1_000_000);
    config.set_initial_max_stream_data_bidi_remote(1_000_000);
    config.set_initial_max_streams_bidi(100);
    config.set_initial_max_streams_uni(100);
    config.set_active_connection_id_limit(8);
    config.set_disable_active_migration(false);

    let rng = SystemRandom::new();
    let mut scid = [0; quiche::MAX_CONN_ID_LEN];
    rng.fill(&mut scid[..]).unwrap();
    let scid = quiche::ConnectionId::from_ref(&scid);

    let local0 = sockets[0].local_addr().unwrap();
    let mut conn =
        quiche::connect(None, &scid, local0, peer_addr, &mut config).unwrap();
    rec!("CONNECT {local0} -> {peer_addr} my_scid={}", hex(&scid));

    let mut est_logged = false;
    let mut pending: Vec<String> = Vec::new();
    let mut migrate_target: Option<SocketAddr> = None; // 等 probe 条件满足
    let mut last_dcid: Vec<u8> = conn.destination_id().to_vec();
    let mut tx_total = 0usize;
    let mut rx_total = 0usize;
    let mut cmd_ts: Option<String> = None;

    // 第一次发包
    send_all(&mut conn, &sockets, &mut out, &mut last_dcid);

    loop {
        // 进程被 SIGSTOP/SIGCONT 之后 epoll_wait 会返回 EINTR，不是错误，回去重新等
        if let Err(e) = poll.poll(&mut events, conn.timeout()) {
            if e.kind() == std::io::ErrorKind::Interrupted {
                rec!("POLL-INTERRUPTED (EINTR), retry");
                continue;
            }
            panic!("poll failed: {e:?}");
        }

        if events.is_empty() {
            rec!("TIMEOUT-FIRED (quiche on_timeout)");
            conn.on_timeout();
        }

        for ev in events.iter() {
            let idx = match ev.token() {
                mio::Token(0) => 0,
                mio::Token(1) => 1,
                mio::Token(2) => {
                    while let Ok(l) = rx.try_recv() {
                        pending.push(l);
                    }
                    continue;
                },
                _ => unreachable!(),
            };
            let local = sockets[idx].local_addr().unwrap();
            loop {
                let (len, from) = match sockets[idx].recv_from(&mut buf) {
                    Ok(v) => v,
                    Err(e) => {
                        if e.kind() == std::io::ErrorKind::WouldBlock {
                            break;
                        }
                        rec!("RECVFROM-ERR {local} {e:?}");
                        break;
                    },
                };
                let recv_info = quiche::RecvInfo { to: local, from };
                if let Err(e) = conn.recv(&mut buf[..len], recv_info) {
                    rec!("RECV-ERR {e:?}");
                }
            }
        }

        if conn.is_closed() {
            break;
        }

        if conn.is_established() && !est_logged {
            est_logged = true;
            rec!("ESTABLISHED dcid={} alpn={}", hex(&conn.destination_id()),
                 String::from_utf8_lossy(conn.application_proto()));
        }

        // 处理标准输入送来的行
        if conn.is_established() && !pending.is_empty() {
            for line in std::mem::take(&mut pending) {
                if let Some(a) = line.strip_prefix("!migrate ") {
                    match a.trim().parse::<SocketAddr>() {
                        Ok(addr) => {
                            rec!("CMD migrate to {addr} (cur dcid={})",
                                 hex(&conn.destination_id()));
                            cmd_ts = Some(ts());
                            let mut s1 = mio::net::UdpSocket::bind(addr).unwrap();
                            poll.registry()
                                .register(&mut s1, mio::Token(1), mio::Interest::READABLE)
                                .unwrap();
                            rec!("NEW-SOCKET bound {}", s1.local_addr().unwrap());
                            if sockets.len() > 1 {
                                sockets.pop();
                            }
                            sockets.push(s1);
                            migrate_target = Some(sockets[1].local_addr().unwrap());
                        },
                        Err(e) => rec!("BAD-ADDR {a:?} {e}"),
                    }
                } else {
                    let mut data = line.into_bytes();
                    data.push(b'\n');
                    match conn.stream_send(STREAM, &data, false) {
                        Ok(n) => {
                            tx_total += n;
                            rec!("TX-LINE stream={STREAM} bytes={n} total={tx_total} text={:?}",
                                 String::from_utf8_lossy(&data[..n]).trim_end());
                        },
                        Err(e) => rec!("TX-LINE-ERR {e:?}"),
                    }
                }
            }
        }

        // 发出探测：要有备用的对端连接 ID
        if let Some(target) = migrate_target {
            if conn.available_dcids() > 0 {
                match conn.probe_path(target, peer_addr) {
                    Ok(seq) => rec!("PROBE-PATH local={target} peer={peer_addr} dcid_seq={seq}"),
                    Err(e) => rec!("PROBE-PATH-ERR {e:?}"),
                }
                migrate_target = None;
            }
        }

        // 读回声
        for s in conn.readable() {
            while let Ok((n, fin)) = conn.stream_recv(s, &mut buf) {
                rx_total += n;
                let text = String::from_utf8_lossy(&buf[..n]).to_string();
                rec!("RX stream={s} bytes={n} fin={fin} total={rx_total} text={:?}",
                     text.trim_end());
                if let Some(c) = cmd_ts.as_ref() {
                    rec!("(since migrate command at {c})");
                }
                println!("echo: {}", text.trim_end());
                std::io::stdout().flush().ok();
            }
        }

        // 路径事件
        while let Some(ev) = conn.path_event_next() {
            match ev {
                quiche::PathEvent::Validated(l, p) => {
                    rec!("PATH Validated local={l} peer={p}");
                    match conn.migrate(l, p) {
                        Ok(seq) => rec!("MIGRATE ok local={l} peer={p} dcid_seq={seq} new dcid={}",
                                        hex(&conn.destination_id())),
                        Err(e) => rec!("MIGRATE-ERR {e:?}"),
                    }
                },
                quiche::PathEvent::FailedValidation(l, p) =>
                    rec!("PATH FailedValidation local={l} peer={p}"),
                quiche::PathEvent::Closed(l, p) => rec!("PATH Closed local={l} peer={p}"),
                quiche::PathEvent::New(l, p) => rec!("PATH New local={l} peer={p}"),
                quiche::PathEvent::ReusedSourceConnectionId(seq, old, new) =>
                    rec!("PATH ReusedSourceConnectionId seq={seq} old={old:?} new={new:?}"),
                quiche::PathEvent::PeerMigrated(l, p) => rec!("PATH PeerMigrated local={l} peer={p}"),
                other => rec!("PATH other {other:?}"),
            }
        }

        while let Some(r) = conn.retired_scid_next() {
            rec!("RETIRED my scid {}", hex(&r));
        }

        // 给对方备用连接 ID
        while conn.scids_left() > 0 {
            let mut b = [0; quiche::MAX_CONN_ID_LEN];
            rng.fill(&mut b).unwrap();
            let mut t = [0; 16];
            rng.fill(&mut t).unwrap();
            let new = quiche::ConnectionId::from_vec(b.to_vec());
            if conn.new_scid(&new, u128::from_be_bytes(t), false).is_err() {
                break;
            }
        }

        send_all(&mut conn, &sockets, &mut out, &mut last_dcid);

        if conn.is_closed() {
            break;
        }
    }

    rec!("CLOSED timed_out={} peer_error={:?} local_error={:?}",
         conn.is_timed_out(), conn.peer_error(), conn.local_error());
}

// 每个 socket 上、每条路径各发到没有东西可发为止；
// 通过 quiche 返回的 send_info.from 对应到 socket。
fn send_all(
    conn: &mut quiche::Connection, sockets: &[mio::net::UdpSocket],
    out: &mut [u8], last_dcid: &mut Vec<u8>,
) {
    for sock in sockets {
        let local = sock.local_addr().unwrap();
        let peers: Vec<SocketAddr> = conn.paths_iter(local).collect();
        for peer in peers {
            loop {
                let (w, info) = match conn.send_on_path(out, Some(local), Some(peer)) {
                    Ok(v) => v,
                    Err(quiche::Error::Done) => break,
                    Err(e) => {
                        rec!("SEND-ERR {local}->{peer} {e:?}");
                        conn.close(false, 0x1, b"fail").ok();
                        return;
                    },
                };
                let d = conn.destination_id().to_vec();
                if d != *last_dcid {
                    rec!("ACTIVE-DCID changed {} -> {}", hex(last_dcid), hex(&d));
                    *last_dcid = d;
                }
                if let Err(e) = sock.send_to(&out[..w], info.to) {
                    if e.kind() == std::io::ErrorKind::WouldBlock {
                        break;
                    }
                    rec!("SENDTO-ERR {local}->{} {e:?}", info.to);
                    break;
                }
                rec!("SENT {local} -> {} bytes={w}", info.to);
            }
        }
    }
}
