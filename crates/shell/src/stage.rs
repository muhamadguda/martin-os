//! MARTIN's stage: the whole screen, for the few moments that deserve it. A greeting plays after
//! signing in, a short welcome back after unlocking, and the curtain covers the screen while you
//! are away. It is made of what the rest of Smooth is made of: the blurred wallpaper, the palette,
//! the springs. The words are painted once each time they change; the compositor moves them.
//!
//! The curtain is not a lock: behind it the session stays open. Windows keeps the only key. It asks
//! for the PIN over the curtain, and only its yes opens it; Escape, another window in front, a
//! computer without a PIN and every other way out lock the computer.
use crate::app::App;
use crate::views::bar::{battery_glyph, greeting, martin_mood};
use crate::win::{self, Ev, Sv};
use smooth_compose::glass::{fade, go, put, scale, span};
use smooth_compose::aurora::{self, Aurora};
use smooth_compose::orb::{self, Mood, Orb};
use smooth_compose::{Align, Bitmap, Gfx, Layer, Painter, Prose, TextStyle};
use smooth_core::color::{Color, Palette};
use smooth_core::config::Island;
use smooth_core::i18n::{self, tr};
use smooth_core::{rect, Rect};
use smooth_motion::Motion;
use smooth_platform::util::session::Door;
use smooth_platform::util::{self, hwnd, id, Monitor};
use smooth_platform::wins;
use std::rc::Rc;
use std::time::{Duration, Instant};
use windows::core::*;
use windows::Win32::Foundation::*;
use windows::Win32::Graphics::Dwm::{DwmSetWindowAttribute, DWMWA_USE_HOSTBACKDROPBRUSH};
use windows::Win32::System::LibraryLoader::GetModuleHandleW;
use windows::Win32::System::WinRT::Composition::ICompositorDesktopInterop;
use windows::Win32::UI::Input::KeyboardAndMouse::*;
use windows::Win32::UI::WindowsAndMessaging::*;
use windows::UI::Composition::Desktop::DesktopWindowTarget;
use windows::UI::Composition::*;
use windows_numerics::{Vector2, Vector3};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Act {
    /// Once per sign-in: a greeting, and into the bar.
    Boot,
    /// After unlocking: the orb says hello and goes to its place. It takes no clicks.
    Back,
    /// While you are away: a clock and the orb.
    Curtain,
    /// A conversation: the orb comes out of its island and goes back when it is over.
    Talk,
}

/// What the stage asks of the shell.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Out {
    /// Hand over to Windows: lock the computer now.
    Lock,
    /// Have Windows ask who is there. The answer comes with this moment.
    Ask(Instant),
    /// The greeting is over; MARTIN may speak (and listen, if asked to).
    Booted { talk: bool },
    /// Listen, or stop what you are doing.
    Listen,
}

/// What the stage tells about the world.
#[derive(Clone)]
pub struct Facts {
    pub clock: String,
    pub date: String,
    pub greeting: String,
    pub playing: Option<(String, String)>,
    pub cover: Option<Rc<Bitmap>>,
    /// Its picture, how full it is, and whether that is too little.
    pub battery: Option<(char, u8, bool)>,
    pub mood: Mood,
    /// What MARTIN heard and what it says.
    pub heard: String,
    pub reply: String,
}

/// How it looks and moves: like everything else.
#[derive(Clone)]
pub struct Dress {
    pub pal: Palette,
    pub motion: Motion,
    pub wall: Option<Rc<Bitmap>>,
}

/// When the keys show, and how long the greeting then waits for one, in seconds.
const WAITING: f32 = 1.6;
const WAIT: f32 = 7.0;
/// How long a welcome back stays.
const HELLO: f32 = 1.5;
/// An awake curtain falls asleep again after this long without a touch.
const DOZE: Duration = Duration::from_secs(12);
/// A conversation is over when nothing has been said for this long.
const QUIET: Duration = Duration::from_millis(3500);
/// How far words rise when they arrive.
const RISE: f32 = 14.0;
/// The way in, on the curtain.
const BUTTON: (f32, f32) = (168.0, 38.0);

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Piece {
    /// The greeting and the day.
    Words,
    /// How to go on.
    Keys,
    /// On the curtain: what plays and the battery.
    Corner,
    /// The curtain's big clock and date.
    Clock,
    /// How long you have been away.
    Status,
    /// The way in, once somebody is there.
    Prompt,
    /// What is being said.
    Talk,
}

fn pieces(a: Act) -> &'static [Piece] {
    match a {
        Act::Boot => &[Piece::Words, Piece::Keys],
        Act::Back => &[Piece::Words],
        Act::Talk => &[Piece::Talk, Piece::Keys],
        Act::Curtain => &[Piece::Clock, Piece::Status, Piece::Prompt, Piece::Corner],
    }
}

/// One moment of the stage, apart from the orb. Painting depends on nothing else.
#[derive(Clone)]
pub struct View {
    pub act: Act,
    pub w: f32,
    pub h: f32,
    pub facts: Facts,
    pub pal: Palette,
    /// How long nobody touched anything, for the curtain.
    pub away: i64,
    /// The pointer is on the way in.
    pub over: bool,
}

