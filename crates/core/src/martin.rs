//! MARTIN, the voice assistant, from what its daemon says over its socket. The same messages its own Island reads.
use crate::artifact::Artifact;
use crate::mission::News;
use serde_json::{json, Value};

pub const URL: &str = "ws://127.0.0.1:47800";

#[derive(Clone, Debug, Default, PartialEq)]
pub struct Job {
    pub id: String,
    pub title: String,
    /// queued, running, done, failed or cancelled.
    pub status: String,
    /// Seconds since 1970: since it runs, or else since it was asked for.
    pub since: i64,
    pub activity: String,
    /// It cannot go on before the user has answered it.
    pub waits: bool,
}
impl Job {
    pub fn live(&self) -> bool {
        matches!(self.status.as_str(), "queued" | "running")
    }
}

/// A small card for the pill, with what it may lead to.
#[derive(Clone, Debug, Default, PartialEq)]
pub struct Notice {
    pub title: String,
    pub body: String,
    pub seconds: u64,
    /// The first action offered, like `show:espresso`.
    pub action: Option<String>,
}

#[derive(Clone, Debug, PartialEq)]
pub enum Event {
    /// Everything at once: idle, listening, thinking or speaking, and what goes with it.
    State { state: String, name: String, heard: String, reply: String, activity: String, stage: bool, jobs: Option<Vec<Job>>, shows: Shows, sign: Sign },
    Jobs(Vec<Job>),
    Notice(Notice),
    Activity(String),
    /// What it hears so far, and what it says so far.
    Heard(String),
    Reply(String),
    /// How loud it is just now, 0 to 1.
    Level(f32),
    /// What it puts on screen has changed.
    Shows(Shows),
    /// One of the options was picked, by voice or by hand.
    Choice(Option<usize>),
    /// Turn the pages: up is negative.
    Scroll(f32),
    /// For mission control.
    Mission(News),
}

/// The answer on screen, if there is one, and what was picked from it.
#[derive(Clone, Debug, Default, PartialEq)]
pub struct Shows {
    pub artifact: Option<Artifact>,
    pub choice: Option<usize>,
}
fn shows(v: &Value) -> Shows {
    Shows { artifact: Artifact::read(&v["artifact"]), choice: v["choice"].as_u64().map(|n| n as usize) }
}

fn text(v: &Value, k: &str) -> String {
    v[k].as_str().unwrap_or_default().trim().to_string()
}
fn jobs(v: &Value) -> Option<Vec<Job>> {
    let job = |j: &Value| {
        let at = |k: &str| j[k].as_f64().filter(|t| *t > 0.0).map(|t| t as i64);
        Some(Job { id: j["id"].as_str()?.into(), title: text(j, "title"), status: text(j, "status"), since: at("started").or(at("created")).unwrap_or(0), activity: text(j, "activity"), waits: j["pending"].as_array().is_some_and(|p| !p.is_empty()) })
    };
    Some(v.as_array()?.iter().filter_map(job).collect())
}

/// What it has to show all the time.
#[derive(Clone, Debug, Default, PartialEq)]
pub struct Sign {
    /// The panic shortcut was pressed.
    pub stopped: bool,
    /// Nothing is written down.
    pub private: bool,
    /// focus, calm, presentation, or nothing.
    pub mode: String,
}

