"""``/robots.txt`` and ``/llms.txt``.

robots.txt: the answer engines reach the public web and nothing else. A robots.txt client obeys exactly ONE group,
the most specific that matches its token, so a named group REPLACES ``*``: each named group repeats every private
path, asserted agent by agent and by a real parser.

llms.txt: what ERPlora is, then the pages that answer what buyers ask, and their Spanish addresses. It links only
pages that exist (``LLMS_SECTIONS``) and has no apps section without listed apps.
"""

import re
from urllib.robotparser import RobotFileParser

import pytest
from django.urls import reverse
from django.utils import translation

from public import seo
from public.crawlers import ANSWER_ENGINE_AGENTS, private_prefixes
from public.tests.industry_pages import make_business_type

HOST = "localhost:8001"
ORIGIN = f"https://{HOST}"


def _groups(body: str) -> dict[str, list[str]]:
    """robots.txt as ``{user-agent: [directive lines]}``; consecutive ``User-agent:`` lines share
    one group, as a real client reads it."""
    groups: dict[str, list[str]] = {}
    current: list[str] = []
    pending: list[str] = []
    for raw in body.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        field, _, value = line.partition(":")
        field, value = field.strip().lower(), value.strip()
        if field == "user-agent":
            if current:
                current, pending = [], []
            pending.append(value)
            groups.setdefault(value, [])
            continue
        if not pending:
            continue  # a site-wide line (Sitemap:) belongs to no group
        current = [line]
        for agent in pending:
            groups[agent].append(line)
    return groups


@pytest.fixture
def robots(client, db):
    response = client.get("/robots.txt", HTTP_HOST=HOST)
    assert response.status_code == 200
    assert response["Content-Type"].startswith("text/plain")
    return response.content.decode()


@pytest.fixture
def parser(robots):
    robot_parser = RobotFileParser()
    robot_parser.parse(robots.splitlines())
    return robot_parser


@pytest.mark.parametrize("agent", ANSWER_ENGINE_AGENTS)
def test_each_answer_engine_has_its_own_group_and_may_crawl(robots, agent):
    groups = _groups(robots)

    assert agent in groups
    assert "Allow: /" in groups[agent]


@pytest.mark.parametrize("agent", [*ANSWER_ENGINE_AGENTS, "*"])
@pytest.mark.parametrize("prefix", private_prefixes())
def test_every_group_disallows_every_private_prefix(robots, agent, prefix):
    assert f"Disallow: {prefix}" in _groups(robots)[agent]


def test_the_sitemap_is_advertised_on_the_requests_host(robots):
    assert f"Sitemap: {ORIGIN}/sitemap.xml" in robots


def test_the_public_web_itself_is_crawlable(robots):
    assert "Disallow: /\n" not in robots


@pytest.mark.parametrize("agent", [*ANSWER_ENGINE_AGENTS, "*", "Googlebot"])
def test_a_real_parser_lets_every_agent_onto_the_public_web(parser, agent):
    assert parser.can_fetch(agent, f"{ORIGIN}/")
    assert parser.can_fetch(agent, f"{ORIGIN}/en/pricing/")
    assert parser.can_fetch(agent, f"{ORIGIN}/es/apps/inventory/")


@pytest.mark.parametrize("agent", [*ANSWER_ENGINE_AGENTS, "*", "Googlebot"])
@pytest.mark.parametrize(
    "path",
    [
        "/admin/",
        "/accounts/login/",
        "/api/me",
        "/_allauth/browser/v1/auth/session",
        "/internal/auth/redeem",
        "/hub-login/",
        "/launch",
        "/login",
        "/password/reset/key/abc",
        "/verify-email",
        "/2fa",
        "/reauthenticate",
    ],
)
def test_a_real_parser_keeps_every_agent_out_of_the_private_half(parser, agent, path):
    assert not parser.can_fetch(agent, f"{ORIGIN}{path}")


def test_the_check_would_catch_the_regression(robots):
    """Strip the repeated ``Disallow:`` lines from the named groups (the mistake this guards) and
    the parser must let GPTBot into the admin, or the assertions above prove nothing."""
    naive = []
    in_star_group = False
    for line in robots.splitlines():
        if line.startswith("User-agent:"):
            in_star_group = line.strip() == "User-agent: *"
        if line.startswith("Disallow:") and not in_star_group:
            continue
        naive.append(line)
    robot_parser = RobotFileParser()
    robot_parser.parse(naive)

    assert robot_parser.can_fetch("GPTBot", f"{ORIGIN}/admin/")


# llms.txt


@pytest.fixture
def llms(client, db):
    response = client.get("/llms.txt", HTTP_HOST=HOST)
    assert response.status_code == 200
    return response


def test_llms_is_plain_text_in_utf8(llms):
    assert llms["Content-Type"] == "text/plain; charset=utf-8"


def test_llms_opens_with_the_product_name_as_an_h1(llms):
    assert llms.content.decode().splitlines()[0] == "# ERPlora"


def test_llms_says_what_erplora_is_before_linking_anything(llms):
    summary = llms.content.decode().splitlines()[2]

    assert summary.startswith("> ")
    assert "ERP" in summary and "POS" in summary


