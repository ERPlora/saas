"""ASSISTANT-F12 · The conversation the model reads: the request in progress and the one before whole, the older ones
lighter.

A request is a message of the person and everything that answered it. What an older request's tools returned reaches
the model as a short note that says the call was done, or as its error when it was not, and the older requests that do
not fit the budget go, oldest first and whole.
"""

import json

import pytest
from live import assistant as shared

from assistant import history
from assistant.turn import prepare


def user(text: str) -> dict:
    return {"role": "user", "content": text}


def calling(call_id: str, name: str = "inventory_product_list") -> dict:
    return {
        "role": "assistant",
        "content": "",
        "tool_calls": [{"id": call_id, "type": "function", "function": {"name": name, "arguments": "{}"}}],
    }


def result(call_id: str, content: str) -> dict:
    return {"role": "tool", "tool_call_id": call_id, "content": content}


def reply(text: str) -> dict:
    return {"role": "assistant", "content": text}


def request(n: int, size: int = 2_000) -> list[dict]:
    """The person's request ``n``, the model's call of a tool, its result of ``size`` characters and its reply."""
    return [user(f"question {n}"), calling(f"call_{n}"), result(f"call_{n}", "r" * size), reply(f"answer {n}")]


def noted(request: list[dict]) -> list[dict]:
    """``request`` with its tool's result as the note."""
    return [{**message, "content": history.CLEARED} if message["role"] == "tool" else message for message in request]


def tokens_of(messages: list[dict]) -> int:
    return sum(history.tokens(message) for message in messages)


class TestWhatGoesWhole:
    def test_the_request_in_progress_and_the_one_before_go_whole_and_an_older_result_as_a_note(self):
        in_progress = request(3)[:3]

        window = history.window([*request(1), *request(2), *in_progress])

        assert window == [*noted(request(1)), *request(2), *in_progress]

    def test_an_answer_to_the_models_question_finds_what_its_request_read(self):
        asked = [user("Raise the cake to 6.50"), calling("call_1"), result("call_1", "c" * 3_000), reply("Which one?")]
        conversation = [*request(0), *asked, user("The cheese one")]

        assert history.window(conversation) == [*noted(request(0)), *asked, user("The cheese one")]

    def test_every_round_of_the_request_in_progress_goes_whole(self):
        in_progress = [*request(3), calling("call_9"), result("call_9", "s" * 3_000)]

        assert history.window([*request(1), *request(2), *in_progress])[8:] == in_progress

    def test_the_result_of_an_answer_to_the_persons_card_belongs_to_its_request(self):
        """A card's yes is not a message of the person: the Hub answers the call with its result, in the same
        request."""
        card = [user("Raise the cheesecake to 6.50"), calling("call_5", "inventory_product_update"), result("call_5", "u" * 500), reply("Done.")]

        window = history.window([*request(1), *card, user("Thanks")])

        assert window == [*noted(request(1)), *card, user("Thanks")]

    def test_what_the_person_and_the_model_wrote_in_an_older_request_stays_as_it_is(self):
        older = [user("Which products " * 20), calling("call_1"), result("call_1", "r" * 2_000), reply("You have these " * 20)]

        window = history.window([*older, *request(2), user("question 3")])

        assert window[:4] == noted(older)

    def test_a_result_no_longer_than_its_note_stays_as_it_is(self):
        short = '{"ok": true}'
        older = [user("question 1"), calling("call_1"), result("call_1", short), reply("Done.")]

        assert history.window([*older, *request(2), user("question 3")])[2]["content"] == short

    def test_a_conversation_without_a_message_of_the_person_goes_as_it_is(self):
        conversation = [reply("Hello"), calling("call_1"), result("call_1", "r" * 500)]

        assert history.window(conversation) == conversation


def done(call_id: str, name: str, content: str, asked: str) -> list[dict]:
    """A request of one call: the person's words, the call, its result and the model's reply."""
    return [user(asked), calling(call_id, name), result(call_id, content), reply(f"About «{asked}»: this is how it ended.")]


def results_read(conversation: list[dict]) -> list[str]:
    """The tools' results of ``conversation`` as the model gets them."""
    return [message["content"] for message in prepare(conversation, "") if message["role"] == "tool"]


