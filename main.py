import os
import sys

from anthropic import Anthropic

from tools import TOOL_FUNCTIONS, TOOLS

MODEL = "anthropic/claude-haiku-5.5"
MAX_STEPS = 8
PRICE_IN = 0.10  # USD per million tokens
PRICE_OUT = 0.50
usage = {"in": 0, "out": 0}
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


def show_usage():
    """Print the tokens used and estimated cost so far."""
    cost = (usage["in"] * PRICE_IN + usage["out"] * PRICE_OUT) / 1_000_000
    print(f"\n[usage] {usage['in']:,} in, {usage['out']:,} out, about ${cost:.5f}")


def run_tool(name, args):
    """Run a tool and return any bad call as text."""
    try:
        return TOOL_FUNCTIONS[name](**args)
    except (KeyError, TypeError) as error:
        return f"Error: bad tool call ({error!r})."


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
                        "content": run_tool(block.name, block.input),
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
