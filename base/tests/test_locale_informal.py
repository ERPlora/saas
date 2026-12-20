"""erplora.com's Spanish addresses the person as «tú», never as «usted».

Every page, mail and notice of the panel says «tú» («Introduce…», «Pulsa…», «tu cuenta»). A text that slips into
«usted» is nearly always one nobody wrote for erplora.com: a translation copied from a library or a default nobody
reread. This reads every compiled Spanish catalogue of the project, the one Django reads first and each app's; the
SPA's catalogues have the same guard in ``frontend/catalogue-informal.test.ts``, with ``formalMessages`` of
``@erplora/ui/testing``, and the account library's own error messages in ``accounts/tests/test_adapter_messages.py``.

What counts, and only it: «usted» itself; the thanks of a shop counter («gracias por su…»); a command with its pronoun
at the end («Asegúrese», «Inténtelo»); and a command that opens with a capital, as at the start of a sentence or in a
text in capitals («Introduzca…», «INTRODUZCA EL CÓDIGO»), or that follows «por favor». The capital is what tells the
command from the same verb in the third person («elija lo que elija»). «su» alone never counts, not even opening a
sentence: it is also «its», «her» and «their» («Su plan cambia el día 1.»).
"""

import gettext
import re
from pathlib import Path

from django.conf import settings

#: The commands a screen gives, in the form that addresses the person as «usted».
FORMAL_COMMANDS = (
    "introduzca|pulse|haga|seleccione|escriba|compruebe|revise|vuelva|contacte|espere|consulte|indique|elija|acepte|"
    "confirme|añada|rellene|cambie|elimine|abra|guarde|descargue|suba|inicie|cancele|verifique|recuerde|tenga|utilice|"
    "siga|copie|pegue|conecte|desconecte|proporcione|ingrese|especifique|corrija"
)

#: «usted», the counter's thanks and a command with its pronoun at the end, anywhere and in any case.
ALWAYS_FORMAL = re.compile(
    r"\bustede?s?\b|\bgracias por sus?\b|\bpor favor,?\s+(?:" + FORMAL_COMMANDS + r")\b"
    r"|\b(?:asegúrese|inténtelo|introdúzcal[oa]s?|póngase|diríjase|regístrese|contáctenos|escríbanos|llámenos"
    r"|disculpen?|perdone)\b",
    re.IGNORECASE,
)

#: A command in any case; it counts only when it opens with a capital.
COMMAND = re.compile(r"\b(?:" + FORMAL_COMMANDS + r")\b", re.IGNORECASE)


def addresses_as_usted(text: str) -> bool:
    return bool(ALWAYS_FORMAL.search(text)) or any(word[0].isupper() for word in COMMAND.findall(text))


def catalogues() -> list[Path]:
    """Every compiled Spanish catalogue of erplora.com: the project's and each app's."""
    root = Path(settings.BASE_DIR)
    return sorted([root / "locale/es/LC_MESSAGES/django.mo", *root.glob("*/locale/es/LC_MESSAGES/django.mo")])


def entries_of(path: Path) -> dict[str | tuple[str, int], str]:
    """``key → Spanish`` of the compiled catalogue ``path``, as Django reads it."""
    with path.open("rb") as compiled:
        return gettext.GNUTranslations(compiled)._catalog


def formal_messages(entries: dict[str | tuple[str, int], str]) -> set[str]:
    """Each message of a compiled catalogue's ``entries`` whose Spanish says «usted», as «message → Spanish»."""
    found = set()
    for key, text in entries.items():
        message = key if isinstance(key, str) else key[0]  # A plural form is keyed (message, index).
        message = message.split("\x04", 1)[-1]  # A contexted one is keyed «context\x04message».
        if message and addresses_as_usted(text):
            found.add(f"{message} → {text}")
    return found


def test_no_catalogue_addresses_the_person_as_usted():
    root = Path(settings.BASE_DIR)
    found = {f"{path.relative_to(root).parts[0]}: {said}" for path in catalogues() for said in formal_messages(entries_of(path))}
    assert found == set(), "\n".join(sorted(found))


def test_the_check_reads_the_project_and_every_app():
    read = {path.relative_to(settings.BASE_DIR).parts[0] for path in catalogues()}
    assert {"locale", "billing", "hubs", "public", "whatsapp"} <= read


def test_the_check_catches_usted_in_any_message():
    """In a message, a contexted one (keyed «context\x04message») or one form of a plural (keyed by its index)."""
    entries = {
        "Thank you for your purchase": "Gracias por su compra",
        "Are you sure?": "¿Está usted seguro?",
        "Too many failed login attempts. Try again later.": "Demasiados intentos fallidos. Inténtelo más tarde.",
        "Make sure the address is right.": "Asegúrese de que la dirección es correcta.",
        "- Select an option -": "- Seleccione una opción -",
        "ENTER THE CODE": "INTRODUZCA EL CÓDIGO",
        "sign in\x04Please type your current password.": "Por favor, escriba su contraseña actual.",
        ("%(count)s attempt left.", 0): "Te queda %(count)s intento.",
        ("%(count)s attempt left.", 1): "Quedan %(count)s intentos. Vuelva a intentarlo.",
    }
    assert formal_messages(entries) == {
        "Thank you for your purchase → Gracias por su compra",
        "Are you sure? → ¿Está usted seguro?",
        "Too many failed login attempts. Try again later. → Demasiados intentos fallidos. Inténtelo más tarde.",
        "Make sure the address is right. → Asegúrese de que la dirección es correcta.",
        "- Select an option - → - Seleccione una opción -",
        "ENTER THE CODE → INTRODUZCA EL CÓDIGO",
        "Please type your current password. → Por favor, escriba su contraseña actual.",
        "%(count)s attempt left. → Quedan %(count)s intentos. Vuelva a intentarlo.",
    }


def test_the_check_leaves_tu_and_the_third_person_alone():
    """«tú», «su» of a thing or of a third person, the same verb in the third person and a word that starts like a
    command («Pulsera») and «Su…» opening a sentence are no «usted»; nor is the catalogue's header, the empty message."""
    entries = {
        "": "Content-Type: text/plain; charset=UTF-8\nPlural-Forms: nplurals=2; plural=(n != 1);\nUsted: header\n",
        "Too many failed login attempts. Try again later.": "Demasiados intentos fallidos. Vuelve a intentarlo más tarde.",
        "Say which business: its name.": "Di qué negocio: su nombre.",
        "Let the customer cancel her booking": "Permitir que la clienta cancele su cita",
        "Whatever plan she picks.": "Cuenta igual, elija lo que elija.",
        "Event wristband": "Pulsera de evento",
        "Enter the code": "INTRODUCE EL CÓDIGO",
        "Its plan changes on the 1st.": "Su plan cambia el día 1.",
        "Make sure the address is right, then tap “Retry”.": "Asegúrate de que la dirección es correcta y pulsa «Reintentar».",
    }
    assert formal_messages(entries) == set()
