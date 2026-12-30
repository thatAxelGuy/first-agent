import os
import sys
from datetime import date, timedelta
from pathlib import Path

import requests
from anthropic import Anthropic

MODEL = "anthropic/claude-haiku-5.5"
MAX_STEPS = 8
PRICE_IN = 0.10  # USD per million tokens
PRICE_OUT = 0.50
usage = {"in": 0, "out": 0}
PROJECT_DIR = Path(__file__).parent.resolve()
SYSTEM_PROMPT = """
You are a careful assistant for my personal notes.

How to work:
- Look at the files before you answer. Never guess what they contain.
- Only read files that matter for the request.
- If a note is unclear, say so instead of picking a meaning.
- If the answer depends on the current day, call get_today. Never guess the date.
- notes.txt is the source of truth. todo.md is only a copy made from it. Before adding a note, check that it isn't already there.
- For weather, use get_weather. If I don't name a city and the notes don't either, ask me. Never guess the city.
- Answer only what was asked. Don't add comments or facts that aren't from a tool or my notes.

How to answer:
- Start with the answer, in one or two sentences.
- Name the file each fact came from, like this: (notes.txt)
- If the notes don't contain the answer, say "That's not in your notes."
"""

client = Anthropic(
    base_url="https://openrouter.ai/api",
    auth_token=os.environ["OPENROUTER_API_KEY"],
)

TOOLS = [
    {
        "name": "read_file",
        "description": "Read a .txt or .md file from the project folder.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "File name, e.g. notes.txt"}
            },
            "required": ["path"],
        },
    },
    {
        "name": "list_files",
        "description": "List the .txt and .md files in the project folder.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "write_file",
        "description": "Save text to a .txt or .md file in the project folder. Replaces the file if it exists.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "File name, e.g. todo.md"},
                "content": {"type": "string", "description": "The full text to save"},
            },
            "required": ["path", "content"],
        },
    },
    {
        "name": "get_today",
        "description": "Get today's date and the dates of the next six days. Use these dates, never work them out yourself.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "add_note",
        "description": "Add one new note to the end of notes.txt. Use this, not write_file, to add or remember something.",
        "input_schema": {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "The note, without the date"},
                "due": {
                    "type": "string",
                    "description": "Due date as YYYY-MM-DD. Call get_today first to work it out. Leave out if there is no date.",
                },
            },
            "required": ["text"],
        },
    },
    {
        "name": "get_weather",
        "description": "Get the 7-day weather forecast for a city, starting today.",
        "input_schema": {
            "type": "object",
            "properties": {
                "city": {
                    "type": "string",
                    "description": "City name only, e.g. Düsseldorf",
                }
            },
            "required": ["city"],
        },
    },
]


def is_allowed(file):
    """Allow only .txt and .md files inside the project folder."""
    return file.is_relative_to(PROJECT_DIR) and file.suffix in {".txt", ".md"}


def get_today():
    """Return today's date and the six days after it."""
    today = date.today()
    days = [f"{today + timedelta(days=i):%A, %Y-%m-%d}" for i in range(7)]
    return f"Today: {days[0]}\nNext days:\n" + "\n".join(days[1:])


def read_file(path):
    """Return the text of a .txt or .md file in the project folder."""
    file = (PROJECT_DIR / path).resolve()
    if not is_allowed(file):
        return "Error: only .txt and .md files in the project folder are allowed."
    try:
        return file.read_text(encoding="utf-8") or "(This file is empty.)"
    except FileNotFoundError:
        return "Error: file not found."
    except (OSError, UnicodeDecodeError) as error:
        return f"Error: {error}"


def list_files():
    """Return the names of the .txt and .md files in the project folder."""
    names = [f.name for f in PROJECT_DIR.iterdir() if f.suffix in {".txt", ".md"}]
    return "\n".join(sorted(names)) or "No files found."


def write_file(path, content):
    """Save text to a file after the user approves it."""
    file = (PROJECT_DIR / path).resolve()
    if not is_allowed(file):
        return "Error: only .txt and .md files in the project folder are allowed."

    action = "OVERWRITE" if file.exists() else "create"
    print(f"\n--- {action} {file.name} ---\n{content}\n---")
    if input("Save this file? (y/n) ").strip().lower() != "y":
        return (
            "The user declined, so the file was not saved. Do not call write_file "
            "again. Tell the user it was not saved and ask what to change."
        )

    try:
        file.write_text(content, encoding="utf-8")
    except OSError as error:
        return f"Error: could not save the file ({error.strerror})."
    return f"Saved {file.name}."