impl View {
    /// The orb, with the room around it.
    fn core(&self) -> Rect {
        let side = (self.h * 0.18).round();
        let y = self.h * if self.act == Act::Curtain { 0.54 } else { 0.42 };
        rect(((self.w - side) / 2.0).round(), (y - side / 2.0).round(), side, side)
    }
    fn away_text(&self) -> String {
        if self.away < 60 { String::new() } else { tr("Away for {}").replace("{}", &i18n::span(self.away / 60 * 60)) }
    }
    fn rect_of(&self, p: Piece) -> Rect {
        let (w, h) = (self.w, self.h);
        let below = self.core().bottom();
        let column = |wide: f32, y: f32, high: f32| {
            let wide = wide.min(w - 48.0);
            rect(((w - wide) / 2.0).round(), y.round(), wide, high)
        };
        match p {
            Piece::Words => column(900.0, below + 4.0, 70.0),
            Piece::Keys => column(900.0, h * 0.8, 24.0),
            Piece::Corner => rect(36.0, h - 84.0, w - 72.0, 48.0),
            Piece::Clock => column(900.0, h * 0.12, 172.0),
            Piece::Status => column(600.0, below + 4.0, 24.0),
            Piece::Prompt => column(600.0, below + 4.0, 124.0),
            Piece::Talk => column(580.0, below + 4.0, (h * 0.8 - below - 20.0).max(60.0)),
        }
    }
    /// Where the aurora hangs: around what is said, and clear of the bar.
    fn aurora(&self) -> Rect {
        let (w, h) = (self.w * 0.9, self.h * 0.98);
        rect((self.w - w) / 2.0, self.h * 0.52 - h / 2.0, w, h)
    }
    /// The button in the prompt, on the screen.
    fn button(&self) -> Rect {
        let r = self.rect_of(Piece::Prompt);
        rect(r.cx() - BUTTON.0 / 2.0, r.bottom() - BUTTON.1, BUTTON.0, BUTTON.1)
    }
    /// What a piece shows; it is painted again only when this changes.
    fn key(&self, p: Piece) -> String {
        let f = &self.facts;
        match p {
            Piece::Words => format!("{}{}{}", f.greeting, f.date, f.clock),
            Piece::Keys => String::from("keys"),
            Piece::Corner => format!("{:?}{:?}{:?}", f.playing, f.battery, f.cover.as_ref().map(Rc::as_ptr)),
            Piece::Clock => format!("{}{}", f.clock, f.date),
            Piece::Status => self.away_text(),
            Piece::Prompt => format!("{}{}", f.greeting, self.over),
            Piece::Talk => format!("{:?}|{}|{}", f.mood, f.heard, f.reply),
        }
    }
    /// Paint one piece; `p` starts at the piece's own corner.
    fn paint(&self, piece: Piece, p: &mut Painter) {
        let (c, f) = (&self.pal, &self.facts);
        let mut a = p.area();
        let style = |size: f32, weight: u16, align: Align, color: Color| TextStyle { size, weight, align, color, wrap: false };
        let mid = |size: f32, weight: u16, color: Color| style(size, weight, Align::Center, color);
        match piece {
            Piece::Words => {
                p.text(&f.greeting, a.cut_top(38.0), mid(26.0, 600, c.text));
                if self.act == Act::Boot {
                    a.cut_top(4.0);
                    p.text(&format!("{} · {}", f.date, f.clock), a.cut_top(20.0), mid(13.0, 400, c.dim));
                }
            }
            Piece::Keys => {
                let keys: &[(&str, &str)] = if self.act == Act::Boot { &[("Space", tr("Talk")), ("Enter", tr("Continue"))] } else { &[("Space", tr("Talk")), ("Esc", tr("Close"))] };
                let wide = |k: &str, t: &str| (p.measure(k, 11.0, 600) + 12.0, p.measure(t, 11.5, 400) + 2.0);
                let all: f32 = keys.iter().map(|(k, t)| wide(k, t)).map(|(k, t)| k + 7.0 + t).sum::<f32>() + 18.0 * (keys.len() - 1) as f32;
                let mut row = a.center(all, 20.0);
                for (k, t) in keys {
                    let (kw, tw) = wide(k, t);
                    let cap = row.cut_left(kw);
                    p.fill(cap, 6.0, c.track);
                    p.text(k, cap, mid(11.0, 600, c.dim));
                    row.cut_left(7.0);
                    p.text(t, row.cut_left(tw), style(11.5, 400, Align::Left, c.dim));
                    row.cut_left(18.0);
                }
            }
            Piece::Corner => {
                if let Some((glyph, percent, low)) = f.battery {
                    let col = if low { c.bad } else { c.dim };
                    let text = i18n::percent(percent as i64);
                    let w = p.measure(&text, 13.0, 400) + 2.0;
                    let mut row = a.cut_right(w + 28.0);
                    p.icon(glyph, row.cut_left(20.0), 17.0, col);
                    row.cut_left(8.0);
                    p.text(&text, row, style(13.0, 400, Align::Left, col));
                }
                if let Some((title, artist)) = &f.playing {
                    let pic = a.cut_left(48.0);
                    match &f.cover {
                        Some(b) => p.image(b, pic, 10.0, 1.0),
                        None => {
                            p.fill(pic, 10.0, c.track);
                            p.icon('\u{E8D6}', pic, 18.0, c.dim);
                        }
                    }
                    a.cut_left(12.0);
                    let mut a = rect(a.x, a.y + 5.0, a.w.min(420.0), 38.0);
                    p.text(title, a.cut_top(20.0), style(13.0, 600, Align::Left, c.text));
                    p.text(artist, a, style(12.0, 400, Align::Left, c.dim));
                }
            }
            Piece::Clock => {
                p.text(&f.clock, a.cut_top(136.0), mid(112.0, 600, c.text));
                p.text(&f.date, a.cut_top(28.0), mid(18.0, 400, c.dim));
            }
            Piece::Status => p.text(&self.away_text(), a, mid(13.0, 400, c.dim)),
            Piece::Talk => {
                let (title, says, col) = match f.mood {
                    Mood::Offline => (tr("MARTIN is not running"), "", c.dim),
                    Mood::Listening => (tr("Listening"), f.heard.as_str(), c.dim),
                    Mood::Thinking => (tr("Thinking"), f.heard.as_str(), c.dim),
                    _ => ("", if f.reply.is_empty() { &f.heard } else { &f.reply }.as_str(), c.text),
                };
                if !title.is_empty() {
                    p.text(title, a.cut_top(22.0), mid(13.0, 600, c.accent));
                    a.cut_top(6.0);
                }
                let look = Prose { align: Align::Center, lines: ((a.h / 27.0) as u32).max(1), lead: 1.06, ..Prose::new(19.0, 400, col) };
                p.prose(says, &look, &[], (a.x, a.y, a.w));
            }
            Piece::Prompt => {
                p.text(&f.greeting, a.cut_top(38.0), mid(26.0, 600, c.text));
                p.text(tr("Windows checks that it's you"), a.cut_top(22.0), mid(13.0, 400, c.dim));
                let b = a.cut_bottom(BUTTON.1).center(BUTTON.0, BUTTON.1);
                p.fill(b, 14.0, c.accent);
                if self.over {
                    p.fill(b, 14.0, c.on_accent.alpha(0.12));
                }
                p.text(tr("Sign in"), b, mid(13.0, 600, c.on_accent));
            }
        }
    }
    /// The wallpaper, out of focus and in the colour of the glass.
    fn backdrop(&self, wall: Option<&Bitmap>, p: &Painter) {
        let solid = self.pal.solid;
        if let Some(b) = wall {
            p.image(b, p.area(), 0.0, 1.0);
        }
        p.fill(p.area(), 0.0, solid.alpha(if wall.is_some() { 0.76 } else { 1.0 }));
    }
}

