//! The socket of MARTIN's daemon on this computer. Kept open, and opened again a while after it closes.
use smooth_core::martin::{self, Event};
use std::net::{SocketAddr, TcpStream};
use std::sync::mpsc::{Receiver, TryRecvError};
use std::time::Duration;
use tungstenite::{Message, WebSocket};

/// How long a look for something to send may wait for the daemon to say something.
const TURN: Duration = Duration::from_millis(150);
const AGAIN: Duration = Duration::from_secs(3);

/// Hands what arrives to `on`, `None` when the daemon is gone, and sends what comes from `out`. Ends with `out`.
/// `url` is `ws://` and an address, the daemon only listens on this computer.
pub fn run(url: &str, on: impl Fn(Option<Event>), out: Receiver<String>) {
    let addr: Option<SocketAddr> = url.strip_prefix("ws://").and_then(|r| r.split('/').next()?.parse().ok());
    loop {
        if let Some(mut ws) = addr.and_then(|a| open(url, a)) {
            if talk(&mut ws, &on, &out).is_none() {
                return;
            }
            on(None);
        }
        // What was asked for while it was away is no longer meant.
        let deadline = std::time::Instant::now() + AGAIN;
        while std::time::Instant::now() < deadline {
            match out.recv_timeout(TURN) {
                Err(std::sync::mpsc::RecvTimeoutError::Disconnected) => return,
                _ => continue,
            }
        }
    }
}

fn open(url: &str, addr: SocketAddr) -> Option<WebSocket<TcpStream>> {
    let stream = TcpStream::connect_timeout(&addr, Duration::from_secs(1)).ok()?;
    stream.set_read_timeout(Some(TURN)).ok()?;
    let (mut ws, _) = tungstenite::client(url, stream).ok()?;
    ws.send(Message::text(martin::hello())).ok()?;
    Some(ws)
}

/// Until the socket closes: `Some`. `None` once there is nobody left to send anything.
fn talk(ws: &mut WebSocket<TcpStream>, on: &impl Fn(Option<Event>), out: &Receiver<String>) -> Option<()> {
    loop {
        loop {
            match out.try_recv() {
                Ok(m) => {
                    if ws.send(Message::text(m)).is_err() {
                        return Some(());
                    }
                }
                Err(TryRecvError::Empty) => break,
                Err(TryRecvError::Disconnected) => return None,
            }
        }
        match ws.read() {
            Ok(Message::Text(t)) => {
                if let Some(e) = martin::parse(&t) {
                    on(Some(e));
                }
            }
            Ok(_) => {}
            Err(tungstenite::Error::Io(e)) if matches!(e.kind(), std::io::ErrorKind::WouldBlock | std::io::ErrorKind::TimedOut) => {}
            Err(_) => return Some(()),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::net::TcpListener;
    use std::sync::mpsc::channel;

    #[test]
    fn it_says_hello_reads_and_sends_and_comes_back() {
        let server = TcpListener::bind("127.0.0.1:0").unwrap();
        let url = format!("ws://{}", server.local_addr().unwrap());
        let (events, seen) = channel();
        let (out, rx) = channel();
        let client = std::thread::spawn(move || run(&url, move |e| events.send(e).unwrap(), rx));
        for round in 0..2 {
            let (s, _) = server.accept().unwrap();
            let mut ws = tungstenite::accept(s).unwrap();
            assert_eq!(ws.read().unwrap().into_text().unwrap().as_str(), martin::hello());
            ws.send(Message::text(r#"{"type":"jobs","jobs":[{"id":"a","status":"running"}]}"#)).unwrap();
            assert!(matches!(seen.recv_timeout(Duration::from_secs(5)).unwrap(), Some(Event::Jobs(j)) if j[0].id == "a"));
            out.send(martin::cancel("a")).unwrap();
            assert_eq!(ws.read().unwrap().into_text().unwrap().as_str(), martin::cancel("a"), "round {round}");
            drop(ws);
            assert_eq!(seen.recv_timeout(Duration::from_secs(5)).unwrap(), None);
        }
        drop(out);
        client.join().unwrap();
    }
}