BOOKED = json.dumps({"id": "0190a3b4", "customer": "Lucía", "starts_at": "2026-12-30T14:00", "notes": "n" * 400})
DELETED = json.dumps({"deleted": True, "appointment": json.loads(BOOKED)})
LISTED = json.dumps({"rows": [{"name": f"Product {n}", "stock": n} for n in range(50)]})
NOT_DONE = {
    "cancelled": shared.error_content("base.assistant_not_confirmed", "The person said no: nothing was done. " * 6),
    "stopped": shared.stopped().content,
    "refused": shared.error_content("permission_denied", "Your role does not let you do this. " * 8),
    "failed": shared.error_content("appointment.slot_taken", "That time is taken. " * 12, {"starts_at": "taken"}),
}


class TestHowAnOlderCallEnded:
    """Read as a result that never came, the note made the model take back what it had done."""

    def test_the_note_says_the_call_went_through_and_its_result_was_had(self):
        assert history.CLEARED == (
            "[Cleared to save space: this call went through, and you had its whole result when you answered. What it "
            "gave may have changed since: to say how things are now, read them again.]"
        )

    def test_what_was_booked_and_deleted_reaches_the_third_request_as_done(self):
        conversation = [
            *done("call_1", "appointment__appointment__create", BOOKED, "Book Lucía at 14:00"),
            *done("call_2", "appointment__appointment__delete", DELETED, "Delete it"),
            user("What did you do in this conversation?"),
        ]

        assert results_read(conversation) == [history.CLEARED, DELETED]
        assert results_read([*conversation, reply("I booked it and deleted it."), user("Sure?")]) == [history.CLEARED, history.CLEARED]

    def test_an_old_read_never_reaches_the_model_as_todays_data(self):
        conversation = [*done("call_1", "inventory__product__list", LISTED, "What stock is left?"), *request(2), user("And now?")]

        assert results_read(conversation)[0] == history.CLEARED

    @pytest.mark.parametrize("how", NOT_DONE)
    def test_a_call_that_was_not_done_keeps_its_own_words(self, how):
        conversation = [*done("call_1", "appointment__appointment__create", NOT_DONE[how], "Book it"), *request(2), user("Did you?")]

        assert results_read(conversation)[0] == NOT_DONE[how]

    def test_an_edit_the_person_said_no_to_keeps_the_no_and_how_its_data_stay(self):
        content = json.dumps({"as_it_stands": {"price": "6,00 €"}, **json.loads(NOT_DONE["cancelled"])})
        conversation = [*done("call_1", "inventory__product__update", content, "Raise the cake"), *request(2), user("Did you?")]

        assert results_read(conversation)[0] == content

    def test_a_calculation_that_failed_inside_its_answer_keeps_its_error(self):
        """The call went through and what it answers is that it failed: it is not told as done."""
        content = json.dumps({"status": "failed", "outputs": [], "error": {"reason": "timeout", "message": "Too long. " * 30}})

        assert results_read([*done("call_1", "reports__block__run", content, "Sum"), *request(2), user("Ok")])[0] == content

    @pytest.mark.parametrize("empty", [None, "", {}])
    def test_an_answer_whose_error_is_empty_went_through(self, empty):
        content = json.dumps({"error": empty, "rows": ["r" * 400]})

        assert results_read([*done("call_1", "printing__job__list", content, "Jobs"), *request(2), user("Ok")])[0] == history.CLEARED

    @pytest.mark.parametrize(
        "content",
        ["w" * 400, json.dumps(["r" * 400]), json.dumps("t" * 400), pytest.param("[" * 100_000, id="nested-too-deep")],
    )
    def test_a_result_that_is_no_object_went_through(self, content):
        """Also one nested deeper than its reading goes: the conversation comes from the browser."""
        assert results_read([*done("call_1", "page__read", content, "Read"), *request(2), user("Ok")])[0] == history.CLEARED

    def test_in_five_requests_each_call_says_how_it_ended_and_stays_said_so(self):
        """What the model reads of a call no longer changes once its request is an older one, so the provider's cache
        reads it again."""
        told = [
            done("call_1", "inventory__product__list", LISTED, "What stock is left?"),
            done("call_2", "appointment__appointment__create", BOOKED, "Book Lucía"),
            done("call_3", "appointment__appointment__delete", NOT_DONE["cancelled"], "Delete it"),
            done("call_4", "appointment__appointment__delete", DELETED, "Yes, delete it"),
        ]
        fifth = [*sum(told, []), user("What did you do?")]
        sixth = [*fifth, reply("This."), user("Thanks")]

        assert results_read(fifth) == [history.CLEARED, history.CLEARED, NOT_DONE["cancelled"], DELETED]
        assert prepare(sixth, "")[: 1 + 4 * 3] == prepare(fifth, "")[: 1 + 4 * 3]


