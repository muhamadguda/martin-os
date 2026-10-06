# MARTIN on Telegram

MARTIN as a 24/7 chat partner: ask him things from your phone (text or voice notes), approve risky steps
with a tap, and let him reach out on his own when you're away from the laptop (alerts, finished jobs).
Opt-in; nothing runs until you give it a bot token and pair.

## Set up (5 minutes)
1. In Telegram, message **@BotFather**, send `/newbot`, pick a name and a username. Copy the token.
2. `echo "<token>" | martin channel token`   (validated, saved to ~/.config/martin/telegram.token, mode 600)
3. `martin channel start`   (installs nothing else; the unit is units/martin-telegram.service)
4. Message your new bot. It replies with a pairing code.
5. On the laptop: `martin channel approve <CODE>`. The bot confirms. Done.

`martin channel status | pending | remove <telegram id> | test "hello"`.

## What it does
- Text and voice notes go to MARTIN as remote asks (transcribed by the same Parakeet). Forwarded messages are
  marked untrusted, like clipboard text.
- The hard confirmation gate still applies. A gate question comes back as Allow / Deny buttons; no answer in
  two minutes is a no.
- Proactive: heartbeat alerts (normal and urgent) and finished or failed jobs are sent to you when you are not
  at the machine (locked, away, in a meeting, quiet mode), and urgent alerts always. Alert buttons run their
  request. Config: `chat_push = true`.
- Works while the laptop is locked (`chat_when_locked = true`, the default). Set it to false to make chat
  answer only when the screen is unlocked.
- Commands: /status /stop /quiet [minutes] /engaged /help.

## Status: how he looks from your phone
Telegram bots can't show a real "online" dot, so MARTIN shows his status three ways:
- A **pinned status card** at the top of your chat, edited in place (silently) whenever it changes and
  re-stamped every 20 minutes so you can see he's alive: 🟢 Online, ⚙️ Working on N tasks, 📞 On a call,
  🔴 Busy (quiet mode), 🌙 Away (laptop locked or you're not around), ⚫ Offline (he can't be reached).
- The same line in the **bot's profile** (its short description), visible to you from the bot's page.
- The **typing…** indicator while he is answering you.
Status comes from the heartbeat's context (lock state, meeting detection, quiet mode, running jobs);
see `attention.presence()`. If the laptop sleeps, nothing can update the card, so check its "checked HH:MM".

## Look and feel
Avatar: the real shader orb (identity/telegram/martin-avatar.png); the SVG logo is MARTIN's icon-theme orb.
`martin channel profile` re-applies name, commands, description and avatar. Pings are silent between 23:00 and
07:00 unless urgent. Digests (watches) arrive one item per line.

## Security
- Only Telegram user ids you approve on the laptop can talk to him. Strangers get a pairing code (rate
  limited, 10 minutes) and nothing else. Private chats only.
- The token is never logged. If it leaks, revoke it with BotFather's /revoke.
- Anyone who controls your Telegram account controls MARTIN, within the gate. Use Telegram's two-step
  verification and a passcode on the app.

## Not done yet
WhatsApp (OpenClaw uses the unofficial Web protocol; MARTIN would need a decision on that risk), images and
files, group chats.
