# MARTIN for Android

A window to the MARTIN on your PC, at home over your own network and anywhere else through Tailscale. He can also act on the phone, and so can Gemma, who runs on the phone
itself for when the PC is away. At home nothing goes through a server; away from home Tailscale may pass the encrypted line on.

- `Link.kt` talks to `martin/remote.py`. The code on the PC's screen carries the SHA-256 of the PC's certificate, and the app
  trusts that certificate and no other. A new certificate means pairing again.
- `Talk.kt` turns the PC's events into a conversation. It knows nothing of Android and is tested on its own.
- `Stay.kt` is the service that holds the line, shows notifications and takes a reply from them.
- `Voice.kt` hears and speaks with what the phone has. On-device recognition is used where the phone offers it; otherwise it asks first.
- `Gemma.kt` downloads Gemma 4 E2B (2.5 GB, Apache 2.0, one fixed version, checked by its SHA-256), runs her with LiteRT-LM and
  lets her use tools until she has an answer. The app Google AI Edge Gallery keeps its models to itself, so this is a copy of its own.
- `Hands.kt` has her tools. Messages, mails, calls and events are only filled in; the last tap is the person's. Once she has read
  something others wrote (a screen, notifications, the calendar), nothing leaves the phone without a question.
- `Eyes.kt` sees and touches other apps through Android's accessibility service. It asks for each app and each task, again before
  sending, deleting or confirming, and refuses paying, passwords, settings, installing, banks and password managers.
  The words for that are lists (`PAY`, `HEAVY`): English and Arabic, and the common ones in German, French and Spanish.
- `Far.kt` does here what MARTIN on the PC wants done (`martin phone do …`, `martin/phonework.py`), with the same tools and questions.
  It fetches its steps itself. Each has an id and is done once at most: a result that couldn't be told is told when the line is back,
  and a step during which Android ended the app is reported as half done, never repeated. A locked phone is asked to be unlocked first.
- `Look.kt` has Smooth's colours, the orb and the parts; `MainActivity.kt` the screens.

`./build.sh` tests and builds it. `ShotsTest` draws the screens into `app/build/shots`.

The PC shows nothing on the phone while it is locked, and of what he does there only what was begun before goes on. The app can answer none of MARTIN's permission questions. What is asked
here is about the phone alone, and only the phone can answer it.

## Away from home

With [Tailscale](https://tailscale.com) on the PC and on the phone, both signed in to the same account, the app also works outside your
network. Nothing is opened to the internet, and the app still trusts one certificate only: that of your PC. While the two are connected
at home, the PC tells the app all its addresses (`ways()` in `martin/remote.py`); the app tries them in turn and keeps the one that
answers (`Martin.reach`). So after Tailscale is on, let the app connect once at home.
