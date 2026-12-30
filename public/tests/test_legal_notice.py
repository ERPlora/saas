"""The legal notice, ``/legal/legal-notice/``."""

import pytest

from public.declaracion import current_declaration
from public.tests.pages import address
from public.tests.template_pages import region
from public.tests.test_site_consistency import shown

# --- Legal notice -----------------------------------------------------------------------------


@pytest.mark.django_db
def test_legal_notice_returns_200(client):
    assert client.get("/en/legal/legal-notice/").status_code == 200


@pytest.mark.django_db
def test_legal_notice_contains_company_data(client):
    html = client.get("/en/legal/legal-notice/").content.decode()

    assert "ERPLORA CLOUD S.L." in html
    assert "B27593136" in html


@pytest.mark.django_db
def test_legal_notice_gives_the_legal_contact_address(client):
    html = client.get("/en/legal/legal-notice/").content.decode()

    assert 'href="mailto:legal@erplora.com"' in html


REGISTRY = {
    "en": "Commercial registry: Registered in the Commercial Registry of Madrid (Registro Mercantil de Madrid), "
    "sheet M-883235, 1st entry. EUID: ES28065.082468086",
    "es": "Datos registrales: Inscrita en el Registro Mercantil de Madrid, hoja M-883235, inscripción 1ª. "
    "EUID: ES28065.082468086",
}
REGISTERED_OFFICE = {
    "en": "Registered address: Avda. de Lisboa, 17, 2º C — 28822 Coslada (Madrid), España",
    "es": "Domicilio social: Avda. de Lisboa, 17, 2º C — 28822 Coslada (Madrid), España",
}


def owner_identification(client, language: str) -> str:
    html = client.get(address("/en/legal/legal-notice/", language)).content.decode()
    return " ".join(shown(region(html, "<article", "</article>")).split())


@pytest.mark.django_db
@pytest.mark.parametrize("language", ["en", "es"])
def test_legal_notice_gives_the_commercial_registry_entry(client, language):
    assert REGISTRY[language] in owner_identification(client, language)


@pytest.mark.django_db
@pytest.mark.parametrize("language", ["en", "es"])
def test_legal_notice_gives_the_registered_office_as_the_declaration_does(client, language):
    assert REGISTERED_OFFICE[language] in owner_identification(client, language)
    assert REGISTERED_OFFICE[language].split(": ", 1)[1] in current_declaration().text