/// One number of a visual on its way across the screen, along the same curves as a picture in flight.
fn fly(v: &Visual, name: &HSTRING, from: Option<f32>, to: f32, down: bool, time: Duration) -> Result<()> {
    if time.is_zero() {
        return put(v, name, to);
    }
    let c = v.Compositor()?;
    let a = c.CreateScalarKeyFrameAnimation()?;
    if let Some(f) = from {
        a.InsertKeyFrame(0.0, f)?;
    }
    let (p, q) = if down { ((0.6, -0.12), (0.45, 1.0)) } else { ((0.5, 0.0), (0.3, 1.0)) };
    a.InsertKeyFrameWithEasingFunction(1.0, to, &c.CreateCubicBezierEasingFunction(Vector2 { X: p.0, Y: p.1 }, Vector2 { X: q.0, Y: q.1 })?)?;
    a.SetDuration(span(time))?;
    v.StartAnimation(name, &a)
}

pub struct Stage {
    pub act: Act,
    pub hwnd: isize,
    gfx: Rc<Gfx>,
    _target: DesktopWindowTarget,
    root: ContainerVisual,
    back: Visual,
    _wall: Option<Layer>,
    aurora: Option<Aurora>,
    orb: Orb,
    layers: Vec<(Piece, Layer, String)>,
    dress: Dress,
    scale: f32,
    w: f32,
    h: f32,
    origin: (i32, i32),
    start: Instant,
    /// Where the orb lives in the bar: its middle, and how many pixels it has to a unit there.
    dock: (f32, f32, f32),
    /// Something it has to say besides its answer.
    note: String,
    pub facts: Facts,
    /// Somebody is here (the curtain).
    awake: bool,
    /// The pointer is on the way in, or on the orb.
    over: bool,
    /// The keys are showing.
    keys: bool,
    /// Something was said since it came up.
    spoke: bool,
    touched: Instant,
    first_pointer: Option<(i32, i32)>,
    focused: bool,
    entered: Option<(Instant, bool)>,
    opened: Option<Instant>,
    /// Windows is asking for the PIN, since then.
    asking: Option<Instant>,
    /// No window has the keyboard, since then.
    nobody: Option<Instant>,
    /// Windows said yes.
    passed: bool,
    out: Vec<Out>,
    trial: bool,
    /// When to look again.
    due: Instant,
    /// When the light moves again. It waits for the orb to arrive.
    sways: Instant,
    done: bool,
}

impl Stage {
    pub fn new(gfx: &Rc<Gfx>, act: Act, m: &Monitor, scale: f32, dock: Option<(f32, f32, f32)>, facts: Facts, dress: Dress) -> Result<Stage> {
        let h = window(act, m)?;
        let made = Self::inside(gfx, act, m, scale, dock, facts, dress, h);
        if made.is_err() {
            win::destroy(h);
        }
        made
    }
    #[allow(clippy::too_many_arguments)]
    fn inside(gfx: &Rc<Gfx>, act: Act, m: &Monitor, scale: f32, dock: Option<(f32, f32, f32)>, facts: Facts, dress: Dress, h: isize) -> Result<Stage> {
        let c = &gfx.compositor;
        let motion = dress.motion;
        let target = unsafe { c.cast::<ICompositorDesktopInterop>()?.CreateDesktopWindowTarget(hwnd(h), true)? };
        let root = c.CreateContainerVisual()?;
        target.SetRoot(&root)?;
        let (w, hh) = (m.w as f32 / scale, m.h as f32 / scale);
        let view = View { act, w, h: hh, facts: facts.clone(), pal: dress.pal, away: 0, over: false };
        let kids = root.Children()?;
        // The curtain hides the desktop; everything else hangs in front of it.
        let (back, _wall, aurora): (Visual, _, _) = if act == Act::Curtain {
            // The wallpaper has no detail left, so a few pixels are enough for the whole screen.
            let back = gfx.layer()?;
            let wall = dress.wall.as_deref();
            back.paint(wall.map_or(8.0, |b| b.w as f32), wall.map_or(8.0, |b| b.h as f32), 1.0, |p| view.backdrop(wall, p))?;
            back.stretch()?;
            back.visual.SetSize(Vector2 { X: m.w as f32, Y: m.h as f32 })?;
            (back.visual.cast()?, Some(back), None)
        } else {
            let r = view.aurora();
            let a = Aurora::new(gfx, rect(r.x * scale, r.y * scale, r.w * scale, r.h * scale), &dress.pal, motion)?;
            (a.visual.cast()?, None, Some(a))
        };
        kids.InsertAtTop(&back)?;
        // Out of the island for a talk; otherwise it is simply there.
        let flight = if act == Act::Talk { motion.flight() } else { Duration::ZERO };
        // The orb has the graphics to itself on its way, and brings the light with it.
        fade(&back, Some(0.0), 1.0, motion.bloom(), flight.mul_f32(0.7))?;
        let core = view.core();
        let unit = core.w * scale / (2.0 * orb::HALF);
        let orb = Orb::new(gfx, unit, &dress.pal, facts.mood, motion)?;
        let ov: Visual = orb.visual.cast()?;
        let dock = dock.unwrap_or((m.w as f32 / 2.0, m.h as f32 - 44.0 * scale, scale));
        let (x, y) = (core.x * scale, core.y * scale);
        let half = core.w * scale / 2.0;
        ov.SetOffset(Vector3 { X: x, Y: y, Z: 0.0 })?;
        if flight.is_zero() {
            fade(&ov, Some(0.0), 1.0, motion.content_in(), Duration::ZERO)?;
            scale_in(&ov, motion)?;
        } else {
            fly(&ov, h!("Offset.X"), Some(dock.0 - half), x, false, flight)?;
            fly(&ov, h!("Offset.Y"), Some(dock.1 - half), y, true, flight)?;
            fly(&ov, h!("Scale.X"), Some(dock.2 / unit), 1.0, false, flight)?;
            fly(&ov, h!("Scale.Y"), Some(dock.2 / unit), 1.0, false, flight)?;
        }
        let mut layers = vec![];
        for (i, &piece) in pieces(act).iter().enumerate() {
            let l = gfx.layer()?;
            let r = view.rect_of(piece);
            l.visual.SetOffset(Vector3 { X: (r.x * scale).round(), Y: (r.y * scale).round(), Z: 0.0 })?;
            l.visual.SetCenterPoint(Vector3 { X: r.w * scale / 2.0, Y: r.h * scale / 2.0, Z: 0.0 })?;
            kids.InsertAtTop(&l.visual)?;
            let hidden = piece == Piece::Prompt || piece == Piece::Keys && act == Act::Boot;
            if hidden {
                l.visual.SetOpacity(0.0)?;
            } else {
                arrive(&l, r.y * scale, scale, motion, flight.mul_f32(0.6) + motion.popover().mul_f32(0.5 * i as f32))?;
            }
            layers.push((piece, l, String::new()));
        }
        kids.InsertAtTop(&orb.visual)?;
        if act != Act::Back {
            win::focus(h);
        }
        let now = Instant::now();
        let mut s = Stage { act, hwnd: h, gfx: gfx.clone(), _target: target, root, back, _wall, aurora, orb, layers, dress, scale, w, h: hh, origin: (m.x, m.y), start: now, dock, note: String::new(), facts, awake: false, over: false, keys: act != Act::Boot, spoke: false, touched: now, first_pointer: None, focused: false, entered: None, opened: None, asking: None, nobody: None, passed: false, out: vec![], trial: false, due: now, sways: now + flight.mul_f32(0.7), done: false };
        s.repaint();
        Ok(s)
    }

