"""The questions MARTIN asks his small decision model (Laya), as data.

Kept free of heavy imports so the daemon, the sidecar and the benchmark all share them.
Each question is typed (choice / score / noul = yes-no probability) and answered in one
forward pass over the text; see decision.py.
"""

# What the user said -> does fulfilling it need the full brain (tools, live data, the machine,
# their data, a long task), or can the quick lane / local code answer it?
QUESTIONS = {
    "needs_brain": {
        "type": "noul",
        "instructions": ("Does fulfilling this request require acting on the computer, using files, the web, live "
                         "or current information, email, calendar, reminders, past conversations, or a long task? "
                         "Answer no for small talk, general knowledge, definitions, arithmetic, translation and thanks."),
    },
    "kind": {
        "type": "choice",
        "instructions": "What kind of request is this?",
        "criteria": {
            "chat": "small talk, thanks, general knowledge, definitions, arithmetic, translation, opinions",
            "desktop": "controlling this computer: open or close apps and windows, volume, brightness, wifi, bluetooth, music playback, screenshots",
            "web": "needs current information from the internet: weather, news, prices, scores, places, searching the web",
            "personal": "the user's own data: email, calendar, files, notes, reminders, what was said or decided before, what they are working on",
            "job": "a big or long task to do in the background, research or a report, or a standing watch or recurring check",
            "self": "about the assistant itself: its voice, brain, listening or quiet mode, its jobs, undo, usage",
        },
    },
}

# A short system command, said any way at all -> which of the instant local actions (daemon.RULES).
# "none" for anything with a target or extra detail ("play some jazz", "turn it up and open Firefox").
ACTION = {
    "action": {
        "type": "choice",
        "instructions": ("Which single simple control is the user asking for? Choose none if the request names "
                         "something specific to play, open or find, or asks for more than one thing."),
        "criteria": {
            "volume_up": "make the sound louder",
            "volume_down": "make the sound quieter",
            "mute": "silence the sound",
            "unmute": "bring the sound back",
            "pause": "pause or stop the music or video that is playing",
            "play": "resume or start playback of what was paused",
            "next": "skip to the next song or track",
            "previous": "go back to the previous song or track",
            "brighter": "make the screen brighter",
            "dimmer": "make the screen dimmer",
            "time": "ask what time it is",
            "date": "ask what day or date it is",
            "none": "anything else: a specific song or app or file, a question, a longer or compound request",
        },
    },
}

# An answer to "should I go ahead?".
CONFIRM = {
    "reply": {
        "type": "choice",
        "instructions": "Is the user agreeing, refusing, or not answering the question?",
        "criteria": {
            "yes": "agrees: yes, go ahead, do it, sure, okay, proceed",
            "no": "refuses or cancels: no, stop, don't, cancel, never mind, not now",
            "unsure": "asks something back, hesitates, or says something unrelated",
        },
    },
}