/// One message of the daemon; the many kinds the pill has no use for are `None`.
pub fn parse(raw: &str) -> Option<Event> {
    let v: Value = serde_json::from_str(raw).ok()?;
    Some(match v["type"].as_str()? {
        "state" => Event::State {
            state: text(&v, "state"),
            name: text(&v, "name"),
            heard: text(&v, "heard"),
            reply: text(&v, "reply"),
            activity: text(&v, "activity"),
            stage: v["presence"] == "stage",
            jobs: jobs(&v["jobs"]),
            shows: shows(&v),
            sign: Sign { stopped: v["stopped"] == true, private: v["private"] == true, mode: text(&v, "mode") },
        },
        "jobs" => Event::Jobs(jobs(&v["jobs"])?),
        "activity" => Event::Activity(text(&v, "activity")),
        "partial" => Event::Heard(text(&v, "partial")),
        "reply" => Event::Reply(text(&v, "reply")),
        "artifact" => Event::Shows(shows(&v)),
        "choice" => Event::Choice(v["choice"].as_u64().map(|n| n as usize)),
        "scroll" => Event::Scroll(v["dir"].as_f64()? as f32),
        "level" => Event::Level(v["level"].as_f64()?.clamp(0.0, 1.0) as f32),
        "notice" => Event::Notice(Notice {
            title: text(&v, "title"),
            body: [text(&v, "body"), text(&v, "sub")].into_iter().filter(|t| !t.is_empty()).collect::<Vec<_>>().join(" · "),
            seconds: v["ttl"].as_f64().map_or(6, |t| t.clamp(2.0, 60.0) as u64),
            action: v["actions"].as_array().and_then(|a| a.first()).and_then(|a| a["id"].as_str()).map(String::from),
        }),
        _ => Event::Mission(crate::mission::news(&v)?),
    })
}

/// What the pill knows about MARTIN while it is there.
#[derive(Clone, Debug, Default, PartialEq)]
pub struct Martin {
    pub state: String,
    /// What the user calls it.
    pub name: String,
    pub heard: String,
    pub reply: String,
    pub activity: String,
    /// It has the whole screen, so the pill keeps quiet about talk.
    pub stage: bool,
    pub jobs: Vec<Job>,
    pub sign: Sign,
    /// Snapshots seen; the first one after connecting is old news.
    pub seen: u32,
    /// It has thought since it was last idle, so what it says is an answer and not a greeting.
    pub thought: bool,
}
impl Martin {
    /// Takes in one event. `true` when an answer has just been given, the moment to ask how good it was.
    pub fn apply(&mut self, e: Event) -> bool {
        match e {
            Event::State { state, name, heard, reply, activity, stage, jobs, sign, .. } => {
                self.sign = sign;
                if !name.is_empty() {
                    self.name = name;
                }
                let answered = self.seen > 0 && self.thought && state == "idle" && !reply.is_empty();
                // While it still makes out what was said it thinks too, with nothing heard and its last words still there.
                self.thought = state == "thinking" && !heard.is_empty() || self.thought && state != "idle";
                (self.state, self.heard, self.reply, self.activity, self.stage) = (state, heard, reply, activity, stage);
                if let Some(j) = jobs {
                    self.jobs = j;
                }
                self.seen += 1;
                answered
            }
            Event::Jobs(j) => {
                self.jobs = j;
                false
            }
            Event::Activity(a) => {
                self.activity = a;
                false
            }
            Event::Heard(t) => {
                self.heard = t;
                false
            }
            Event::Reply(t) => {
                self.reply = t;
                false
            }
            Event::Notice(_) | Event::Level(_) | Event::Shows(_) | Event::Choice(_) | Event::Scroll(_) | Event::Mission(_) => false,
        }
    }
    pub fn talking(&self) -> bool {
        matches!(self.state.as_str(), "listening" | "thinking" | "speaking")
    }
    /// The newest of the jobs still to do, or one that waits for the user, and how many there are.
    pub fn job(&self) -> Option<(&Job, usize)> {
        let live = self.jobs.iter().filter(|j| j.live());
        Some((live.clone().max_by_key(|j| (j.waits, j.since))?, live.count()))
    }
    /// What the pill says while it talks.
    pub fn line(&self) -> &str {
        match self.state.as_str() {
            "listening" => &self.heard,
            "thinking" if !self.activity.is_empty() => &self.activity,
            "thinking" => &self.heard,
            _ => &self.reply,
        }
    }
}

/// One question and what came back.
#[derive(Clone, Debug, Default, PartialEq)]
pub struct Turn {
    /// Empty when it spoke up by itself.
    pub asked: String,
    pub answer: String,
    /// It was typed here.
    pub typed: bool,
    /// It has not been taken up yet: one question waits for the other.
    pub waits: bool,
}