    fn view(&self, now: Instant) -> View {
        let mut facts = self.facts.clone();
        if !self.spoke {
            // What was said before belongs to another conversation.
            (facts.heard, facts.reply) = Default::default();
        }
        if !self.note.is_empty() {
            facts.reply = self.note.clone();
        }
        View { act: self.act, w: self.w, h: self.h, facts, pal: self.dress.pal, away: (now - self.start).as_secs() as i64, over: self.over }
    }
    fn repaint(&mut self) {
        let v = self.view(Instant::now());
        let scale = self.scale;
        for (piece, layer, key) in &mut self.layers {
            let k = v.key(*piece);
            if *key == k && !layer.stale() {
                continue;
            }
            let r = v.rect_of(*piece);
            if layer.paint(r.w, r.h, scale, |p| v.paint(*piece, p)).is_ok() {
                *key = k;
            }
        }
    }
    /// Words come and go like everything on the glass.
    fn show(&self, which: Piece, on: bool) {
        let m = self.dress.motion;
        let v = self.view(Instant::now());
        for (piece, l, _) in self.layers.iter().filter(|l| l.0 == which) {
            let _ = if on { arrive(l, v.rect_of(*piece).y * self.scale, self.scale, m, Duration::ZERO) } else { fade(&l.visual, None, 0.0, m.content_out(), Duration::ZERO) };
        }
    }
    /// What the stage wants done; ask after every event and tick.
    pub fn take(&mut self) -> Vec<Out> {
        std::mem::take(&mut self.out)
    }
    pub fn finished(&self) -> bool {
        self.done
    }
    /// On its way out already.
    pub fn leaving(&self) -> bool {
        self.done || self.entered.is_some() || self.opened.is_some()
    }

