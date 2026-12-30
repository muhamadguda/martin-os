# MARTIN for Android

A window to the MARTIN on your PC, over your own network. Nothing goes through a server.

- `Link.kt` talks to `martin/remote.py`. The code on the PC's screen carries the SHA-256 of the PC's certificate, and the app
  trusts that certificate and no other. A new certificate means pairing again.
- `Talk.kt` turns the PC's events into a conversation. It knows nothing of Android and is tested on its own.
- `Stay.kt` is the service that holds the line, shows notifications and takes a reply from them.
- `Voice.kt` hears and speaks with what the phone has. On-device recognition is used where the phone offers it; otherwise it asks first.
- `Look.kt` has Smooth's colours, the orb and the parts; `MainActivity.kt` the screens.

`./build.sh` tests and builds it. `ShotsTest` draws the screens into `app/build/shots`.

The PC shows nothing on the phone while it is locked, and the app can answer none of MARTIN's permission questions.
