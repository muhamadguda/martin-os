//! A stand-in for MARTIN's daemon, to see the pill without it: `cargo run -p smooth-platform --example martin_fake [port]`.
//! Plays the script of martin-os' tests/island_fake_daemon.py to whoever connects, and prints what comes back.
//! Nothing is cancelled, rated or opened for real.
use serde_json::json;
use std::net::TcpListener;
use std::time::{Duration, SystemTime, UNIX_EPOCH};
use tungstenite::Message;

fn main() {
    let port = std::env::args().nth(1).unwrap_or_else(|| "47800".into());
    let server = TcpListener::bind(format!("127.0.0.1:{port}")).expect("is MARTIN already running on that port?");
    println!("listening on ws://127.0.0.1:{port}");
    for s in server.incoming().flatten() {
        let mut ws = match tungstenite::accept(s) {
            Ok(ws) => ws,
            Err(e) => {
                eprintln!("handshake: {e}");
                continue;
            }
        };
        ws.get_ref().set_read_timeout(Some(Duration::from_millis(100))).unwrap();
        let now = SystemTime::now().duration_since(UNIX_EPOCH).unwrap().as_secs() as i64;
        let job = |id: &str, title: &str, age: i64, activity: &str| json!({"id": id, "title": title, "status": "running", "created": now - age, "started": now - age, "activity": activity});
        let state = |s: &str, jobs: serde_json::Value, reply: &str| json!({"type": "state", "state": s, "jobs": jobs, "reply": reply, "heard": "What are you working on?", "presence": "island", "name": "Kristin"});
        let espresso = job("espresso", "Find the best espresso machine", 40, "Searching: espresso machines");
        let train = job("train", "Plan a quiet weekend by train", 10, "Checking routes and journey times");
        let reply = "I’m comparing espresso machines in the background.";
        let mut done = espresso.clone();
        done["status"] = "done".into();
        let script = [
            state("idle", json!([]), ""),
            json!({"type": "jobs", "jobs": [espresso]}),
            json!({"type": "jobs", "jobs": [espresso, train]}),
            state("listening", json!([espresso, train]), ""),
            state("thinking", json!([espresso, train]), ""),
            state("speaking", json!([espresso]), reply),
            state("idle", json!([espresso]), reply),
            json!({"type": "jobs", "jobs": [done]}),
            json!({"type": "notice", "kind": "job", "title": "Find the best espresso machine", "body": "DONE", "sub": "Three options compared, with sources.", "ttl": 8, "actions": [{"id": "show:espresso", "label": "Show"}]}),
        ];
        'talk: for m in script {
            let speaking = m["state"] == "speaking";
            let wait = if m["reply"].as_str().is_some_and(|r| !r.is_empty()) { 10 } else { 4 };
            println!("SEND {}", m["type"].as_str().unwrap_or_default().to_owned() + " " + m["state"].as_str().unwrap_or_default());
            if ws.send(Message::text(m.to_string())).is_err() {
                break;
            }
            for i in 0..wait * 10 {
                if speaking {
                    let level = ((i as f32) * 0.7).sin().abs() * 0.8;
                    let _ = ws.send(Message::text(json!({"type": "level", "level": level}).to_string()));
                }
                match ws.read() {
                    Ok(Message::Text(t)) => println!("COMMAND {t}"),
                    Ok(_) => {}
                    Err(tungstenite::Error::Io(e)) if matches!(e.kind(), std::io::ErrorKind::WouldBlock | std::io::ErrorKind::TimedOut) => {}
                    Err(_) => break 'talk,
                }
            }
        }
        println!("script over; waiting for the next connection");
    }
}
