"""``manage.py agent_exam``: it refuses a model, a level or a case it does not know and a key that is not in the
environment, before it spends anything; and it writes every reply and the tables to the folder it is given."""

import json

import pytest
from django.core.management import CommandError, call_command

from assistant.agent_exam import reach
from assistant.providers.openai import OpenAIProvider
from assistant.tests.fake_provider import openai_chunk

LISTING = {"data": [{"id": "openai/gpt-6-luna", "pricing": {"prompt": "0.0000001", "completion": "0.0000005", "input_cache_read": "0.00000001"}}]}


def run(*args: str, **options):
    call_command("agent_exam", *args, **options)


def test_an_unknown_model_is_refused_naming_the_ones_it_knows(tmp_path):
    with pytest.raises(CommandError, match=r"Unknown model: gpt-9 \(known: gpt-6-luna, "):
        run("--out", str(tmp_path), "--models", "gpt-9")


def test_an_unknown_level_is_refused(tmp_path):
    with pytest.raises(CommandError, match=r"Unknown reasoning level: max \(known: off, on, high\)"):
        run("--out", str(tmp_path), "--levels", "max")


def test_an_unknown_case_is_refused(tmp_path):
    with pytest.raises(CommandError, match="Unknown case: order-99"):
        run("--out", str(tmp_path), "--cases", "order-99")


