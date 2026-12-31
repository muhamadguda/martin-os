//! Mission control: what MARTIN is doing, watching, remembering and has done, and what may be answered to it.
use serde_json::{json, Value};

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Ask {
    /// A question it asked out loud before going on.
    Confirm,
    /// A job may do one exact thing, or not.
    Approval,
    /// A job wants words.
    Question,
    /// Something it noticed.
    Alert,
}
/// Something that waits for the user.
#[derive(Clone, Debug, PartialEq)]
pub struct Need {
    pub ask: Ask,
    pub id: String,
    /// The job it comes from.
    pub job: String,
    pub title: String,
    pub text: String,
    /// What an alert offers: what it is called to the daemon, and what the button says.
    pub offers: Vec<(String, String)>,
}
#[derive(Clone, Debug, PartialEq)]
pub struct Task {
    pub id: String,
    pub title: String,
    pub status: String,
    pub since: i64,
    /// 0 while it runs.
    pub finished: i64,
    pub text: String,
}
#[derive(Clone, Debug, PartialEq)]
pub struct Watch {
    pub id: String,
    pub title: String,
    pub when: String,
    pub active: bool,
    pub last: i64,
    pub said: String,
}
#[derive(Clone, Debug, PartialEq)]
pub enum What {
    Files { names: Vec<String>, count: usize, undone: bool, can_undo: bool },
    Job { status: String },
    Said,
}
#[derive(Clone, Debug, PartialEq)]
pub struct Done {
    pub id: String,
    pub at: i64,
    pub title: String,
    pub text: String,
    pub what: What,
}
/// One line of a page: what it is, how it stands, and what can be done with it.
#[derive(Clone, Debug, Default, PartialEq)]
pub struct Line {
    pub id: String,
    pub title: String,
    pub text: String,
    /// The heading it belongs under.
    pub group: String,
    pub glyph: String,
    /// 0 when it has no moment of its own.
    pub at: i64,
    /// A switch, and how it is set.
    pub on: Option<bool>,
    /// How much of something is used, up to 1.
    pub meter: Option<f32>,
    pub actions: Vec<Deed>,
    /// What it can be set to, and which of them it is.
    pub options: Vec<Deed>,
    pub value: String,
}
#[derive(Clone, Debug, Default, PartialEq)]
pub struct Deed {
    pub id: String,
    pub label: String,
    /// It takes two presses.
    pub sure: bool,
}
/// A feature of MARTIN with a page of its own, laid out by what it sends.
#[derive(Clone, Debug, Default, PartialEq)]
pub struct Page {
    pub id: String,
    /// The heading it stands under in the list of all pages.
    pub group: String,
    pub title: String,
    pub glyph: String,
    /// How it stands, for the list of all pages.
    pub text: String,
    pub empty: String,
    /// What may be written there; empty when nothing.
    pub ask: String,
    pub lines: Vec<Line>,
}
#[derive(Clone, Debug, Default, PartialEq)]
pub struct Mission {
    pub pages: Vec<Page>,
    pub needs: Vec<Need>,
    pub tasks: Vec<Task>,
    pub watches: Vec<Watch>,
    pub done: Vec<Done>,
}
#[derive(Clone, Debug, PartialEq)]
pub struct Memory {
    pub id: String,
    pub note: bool,
    pub title: String,
    pub preview: String,
    pub forgotten: bool,
    pub pinned: bool,
    /// As it came: the daemon wants it back to be sure that nothing has changed since.
    pub item: Value,
}
/// What undoing would do to files, shown before it is done.
#[derive(Clone, Debug, Default, PartialEq)]
pub struct Undo {
    pub turn: String,
    /// Good for this one look, for two minutes.
    pub token: String,
    /// The path, and whether it comes back as it was. Else it was new and is moved aside.
    pub files: Vec<(String, bool)>,
}

