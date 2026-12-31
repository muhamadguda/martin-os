//! Mission control: what MARTIN needs, does, watches, remembers and has done, in one place.
use super::bar::{martin_mood, martin_name, utc};
use super::home::ago;
use crate::state::*;
use crate::ui::*;
use smooth_compose::orb::HALF;
use smooth_compose::Shared;
use smooth_core::i18n::{plural, tr};
use smooth_core::martin::elapsed;
use smooth_core::mission::{Ask, Done, Line, Memory, Need, Page, Task, Watch, What as Did};
use smooth_core::{rect, Rect};

const PAD: f32 = 18.0;
const HEAD: f32 = 2.0 * HALF;
const TABS: f32 = 36.0;
const LINE: f32 = 40.0;
const ROW: f32 = 56.0;
/// With what a watch said last under it.
const TALL: f32 = 72.0;
const TITLE: f32 = 30.0;
/// Room at the right edge for the mark that shows where the scrolling has got to.
const EDGE: f32 = 10.0;
/// Inside the card of something that waits for the user.
const IN: f32 = 14.0;
const BUTTON: f32 = 32.0;
/// How many files are named before undoing.
const NAMED: usize = 4;

pub fn size(ctx: Ctx) -> (f32, f32) {
    (560.0f32.min(ctx.w - 24.0), 640.0f32.min(ctx.h - 24.0))
}
fn name(d: Desk) -> &'static str {
    match d {
        Desk::Now => tr("Now"),
        Desk::Watches => tr("Watches"),
        Desk::Memory => tr("Remembered"),
        Desk::Done => tr("Done"),
        Desk::More => tr("More"),
    }
}
/// What a page or a line of it calls its picture.
pub fn glyph(name: &str) -> char {
    match name {
        "stop" => g::STOP,
        "hide" => g::HIDE,
        "shield" => g::SHIELD,
        "gauge" => g::SPEED,
        "clock" => g::CLOCK,
        "calendar" => g::CALENDAR,
        "list" => g::TODO,
        "check" => g::CHECK,
        "warn" => g::INFO,
        "file" => g::FILE,
        "folder" => g::FOLDER,
        "person" => g::PERSON,
        "link" => g::LINK,
        "window" => g::WINDOW,
        "screen" => g::SCREEN,
        "disk" => g::DISK,
        "app" => g::APPS,
        "sound" => g::HEADPHONES,
        "network" => g::NETWORK,
        "mic" => g::MIC,
        "camera" => g::CAMERA,
        "key" => g::KEY,
        "text" => g::TEXT,
        "home" => g::HOME,
        "bolt" => g::BOLT,
        "play" => g::PLAY,
        "focus" => g::FOCUS,
        "money" => g::CALC,
        "code" => g::CODE,
        "phone" => g::CAST,
        "globe" => g::GLOBE,
        "chat" => g::CHAT,
        "memory" => g::MEMORY,
        "refresh" => g::REFRESH,
        "download" => g::DOWNLOAD,
        "edit" => g::EDIT,
        "place" => g::PLACE,
        "leaf" => g::LEAF,
        "eye" => g::SEARCH,
        _ => g::BOLT,
    }
}

