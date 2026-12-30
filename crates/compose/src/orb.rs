//! MARTIN's orb: a ring with a dot in it. It is made of shapes, not of pictures, so it is as sharp
//! in the bar as in the middle of the screen and on its way between them. The compositor moves it.
//! While somebody is there the dot leans towards the pointer and now and then does something of
//! its own; between two such moments nothing runs.
use crate::gfx::Gfx;
use crate::glass::{fade, scale, span, ui_color, zoom};
use crate::painter::Painter;
use crate::parts::{glide, Wave};
use smooth_motion::Motion;
use smooth_shapes::color::{Color, Palette};
use smooth_shapes::rect;
use std::cell::Cell;
use std::time::Duration;
use windows::core::*;
use windows::UI::Composition::*;
use windows_numerics::{Vector2, Vector3};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Mood {
    /// Nobody there to answer.
    Offline,
    Idle,
    Listening,
    Thinking,
    Speaking,
}

/// From its middle to the edge of its visual, in units; in the bar a unit is a pixel at 100 %.
pub const HALF: f32 = 22.0;
const RING: (f32, f32) = (13.0, 2.5);
const CORE: f32 = 5.5;
const HALO: f32 = 17.0;
/// What it hears, in the ring.
const VOICE: (f32, f32) = (17.0, 16.0);
/// How much larger the dot is while something goes on.
const FULL: f32 = 1.27;
/// How far the dot goes to meet the pointer, and from how far away it still notices it.
const LEAN: f32 = 4.2;
pub const REACH: f32 = 130.0;

/// How visible the halo, ring, arc, dot and voice are.
fn pose(mood: Mood, turns: bool) -> [f32; 5] {
    match mood {
        Mood::Offline | Mood::Idle => [0.0, 1.0, 0.0, 1.0, 0.0],
        Mood::Listening => [0.22, 1.0, 0.0, 0.0, 1.0],
        Mood::Thinking if turns => [0.18, 0.0, 1.0, 1.0, 0.0],
        Mood::Thinking | Mood::Speaking => [0.18, 1.0, 0.0, 1.0, 0.0],
    }
}
fn full(mood: Mood) -> f32 {
    if matches!(mood, Mood::Thinking | Mood::Speaking) { FULL } else { 1.0 }
}
/// Where the dot goes for a pointer this far from the middle: along when it is close, less and
/// less the farther it is.
fn pull(x: f32, y: f32) -> (f32, f32) {
    let d = x.hypot(y);
    if d < 0.5 || d > REACH {
        return (0.0, 0.0);
    }
    let far = 1.0 - d / REACH;
    let by = (d * 0.35).min(LEAN * far * (2.0 - far));
    (x / d * by, y / d * by)
}
/// The voice runs from the middle to both sides.
fn bars(l: [f32; 3]) -> [f32; 5] {
    [l[2] * 0.6, l[1] * 0.82, l[0], l[1] * 0.82, l[2] * 0.6]
}

pub struct Orb {
    pub visual: ContainerVisual,
    /// The ring and what goes with it, and the dot with the voice. The dot leans farther.
    hull: ContainerVisual,
    eye: ContainerVisual,
    halo: ShapeVisual,
    ring: ShapeVisual,
    /// A part of the ring, going round while it thinks.
    arc: ShapeVisual,
    core: ShapeVisual,
    dot: CompositionRoundedRectangleGeometry,
    voice: Wave,
    ink: CompositionColorBrush,
    inks: (Color, Color),
    unit: f32,
    mood: Cell<Mood>,
    heard: Cell<[f32; 3]>,
    leans: Cell<(f32, f32)>,
    motion: Motion,
}

