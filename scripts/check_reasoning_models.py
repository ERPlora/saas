"""Asks each model of the comparison for a greeting and for a job of two steps with tools, through the gateway's own
client, and prints whether it reasoned: ``QA_KEY=… uv run python -m scripts.check_reasoning_models [variant…]``."""

import asyncio
import json
import os
import sys
import tempfile
from pathlib import Path

import django

OPENROUTER = "https://openrouter.ai/api/v1"
#: Each variant's model in OpenRouter and its ``reasoning`` parameter.
MODELS: dict[str, tuple[str, dict]] = {
    "sonnet": ("anthropic/claude-sonnet-5.6", {"effort": "medium"}),
    "luna": ("openai/gpt-6-luna", {"effort": "medium"}),
    "luna-plain": ("openai/gpt-6-luna", {"effort": "none"}),
    "haiku-thinking": ("anthropic/claude-haiku-5.5", {"effort": "medium"}),
    "haiku-plain": ("anthropic/claude-haiku-5.5", {"enabled": False}),
    "deepseek": ("deepseek/deepseek-v4.1-flash", {"enabled": True}),
    "qwen": ("qwen/qwen3.7-plus", {"enabled": True}),
}
SYSTEM = "You run a restaurant's booking book with your tools. Today is Monday 2026-12-28. Answer in one short sentence."
JOB = "How many free tables are there next Friday at 21:00 for 4? If there is one, book it for Marta Ruiz."
ANSWERS = {
    "free_tables": '{"free": [{"table": "T4", "seats": 4}, {"table": "T7", "seats": 6}]}',
    "book_table": '{"booked": true, "code": "R-118"}',
}


def _tools():
    from assistant.providers.base import ToolSpec

    when = {"date": {"type": "string", "description": "YYYY-MM-DD"}, "time": {"type": "string", "description": "HH:MM"}}
    asked = {**when, "guests": {"type": "integer"}}
    booking = {**when, "table": {"type": "string"}, "name": {"type": "string"}}
    return [
        ToolSpec("free_tables", "The free tables at a moment.", {"type": "object", "properties": asked, "required": list(asked)}),
        ToolSpec("book_table", "Books a free table.", {"type": "object", "properties": booking, "required": list(booking)}),
    ]


async def _ask(client, model: str, messages: list[dict], tools: list) -> tuple[str, list[dict], str]:
    from assistant.providers.base import TurnRequest

    text, calls, error = "", [], ""
    async for event in client.stream_turn(TurnRequest(model_id=model, messages=messages, tools=tools, system=SYSTEM, max_tokens=4000)):
        if event.type == "text_delta":
            text += event.payload["text"]
        elif event.type == "tool_call":
            calls.append(event.payload)
        elif event.type == "error":
            error = event.payload["message"]
    return text, calls, error


async def _job(client, model: str) -> tuple[list[str], str]:
    """The tools the job took, in order, and its last words or its error."""
    messages, used = [{"role": "user", "content": JOB}], []
    for _ in range(6):
        text, calls, error = await _ask(client, model, messages, _tools())
        if error or not calls:
            return used, error or text
        asked = [{"id": c["call_id"], "type": "function", "function": {"name": c["name"], "arguments": c["arguments"]}} for c in calls]
        messages.append({"role": "assistant", "content": text, "tool_calls": asked})
        messages += [{"role": "tool", "tool_call_id": c["call_id"], "content": ANSWERS.get(c["name"], "{}")} for c in calls]
        used += [c["name"] for c in calls]
    return used, "too many steps"


async def _check(name: str, log: Path) -> None:
    from assistant.providers.openai import OpenAIProvider

    model, reasoning = MODELS[name]
    os.environ["QA_ANSWER_REASONING"] = json.dumps(reasoning)
    client = OpenAIProvider(api_key=os.environ["QA_KEY"], base_url=OPENROUTER)
    log.write_text("")
    hello, _, error = await _ask(client, model, [{"role": "user", "content": "Hola"}], [])
    used, ended = await _job(client, model)
    lines = [json.loads(line) for line in log.read_text().splitlines()]
    said = {
        "variant": name,
        "hello": (error or hello)[:80],
        "tools": used,
        "ended": ended[:160],
        "reasoning_tokens": [line["tokens_reasoning"] for line in lines],
        "tokens": [sum(line["tokens_in"] for line in lines), sum(line["tokens_out"] for line in lines)],
        "seconds": [line["stream_seconds"] for line in lines],
        "cost_usd": round(sum(line["cost_usd"] or 0 for line in lines), 5),
    }
    print(json.dumps(said, ensure_ascii=False), flush=True)


async def _main(names: list[str]) -> None:
    log = Path(tempfile.mkdtemp()) / "calls.jsonl"
    os.environ["QA_PROVIDER_LOG"] = str(log)
    for name in names or list(MODELS):
        await _check(name, log)


if __name__ == "__main__":
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    django.setup()
    asyncio.run(_main(sys.argv[1:]))