class TestTheBudget:
    def test_the_older_requests_that_do_not_fit_go_oldest_first_and_whole(self, monkeypatch):
        requests = [request(n, size=400) for n in range(1, 6)]
        monkeypatch.setattr(history, "BUDGET_TOKENS", tokens_of([*noted(requests[2]), *noted(requests[3])]))

        window = history.window([*sum(requests, []), user("now")])

        assert [message["content"] for message in window if message["role"] == "user"] == [
            "question 3",
            "question 4",
            "question 5",
            "now",
        ]

    def test_a_budget_just_short_of_a_request_leaves_it_out(self, monkeypatch):
        requests = [request(n, size=400) for n in range(1, 5)]
        monkeypatch.setattr(history, "BUDGET_TOKENS", tokens_of([*noted(requests[1]), *noted(requests[2])]) - 1)

        window = history.window([*sum(requests, []), user("now")])

        assert window[0] == user("question 3")

    def test_an_older_result_counts_as_its_note(self, monkeypatch):
        """An older request with a result far over the budget still fits once its result is the note."""
        monkeypatch.setattr(history, "BUDGET_TOKENS", 200)

        window = history.window([*request(1, size=50_000), *request(2), user("now")])

        assert window[0] == user("question 1")

    def test_the_request_in_progress_and_the_one_before_go_whole_even_over_the_budget(self, monkeypatch):
        monkeypatch.setattr(history, "BUDGET_TOKENS", 50)
        in_progress = request(3, size=40_000)[:3]

        window = history.window([*request(1), *request(2, size=40_000), *in_progress])

        assert window == [*request(2, size=40_000), *in_progress]

    def test_the_rounds_of_the_request_in_progress_leave_the_older_ones_as_they_were(self, monkeypatch):
        """Its rounds grow its size; the older requests the model reads stay the same, so the provider's cache reads
        them again on the next round."""
        older = [request(n) for n in range(1, 4)]
        monkeypatch.setattr(history, "BUDGET_TOKENS", tokens_of(sum(map(noted, older), [])))
        first_round = [*sum(older, []), *request(4), user("now")]
        later_round = [*first_round, calling("call_9"), result("call_9", "z" * 60_000)]

        assert history.window(later_round)[: len(first_round)] == history.window(first_round)
        assert history.window(later_round)[0] == user("question 1")

    def test_the_older_requests_the_model_reads_are_about_16_000_tokens(self):
        """With the budget as it ships: requests of about 1,000 tokens each, and only the newest that fit stay."""
        older = [[user(f"{n} " + "w" * 4_000), reply(f"answer {n}")] for n in range(40)]
        last = [*request(98), user("now")]

        kept = history.window([*sum(older, []), *last])[: -len(last)]

        assert kept == sum(older[-len(kept) // 2 :], [])
        assert 15_000 <= tokens_of(kept) <= 16_000

    def test_a_long_conversation_of_short_messages_is_not_cut_by_their_number(self):
        conversation = [user(f"message {n}") if n % 2 == 0 else reply(f"answer {n}") for n in range(150)]

        assert history.window(conversation) == conversation


class TestTheEstimate:
    def test_about_four_characters_are_a_token(self):
        assert 1_000 <= history.tokens(user("x" * 4_000)) <= 1_010

    def test_an_attachments_data_does_not_count(self):
        image = {"type": "image_url", "image_url": {"url": "data:image/png;base64," + "A" * 400_000}}

        assert history.tokens({"role": "user", "content": [{"type": "text", "text": "Look"}, image]}) < 100


class TestWhatAProviderRefuses:
    """A turn cut half way leaves the model's calls without their results, and a provider refuses a call without its
    result as it refuses a result without its call."""

    def test_a_call_without_its_result_goes_and_the_answered_ones_stay(self):
        both = {**calling("call_1"), "tool_calls": [*calling("call_1")["tool_calls"], *calling("call_2")["tool_calls"]]}

        sent = prepare([user("question 1"), both, result("call_1", "r"), user("question 1")], "")

        assert sent[1:] == [user("question 1"), calling("call_1"), result("call_1", "r"), user("question 1")]

    def test_what_the_model_said_with_calls_left_unanswered_stays_without_them(self):
        said = {**calling("call_1"), "content": "Let me look."}

        sent = prepare([user("question 1"), said, user("question 2")], "")

        assert sent[1:] == [user("question 1"), reply("Let me look."), user("question 2")]
