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

## Commands (166)
Type `/` in the chat for the menu, `/commands` for all of them, `/help` for the short guide. Highlights:
- **Focus (ADHD-friendly):** `/now` the ONE thing to do, `/begin <task>` smallest first step, `/unstuck <what>`, `/breakdown <task>`,
  `/dump <anything>` instant capture, `/park <tangent>`, `/bd 25 <task>` body-double check-ins, `/win <what>`, `/break`, `/goal <text>`.
- **Machine (instant, free):** `/sys /battery /temp /mem /disk /top /net /updates /shot /vol 40 /lock /get <file> /clip /open <url>`.
- **MARTIN:** `/think high`, `/model opus`, `/fast off`, `/usage`, `/doctor`, `/voice on`, `/jobs`, `/watches`, `/loop 30m <task>`, `/quiet 90`, `/brain codex`.
- **Time:** `/remind in 20m tea`, `/timer 25`, `/pomodoro`, `/note`, `/todo`, `/todos`.
- **Know / Build / Write / Think / Learn / Fun:** `/news`, `/weather`, `/fx`, `/define`, `/translate`, `/code`, `/email`, `/startup`, `/decide`, `/course`, `/roast`...
Plain phrasing works too: "how's the battery?" or "what's eating my cpu?" runs the free command with no model (commandmatch.py:
regexes first, embeddings second, strict guards). Photos and files you send are saved on the laptop and handed to the brain.
Replies get a 👀 when seen and a 👍 when answered; `/voice on` adds voice notes.

## Tokens, context and models
- `/context` how full each brain is (Claude, Codex, quick lane); `/compact` and `/new` work for either brain (`/compact codex`).
  Auto-compaction keeps conversations lean: when talk grows 20k tokens past the fixed baseline, Claude's own /compact or
  Codex's thread/compact runs while the cache is warm. `martin context auto off` disables it.
- `/model` and `/think` (alias `/effort`) show the active brain's real options as buttons; or `/model opus`, `/think high`.
  Claude model changes apply live (no restart); Codex model and effort are per turn. `martin models` lists them.
- Connectors (Gmail, Drive, Vercel, Supabase...) are not carried in every conversation (they cost ~16k tokens each time):
  MARTIN hands those tasks to a short helper session. `/helper <task>` or `martin helper "<task>"` does it directly.

## Email, tasks and history
- **Mail triage** (watch "Mail triage", every 2 h while you're awake, Gmail connector): labels new inbox mail MARTIN/Needs reply,
  Money, Security, FYI or Newsletter, archives only newsletters and automated notices, messages you about what needs you. It can
  label and archive, never send, reply, forward, trash, delete or mark spam (the gate blocks those even inside a silent check).
  `/triage` runs it now. Drafts: tap "Draft replies" or ask.
- **Google Tasks, two-way** (what Gemini saves on your phone): setup once, see martin/gtasks.py (Google Cloud OAuth client, then
  `martin connect google`). New tasks land in your to-do list (`/todos`, `/tasks`) and ping you; `/todo` and `/done` sync back.
  Keep has no API for personal accounts: tell Gemini "add it to my tasks" instead of saving to Keep.
- **History**: `martin history [today|yesterday|week|DATE|search <words>]` opens it in MARTIN's panel (also in the orb's menu);
  `/history 10` on Telegram. Raw: ~/Martin/logs/DATE.jsonl, the brain's work in ~/Martin/logs/transcripts, journals in
  ~/Martin/memory/journal, job traces in ~/Martin/jobs/<id>/.

## The call (free)
Telegram bots can't place real calls (only a user account can, which means automating an account with a second phone number
and risking a ban). What works, free: an **urgent alert becomes an alarm**. It arrives as a loud message with a voice note
saying what's wrong, then repeats (after 90 s, 2 min, 3 min, 5 min) until you tap **Got it** (or **10 min** to snooze), and gives up
politely after the last repeat. `/callme at 14:00 wake up`, `/callme in 30m take the pills` schedule one. `martin hook notify
"Deploy failed" --urgent` and every urgent heartbeat alert (power cut on low battery, takeover-looking security mail) ring this way.
Make the phone actually ring (Android, once): Telegram -> your chat with the bot -> Notifications -> Sound: a ringtone; then
Android Settings -> Apps -> Telegram -> Notifications -> the bot's channel -> Importance "Urgent" and "Override Do Not Disturb".
Second channel, also free: install the **ntfy** app, subscribe to a long random topic, run `martin channel ntfy <topic>`; urgent
alerts then also fire an alarm-priority ntfy notification. (Real phone calls cost money: Twilio's trial credit works only for
numbers you verify and plays a trial message first, so I haven't built that.)

## Webhooks
`martin hook notify "Deploy failed" --title Vercel --urgent` or `martin hook ask "summarize the failing deploy"`.
HTTP: `POST http://127.0.0.1:47802/hooks/notify|ask` with `Authorization: Bearer $(martin hook token)`. Local only; expose it with your own tunnel.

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
