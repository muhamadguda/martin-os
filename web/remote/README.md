# MARTIN on your phone

Opt-in companion: HTTPS, one-time QR pairing, phone push-to-talk, live replies,
artifacts, and optional phone speech. No third-party fonts, scripts, telemetry,
or image fetches. Nothing starts on import or during installation of this branch.

## Integration / turning it on

1. Merge this branch into `~/src/martin`. Keep the small daemon changes together
   with the bridge: `Martin.snapshot()` advertises `remoteSafe` and `remoteLocked`;
   `_serve()` forwards the bridge's `remote` flag; `handle_text(remote=True)` refuses
   the locked-screen unlock path. Restart the daemon **only at a user-approved
   integration window**. Until then, remote status works, but asks fail closed and
   conversation content is hidden. No daemon config default is changed.
2. Copy `units/martin-remote.service` to
   `~/.config/systemd/user/martin-remote.service`, then run
   `systemctl --user daemon-reload`. The existing `~/.config/martin` must exist.
3. `martin remote start` starts only the companion unit. Optional persistent opt-in:
   `systemctl --user enable martin-remote.service`. `martin remote stop` stops only
   that unit; `martin remote status` reports its systemd status. No install script
   changes are needed. The unit expects the documented repo and venv locations.
4. Trust `~/.config/martin/remote/cert.pem` on the phone through an authenticated
   local transfer. Verify its fingerprint on the laptop with
   `openssl x509 -in ~/.config/martin/remote/cert.pem -noout -fingerprint -sha256`.
   **Never transfer key.pem.** The certificate has SANs for current IPv4 addresses
   (including Tailscale) and lasts 365 days. After an address change or expiry,
   replace the cert/key at a maintenance window and re-trust the new certificate.
   Browser PWA/microphone support depends on platform trust settings; simply
   clicking through a warning may not suffice. A platform-trusted certificate
   for the chosen origin can replace this self-signed certificate and key.
5. `martin remote pair --url https://<laptop-LAN-or-Tailscale-IP>:47801` prints the
   QR and URL. Open it on the phone within five minutes, enter a device name,
   and pair. Then use the browser's Add to Home Screen / Install action. The
   fragment pairing secret is removed from browser history immediately; only
   its hash is stored on the laptop. A new origin needs its own pairing cookie.
6. `martin remote devices`; `martin remote revoke 'My phone'`. Revocation is
   checked on every request and during event streams (once a second while idle,
   before each event). Cookies last a year; revoke lost devices promptly.

Default listener: `0.0.0.0:47801`, covering LAN and Tailscale IPv4 if present.
No firewall, router, Tailscale ACL or service settings are changed automatically.
Allow this port only on intended LAN/Tailscale interfaces. IPv6 is not implemented.
`MARTIN_REMOTE_HOST`, `MARTIN_REMOTE_PORT`, and `MARTIN_REMOTE_URL` can be set in a
systemd override (URL is used by the pairing CLI, so also export it in that shell
or pass `--url`). `MARTIN_REMOTE_HOME` overrides the config directory for testing.
Foreground alternative: `python -m martin.remote serve --host 127.0.0.1 --port 48791`.
CLI `start/stop/status` always manage the unit; `--host/--port` configure `serve`
and the pairing URL, not an already running unit.

## Small public surface

- `make_server(host='0.0.0.0', port=47801, home=None, asr=None)` returns an unstarted
  stdlib HTTPS server. Run `serve_forever()` in a dedicated thread; stop with
  `shutdown()` and `server_close()` from another thread. Never run it directly
  on the daemon asyncio loop. The standalone unit needs no lifecycle wiring.
- For local transcription, an **alternative in-process integration** can pass
  the already loaded `ASR` object as `asr=`. The exact interface is
  `asr.transcribe(pcm16_bytes)` with mono 16 kHz PCM16. Do not run both listeners.
  The daemon currently owns its ASR through `self.asr`; pass that object once
  available. ffmpeg decodes WebM/Opus on a worker thread with a 15-second deadline,
  30-second output limit, one transcription at a time, and a 4 MB input limit.
  No recordings are stored. No new Python dependencies or model instances.
