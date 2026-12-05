"""The Spanish names of the taxonomy join two nouns with «de»: «Despacho de abogados», not «Despacho Abogados».

After a head noun («despacho», «empresa», «tienda»…) comes «de»/«del» or one of the adjectives pinned here. Any other
word is a second noun glued on without its preposition. An acronym («Servicios IT») is left alone.
"""

import json
import re

import pytest

from hubs.management.commands.seed_taxonomy import TAXONOMY_FILE

HEAD_NOUNS = {
    "administración",
    "agencia",
    "alquiler",
    "asesoría",
    "bar",
    "centro",
    "clínica",
    "consulta",
    "despacho",
    "distribuidor",
    "distribuidora",
    "empresa",
    "estudio",
    "gestión",
    "laboratorio",
    "local",
    "línea",
    "negocio",
    "operador",
    "restaurante",
    "servicios",
    "taller",
    "tienda",
}
PREPOSITIONS = {"de", "del"}
#: The words the seed puts after a head noun because they qualify it: «Clínica Dental», «Taller Mecánico».
ADJECTIVES = {
    "clínico",
    "dental",
    "deportivo",
    "educativo",
    "fiscal",
    "general",
    "informáticos",
    "inmobiliaria",
    "logística",
    "mayorista",
    "mecánico",
    "médico",
    "personales",
    "profesionales",
    "turístico",
    "veterinaria",
}

_SEGMENTS = re.compile(r"[/(),]")
_WORDS = re.compile(r"[^\W\d_]+")


def glued_nouns(text: str) -> list[str]:
    """Each «head noun + word» of ``text`` where the word is neither «de» nor a pinned adjective."""
    glued = []
    for segment in _SEGMENTS.split(text):
        words = _WORDS.findall(segment)
        glued += [
            f"{head} {word}"
            for head, word in zip(words, words[1:], strict=False)
            if head.lower() in HEAD_NOUNS and not word.isupper() and word.lower() not in PREPOSITIONS | ADJECTIVES
        ]
    return glued


def _spanish_names():
    data = json.loads(TAXONOMY_FILE.read_text(encoding="utf-8"))
    for collection in ("sectors", "activities"):
        for row in data[collection]:
            for field in ("name_es", "phrase_es"):
                if row.get(field):
                    yield f"{collection}:{row['code']}:{field}", row[field]


def test_every_spanish_name_of_the_seed_joins_its_nouns_with_de():
    glued = {key: pairs for key, text in _spanish_names() if (pairs := glued_nouns(text))}

    assert glued == {}


#: The names production was seeded with, before they had their «de».
FIRST_SEEDED = {
    "beauty_center": "Centro Estética / Belleza",
    "cleaning_company": "Empresa Limpieza",
    "law_firm": "Despacho Abogados",
    "maintenance_company": "Empresa Mantenimiento / SAT",
    "pet_shop": "Tienda Mascotas",
    "vacation_rental_mgmt": "Gestión Apartamentos Turísticos",
}


@pytest.mark.parametrize(("code", "first_seeded"), sorted(FIRST_SEEDED.items()))
def test_the_check_catches_the_names_production_was_first_seeded_with(code, first_seeded):
    assert glued_nouns(first_seeded)
    assert dict(_spanish_names())[f"activities:{code}:name_es"] != first_seeded


def test_an_adjective_or_an_acronym_after_a_head_noun_is_not_a_glued_noun():
    assert glued_nouns("Clínica Dental") == []
    assert glued_nouns("Servicios IT") == []
    assert glued_nouns("Clínica / Centro Médico") == []