    /// Move the stage on. Returns when it next needs to be looked at.
    pub fn tick(&mut self, now: Instant) -> Option<Instant> {
        if self.done {
            return None;
        }
        // The light moves more often than anything else has to be looked at.
        if let Some(a) = self.aurora.as_ref().filter(|_| now >= self.sways && !self.leaving()) {
            let _ = a.step((now - self.start).as_secs_f32());
            self.sways = now + aurora::STEP;
        }
        let sways = self.sways;
        let first = move |s: &Self, t: Instant| if s.aurora.is_some() && !s.leaving() { t.min(sways) } else { t };
        if now < self.due {
            return Some(first(self, self.due));
        }
        let next = self.step(now)?;
        self.due = next;
        Some(first(self, next))
    }
    fn step(&mut self, now: Instant) -> Option<Instant> {
        let t = (now - self.start).as_secs_f32();
        if let Some((at, talk)) = self.entered {
            let over = at + self.dress.motion.flight().max(self.dress.motion.popover()) + Duration::from_millis(60);
            if now >= over {
                if self.act == Act::Boot {
                    self.out.push(Out::Booted { talk });
                }
                self.done = true;
                return None;
            }
            return Some(over);
        }
        if let Some(at) = self.opened {
            // Windows' own lock is over us by now; nothing is left to show.
            if now >= at + Duration::from_secs(3) {
                self.done = true;
                return None;
            }
            return Some(at + Duration::from_secs(3));
        }
        if self.asking.is_some() {
            // Its dialog lies over the curtain. Anything else in front would get what is typed.
            self.nobody = if wins::foreground() == 0 { self.nobody.or(Some(now)) } else { None };
            if self.nobody.is_some_and(|t| now - t > Duration::from_secs(1)) || self.nobody.is_none() && !self.at_the_door() {
                self.shut();
            }
            self.repaint();
            return Some(now + Duration::from_millis(100));
        }
        // Something else may have come over us since.
        win::raise(self.hwnd);
        // Without the keyboard, what is typed would go to the window behind the curtain.
        if self.act == Act::Curtain && !self.focused {
            win::focus(self.hwnd);
        }
        match self.act {
            Act::Boot if t >= WAITING + WAIT => self.enter(false),
            Act::Boot if t >= WAITING && !self.keys => {
                self.keys = true;
                self.show(Piece::Keys, true);
            }
            Act::Back if t >= HELLO => self.enter(false),
            Act::Talk => {
                if self.orb.mood() != self.facts.mood {
                    let _ = self.orb.set(self.facts.mood);
                    self.aurora.iter().for_each(|a| a.level(0.0));
                }
                if !matches!(self.facts.mood, Mood::Idle | Mood::Offline) {
                    self.note.clear();
                    (self.touched, self.spoke) = (now, true);
                }
                if now - self.touched >= QUIET {
                    self.enter(false);
                }
            }
            Act::Curtain if self.awake && now - self.touched >= DOZE => self.doze(),
            _ => {}
        }
        self.repaint();
        let step = match self.act {
            Act::Curtain => 1000,
            _ => 100,
        };
        Some(now + Duration::from_millis(step))
    }
    /// Nothing more to see here.
    pub fn leave(&mut self) {
        if self.act != Act::Curtain {
            self.enter(false);
        }
    }
    /// It has something to say itself. Only in a conversation.
    pub fn note(&mut self, title: &str, body: &str) -> bool {
        if self.act != Act::Talk || self.leaving() {
            return false;
        }
        self.note = if body.is_empty() { title.into() } else { format!("{title}. {body}") };
        (self.touched, self.due) = (Instant::now(), Instant::now());
        true
    }
    /// The scene is over and fades. Where the orb goes is up to `land`.
    fn enter(&mut self, talk: bool) {
        if self.leaving() {
            return;
        }
        self.entered = Some((Instant::now(), talk));
        let m = self.dress.motion;
        let _ = fade(&self.back, None, 0.0, m.popover(), Duration::ZERO);
        for (_, l, _) in &self.layers {
            let _ = fade(&l.visual, None, 0.0, m.content_out(), Duration::ZERO);
        }
        // While it flies, the screen is the desktop's again.
        if self.act != Act::Back {
            click_through(self.hwnd);
        }
    }
    /// The orb flies to its place in the bar, as it will be when it gets there.
    pub fn land(&mut self, dock: Option<(f32, f32, f32)>) {
        let m = self.dress.motion;
        let flight = m.flight();
        self.dock = dock.unwrap_or(self.dock);
        let _ = self.orb.lean(f32::MAX, 0.0);
        let Ok(ov) = self.orb.visual.cast::<Visual>() else { return };
        if flight.is_zero() {
            let _ = fade(&ov, None, 0.0, m.content_out(), Duration::ZERO);
        } else {
            let half = self.orb.visual.Size().map_or(1.0, |s| s.X / 2.0);
            let small = self.dock.2 * orb::HALF / half;
            let _ = fly(&ov, h!("Offset.X"), None, self.dock.0 - half, false, flight);
            let _ = fly(&ov, h!("Offset.Y"), None, self.dock.1 - half, true, flight);
            let _ = fly(&ov, h!("Scale.X"), None, small, false, flight);
            let _ = fly(&ov, h!("Scale.Y"), None, small, false, flight);
        }
    }

    fn wake(&mut self) {
        self.touched = Instant::now();
        if self.awake || self.act != Act::Curtain {
            return;
        }
        self.awake = true;
        let _ = self.orb.nudge();
        self.show(Piece::Status, false);
        self.show(Piece::Prompt, true);
    }
    fn doze(&mut self) {
        (self.awake, self.over) = (false, false);
        self.show(Piece::Prompt, false);
        self.show(Piece::Status, true);
    }
    /// The way in: Windows asks who is there.
    fn open(&mut self) {
        if self.opened.is_some() || self.asking.is_some() {
            return;
        }
        let now = Instant::now();
        (self.asking, self.nobody) = (Some(now), None);
        let m = self.dress.motion;
        for (_, l, _) in self.layers.iter().filter(|l| l.0 == Piece::Prompt) {
            let _ = scale(&l.visual, None, 0.97, m.feedback(), Duration::ZERO);
        }
        let _ = self.orb.nudge();
        self.out.push(Out::Ask(now));
    }
    /// Windows has its answer. One to an earlier question, or after locking, counts for nothing.
    pub fn answered(&mut self, asked: Instant, door: Door) {
        if self.asking != Some(asked) || self.leaving() {
            return;
        }
        let now = Instant::now();
        (self.asking, self.touched, self.due) = (None, now, now);
        match door {
            Door::Open => {
                self.passed = true;
                self.enter(false);
            }
            // The curtain takes the keyboard back.
            Door::Stay => self.focused = false,
            Door::Lock => self.shut(),
        }
    }
    /// Locked while the curtain is still down, so the desktop never shows in between.
    fn shut(&mut self) {
        self.out.push(Out::Lock);
        self.opened = Some(Instant::now());
    }
    /// The curtain or the dialog of Windows is in front.
    fn at_the_door(&self) -> bool {
        let h = wins::foreground();
        h == self.hwnd || util::process_path(wins::pid(hwnd(h))).is_some_and(|p| p.eq_ignore_ascii_case(ASKS))
    }

