//! MARTIN's artifacts: the rich answers it puts on screen, read from its JSON into blocks that can be drawn.
//! What a block needs but does not have is left empty, and a kind nobody knows is left out.
use crate::date::Date;
use serde_json::Value;

/// How a stretch of a paragraph differs from the rest. Places count UTF-16 units, as Windows does.
#[derive(Clone, Debug, PartialEq)]
pub enum Kind {
    Strong,
    Emphasis,
    Code,
    Link(String),
}
#[derive(Clone, Debug, PartialEq)]
pub struct Span {
    pub from: u32,
    pub to: u32,
    pub kind: Kind,
}
#[derive(Clone, Copy, Debug, PartialEq, Eq, Default)]
pub enum Role {
    #[default]
    Body,
    Heading(u8),
    /// How deep it is inside other lists.
    Item(u8),
}
#[derive(Clone, Debug, Default, PartialEq)]
pub struct Para {
    pub role: Role,
    /// What stands before an item: a dot or its number.
    pub mark: String,
    pub text: String,
    pub spans: Vec<Span>,
}
pub type Rich = Vec<Para>;

#[derive(Clone, Debug, Default, PartialEq)]
pub struct Picture {
    /// Where the file is on this computer; empty when there is none.
    pub file: String,
    pub caption: String,
}
#[derive(Clone, Debug, Default, PartialEq)]
pub struct Choice {
    pub title: String,
    pub meta: String,
    pub detail: Rich,
    pub image: String,
    pub price: String,
    pub was: String,
    /// Per cent off, when both prices can be read.
    pub off: u32,
    pub rating: Option<f32>,
    pub reviews: String,
}
#[derive(Clone, Debug, Default, PartialEq)]
pub struct Stat {
    pub icon: String,
    pub value: String,
    pub label: String,
    pub delta: String,
}
#[derive(Clone, Debug, Default, PartialEq)]
pub struct Step {
    pub title: String,
    pub text: Rich,
    pub command: String,
    pub image: String,
}
#[derive(Clone, Debug, Default, PartialEq)]
pub struct Task {
    pub text: String,
    pub note: String,
    pub done: bool,
}
#[derive(Clone, Debug, Default, PartialEq)]
pub struct Entry {
    pub title: String,
    pub text: String,
    pub meta: String,
    pub image: String,
    pub tags: Vec<String>,
    pub url: String,
}
#[derive(Clone, Debug, Default, PartialEq)]
pub struct Moment {
    pub time: String,
    pub title: String,
    pub text: String,
    pub now: bool,
}
#[derive(Clone, Debug, Default, PartialEq)]
pub struct Bar {
    pub label: String,
    /// 0 to 1.
    pub part: f32,
    pub says: String,
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Tone {
    Info,
    Warn,
    Good,
}
/// A cell of a table; yes and no become signs.
#[derive(Clone, Debug, PartialEq)]
pub enum Cell {
    Yes,
    No,
    Text(String),
}

#[derive(Clone, Debug, PartialEq)]
pub enum Block {
    Text(Rich),
    Image(Picture),
    Gallery(Vec<Picture>),
    Chart {
        title: String,
        line: bool,
        unit: String,
        labels: Vec<String>,
        series: Vec<(String, Vec<f32>)>,
        /// Where its scale ends, when that is known.
        min: Option<f32>,
        max: Option<f32>,
        /// It keeps itself up to date: room for so many readings, the latest at the right.
        slots: Option<usize>,
    },
    Table { columns: Vec<String>, rows: Vec<Vec<Cell>>, best: Option<usize> },
    Options { prompt: String, items: Vec<Choice> },
    Sources(Vec<(String, String)>),
    Stats(Vec<Stat>),
    Callout { tone: Tone, title: String, text: Rich },
    Steps { title: String, items: Vec<Step> },
    Checklist { title: String, items: Vec<Task> },
    List { title: String, items: Vec<Entry> },
    Timeline { title: String, items: Vec<Moment> },
    Code { lang: String, code: String },
    Quote { text: String, by: String },
    Facts { title: String, items: Vec<(String, String)> },
    Hero { file: String, title: String, caption: String },
    Progress { title: String, items: Vec<Bar> },
    /// Counts down for `seconds` from when it appears, or to `until`, local seconds since 1970.
    Timer { seconds: i64, until: Option<i64>, label: String },
    Media { image: String, title: String, text: String, meta: String, duration: String, url: String },
    Profile { image: String, name: String, role: String, facts: Vec<String> },
}

#[derive(Clone, Debug, Default, PartialEq)]
pub struct Artifact {
    pub id: String,
    pub title: String,
    pub subtitle: String,
    /// The time of day it was made.
    pub clock: String,
    /// Still being filled, and what MARTIN is doing for it.
    pub live: bool,
    pub status: String,
    pub blocks: Vec<Block>,
}

/// Text, also of a number or a yes; anything else is empty.
fn text(v: &Value) -> String {
    match v {
        Value::String(s) => s.trim().to_string(),
        Value::Number(_) | Value::Bool(_) => v.to_string(),
        _ => String::new(),
    }
}
fn number(v: &Value) -> Option<f32> {
    let n = v.as_f64().or_else(|| v.as_str()?.replace(',', "").trim().parse().ok())? as f32;
    n.is_finite().then_some(n)
}
fn list<T>(v: &Value, f: impl Fn(&Value) -> T) -> Vec<T> {
    v.as_array().map(|a| a.iter().map(f).collect()).unwrap_or_default()
}
/// The path in a `file://` address; pictures from elsewhere were fetched by the daemon already.
fn file(v: &Value) -> String {
    let Some(p) = v.as_str().and_then(|s| s.strip_prefix("file:///")) else { return String::new() };
    let (b, mut out, mut i) = (p.as_bytes(), vec![], 0);
    while i < b.len() {
        match (b[i], p.get(i + 1..i + 3).and_then(|h| u8::from_str_radix(h, 16).ok())) {
            (b'%', Some(c)) => {
                out.push(c);
                i += 3;
            }
            (c, _) => {
                out.push(c);
                i += 1;
            }
        }
    }
    String::from_utf8_lossy(&out).replace('/', "\\")
}
/// Only what a browser opens; nothing in an answer may start a program.
fn web(v: &Value) -> String {
    let s = text(v);
    if s.starts_with("https://") || s.starts_with("http://") { s } else { String::new() }
}
/// The number in a price, whatever the currency.
fn amount(s: &str) -> Option<f32> {
    let n: String = s.chars().skip_while(|c| !c.is_ascii_digit()).take_while(|c| c.is_ascii_digit() || matches!(c, ',' | '.')).filter(|c| *c != ',').collect();
    n.trim_end_matches('.').parse().ok()
}
/// `2026-12-28T09:30`, local time.
fn moment(s: &str) -> Option<i64> {
    let at = |r: std::ops::Range<usize>| s.get(r).and_then(|t| t.parse::<i64>().ok());
    Some(Date::parse(s.get(..10)?)?.at(at(11..13).unwrap_or(0) * 60 + at(14..16).unwrap_or(0)) + at(17..19).unwrap_or(0))
}
fn cell(v: &Value) -> Cell {
    let s = text(v);
    match s.to_lowercase().as_str() {
        "✓" | "✔" | "yes" | "true" => Cell::Yes,
        "✗" | "✘" | "no" | "false" | "—" | "-" => Cell::No,
        _ => Cell::Text(s),
    }
}

fn block(b: &Value) -> Option<Block> {
    let (title, items) = (text(&b["title"]), &b["items"]);
    let rich = |v: &Value| markdown(v.as_str().unwrap_or_default());
    Some(match b["type"].as_str()? {
        "text" => Block::Text(rich(&b["text"])),
        "image" => Block::Image(Picture { file: file(&b["src"]), caption: text(&b["caption"]) }),
        "gallery" => Block::Gallery(list(&b["images"], |i| Picture { file: file(&i["src"]), caption: text(&i["caption"]) })),
        "chart" => Block::Chart {
            title,
            line: b["kind"] == "line",
            unit: text(&b["unit"]),
            labels: list(&b["labels"], text),
            series: list(&b["series"], |s| (text(&s["name"]), list(&s["values"], |v| number(v).unwrap_or(0.0)))),
            min: number(&b["min"]),
            max: number(&b["max"]),
            slots: b["feed"].is_object().then(|| b["feed"]["keep"].as_u64().unwrap_or(60).clamp(2, 240) as usize),
        },
        "table" => Block::Table { columns: list(&b["columns"], text), rows: list(&b["rows"], |r| list(r, cell)), best: b["highlight"].as_u64().map(|n| n as usize).filter(|n| *n > 0) },
        "options" => Block::Options {
            prompt: text(&b["prompt"]),
            items: list(items, |i| {
                let (price, was) = (text(&i["price"]), text(&i["was"]));
                let off = match (amount(&price), amount(&was)) {
                    (Some(n), Some(w)) if w > n => ((1.0 - n / w) * 100.0).round() as u32,
                    _ => 0,
                };
                Choice { title: text(&i["title"]), meta: text(&i["subtitle"]), detail: rich(&i["detail"]), image: file(&i["image"]), price, was, off, rating: number(&i["rating"]).map(|r| r.clamp(0.0, 5.0)), reviews: text(&i["reviews"]) }
            }),
        },
        "sources" => Block::Sources(list(items, |i| (text(&i["title"]), web(&i["url"])))),
        "stats" => Block::Stats(list(items, |i| Stat { icon: text(&i["icon"]), value: text(&i["value"]), label: text(&i["label"]), delta: text(&i["delta"]) })),
        "callout" => Block::Callout {
            tone: match b["tone"].as_str() {
                Some("warn") => Tone::Warn,
                Some("good") => Tone::Good,
                _ => Tone::Info,
            },
            title,
            text: rich(&b["text"]),
        },
        // An item of these may be just its text.
        "steps" => Block::Steps { title, items: list(items, |i| if i.is_string() { Step { title: text(i), ..Default::default() } } else { Step { title: text(&i["title"]), text: rich(&i["text"]), command: text(&i["command"]), image: file(&i["image"]) } }) },
        "checklist" => Block::Checklist { title, items: list(items, |i| if i.is_string() { Task { text: text(i), ..Default::default() } } else { Task { text: text(&i["text"]), note: text(&i["note"]), done: i["done"] == true } }) },
        "list" => Block::List { title, items: list(items, |i| Entry { title: if i.is_string() { text(i) } else { text(&i["title"]) }, text: text(&i["text"]), meta: text(&i["meta"]), image: file(&i["image"]), tags: list(&i["tags"], text), url: web(&i["url"]) }) },
        "timeline" => Block::Timeline { title, items: list(items, |i| Moment { time: text(&i["time"]), title: text(&i["title"]), text: text(&i["text"]), now: i["now"] == true }) },
        "code" => Block::Code { lang: text(&b["lang"]), code: ["code", "text"].iter().find_map(|k| b[*k].as_str()).unwrap_or_default().trim_end().replace('\t', "    ") },
        "quote" => Block::Quote { text: text(&b["text"]), by: text(&b["by"]) },
        "keyvalue" => Block::Facts { title, items: list(items, |i| if i.is_array() { (text(&i[0]), text(&i[1])) } else { (text(&i["label"]), text(&i["value"])) }) },
        "hero" => Block::Hero { file: [&b["src"], &b["image"]].into_iter().map(file).find(|f| !f.is_empty()).unwrap_or_default(), title, caption: text(&b["caption"]) },
        "progress" => Block::Progress {
            title,
            items: list(items, |i| {
                let (value, max, unit) = (number(&i["value"]).unwrap_or(0.0), number(&i["max"]).filter(|m| *m > 0.0).unwrap_or(100.0), i["unit"].as_str().unwrap_or_default());
                let says = Some(text(&i["text"])).filter(|t| !t.is_empty()).unwrap_or(format!("{value}{unit} / {max}{unit}"));
                Bar { label: text(&i["label"]), part: (value / max).clamp(0.0, 1.0), says }
            }),
        },
        "timer" => Block::Timer { seconds: b["seconds"].as_f64().map_or(0, |s| s.clamp(0.0, 1e9) as i64), until: b["until"].as_str().and_then(moment), label: text(&b["label"]) },
        "media" => Block::Media { image: file(&b["image"]), title, text: text(&b["text"]), meta: text(&b["meta"]), duration: text(&b["duration"]), url: web(&b["url"]) },
        "profile" => Block::Profile { image: file(&b["image"]), name: text(&b["name"]), role: text(&b["role"]), facts: list(&b["facts"], text) },
        _ => return None,
    })
}

impl Artifact {
    pub fn read(v: &Value) -> Option<Artifact> {
        Some(Artifact {
            id: v["id"].as_str()?.into(),
            title: text(&v["title"]),
            subtitle: text(&v["subtitle"]),
            clock: v["created"].as_str().and_then(|c| c.get(11..16)).unwrap_or_default().into(),
            live: v["live"] == true,
            status: text(&v["status"]),
            blocks: v["blocks"].as_array().map(|b| b.iter().filter_map(block).collect()).unwrap_or_default(),
        })
    }
    /// How many things there are to choose from.
    pub fn choices(&self) -> usize {
        self.blocks.iter().find_map(|b| if let Block::Options { items, .. } = b { Some(items.len()) } else { None }).unwrap_or(0)
    }
    pub fn sources(&self) -> usize {
        self.blocks.iter().map(|b| if let Block::Sources(s) = b { s.len() } else { 0 }).sum()
    }
    /// The files of all pictures in it.
    pub fn pictures(&self) -> Vec<&str> {
        let mut out: Vec<&str> = vec![];
        for b in &self.blocks {
            match b {
                Block::Image(p) => out.push(&p.file),
                Block::Gallery(v) => out.extend(v.iter().map(|p| p.file.as_str())),
                Block::Options { items, .. } => out.extend(items.iter().map(|i| i.image.as_str())),
                Block::Steps { items, .. } => out.extend(items.iter().map(|i| i.image.as_str())),
                Block::List { items, .. } => out.extend(items.iter().map(|i| i.image.as_str())),
                Block::Hero { file, .. } => out.push(file),
                Block::Media { image, .. } | Block::Profile { image, .. } => out.push(image),
                _ => {}
            }
        }
        out.retain(|f| !f.is_empty());
        out
    }
}

/// The part of Markdown that answers are written in: headings, lists, bold, italics, code and links.
pub fn markdown(s: &str) -> Rich {
    let mut out: Vec<(Role, String, String)> = vec![];
    // Lines that follow each other are one paragraph, unless a new one starts by its look.
    let mut open = false;
    for raw in s.lines() {
        let line = raw.trim();
        let depth = ((raw.len() - raw.trim_start().len()) / 2).min(3) as u8;
        let rule = line.len() >= 3 && ["-", "*", "_"].iter().any(|c| line.replace(' ', "").trim_matches(|x: char| x.to_string() == **c).is_empty());
        if line.is_empty() || rule {
            open = false;
            continue;
        }
        let hashes = line.chars().take_while(|c| *c == '#').count();
        let digits = line.chars().take_while(|c| c.is_ascii_digit()).count();
        if (1..=6).contains(&hashes) && line[hashes..].starts_with(' ') {
            out.push((Role::Heading(hashes as u8), String::new(), line[hashes..].trim().trim_end_matches('#').trim().into()));
            open = false;
        } else if let Some(t) = ["- ", "* ", "+ ", "• "].iter().find_map(|m| line.strip_prefix(m)) {
            out.push((Role::Item(depth), "•".into(), t.trim().into()));
            open = true;
        } else if (1..=3).contains(&digits) && (line[digits..].starts_with(". ") || line[digits..].starts_with(") ")) {
            out.push((Role::Item(depth), format!("{}.", &line[..digits]), line[digits + 2..].trim().into()));
            open = true;
        } else {
            let line = line.strip_prefix('>').map_or(line, str::trim);
            match out.last_mut().filter(|_| open) {
                Some(last) => {
                    last.2.push(' ');
                    last.2.push_str(line);
                }
                None => out.push((Role::Body, String::new(), line.into())),
            }
            open = true;
        }
    }
    out.into_iter()
        .map(|(role, mark, t)| {
            let (text, spans) = inline(&t);
            Para { role, mark, text, spans }
        })
        .collect()
}

fn inline(s: &str) -> (String, Vec<Span>) {
    let (mut out, mut spans, mut at) = (String::new(), vec![], 0u32);
    go(s, &mut out, &mut spans, &mut at, 0);
    (out, spans)
}
fn go(s: &str, out: &mut String, spans: &mut Vec<Span>, at: &mut u32, deep: u8) {
    let mut rest = s;
    let mut before = ' ';
    while let Some(c) = rest.chars().next() {
        let found = (deep < 4).then(|| marked(rest, before)).flatten();
        if let Some((inner, kind, used)) = found {
            let from = *at;
            if kind == Kind::Code || matches!(&kind, Kind::Link(u) if u == inner) {
                out.push_str(inner);
                *at += inner.encode_utf16().count() as u32;
            } else {
                go(inner, out, spans, at, deep + 1);
            }
            spans.push(Span { from, to: *at, kind });
            before = 'a';
            rest = &rest[used..];
            continue;
        }
        // A sign that is meant as itself.
        let mut take = c;
        if c == '\\' {
            if let Some(n) = rest[1..].chars().next().filter(|n| n.is_ascii_punctuation()) {
                take = n;
                rest = &rest[1..];
            }
        }
        out.push(take);
        *at += take.len_utf16() as u32;
        before = take;
        rest = &rest[take.len_utf8()..];
    }
}
/// What is marked at the very start of `s`: the text inside, how it is marked and how much of `s` that takes.
fn marked(s: &str, before: char) -> Option<(&str, Kind, usize)> {
    let pair = |m: &str, kind: Kind| {
        let r = s.strip_prefix(m)?;
        let end = r.find(m).filter(|e| *e > 0)?;
        // `2 * 3 * 4` is no emphasis, nor is snake_case.
        let tight = !r.starts_with(' ') && !r[..end].ends_with(' ');
        let outside = !m.starts_with('_') || !before.is_alphanumeric() && !r[end + m.len()..].starts_with(char::is_alphanumeric);
        (m == "`" || tight && outside).then(|| (&r[..end], kind, end + 2 * m.len()))
    };
    if let Some(r) = s.strip_prefix('[') {
        let end = r.find("](")?;
        let close = r[end..].find(')')? + end;
        let url = r[end + 2..close].split(' ').next().unwrap_or_default();
        let url = web(&Value::from(url));
        return (!r[..end].contains('[') && !url.is_empty()).then(|| (&r[..end], Kind::Link(url), close + 2));
    }
    if (s.starts_with("https://") || s.starts_with("http://")) && !before.is_alphanumeric() {
        let end = s.find(|c: char| c.is_whitespace() || matches!(c, '<' | '>' | '"' | ')' | ']')).unwrap_or(s.len());
        let url = s[..end].trim_end_matches(['.', ',', ';', ':', '!', '?', '*', '_']);
        return Some((url, Kind::Link(url.into()), url.len()));
    }
    pair("`", Kind::Code).or_else(|| pair("**", Kind::Strong)).or_else(|| pair("__", Kind::Strong)).or_else(|| (!s.starts_with("**") && !s.starts_with("__")).then(|| pair("*", Kind::Emphasis).or_else(|| pair("_", Kind::Emphasis))).flatten())
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    fn one(b: Value) -> Block {
        block(&b).unwrap()
    }
    #[test]
    fn it_reads_an_answer_and_leaves_out_what_it_does_not_know() {
        let a = Artifact::read(&json!({"id": "x", "title": "Tea", "created": "2026-12-28 09:05", "live": true, "blocks": [
            {"type": "hologram"}, {"type": "options", "items": [{"title": "Green", "price": "$1,200.50", "was": "$2,401", "image": "file:///C:/My%20Pictures/tea.png"}, {}]},
            {"type": "sources", "items": [{"title": "A", "url": "https://a.example"}, {"title": "Bad", "url": "file:///C:/Windows/notepad.exe"}]}, 7]})).unwrap();
        assert_eq!((a.clock.as_str(), a.live, a.blocks.len(), a.choices(), a.sources()), ("09:05", true, 2, 2, 2));
        assert_eq!(a.pictures(), ["C:\\My Pictures\\tea.png"]);
        let Block::Options { items, .. } = &a.blocks[0] else { panic!() };
        assert_eq!((items[0].off, items[1].off), (50, 0));
        let Block::Sources(s) = &a.blocks[1] else { panic!() };
        assert_eq!((s[0].1.as_str(), s[1].1.as_str()), ("https://a.example", ""), "a link never opens a file");
        assert_eq!(Artifact::read(&json!(null)), None);
    }
    #[test]
    fn values_come_as_they_are_or_not_at_all() {
        assert_eq!(one(json!({"type": "table", "columns": ["A", "B"], "rows": [["x", true], [3, "—"]], "highlight": 1})), Block::Table { columns: vec!["A".into(), "B".into()], rows: vec![vec![Cell::Text("x".into()), Cell::Yes], vec![Cell::Text("3".into()), Cell::No]], best: Some(1) });
        assert_eq!(one(json!({"type": "chart", "labels": ["a"], "series": [{"values": [1, "2,000", null]}]})), Block::Chart { title: "".into(), line: false, unit: "".into(), labels: vec!["a".into()], series: vec![("".into(), vec![1.0, 2000.0, 0.0])], min: None, max: None, slots: None });
        let Block::Progress { items, .. } = one(json!({"type": "progress", "items": [{"label": "Run", "value": 30, "max": 40, "unit": " km"}, {"value": 9, "max": 0}]})) else { panic!() };
        assert_eq!((items[0].part, items[0].says.as_str(), items[1].part), (0.75, "30 km / 40 km", 0.09));
        assert_eq!(one(json!({"type": "keyvalue", "items": [["Size", 3], {"label": "Colour", "value": "red"}]})), Block::Facts { title: "".into(), items: vec![("Size".into(), "3".into()), ("Colour".into(), "red".into())] });
        assert_eq!(one(json!({"type": "timer", "until": "1970-01-02T01:01:05", "seconds": -4})), Block::Timer { seconds: 0, until: Some(86400 + 3665), label: "".into() });
        for kind in ["text", "image", "gallery", "chart", "table", "options", "sources", "stats", "callout", "steps", "checklist", "list", "timeline", "code", "quote", "keyvalue", "hero", "progress", "timer", "media", "profile"] {
            assert!(block(&json!({"type": kind})).is_some(), "{kind} without anything in it");
        }
    }
    #[test]
    fn markdown_becomes_paragraphs_and_stretches() {
        let r = markdown("# Plan\nFirst line\nsame one.\n\n- **Bold** and `a_b*c`\n  - deeper\n2. two\n---\n> said");
        let seen: Vec<_> = r.iter().map(|p| (p.role, p.mark.as_str(), p.text.as_str())).collect();
        assert_eq!(seen, [(Role::Heading(1), "", "Plan"), (Role::Body, "", "First line same one."), (Role::Item(0), "•", "Bold and a_b*c"), (Role::Item(1), "•", "deeper"), (Role::Item(0), "2.", "two"), (Role::Body, "", "said")]);
        assert_eq!(r[2].spans, [Span { from: 0, to: 4, kind: Kind::Strong }, Span { from: 9, to: 14, kind: Kind::Code }]);
        let (t, s) = inline("😀 see [the *docs*](https://x.example/a) or https://y.example.");
        assert_eq!(t, "😀 see the docs or https://y.example.");
        assert_eq!(s[1], Span { from: 7, to: 15, kind: Kind::Link("https://x.example/a".into()) });
        assert_eq!(s[2].kind, Kind::Link("https://y.example".into()));
        for plain in ["2 * 3 * 4", "snake_case_name", "a ** b", "[x](javascript:1)", "**", "é*"] {
            assert_eq!(inline(plain), (plain.to_string(), vec![]), "{plain}");
        }
        assert_eq!(inline("\\*not\\*").0, "*not*");
    }
}
