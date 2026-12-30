//! An aurora: what is behind it goes out of focus where it hangs and stays as it is everywhere
//! else, and soft lights drift through it. It lives only as long as it is looked at.
use crate::effect::Effect;
use crate::gfx::{Gfx, Layer};
use smooth_motion::Motion;
use smooth_shapes::color::{Color, Palette};
use smooth_shapes::Rect;
use std::cell::{Cell, RefCell};
use std::rc::Rc;
use std::time::Duration;
use windows::core::*;
use windows::Graphics::Effects::IGraphicsEffectSource;
use windows::UI::Composition::*;
use windows_numerics::{Vector2, Vector3};

/// How often it is moved. The one thing here that the compositor does not move on its own: as long
/// as any animation runs it works out everything out of focus again for every frame, which takes
/// half of a weak graphics chip. The lights are too slow and too soft for anybody to see the steps.
pub const STEP: Duration = Duration::from_millis(50);

pub struct Aurora {
    pub visual: ContainerVisual,
    lights: ContainerVisual,
    each: Vec<Layer>,
    size: (f32, f32),
    /// How loud it is, and how much of that shows.
    loud: Cell<f32>,
    seen: Cell<f32>,
    motion: Motion,
    _kept: [Layer; 2],
}

type Pair = (f32, f32);
/// Its lights: where each hangs and how large it is, both as parts of the whole; how far it drifts;
/// how long it takes to the side and up, in seconds; and how far its colour is from the accent.
const LIGHTS: [(Pair, Pair, Pair, Pair, f32); 4] = [
    ((0.27, 0.42), (0.62, 0.74), (0.13, 0.08), (7.0, 5.0), 0.0),
    ((0.74, 0.38), (0.58, 0.66), (-0.14, 0.10), (9.0, 6.5), 32.0),
    ((0.52, 0.70), (0.72, 0.52), (0.16, -0.07), (11.0, 7.5), -36.0),
    ((0.50, 0.24), (0.46, 0.44), (-0.10, 0.09), (8.0, 5.5), 14.0),
];

/// What is behind, in richer colours, where there is some of the form. Made once: the compositor
/// needs a moment for it, and that moment would be missing in the flight of the orb.
pub fn haze(c: &Compositor, dark: bool) -> Result<CompositionEffectFactory> {
    thread_local!(static MADE: RefCell<Option<(bool, CompositionEffectFactory)>> = const { RefCell::new(None) });
    if let Some((_, f)) = MADE.with_borrow(|m| m.clone()).filter(|m| m.0 == dark) {
        return Ok(f);
    }
    let source = |n: &HSTRING| CompositionEffectSourceParameter::Create(n)?.cast::<IGraphicsEffectSource>();
    let fx = Effect::masked(Effect::saturation(source(h!("behind"))?, if dark { 1.5 } else { 1.3 }).cast()?, source(h!("form"))?);
    let f = c.CreateEffectFactory(&fx)?;
    MADE.set(Some((dark, f.clone())));
    Ok(f)
}

impl Aurora {
    /// `r`: where it hangs, in physical pixels.
    pub fn new(gfx: &Rc<Gfx>, r: Rect, pal: &Palette, motion: Motion) -> Result<Aurora> {
        let c = &gfx.compositor;
        let size = Vector2 { X: r.w, Y: r.h };
        let group = || -> Result<ContainerVisual> {
            let v = c.CreateContainerVisual()?;
            v.SetSize(size)?;
            v.SetCenterPoint(Vector3 { X: r.w / 2.0, Y: r.h / 2.0, Z: 0.0 })?;
            Ok(v)
        };
        let visual = group()?;
        visual.SetOffset(Vector3 { X: r.x, Y: r.y, Z: 0.0 })?;
        let lights = group()?;
        // Every glow is a small picture, stretched: working it out for each pixel of each frame is
        // too much for a weak graphics chip.
        let glow = |w: f32, h: f32, col: Color, flat: f32| -> Result<Layer> {
            let l = gfx.layer()?;
            l.paint(192.0, 192.0, 1.0, |p| p.glow(p.area(), flat, col))?;
            l.stretch()?;
            l.visual.SetSize(Vector2 { X: w, Y: h })?;
            Ok(l)
        };
        // The form of what is out of focus.
        let form = glow(1.0, 1.0, Color::WHITE, 0.45)?;
        // One haze only: every further one costs a weak graphics chip a tenth of its time.
        let b = haze(c, pal.dark)?.CreateBrush()?;
        b.SetSourceParameter(h!("behind"), &c.CreateHostBackdropBrush()?)?;
        b.SetSourceParameter(h!("form"), form.brush())?;
        let soft = c.CreateSpriteVisual()?;
        soft.SetSize(size)?;
        soft.SetBrush(&b)?;
        let kids = visual.Children()?;
        kids.InsertAtTop(&soft)?;
        let (hue, s, l) = pal.accent.hsl();
        let mut each = vec![];
        for (_, (w, h), _, _, turn) in LIGHTS {
            let (w, h) = (w * r.w, h * r.h);
            let light = glow(w, h, Color::from_hsl(hue + turn, s, l).alpha(if pal.dark { 0.6 } else { 0.5 }), 0.0)?;
            lights.Children()?.InsertAtTop(&light.visual)?;
            each.push(light);
        }
        kids.InsertAtTop(&lights)?;
        // Words are read on the colour of the glass.
        let ground = glow(r.w * 0.86, r.h * 0.9, pal.solid.alpha(0.86), 0.0)?;
        ground.visual.SetOffset(Vector3 { X: r.w * 0.07, Y: r.h * 0.05, Z: 0.0 })?;
        kids.InsertAtTop(&ground.visual)?;
        let a = Aurora { visual, lights, each, size: (r.w, r.h), loud: Cell::default(), seen: Cell::default(), motion, _kept: [form, ground] };
        a.step(0.0)?;
        Ok(a)
    }
    /// Move it to where it is `t` seconds after it came.
    pub fn step(&self, t: f32) -> Result<()> {
        let t = if self.motion.reduced { 0.0 } else { t };
        let (rw, rh) = self.size;
        // To one side and back.
        let sway = |seconds: f32| (1.0 - (t * std::f32::consts::PI / seconds).cos()) / 2.0;
        for (v, ((x, y), (w, h), (dx, dy), (tx, ty), _)) in self.each.iter().zip(LIGHTS) {
            v.visual.SetOffset(Vector3 { X: (x - w / 2.0 + dx * sway(tx)) * rw, Y: (y - h / 2.0 + dy * sway(ty)) * rh, Z: 0.0 })?;
        }
        // A voice makes it brighter and larger, quickly up and slowly down.
        let (was, to) = (self.seen.get(), self.loud.get());
        let v = was + (to - was) * if to > was { 0.6 } else { 0.25 };
        self.seen.set(v);
        self.lights.SetOpacity(0.8 + 0.2 * v)?;
        self.lights.SetScale(Vector3 { X: 1.0 + 0.16 * v, Y: 1.0 + 0.16 * v, Z: 1.0 })
    }
    /// A voice, 0–1; it shows with the next step.
    pub fn level(&self, v: f32) {
        self.loud.set(if self.motion.reduced { 0.0 } else { v.clamp(0.0, 1.0).powf(0.6) });
    }
}
