//! Mission control behind its panel: what is asked of MARTIN's daemon, and what comes back.
use crate::app::App;
use crate::state::*;
use crate::views::topic;
use smooth_core::edit::TextBox;
use smooth_core::i18n::tr;
use smooth_core::mission::{self as wire, News};
use std::time::{Duration, Instant};

/// Longer than a double click.
const SETTLE: Duration = Duration::from_millis(700);

impl App {
    fn to_martin(&self, line: String) {
        let _ = self.to.martin.send(line);
    }
    /// Have it ready for a look. The last one stays until the new one is here.
    pub fn open_mission(&mut self) {
        let m = &mut self.st.mission;
        (m.undo, m.sent, m.answering, m.asked, m.again) = (None, None, None, false, false);
        self.ask_mission();
        self.set_field(self.mission_field());
        if self.st.mission.desk == Desk::Memory {
            self.to_martin(wire::recall());
        }
    }
    /// Mission control, open at this page.
    fn show_page(&mut self, page: String) {
        self.open_mission();
        self.open(What::Mission, Some(self.here()), None);
        let m = &mut self.st.mission;
        (m.desk, m.page) = (Desk::More, Some(page));
        self.set_field(None);
        self.ask_mission();
    }
    /// Ask how things are: one question at a time, however often something changes.
    pub fn ask_mission(&mut self) {
        let menu = self.shown.menu.as_ref().is_some_and(|p| p.what == What::Menu(Menu::Martin));
        if self.panel() != Some(&What::Mission) && !menu {
            return;
        }
        let m = &mut self.st.mission;
        if m.asked {
            m.again = true;
        } else {
            m.asked = true;
            self.to_martin(wire::look());
        }
    }
    /// The field that is there on the open tab.
    pub fn mission_field(&self) -> Option<Field> {
        let m = &self.st.mission;
        match m.desk {
            Desk::Memory => Some(Field::Recall),
            Desk::Now if m.answering.is_some() => Some(Field::Reply),
            Desk::More if m.open_page().is_some_and(|p| !p.ask.is_empty()) => Some(Field::Page),
            _ => None,
        }
    }
    pub fn desk(&mut self, d: Desk) {
        let m = &mut self.st.mission;
        (m.desk, m.undo, m.answering, m.page, m.armed) = (d, None, None, None, None);
        self.set_field(self.mission_field());
        if d == Desk::Memory {
            self.to_martin(wire::recall());
        }
        self.dirty |= topic::VIEW | topic::MISSION;
    }
    pub fn mission(&mut self, n: News) {
        self.dirty |= topic::MISSION;
        let m = &mut self.st.mission;
        match n {
            News::All(mut all) => {
                m.asked = false;
                // What was there stays where it is, and what is new comes under it.
                let old: Vec<String> = m.all.iter().flat_map(|a| a.needs.iter().map(|n| n.id.clone())).collect();
                all.needs.sort_by_key(|n| old.iter().position(|o| *o == n.id).unwrap_or(usize::MAX));
                if !all.needs.iter().map(|n| &n.id).eq(&old) {
                    m.moved = Some(Instant::now());
                }
                // What was asked for may have been answered elsewhere since.
                if m.answering.as_ref().is_some_and(|(_, id)| !all.needs.iter().any(|n| n.id == *id)) {
                    m.answering = None;
                }
                (m.all, m.sent) = (Some(all), None);
                if m.open_page().is_none() {
                    m.page = None;
                }
                if self.panel() == Some(&What::Mission) && self.st.field == Some(Field::Reply) {
                    self.set_field(self.mission_field());
                }
                if std::mem::take(&mut self.st.mission.again) {
                    self.ask_mission();
                }
            }
            News::Memory(all) => m.memory = Some(all),
            News::Undo(u) => m.undo = (m.desk == Desk::Done && !u.files.is_empty()).then_some(u),
            News::Did { ok, text } => {
                if self.panel() != Some(&What::Mission) {
                    return;
                }
                if ok {
                    crate::uia::announce(self, &text);
                } else {
                    let name = crate::views::bar::martin_name(&self.st).to_string();
                    self.say(&name, &text);
                }
                self.ask_mission();
                if self.st.mission.desk == Desk::Memory {
                    self.to_martin(wire::recall());
                }
            }
            News::Stir => self.ask_mission(),
            News::Open(page) => self.show_page(page),
            News::Said(text) => {
                if !text.is_empty() {
                    let name = crate::views::bar::martin_name(&self.st).to_string();
                    self.say(&name, &text);
                }
            }
            News::Found { query, hits } => {
                if self.st.draft(Field::Search).trim() == query {
                    self.st.results.retain(|h| !matches!(h.act, Act::Found(_)));
                    self.st.results.extend(hits.iter().map(crate::search::found_hit));
                    crate::search::sort(&mut self.st.results);
                    self.dirty |= topic::SEARCH;
                }
            }
        }
    }
    pub fn press_mission(&mut self, p: Press) {
        self.dirty |= topic::MISSION;
        let m = &mut self.st.mission;
        let need = |id: &str| m.all.as_ref().and_then(|a| a.needs.iter().find(|n| n.id == id)).cloned();
        match p {
            Press::Allow(id, yes) => {
                let Some(n) = need(&id).filter(|_| !m.moved.is_some_and(|t| t.elapsed() < SETTLE)) else { return };
                m.sent = Some(id);
                self.to_martin(wire::allow(&n, yes));
            }
            Press::Answer(id) => {
                let Some(n) = need(&id) else { return };
                m.answering = Some((n.job, n.id));
                self.st.drafts.insert(Field::Reply, TextBox::default());
                self.set_field(Some(Field::Reply));
            }
            Press::Offer(id, what) => {
                m.sent = Some(id.clone());
                self.to_martin(wire::alert(&id, &what));
            }
            // It comes up where this panel is.
            Press::Show(id, over) => {
                self.to_martin(wire::show(&id, over));
                self.close(true);
            }
            Press::Watch(id, what) => {
                // The switch follows the finger; the answer puts it right if it has to.
                if let Some(w) = m.all.as_mut().and_then(|a| a.watches.iter_mut().find(|w| w.id == id)).filter(|_| what != "run") {
                    w.active = what == "resume";
                }
                self.to_martin(wire::watch(&id, what));
            }
            Press::Keep(id, what) => {
                if let Some(i) = m.memory.iter().flatten().find(|i| i.id == id) {
                    let line = wire::keep(i, what);
                    self.to_martin(line);
                }
            }
            Press::Undo(turn) => self.to_martin(wire::preview(&turn)),
            Press::PutBack => {
                if let Some(u) = m.undo.take() {
                    self.to_martin(wire::put_back(&u.token));
                }
            }
            Press::Leave => m.undo = None,
            Press::Go(page) => self.show_page(page),
            Press::Page(id) => {
                (m.page, m.armed) = (id, None);
                self.st.drafts.insert(Field::Page, TextBox::default());
                self.set_field(self.mission_field());
                self.dirty |= topic::VIEW | topic::EDIT;
            }
            Press::Line(row, action, sure) => {
                let Some(page) = m.page.clone() else { return };
                let this = (row, action);
                if sure && m.armed.as_ref() != Some(&this) {
                    m.armed = Some(this);
                    return;
                }
                m.armed = None;
                // A switch follows the finger; the answer puts it right if it has to.
                let line = m.all.as_mut().and_then(|a| a.pages.iter_mut().find(|p| p.id == page)).and_then(|p| p.lines.iter_mut().find(|l| l.id == this.0));
                if let Some(l) = line {
                    match &mut l.on {
                        Some(on) if this.1.is_empty() => *on = !*on,
                        _ if l.options.iter().any(|o| o.id == this.1) => l.value = this.1.clone(),
                        _ => {}
                    }
                }
                self.to_martin(wire::page(&page, &this.0, &this.1, ""));
            }
        }
    }
    /// What was written on the open page.
    pub fn tell_page(&mut self, text: &str) {
        if self.st.martin.is_none() {
            return self.say(tr("MARTIN is not running"), "");
        }
        let Some(page) = self.st.mission.page.clone() else { return };
        self.to_martin(wire::page(&page, "", "say", text));
        self.st.drafts.insert(Field::Page, TextBox::default());
        self.dirty |= topic::MISSION | topic::EDIT;
    }
    /// What was written for a job that asked.
    pub fn reply(&mut self, text: &str) {
        if self.st.martin.is_none() {
            return self.say(tr("MARTIN is not running"), "");
        }
        let Some((job, id)) = self.st.mission.answering.take() else { return };
        self.to_martin(wire::answer(&job, &id, text));
        self.st.mission.sent = Some(id);
        self.st.drafts.insert(Field::Reply, TextBox::default());
        self.set_field(None);
        self.dirty |= topic::MISSION | topic::EDIT;
    }
}
