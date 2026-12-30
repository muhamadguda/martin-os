//! Counts the frames that reach the screen while the talk stage comes and goes: `frames <smooth.exe>`.
use std::time::{Duration, Instant};
use windows::core::*;
use windows::Win32::Foundation::HMODULE;
use windows::Win32::Graphics::{Direct3D::*, Direct3D11::*, Dxgi::*};
use windows::Win32::System::Performance::*;
use windows::Win32::UI::WindowsAndMessaging::*;
fn main() -> Result<()> {
    unsafe {
        let exe = std::env::args().nth(1).unwrap();
        let mut dev = None;
        D3D11CreateDevice(None, D3D_DRIVER_TYPE_HARDWARE, HMODULE::default(), Default::default(), None, D3D11_SDK_VERSION, Some(&mut dev), None, None)?;
        let dev = dev.unwrap();
        let ad = dev.cast::<IDXGIDevice>()?.GetAdapter()?;
        println!("{}", String::from_utf16_lossy(&ad.GetDesc()?.Description).trim_end_matches('\0'));
        let dup = ad.EnumOutputs(0)?.cast::<IDXGIOutput1>()?.DuplicateOutput(&dev)?;
        let m = dup.GetDesc().ModeDesc.RefreshRate;
        println!("screen {} Hz", m.Numerator as f32 / m.Denominator.max(1) as f32);
        let mut hz = 0;
        QueryPerformanceFrequency(&mut hz)?;
        std::process::Command::new(&exe).args(["--martin", "talk"]).status().unwrap();
        let (mut q0, t0) = (0, Instant::now());
        QueryPerformanceCounter(&mut q0)?;
        let track = std::env::args().nth(2).is_some();
        let ink: Vec<i32> = std::env::args().nth(2).unwrap_or("0,0,0".into()).split(',').map(|v| v.parse().unwrap()).collect();
        let ink = (ink[0], ink[1], ink[2]);
        let (mut copy, mut size, mut path) = (None::<ID3D11Texture2D>, (0, 0), vec![]);
        let (mut at, mut gone) = (vec![], None);
        while t0.elapsed() < Duration::from_secs(9) && gone.is_none_or(|g: Instant| g.elapsed() < Duration::from_millis(200)) {
            let (mut i, mut r) = (DXGI_OUTDUPL_FRAME_INFO::default(), None);
            if dup.AcquireNextFrame(50, &mut i, &mut r).is_ok() {
                if i.LastPresentTime != 0 {
                    if let Some(t) = r.as_ref().and_then(|r| r.cast::<ID3D11Texture2D>().ok()).filter(|_| track) {
                        let cx = dev.GetImmediateContext()?;
                        if copy.is_none() {
                            let mut d = D3D11_TEXTURE2D_DESC::default();
                            t.GetDesc(&mut d);
                            (d.Usage, d.BindFlags, d.CPUAccessFlags, d.MiscFlags) = (D3D11_USAGE_STAGING, 0, D3D11_CPU_ACCESS_READ.0 as u32, 0);
                            size = (d.Width as usize, d.Height as usize);
                            dev.CreateTexture2D(&d, None, Some(&mut copy))?;
                        }
                        let c = copy.as_ref().unwrap();
                        cx.CopyResource(c, &t);
                        let mut map = D3D11_MAPPED_SUBRESOURCE::default();
                        cx.Map(c, 0, D3D11_MAP_READ, 0, Some(&mut map))?;
                        let (mut l, mut rr, mut tp, mut b) = (size.0, 0, size.1, 0);
                        for y in (size.1 / 3..size.1).step_by(2) {
                            let row = std::slice::from_raw_parts((map.pData as *const u8).add(y * map.RowPitch as usize), size.0 * 4);
                            // The orb flies between the middle and its island; nothing else there has its colour.
                            for x in size.0 * 44 / 100..size.0 * 645 / 1000 {
                                let q = &row[x * 4..];
                                if (q[0] as i32 - ink.2).abs() < 9 && (q[1] as i32 - ink.1).abs() < 9 && (q[2] as i32 - ink.0).abs() < 9 {
                                    (l, rr, tp, b) = (l.min(x), rr.max(x), tp.min(y), b.max(y));
                                }
                            }
                        }
                        cx.Unmap(c, 0);
                        if rr > l {
                            path.push(((i.LastPresentTime - q0) as f32 / hz as f32, (l + rr) / 2, (tp + b) / 2, rr - l));
                        }
                    }
                    at.push(((i.LastPresentTime - q0) as f32 / hz as f32, i.AccumulatedFrames));
                }
                let _ = dup.ReleaseFrame();
            }
            if t0.elapsed() > Duration::from_secs(1) && gone.is_none() && FindWindowW(w!("SmoothStage"), None).is_err() {
                gone = Some(Instant::now());
            }
        }
        let end = gone.map_or(9.0, |g| (g - t0).as_secs_f32());
        // Frames the screen did not get, during the flight out and the flight home.
        for (name, a, b) in [("out", 0.05, 0.6), ("home", end - 0.62, end - 0.05)] {
            let v: Vec<_> = at.iter().filter(|x| x.0 >= a && x.0 < b).collect();
            let (mut lost, mut worst) = (0, 0.0f32);
            for w in v.windows(2) {
                let gap = w[1].0 - w[0].0;
                let due = (gap * 60.0).round() as i32;
                lost += (due - w[1].1 as i32).max(0);
                if due > w[1].1 as i32 { worst = worst.max(gap); }
            }
            print!("{name}: {lost} of 33 frames lost, worst {:.0} ms   ", worst * 1000.0);
        }
        println!();
    }
    Ok(())
}