    /// Something happened in the stage's window.
    pub fn input(&mut self, e: Sv) {
        if self.leaving() {
            return;
        }
        self.due = Instant::now();
        match e {
            Sv::Active(on) => {
                if on {
                    self.focused = true;
                } else if self.asking.is_some() {
                    // Most likely to the dialog of Windows; `step` looks.
                } else if self.focused && self.act == Act::Curtain {
                    // Left in some other way than through the door: lock at once.
                    self.shut();
                } else if self.focused && self.act == Act::Talk {
                    self.enter(false);
                }
            }
            Sv::Move(x, y) => {
                let first = *self.first_pointer.get_or_insert((x, y));
                if (x - first.0).abs() + (y - first.1).abs() > 12 {
                    self.wake();
                }
                let over = match self.act {
                    Act::Curtain => self.awake && self.view(Instant::now()).button().contains(self.at(x, y).0, self.at(x, y).1),
                    _ => self.on_orb(x, y),
                };
                if over != self.over {
                    self.over = over;
                    // It comes a little closer to be pressed.
                    if self.act != Act::Curtain {
                        let _ = scale(&self.orb.visual, None, if over { 1.06 } else { 1.0 }, self.dress.motion.feedback(), Duration::ZERO);
                    }
                }
            }
            Sv::Click(x, y) => {
                let on_orb = self.on_orb(x, y);
                match self.act {
                    Act::Boot => self.enter(on_orb),
                    Act::Curtain if self.awake => self.open(),
                    Act::Curtain => self.wake(),
                    Act::Talk if on_orb => self.listen(),
                    Act::Talk => self.enter(false),
                    Act::Back => {}
                }
            }
            // The keys that called the curtain are still being let go.
            Sv::Key(_) if self.start.elapsed() < Duration::from_millis(500) => {}
            Sv::Key(k) => match self.act {
                Act::Boot => self.enter(VIRTUAL_KEY(k) == VK_SPACE),
                Act::Curtain => match VIRTUAL_KEY(k) {
                    VK_ESCAPE => self.shut(),
                    VK_RETURN | VK_SPACE if self.awake => self.open(),
                    _ => self.wake(),
                },
                Act::Talk => match VIRTUAL_KEY(k) {
                    VK_SPACE => self.listen(),
                    VK_ESCAPE | VK_RETURN => self.enter(false),
                    _ => {}
                },
                Act::Back => {}
            },
        }
    }
    fn listen(&mut self) {
        self.touched = Instant::now();
        let _ = self.orb.nudge();
        self.out.push(Out::Listen);
    }
    fn at(&self, x: i32, y: i32) -> (f32, f32) {
        ((x - self.origin.0) as f32 / self.scale, (y - self.origin.1) as f32 / self.scale)
    }
    fn on_orb(&self, x: i32, y: i32) -> bool {
        let core = self.view(Instant::now()).core();
        let (px, py) = self.at(x, y);
        (px - core.cx()).hypot(py - core.cy()) < core.w * 0.36
    }
    /// MARTIN's voice, or yours, moves the orb and the light around it.
    pub fn level(&self, v: f32) {
        let _ = self.orb.level(v);
        self.aurora.iter().for_each(|a| a.level(v));
    }
    /// The orb, and where its middle is on the desktop.
    fn orb_at(&self) -> (&Orb, f32, f32) {
        let core = self.view(Instant::now()).core();
        (&self.orb, self.origin.0 as f32 + core.cx() * self.scale, self.origin.1 as f32 + core.cy() * self.scale)
    }
}

fn scale_in(v: &Visual, m: Motion) -> Result<()> {
    scale(v, Some(0.8), 1.0, m.panel(), Duration::ZERO)
}
/// It rises to its place at `y` and gets clear on the way.
fn arrive(l: &Layer, y: f32, scale: f32, m: Motion, after: Duration) -> Result<()> {
    let y = y.round();
    fade(&l.visual, Some(0.0), 1.0, m.content_in(), after)?;
    go(&l.visual, h!("Offset.Y"), Some(y + RISE * scale), y, m.panel(), after)
}

impl Drop for Stage {
    fn drop(&mut self) {
        // Whatever took the curtain away, the desktop behind it is not for everybody.
        if self.act == Act::Curtain && self.opened.is_none() && !self.passed {
            lock(self.trial);
        }
        if self.act == Act::Curtain && !self.trial {
            let _ = std::fs::remove_file(crate::guard::curtain());
        }
        let _ = put(&self.root, h!("Opacity"), 0.0);
        win::destroy(self.hwnd);
        self.gfx.trim();
    }
}

/// Nobody touched anything for this long: the curtain falls.
/// shortcut: fixed, make it a setting when somebody wants another time
const AWAY: u32 = 5 * 60;
/// Signing in is news for this long; a later start of the shell is just a restart.
const FRESH: i64 = 180;

