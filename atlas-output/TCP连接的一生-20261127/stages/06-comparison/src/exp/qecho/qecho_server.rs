// QUIC 回声服务端（基于 quiche）。监听 UDP 10.0.2.2:9000，
// 每条连接上收到一条流的数据就原样写回同一条流。
// 允许客户端迁移，给客户端发备用连接 ID，每件事往标准错误打一行带时间的记录。
// 时间是 CLOCK_REALTIME 的 Unix 秒数(6 位小数)，和 tcpdump -tt、strace -ttt 同一把尺子。
// 用法(在 quiche 源码目录里)：qecho_server [证书目录，默认 examples]

use std::collections::HashMap;
use std::time::{SystemTime, UNIX_EPOCH};

use ring::rand::*;

const MAX_DATAGRAM_SIZE: usize = 1350;
const LISTEN: &str = "10.0.2.2:9000";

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

struct Client {
    conn: quiche::Connection,
    est_logged: bool,
    last_from: Option<std::net::SocketAddr>,
    last_dcid: Vec<u8>,
    rx_total: usize,
}

type Ids = HashMap<quiche::ConnectionId<'static>, u64>;

// 把"连接 ID -> 连接"这张表里属于某条连接的键打出来
fn dump_table(tag: &str, ids: &Ids) {
    let mut m: HashMap<u64, Vec<String>> = HashMap::new();
    for (k, v) in ids.iter() {
        m.entry(*v).or_default().push(hex(k));
    }
    let mut keys: Vec<_> = m.into_iter().collect();
    keys.sort();
    for (id, mut cids) in keys {
        cids.sort();
        rec!("TABLE {tag} conn#{id} keys={} [{}]", cids.len(), cids.join(" "));
    }
}

