# Jury Duty with Judge Grudge

A courtroom comedy channel for [The Puppet Network](https://www.thepuppet.network). Viewers bring small disputes, the chat votes, and a puppet judge does what he likes about it.

**Real disputes. Questionable verdicts. Zero legal authority.**

## Put it on the streaming PC

The TPN Control Center installs it and keeps it up to date. To do it by hand, in PowerShell:

    irm https://raw.githubusercontent.com/tinymana/TPN-Jury-Duty/main/install.ps1 | iex

- Dashboard: http://127.0.0.1:8018/
- OBS browser source, 1920 x 1080: http://127.0.0.1:8018/studio/?obs

## What the chat can type

| Command | What it does |
| --- | --- |
| `!case` and a story | Files a dispute |
| `!reply` and an answer | Answers the judge. Only works for the person whose case it is |
| `!guilty` `!innocent` | Votes. One each. The last one counts |
| `!queue` | Shows your place in line |

## Keys

All three are optional, and they stay on the PC.

| Key | With it | Without it |
| --- | --- | --- |
| YouTube | Reads the chat | No votes or cases. The show runs on its own programming |
| Claude | Asks questions about the viewer's own story and writes a verdict for it. Stops at $0.50 a day | Uses his standard questions and verdicts |
| ElevenLabs | Records his voice, with lips that close on the right letters. Stops at the monthly limit in `settings.json` | The free voice maker on the PC copies the same voice |

His voice is already chosen, so ElevenLabs only needs the key. It has to come from the same ElevenLabs account the voice is saved in.

## How a live case goes

1. The clerk checks it. Slurs, links and anything serious are turned away. Names, places and workplaces are taken out.
2. He reads it and asks a question. The viewer has about 75 seconds. He gets impatient.
3. The chat votes for 45 seconds, with the percentages on screen.
4. He rules. If he disagrees with the jury, he overrules them.

If the viewer has gone, he hears the case "on the papers." When nobody has filed anything, the show moves between written cases, real ones, and the lounge.

## What's real and what isn't

Every part carries a label on screen the whole time: fiction, a real case, a real law, or a real viewer. The show won't load a real case without a source. He never overrules a real court. `docs/WRITING.md` shows how to add more.

## For developers

`npm install`, `npm run build`, `npm test`. `START_DEMO.bat` or `start_demo.sh` runs the whole thing with captions and no voices.

The sets, the judge, his controls and the numbered cameras come straight from the Blender files. `tools/export_set.py` bakes the light, `tools/export_host.py` brings over the rig, and `tools/pack_models.mjs` shrinks both.

Fonts: Besley and Public Sans (SIL Open Font License). Icons: Material Design Icons (Apache 2.0).