impl App {
    /// MARTIN is part of this shell: its island is in the bar.
    pub fn has_martin(&self) -> bool {
        !self.run.hands_off && self.st.cfg.bar.order.contains(&Island::Martin)
    }
    fn facts(&self, act: Act) -> Facts {
        let st = &self.st;
        let now = util::local_now();
        let name = if st.cfg.general.name.is_empty() { st.user.split_whitespace().next().unwrap_or_default() } else { &st.cfg.general.name };
        facts(st, act, smooth_core::date::minutes(now), smooth_core::date::Date::of(now), name)
    }
    /// Give MARTIN the first screen. Without the island there is no MARTIN, and nothing happens.
    pub fn raise_curtain(&mut self, act: Act) {
        if !self.has_martin() || self.game || self.stage.as_ref().is_some_and(|s| s.act == act && !s.leaving()) {
            return;
        }
        self.close(false);
        self.landing = false;
        let Some(s) = self.screens.first() else { return };
        let dock = s.orb_place();
        let (m, scale) = (s.m.clone(), s.scale);
        self.stage = None;
        let dress = Dress { pal: self.st.pal, motion: self.motion, wall: self.walls.get(&m.id).cloned() };
        match Stage::new(&self.gfx, act, &m, scale, dock, self.facts(act), dress) {
            Ok(mut s) => {
                s.trial = self.run.trial;
                if act == Act::Curtain && !s.trial {
                    let _ = std::fs::write(crate::guard::curtain(), "");
                }
                self.stage = Some(s);
                (self.st.staged, self.st.orb_out) = (act == Act::Talk, true);
                self.dirty |= crate::views::topic::PILL;
            }
            Err(e) => eprintln!("stage: {e}"),
        }
    }
    /// Lock the computer: with MARTIN's curtain, which only the PIN opens, or else at once.
    pub fn lock(&mut self) {
        // shortcut: the curtain covers only the first screen, give each its own when it is used with several
        if util::monitors().len() == 1 {
            self.raise_curtain(Act::Curtain);
        }
        if !self.stage.as_ref().is_some_and(|s| s.act == Act::Curtain) {
            util::session::lock();
        }
    }
    /// Move the stage on, and do what it asks for.
    pub fn play(&mut self, now: Instant) -> Option<Instant> {
        let act = self.stage.as_ref()?.act;

        let facts = self.facts(act);
        let s = self.stage.as_mut()?;
        s.facts = Facts { greeting: std::mem::take(&mut s.facts.greeting), ..facts };
        let next = s.tick(now);
        let (out, over, window) = (s.take(), s.finished(), s.hwnd);
        if s.leaving() && !self.landing {
            // The bar speaks for it again. That may move the island, so the orb sets out after it.
            (self.landing, self.st.staged) = (true, false);
            self.refresh(crate::views::topic::PILL);
            let dock = self.screens.first().and_then(|s| s.orb_place());
            if let Some(s) = self.stage.as_mut().filter(|s| s.act != Act::Curtain || s.passed) {
                s.land(dock);
            }
        }
        for o in out {
            match o {
                Out::Lock => lock(self.run.trial),
                Out::Ask(at) => {
                    let link = self.link.clone();
                    util::thread("sign in", move || link.send(crate::jobs::Msg::Door(at, util::session::verify(window, tr("Sign in")))));
                }
                Out::Listen => {
                    let _ = self.to.martin.send(smooth_core::martin::listen());
                }
                Out::Booted { talk } => {
                    let _ = self.to.martin.send(smooth_core::martin::booted(talk));
                }
            }
        }
        if over {
            // One orb goes and the other is there, in the same frame.
            self.st.orb_out = false;
            self.refresh(crate::views::topic::PILL);
            self.stage = None;
            return None;
        }
        next
    }
    /// The first start after signing in gets the boot finale, once.
    pub fn signed_in(&mut self) {
        let Some(at) = util::signed_in_at() else { return };
        let mark = crate::app::file("martin-boot.txt");
        let seen = std::fs::read_to_string(&mark).ok().and_then(|s| s.trim().parse::<i64>().ok());
        if !self.has_martin() || util::now() - at > FRESH || seen == Some(at) {
            return;
        }
        let _ = std::fs::write(mark, at.to_string());
        self.raise_curtain(Act::Boot);
    }
    /// The orb notices the pointer and moves by itself, as long as somebody could see it.
    pub fn liven(&mut self, bar: bool) {
        let on = self.has_martin() && (bar || self.stage.is_some()) && !self.game && !self.locked && !self.motion.reduced;
        if on != self.livens {
            self.livens = on;
            win::follow_pointer(self.host, on);
        }
        if !on {
            self.cancel(crate::app::Tick::Fidget);
        } else if !self.waiting(crate::app::Tick::Fidget) {
            self.after(crate::app::Tick::Fidget, 2500 + chance() as u64 % 6500);
        }
    }
    pub fn fidget(&mut self) {
        // Nobody is looking.
        if util::idle_seconds() > 120 {
            return;
        }
        let n = chance();
        let there = self.stage.as_ref().filter(|s| !s.leaving()).map(|s| &s.orb);
        for o in self.screens.iter().filter_map(|s| s.orb()).chain(there) {
            let _ = o.fidget(n);
        }
    }
    pub fn lean(&self) {
        let (x, y) = win::pointer();
        if let Some(s) = self.stage.as_ref().filter(|s| !s.leaving()) {
            let (o, cx, cy) = s.orb_at();
            let _ = o.lean(x as f32 - cx, y as f32 - cy);
        }
        for s in &self.screens {
            if let (Some(o), Some((cx, cy, _))) = (s.orb(), s.orb_place()) {
                let _ = o.lean(x as f32 - s.m.x as f32 - cx, y as f32 - s.m.y as f32 - cy);
            }
        }
    }
    /// See whether nobody is here.
    pub fn away(&mut self) {
        let idle = util::idle_seconds();
        // A video, a song or something in full screen is somebody being here.
        let busy = self.stage.is_some() || !self.covered.is_empty() || self.st.track.as_ref().is_some_and(|t| t.playing) || util::screen_in_use();
        if idle >= AWAY && !busy && !self.locked {
            self.raise_curtain(Act::Curtain);
        }
        self.after(crate::app::Tick::Away, (AWAY.saturating_sub(idle)).clamp(15, AWAY) as u64 * 1000);
    }
}

/// A number nobody expects.
fn chance() -> u32 {
    let t = std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).map_or(0, |d| d.subsec_nanos() / 100);
    let t = (t ^ t >> 13).wrapping_mul(0x9e37_79b1);
    (t ^ t >> 15).wrapping_mul(0x85eb_ca77) >> 3
}

const CLASS: PCWSTR = w!("SmoothStage");
/// The program behind the PIN dialog of Windows.
const ASKS: &str = r"C:\Windows\System32\CredentialUIBroker.exe";

fn window(act: Act, m: &Monitor) -> Result<isize> {
    static CLASS_MADE: std::sync::Once = std::sync::Once::new();
    unsafe {
        let hi = GetModuleHandleW(None)?;
        CLASS_MADE.call_once(|| {
            let wc = WNDCLASSW { lpfnWndProc: Some(proc), hInstance: hi.into(), lpszClassName: CLASS, hCursor: LoadCursorW(None, IDC_ARROW).unwrap_or_default(), ..Default::default() };
            RegisterClassW(&wc);
        });
        let mut ex = WS_EX_NOREDIRECTIONBITMAP | WS_EX_TOOLWINDOW | WS_EX_TOPMOST;
        if act == Act::Back {
            ex |= WS_EX_TRANSPARENT | WS_EX_LAYERED | WS_EX_NOACTIVATE;
        }
        // MARTIN looks for the curtain by its title, and does as little behind it as behind the lock of Windows.
        let title = if act == Act::Curtain { w!("MARTIN curtain") } else { w!("MARTIN") };
        let h = CreateWindowExW(ex, CLASS, title, WS_POPUP, m.x, m.y, m.w, m.h, None, None, Some(hi.into()), None)?;
        if act == Act::Back {
            let _ = SetLayeredWindowAttributes(h, COLORREF(0), 255, LWA_ALPHA);
        }
        // Covers the screen, but is not a program in full screen: notifications keep their sound.
        let _ = SetPropW(h, w!("NonRudeHWND"), Some(HANDLE(1 as _)));
        let on = BOOL(1);
        let _ = DwmSetWindowAttribute(h, DWMWA_USE_HOSTBACKDROPBRUSH, &on as *const _ as _, 4);
        let _ = ShowWindow(h, if act == Act::Back { SW_SHOWNOACTIVATE } else { SW_SHOW });
        Ok(id(h))
    }
}

/// A trial run beside the Windows taskbar only says so, or nobody could try the curtain twice.
fn lock(trial: bool) {
    if trial {
        let _ = std::fs::write(crate::app::file("martin-locked.txt"), util::now().to_string());
    } else {
        util::session::lock();
    }
}