impl Orb {
    /// `unit`: physical pixels to a unit.
    pub fn new(gfx: &Gfx, unit: f32, c: &Palette, mood: Mood, motion: Motion) -> Result<Orb> {
        let k = &gfx.compositor;
        let side = 2.0 * HALF * unit;
        let (size, middle) = (Vector2 { X: side, Y: side }, Vector3 { X: side / 2.0, Y: side / 2.0, Z: 0.0 });
        let group = |into: Option<&ContainerVisual>| -> Result<ContainerVisual> {
            let v = k.CreateContainerVisual()?;
            v.SetSize(size)?;
            v.SetCenterPoint(middle)?;
            into.map_or(Ok(()), |i| i.Children()?.InsertAtTop(&v))?;
            Ok(v)
        };
        let visual = group(None)?;
        let (hull, eye) = (group(Some(&visual))?, group(Some(&visual))?);
        let inks = (c.accent, c.dim);
        let ink = k.CreateColorBrushWithColor(ui_color(if mood == Mood::Offline { c.dim } else { c.accent }))?;
        let track = k.CreateColorBrushWithColor(ui_color(c.track))?;
        let part = |into: &ContainerVisual| -> Result<ShapeVisual> {
            let v = k.CreateShapeVisual()?;
            v.SetSize(size)?;
            v.SetCenterPoint(middle)?;
            into.Children()?.InsertAtTop(&v)?;
            Ok(v)
        };
        // A circle, filled or as a line of which only `part` is drawn.
        let circle = |v: &ShapeVisual, radius: f32, line: Option<f32>, ink: &CompositionColorBrush| -> Result<()> {
            let g = k.CreateEllipseGeometry()?;
            g.SetCenter(Vector2 { X: side / 2.0, Y: side / 2.0 })?;
            g.SetRadius(Vector2 { X: radius * unit, Y: radius * unit })?;
            let s = k.CreateSpriteShapeWithGeometry(&g)?;
            match line {
                Some(much) => {
                    g.SetTrimEnd(much)?;
                    s.SetStrokeThickness(RING.1 * unit)?;
                    s.SetStrokeStartCap(CompositionStrokeCap::Round)?;
                    s.SetStrokeEndCap(CompositionStrokeCap::Round)?;
                    s.SetStrokeBrush(ink)?;
                }
                None => s.SetFillBrush(ink)?,
            }
            v.Shapes()?.Append(&s)
        };
        let halo = part(&hull)?;
        circle(&halo, HALO, None, &ink)?;
        let ring = part(&hull)?;
        circle(&ring, RING.0, Some(1.0), &ink)?;
        let arc = part(&hull)?;
        circle(&arc, RING.0, Some(1.0), &track)?;
        circle(&arc, RING.0, Some(0.3), &ink)?;
        let core = part(&eye)?;
        let dot = k.CreateRoundedRectangleGeometry()?;
        let r = CORE * unit;
        dot.SetSize(Vector2 { X: 2.0 * r, Y: 2.0 * r })?;
        dot.SetOffset(Vector2 { X: side / 2.0 - r, Y: side / 2.0 - r })?;
        dot.SetCornerRadius(Vector2 { X: r, Y: r })?;
        let s = k.CreateSpriteShapeWithGeometry(&dot)?;
        s.SetFillBrush(&ink)?;
        core.Shapes()?.Append(&s)?;
        let (w, h) = (VOICE.0 * unit, VOICE.1 * unit);
        let voice = Wave::new(gfx, rect((side - w) / 2.0, (side - h) / 2.0, w, h), c.accent)?;
        voice.visual.SetCenterPoint(Vector3 { X: w / 2.0, Y: h / 2.0, Z: 0.0 })?;
        eye.Children()?.InsertAtTop(&voice.visual)?;
        let o = Orb { visual, hull, eye, halo, ring, arc, core, dot, voice, ink, inks, unit, mood: Cell::new(mood), heard: Cell::default(), leans: Cell::default(), motion };
        // It is there at once, doing what it does.
        for (v, k) in o.parts()?.iter().zip(pose(mood, o.turns(mood))) {
            v.SetOpacity(k)?;
        }
        o.core.SetScale(Vector3 { X: full(mood), Y: full(mood), Z: 1.0 })?;
        o.turn(mood)?;
        Ok(o)
    }
    fn parts(&self) -> Result<[Visual; 5]> {
        Ok([self.halo.cast()?, self.ring.cast()?, self.arc.cast()?, self.core.cast()?, self.voice.visual.cast()?])
    }
    fn turns(&self, mood: Mood) -> bool {
        mood == Mood::Thinking && !self.motion.reduced
    }
    fn turn(&self, mood: Mood) -> Result<()> {
        let name = h!("RotationAngleInDegrees");
        if !self.turns(mood) {
            return self.arc.StopAnimation(name);
        }
        let c = self.visual.Compositor()?;
        let a = c.CreateScalarKeyFrameAnimation()?;
        a.InsertKeyFrame(0.0, 0.0)?;
        a.InsertKeyFrameWithEasingFunction(1.0, 360.0, &c.CreateLinearEasingFunction()?)?;
        a.SetDuration(span(Duration::from_millis(1100)))?;
        a.SetIterationBehavior(AnimationIterationBehavior::Forever)?;
        self.arc.StartAnimation(name, &a)
    }
    pub fn mood(&self) -> Mood {
        self.mood.get()
    }
    pub fn set(&self, mood: Mood) -> Result<()> {
        let was = self.mood.replace(mood);
        if was == mood {
            return Ok(());
        }
        let m = self.motion;
        self.ink.SetColor(ui_color(if mood == Mood::Offline { self.inks.1 } else { self.inks.0 }))?;
        for (v, k) in self.parts()?.iter().zip(pose(mood, self.turns(mood))) {
            fade(v, None, k, m.content_in(), Duration::ZERO)?;
        }
        // The dot opens into the voice, and the voice closes into the dot.
        let hears = mood == Mood::Listening;
        scale(&self.core, None, if hears { 0.5 } else { full(mood) }, m.bounce(), Duration::ZERO)?;
        scale(&self.halo, None, 1.0, m.bounce(), Duration::ZERO)?;
        scale(&self.ring, None, 1.0, m.bounce(), Duration::ZERO)?;
        if hears {
            self.heard.set([0.0; 3]);
            self.voice.set(&[0.0; 5], Duration::from_millis(1))?;
            scale(&self.voice.visual, Some(0.4), 1.0, m.bounce(), Duration::ZERO)?;
        }
        self.turn(mood)
    }
    /// How loud it is, or whoever it listens to: 0–1.
    pub fn level(&self, v: f32) -> Result<()> {
        let v = v.clamp(0.0, 1.0);
        let time = Duration::from_millis(80);
        match self.mood.get() {
            Mood::Listening => {
                // Quiet voices show as well.
                let v = v.powf(0.6);
                let [a, b, _] = self.heard.get();
                self.heard.set([v, a, b]);
                self.voice.set(&bars(self.heard.get()), time)?;
                if self.motion.reduced {
                    return Ok(());
                }
                zoom(&self.halo, None, 1.0 + 0.28 * v, time)?;
                zoom(&self.ring, None, 1.0 + 0.07 * v, time)
            }
            Mood::Speaking if !self.motion.reduced => {
                zoom(&self.core, None, FULL - 0.12 + 0.4 * v, time)?;
                zoom(&self.halo, None, 1.0 + 0.28 * v, time)
            }
            _ => Ok(()),
        }
    }
    /// It feels a touch.
    pub fn nudge(&self) -> Result<()> {
        scale(&self.visual, Some(0.9), 1.0, self.motion.bounce(), Duration::ZERO)
    }
    /// The pointer is at `x`, `y` from its middle, in physical pixels.
    pub fn lean(&self, x: f32, y: f32) -> Result<()> {
        let Some(s) = self.motion.panel().filter(|_| !self.motion.reduced) else { return Ok(()) };
        let to = pull(x / self.unit, y / self.unit);
        if self.leans.replace(to) == to {
            return Ok(());
        }
        let (x, y) = (to.0 * self.unit, to.1 * self.unit);
        glide(&self.eye, x, y, Some(s))?;
        glide(&self.hull, x * 0.3, y * 0.3, Some(s))
    }
    /// Something it does for no reason; `n` decides what. Only while it rests.
    pub fn fidget(&self, n: u32) -> Result<()> {
        if self.mood.get() != Mood::Idle || self.motion.hop().is_zero() {
            return Ok(());
        }
        let c = self.visual.Compositor()?;
        let soft = c.CreateCubicBezierEasingFunction(Vector2 { X: 0.4, Y: 0.0 }, Vector2 { X: 0.2, Y: 1.0 })?;
        let play = |name: &HSTRING, keys: &[(f32, f32)], ms: u64, times: i32| -> Result<()> {
            let a = c.CreateScalarKeyFrameAnimation()?;
            for (t, v) in keys {
                a.InsertKeyFrameWithEasingFunction(*t, *v, &soft)?;
            }
            a.SetDuration(span(Duration::from_millis(ms)))?;
            a.SetIterationCount(times)?;
            self.core.StartAnimation(name, &a)
        };
        let (wide, tall) = (h!("Scale.X"), h!("Scale.Y"));
        match n % 6 {
            // It blinks, once or twice.
            k @ 0..=2 => {
                let times = if k == 2 { 2 } else { 1 };
                play(tall, &[(0.0, 1.0), (0.42, 0.1), (0.55, 0.1), (1.0, 1.0)], 230, times)?;
                play(wide, &[(0.0, 1.0), (0.42, 1.22), (0.55, 1.22), (1.0, 1.0)], 230, times)
            }
            // It looks around.
            3 => {
                let a = (n / 6 % 12) as f32 * std::f32::consts::TAU / 12.0;
                let (x, y) = (a.cos() * 3.6 * self.unit, a.sin() * 2.6 * self.unit);
                play(h!("Offset.X"), &[(0.0, 0.0), (0.14, x), (0.46, x), (0.62, -x * 0.8), (0.86, -x * 0.8), (1.0, 0.0)], 1900, 1)?;
                play(h!("Offset.Y"), &[(0.0, 0.0), (0.14, y), (0.46, y), (0.62, y * 0.2), (0.86, y * 0.2), (1.0, 0.0)], 1900, 1)
            }
            // It becomes a square, turns over, and is a dot again.
            4 => {
                let r = CORE * self.unit;
                let a = c.CreateVector2KeyFrameAnimation()?;
                for (t, k) in [(0.0, 1.0), (0.3, 0.3), (0.7, 0.3), (1.0, 1.0)] {
                    a.InsertKeyFrameWithEasingFunction(t, Vector2 { X: r * k, Y: r * k }, &soft)?;
                }
                a.SetDuration(span(Duration::from_millis(1300)))?;
                self.dot.StartAnimation(h!("CornerRadius"), &a)?;
                play(h!("RotationAngleInDegrees"), &[(0.0, 0.0), (0.2, 0.0), (0.8, 180.0), (1.0, 180.0)], 1300, 1)
            }
            // It wobbles like a drop.
            _ => {
                play(wide, &[(0.0, 1.0), (0.2, 1.42), (0.45, 0.76), (0.7, 1.12), (1.0, 1.0)], 950, 1)?;
                play(tall, &[(0.0, 1.0), (0.2, 0.7), (0.45, 1.3), (0.7, 0.92), (1.0, 1.0)], 950, 1)
            }
        }
    }
}