def test_llms_tells_the_assistant_and_the_agent_apart_before_linking_anything(llms):
    introduction = llms.content.decode().split("## ", 1)[0]

    assert "assistant helps the person using ERPlora, on every plan" in introduction
    assert "agent works for the business when nobody is there" in introduction and "paid plans" in introduction


@pytest.mark.parametrize("prefix", private_prefixes())
def test_llms_never_mentions_the_private_half(llms, prefix):
    """A reading list: a private path here is an invitation."""
    assert prefix not in llms.content.decode()


def test_llms_has_no_apps_section_without_the_catalogue(llms):
    """Without listed apps the block is omitted; the store's listed apps bring it."""
    assert "## Apps" not in llms.content.decode()


@pytest.mark.django_db
@pytest.mark.parametrize("headers", [{}, {"HTTP_ACCEPT_LANGUAGE": "es-ES,es;q=0.9"}])
def test_a_registered_page_is_listed_with_its_english_absolute_url(client, monkeypatch, headers):
    """Whatever language asks for the file: it is one address, and its English part links English pages."""
    monkeypatch.setattr(
        seo,
        "LLMS_SECTIONS",
        (("Start here", (("public:about", "About", "who builds it."),)),),
    )

    body = client.get("/llms.txt", HTTP_HOST=HOST, **headers).content.decode()

    assert "## Start here" in body
    assert f"- [About]({ORIGIN}/en/about/): who builds it." in body


@pytest.mark.django_db
def test_every_link_carries_the_language_of_its_part(client, llms):
    """English addresses before «Pages in Spanish», Spanish ones after it: never one without a prefix."""
    english, spanish = llms.content.decode().split("## Pages in Spanish", 1)

    for part, prefix in ((english, "/en/"), (spanish, "/es/")):
        links = re.findall(r"\]\((https://[^)]+)\)", part)
        assert links
        assert [link for link in links if not link.startswith(f"{ORIGIN}{prefix}")] == []


@pytest.mark.django_db
def test_an_empty_section_is_omitted(client, monkeypatch):
    monkeypatch.setattr(seo, "LLMS_SECTIONS", (("Start here", ()),))

    assert (
        "## Start here" not in client.get("/llms.txt", HTTP_HOST=HOST).content.decode()
    )


@pytest.mark.django_db
def test_every_linked_page_exists(client, llms):
    """A link in llms.txt is quoted verbatim by a model: it must answer 200."""
    links = re.findall(r"\]\((https://[^)]+)\)", llms.content.decode())

    assert links, "no link found: a loop over nothing proves nothing"
    for link in links:
        assert link.startswith(f"{ORIGIN}/"), link
        assert (
            client.get(link.removeprefix(ORIGIN), HTTP_HOST=HOST).status_code == 200
        ), link


@pytest.mark.django_db
def test_llms_links_the_spanish_address_of_every_page_to_start_with(llms):
    """A model asked in Spanish cites the Spanish page, not the English one."""
    spanish = llms.content.decode().split("## Pages in Spanish", 1)[1]
    (start_here,) = (pages for title, pages in seo.LLMS_SECTIONS if title == "Start here")

    for name, text, _note in start_here:
        with translation.override("es"):
            address = f"{ORIGIN}{reverse(name)}"
        assert address.startswith(f"{ORIGIN}/es/")
        assert f"- [{text}]({address})" in spanish


@pytest.mark.django_db
def test_llms_lists_every_active_business_type_at_both_addresses(client):
    make_business_type("bar", name_en="Bar", name_es="Bar")
    make_business_type("hair_salon", name_en="Hair salon", name_es="Peluquería")
    make_business_type("retired", is_active=False)

    english, spanish = client.get("/llms.txt", HTTP_HOST=HOST).content.decode().split("## Pages in Spanish", 1)
    section = english.split("## Industries\n", 1)[1].split("\n## ", 1)[0]

    assert re.findall(r"^- .*$", section, re.M) == [
        f"- [Bar]({ORIGIN}/en/industries/bar/)",
        f"- [Hair salon]({ORIGIN}/en/industries/hair_salon/)",
    ]
    assert f"- [Peluquería]({ORIGIN}/es/sectores/hair_salon/)" in spanish
    assert "retired" not in english + spanish


@pytest.mark.django_db
def test_llms_has_no_industries_section_without_business_types(llms):
    assert "## Industries" not in llms.content.decode()


# Outside prod (pre.erplora.com) nothing is crawled: pre is the team's, and
# a copy of the public web in an index would compete with erplora.com.


@pytest.mark.django_db
def test_outside_prod_robots_txt_disallows_everything(client, settings):
    settings.ERPLORA_ENVIRONMENT = "prod"
    settings.PUBLIC_INDEXING_ENABLED = False

    response = client.get("/robots.txt", HTTP_HOST=HOST)
    body = response.content.decode()

    assert response.status_code == 200
    assert response["Content-Type"].startswith("text/plain")
    assert body == "User-agent: *\nDisallow: /\n"
    robot_parser = RobotFileParser()
    robot_parser.parse(body.splitlines())
    for agent in [*ANSWER_ENGINE_AGENTS, "*", "Googlebot"]:
        assert not robot_parser.can_fetch(agent, f"{ORIGIN}/")
        assert not robot_parser.can_fetch(agent, f"{ORIGIN}/features/")