/// From now on clicks go through to what is underneath.
fn click_through(h: isize) {
    unsafe {
        let w = hwnd(h);
        let ex = GetWindowLongW(w, GWL_EXSTYLE);
        SetWindowLongW(w, GWL_EXSTYLE, ex | (WS_EX_TRANSPARENT | WS_EX_LAYERED).0 as i32);
        let _ = SetLayeredWindowAttributes(w, COLORREF(0), 255, LWA_ALPHA);
    }
}

unsafe extern "system" fn proc(h: HWND, m: u32, w: WPARAM, l: LPARAM) -> LRESULT {
    unsafe {
        let mut p = POINT::default();
        let _ = GetCursorPos(&mut p);
        match m {
            WM_MOUSEMOVE => win::push(Ev::Stage(Sv::Move(p.x, p.y))),
            WM_LBUTTONDOWN | WM_RBUTTONDOWN => win::push(Ev::Stage(Sv::Click(p.x, p.y))),
            WM_KEYDOWN | WM_SYSKEYDOWN => win::push(Ev::Stage(Sv::Key(w.0 as u16))),
            WM_ACTIVATE => win::push(Ev::Stage(Sv::Active(w.0 & 0xffff != WA_INACTIVE as usize))),
            // Nothing closes it but itself.
            WM_SYSCOMMAND | WM_CLOSE | WM_CHAR | WM_SYSCHAR => {}
            _ => return DefWindowProcW(h, m, w, l),
        }
        LRESULT(0)
    }
}

fn facts(st: &crate::state::State, act: Act, minutes: i64, day: smooth_core::date::Date, name: &str) -> Facts {
    let m = st.martin.as_ref();
    Facts {
        clock: st.clock(minutes),
        date: i18n::capital(&i18n::long_date(day)),
        greeting: match act {
            Act::Boot => greeting(st),
            _ if name.is_empty() => tr("Welcome back").into(),
            _ => format!("{}, {name}", tr("Welcome back")),
        },
        playing: st.track.as_ref().filter(|t| t.playing).map(|t| (t.title.clone(), t.artist.clone())),
        cover: st.cover.as_ref().map(|c| c.1.clone()),
        battery: st.battery.as_ref().map(|b| (battery_glyph(b), b.percent, b.percent <= 15 && !b.plugged)),
        mood: martin_mood(st),
        heard: m.map_or(String::new(), |m| m.heard.clone()),
        reply: m.map_or(String::new(), |m| m.reply.clone()),
    }
}

/// `smooth --render stage-boot out.png` and friends: the stage in a picture, orb included.
pub fn render(gfx: &Rc<Gfx>, st: &mut crate::state::State, name: &str, out: &str, scale: f32) -> Option<Result<()>> {
    let (act, state, awake) = match name {
        "stage-boot" => (Act::Boot, "idle", false),
        "stage-back" => (Act::Back, "idle", false),
        "stage-talk" => (Act::Talk, "speaking", false),
        "stage-listen" => (Act::Talk, "listening", false),
        "stage-think" => (Act::Talk, "thinking", false),
        "stage-curtain" => (Act::Curtain, "idle", false),
        "stage-curtain-awake" => (Act::Curtain, "idle", true),
        _ => return None,
    };
    Some((|| {
        let (pw, ph) = (1920u32, 1080u32);
        let (w, h) = (pw as f32 / scale, ph as f32 / scale);
        st.martin = Some(smooth_core::martin::Martin {
            state: state.into(),
            heard: "What does my Friday look like?".into(),
            reply: "Most of Friday is free. You have the dentist at ten, and the espresso comparison is ready.".into(),
            ..Default::default()
        });
        let name = st.user.split(' ').next().unwrap_or("").to_string();
        let v = View { act, w, h, facts: facts(st, act, smooth_core::date::minutes(st.now), st.today(), &name), pal: st.pal, away: 300, over: false };
        let px = gfx.offscreen(pw, ph, scale, |p| {
            v.backdrop(st.desktops.values().next().map(|b| &**b), p);
            let core = v.core();
            orb::still(p, (core.cx(), core.cy()), core.w / (2.0 * orb::HALF), &st.pal, v.facts.mood);
            for &piece in pieces(act) {
                if piece == Piece::Prompt && !awake || piece == Piece::Status && awake {
                    continue;
                }
                p.inner(v.rect_of(piece), |p| v.paint(piece, p));
            }
        })?;
        smooth_platform::image::save_png(std::path::Path::new(out), &smooth_platform::image::Pixels { w: pw, h: ph, bgra: px })
    })())
}

#[cfg(test)]
mod tests {
    use super::*;

    fn view(act: Act, w: f32, h: f32) -> View {
        let facts = Facts { clock: "14:05".into(), date: String::new(), greeting: String::new(), playing: None, cover: None, battery: None, mood: Mood::Idle, heard: String::new(), reply: String::new() };
        View { act, w, h, facts, pal: Palette::new(true, Color::WHITE, 0.6), away: 0, over: false }
    }

    #[test]
    fn time_away_counts_in_minutes() {
        let mut v = view(Act::Curtain, 1920.0, 1080.0);
        assert_eq!(v.away_text(), "", "nobody has been away for less than a minute");
        v.away = 3 * 60 + 5;
        assert_eq!(v.away_text(), format!("Away for {}", i18n::span(180)));
    }
    /// On small and on large screens everything is on the screen, and nothing lies on the orb.
    #[test]
    fn everything_has_its_place() {
        for (w, h) in [(1280.0, 640.0), (1536.0, 864.0), (2560.0, 1440.0)] {
            for act in [Act::Boot, Act::Back, Act::Curtain, Act::Talk] {
                let v = view(act, w, h);
                let core = v.core();
                for &p in pieces(act) {
                    let r = v.rect_of(p);
                    assert!(r.x >= 0.0 && r.right() <= w && r.y >= 0.0 && r.bottom() <= h, "{act:?} {p:?} at {w}×{h}");
                    assert!(r.bottom() <= core.y + 24.0 || r.y >= core.bottom(), "{act:?} {p:?} lies on the orb at {w}×{h}");
                }
            }
        }
        let v = view(Act::Curtain, 1920.0, 1080.0);
        assert!(v.rect_of(Piece::Prompt).contains(v.button().cx(), v.button().cy()));
    }
}