/// The conversation, spoken or typed, as long as Smooth runs.
#[derive(Clone, Debug, Default, PartialEq)]
pub struct Talk {
    pub turns: Vec<Turn>,
    /// The turn that goes on just now.
    pub now: Option<usize>,
    /// The first snapshot after connecting is old news.
    seen: bool,
}
impl Talk {
    /// Older ones are forgotten.
    const KEPT: usize = 60;

    fn add(&mut self, t: Turn) -> usize {
        self.turns.push(t);
        let over = self.turns.len().saturating_sub(Self::KEPT);
        self.turns.drain(..over);
        self.now = self.now.and_then(|n| n.checked_sub(over));
        self.turns.len() - 1
    }
    /// The user has typed this and it is on its way.
    pub fn ask(&mut self, text: &str) {
        self.add(Turn { asked: text.into(), typed: true, waits: true, ..Default::default() });
    }
    /// Follows what the daemon says. The turn that has just ended, if one has.
    pub fn hear(&mut self, e: &Event) -> Option<Turn> {
        match e {
            Event::State { state, heard, reply, .. } => {
                let old = !std::mem::replace(&mut self.seen, true);
                let busy = matches!(state.as_str(), "thinking" | "speaking");
                if busy && !old {
                    let going = self.now.is_some_and(|n| heard.is_empty() || self.turns[n].asked == *heard && (!reply.is_empty() || self.turns[n].answer.is_empty()));
                    if !going && !heard.is_empty() {
                        let typed = self.turns.iter().position(|t| t.waits && t.asked == *heard);
                        self.now = Some(typed.unwrap_or_else(|| self.add(Turn { asked: heard.clone(), ..Default::default() })));
                    } else if !going && !reply.is_empty() && state == "speaking" {
                        self.now = Some(self.add(Turn::default()));
                    }
                }
                let n = self.now?;
                self.turns[n].waits = false;
                if !reply.is_empty() {
                    self.turns[n].answer = reply.clone();
                }
                if busy {
                    return None;
                }
                self.now = None;
                Some(self.turns[n].clone())
            }
            Event::Reply(t) => {
                if let Some(n) = self.now.filter(|_| !t.is_empty()) {
                    self.turns[n].answer = t.clone();
                }
                None
            }
            _ => None,
        }
    }
    /// The daemon has gone: nothing that waits will be answered.
    pub fn lost(&mut self) {
        (self.now, self.seen) = (None, false);
        self.turns.iter_mut().for_each(|t| t.waits = false);
    }
}

/// Minutes and seconds, or hours and minutes, since it began.
pub fn elapsed(now: i64, since: i64) -> String {
    let s = (now - since).max(0);
    match s {
        _ if since == 0 => String::new(),
        0..3600 => format!("{}:{:02}", s / 60, s % 60),
        _ => format!("{}:{:02}:{:02}", s / 3600, s / 60 % 60, s % 60),
    }
}

/// What the pill sends back, word for word what MARTIN's Island sends.
pub fn hello() -> String {
    json!({"cmd": "hello", "role": "island"}).to_string()
}
pub fn cancel(job: &str) -> String {
    json!({"cmd": "job", "action": "cancel", "ref": job}).to_string()
}
pub fn chip(action: &str) -> String {
    json!({"cmd": "chip", "kind": "job", "action": action}).to_string()
}
pub fn feedback(good: bool) -> String {
    json!({"cmd": "feedback", "kind": if good { "positive" } else { "negative" }}).to_string()
}
/// The boot finale is over; with `talk` it should listen at once.
pub fn booted(talk: bool) -> String {
    json!({"cmd": "booted", "talk": talk}).to_string()
}
/// Start listening, or stop whatever it is doing.
pub fn listen() -> String {
    json!({"cmd": "listen"}).to_string()
}

/// Ask in writing. The answer comes back in writing, and here is where it is read.
pub fn ask(text: &str) -> String {
    json!({"cmd": "ask", "text": text, "speak": false, "seen": true}).to_string()
}
/// Stop listening, thinking or talking.
pub fn stop() -> String {
    json!({"cmd": "cancel"}).to_string()
}

