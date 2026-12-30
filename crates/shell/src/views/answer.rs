//! What MARTIN wants to show rather than say. Every block is one function that measures without a
//! painter and draws with one, so that what is measured is what is drawn.
use crate::state::*;
use crate::ui::*;
use smooth_compose::{Align, Bitmap, Look, Painter, Prose, Run, Shared};
use smooth_core::artifact::{Artifact, Block, Cell, Choice, Kind as Mark, Picture, Rich, Role as Para, Tone};
use smooth_core::color::{rgb, Color, Palette};
use smooth_core::i18n::tr;
use smooth_core::{rect, Rect};
use std::collections::HashMap;
use std::rc::Rc;

const PAD: f32 = 22.0;
const GAP: f32 = 18.0;
const NARROW: f32 = 480.0;
/// For things that stand next to each other.
const WIDE: f32 = 660.0;
/// The bubble under the pointer reaches this far around a row.
const ROW: f32 = 8.0;

/// What it shows, with everything that decides how that looks.
#[derive(Clone, Default)]
pub struct Scene {
    pub of: Artifact,
    pub choice: Option<usize>,
    pub pictures: HashMap<String, Rc<Bitmap>>,
    /// When it came up, in local seconds: a timer without an end counts from here.
    pub born: i64,
    pub now: i64,
    /// The blocks as they were before the last change, and how far it has come from there: 0 to 1.
    pub before: Vec<Block>,
    pub flow: f32,
}

impl Scene {
    /// The seconds a timer has left, and which part of its time that is.
    fn rest(&self, seconds: i64, until: Option<i64>) -> (i64, f32) {
        let end = until.unwrap_or(self.born + seconds);
        let whole = if seconds > 0 { seconds } else { end - self.born };
        let rest = (end - self.now).max(0);
        (rest, (rest as f32 / whole.max(1) as f32).clamp(0.0, 1.0))
    }
    /// Is there a clock in it that still runs?
    pub fn ticks(&self) -> bool {
        self.of.blocks.iter().any(|b| matches!(b, Block::Timer { seconds, until, .. } if self.rest(*seconds, *until).0 > 0))
    }
    /// The block that this one is taking over from, while it does.
    fn was(&self, i: usize) -> Option<&Block> {
        self.before.get(i).filter(|b| self.flow < 1.0 && **b != self.of.blocks[i])
    }
    /// Did something change that can be seen moving there?
    pub fn flows(&self) -> bool {
        self.of.blocks.iter().zip(&self.before).any(|(a, b)| a != b && matches!((a, b), (Block::Chart { .. }, Block::Chart { .. }) | (Block::Progress { .. }, Block::Progress { .. })))
    }
    fn wide(&self) -> bool {
        self.of.blocks.iter().any(|b| match b {
            Block::Options { items, .. } => items.len() > 1,
            Block::Table { columns, .. } => columns.len() > 3,
            Block::Gallery(_) | Block::Hero { .. } | Block::Chart { .. } => true,
            _ => false,
        })
    }
    /// How high a picture gets when it is this wide.
    fn tall(&self, file: &str, w: f32) -> f32 {
        self.pictures.get(file).map_or(w * 0.3, |b| w * b.h as f32 / b.w.max(1) as f32).min(360.0).round()
    }
}

/// Draws, or only measures when there is nothing to draw on. Remembers what can be clicked.
struct Pen<'a> {
    s: &'a Shared,
    c: Palette,
    p: Option<&'a Painter<'a>>,
    hits: Vec<(Rect, f32, String, Act)>,
    ring: Option<(Rect, f32)>,
}

fn say(size: f32, weight: u16, color: Color) -> Prose {
    Prose::new(size, weight, color)
}
fn one(look: Prose) -> Prose {
    Prose { lines: 1, ..look }
}