/// What the daemon says about any of this.
#[derive(Clone, Debug, PartialEq)]
pub enum News {
    All(Mission),
    Memory(Vec<Memory>),
    Undo(Undo),
    /// Something asked for was done, or not, in its words.
    Did { ok: bool, text: String },
    /// Something may be different now.
    Stir,
    /// Show one of the pages.
    Open(String),
    /// What an ability had to say to a shortcut or a search; empty when all is well.
    Said(String),
    /// What fits the words in the search.
    Found { query: String, hits: Vec<Found> },
}
/// Something of MARTIN's that can be opened or done from the search.
#[derive(Clone, Debug, Default, PartialEq)]
pub struct Found {
    pub id: String,
    pub title: String,
    pub text: String,
    pub glyph: String,
    pub score: i32,
}
/// `None` when a message is about something else.
pub fn news(v: &Value) -> Option<News> {
    let did = || News::Did { ok: v["ok"] == true, text: text(v, "text") };
    Some(match (v["type"].as_str()?, v["action"].as_str().unwrap_or_default()) {
        ("mission", _) => News::All(Mission::read(v)),
        ("memory_result", "list") if v["ok"] == true => News::Memory(memories(v)),
        ("checkpoint_result", "preview") if v["ok"] == true => News::Undo(undo(&v["preview"])),
        ("memory_result" | "checkpoint_result" | "watch_result" | "job_result" | "page_result", _) => did(),
        ("tasks", _) => News::Stir,
        ("open_page", _) => News::Open(text(v, "page")),
        ("ability_result", _) if v["hits"].is_array() => News::Found {
            query: text(v, "q"),
            hits: list(&v["hits"], |h| Some(Found { id: h["id"].as_str()?.into(), title: text(h, "title"), text: text(h, "text"), glyph: text(h, "glyph"), score: h["score"].as_i64().unwrap_or(1) as i32 })),
        },
        ("ability_result", _) => News::Said(text(v, "text")),
        _ => return None,
    })
}

fn text(v: &Value, k: &str) -> String {
    v[k].as_str().unwrap_or_default().trim().to_string()
}
fn time(v: &Value, k: &str) -> i64 {
    v[k].as_f64().unwrap_or(0.0) as i64
}
fn list<T>(v: &Value, one: impl Fn(&Value) -> Option<T>) -> Vec<T> {
    v.as_array().map(|a| a.iter().filter_map(one).collect()).unwrap_or_default()
}

impl Mission {
    pub fn read(v: &Value) -> Self {
        Self {
            pages: list(&v["pages"], |p| {
                Some(Page {
                    id: p["id"].as_str()?.into(),
                    group: text(p, "group"),
                    title: text(p, "title"),
                    glyph: text(p, "glyph"),
                    text: text(p, "text"),
                    empty: text(p, "empty"),
                    ask: text(p, "ask"),
                    lines: list(&p["rows"], |r| {
                        let deeds = |k: &str| list(&r[k], |a| Some(Deed { id: a["id"].as_str()?.into(), label: text(a, "label"), sure: a["sure"] == true }));
                        Some(Line {
                            id: r["id"].as_str()?.into(),
                            title: text(r, "title"),
                            text: text(r, "text"),
                            group: text(r, "group"),
                            glyph: text(r, "glyph"),
                            at: time(r, "at"),
                            on: r["on"].as_bool(),
                            meter: r["meter"].as_f64().map(|m| m.clamp(0.0, 1.0) as f32),
                            actions: deeds("actions"),
                            options: deeds("options"),
                            value: text(r, "value"),
                        })
                    }),
                })
            }),
            needs: list(&v["needs"], |n| {
                Some(Need {
                    ask: match n["kind"].as_str()? {
                        "confirm" => Ask::Confirm,
                        "approval" => Ask::Approval,
                        "question" => Ask::Question,
                        "alert" => Ask::Alert,
                        _ => return None,
                    },
                    id: text(n, "id"),
                    job: text(n, "ref"),
                    title: text(n, "title"),
                    text: text(n, "text"),
                    offers: list(&n["actions"], |a| Some((a["id"].as_str()?.into(), a["label"].as_str()?.into()))),
                })
            }),
            tasks: list(&v["jobs"], |j| {
                Some(Task {
                    id: j["id"].as_str()?.into(),
                    title: text(j, "title"),
                    status: text(j, "status"),
                    since: time(j, "since"),
                    finished: time(j, "finished"),
                    text: text(j, "text"),
                })
            }),
            watches: list(&v["watches"], |w| {
                Some(Watch {
                    id: w["id"].as_str()?.into(),
                    title: text(w, "title"),
                    when: text(w, "when"),
                    active: w["active"] == true,
                    last: time(w, "last_run"),
                    said: text(w, "said"),
                })
            }),
            done: list(&v["done"], |d| {
                Some(Done {
                    id: d["id"].as_str()?.into(),
                    at: time(d, "at"),
                    title: text(d, "title"),
                    text: text(d, "text"),
                    what: match d["kind"].as_str()? {
                        "files" => What::Files {
                            names: list(&d["files"], |f| f.as_str().map(String::from)),
                            count: d["count"].as_u64().unwrap_or(0) as usize,
                            undone: d["undone"] == true,
                            can_undo: d["can_undo"] == true,
                        },
                        "job" => What::Job { status: text(d, "status") },
                        _ => What::Said,
                    },
                })
            }),
        }
    }
    /// How many of the jobs are not over yet. They come first.
    pub fn live(&self) -> usize {
        self.tasks.iter().take_while(|t| t.finished == 0).count()
    }
}

