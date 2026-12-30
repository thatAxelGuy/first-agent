# First Agent

![Python](https://img.shields.io/badge/Python-3.13+-3776AB?logo=python&logoColor=white)
![Claude](https://img.shields.io/badge/Claude-Haiku_5.5-D97757?logo=claude&logoColor=white)
![OpenRouter](https://img.shields.io/badge/API-OpenRouter-6467F2?logo=openrouter&logoColor=white)
![uv](https://img.shields.io/badge/packages-uv-DE5FE9?logo=uv&logoColor=white)
![Ruff](https://img.shields.io/badge/lint-Ruff-D7FF64?logo=ruff&logoColor=black)

A small AI agent in one Python file. You give it a goal, and it decides which tools to use, reads your notes and answers. It asks before it saves anything.

I wrote the agent loop without a framework to learn how agents work. This is a guided learning project, built with Claude as a tutor.

## Setup

You need [uv](https://docs.astral.sh/uv/) and an [OpenRouter](https://openrouter.ai) API key.

```bash
git clone https://github.com/thatAxelGuy/first-agent.git
cd first-agent
uv sync
```

Create a `.env` file in the project folder:

```dotenv
OPENROUTER_API_KEY=your-key-here
```

## Usage

Add a `notes.txt` file with a few notes, then run:

```bash
uv run --env-file .env main.py "What's due this week?"
```

You can also add notes by asking:

```bash
uv run --env-file .env main.py "Remind me to buy gas for the stove tomorrow."
```

This saves a note with the date. It doesn't send an alert.

You can reply to the agent after each answer. Press Enter on an empty line to quit. After each answer, it shows the tokens used and the estimated cost so far.

## Tools

| Tool          | What it does                                                           |
| ------------- | ---------------------------------------------------------------------- |
| `list_files`  | Lists the `.txt` and `.md` files in the project folder                 |
| `read_file`   | Reads one of those files                                               |
| `write_file`  | Shows a preview and saves only if you answer `y`                       |
| `add_note`    | Adds one line to `notes.txt`, with an optional date, if you answer `y` |
| `get_today`   | Returns today's weekday and date                                       |
| `get_weather` | Gets a 7-day forecast from Open-Meteo                                  |

## Safety

- File access is limited to `.txt` and `.md` files in the project folder, so the agent can't open `.env`.
- Nothing is saved without approval.
- A step limit stops the agent from looping forever.

File contents are sent to the model through OpenRouter, so don't use it with sensitive notes.

## What I learned

- **Limits belong in code.** When asked, the model did try to open `.env`. The tool blocked it.
- **Tool results steer the model.** After I declined a save, it asked again until the result told it not to retry.
- **A confident answer can be wrong.** It once made up a reason for the order of my to-do list, so I check its answers against the source.
- **The model doesn't know what day it is.** It needs a tool for that. It works out due dates itself, so Python checks that each date is real and shows the weekday before I approve it.

## Credits

Weather data by [Open-Meteo.com](https://open-meteo.com/), licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