- `command(dict)` reconstructs whitelisted daemon requests; `public_event(dict)`
  removes sensitive snapshot fields; `cli(argv)` is wired into `martin/cli.py`.
- `GET /api/status`, `/api/capabilities`, `/api/events`, `/api/image?path=…`;
  `POST /api/pair {code,name}`, `/api/command {cmd,text?}`, `/api/audio` (WebM).
  Authentication: Secure, HttpOnly, SameSite=Strict `martin_device` cookie, or
  `Authorization: Bearer <device-token>` for nonbrowser clients. Pair returns
  the cookie, never a token in JSON. Browser token is inaccessible to scripts.
- `/api/events` is a streaming fetch of newline-delimited JSON over HTTPS,
  bridged from the daemon WebSocket. Reconnects every 25 seconds; daemon failures
  back off three seconds. There is **no externally exposed WebSocket endpoint**.
  The fixed daemon target is `ws://127.0.0.1:47800`. Data is never queued offline.

`ask` forces `speak=false`, `notify=false`, `remote=true`. The daemon's existing
notification preferences still apply. Remote `listen` acknowledges phone capture;
it deliberately does not activate the laptop microphone, which is also used by
voice unlock and spoken confirmations. `cancel` and `status` bridge unchanged.
`confirm_answer`, `say`, `listen_now`, `choose`, settings, and all other commands
are rejected, including fields smuggled into otherwise allowed requests. Normal
brain tool calls remain governed by the existing laptop confirmation gate.

The public app shell, manifest, service worker, icons, and pairing exchange must
be accessible before pairing. All daemon data, images, audio and command routes
require authentication. The service worker caches only the shell. Auth failures
are limited to ten per source IP per minute. 24 bounded TLS/HTTP workers and
request deadlines cap concurrent resource consumption. No request/payload logs.

## Phone behavior and limits

Standalone ASR isn't available across the daemon's process boundary. The app
therefore offers Web Speech recognition where supported, with explicit consent
before use because the browser may send audio to its provider. Typing stays
available everywhere. Injecting ASR enables MediaRecorder WebM/Opus upload without
browser speech services. Unsupported recording formats fall back to Web Speech.
Hold to record, release to send; recordings end after 30 seconds. Stop cancels.
Phone speech is opt-in per page session. Text/table/image/sources artifacts use
DOM text nodes, never HTML from the daemon. Images are served only from raster
files beneath `~/Martin/artifacts`; uncached remote images are placeholders,
so opening the app never contacts an image host. Source links open only on tap.
Markdown text is displayed as plain text. Other artifact types are omitted.

An authenticated phone receives the shared daemon conversation, not an isolated
session. Locked snapshots hide conversation content. This companion is not a
replacement for device-level access control or the existing tool approval gate.
Home-screen installation, touch/microphone permissions, and speech synthesis
still need an actual iOS/Android acceptance check; no phone was available here.

## Verification

`~/.local/share/martin/venv/bin/python tests/remote_check.py` runs isolated HTTPS,
pairing/security checks and a fake daemon protocol regression suite. No live asks.
`node --check web/remote/app.js` and `node --check web/remote/sw.js` check syntax.

Sandbox curl smoke test on 127.0.0.1:48791, temporary config/cert/cookies in /tmp:

```
Unauthenticated status: 401
Pair exchange: {"ok": true, "name": "Curl test"} HTTP 200
Authenticated daemon status: {"type": "state", "state": "idle", "name": "Kristin"}
Sensitive status fields absent: True
Replay: 401
Revoked status: 401
```

Only `status` was sent to the live daemon. No live services were restarted,
stopped, reloaded, enabled or installed. The temporary foreground server was
stopped after testing.