impl Memory {
    pub fn fits(&self, search: &str) -> bool {
        let q = search.trim().to_lowercase();
        q.is_empty() || self.title.to_lowercase().contains(&q) || self.preview.to_lowercase().contains(&q)
    }
}

pub fn memories(v: &Value) -> Vec<Memory> {
    list(&v["items"], |i| {
        Some(Memory {
            id: i["id"].as_str()?.into(),
            note: i["kind"] == "note",
            title: text(i, "title"),
            preview: text(i, "preview"),
            forgotten: i["forgotten"] == true,
            pinned: i["pinned"] == true,
            item: i.clone(),
        })
    })
}
pub fn undo(v: &Value) -> Undo {
    Undo {
        turn: text(v, "turn"),
        token: text(v, "token"),
        // What is skipped or already back stays as it is.
        files: list(&v["files"], |f| match f["action"].as_str()? {
            "restore" => Some((text(f, "path"), true)),
            "move to recovery" => Some((text(f, "path"), false)),
            _ => None,
        }),
    }
}

/// Everything but the memory, which is asked for on its own.
pub fn look() -> String {
    json!({"cmd": "mission"}).to_string()
}
/// Answer something that waits. Only ever from a press of the user on the very thing shown.
pub fn allow(n: &Need, yes: bool) -> String {
    match n.ask {
        Ask::Confirm => json!({"cmd": "confirm_answer", "ok": yes, "id": n.id}),
        _ => json!({"cmd": "job", "action": if yes { "approve" } else { "deny" }, "ref": n.job, "item": n.id}),
    }
    .to_string()
}
pub fn answer(job: &str, id: &str, text: &str) -> String {
    json!({"cmd": "job", "action": "answer", "ref": job, "item": id, "text": text}).to_string()
}
/// Take what an alert offers, or "dismiss" it.
pub fn alert(id: &str, offer: &str) -> String {
    json!({"cmd": "task", "id": id, "action": offer}).to_string()
}
/// Put a job on screen: its answer once it has one, else how it is getting on.
pub fn show(job: &str, over: bool) -> String {
    json!({"cmd": "job", "action": if over { "result" } else { "show" }, "ref": job}).to_string()
}
pub fn watch(id: &str, action: &str) -> String {
    json!({"cmd": "watch", "action": action, "ref": id}).to_string()
}
/// Ask one of its abilities, or have it do something.
pub fn ability(name: &str, action: &str, text: &str) -> String {
    json!({"cmd": "ability", "name": name, "action": action, "text": text}).to_string()
}
/// Do what the search has found.
pub fn found(id: &str) -> String {
    json!({"cmd": "ability", "name": "find", "action": "do", "id": id}).to_string()
}
/// A press on a line of a page, or what was written there.
pub fn page(page: &str, row: &str, action: &str, text: &str) -> String {
    json!({"cmd": "page", "page": page, "row": row, "action": action, "text": text}).to_string()
}
pub fn recall() -> String {
    json!({"cmd": "memory", "action": "list"}).to_string()
}
/// "pin" (and off again), "forget" or "restore". Nothing is deleted.
pub fn keep(m: &Memory, action: &str) -> String {
    json!({"cmd": "memory", "action": action, "item": m.item}).to_string()
}
pub fn preview(turn: &str) -> String {
    json!({"cmd": "checkpoint", "action": "preview", "turn": turn}).to_string()
}
pub fn put_back(token: &str) -> String {
    json!({"cmd": "checkpoint", "action": "undo", "token": token}).to_string()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn everything_is_read() {
        let m = Mission::read(&json!({
            "needs": [{"kind": "approval", "id": "p1", "ref": "tidy", "title": "Tidy", "text": "run x"}, {"kind": "alert", "id": "a", "title": "Battery", "actions": [{"id": "Details", "label": "Details"}]}, {"kind": "new one"}],
            "jobs": [{"id": "tidy", "title": "Tidy", "status": "running", "since": 5.5, "finished": 0}, {"id": "old", "status": "done", "finished": 9.0}],
            "watches": [{"id": "w", "title": "Disk", "when": "every day at 08:00", "active": true, "last_run": 7}],
            "done": [{"kind": "files", "id": "t1", "at": 4, "files": ["a.txt"], "count": 3, "can_undo": true}, {"kind": "said", "id": "x", "at": 3, "title": "Hi"}],
        }));
        assert_eq!((m.needs.len(), m.live(), m.tasks[0].since, m.tasks[1].finished), (2, 1, 5, 9));
        assert_eq!((m.needs[0].ask, m.needs[1].offers[0].1.as_str()), (Ask::Approval, "Details"));
        assert!(m.watches[0].active && m.done[1].what == What::Said);
        assert_eq!(m.done[0].what, What::Files { names: vec!["a.txt".into()], count: 3, undone: false, can_undo: true });
        assert_eq!(Mission::read(&json!({})), Mission::default());
    }
    #[test]
    fn a_page_is_laid_out_by_what_is_sent() {
        let rows = json!([{"id": "week", "title": "This week", "meter": 1.4, "at": 3.2}, {"title": "no id"}, {"id": "p", "on": false, "actions": [{"id": "x", "label": "Stop", "sure": true}, {"label": "?"}]}]);
        let m = Mission::read(&json!({"pages": [{"id": "budget", "title": "Budget", "rows": rows}, {"rows": []}]}));
        let [p] = &m.pages[..] else { panic!("one page") };
        assert_eq!((p.lines.len(), p.lines[0].meter, p.lines[0].at, p.lines[0].on), (2, Some(1.0), 3, None));
        assert_eq!((p.lines[1].on, &p.lines[1].actions[..]), (Some(false), &[Deed { id: "x".into(), label: "Stop".into(), sure: true }][..]));
        assert_eq!(news(&json!({"type": "page_result", "ok": true, "text": "Done."})), Some(News::Did { ok: true, text: "Done.".into() }));
    }
    #[test]
    fn what_was_asked_for_comes_back_as_what_it_is() {
        let of = |v: Value| news(&v);
        assert_eq!(of(json!({"type": "memory_result", "action": "list", "ok": true, "items": []})), Some(News::Memory(vec![])));
        assert_eq!(of(json!({"type": "memory_result", "action": "pin", "ok": true, "text": "Pinned."})), Some(News::Did { ok: true, text: "Pinned.".into() }));
        assert_eq!(of(json!({"type": "checkpoint_result", "action": "preview", "ok": false, "text": "Gone"})), Some(News::Did { ok: false, text: "Gone".into() }));
        assert_eq!(of(json!({"type": "level", "level": 0.4})), None);
    }
    #[test]
    fn what_the_search_finds_is_read() {
        let v = json!({"type": "ability_result", "name": "find", "q": "tea", "hits": [{"id": "Routine:tea", "title": "Tea", "glyph": "play", "score": 3}, {"title": "no id"}]});
        let Some(News::Found { query, hits }) = news(&v) else { panic!() };
        assert_eq!((query.as_str(), hits.len(), hits[0].score), ("tea", 1, 3));
        assert_eq!(news(&json!({"type": "ability_result", "ok": false, "text": "Mark some text first."})), Some(News::Said("Mark some text first.".into())));
        assert_eq!(news(&json!({"type": "open_page", "page": "this"})), Some(News::Open("this".into())));
    }
    #[test]
    fn an_answer_names_what_it_answers() {
        let mut n = Need { ask: Ask::Approval, id: "p1".into(), job: "tidy".into(), title: String::new(), text: String::new(), offers: vec![] };
        let v: Value = serde_json::from_str(&allow(&n, false)).unwrap();
        assert_eq!((&v["action"], &v["ref"], &v["item"]), (&json!("deny"), &json!("tidy"), &json!("p1")));
        n.ask = Ask::Confirm;
        let v: Value = serde_json::from_str(&allow(&n, true)).unwrap();
        assert_eq!((&v["cmd"], &v["ok"], &v["id"]), (&json!("confirm_answer"), &json!(true), &json!("p1")));
    }
    #[test]
    fn a_memory_goes_back_as_it_came() {
        let raw = json!({"id": "exchange:1", "kind": "exchange", "path": "x.jsonl", "title": "Hi", "version": "v", "record": "r", "occurrence": 2});
        let m = memories(&json!({ "items": [raw] }));
        assert!(!m[0].note && m[0].fits(" hI ") && !m[0].fits("tea"));
        let v: Value = serde_json::from_str(&keep(&m[0], "forget")).unwrap();
        assert_eq!(v["item"], raw);
    }
    #[test]
    fn only_what_would_change_is_shown_before_undoing() {
        let u = undo(&json!({"turn": "t", "token": "k", "files": [{"path": "a", "action": "restore"}, {"path": "b", "action": "move to recovery"}, {"path": "c", "action": "skipped"}]}));
        assert_eq!(u.files, [("a".to_string(), true), ("b".to_string(), false)]);
    }
}