pub fn draw(ui: &mut Ui) {
    let (st, c) = (ui.st, ui.c);
    let m = &st.mission;
    let mut a = ui.p.area().inset(PAD, PAD);
    let mut top = a.cut_top(HEAD);
    ui.out.orb = Some((top.cut_left(HEAD).center_point(), martin_mood(st)));
    top.cut_left(8.0);
    for (glyph, label, act) in [(g::CLOSE, tr("Close"), Act::Close), (g::CHAT, tr("Conversation"), Act::Open(What::Chat))] {
        ui.icon_button(top.cut_right(32.0).center(32.0, 32.0), glyph, label, act).tip = Some(label.into());
        top.cut_right(4.0);
    }
    let two = top.center(top.w, 36.0);
    ui.text(tr("Mission control"), rect(two.x, two.y, two.w, 20.0), 15.0, 600, c.text);
    ui.text(&doing(st), rect(two.x, two.y + 20.0, two.w, 16.0), 11.5, 400, c.dim);
    a.cut_top(12.0);

    let needs = m.all.as_ref().map_or(0, |a| a.needs.len());
    let tabs = Desk::ALL.map(|d| {
        let label = if d == Desk::Now && needs > 0 { format!("{} · {needs}", name(d)) } else { name(d).to_string() };
        (label, d == m.desk, Act::Desk(d))
    });
    ui.segments(a.cut_top(TABS), &tabs);
    a.cut_top(10.0);

    if st.martin.is_none() {
        return ui.empty(a, g::OFFLINE, tr("MARTIN is not running"), "");
    }
    match m.desk {
        Desk::Memory => {
            ui.field(a.cut_top(LINE), Field::Recall, tr("Search what is remembered"), Some(g::SEARCH), 13.5);
            a.cut_top(8.0);
        }
        Desk::Now if m.answering.is_some() => {
            let mut line = a.cut_bottom(LINE);
            a.cut_bottom(10.0);
            let b = line.cut_right(LINE);
            line.cut_right(8.0);
            let s = ui.button(b, None, "", Kind::Primary, Act::Submit(Field::Reply));
            (s.label, s.tip) = (tr("Send").into(), Some(tr("Send").into()));
            ui.p.icon(g::SEND, b, 15.0, c.on_accent);
            ui.field(line, Field::Reply, tr("Write your answer"), None, 13.5);
        }
        Desk::Done if m.undo.is_some() => undo(ui, &mut a),
        Desk::More => {
            if let Some(p) = m.open_page() {
                page_head(ui, p, &mut a);
            }
        }
        _ => {}
    }

    let rows = rows(ui.p.shared(), st, a.w);
    if rows.is_empty() {
        // Nothing is said about what has not arrived yet.
        if if m.desk == Desk::Memory { m.memory.is_none() } else { m.all.is_none() } {
            return;
        }
        let (glyph, title, sub) = match m.desk {
            Desk::Now => (g::CHECK, tr("All quiet"), tr("Jobs and questions for you show up here")),
            Desk::Watches => (g::CLOCK, tr("No watches yet"), tr("Ask MARTIN to keep an eye on something")),
            Desk::Memory if !st.draft(Field::Recall).trim().is_empty() => (g::SEARCH, tr("Nothing found"), st.draft(Field::Recall)),
            Desk::Memory => (g::PERSON, tr("Nothing here yet"), ""),
            Desk::Done => (g::TODO, tr("Nothing here yet"), ""),
            Desk::More => match m.open_page() {
                Some(p) => (glyph(&p.glyph), tr("Nothing here yet"), p.empty.as_str()),
                None => (g::BOLT, tr("Nothing here yet"), ""),
            },
        };
        return ui.empty(a, glyph, title, sub);
    }
    ui.out.body = Some((a, rows.iter().map(|r| r.1).sum()));
}

/// The way back, the name of the page, and the field when it has one.
fn page_head(ui: &mut Ui, p: &Page, a: &mut Rect) {
    let c = ui.c;
    let mut top = a.cut_top(32.0);
    let back = tr("Back");
    ui.icon_button(top.cut_left(32.0).center(30.0, 30.0), g::BACK, back, Act::Mission(Press::Page(None))).tip = Some(back.into());
    top.cut_left(6.0);
    ui.text(&p.title, top, 14.0, 600, c.text);
    a.cut_top(6.0);
    if !p.ask.is_empty() {
        let mut line = a.cut_bottom(LINE);
        a.cut_bottom(10.0);
        let b = line.cut_right(LINE);
        line.cut_right(8.0);
        let s = ui.button(b, None, "", Kind::Primary, Act::Submit(Field::Page));
        (s.label, s.tip) = (tr("Send").into(), Some(tr("Send").into()));
        ui.p.icon(g::SEND, b, 15.0, c.on_accent);
        ui.field(line, Field::Page, &p.ask, None, 13.5);
    }
}