def add_note(text, due=None):
    """Add one line to notes.txt after the user approves it."""
    line = " ".join(text.split())
    if due:
        try:
            line += f" (due {date.fromisoformat(due):%A, %Y-%m-%d})"
        except ValueError:
            return "Error: due must be a real date like 2026-12-31."

    print(f"\n--- add to notes.txt ---\n{line}\n---")
    if input("Add this note? (y/n) ").strip().lower() != "y":
        return (
            "The user declined, so the note was not added. Do not call add_note "
            "again. Tell the user it was not added and ask what to change."
        )

    file = PROJECT_DIR / "notes.txt"
    old = file.read_text(encoding="utf-8") if file.exists() else ""
    separator = "\n" if old and not old.endswith("\n") else ""
    with file.open("a", encoding="utf-8") as notes:
        notes.write(f"{separator}{line}\n")
    return f"Added to notes.txt: {line}"


def get_weather(city):
    """Return a 7-day forecast for a city."""
    try:
        places = requests.get(
            "https://geocoding-api.open-meteo.com/v1/search",
            params={"name": city, "count": 1},
            timeout=10,
        )
        places.raise_for_status()
        results = places.json().get("results")
        if not results:
            return f"Error: no place called {city} found."
        place = results[0]

        forecast = requests.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": place["latitude"],
                "longitude": place["longitude"],
                "daily": "temperature_2m_min,temperature_2m_max,"
                "precipitation_probability_max,wind_speed_10m_max",
                "timezone": "auto",
                "forecast_days": 7,
            },
            timeout=10,
        )
        forecast.raise_for_status()
        daily = forecast.json()["daily"]
    except requests.RequestException:
        return "Error: the weather service could not be reached."

    lines = [
        f"Forecast for {place['name']}, {place.get('country', 'unknown country')}:"
    ]
    for i, day in enumerate(daily["time"]):
        lines.append(
            f"{date.fromisoformat(day):%A, %Y-%m-%d}: "
            f"{daily['temperature_2m_min'][i]} to {daily['temperature_2m_max'][i]} °C, "
            f"rain chance {daily['precipitation_probability_max'][i]}%, "
            f"wind up to {daily['wind_speed_10m_max'][i]} km/h"
        )
    return "\n".join(lines)


TOOL_FUNCTIONS = {
    "read_file": read_file,
    "list_files": list_files,
    "write_file": write_file,
    "get_today": get_today,
    "add_note": add_note,
    "get_weather": get_weather,
}


def show_usage():
    """Print the tokens used and estimated cost so far."""
    cost = (usage["in"] * PRICE_IN + usage["out"] * PRICE_OUT) / 1_000_000
    print(f"\n[usage] {usage['in']:,} in, {usage['out']:,} out, about ${cost:.5f}")


def run_agent(messages):
    """Work on the latest message until the model gives a final answer."""

    for _ in range(MAX_STEPS):
        response = client.messages.create(
            model=MODEL,
            max_tokens=4000,
            system=SYSTEM_PROMPT,
            tools=TOOLS,
            messages=messages,
        )
        usage["in"] += response.usage.input_tokens
        usage["out"] += response.usage.output_tokens
        messages.append({"role": "assistant", "content": response.content})

        if response.stop_reason != "tool_use":
            return "".join(b.text for b in response.content if b.type == "text")

        results = []
        for block in response.content:
            if block.type == "tool_use":
                print(f"[tool] {block.name}({block.input})")
                results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": TOOL_FUNCTIONS[block.name](**block.input),
                    }
                )
        messages.append({"role": "user", "content": results})

    return "Stopped: too many steps."


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit('Usage: main.py "your goal"')
    messages = []
    goal = sys.argv[1]
    while goal:
        messages.append({"role": "user", "content": goal})
        print(run_agent(messages))
        show_usage()
        goal = input("\nYou (Enter to quit): ").strip()
