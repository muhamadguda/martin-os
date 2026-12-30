//! Smooth before Explorer: Windows starts Smooth at sign-in, and Explorer comes up behind it. Off until the
//! user switches it on.
//!
//! Explorer has to come back whatever happens, so three things look after it. The entry in the registry is a
//! line for the Windows command prompt: when Smooth is missing, damaged or says that it failed, Windows' own
//! commands take the entry out and start Explorer. Explorer always runs behind Smooth, with the tray, the
//! notifications and the programs that start with Windows. And Shift held while signing in switches it off.
use crate::{install, win};
use smooth_core::i18n::tr;
use smooth_platform::{taskbar, util};
use std::os::windows::process::CommandExt;
use std::process::Command;
use std::time::{Duration, Instant};
use windows::Win32::System::Console::{AttachConsole, FreeConsole, GetConsoleWindow, ATTACH_PARENT_PROCESS};
use windows::Win32::System::Registry::HKEY_CURRENT_USER;
use windows::Win32::System::Threading::{CREATE_NEW_PROCESS_GROUP, DETACHED_PROCESS};
use windows::Win32::UI::Input::KeyboardAndMouse::{GetAsyncKeyState, VK_SHIFT};
use windows::Win32::UI::WindowsAndMessaging::{ShowWindow, SW_HIDE};

const LOGON: &str = r"Software\Microsoft\Windows NT\CurrentVersion\Winlogon";
const SHELL: &str = "Shell";
const ASK: &str = "--first";

/// `system` is Windows' own folder for programs; `undo` puts Explorer back.
fn line(system: &str, exe: &str, undo: &str) -> String {
    // Not through `conhost --headless`: with it the second half is sometimes skipped.
    format!(r#""{system}\cmd.exe" /d /s /c ""{exe}" {ASK} || ({undo})""#)
}
fn entry(exe: &str) -> String {
    let windows = std::env::var("SystemRoot").unwrap_or_else(|_| r"C:\Windows".into());
    let system = format!(r"{windows}\System32");
    line(&system, exe, &format!(r#""{system}\reg.exe" delete "HKCU\{LOGON}" /v {SHELL} /f & start "" "{windows}\explorer.exe""#))
}
fn ours(value: &str) -> bool {
    value.contains(&format!("smooth.exe\" {ASK}"))
}
fn now() -> Option<String> {
    util::reg_text(HKEY_CURRENT_USER, LOGON, SHELL)
}

pub fn on() -> bool {
    now().is_some_and(|v| ours(&v))
}
/// Only the installed copy may stand there: a file in a build or download folder is gone sooner or later.
pub fn turn_on() -> windows::core::Result<()> {
    let exe = install::exe();
    if exe != install::home().join("smooth.exe") {
        return Err(install::wrong(tr("Install Smooth first")));
    }
    if now().is_some_and(|v| !ours(&v)) {
        return Err(install::wrong(tr("Another program is already set as the Windows shell")));
    }
    util::reg_set_text(HKEY_CURRENT_USER, LOGON, SHELL, &entry(&exe.to_string_lossy()))
}
/// Never takes out what somebody else has put there.
pub fn turn_off() {
    if on() {
        util::reg_delete(HKEY_CURRENT_USER, LOGON, SHELL);
    }
}

/// The command prompt that started this would otherwise stand there until Explorer is up.
fn hide_prompt() {
    unsafe {
        if AttachConsole(ATTACH_PARENT_PROCESS).is_ok() {
            let _ = ShowWindow(GetConsoleWindow(), SW_HIDE);
            let _ = FreeConsole();
        }
    }
}

fn until(time: Duration, f: impl Fn() -> bool) -> bool {
    let since = Instant::now();
    while !f() {
        if since.elapsed() > time {
            return false;
        }
        std::thread::sleep(Duration::from_millis(50));
    }
    true
}

/// What Windows calls at sign-in. `false` makes the line above bring Explorer back for good.
pub fn sign_in() -> bool {
    let bars = || !taskbar::explorer_bars().is_empty();
    if bars() {
        return true; // Explorer is up: this is no sign-in.
    }
    hide_prompt();
    if unsafe { GetAsyncKeyState(VK_SHIFT.0 as i32) } < 0 {
        return false;
    }
    let Ok(mut p) = Command::new(install::exe()).creation_flags(CREATE_NEW_PROCESS_GROUP.0 | DETACHED_PROCESS.0).spawn() else { return false };
    if !until(Duration::from_secs(20), win::there) {
        let _ = p.kill();
        return false;
    }
    // Explorer is a whole shell only while no other one is named. If the power goes in between, Windows
    // starts plainly the next time.
    let Some(value) = now() else { return false };
    turn_off();
    util::run("explorer.exe", "", false);
    if !until(Duration::from_secs(40), bars) {
        return false;
    }
    !win::there() || util::reg_set_text(HKEY_CURRENT_USER, LOGON, SHELL, &value).is_ok()
}

#[cfg(test)]
mod tests {
    use super::*;
    /// The real command prompt, with a program that is missing, one that fails and one that works.
    #[test]
    fn explorer_comes_back() {
        let dir = std::env::temp_dir().join(format!("smooth first {}", std::process::id()));
        std::fs::create_dir_all(&dir).unwrap();
        let system = format!(r"{}\System32", std::env::var("SystemRoot").unwrap());
        for (name, code, back) in [("missing", None, true), ("fails", Some(1), true), ("works", Some(0), false)] {
            let (exe, sign) = (dir.join(format!("{name}.cmd")), dir.join(format!("{name}.txt")));
            if let Some(c) = code {
                std::fs::write(&exe, format!("@exit /b {c}\r\n")).unwrap();
            }
            let l = line(&system, &exe.to_string_lossy(), &format!(r#"echo a> "{0}" & echo b>> "{0}""#, sign.display()));
            let (program, rest) = l[1..].split_once('"').unwrap();
            assert!(Command::new(program).raw_arg(rest).status().is_ok());
            let said = until(Duration::from_secs(if back { 20 } else { 2 }), || std::fs::read_to_string(&sign).is_ok_and(|t| t.lines().count() == 2));
            assert_eq!(said, back, "{name}");
        }
        std::fs::remove_dir_all(dir).unwrap();
    }
    #[test]
    fn knows_its_own_entry() {
        let e = entry(r"C:\Users\A B\Programs\Smooth\smooth.exe");
        assert!(ours(&e) && e.contains("reg.exe\" delete \"HKCU\\Software\\Microsoft\\Windows NT") && e.ends_with("explorer.exe\")\""), "{e}");
        assert!(!ours("explorer.exe") && !ours(r#""C:\Other\shell.exe" --first"#));
    }
}