/// The same as a picture, `unit` to a unit.
pub fn still(p: &Painter, (x, y): (f32, f32), unit: f32, c: &Palette, mood: Mood) {
    let col = if mood == Mood::Offline { c.dim } else { c.accent };
    let [halo, _, arc, core, voice] = pose(mood, true);
    if halo > 0.0 {
        p.circle(x, y, HALO * unit, col.alpha(halo));
    }
    p.ring(x, y, RING.0 * unit, RING.1 * unit, if arc > 0.0 { 0.3 } else { 1.0 }, col, c.track);
    if core > 0.0 {
        p.circle(x, y, CORE * unit * full(mood), col);
    }
    if voice > 0.0 {
        let (step, w) = (VOICE.0 * unit / 5.0, VOICE.0 * unit / 5.0 * 0.62);
        for (i, v) in bars([0.9, 0.6, 0.7]).iter().enumerate() {
            let h = w + (VOICE.1 * unit - w) * v;
            p.fill(rect(x + (i as f32 - 2.0) * step - w / 2.0, y - h / 2.0, w, h), w / 2.0, col);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// The dot stays inside its ring, goes the way the pointer is, and lets go of it far away.
    #[test]
    fn the_dot_leans_but_stays_in_its_ring() {
        let room = RING.0 - RING.1 / 2.0 - CORE * FULL;
        for d in 0..200 {
            let (x, y) = pull(d as f32 * 0.6, d as f32 * -0.8);
            assert!(x.hypot(y) <= room, "{d}");
            assert!(x >= 0.0 && y <= 0.0, "{d}");
        }
        assert!(pull(20.0, 0.0).0 > 3.0);
        assert_eq!(pull(REACH + 1.0, 0.0), (0.0, 0.0));
        assert!(pull(REACH - 1.0, 0.0).0 < 0.2, "it lets go softly");
    }
    #[test]
    fn a_voice_runs_outwards() {
        assert_eq!(bars([1.0, 0.0, 0.0]), [0.0, 0.0, 1.0, 0.0, 0.0]);
        assert!(bars([0.0, 1.0, 0.0])[1] > 0.5);
    }
}