def test_a_key_missing_from_the_environment_is_refused_by_its_variable(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    with pytest.raises(CommandError, match="OPENROUTER_API_KEY is empty"):
        run("--out", str(tmp_path), "--models", "qwen3.8-flash", "--usd-per-eur", "1.1")


def test_a_model_missing_from_the_price_list_is_refused(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    prices = tmp_path / "listing.json"
    prices.write_text(json.dumps({"data": []}))
    with pytest.raises(CommandError, match="openai/gpt-6-luna is not in OpenRouter's list"):
        run("--out", str(tmp_path), "--models", "gpt-6-luna", "--prices", str(prices), "--usd-per-eur", "1.1")


def test_a_run_writes_every_reply_and_the_tables(tmp_path, monkeypatch, fake_provider):
    fake_provider.reply(
        "POST",
        "/v1/chat/completions",
        always=True,
        sse=[openai_chunk("Son 2 Cajas Smash, 39,80 €. ¿Te lo preparo?", finish="stop"), openai_chunk(usage={"prompt_tokens": 2000, "completion_tokens": 50}), "[DONE]"],
    )
    monkeypatch.setattr(reach, "client", lambda candidate, keys: OpenAIProvider(api_key="sk-test", base_url=f"{fake_provider.url}/v1"))
    prices = tmp_path / "listing.json"
    prices.write_text(json.dumps(LISTING))
    out = tmp_path / "run"

    run("--out", str(out), "--models", "gpt-6-luna", "--levels", "off", "--cases", "order-01,question-01", "--prices", str(prices), "--usd-per-eur", "1.25")

    saved = json.loads((out / "results.json").read_text())
    assert saved["usd_per_eur"] == "1.25"
    assert saved["prices"]["gpt-6-luna"] == {"input": "0.1", "output": "0.5", "cache_read": "0.01", "cache_write": None}
    assert [(item["model_id"], item["level"], item["case"], item["failures"]) for item in saved["replies"]] == [
        ("gpt-6-luna", "off", "order-01", []),
        ("gpt-6-luna", "off", "question-01", ["reply_missing:16:30|16.30|cuatro y media"]),
    ]
    first = saved["replies"][0]
    assert first["tokens"] == {"input": 2000, "output": 50, "cache_read": 0, "cache_write": 0, "reasoning": 0}
    assert first["text"] == "Son 2 Cajas Smash, 39,80 €. ¿Te lo preparo?" and first["rounds"] == 1 and first["error"] == ""
    report = (out / "report.md").read_text()
    assert "| OpenAI gpt-6-luna | small | off | 1/2 (50 %) | 1/1 | - | - | 0/1 | - | - | - | 2000 | 0 | 0 | 50 | 0 |" in report
    assert "| order-01 | ✓ |" in report
    assert "1 EUR = 1.25 USD" in report


def test_a_resumed_run_asks_only_what_the_previous_one_did_not_answer_without_error(tmp_path, monkeypatch, fake_provider):
    fake_provider.reply("POST", "/v1/chat/completions", always=True, sse=[openai_chunk("Cerramos a las 16:30.", finish="stop"), "[DONE]"])
    monkeypatch.setattr(reach, "client", lambda candidate, keys: OpenAIProvider(api_key="sk-test", base_url=f"{fake_provider.url}/v1"))
    prices = tmp_path / "listing.json"
    prices.write_text(json.dumps(LISTING))
    good = {"model_id": "gpt-6-luna", "level": "off", "case": "order-01", "text": "Son 39,80 € de Smash. ¿Te lo preparo?", "rounds": 2, "latency_ms": 900, "error": ""}
    good |= {"calls": [{"tool": "read", "operation": "sales_order.order.usual", "input": {}, "ok": True}], "tokens": {"input": 10, "output": 5, "cache_read": 0, "cache_write": 0, "reasoning": 0}}
    failed = {**good, "case": "question-01", "text": "", "calls": [], "error": "openai: overloaded"}
    looping = {**good, "case": "question-02", "text": "", "rounds": 8, "error": "too_many_rounds"}
    previous = tmp_path / "previous.json"
    previous.write_text(json.dumps({"replies": [good, failed, looping]}))
    out = tmp_path / "run"
    cases = "order-01,question-01,question-02"

    run("--out", str(out), "--models", "gpt-6-luna", "--levels", "off", "--cases", cases, "--prices", str(prices), "--usd-per-eur", "1.25", "--resume", str(previous))

    assert len(fake_provider.requests) == 1
    replies = json.loads((out / "results.json").read_text())["replies"]
    assert [(item["case"], item["latency_ms"], item["calls"], item["failures"]) for item in replies][0] == ("order-01", 900, good["calls"], [])
    assert (replies[1]["case"], replies[1]["text"], replies[1]["failures"]) == ("question-01", "Cerramos a las 16:30.", [])
    assert (replies[2]["case"], replies[2]["error"], replies[2]["failures"]) == ("question-02", "too_many_rounds", ["error"])


def test_a_level_a_model_does_not_have_is_not_asked_of_it(tmp_path, monkeypatch, fake_provider):
    fake_provider.reply("POST", "/v1/chat/completions", always=True, sse=[openai_chunk("Cerramos a las 16:30.", finish="stop"), "[DONE]"])
    asked = []

    def fake_client(candidate, keys):
        asked.append(candidate.model_id)
        return OpenAIProvider(api_key="sk-test", base_url=f"{fake_provider.url}/v1")

    monkeypatch.setattr(reach, "client", fake_client)
    prices = tmp_path / "listing.json"
    listing = {"data": [{"id": item.listed_as, "pricing": {"prompt": "0.000001", "completion": "0.000002"}} for item in reach.CANDIDATES]}
    prices.write_text(json.dumps(listing))
    out = tmp_path / "run"

    run("--out", str(out), "--models", "gpt-6-luna,qwen3.8-flash", "--levels", "off,high", "--cases", "question-01", "--prices", str(prices), "--usd-per-eur", "1.25")

    replies = json.loads((out / "results.json").read_text())["replies"]
    assert [(item["model_id"], item["level"]) for item in replies] == [("gpt-6-luna", "off"), ("gpt-6-luna", "high"), ("qwen3.8-flash", "off")]


def test_a_price_is_written_as_a_plain_number():
    from decimal import Decimal

    from assistant.management.commands.agent_exam import price_fields

    assert price_fields(reach.Prices(Decimal("1E+1"), Decimal("0.5"), None, Decimal("2.50"))) == {"input": "10", "output": "0.5", "cache_read": None, "cache_write": "2.5"}