/// What it is busy with, in a few words.
fn doing(st: &State) -> String {
    let Some(all) = &st.mission.all else { return martin_name(st).into() };
    let sign = st.martin.as_ref().map(|m| m.sign.clone()).unwrap_or_default();
    if sign.stopped {
        return tr("Everything is stopped").into();
    }
    if sign.private {
        return tr("Private: nothing is written down").into();
    }
    if !all.needs.is_empty() {
        return tr("Waiting for you").into();
    }
    match all.live() {
        0 => tr("All quiet").into(),
        n => format!("{} · {}", tr("At work"), plural(n as u64, "job", "jobs")),
    }
}

/// Which files would change, before anything does.
fn undo(ui: &mut Ui, a: &mut Rect) {
    let c = ui.c;
    let Some(u) = &ui.st.mission.undo else { return };
    let lines = u.files.len().min(NAMED) + usize::from(u.files.len() > NAMED);
    let card = a.cut_bottom(IN + 20.0 + 6.0 + lines as f32 * 20.0 + 10.0 + BUTTON + IN);
    a.cut_bottom(10.0);
    ui.card(card);
    let mut r = card.inset(IN, IN);
    ui.text(tr("Put these files back?"), r.cut_top(20.0), 13.0, 600, c.text);
    r.cut_top(6.0);
    for (path, back) in u.files.iter().take(NAMED) {
        let mut l = r.cut_top(20.0);
        let what = if *back { tr("as it was") } else { tr("new, moved aside") };
        let w = ui.p.measure(what, 11.5, 400) + 4.0;
        ui.right(what, l.cut_right(w), 11.5, 400, c.faint);
        l.cut_right(10.0);
        ui.text(path.rsplit(['\\', '/']).next().unwrap_or(path), l, 12.5, 400, c.dim);
    }
    if u.files.len() > NAMED {
        ui.text(&tr("and {} more").replace("{}", &(u.files.len() - NAMED).to_string()), r.cut_top(20.0), 11.5, 400, c.faint);
    }
    r.cut_top(10.0);
    buttons(ui, r, vec![(tr("Undo").into(), Kind::Primary, Act::Mission(Press::PutBack)), (tr("Cancel").into(), Kind::Normal, Act::Mission(Press::Leave))]);
}
/// From the right, as wide as their words.
fn buttons(ui: &mut Ui, r: Rect, all: Vec<(String, Kind, Act)>) {
    let mut r = rect(r.x, r.bottom() - BUTTON, r.w, BUTTON);
    let most = (r.w - 8.0 * all.len() as f32) / all.len().max(1) as f32;
    for (label, kind, act) in all {
        let w = (ui.p.measure(&label, 13.0, 600) + 34.0).clamp(80.0f32.min(most), most);
        ui.button(r.cut_right(w), None, &label, kind, act);
        r.cut_right(8.0);
    }
}

