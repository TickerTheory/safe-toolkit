# safe-toolkit

Our own safe tools for Claude. When we find something useful online, we review it, keep the good idea and build a small version here, instead of installing a stranger's code.

| Tool | What it does |
|---|---|
| `watch-video` | Gemini watches a YouTube video, or checks our own video, and gives Claude a timed report |
| `vetted-finds` | Every outside tool we reviewed, with the verdict, so nothing is checked twice |
| `video-craft` | Short directing rules for any video made in code |

## Set up in Claude Code (once)

Type these in Claude Code, one at a time:

```
/plugin marketplace add TickerTheory/safe-toolkit
/plugin install safe-toolkit@tickertheory
```

Start a new session. The tools then load by themselves.

`watch-video` also needs a free Google key from https://aistudio.google.com/apikey. Ask Claude "set up watch-video" and it gives you the one command to run yourself. Never paste the key into a chat.

## House rules

- Nothing here installs other software, updates itself or runs at start-up.
- No keys, passwords or account numbers in this repo.
- No trading, spending or posting tools.
- Every change comes with passing tests: `python -m pytest`.
