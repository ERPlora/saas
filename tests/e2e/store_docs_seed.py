"""The app the store's e2e opens (store-docs.spec.ts): seeded before the run, removed after it.

``uv run python tests/e2e/store_docs_seed.py seed|clear`` from the repo, against the local
database of ``.env``. The rows are the ones the Hub's ``register_apps`` would write
(``apps/tests/factories.py``): a listed app whose Spanish documentation holds a Mermaid diagram, two
addresses longer than a phone's line (one in code, one in plain text) and a table wider than a
phone, and no English one, so the page also shows the «only in Spanish» notice;
it requires a premium app, so its overview also paints the «Required apps» card; its name holds a word as long as
the real ones («Customers», «Impuestos»), which a phone has to show whole.
It has a video in each language (store-video.spec.ts), and its one task a short video in each language
(store-docs-videos.spec.ts); the app it requires has none.
"""

import os
import sys
from pathlib import Path

SAAS_DIR = Path(__file__).resolve().parents[2]
APP_ID = "e2e_store_docs"
REQUIRED_ID = "e2e_store_base"
VIDEOS = {"es": "DOqTuM2fCJE", "en": "uFhhYJm3Mr8"}
FLOW_VIDEOS = {"E2E-F01": {"es": ["aBcDeFgHiJk"], "en": ["kJiHgFeDcBa"]}}
DOC = """# Documentación de prueba

Un diagrama del flujo de una venta:

```mermaid
graph TD
    Ticket[Ticket abierto] --> Cobro[Cobro]
    Cobro --> Factura[Factura VeriFactu]
```

Los clientes reservan en `https://<negocio>.erplora.com/p/<negocio>/book/<enlace>`.

- Las reseñas salen como pide Google (https://developers.google.com/maps/documentation/places/web-service/policies).

Quién puede qué:

| Permiso | Propietario | Administrador | Responsable | Empleado |
|---|---|---|---|---|
| Abrir y cerrar la caja | Sí | Sí | Sí | No |
| Cambiar los precios | Sí | Sí | No | No |
| `appointment.customer_cancellation_disabled` | Sí | Sí | No | No |

## Flujos

### E2E-F01 Cobrar una venta
Estado: hecho
Pasos:
1. Pulsa «Cobrar» y elige cómo paga el cliente.
"""


def main(action: str) -> None:
    sys.path.insert(0, str(SAAS_DIR))
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    import django

    django.setup()
    from apps.models import App, AppDoc
    from apps.tests.factories import make_app, make_doc

    AppDoc.objects.filter(app_id__in=[APP_ID, REQUIRED_ID]).delete()
    App.objects.filter(pk__in=[APP_ID, REQUIRED_ID]).delete()
    if action == "seed":
        make_app(
            REQUIRED_ID,
            name_en="E2E Customers",
            name_es="E2E Impuestos",
            category="sales",
            premium=True,
        )
        app = make_app(
            APP_ID,
            name_en="E2E Store Docs",
            name_es="E2E Documentación",
            category="organization",
            requires=[REQUIRED_ID],
            videos=VIDEOS,
            flow_videos=FLOW_VIDEOS,
        )
        make_doc(app, "es", DOC)
    print(f"{action}: {APP_ID}, {REQUIRED_ID}")


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in {"seed", "clear"}:
        sys.exit("usage: store_docs_seed.py seed|clear")
    main(sys.argv[1])