enum Row<'a> {
    Title(&'a str),
    Page(&'a Page),
    Line(&'a Line),
    /// With the height of its words.
    Need(&'a Need, f32),
    Task(&'a Task),
    Watch(&'a Watch),
    Memory(&'a Memory),
    Done(&'a Done),
}

/// The list of the open tab with how tall each part is.
fn rows<'a>(sh: &Shared, st: &'a State, w: f32) -> Vec<(Row<'a>, f32)> {
    let m = &st.mission;
    let mut v = vec![];
    // A heading over the first of each kind.
    let mut last = "";
    let mut under = |v: &mut Vec<(Row<'a>, f32)>, t: &'a str| {
        if last != t {
            v.push((Row::Title(t), TITLE));
            last = t;
        }
    };
    if m.desk == Desk::Memory {
        let mut all: Vec<_> = m.memory.iter().flatten().filter(|i| i.fits(st.draft(Field::Recall))).collect();
        // Each kind together, the newest of it first as it came.
        all.sort_by_key(|i| if i.forgotten { 3 } else if i.pinned { 0 } else { 2 - u8::from(i.note) });
        for i in all {
            under(&mut v, if i.forgotten { tr("Forgotten") } else if i.pinned { tr("Kept") } else if i.note { tr("Notes") } else { tr("Conversations") });
            v.push((Row::Memory(i), ROW));
        }
        return v;
    }
    let Some(all) = &m.all else { return v };
    match m.desk {
        Desk::Now => {
            for n in &all.needs {
                under(&mut v, tr("Needs you"));
                let words = if n.text.is_empty() { 0.0 } else { sh.measure(&n.text, 12.5, 400, Some(w - EDGE - 2.0 * IN)).1.ceil() + 6.0 };
                v.push((Row::Need(n, words), IN + 20.0 + words + 10.0 + BUTTON + IN + 8.0));
            }
            for t in &all.tasks {
                under(&mut v, if t.finished == 0 { tr("Running") } else { tr("Finished") });
                v.push((Row::Task(t), ROW));
            }
        }
        Desk::Watches => v.extend(all.watches.iter().map(|w| (Row::Watch(w), if w.said.is_empty() { ROW } else { TALL }))),
        Desk::Done => {
            let day = |at: i64| smooth_platform::util::to_local(at).div_euclid(86400);
            let today = day(utc(st));
            for d in &all.done {
                under(&mut v, match today - day(d.at) {
                    0 => tr("Today"),
                    1 => tr("Yesterday"),
                    _ => tr("Earlier"),
                });
                v.push((Row::Done(d), ROW));
            }
        }
        Desk::More => match m.open_page() {
            None => {
                for p in &all.pages {
                    if !p.group.is_empty() {
                        under(&mut v, &p.group);
                    }
                    v.push((Row::Page(p), ROW));
                }
            }
            Some(p) => {
                for l in &p.lines {
                    if !l.group.is_empty() {
                        under(&mut v, &l.group);
                    }
                    v.push((Row::Line(l), if l.meter.is_some() { ROW + 8.0 } else { ROW }));
                }
            }
        },
        Desk::Memory => {}
    }
    v
}

pub fn body(ui: &mut Ui) {
    let st = ui.st;
    let mut a = ui.p.area();
    let rows = rows(ui.p.shared(), st, a.w);
    a.cut_right(EDGE);
    for (row, h) in rows {
        let r = a.cut_top(h);
        match row {
            Row::Title(t) => ui.text(t, r.inset(6.0, 0.0), 12.0, 600, ui.c.faint),
            Row::Need(n, words) => need(ui, n, words, rect(r.x, r.y, r.w, r.h - 8.0)),
            Row::Task(t) => task(ui, t, r),
            Row::Watch(w) => watch(ui, w, r),
            Row::Memory(i) => memory(ui, i, r),
            Row::Done(d) => done(ui, d, r),
            Row::Page(p) => page(ui, p, r),
            Row::Line(l) => line(ui, l, r),
        }
    }
}

fn need(ui: &mut Ui, n: &Need, words: f32, r: Rect) {
    let (st, c) = (ui.st, ui.c);
    ui.card(r);
    let mut a = r.inset(IN, IN);
    let mut top = a.cut_top(20.0);
    let glyph = match n.ask {
        Ask::Alert => g::BELL,
        Ask::Question => g::CHAT,
        Ask::Confirm | Ask::Approval => g::SHIELD,
    };
    ui.p.icon(glyph, top.cut_left(16.0), 14.0, c.accent);
    top.cut_left(8.0);
    let title = match n.ask {
        Ask::Confirm => tr("Asks before going on"),
        _ => n.title.as_str(),
    };
    ui.text(title, top, 13.0, 600, c.text);
    if words > 0.0 {
        a.cut_top(4.0);
        ui.para(&n.text, rect(a.x, a.y, a.w, words), 12.5, c.dim);
    }
    if st.mission.sent.as_ref() == Some(&n.id) {
        return ui.right(tr("Sent"), rect(a.x, a.bottom() - BUTTON, a.w, BUTTON), 12.5, 400, c.faint);
    }
    let press = |p: Press| Act::Mission(p);
    let id = || n.id.clone();
    let all = match n.ask {
        Ask::Confirm | Ask::Approval => vec![(tr("Allow").into(), Kind::Primary, press(Press::Allow(id(), true))), (tr("Deny").into(), Kind::Normal, press(Press::Allow(id(), false)))],
        Ask::Question => vec![(tr("Answer").into(), Kind::Primary, press(Press::Answer(id())))],
        Ask::Alert => {
            let offers = n.offers.iter().enumerate().map(|(i, o)| (o.1.clone(), if i == 0 { Kind::Primary } else { Kind::Normal }, press(Press::Offer(id(), o.0.clone()))));
            offers.chain([(tr("Dismiss").to_string(), Kind::Quiet, press(Press::Offer(id(), "dismiss".into())))]).collect()
        }
    };
    buttons(ui, a, all);
}

/// A picture, a title and a line under it. What is left for them after `room` at the right.
fn lines(ui: &Ui, r: Rect, glyph: char, on: bool, title: &str, sub: &str, room: f32, faint: bool) {
    let c = ui.c;
    let mut r = r.inset(6.0, 0.0);
    let tile = r.cut_left(36.0).center(36.0, 36.0);
    ui.p.fill(tile, 11.0, c.track);
    ui.p.icon(glyph, tile, 15.0, if on { c.accent } else { c.dim });
    r.cut_left(12.0);
    r.cut_right(room);
    ui.text(title, rect(r.x, r.y + 9.0, r.w, 20.0), 13.0, 600, if faint { c.dim } else { c.text });
    ui.text(sub, rect(r.x, r.y + 29.0, r.w, 17.0), 11.5, 400, if faint { c.faint } else { c.dim });
}
fn joined(parts: &[&str]) -> String {
    parts.iter().filter(|t| !t.is_empty()).copied().collect::<Vec<_>>().join(" · ")
}
/// Buttons at the end of a row, from the right.
fn ends(ui: &mut Ui, r: Rect, all: &[(char, &'static str, Act)]) {
    let mut r = r.inset(8.0, 0.0);
    for (glyph, label, act) in all {
        ui.icon_button(r.cut_right(32.0).center(30.0, 30.0), *glyph, label, act.clone()).tip = Some((*label).into());
    }
}

fn task(ui: &mut Ui, t: &Task, r: Rect) {
    let (st, c) = (ui.st, ui.c);
    let q = r.inset(0.0, 1.5);
    let live = t.finished == 0;
    ui.spot(q, &format!("{}: {}", t.title, if live { tr("Details") } else { tr("Show the answer") }), 14.0, Act::Mission(Press::Show(t.id.clone(), !live)));
    if live {
        ends(ui, q, &[(g::STOP, tr("Cancel"), Act::MartinCancel(t.id.clone()))]);
    }
    if !ui.p.sees(q) {
        return;
    }
    let armed = st.cancel_armed.as_ref().is_some_and(|a| a.0 == t.id);
    let sub = if st.cancelling.as_ref() == Some(&t.id) {
        tr("Stopping…").to_string()
    } else if armed {
        tr("Press again to stop it").to_string()
    } else if live {
        let doing = if t.status == "queued" { tr("Waiting its turn") } else if t.text.is_empty() { tr("At work") } else { &t.text };
        joined(&[&elapsed(utc(st), t.since), doing])
    } else {
        joined(&[&ago(st, t.finished), &t.text])
    };
    let glyph = match t.status.as_str() {
        "queued" => g::CLOCK,
        "running" => g::BOLT,
        "done" => g::CHECK,
        _ => g::CLOSE,
    };
    lines(ui, q, glyph, live, &t.title, &sub, if live { 40.0 } else { 8.0 }, false);
    if armed {
        ui.p.circle(q.x + 6.0 + 32.0, q.y + 12.0, 4.0, c.warn);
    }
}

fn watch(ui: &mut Ui, w: &Watch, r: Rect) {
    let (st, c) = (ui.st, ui.c);
    let q = r.inset(0.0, 1.5);
    ui.toggle(q, 10.0, 14.0, w.active, &w.title, Act::Mission(Press::Watch(w.id.clone(), if w.active { "pause" } else { "resume" })));
    let run = rect(q.right() - 10.0 - 42.0 - 8.0 - 32.0, q.y, 32.0, q.h).center(30.0, 30.0);
    ui.icon_button(run, g::REFRESH, tr("Check now"), Act::Mission(Press::Watch(w.id.clone(), "run"))).tip = Some(tr("Check now").into());
    if !ui.p.sees(q) {
        return;
    }
    let last = if w.last > 0 { ago(st, w.last) } else { String::new() };
    let sub = joined(&[if w.active { "" } else { tr("Paused") }, &w.when, &last]);
    lines(ui, rect(q.x, q.y, q.w, ROW - 3.0), g::CLOCK, w.active, &w.title, &sub, 100.0, !w.active);
    if !w.said.is_empty() {
        ui.text(&w.said, rect(q.x + 54.0, q.y + 46.0, q.w - 54.0 - 106.0, 17.0), 11.5, 400, c.faint);
    }
}

fn memory(ui: &mut Ui, i: &Memory, r: Rect) {
    let q = r.inset(0.0, 1.5);
    let act = |what| Act::Mission(Press::Keep(i.id.clone(), what));
    let pin = if i.pinned { (g::UNPIN, tr("Unpin"), act("pin")) } else { (g::PIN, tr("Keep"), act("pin")) };
    if i.forgotten {
        ends(ui, q, &[(g::REFRESH, tr("Remember again"), act("restore"))]);
    } else {
        ends(ui, q, &[(g::HIDE, tr("Forget"), act("forget")), pin]);
    }
    if ui.p.sees(q) {
        let more = i.preview.strip_prefix(i.title.as_str()).unwrap_or(&i.preview).trim_start_matches(['#', ' ']);
        lines(ui, q, if i.note { g::TEXT } else { g::CHAT }, i.pinned, &i.title, more, 76.0, i.forgotten);
    }
}

fn page(ui: &mut Ui, p: &Page, r: Rect) {
    let q = r.inset(0.0, 1.5);
    ui.spot(q, &p.title, 14.0, Act::Mission(Press::Page(Some(p.id.clone()))));
    if ui.p.sees(q) {
        lines(ui, q, glyph(&p.glyph), false, &p.title, if p.text.is_empty() { &p.empty } else { &p.text }, 40.0, false);
        ui.p.icon(g::RIGHT, rect(q.right() - 36.0, q.y, 24.0, q.h), 11.0, ui.c.faint);
    }
}

fn line(ui: &mut Ui, l: &Line, r: Rect) {
    let (st, c) = (ui.st, ui.c);
    let q = r.inset(0.0, 1.5);
    let act = |id: &str, sure| Act::Mission(Press::Line(l.id.clone(), id.to_string(), sure));
    let mut room = 8.0;
    if let Some(on) = l.on {
        ui.toggle(q, 10.0, 14.0, on, &l.title, act("", false));
        room = 62.0;
    } else if !l.options.is_empty() {
        let now = l.options.iter().find(|o| o.id == l.value).map_or("", |o| o.label.as_str());
        let w = (ui.p.measure(now, 13.0, 600) + 50.0).min(q.w * 0.5);
        let b = rect(q.right() - room - w, q.y, w, ROW - 3.0).center(w, 30.0);
        let s = ui.button(b, None, "", Kind::Normal, Act::Open(What::Menu(Menu::Choice(l.id.clone()))));
        s.label = format!("{}: {now}", l.title);
        ui.text(now, rect(b.x + 14.0, b.y, b.w - 40.0, b.h), 13.0, 600, c.text);
        ui.p.icon(g::DOWN, rect(b.right() - 28.0, b.y, 18.0, b.h), 9.0, c.dim);
        room += w + 6.0;
    } else {
        // From the right, the first one last, so that it is next to the words.
        for d in l.actions.iter().take(3).rev() {
            let armed = st.mission.armed.as_ref().is_some_and(|a| a.0 == l.id && a.1 == d.id);
            let label = if armed { tr("Sure?") } else { d.label.as_str() };
            let w = ui.p.measure(label, 13.0, 600).max(ui.p.measure(&d.label, 13.0, 600)) + 28.0;
            let b = rect(q.right() - room - w, q.y, w, ROW - 3.0).center(w, 30.0);
            let s = ui.button(b, None, label, if armed { Kind::Primary } else { Kind::Normal }, act(&d.id, d.sure));
            s.label = format!("{}: {label}", l.title);
            room += w + 6.0;
        }
        room += 6.0;
    }
    if !ui.p.sees(q) {
        return;
    }
    let when = if l.at > 0 { ago(st, l.at) } else { String::new() };
    lines(ui, rect(q.x, q.y, q.w, ROW - 3.0), glyph(&l.glyph), l.on == Some(true), &l.title, &joined(&[&when, &l.text]), room, false);
    if let Some(v) = l.meter {
        let bar = rect(q.x + 54.0, q.y + 51.0, q.w - 54.0 - 14.0, 4.0);
        ui.p.fill(bar, 2.0, c.track);
        if v > 0.0 {
            ui.p.fill(rect(bar.x, bar.y, (bar.w * v).max(4.0), 4.0), 2.0, if v >= 0.9 { c.warn } else { c.accent });
        }
    }
}

fn done(ui: &mut Ui, d: &Done, r: Rect) {
    let st = ui.st;
    let q = r.inset(0.0, 1.5);
    let when = ago(st, d.at);
    let files;
    let (glyph, title, sub, room) = match &d.what {
        Did::Files { names, count, undone, can_undo } => {
            if *can_undo {
                let w = ui.p.measure(tr("Undo"), 13.0, 600) + 28.0;
                ui.button(rect(q.right() - w - 8.0, q.y, w, q.h).center(w, 30.0), None, tr("Undo"), Kind::Normal, Act::Mission(Press::Undo(d.id.clone())));
            }
            files = names.join(", ");
            let state = if *undone { tr("Put back").to_string() } else { plural(*count as u64, "file changed", "files changed") };
            let named = if d.title.is_empty() { "" } else { files.as_str() };
            let room = if *can_undo { ui.p.measure(tr("Undo"), 13.0, 600) + 44.0 } else { 8.0 };
            (g::FILE, if d.title.is_empty() { files.as_str() } else { &d.title }, joined(&[&when, &state, named]), room)
        }
        Did::Job { status } => {
            ui.spot(q, &format!("{}: {}", d.title, tr("Show the answer")), 14.0, Act::Mission(Press::Show(d.id.clone(), true)));
            (if status == "done" { g::CHECK } else { g::CLOSE }, d.title.as_str(), joined(&[&when, &d.text]), 8.0)
        }
        Did::Said => (g::CHAT, d.title.as_str(), joined(&[&when, &d.text]), 8.0),
    };
    if ui.p.sees(q) {
        lines(ui, q, glyph, false, title, &sub, room, false);
    }
}
