"""The description of each business type names only what the apps do: it is the small print of its public page
(PUBLIC-F05), read by who arrives from a search engine as what they will get (PUBLIC-F07)."""

import json
import re

import pytest

from hubs.management.commands.seed_taxonomy import TAXONOMY_FILE

#: What no app does, in the words a description would sell it with. A feature that ships leaves the list.
UNSHIPPED = {
    "en": (
        r"odontogram|treatment plan|consent|insurance|prescription|patient|clinical|vaccin|encrypted|video|test catalog"
        r"|kiosk|multi-platform|delivery integration|offline|recipe|\bBOM\b|bills? of materials|\bMRP\b|work orders?"
        r"|repair orders?|production|quality|traceab|\blots?\b|batch|expir|serial number|warrant|scale|barcode scan"
        r"|room management|check-in|housekeeping|channel manager|availability calendar|owner (?:reporting|payout)"
        r"|itinerar|supplier booking|group booking|fleet|routes?\b|shipment|courier|proof of delivery|van inventory"
        r"|location management|warehouse|membership|recurring|access control|class(?:es)? (?:booking|schedule)|circuit"
        r"|enrol|exam|certif|live session|subscription|portal|case management|deadlines?, |court|timesheet|hourly"
        r"|pipeline|helpdesk|ticket|\bSLA\b|contract|licen[cs]e|fiscal calendar|document management|multi-client"
        r"|listing|matching|lease|rent collection|loyalty|variant|collections|financing|trade-in|lottery|controlled"
        r"|portfolio|\bAI\b"
    ),
    "es": (
        r"odontograma|planes de tratamiento|consentimiento|asegurador|\brecetas?\b|paciente|clínico|vacuna|cifrad|vídeo"
        r"|videoconsulta|muestras|kiosco|multi-plataforma|integración|offline|\bBOM\b|escandallo|listas de materiales"
        r"|\bMRP\b|órdenes de|partes? (?:de )?trabajo|producción|calidad|trazabilidad|\blotes?\b|caducidad|número de serie"
        r"|garantía|balanza|báscula|lectura de códigos|gestión de habitaciones|check-in|housekeeping|channel manager"
        r"|calendario de disponibilidad|propietarios?\b|itinerario|grupales|flota|rutas?\b|envíos|repartidores"
        r"|confirmación de entrega|furgoneta|stock móvil|ubicaciones|almacén\b|membresía|cuotas|recurrente"
        r"|control (?:de )?acceso|reserva (?:de )?clases|circuito|matriculación|exámenes|certificaci|sesiones en directo"
        r"|suscripci|portal|expediente|plazos judiciales|timesheet|horas\b|pipeline|helpdesk|tickets|\bSLA\b|contratos"
        r"|licencias|calendario fiscal|gestión documental|multi-cliente|matching|alquileres|fidelización|variantes"
        r"|colecciones|financiación|trade-in|lotería|historial del cliente|portfolio|\bIA\b"
    ),
}
#: Two nouns in a row where Spanish asks for a preposition, as the clipped descriptions were written;
#: «control horario» and «venta tomados por» are whole.
CLIPPED = re.compile(
    r"\b(?:agenda|ficha|fichas|bonos|venta|reserva|control|gestión|presupuestos|tienda|centro|despacho|facturación)"
    r" (?!de\b|del\b|a\b|al\b|en\b|por\b|para\b|que\b|con\b|y\b|e\b|online\b|horario\b|tomados\b)[a-záéíóúñ]+",
    re.I,
)

#: What each public page said before, to see the guards catch it.
ONCE_PROMISED = {
    "en": (
        "Dental clinic with patient odontogram, treatment plans, appointment scheduling, consent forms, and insurance "
        "billing",
        "Vacation rental property with availability calendar, channel manager, cleaning coordination",
        "Fast food restaurant with self-order kiosk, kitchen display system",
    ),
    "es": (
        "Hotel con gestión de habitaciones, reservas, check-in/out, housekeeping, restaurante y facturación",
        "Manufactura o fábrica con listas de materiales, órdenes de fabricación, MRP",
        "Panadería o pastelería con obrador, BOM/recetas, control de caducidad y gestión de lotes",
    ),
}
ONCE_CLIPPED = (
    "Peluquería con agenda citas, ficha fórmulas, comisiones, venta productos",
    "Centro estética con agenda cabina, bonos sesiones, consentimientos",
    "Tienda mascotas con ficha mascota, suscripciones pienso, peluquería canina",
    "Despacho abogados con expedientes, timesheet legal, plazos judiciales",
)


def descriptions(language: str) -> dict[str, str]:
    rows = json.loads(TAXONOMY_FILE.read_text(encoding="utf-8"))["activities"]
    return {row["code"]: row[f"description_{language}"] for row in rows}


def unshipped_in(text: str, language: str) -> list[str]:
    return re.findall(UNSHIPPED[language], text, re.I)


@pytest.mark.parametrize("language", ["en", "es"])
def test_no_description_promises_what_no_app_does(language):
    promised = {code: found for code, text in descriptions(language).items() if (found := unshipped_in(text, language))}

    assert promised == {}


def test_no_spanish_description_is_written_in_clipped_words():
    clipped = {code: found for code, text in descriptions("es").items() if (found := CLIPPED.findall(text))}

    assert clipped == {}


def test_a_type_has_its_description_in_both_languages_or_in_none():
    english, spanish = descriptions("en"), descriptions("es")

    assert [code for code in english if bool(english[code]) != bool(spanish[code])] == []


@pytest.mark.parametrize(("language", "text"), [(lang, text) for lang, texts in ONCE_PROMISED.items() for text in texts])
def test_the_guard_catches_what_the_pages_once_promised(language, text):
    assert unshipped_in(text, language)


@pytest.mark.parametrize("text", ONCE_CLIPPED)
def test_the_guard_catches_the_clipped_words_of_before(text):
    assert CLIPPED.findall(text)
