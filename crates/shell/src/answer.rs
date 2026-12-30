//! MARTIN's answers, from its daemon to the panel next to the bar. It opens by itself, so it leaves
//! the keyboard where it is, and it stays until it is put away.
use crate::app::App;
use crate::jobs::Msg;
use crate::overlay::{Panel, Slot};
use crate::state::What;
use crate::views::answer::Scene;
use crate::views::topic;
use crate::win;
use smooth_compose::Bitmap;
use smooth_core::config::Island;
use smooth_core::martin::{self, Shows};
use smooth_platform::util;
use smooth_platform::{image, wins};
use std::time::Instant;
use windows::Win32::UI::Input::KeyboardAndMouse::*;

/// Pictures by where they are, as they were read; `None` when that failed.
pub type Read = Vec<(String, Option<image::Pixels>)>;

/// What was asked for last; what is shown is part of the state.
#[derive(Default)]
pub struct Answers {
    /// Counts what was asked for, so that a slow one does not replace a newer one.
    asked: u64,
    last: Shows,
    /// The user put this one away; the daemon may still speak of it for a moment.
    away: Option<String>,
    /// The screen it is on.
    on: isize,
    /// When it last changed.
    since: Option<Instant>,
}

impl App {
    /// MARTIN has something to show, or has nothing to show any more.
    pub fn show_answer(&mut self, s: Shows) {
        let all = &mut self.answers;
        if s.artifact.as_ref().map(|a| &a.id) != all.away.as_ref() {
            all.away = None;
        }
        if all.away.is_some() || s == all.last {
            return;
        }
        let picked = s.artifact == all.last.artifact;
        all.last = s.clone();
        if picked && self.st.answer.is_some() {
            return self.chosen(s.choice);
        }
        all.asked += 1;
        let n = all.asked;
        let Some(of) = &s.artifact else {
            self.st.answer = None;
            self.dirty |= topic::ANSWER | topic::VIEW;
            return;
        };
        if !self.has_martin() || self.game {
            return;
        }
        let known = self.st.answer.as_ref().filter(|a| a.of.id == of.id).map(|a| &a.pictures);
        let mut files: Vec<String> = of.pictures().into_iter().filter(|f| known.is_none_or(|k| !k.contains_key(*f))).map(String::from).collect();
        files.sort();
        files.dedup();
        if files.is_empty() {
            return self.answer_ready(n, vec![]);
        }
        let link = self.link.clone();
        util::thread("answer", move || {
            let read = files.into_iter().map(|f| (image::load(&f, 1400).ok(), f)).map(|(p, f)| (f, p)).collect();
            link.send(Msg::Answer(n, read));
        });
    }
    /// Its pictures are here.
    pub fn answer_ready(&mut self, n: u64, read: Read) {
        let Some(of) = self.answers.last.artifact.clone().filter(|_| n == self.answers.asked) else { return };
        let choice = self.answers.last.choice;
        let now = util::local_now();
        let same = self.st.answer.take().filter(|a| a.of.id == of.id);
        if same.is_none() {
            self.answers.on = self.here();
            // It has something to show, so it makes room.
            if let Some(s) = self.stage.as_mut().filter(|s| s.act == crate::stage::Act::Talk) {
                s.leave();
            }
            crate::uia::announce(self, &of.title);
        }
        let before = same.as_ref().map(|a| a.of.blocks.clone()).unwrap_or_default();
        let mut scene = Scene { of, choice, now, before, ..same.unwrap_or(Scene { born: now, ..Default::default() }) };
        scene.flow = 1.0;
        if !self.motion.reduced && scene.flows() {
            scene.flow = 0.0;
            self.answers.since = Some(Instant::now());
            self.later(crate::app::Tick::Flow, 16);
        }
        scene.pictures.extend(read.into_iter().filter_map(|(f, p)| p.map(|p| (f, Bitmap::new(p.w, p.h, p.bgra)))));
        self.st.answer = Some(scene);
        self.dirty |= topic::ANSWER | topic::VIEW;
    }
    /// What changed in it glides to where it belongs.
    pub fn flow(&mut self) {
        let part = self.answers.since.map_or(1.0, |t| t.elapsed().as_secs_f32() / 0.45).min(1.0);
        let Some(a) = self.st.answer.as_mut().filter(|a| a.flow < 1.0) else { return };
        a.flow = part * part * (3.0 - 2.0 * part);
        self.dirty |= topic::ANSWER;
        if part < 1.0 {
            self.after(crate::app::Tick::Flow, 16);
        }
    }
    pub fn chosen(&mut self, choice: Option<usize>) {
        self.answers.last.choice = choice;
        if let Some(a) = self.st.answer.as_mut().filter(|a| a.choice != choice) {
            a.choice = choice;
            self.dirty |= topic::ANSWER;
        }
    }
    /// Picked by hand; the daemon hears of it.
    pub fn choose_answer(&mut self, i: usize) {
        if self.st.answer.as_ref().is_some_and(|a| i < a.of.choices()) {
            let _ = self.to.martin.send(martin::choose(i));
            self.chosen(Some(i));
        }
    }
    pub fn put_away(&mut self) {
        self.st.answer = None;
        self.answers.away = self.answers.last.artifact.take().map(|a| a.id);
        let _ = self.to.martin.send(martin::put_away());
        self.dirty |= topic::ANSWER | topic::VIEW;
        self.later(crate::app::Tick::Trim, 5000);
        // The keyboard goes back to whoever had it, unless another panel uses it.
        let mine = wins::foreground();
        if self.shown.panel.is_none() && self.before != 0 && self.screens.iter().any(|s| s.input == mine) {
            if wins::exists(self.before) {
                wins::activate(self.before);
            }
            self.before = 0;
        }
    }
    /// Where the answer hangs, as long as it has a screen to itself.
    pub fn answer_panel(&self, covered: impl Fn(isize) -> bool) -> Option<Panel> {
        self.st.answer.as_ref()?;
        let s = self.screen(self.answers.on).or(self.screens.first()).filter(|s| !self.game && !covered(s.m.id))?;
        let from = s.island(Island::Martin).or_else(|| s.island(Island::Pill)).unwrap_or_default();
        Some(Panel { what: What::Answer, monitor: s.m.id, from })
    }
    /// By voice or from the keyboard: so many pages down.
    pub fn turn(&mut self, pages: f32) {
        for s in &mut self.screens {
            let _ = s.with(&self.st, self.motion, Slot::Answer, |cx, s| {
                let page = s.page.out.body.map_or(0.0, |b| b.0.h);
                s.page.scroll(cx, &What::Answer, pages * page * 0.8)
            });
        }
    }
    /// The keys of an answer that has the keyboard, after a click on it.
    pub fn answer_key(&mut self, k: VIRTUAL_KEY) -> bool {
        if self.shown.answer.is_none() || self.shown.panel.is_some() || self.shown.menu.is_some() {
            return false;
        }
        match k {
            VK_ESCAPE => self.put_away(),
            VK_DOWN => self.turn(0.16),
            VK_UP => self.turn(-0.16),
            VK_NEXT => self.turn(1.0),
            VK_PRIOR => self.turn(-1.0),
            VK_HOME => self.turn(-1e4),
            VK_END => self.turn(1e4),
            VIRTUAL_KEY(n @ (0x31..=0x39 | 0x61..=0x69)) if !win::held(VK_CONTROL) => self.choose_answer((n & 0xf) as usize - 1),
            _ => return false,
        }
        true
    }
}