impl<'a> Pen<'a> {
    fn new(s: &'a Shared, c: Palette, p: Option<&'a Painter<'a>>) -> Pen<'a> {
        Pen { s, c, p, hits: vec![], ring: None }
    }
    /// How high something gets.
    fn size(&self, f: impl FnOnce(&mut Pen) -> f32) -> f32 {
        f(&mut Pen::new(self.s, self.c, None))
    }
    fn hit(&mut self, r: Rect, glow: f32, label: &str, act: Act) {
        self.hits.push((r, glow, label.into(), act));
    }
    fn fill(&self, r: Rect, radius: f32, c: Color) {
        if let Some(p) = self.p {
            p.fill(r, radius, c);
        }
    }
    fn icon(&self, glyph: char, r: Rect, size: f32, c: Color) {
        if let Some(p) = self.p {
            p.icon(glyph, r, size, c);
        }
    }
    fn card(&self, r: Rect) {
        self.fill(r, 16.0, self.c.card);
    }
    fn say(&self, t: &str, x: f32, y: f32, w: f32, look: Prose) -> f32 {
        match (t.is_empty(), self.p) {
            (true, _) => 0.0,
            (_, Some(p)) => p.prose(t, &look, &[], (x, y, w)),
            _ => self.s.prose(t, &look, &[], w),
        }
    }
    /// The next line of a column; what is empty takes no room.
    fn down(&self, y: &mut f32, gap: f32, t: &str, x: f32, w: f32, look: Prose) {
        let h = self.say(t, x, *y, w, look);
        if h > 0.0 {
            *y += h + gap;
        }
    }
    /// One line in the middle of `r`.
    fn mid(&self, t: &str, r: Rect, look: Prose) {
        let look = one(look);
        let h = self.s.prose(t, &look, &[], r.w);
        self.say(t, r.x, r.y + (r.h - h) / 2.0, r.w, look);
    }
    fn heading(&self, y: &mut f32, t: &str, w: f32) {
        self.down(y, 8.0, t, 0.0, w, say(12.5, 600, self.c.dim));
    }
    fn picture(&self, s: &Scene, file: &str, r: Rect, radius: f32) {
        let Some(p) = self.p.filter(|p| p.sees(r)) else { return };
        match s.pictures.get(file) {
            Some(b) => p.image(b, r, radius, 1.0),
            None => {
                p.fill(r, radius, self.c.well);
                p.icon(g::PICTURE, r, 18.0, self.c.faint);
            }
        }
        p.stroke(r, radius, 1.0, self.c.line);
    }
    fn rich(&mut self, rich: &Rich, (x, y, w): (f32, f32, f32), look: Prose) -> f32 {
        let c = self.c;
        let mut at = y;
        for (i, para) in rich.iter().enumerate() {
            let (dx, look) = match para.role {
                Para::Body => (0.0, look),
                Para::Item(deep) => (16.0 * (deep as f32 + 1.0), look),
                Para::Heading(n) => (0.0, Prose { size: if n == 1 { 15.0 } else { look.size }, weight: 600, color: c.text, ..look }),
            };
            if i > 0 {
                let listed = matches!((para.role, rich[i - 1].role), (Para::Item(_), Para::Item(_)));
                at += match para.role {
                    _ if listed => 4.0,
                    Para::Heading(_) => 14.0,
                    _ => 8.0,
                };
            }
            let runs: Vec<Run> = para.spans.iter().map(|s| (s.from, s.to, match s.kind {
                Mark::Strong => Look::Strong,
                Mark::Emphasis => Look::Italic,
                Mark::Code => Look::Code(c.text),
                Mark::Link(_) => Look::Link(c.accent),
            })).collect();
            if para.mark == "•" {
                if let Some(p) = self.p {
                    p.circle(x + dx - 11.0, at + 9.0, 2.2, c.accent);
                }
            } else {
                self.say(&para.mark, x + dx - 16.0, at, 20.0, Prose { color: c.dim, ..look });
            }
            for s in &para.spans {
                let Mark::Link(url) = &s.kind else { continue };
                for a in self.s.places(&para.text, &look, &runs, w - dx, (s.from, s.to)) {
                    self.hit(rect(x + dx + a.x, at + a.y, a.w.min(w - dx - a.x), a.h), 5.0, url, Act::Url(url.clone()));
                }
            }
            at += match self.p {
                Some(p) => p.prose(&para.text, &look, &runs, (x + dx, at, w - dx)),
                None => self.s.prose(&para.text, &look, &runs, w - dx),
            };
        }
        at - y
    }
    /// Text to be copied, as it is.
    fn code(&mut self, t: &str, r: Rect) -> f32 {
        let look = Prose { mono: true, split: true, lead: 1.1, ..say(12.0, 400, self.c.text) };
        let h = (self.s.prose(t, &look, &[], r.w - 58.0) + 20.0).max(38.0);
        let r = rect(r.x, r.y, r.w, h);
        self.fill(r, 12.0, self.c.well);
        self.say(t, r.x + 14.0, r.y + 10.0, r.w - 58.0, look);
        let b = rect(r.right() - 34.0, r.y + 4.0, 30.0, 30.0);
        self.icon(g::COPY, b, 14.0, self.c.dim);
        self.hit(b, 15.0, tr("Copy"), Act::Copy(t.into()));
        h
    }
}

/// How the columns of a table share its width.
fn columns(n: usize, w: f32) -> Vec<(f32, f32)> {
    let first = if n > 2 { w * 0.3 } else { w / n.max(1) as f32 };
    let rest = (w - first) / (n.max(2) - 1) as f32;
    (0..n).map(|i| if i == 0 { (0.0, first) } else { (first + (i - 1) as f32 * rest, rest) }).collect()
}
/// `1:02:09`
fn left(s: i64) -> String {
    if s >= 3600 { format!("{}:{:02}:{:02}", s / 3600, s / 60 % 60, s % 60) } else { format!("{}:{:02}", s / 60, s % 60) }
}
/// The site of an address, without `www.`
fn site(url: &str) -> &str {
    let r = url.split_once("://").map_or("", |u| u.1);
    let r = r.split(['/', '?', '#']).next().unwrap_or_default();
    r.strip_prefix("www.").unwrap_or(r)
}
/// The number on a chart, without a tail of zeros: `12,345.5`
fn figure(v: f32) -> String {
    let s = format!("{:.*}", if v != 0.0 && v.abs() < 0.1 { 4 } else { 2 }, v.abs());
    let s = s.trim_end_matches('0').trim_end_matches('.');
    let (whole, rest) = s.split_at(s.find('.').unwrap_or(s.len()));
    let mut out = String::from(if v < 0.0 && s != "0" { "-" } else { "" });
    for (i, d) in whole.chars().enumerate() {
        if i > 0 && (whole.len() - i) % 3 == 0 {
            out.push(',');
        }
        out.push(d);
    }
    out + rest
}
/// With its unit; money goes before the figure, everything else behind it and words with a space: `-$5`, `40%`, `12 km`
fn says(v: f32, unit: &str) -> String {
    dressed(figure(v), unit)
}
fn dressed(figure: String, unit: &str) -> String {
    match (figure.strip_prefix('-'), unit.trim()) {
        (Some(f), u @ ("$" | "€" | "£")) => format!("-{u}{f}"),
        (None, u @ ("$" | "€" | "£")) => format!("{u}{figure}"),
        (_, u) if u != "x" && u.starts_with(char::is_alphabetic) => format!("{figure} {u}"),
        (_, u) => figure + u,
    }
}
/// The colour of a line or bar. One wears the accent; several wear hues that stay apart for every eye, in this order.
fn colour(c: &Palette, i: usize, of: usize) -> Color {
    const DARK: [u32; 8] = [0x338ced, 0xe76624, 0x00a888, 0xd28e05, 0xe24d8b, 0x0aac23, 0x9887ef, 0xeb6263];
    const LIGHT: [u32; 8] = [0x257de0, 0xf47230, 0x00b894, 0xf2a600, 0xee7fac, 0x008a17, 0x6a4ce2, 0xec4647];
    if of < 2 { c.accent } else { (if c.dark { DARK } else { LIGHT }).get(i).map_or(c.faint, |h| rgb(*h)) }
}
fn joined(parts: &[&str]) -> String {
    parts.iter().filter(|t| !t.is_empty()).copied().collect::<Vec<_>>().join(" · ")
}

/// Title, what it is about and, while it is being made, how far that is.
fn head(s: &Scene, pen: &Pen, w: f32) -> f32 {
    let (a, c) = (&s.of, pen.c);
    let mut y = 0.0;
    pen.down(&mut y, 3.0, &a.title, 0.0, w - 40.0, Prose { lines: 2, ..say(19.0, 600, c.text) });
    pen.down(&mut y, 3.0, &a.subtitle, 0.0, w - 40.0, Prose { lines: 2, ..say(12.5, 400, c.dim) });
    if a.live {
        let doing = if a.status.is_empty() { tr("Thinking") } else { &a.status };
        pen.down(&mut y, 3.0, doing, 0.0, w - 40.0, one(say(12.5, 400, c.accent)));
    }
    (y - 3.0).max(26.0)
}

/// Where each block goes, and the height of them all.
fn places(s: &Scene, sh: &Shared, c: Palette, w: f32) -> (Vec<(usize, f32)>, f32) {
    let mut y = 0.0;
    let mut out = vec![];
    for i in 0..s.of.blocks.len() {
        let h = block(s, i, &mut Pen::new(sh, c, None), w);
        if h > 0.0 {
            y += if out.is_empty() { 0.0 } else { GAP };
            out.push((i, y));
            y += h;
        }
    }
    (out, y.ceil())
}

pub fn size(st: &State, sh: &Shared, ctx: Ctx) -> (f32, f32) {
    let Some(s) = &st.answer else { return (NARROW, 100.0) };
    let w = if s.wide() { WIDE } else { NARROW }.min(ctx.w - 24.0);
    let inner = w - 2.0 * PAD;
    let body = places(s, sh, st.pal, inner).1;
    let h = PAD + head(s, &Pen::new(sh, st.pal, None), inner) + if body > 0.0 { 16.0 + body } else { 0.0 } + PAD;
    (w, h.min((ctx.h * 0.74).max(300.0)).min(ctx.h - 24.0).round())
}

pub fn draw(ui: &mut Ui) {
    let Some(s) = &ui.st.answer else { return };
    let mut a = ui.p.area().inset(PAD, PAD);
    ui.icon_button(rect(a.right() - 26.0, a.y - 4.0, 30.0, 30.0), g::CLOSE, tr("Close"), Act::MartinPutAway);
    let (w, mut h) = (a.w, 0.0);
    ui.p.inner(a, |p| {
        let sh = p.shared();
        h = head(s, &Pen::new(sh, ui.c, Some(p)), w);
    });
    a.cut_top(h + 16.0);
    let all = places(s, ui.p.shared(), ui.c, w).1;
    if all > 0.0 {
        // The light under the pointer needs a little room at the sides, and the end of a list room to stop in.
        let area = rect(a.x - ROW, a.y, a.w + 2.0 * ROW, a.h + if all > a.h { PAD - 6.0 } else { 0.0 });
        ui.out.body = Some((area, all + if all > a.h { PAD - 6.0 } else { 0.0 }));
    }
}

pub fn body(ui: &mut Ui) {
    let (st, c) = (ui.st, ui.c);
    let Some(s) = &st.answer else { return };
    let w = ui.p.area().w - 2.0 * ROW;
    let sh = ui.p.shared();
    for (i, y) in places(s, sh, c, w).0 {
        let (mut hits, mut ring) = (vec![], None);
        ui.p.inner(rect(ROW, y, w, 1e5), |p| {
            let mut pen = Pen::new(sh, c, Some(p));
            block(s, i, &mut pen, w);
            (hits, ring) = (pen.hits, pen.ring);
        });
        for (r, glow, label, act) in hits {
            ui.spot(r.offset(ROW, y), &label, glow, act);
        }
        if let Some((r, q)) = ring {
            ui.out.ring = Some((r.offset(ROW, y), q));
        }
    }
}

/// Draw one block from the upper left corner on. Says how high it is.
fn block(s: &Scene, i: usize, pen: &mut Pen, w: f32) -> f32 {
    let c = pen.c;
    let (text, dim, small) = (say(13.0, 400, c.text), say(12.5, 400, c.dim), say(11.5, 400, c.faint));
    let strong = say(13.0, 600, c.text);
    let mut y = 0.0;
    match &s.of.blocks[i] {
        Block::Text(t) => pen.rich(t, (0.0, 0.0, w), Prose { lead: 1.08, ..text }),
        Block::Image(p) => {
            let h = s.tall(&p.file, w);
            pen.picture(s, &p.file, rect(0.0, 0.0, w, h), 12.0);
            y = h + 6.0;
            pen.down(&mut y, 6.0, &p.caption, 0.0, w, say(12.0, 400, c.dim));
            y - 6.0
        }
        Block::Gallery(all) => gallery(s, pen, all, w),
        Block::Chart { title, line, unit, series, .. } => {
            pen.heading(&mut y, title, w);
            let chart = Chart::new(&s.of.blocks[i], pen.s, w - 32.0);
            // Where not every point has its figure, the latest one of each line stands above.
            let latest = |v: &[f32]| if *line && !chart.figures { v.last().map(|v| says(*v, unit)) } else { None }.unwrap_or_default();
            let top = match series.as_slice() {
                [] => 0.0,
                [(_, v)] if latest(v).is_empty() => 0.0,
                [_] => 30.0,
                _ => 24.0,
            };
            let r = rect(0.0, y, w, 206.0 + top);
            pen.card(r);
            let mut a = r.inset(16.0, 12.0);
            let mut row = a.cut_top(top);
            if let [(_, v)] = series.as_slice() {
                pen.mid(&latest(v), row, say(19.0, 600, c.text));
            } else {
                for (i, (name, v)) in series.iter().enumerate() {
                    pen.fill(row.cut_left(8.0).center(8.0, 8.0), 4.0, colour(&c, i, series.len()));
                    row.cut_left(6.0);
                    for (t, look) in [(name, say(12.0, 400, c.dim)), (&latest(v), say(12.0, 600, c.text))] {
                        if !t.is_empty() {
                            pen.mid(t, row.cut_left((pen.s.wide(t, &look) + 2.0).min(row.w)), look);
                            row.cut_left(5.0);
                        }
                    }
                    row.cut_left(10.0);
                }
            }
            if let Some(p) = pen.p {
                chart.draw(p, &c, a, s.was(i), s.flow);
            }
            r.bottom()
        }
        Block::Table { columns: names, rows, best } => {
            let n = names.len().max(rows.iter().map(|r| r.len()).max().unwrap_or(0));
            if n == 0 {
                return 0.0;
            }
            let cols = columns(n, w - 12.0);
            let look = |i: usize| Prose { align: if i == 0 { Align::Left } else { Align::Center }, weight: if i == 0 { 600 } else { 400 }, ..text };
            let cell = |i: usize| (cols[i].0 + 6.0 + if i == 0 { 10.0 } else { 6.0 }, cols[i].1 - if i == 0 { 16.0 } else { 12.0 });
            let top = |i: usize| Prose { weight: 600, color: if Some(i) == *best { c.accent } else { c.dim }, size: 12.0, ..look(i) };
            let first = names.iter().enumerate().map(|(i, t)| pen.s.prose(t, &top(i), &[], cell(i).1)).fold(0.0, f32::max);
            let first = if first > 0.0 { first + 18.0 } else { 0.0 };
            let highs: Vec<f32> = rows.iter().map(|r| r.iter().enumerate().map(|(i, v)| if let Cell::Text(t) = v { pen.s.prose(t, &look(i), &[], cell(i).1) } else { 16.0 }).fold(16.0, f32::max) + 16.0).collect();
            let all = first + highs.iter().sum::<f32>() + 8.0;
            pen.card(rect(0.0, 0.0, w, all));
            if let Some(b) = best.filter(|b| *b < n) {
                pen.fill(rect(cols[b].0 + 6.0, 5.0, cols[b].1, all - 10.0), 11.0, c.accent.alpha(0.12));
            }
            for (i, t) in names.iter().enumerate() {
                let h = pen.s.prose(t, &top(i), &[], cell(i).1);
                pen.say(t, cell(i).0, 4.0 + (first - h) / 2.0, cell(i).1, top(i));
            }
            y = 4.0 + first;
            for (row, h) in rows.iter().zip(&highs) {
                if y > 4.0 {
                    pen.fill(rect(16.0, y, w - 32.0, 1.0), 0.0, c.line);
                }
                for (i, v) in row.iter().enumerate() {
                    let r = rect(cell(i).0, y, cell(i).1, *h);
                    let sign = if i == 0 { rect(r.x, r.y, 16.0, r.h) } else { r };
                    match v {
                        Cell::Yes => pen.icon(g::CHECK, sign, 13.0, c.good),
                        Cell::No => pen.icon(g::CLOSE, sign, 10.0, c.faint),
                        Cell::Text(t) => {
                            let th = pen.s.prose(t, &look(i), &[], r.w);
                            pen.say(t, r.x, y + (h - th) / 2.0, r.w, look(i));
                        }
                    }
                }
                y += h;
            }
            all
        }
        Block::Options { prompt, items } => {
            pen.heading(&mut y, prompt, w);
            let n = match items.len() {
                0 => return (y - 8.0).max(0.0),
                1..=3 if w >= 520.0 => items.len(),
                1 => 1,
                _ => 2,
            };
            let cw = (w - 10.0 * (n - 1) as f32) / n as f32;
            let shown = items.iter().any(|i| !i.image.is_empty());
            let high = items.iter().map(|o| pen.size(|q| option(s, q, 0, o, rect(0.0, 0.0, cw, 0.0), shown))).fold(0.0, f32::max);
            for (i, o) in items.iter().enumerate() {
                option(s, pen, i, o, rect((i % n) as f32 * (cw + 10.0), y + (i / n) as f32 * (high + 10.0), cw, high), shown);
            }
            y + items.len().div_ceil(n) as f32 * (high + 10.0) - 10.0
        }
        Block::Sources(all) => {
            if all.is_empty() {
                return 0.0;
            }
            pen.heading(&mut y, tr("Sources"), w);
            y -= 3.0;
            for (title, url) in all {
                let dom = site(url);
                let r = rect(-ROW, y, w + 2.0 * ROW, 30.0);
                let mut a = r.inset(ROW, 0.0);
                pen.icon(g::GLOBE, a.cut_left(16.0), 13.0, c.dim);
                a.cut_left(9.0);
                if !title.is_empty() && !dom.is_empty() {
                    let dw = (pen.s.wide(dom, &small) + 2.0).min(a.w * 0.4);
                    pen.mid(dom, a.cut_right(dw), Prose { align: Align::Right, ..small });
                    a.cut_right(12.0);
                }
                pen.mid(if title.is_empty() { dom } else { title }, a, text);
                if !url.is_empty() {
                    pen.hit(r, 10.0, if title.is_empty() { dom } else { title }, Act::Url(url.clone()));
                }
                y += 30.0;
            }
            y
        }
        Block::Stats(all) => {
            if all.is_empty() {
                return 0.0;
            }
            let n = all.len().min(if w < 520.0 { 3 } else { 4 });
            let cw = (w - 10.0 * (n - 1) as f32) / n as f32;
            for (i, t) in all.iter().enumerate() {
                let r = rect((i % n) as f32 * (cw + 10.0), (i / n) as f32 * 76.0, cw, 66.0);
                pen.card(r);
                let mut a = r.inset(14.0, 11.0);
                // Whether less is better, only MARTIN knows, so a change has no colour.
                let look = say(12.0, 600, c.dim);
                let mut size = 19.0;
                while size > 13.0 && pen.s.wide(&t.value, &say(size, 600, c.text)) > a.w {
                    size -= 1.0;
                }
                let vw = pen.s.wide(&t.value, &say(size, 600, c.text)) + 2.0;
                let mut top = a.cut_top(26.0);
                pen.mid(&t.value, top.cut_left(vw.min(top.w)), say(size, 600, c.text));
                if !t.delta.is_empty() && pen.s.wide(&t.delta, &look) + 6.0 <= top.w {
                    top.cut_left(6.0);
                    pen.mid(&t.delta, top.offset(0.0, 2.0), look);
                    pen.mid(&t.label, a, say(12.0, 400, c.dim));
                } else {
                    pen.mid(&joined(&[&t.label, &t.delta]), a, say(12.0, 400, c.dim));
                }
            }
            all.len().div_ceil(n) as f32 * 76.0 - 10.0
        }
        Block::Callout { tone, title, text: t } => {
            let (glyph, col) = match tone {
                Tone::Info => (g::INFO, c.accent),
                Tone::Warn => ('\u{E7BA}', c.warn),
                Tone::Good => (g::CHECK, c.good),
            };
            let inside = |pen: &mut Pen| {
                let mut y = 13.0;
                pen.down(&mut y, 2.0, title, 44.0, w - 60.0, strong);
                y + pen.rich(t, (44.0, y, w - 60.0), if title.is_empty() { text } else { dim }) + 13.0
            };
            let h = pen.size(inside);
            pen.card(rect(0.0, 0.0, w, h));
            pen.icon(glyph, rect(14.0, 13.0, 18.0, 17.0), 15.0, col);
            inside(pen)
        }
        Block::Steps { title, items } => {
            pen.heading(&mut y, title, w);
            for (i, t) in items.iter().enumerate() {
                let top = y;
                let (x, tw) = (36.0, w - 36.0);
                let dot = rect(0.0, top, 24.0, 24.0);
                pen.fill(dot, 12.0, c.track);
                pen.mid(&(i + 1).to_string(), dot, Prose { align: Align::Center, ..say(12.0, 600, c.text) });
                y += 3.0;
                pen.down(&mut y, 3.0, &t.title, x, tw, strong);
                if !t.text.is_empty() {
                    y += pen.rich(&t.text, (x, y, tw), dim) + 3.0;
                }
                if !t.command.is_empty() {
                    y += 4.0;
                    y += pen.code(&t.command, rect(x, y, tw, 0.0)) + 3.0;
                }
                if !t.image.is_empty() {
                    let h = s.tall(&t.image, tw);
                    pen.picture(s, &t.image, rect(x, y + 4.0, tw, h), 12.0);
                    y += h + 7.0;
                }
                y = (y - 3.0).max(top + 24.0) + 12.0;
            }
            (y - 12.0).max(0.0)
        }
        Block::Checklist { title, items } => {
            pen.heading(&mut y, title, w);
            for t in items {
                let nw = if t.note.is_empty() { 0.0 } else { pen.s.wide(&t.note, &small).min(w * 0.4) + 12.0 };
                let look = Prose { color: if t.done { c.faint } else { c.text }, ..text };
                let h = pen.s.prose(&t.text, &look, &[], w - 30.0 - nw);
                let r = rect(0.0, y, w, (h + 10.0).max(30.0));
                let tick = rect(1.0, r.cy() - 9.0, 18.0, 18.0);
                if t.done {
                    pen.fill(tick, 6.0, c.accent);
                    pen.icon(g::CHECK, tick, 11.0, c.on_accent);
                } else if let Some(p) = pen.p {
                    p.stroke(tick, 6.0, 1.6, c.faint);
                }
                pen.say(&t.text, 30.0, r.cy() - h / 2.0, w - 30.0 - nw, look);
                pen.mid(&t.note, rect(w - nw, r.y, nw, r.h), Prose { align: Align::Right, ..small });
                y += r.h;
            }
            y
        }
        Block::List { title, items } => {
            pen.heading(&mut y, title, w);
            y -= if y > 0.0 { 4.0 } else { 0.0 };
            for e in items {
                let x = if e.image.is_empty() { 0.0 } else { 76.0 };
                let tags = e.tags.join(" · ");
                let hot = ["urgent", "important", "reply", "action", "breaking"].iter().any(|k| tags.to_lowercase().contains(k));
                let inside = |pen: &mut Pen, top: f32| {
                    let mut y = top;
                    pen.down(&mut y, 1.0, &e.title, x, w - x, Prose { lines: 2, ..strong });
                    pen.down(&mut y, 2.0, &e.text, x, w - x, Prose { lines: 3, ..dim });
                    if !(e.meta.is_empty() && tags.is_empty()) {
                        let look = one(Prose { color: c.warn, ..small });
                        let tw = if hot { pen.s.wide(&tags, &look).min(w - x) + 8.0 } else { 0.0 };
                        let h = pen.say(if hot { &tags } else { "" }, x, y, tw, look);
                        let rest = if hot { e.meta.clone() } else { joined(&[&tags, &e.meta]) };
                        y += h.max(pen.say(&rest, x + tw, y, (w - x - tw).max(1.0), one(small))) + 1.0;
                    }
                    y - 1.0 - top
                };
                let h = pen.size(|q| inside(q, 0.0));
                let r = rect(-ROW, y, w + 2.0 * ROW, (h + 14.0).max(if e.image.is_empty() { 30.0 } else { 56.0 }));
                if !e.image.is_empty() {
                    pen.picture(s, &e.image, rect(0.0, r.cy() - 21.0, 64.0, 42.0), 9.0);
                }
                inside(pen, r.cy() - h / 2.0);
                if !e.url.is_empty() {
                    pen.hit(r, 12.0, &e.title, Act::Url(e.url.clone()));
                }
                y += r.h + 2.0;
            }
            (y - 2.0).max(0.0)
        }
        Block::Timeline { title, items } => {
            pen.heading(&mut y, title, w);
            let tw = items.iter().map(|m| pen.s.wide(&m.time, &say(12.5, 600, c.dim))).fold(0.0, f32::max).min(w * 0.3) + 2.0;
            let x = tw + 34.0;
            for (i, m) in items.iter().enumerate() {
                let top = y;
                let col = if m.now { c.accent } else { c.dim };
                let time = pen.say(&m.time, 0.0, top, tw, Prose { align: Align::Right, ..say(12.5, if m.now { 600 } else { 400 }, col) });
                pen.down(&mut y, 1.0, &m.title, x, w - x, strong);
                pen.down(&mut y, 1.0, &m.text, x, w - x, dim);
                y = y.max(top + time);
                if i + 1 < items.len() {
                    y += 14.0;
                    pen.fill(rect(tw + 16.25, top + 17.0, 1.5, (y - top - 17.0).max(0.0)), 0.75, c.track);
                }
                if let Some(p) = pen.p {
                    p.circle(tw + 17.0, top + 9.0, 4.0, if m.now { c.accent } else { c.faint });
                }
            }
            y
        }
        Block::Code { lang, code } => {
            pen.heading(&mut y, lang, w);
            y + pen.code(code, rect(0.0, y, w, 0.0))
        }
        Block::Quote { text: t, by } => {
            if t.is_empty() {
                return 0.0;
            }
            pen.down(&mut y, 4.0, &format!("“{}”", t.trim_matches(['"', '“', '”'])), 0.0, w, Prose { lead: 1.1, ..say(15.0, 400, c.text) });
            pen.down(&mut y, 4.0, by, 0.0, w, dim);
            y - 4.0
        }
        Block::Facts { title, items } => {
            if items.is_empty() {
                return 0.0;
            }
            pen.heading(&mut y, title, w);
            let (lw, vw) = ((w - 32.0) * 0.36, (w - 32.0) * 0.6);
            let highs: Vec<f32> = items.iter().map(|(k, v)| pen.s.prose(k, &text, &[], lw).max(pen.s.prose(v, &strong, &[], vw)) + 13.0).collect();
            let r = rect(0.0, y, w, highs.iter().sum::<f32>() + 8.0);
            pen.card(r);
            y += 4.0;
            for ((k, v), h) in items.iter().zip(&highs) {
                pen.say(k, 16.0, y + 6.5, lw, Prose { color: c.dim, ..text });
                pen.say(v, w - 16.0 - vw, y + 6.5, vw, strong);
                y += h;
            }
            r.bottom()
        }
        Block::Hero { file, title, caption } => {
            let h = (w * 0.42).round();
            pen.picture(s, file, rect(0.0, 0.0, w, h), 16.0);
            y = h + 10.0;
            pen.down(&mut y, 2.0, title, 0.0, w, Prose { lines: 2, ..say(15.0, 600, c.text) });
            pen.down(&mut y, 2.0, caption, 0.0, w, Prose { lines: 3, ..dim });
            if y > h + 10.0 { y - 2.0 } else { h }
        }
        Block::Progress { title, items } => {
            pen.heading(&mut y, title, w);
            let was = match s.was(i) {
                Some(Block::Progress { items, .. }) => items.as_slice(),
                _ => &[],
            };
            for b in items {
                let part = was.iter().find(|o| o.label == b.label).map_or(b.part, |o| o.part + (b.part - o.part) * s.flow);
                let sw = (pen.s.wide(&b.says, &dim) + 2.0).min(w * 0.5);
                pen.mid(&b.label, rect(0.0, y, w - sw - 10.0, 18.0), text);
                pen.mid(&b.says, rect(w - sw, y, sw, 18.0), Prose { align: Align::Right, ..dim });
                pen.fill(rect(0.0, y + 23.0, w, 6.0), 3.0, c.track);
                if part > 0.0 {
                    pen.fill(rect(0.0, y + 23.0, (w * part).max(6.0), 6.0), 3.0, if part >= 1.0 { c.good } else { c.accent });
                }
                y += 41.0;
            }
            (y - 12.0).max(0.0)
        }
        Block::Timer { seconds, until, label } => {
            let (rest, part) = s.rest(*seconds, *until);
            let r = rect(0.0, 0.0, w, 52.0);
            pen.card(r);
            let mut a = r.inset(10.0, 9.0);
            let ring = a.cut_left(34.0);
            if rest == 0 {
                pen.icon(g::CHECK, ring, 17.0, c.good);
            } else if let Some(p) = pen.p {
                p.ring(ring.cx(), ring.cy(), 13.0, 3.2, part, c.accent, c.track);
            }
            a.cut_left(10.0);
            let t = if rest == 0 { tr("Time is up").to_string() } else { left(rest) };
            let look = say(if rest == 0 { 13.0 } else { 20.0 }, 600, c.text);
            pen.mid(&t, a.cut_left((pen.s.wide(&t, &look) + 16.0).max(if rest == 0 { 0.0 } else { 86.0 })), look);
            pen.mid(label, a, dim);
            r.h
        }
        Block::Media { image, title, text: t, meta, duration, url } => {
            let x = 148.0;
            let inside = |pen: &mut Pen, top: f32| {
                let mut y = top;
                pen.down(&mut y, 2.0, title, x, w - x - 14.0, Prose { lines: 2, ..strong });
                pen.down(&mut y, 3.0, t, x, w - x - 14.0, Prose { lines: 2, ..dim });
                pen.down(&mut y, 0.0, &joined(&[duration, meta]), x, w - x - 14.0, one(small));
                y - top
            };
            let h = pen.size(|q| inside(q, 0.0));
            let r = rect(0.0, 0.0, w, (h + 20.0).max(88.0));
            pen.card(r);
            let pic = rect(10.0, r.cy() - 34.0, 124.0, 68.0);
            pen.picture(s, image, pic, 10.0);
            if !url.is_empty() {
                let b = pic.center(32.0, 32.0);
                pen.fill(b, 16.0, Color::BLACK.alpha(0.55));
                pen.icon(g::PLAY, b, 13.0, Color::WHITE);
                pen.hit(r, 16.0, title, Act::Url(url.clone()));
            }
            inside(pen, r.cy() - h / 2.0);
            r.h
        }
        Block::Profile { image, name, role, facts } => {
            let inside = |pen: &mut Pen, top: f32| {
                let mut y = top;
                pen.down(&mut y, 1.0, name, 80.0, w - 80.0, say(15.0, 600, c.text));
                pen.down(&mut y, 3.0, role, 80.0, w - 80.0, dim);
                pen.down(&mut y, 0.0, &facts.join(" · "), 80.0, w - 80.0, dim);
                y - top
            };
            let h = pen.size(|q| inside(q, 0.0));
            let all = h.max(64.0);
            let r = rect(0.0, (all - 64.0) / 2.0, 64.0, 64.0);
            match s.pictures.contains_key(image) {
                true => pen.picture(s, image, r, 32.0),
                false => {
                    pen.fill(r, 32.0, c.track);
                    pen.icon(g::PERSON, r, 26.0, c.dim);
                }
            }
            inside(pen, (all - h) / 2.0);
            all
        }
    }
}

fn gallery(s: &Scene, pen: &Pen, all: &[Picture], w: f32) -> f32 {
    let n = all.len().clamp(1, 3);
    let cw = (w - 10.0 * (n - 1) as f32) / n as f32;
    let ch = (cw * 0.7).round();
    let mut y = 0.0;
    for row in all.chunks(n) {
        y += if y > 0.0 { 10.0 } else { 0.0 };
        let mut low = 0.0f32;
        for (i, p) in row.iter().enumerate() {
            let x = i as f32 * (cw + 10.0);
            pen.picture(s, &p.file, rect(x, y, cw, ch), 12.0);
            let h = pen.say(&p.caption, x, y + ch + 5.0, cw, Prose { lines: 2, ..say(12.0, 400, pen.c.dim) });
            low = low.max(if h > 0.0 { h + 5.0 } else { 0.0 });
        }
        y += ch + low;
    }
    y
}

/// A card with something to choose; says how high its contents are.
fn option(s: &Scene, pen: &mut Pen, i: usize, o: &Choice, r: Rect, shown: bool) -> f32 {
    let c = pen.c;
    let picked = s.choice == Some(i);
    pen.card(r);
    pen.hit(r, 16.0, &joined(&[&o.title, &o.price]), Act::MartinChoose(i));
    if picked {
        pen.ring = Some((r, 16.0));
    }
    let (x, w) = (r.x + 12.0, r.w - 24.0);
    let mut y = r.y + 12.0;
    if shown {
        let pic = rect(x, y, w, (w * 0.62).round());
        match (pen.p, s.pictures.get(&o.image)) {
            // Things to buy come on white; on white, that background vanishes.
            (Some(p), Some(b)) => {
                p.fill(pic, 10.0, rgb(0xffffff));
                p.image_fit(b, pic.inset(8.0, 8.0), 1.0);
            }
            _ => pen.picture(s, "", pic, 10.0),
        }
        y += pic.h + 10.0;
    }
    // Its number is what the user says or presses.
    let badge = rect(r.right() - 32.0, y - 1.0, 20.0, 20.0);
    pen.fill(badge, 10.0, if picked { c.accent } else { c.track });
    if picked {
        pen.icon(g::CHECK, badge, 11.0, c.on_accent);
    } else {
        pen.mid(&(i + 1).to_string(), badge, Prose { align: Align::Center, ..say(11.5, 600, c.dim) });
    }
    pen.down(&mut y, 3.0, &o.title, x, w - 26.0, Prose { lines: 3, ..say(13.0, 600, c.text) });
    y = y.max(badge.bottom() + 2.0);
    pen.down(&mut y, 3.0, &o.meta, x, w, say(12.0, 400, c.dim));
    if !o.price.is_empty() {
        y += 3.0;
        let look = one(say(17.0, 600, c.text));
        let pw = pen.s.wide(&o.price, &look).min(w);
        let h = pen.say(&o.price, x, y, pw + 2.0, look);
        let mut rest = rect(x + pw + 8.0, y + 2.0, (w - pw - 8.0).max(1.0), h);
        let old = Prose { strike: true, ..say(12.0, 400, c.faint) };
        if !o.was.is_empty() {
            let ow = pen.s.wide(&o.was, &old) + 2.0;
            if ow <= rest.w {
                pen.mid(&o.was, rest.cut_left(ow), old);
                rest.cut_left(6.0);
            }
        }
        let (off, look) = (format!("−{}%", o.off), say(12.0, 600, c.good));
        if o.off > 0 && pen.s.wide(&off, &look) <= rest.w {
            pen.mid(&off, rest, look);
        }
        y += h + 3.0;
    }
    if let Some(rate) = o.rating {
        pen.icon('\u{E735}', rect(x, y, 12.0, 17.0), 11.0, c.warn);
        let t = joined(&[&format!("{rate:.1}"), &o.reviews]);
        pen.down(&mut y, 3.0, &t, x + 17.0, w - 17.0, one(say(12.0, 400, c.dim)));
    }
    if !o.detail.is_empty() {
        y += 4.0;
        y += pen.rich(&o.detail, (x, y, w), say(12.0, 400, c.dim)) + 3.0;
    }
    y - 3.0 + 12.0 - r.y
}

/// From where to where a chart goes, and how far its lines are apart.
#[derive(Clone, Copy, Debug, PartialEq)]
struct Scale {
    low: f32,
    high: f32,
    step: f32,
}
impl Scale {
    fn new(line: bool, series: &[(String, Vec<f32>)], min: Option<f32>, max: Option<f32>) -> Scale {
        let all = || series.iter().flat_map(|s| s.1.iter().copied());
        let (mut low, mut high) = (all().fold(f32::INFINITY, f32::min), all().fold(f32::NEG_INFINITY, f32::max));
        if low > high {
            (low, high) = (0.0, 0.0);
        }
        // Bars stand on zero. A line that hardly moves far away from it would be flat.
        if !line || low <= 0.0 || high - low > high * 0.35 {
            (low, high) = (low.min(0.0), high.max(0.0));
        }
        let end = max.filter(|m| *m >= high);
        (low, high) = (min.map_or(low, |m| m.min(low)), end.unwrap_or(high));
        if high <= low {
            high = low + (low.abs() * 0.1).max(1.0);
        }
        let raw = (high - low) / 3.0;
        let ten = 10f32.powf(raw.log10().floor());
        let step = [1.0, 2.0, 2.5, 5.0].iter().map(|n| n * ten).find(|n| *n >= raw * 0.999).unwrap_or(ten * 10.0);
        Scale { low: (low / step + 1e-3).floor() * step, high: end.unwrap_or((high / step - 1e-3).ceil() * step), step }
    }
    fn part(&self, v: f32) -> f32 {
        (v - self.low) / (self.high - self.low).max(1e-9)
    }
    fn toward(&self, o: &Scale, t: f32) -> Scale {
        Scale { low: self.low + (o.low - self.low) * t, high: self.high + (o.high - self.high) * t, step: o.step }
    }
    /// What is written at the side: `0`, `50%`, `12.5K`
    fn marks(&self, unit: &str) -> Vec<(f32, String)> {
        let (by, end) = match self.high.abs().max(self.low.abs()) {
            m if m >= 1e9 => (1e9, "B"),
            m if m >= 1e6 => (1e6, "M"),
            m if m >= 1e4 => (1e3, "K"),
            _ => (1.0, ""),
        };
        // A long unit stands with the latest figure already.
        let unit = if unit.trim().chars().count() > 2 { "" } else { unit };
        let n = ((self.high - self.low) / self.step + 1e-3).floor().clamp(1.0, 8.0) as usize;
        (0..=n).map(|i| self.low + i as f32 * self.step).map(|v| (v, if v == 0.0 { "0".into() } else { dressed(figure(v / by) + end, unit) })).collect()
    }
}

struct Chart<'a> {
    line: bool,
    unit: &'a str,
    labels: &'a [String],
    series: &'a [(String, Vec<f32>)],
    slots: Option<usize>,
    n: usize,
    scale: Scale,
    /// Every point has room for its figure; without them there is a scale at the side.
    figures: bool,
    side: f32,
}
impl<'a> Chart<'a> {
    fn new(b: &'a Block, s: &Shared, w: f32) -> Chart<'a> {
        let Block::Chart { line, unit, labels, series, min, max, slots, .. } = b else { unreachable!("only for charts") };
        let n = labels.len().max(series.iter().map(|s| s.1.len()).max().unwrap_or(0));
        let scale = Scale::new(*line, series, *min, *max);
        let mut c = Chart { line: *line && (n > 1 || slots.is_some()), unit, labels, series, slots: *slots, n, scale, figures: true, side: 0.0 };
        let widest = |t: &mut dyn Iterator<Item = String>, weight: u16| t.map(|t| s.measure(&t, 11.5, weight, None).0).fold(0.0, f32::max);
        let room = if c.line { c.gap(w) } else { c.bar(w) + 3.0 + if series.len() == 1 { c.slot(w) * 0.38 } else { 0.0 } };
        c.figures = slots.is_none() && !(c.line && (series.len() > 1 || n > 8)) && widest(&mut series.iter().flat_map(|s| &s.1).map(|v| says(*v, unit)), 600) + 4.0 <= room;
        if !c.figures {
            c.side = widest(&mut scale.marks(unit).into_iter().map(|m| m.1), 400).ceil() + 10.0;
        }
        c
    }
    fn slot(&self, w: f32) -> f32 {
        w / self.n.max(1) as f32
    }
    /// How wide one bar is.
    fn bar(&self, w: f32) -> f32 {
        let bars = self.series.len().max(1) as f32;
        ((self.slot(w) * 0.62 - 3.0 * (bars - 1.0)) / bars).clamp(2.0, 46.0)
    }
    /// What the first and the last point of a line stay away from the ends.
    fn inset(&self, w: f32) -> f32 {
        if self.slots.is_some() { 4.0 } else { (self.slot(w) / 2.0).min(if self.figures { 40.0 } else { 12.0 }) }
    }
    fn gap(&self, w: f32) -> f32 {
        (w - 2.0 * self.inset(w)) / (self.slots.unwrap_or(self.n).max(2) - 1) as f32
    }
    /// How far a point is from the left.
    fn across(&self, i: usize, w: f32) -> f32 {
        match (self.line, self.slots) {
            (true, Some(_)) => w - self.inset(w) - (self.n - 1 - i) as f32 * self.gap(w),
            (true, None) => self.inset(w) + i as f32 * self.gap(w),
            _ => self.slot(w) * (i as f32 + 0.5),
        }
    }
    /// The points of a line: how far from the left and up they are, part of the way from what they were.
    fn points(&self, k: usize, w: f32, was: Option<&Chart>, scale: &Scale, t: f32) -> Vec<(f32, f32)> {
        let v = &self.series[k].1;
        let here = |i: usize| (self.across(i, w), v[i]);
        let old = was.filter(|o| t < 1.0 && o.line && o.n > 0 && o.series.len() == self.series.len() && o.slots == self.slots);
        let mix = |a: f32, b: f32| a + (b - a) * t;
        let all: Vec<(f32, f32)> = match old.map(|o| (o, &o.series[k].1)) {
            // A reading came in at the right and the others make room; what leaves at the left is cut off there.
            Some((o, u)) if self.slots.is_some() && self.n > 1 && v.len() == self.n && u.len() == o.n && o.labels.last() == self.labels.get(self.n - 2) => {
                let left = self.inset(w);
                let mut out: Vec<(f32, f32)> = (0..self.n - 1).map(|i| (here(i).0 + (1.0 - t) * self.gap(w), v[i])).collect();
                if o.n == self.n {
                    out.insert(0, (left, mix(u[0], v[0])));
                }
                out.push((w - left, mix(u[o.n - 1], v[self.n - 1])));
                out
            }
            Some((o, u)) if !u.is_empty() && self.labels.starts_with(&o.labels[..o.labels.len().min(self.labels.len())]) => (0..v.len()).map(|i| {
                let from = i.min(u.len() - 1);
                (mix(o.across(from, w), here(i).0), mix(u[from], v[i]))
            }).collect(),
            _ => (0..v.len()).map(here).collect(),
        };
        all.into_iter().map(|(x, v)| (x, scale.part(v))).collect()
    }
    fn draw(&self, p: &Painter, c: &Palette, r: Rect, was: Option<&Block>, t: f32) {
        if self.n == 0 {
            return;
        }
        let was = was.filter(|b| matches!(b, Block::Chart { .. })).map(|b| Chart::new(b, p.shared(), r.w));
        let scale = was.as_ref().map_or(self.scale, |o| o.scale.toward(&self.scale, t));
        // Room for the figures above and the scale at the side, for the labels below.
        let above = if self.figures { 18.0 } else { 8.0 };
        let a = rect(r.x + self.side, r.y + above, r.w - self.side, r.h - above - 22.0);
        let up = |part: f32| a.bottom() - part * a.h;
        let (small, bold) = (Ui::style(11.0, 400, c.dim, Align::Center), Ui::style(11.5, 600, c.text, Align::Center));
        for (v, says) in self.scale.marks(self.unit) {
            let y = up(scale.part(v)).round();
            if y >= a.y - 1.0 && y <= a.bottom() + 1.0 {
                p.fill(rect(a.x, y, a.w, 1.0), 0.0, c.line);
                if !self.figures {
                    p.text(&says, rect(r.x, y - 8.0, self.side - 10.0, 16.0), Ui::style(11.0, 400, c.dim, Align::Right));
                }
            }
        }
        let gap = if self.line { self.gap(a.w) } else { self.slot(a.w) };
        if self.slots.is_some() {
            // Only when it began and when that was last; every label would run along with the line.
            let (from, to) = (a.x + self.across(0, a.w), a.right());
            if let [first, .., last] = self.labels {
                if to - from > 150.0 {
                    p.text(first, rect(from, a.bottom() + 5.0, 70.0, 17.0), Ui::style(11.0, 400, c.dim, Align::Left));
                }
                p.text(last, rect(to - 70.0, a.bottom() + 5.0, 70.0, 17.0), Ui::style(11.0, 400, c.dim, Align::Right));
            }
        } else {
            // Every label that has room; the others would only touch.
            let widest = self.labels.iter().map(|t| p.measure(t, 11.0, 600)).fold(0.0, f32::max) + 6.0;
            let every = (widest.min(120.0) / gap).ceil().max(1.0) as usize;
            for (i, t) in self.labels.iter().enumerate().filter(|(i, _)| i % every == 0) {
                p.text(t, rect(a.x + self.across(i, a.w) - gap * every as f32 / 2.0, a.bottom() + 5.0, gap * every as f32, 17.0), small);
            }
        }
        let (bw, bars) = (self.bar(a.w), self.series.len() as f32);
        for (k, (_, values)) in self.series.iter().enumerate().rev() {
            let col = colour(c, k, self.series.len());
            if self.line {
                let points: Vec<_> = self.points(k, a.w, was.as_ref(), &scale, t).into_iter().map(|(x, part)| (a.x + x, up(part))).collect();
                p.curve(&points, a, 2.0, col, if self.series.len() == 1 { 0.22 } else { 0.0 });
                for (i, (x, y)) in points.iter().enumerate() {
                    if i + 1 == points.len() || self.slots.is_none() && self.n <= 24 {
                        p.circle(*x, *y, if i + 1 == points.len() { 4.0 } else { 3.0 }, col);
                    }
                }
                if self.figures {
                    for ((x, y), v) in points.iter().zip(values) {
                        p.text(&says(*v, self.unit), rect(x - gap / 2.0, (y - 20.0).max(r.y), gap, 16.0), bold);
                    }
                }
                continue;
            }
            let old = was.as_ref().and_then(|o| o.series.get(k)).map_or(&[][..], |s| &s.1);
            for (i, v) in values.iter().enumerate() {
                // A new bar grows from the ground.
                let now = if was.is_some() { old.get(i).unwrap_or(&0.0) + (v - old.get(i).unwrap_or(&0.0)) * t } else { *v };
                let (x, y, zero) = (a.x + self.across(i, a.w) + (k as f32 - (bars - 1.0) / 2.0) * (bw + 3.0), up(scale.part(now)), up(scale.part(0.0)));
                p.fill(rect(x - bw / 2.0, y.min(zero), bw, (y - zero).abs().max(2.0)), (bw / 2.0).min(5.0), col);
                if self.figures {
                    let room = if bars > 1.0 { bw + 3.0 } else { gap };
                    p.text(&says(*v, self.unit), rect(x - room / 2.0, (y - 19.0).max(r.y), room, 16.0), bold);
                }
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;
    use smooth_compose::Gfx;

    #[test]
    fn small_things_read_well() {
        assert_eq!((left(9).as_str(), left(75).as_str(), left(3729).as_str()), ("0:09", "1:15", "1:02:09"));
        assert_eq!((site("https://www.a.example/x?y"), site("http://b.example"), site("")), ("a.example", "b.example", ""));
        assert_eq!((figure(3.0).as_str(), figure(2.50).as_str(), figure(100.0).as_str()), ("3", "2.5", "100"));
        assert_eq!((figure(1234567.0).as_str(), figure(-1200.5).as_str(), figure(0.0213).as_str()), ("1,234,567", "-1,200.5", "0.0213"));
        assert_eq!([says(-5.0, "$"), says(40.0, "%"), says(48.1, " EGP"), says(2.0, "x"), says(21.0, "°C")], ["-$5", "40%", "48.1 EGP", "2x", "21°C"]);
        let c = columns(3, 300.0);
        assert_eq!((c[0], c[2].0 + c[2].1), ((0.0, 90.0), 300.0));
        assert_eq!((columns(0, 300.0).len(), columns(1, 300.0)), (0, vec![(0.0, 300.0)]));
    }

    /// Every kind of block, empty and full, wide and narrow: what can be clicked lies inside, and a link in a card on top of it.
    #[test]
    fn every_block_can_be_measured_and_clicked() {
        let shared = Gfx::fonts().unwrap();
        let pal = Palette::new(true, rgb(0x7aa2f7), 0.6);
        let kinds = ["text", "image", "gallery", "chart", "table", "options", "sources", "stats", "callout", "steps", "checklist", "list", "timeline", "code", "quote", "keyvalue", "hero", "progress", "timer", "media", "profile"];
        let mut blocks: Vec<_> = kinds.iter().map(|k| json!({"type": k})).collect();
        blocks.push(json!({"type": "options", "items": [{"title": "A", "price": "$5", "was": "$9", "rating": 4.2}, {"title": "B", "detail": "see [it](https://b.example)"}]}));
        blocks.push(json!({"type": "code", "code": "x".repeat(400)}));
        let of = Artifact::read(&json!({"id": "t", "title": "All", "blocks": blocks})).unwrap();
        let scene = Scene { of, choice: Some(1), ..Default::default() };
        for w in [332.0, 616.0] {
            for i in 0..scene.of.blocks.len() {
                let mut pen = Pen::new(&shared, pal, None);
                let h = block(&scene, i, &mut pen, w);
                assert!((-GAP..2000.0).contains(&h), "block {i} at {w}: {h}");
                let inside = |r: &Rect| r.x >= -ROW - 0.5 && r.right() <= w + ROW + 0.5 && r.bottom() <= h + 0.5;
                assert!(pen.hits.iter().all(|h| inside(&h.0)), "block {i} at {w}");
                if i == kinds.len() {
                    let acts: Vec<_> = pen.hits.iter().map(|h| match &h.3 {
                        Act::MartinChoose(n) => n.to_string(),
                        Act::Url(u) => u.clone(),
                        _ => String::new(),
                    }).collect();
                    assert_eq!(acts, ["0", "1", "https://b.example"]);
                    assert!(pen.ring.is_some(), "what was picked has the frame");
                }
            }
            assert!(places(&scene, &shared, pal, w).1 > 500.0);
        }
    }
    #[test]
    fn a_scale_ends_on_round_numbers() {
        let of = |line, v: &[f32], max| Scale::new(line, &[(String::new(), v.to_vec())], None, max);
        let marks = |s: Scale, unit: &str| s.marks(unit).into_iter().map(|m| m.1).collect::<Vec<_>>();
        assert_eq!(marks(of(true, &[12.0, 31.0], Some(100.0)), "%"), ["0", "50%", "100%"]);
        assert_eq!(marks(of(false, &[3199.0, 8200.0], None), "$"), ["0", "$5,000", "$10K"].map(|s| s.replace("$5,000", "$5K")));
        assert_eq!(marks(of(true, &[48.1, 48.9], None), ""), ["48", "48.5", "49"], "a line far from zero shows its moves");
        assert_eq!(marks(of(false, &[48.1, 48.9], None), ""), ["0", "20", "40", "60"], "bars stand on zero");
        assert_eq!(marks(of(true, &[-3.0, 4.0], None), ""), ["-5", "-2.5", "0", "2.5", "5"]);
        for v in [&[][..], &[0.0], &[7.0], &[1e-6, 2e-6], &[-4.0]] {
            let s = of(true, v, None);
            assert!(s.high > s.low && s.step > 0.0 && marks(s, "").len() < 10, "{v:?}: {s:?}");
        }
    }
    /// A reading comes in: at first everything is where it was, in the end where it belongs, and nothing jumps between.
    #[test]
    fn a_live_chart_moves_without_a_jump() {
        let shared = Gfx::fonts().unwrap();
        let read = |from: usize, n: usize, feed: bool| {
            let v: Vec<f32> = (from..from + n).map(|i| (i * 37 % 100) as f32).collect();
            let labels: Vec<String> = (from..from + n).map(|i| i.to_string()).collect();
            let mut b = json!({"type": "chart", "kind": "line", "max": 100, "labels": labels, "series": [{"name": "a", "values": v}]});
            if feed {
                b["feed"] = json!({"system": ["cpu"], "keep": 8});
            }
            Artifact::read(&json!({"id": "t", "title": "T", "blocks": [b]})).unwrap().blocks.remove(0)
        };
        for (old, new) in [(read(0, 8, true), read(1, 8, true)), (read(0, 3, true), read(0, 4, true)), (read(0, 5, false), read(0, 6, false))] {
            let (o, n) = (Chart::new(&old, &shared, 500.0), Chart::new(&new, &shared, 500.0));
            let at = |t: f32| n.points(0, 500.0, Some(&o), &n.scale, t);
            let near = |a: (f32, f32), b: (f32, f32)| (a.0 - b.0).abs() < 0.6 && (a.1 - b.1).abs() < 0.01;
            let (start, end) = (o.points(0, 500.0, None, &o.scale, 1.0), n.points(0, 500.0, None, &n.scale, 1.0));
            assert!(start.iter().all(|p| at(0.0).iter().any(|q| near(*p, *q))), "{start:?} {:?}", at(0.0));
            assert!(end.iter().all(|p| at(0.9999).iter().any(|q| near(*p, *q))), "{end:?} {:?}", at(0.9999));
            assert!((0..=20).all(|i| at(i as f32 / 20.0).iter().all(|p| (0.0..=500.0).contains(&p.0) && (-0.01..=1.01).contains(&p.1))));
        }
    }
    #[test]
    fn a_timer_runs_out() {
        let of = Artifact::read(&json!({"id": "t", "blocks": [{"type": "timer", "seconds": 60}]})).unwrap();
        let mut s = Scene { of, born: 1000, now: 1015, ..Default::default() };
        assert!(s.ticks());
        assert_eq!(s.rest(60, None), (45, 0.75));
        s.now = 1060;
        assert!(!s.ticks());
    }
}
