//! The conversation with MARTIN: what was said, typed or out loud, and a line for what comes next.
use super::bar::{martin_mood, martin_name};
use crate::state::*;
use crate::ui::*;
use smooth_compose::orb::HALF;
use smooth_compose::{Prose, Shared};
use smooth_core::color::Color;
use smooth_core::i18n::tr;
use smooth_core::{rect, Rect};

const PAD: f32 = 18.0;
const HEAD: f32 = 2.0 * HALF;
const LINE: f32 = 44.0;
const GAP: f32 = 12.0;
/// Around the words in a bubble.
const IN: (f32, f32) = (13.0, 8.0);
/// Room at the right edge for the mark that shows where the scrolling has got to.
const EDGE: f32 = 10.0;

pub fn size(ctx: Ctx) -> (f32, f32) {
    (460.0f32.min(ctx.w - 24.0), 580.0f32.min(ctx.h - 24.0))
}

fn words(color: Color) -> Prose {
    Prose { lead: 1.08, ..Prose::new(13.5, 400, color) }
}

pub fn draw(ui: &mut Ui) {
    let (st, c) = (ui.st, ui.c);
    let mut a = ui.p.area().inset(PAD, PAD);
    let mut top = a.cut_top(HEAD);
    let orb = top.cut_left(HEAD);
    ui.out.orb = Some((orb.center_point(), martin_mood(st)));
    top.cut_left(8.0);
    let close = top.cut_right(32.0).center(32.0, 32.0);
    ui.icon_button(close, g::CLOSE, tr("Close"), Act::Close).tip = Some(tr("Close").into());
    top.cut_right(4.0);
    let mission = top.cut_right(32.0).center(32.0, 32.0);
    ui.icon_button(mission, g::TODO, tr("Mission control"), Act::Open(What::Mission)).tip = Some(tr("Mission control").into());
    let (busy, doing) = match &st.martin {
        None => (false, tr("MARTIN is not running")),
        Some(m) => (m.talking(), match m.state.as_str() {
            "listening" => tr("Listening"),
            "thinking" => tr("Thinking"),
            _ => "",
        }),
    };
    let name = martin_name(st);
    if doing.is_empty() {
        ui.text(name, top, 15.0, 600, c.text);
    } else {
        let two = top.center(top.w, 36.0);
        ui.text(name, rect(two.x, two.y, two.w, 20.0), 15.0, 600, c.text);
        ui.text(doing, rect(two.x, two.y + 20.0, two.w, 16.0), 11.5, 400, c.dim);
    }
    a.cut_top(10.0);

    let mut line = a.cut_bottom(LINE);
    a.cut_bottom(12.0);
    let empty = st.draft(Field::Chat).trim().is_empty();
    let (glyph, label, act, kind) = match (empty, busy) {
        (false, _) => (g::SEND, tr("Send"), Act::Submit(Field::Chat), Kind::Primary),
        (true, true) => (g::STOP, tr("Stop"), Act::MartinStop, Kind::Normal),
        (true, false) => (g::MIC, tr("Talk"), Act::MartinHear, Kind::Normal),
    };
    if st.martin.is_some() {
        let b = line.cut_right(LINE);
        line.cut_right(8.0);
        let s = ui.button(b, None, "", kind, act);
        (s.label, s.tip) = (label.into(), Some(label.into()));
        ui.p.icon(glyph, b, 15.0, if kind == Kind::Primary { c.on_accent } else { c.text });
    }
    ui.field(line, Field::Chat, &tr("Write to {}").replace("{}", name), None, 14.0);

    if st.talk.turns.is_empty() && live(st).is_none() {
        let sub = if st.martin.is_some() { tr("Ask anything, typed or out loud") } else { "" };
        return ui.empty(a, g::CHAT, tr("Nothing here yet"), sub);
    }
    let total = rows(ui.p.shared(), st, a.w).last().map_or(0.0, |r| r.at.bottom());
    // A short one stands at the bottom, right above the line it was typed in.
    a.cut_top((a.h - total).max(0.0));
    ui.out.body = Some((a, total));
    ui.out.tail = true;
}

/// What MARTIN hears just now.
fn live(st: &State) -> Option<&str> {
    st.martin.as_ref().filter(|m| m.state == "listening").map(|m| if m.heard.is_empty() { tr("Listening") } else { m.heard.as_str() })
}

#[derive(Clone, Copy, PartialEq)]
enum Who {
    /// The user, with what waits for its turn or is still being heard set back.
    Me { faint: bool },
    Martin,
    /// What it does instead of an answer so far.
    Doing,
}
struct Row<'a> {
    who: Who,
    text: &'a str,
    /// Bubbles with everything around the words.
    at: Rect,
}

fn rows<'a>(sh: &Shared, st: &'a State, w: f32) -> Vec<Row<'a>> {
    let w = w - EDGE;
    let mut all: Vec<Row<'a>> = vec![];
    let mut y = 0.0;
    let mut add = |who: Who, text: &'a str| {
        let look = words(Color::BLACK);
        // An answer belongs to its question, so it stands closer to it.
        y += match (all.last().map(|r| r.who), who) {
            (None, _) => 0.0,
            (Some(Who::Me { .. }), Who::Martin | Who::Doing) => GAP,
            // Further apart than the paragraphs of one answer.
            (Some(Who::Martin), Who::Martin) => 2.5 * GAP,
            _ => GAP + 6.0,
        };
        let at = if let Who::Me { .. } = who {
            let most = (w * 0.82).floor() - 2.0 * IN.0;
            let wide = sh.measure(text, 13.5, 400, Some(most)).0.ceil().min(most) + 1.0;
            rect(w - wide - 2.0 * IN.0, y, wide + 2.0 * IN.0, sh.prose(text, &look, &[], wide).ceil() + 2.0 * IN.1)
        } else {
            rect(0.0, y, w, sh.prose(text, &look, &[], w - 2.0 * IN.0).ceil() + 2.0)
        };
        y = at.bottom();
        all.push(Row { who, text, at });
    };
    for (n, t) in st.talk.turns.iter().enumerate() {
        if !t.asked.is_empty() {
            add(Who::Me { faint: t.waits }, &t.asked);
        }
        if !t.answer.is_empty() {
            add(Who::Martin, &t.answer);
        } else if st.talk.now == Some(n) {
            let doing = st.martin.as_ref().map_or("", |m| m.activity.as_str());
            add(Who::Doing, if doing.is_empty() { tr("Thinking") } else { doing });
        }
    }
    if let Some(t) = live(st) {
        add(Who::Me { faint: true }, t);
    }
    all
}

pub fn body(ui: &mut Ui) {
    let (st, c) = (ui.st, ui.c);
    let w = ui.p.area().w;
    for r in rows(ui.p.shared(), st, w) {
        let q = r.at;
        match r.who {
            Who::Me { faint } => {
                ui.p.fill(q, 16.0, if faint { c.track } else { c.accent });
                ui.p.prose(r.text, &words(if faint { c.dim } else { c.on_accent }), &[], (q.x + IN.0, q.y + IN.1, q.w - 2.0 * IN.0));
            }
            Who::Martin => {
                ui.p.prose(r.text, &words(c.text), &[], (q.x + IN.0, q.y, q.w - 2.0 * IN.0));
                ui.spot(rect(q.x, q.y - 5.0, q.w, q.h + 10.0), r.text, 12.0, Act::Copy(r.text.into())).tip = Some(tr("Copy").into());
            }
            Who::Doing => {
                ui.p.prose(r.text, &words(c.dim), &[], (q.x + IN.0, q.y, q.w - 2.0 * IN.0));
            }
        }
    }
}