fn main() {
    let certdir = std::env::args().nth(1).unwrap_or("examples".to_string());
    let mut buf = [0; 65535];
    let mut out = [0; MAX_DATAGRAM_SIZE];

    let mut poll = mio::Poll::new().unwrap();
    let mut events = mio::Events::with_capacity(1024);

    let mut socket = mio::net::UdpSocket::bind(LISTEN.parse().unwrap()).unwrap();
    poll.registry()
        .register(&mut socket, mio::Token(0), mio::Interest::READABLE)
        .unwrap();
    let local_addr = socket.local_addr().unwrap();

    let mut config = quiche::Config::new(quiche::PROTOCOL_VERSION).unwrap();
    config
        .load_cert_chain_from_pem_file(&format!("{certdir}/cert.crt"))
        .unwrap();
    config
        .load_priv_key_from_pem_file(&format!("{certdir}/cert.key"))
        .unwrap();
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
    config.set_disable_active_migration(false); // 允许对方迁移

    let rng = SystemRandom::new();
    let conn_id_seed =
        ring::hmac::Key::generate(ring::hmac::HMAC_SHA256, &rng).unwrap();

    let mut clients: HashMap<u64, Client> = HashMap::new();
    let mut ids: Ids = HashMap::new();
    let mut next_id: u64 = 1;

    rec!("LISTEN {local_addr} idle_timeout=60s migration=allowed");

    loop {
        let timeout = clients.values().filter_map(|c| c.conn.timeout()).min();
        if let Err(e) = poll.poll(&mut events, timeout) {
            if e.kind() == std::io::ErrorKind::Interrupted {
                continue;
            }
            panic!("poll failed: {e:?}");
        }

        'read: loop {
            if events.is_empty() {
                clients.values_mut().for_each(|c| c.conn.on_timeout());
                break 'read;
            }

            let (len, from) = match socket.recv_from(&mut buf) {
                Ok(v) => v,
                Err(e) => {
                    if e.kind() == std::io::ErrorKind::WouldBlock {
                        break 'read;
                    }
                    panic!("recv() failed: {e:?}");
                },
            };

            let pkt_buf = &mut buf[..len];

            let hdr = match quiche::Header::from_slice(
                pkt_buf,
                quiche::MAX_CONN_ID_LEN,
            ) {
                Ok(v) => v,
                Err(e) => {
                    rec!("BADHDR from {from} len={len} {e:?}");
                    continue 'read;
                },
            };

            let conn_id = ring::hmac::sign(&conn_id_seed, &hdr.dcid);
            let conn_id: quiche::ConnectionId<'static> =
                conn_id.as_ref()[..quiche::MAX_CONN_ID_LEN].to_vec().into();

            let cid = if let Some(v) = ids.get(&hdr.dcid) {
                *v
            } else if let Some(v) = ids.get(&conn_id) {
                *v
            } else {
                if hdr.ty != quiche::Type::Initial {
                    rec!("DROP non-initial packet with unknown dcid={} from {from}", hex(&hdr.dcid));
                    continue 'read;
                }
                if !quiche::version_is_supported(hdr.version) {
                    let l = quiche::negotiate_version(&hdr.scid, &hdr.dcid, &mut out).unwrap();
                    socket.send_to(&out[..l], from).ok();
                    continue 'read;
                }
                // 不做 Retry：直接接受
                let scid = conn_id.clone();
                let conn =
                    quiche::accept(&scid, None, local_addr, from, &mut config).unwrap();
                let id = next_id;
                next_id += 1;
                clients.insert(
                    id,
                    Client {
                        conn,
                        est_logged: false,
                        last_from: None,
                        last_dcid: Vec::new(),
                        rx_total: 0,
                    },
                );
                ids.insert(scid.clone(), id);
                rec!("NEW conn#{id} from {from}; table += {} (client's first dcid was {})",
                     hex(&scid), hex(&hdr.dcid));
                dump_table("after-new", &ids);
                id
            };

            let client = clients.get_mut(&cid).unwrap();

            // 源地址或目的连接 ID 变了就记一行
            if client.last_from != Some(from) || client.last_dcid != hdr.dcid.as_ref() {
                rec!("PKT conn#{cid} from={from} dcid={} type={:?} len={len}",
                     hex(&hdr.dcid), hdr.ty);
                client.last_from = Some(from);
                client.last_dcid = hdr.dcid.to_vec();
            }

            let recv_info = quiche::RecvInfo { to: local_addr, from };
            if let Err(e) = client.conn.recv(pkt_buf, recv_info) {
                rec!("RECV-ERR conn#{cid} {e:?}");
                continue 'read;
            }

            if client.conn.is_established() && !client.est_logged {
                client.est_logged = true;
                rec!("ESTABLISHED conn#{cid} peer={from} alpn={}",
                     String::from_utf8_lossy(client.conn.application_proto()));
            }

            if client.conn.is_established() {
                for s in client.conn.readable() {
                    while let Ok((n, fin)) = client.conn.stream_recv(s, &mut buf) {
                        client.rx_total += n;
                        rec!("RX conn#{cid} stream={s} bytes={n} fin={fin} total={} text={:?}",
                             client.rx_total,
                             String::from_utf8_lossy(&buf[..n]).trim_end());
                        match client.conn.stream_send(s, &buf[..n], fin) {
                            Ok(w) => rec!("TX conn#{cid} stream={s} echo-bytes={w}"),
                            Err(e) => rec!("TX-ERR conn#{cid} stream={s} {e:?}"),
                        }
                    }
                }
            }

            // 路径事件
            while let Some(ev) = client.conn.path_event_next() {
                match ev {
                    quiche::PathEvent::New(l, p) => {
                        rec!("PATH conn#{cid} New local={l} peer={p} -> probe_path");
                        if let Err(e) = client.conn.probe_path(l, p) {
                            rec!("PATH conn#{cid} probe_path failed {e:?}");
                        }
                    },
                    quiche::PathEvent::Validated(l, p) =>
                        rec!("PATH conn#{cid} Validated local={l} peer={p}"),
                    quiche::PathEvent::FailedValidation(l, p) =>
                        rec!("PATH conn#{cid} FailedValidation local={l} peer={p}"),
                    quiche::PathEvent::Closed(l, p) =>
                        rec!("PATH conn#{cid} Closed local={l} peer={p}"),
                    quiche::PathEvent::ReusedSourceConnectionId(seq, old, new) =>
                        rec!("PATH conn#{cid} ReusedSourceConnectionId seq={seq} old={old:?} new={new:?}"),
                    quiche::PathEvent::PeerMigrated(l, p) =>
                        rec!("PATH conn#{cid} PeerMigrated local={l} peer={p}"),
                    other => rec!("PATH conn#{cid} other {other:?}"),
                }
            }

            // 已经退役的连接 ID 从表里去掉
            let mut changed = false;
            while let Some(retired) = client.conn.retired_scid_next() {
                ids.remove(&retired);
                rec!("TABLE conn#{cid} retired scid, table -= {}", hex(&retired));
                changed = true;
            }

            // 尽量多给对方备用连接 ID
            while client.conn.scids_left() > 0 {
                let mut b = [0; quiche::MAX_CONN_ID_LEN];
                rng.fill(&mut b).unwrap();
                let mut t = [0; 16];
                rng.fill(&mut t).unwrap();
                let new = quiche::ConnectionId::from_vec(b.to_vec());
                if client.conn.new_scid(&new, u128::from_be_bytes(t), false).is_err() {
                    break;
                }
                ids.insert(new.clone(), cid);
                rec!("TABLE conn#{cid} new_scid, table += {}", hex(&new));
                changed = true;
            }
            if changed {
                dump_table("now", &ids);
            }
        }

        // 发包
        for (cid, client) in clients.iter_mut() {
            loop {
                let (w, info) = match client.conn.send(&mut out) {
                    Ok(v) => v,
                    Err(quiche::Error::Done) => break,
                    Err(e) => {
                        rec!("SEND-ERR conn#{cid} {e:?}");
                        client.conn.close(false, 0x1, b"fail").ok();
                        break;
                    },
                };
                if let Err(e) = socket.send_to(&out[..w], info.to) {
                    if e.kind() == std::io::ErrorKind::WouldBlock {
                        break;
                    }
                    rec!("SENDTO-ERR conn#{cid} to={} {e:?}", info.to);
                    break;
                }
            }
        }

        // 回收已经关闭的连接
        let closed: Vec<u64> = clients
            .iter()
            .filter(|(_, c)| c.conn.is_closed())
            .map(|(k, _)| *k)
            .collect();
        for cid in closed {
            let c = clients.remove(&cid).unwrap();
            rec!("CLOSED conn#{cid} timed_out={} peer_error={:?} local_error={:?} rx_total={}",
                 c.conn.is_timed_out(), c.conn.peer_error(), c.conn.local_error(), c.rx_total);
            for id in c.conn.source_ids() {
                ids.remove(&id.clone().into_owned());
            }
            dump_table("after-close", &ids);
        }
    }
}