/// Pick one of the options on screen, counted from 0.
pub fn choose(n: usize) -> String {
    json!({"cmd": "choose", "index": n}).to_string()
}
/// Take the answer off the screen.
pub fn put_away() -> String {
    json!({"cmd": "artifact_close"}).to_string()
}

#[cfg(test)]
mod tests {
    use super::*;
    fn state(s: &str, reply: &str) -> Event {
        parse(&json!({"type": "state", "state": s, "reply": reply, "heard": "what time is it", "presence": "island", "jobs": []}).to_string()).unwrap()
    }
    #[test]
    fn it_reads_what_the_island_reads() {
        let raw = r#"{"type":"jobs","jobs":[{"id":"espresso","title":"Find the best espresso machine","status":"running","created":100,"started":130.5,"activity":"Searching"},{"title":"no id"}]}"#;
        assert_eq!(parse(raw), Some(Event::Jobs(vec![Job { id: "espresso".into(), title: "Find the best espresso machine".into(), status: "running".into(), since: 130, activity: "Searching".into(), waits: false }])));
        let n = parse(r#"{"type":"notice","kind":"job","title":"Espresso","body":"DONE","sub":"Three options","ttl":8,"actions":[{"id":"show:espresso","label":"Show"}]}"#);
        assert_eq!(n, Some(Event::Notice(Notice { title: "Espresso".into(), body: "DONE · Three options".into(), seconds: 8, action: Some("show:espresso".into()) })));
        for other in [r#"{"type":"level"}"#, "not json", r#"{"no":"type"}"#, r#"{"type":"jobs","jobs":3}"#] {
            assert_eq!(parse(other), None, "{other}");
        }
        let Some(Event::State { stage, jobs, .. }) = parse(r#"{"type":"state","state":"thinking","presence":"stage"}"#) else { panic!() };
        assert!(stage && jobs.is_none(), "a snapshot without jobs leaves them as they are");
        assert_eq!(parse(r#"{"type":"level","level":1.7}"#), Some(Event::Level(1.0)));
        assert_eq!(parse(r#"{"type":"artifact","artifact":null,"choice":-1}"#), Some(Event::Shows(Shows::default())), "put away");
        assert_eq!(parse(r#"{"type":"choice","choice":2}"#), Some(Event::Choice(Some(2))));
    }
    #[test]
    fn an_answer_is_rated_once_and_never_an_old_one() {
        let mut m = Martin::default();
        assert!(!m.apply(state("idle", "Old answer")), "the first snapshot after connecting");
        assert!(!m.apply(state("thinking", "")));
        assert_eq!(m.line(), "what time is it");
        assert!(!m.apply(state("speaking", "It is noon.")));
        assert_eq!(m.line(), "It is noon.");
        assert!(m.apply(state("idle", "It is noon.")));
        assert!(!m.apply(state("idle", "It is noon.")), "the same idle snapshot again");
        assert!(!m.apply(state("listening", "")) && !m.apply(state("idle", "")), "nothing was said");
        for s in ["speaking", "listening", "idle"] {
            assert!(!m.apply(state(s, "Listening.")), "woken, and nothing was asked");
        }
        let unclear = |reply: &str| parse(&json!({"type": "state", "state": "thinking", "heard": "", "reply": reply}).to_string()).unwrap();
        for e in [state("speaking", "Listening."), state("listening", "Listening."), unclear("Listening."), state("idle", "Listening.")] {
            assert!(!m.apply(e), "woken, and only noise was heard");
        }
        for s in ["thinking", "speaking", "listening"] {
            assert!(!m.apply(state(s, "It is noon.")));
        }
        assert!(m.apply(state("idle", "It is noon.")), "it listened on after the answer");
    }
    #[test]
    fn the_newest_live_job_is_shown_with_the_count() {
        let job = |id: &str, status: &str, since| Job { id: id.into(), status: status.into(), since, ..Default::default() };
        let mut m = Martin::default();
        assert_eq!(m.job(), None);
        m.apply(Event::Jobs(vec![job("a", "running", 10), job("b", "queued", 30), job("c", "done", 50)]));
        assert_eq!(m.job().map(|(j, n)| (j.id.as_str(), n)), Some(("b", 2)));
        assert_eq!((elapsed(100, 30), elapsed(100, 0), elapsed(7300, 100)), ("1:10".into(), String::new(), "2:00:00".into()));
    }
    #[test]
    fn a_conversation_keeps_every_answer_with_its_question() {
        let say = |state: &str, heard: &str, reply: &str| parse(&json!({"type": "state", "state": state, "heard": heard, "reply": reply}).to_string()).unwrap();
        let mut t = Talk::default();
        assert_eq!(t.hear(&say("speaking", "before", "Old answer")), None);
        assert!(t.turns.is_empty(), "what was going on before we came is not ours");
        t.hear(&say("idle", "before", "Old answer"));

        // Two typed in a row: the second waits for the first.
        t.ask("one");
        t.ask("two");
        t.hear(&say("thinking", "one", ""));
        assert_eq!((t.now, t.turns[0].waits, t.turns[1].waits), (Some(0), false, true));
        t.hear(&Event::Reply("First".into()));
        t.hear(&say("thinking", "one", "First"));
        let done = t.hear(&say("idle", "one", "First answer")).unwrap();
        assert_eq!((done.answer.as_str(), done.typed), ("First answer", true));
        assert_eq!(t.hear(&say("idle", "one", "First answer")), None, "the same idle snapshot again");
        t.hear(&say("thinking", "two", ""));
        t.hear(&say("idle", "two", ""));
        assert_eq!((t.turns.len(), t.turns[1].answer.as_str()), (2, ""), "stopped before it said anything");

        // Spoken, and the same words again right after, without a pause between.
        t.hear(&say("listening", "", ""));
        t.hear(&say("thinking", "", ""));
        t.hear(&say("thinking", "three", ""));
        t.hear(&say("speaking", "three", "Third"));
        t.hear(&say("thinking", "three", ""));
        t.hear(&say("speaking", "three", "Again"));
        t.hear(&say("idle", "three", "Again"));
        assert_eq!(t.turns[2..].iter().map(|x| x.answer.as_str()).collect::<Vec<_>>(), ["Third", "Again"]);

        // The next words are still being made out, and the last answer is still there.
        t.hear(&say("listening", "", "Again"));
        t.hear(&say("thinking", "", "Again"));
        assert_eq!(t.turns.len(), 4, "the same answer is not a new one");
        t.hear(&say("idle", "", "Again"));

        // It speaks up by itself.
        t.hear(&say("speaking", "", "Your timer is done."));
        t.hear(&say("idle", "", "Your timer is done."));
        assert_eq!(t.turns.last(), Some(&Turn { answer: "Your timer is done.".into(), ..Default::default() }));

        t.ask("anyone?");
        t.lost();
        assert!(!t.turns.last().unwrap().waits && t.now.is_none());
        for n in 0..100 {
            t.ask(&n.to_string());
        }
        t.hear(&say("idle", "", ""));
        t.hear(&say("thinking", "50", ""));
        t.ask("one more");
        t.hear(&say("idle", "50", "Fifty"));
        assert_eq!((t.turns.len(), t.turns.iter().find(|x| x.asked == "50").unwrap().answer.as_str()), (Talk::KEPT, "Fifty"), "its place moves when old ones go");
    }
    #[test]
    fn commands_are_the_islands_own() {
        assert_eq!((ask("hi \"you\""), stop()), (r#"{"cmd":"ask","text":"hi \"you\"","speak":false,"seen":true}"#.into(), r#"{"cmd":"cancel"}"#.into()));
        assert_eq!(cancel("train"), r#"{"cmd":"job","action":"cancel","ref":"train"}"#);
        assert_eq!(chip("show:espresso"), r#"{"cmd":"chip","kind":"job","action":"show:espresso"}"#);
        assert_eq!((feedback(true), feedback(false)), (r#"{"cmd":"feedback","kind":"positive"}"#.into(), r#"{"cmd":"feedback","kind":"negative"}"#.into()));
    }
}
