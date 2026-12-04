"""ASSISTANT-F25 · ASSISTANT-F27 · What people say in other words than the panel's: being «added» to a business is being
invited to it, an invitation is sent again without its name, and how something is done inside a business is answered
from its documentation. Each is offered its tool, or finds it by searching, and the instructions send a how-to question
to the documentation before anyone else.

Asked «has it arrived?» about a business the person was added to, the real model said that there were no invitations
without reading them; asked how a bill is split, it sent the person to the business's own assistant without searching.
"""

import pytest
from django.contrib.auth import get_user_model
from live import assistant as shared
from live.operations import get

from base import assistant, assistant_instructions

pytestmark = pytest.mark.django_db

MINE = "hubs.invitation.list_mine"
RESEND = "hubs.member.resend"
#: How near the top a search must leave the tool: what answers an invitation may come before the list of them.
NEAR = 3
DOCS = "assistant.docs.search"

#: Said of the invitations a person got, or of sending one again, in other phrases than the tool's ``asks``, on the web
#: and in the app's account surface.
SAID = [
    ("en", "my sister says she added me to her salon, has it arrived?", MINE, "web"),
    ("en", "a friend said he'd added me to help at his restaurant; has that come through?", MINE, "web"),
    ("es", "un amigo me dijo que me había metido en su restaurante para ayudarle; ¿me ha llegado eso?", MINE, "web"),
    ("es", "mi hermana dice que me ha añadido a su peluquería, ¿me ha llegado?", MINE, "app"),
    ("en", "my boss gave me access to his bakery, can you see it?", MINE, "web"),
    ("es", "me han dicho que me han dado acceso a un bar, ¿te sale?", MINE, "app"),
    ("es", "Tom no encuentra por ningún lado el correo para unirse a QA Base, ¿se lo repites?", RESEND, "app"),
    ("en", "Lucy can't find her joining email for QA Base, could you repeat it?", RESEND, "web"),
    ("es", "Ana ha perdido el correo de la invitación, ¿se lo repites?", RESEND, "web"),
]

#: What the model may search for when the words of a turn do not name the tool, in plain words.
SEARCHED = [
    ("en", "invitations I received", MINE),
    ("en", "businesses someone added me to", MINE),
    ("es", "invitaciones que he recibido", MINE),
    ("es", "me han añadido a un negocio", MINE),
    ("en", "send the joining email again", RESEND),
    ("es", "volver a mandar el correo para unirse", RESEND),
]


@pytest.fixture
def account():
    return get_user_model().objects.create_user(email="lena@example.com", password=None, first_name="Lena")


def offered(language: str, said: str, surface: str) -> list[str]:
    tools = assistant.role_catalog("account", surface=surface)
    return [op.name for op in assistant.relevant(tools, [said], language)]


@pytest.mark.parametrize(("language", "said", "tool", "surface"), SAID)
def test_what_is_said_in_other_words_is_offered_its_tool_at_once(language, said, tool, surface):
    assert tool in offered(language, said, surface)


@pytest.mark.parametrize(("language", "query", "tool"), SEARCHED)
def test_what_is_said_in_other_words_is_found_by_searching(language, query, tool):
    found = [op.name for op in assistant.found(assistant.role_catalog("account"), query, language)]

    assert tool in found[:NEAR], found


def test_sending_an_invitation_again_says_whom_it_is_for():
    """Asked «Tom no encuentra el correo para unirse, ¿se lo repites?», the real model gave Tom's address and offered in
    its text to send the invitation again."""
    assert "did not get it or cannot find it" in shared.description(get(RESEND))


def test_the_list_of_businesses_says_where_the_invitations_received_are():
    """It is read first when a person asks whether they were added to one: its rows are not what they were invited to."""
    assert shared.tool_name(MINE) in shared.description(get("hubs.business.list"))


@pytest.mark.parametrize("action", ["resend", "cancel", "change_role", "remove"])
def test_the_people_of_a_business_say_which_tool_acts_on_one(action):
    """Asked to send an invitation again, the model read the people of the business, said it could, and sent nothing."""
    said = shared.description(get("hubs.member.list"))

    assert action in get("hubs.member.list").output.model_json_schema()["$defs"]["MemberRowOut"]["properties"]["actions"]["items"]["enum"]
    assert shared.tool_name(f"hubs.member.{action}") in said


@pytest.mark.parametrize("sells", [True, False])
class TestTheInstructions:
    """How something is done is answered from the documentation, also inside a business; only what is inside it (its
    sales, its products) is asked of its assistant there."""

    def rule(self, sells: bool, words: str, *, docs: bool = True) -> str:
        text = assistant_instructions.instructions(
            language="en", account=assistant.Account("Lena"), screens={}, sells=sells, docs=docs
        )
        return next(rule for rule in " ".join(text.split()).split(" - ") if words in rule)

    def test_a_how_to_question_about_a_business_is_searched_for(self, sells):
        rule = self.rule(sells, "how-to questions")

        assert shared.tool_name(DOCS) in rule
        assert "its assistant there" not in rule

    def test_only_the_data_of_a_business_is_for_its_assistant(self, sells):
        """«What happens inside a business» took the how-to questions too, and won to the rule of the documentation."""
        rule = self.rule(sells, "its assistant there")

        assert "data inside a business" in rule and "what happens inside a business" not in rule

    def test_how_it_is_done_inside_a_business_is_searched_for_before_sending_anyone_there(self, sells):
        """With «but not for how it is done there», the real model still sent half the how-to questions to the business."""
        rule = self.rule(sells, "its assistant there")

        assert f"how it is done there, search first with `{shared.tool_name(DOCS)}`" in rule

    def test_a_change_asked_as_a_question_is_asked_for(self, sells):
        """Asked «¿se lo repites?», the real model offered in its text to send the invitation again instead of its card."""
        rule = self.rule(sells, "To change something")

        assert "even when asked as a question" in rule.partition("call its tool")[0]

    def test_what_is_inside_a_business_is_asked_of_its_assistant_and_never_of_the_panel(self, sells):
        rule = self.rule(sells, "its assistant there")

        assert "sales" in rule

    def test_without_the_documentation_search_nobody_is_sent_to_it(self, sells):
        text = assistant_instructions.instructions(
            language="en", account=assistant.Account("Lena"), screens={}, sells=sells, docs=False
        )

        assert shared.tool_name(DOCS) not in text
        assert "its assistant there" in " ".join(text.split())
        assert "how it is done there" not in " ".join(text.split())
