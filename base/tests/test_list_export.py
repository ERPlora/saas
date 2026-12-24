"""Downloading a list of the panel (``base.list.export``): Businesses, Members, Invoices or Subscriptions, asked with the
filters, the search and the order its table has set, read whole as the person downloading it may read it and written to
an Excel, a PDF or a CSV with the table's columns and headers, by the files of ``live`` the Hub writes too: its CSV is
the Hub's, split by «,» with a decimal point in any language. A text a spreadsheet would run never runs, and a list
longer than a download takes is refused saying so."""

import csv
import datetime as dt
import io
import json

import openpyxl
import pytest
from django.test import Client
from django.utils import timezone, translation
from live.errors import InvalidPayload, PermissionDenied
from live.operations import registry
from pypdf import PdfReader

from apps.tests.factories import make_app
from base import list_export
from billing import queries as billing_queries
from billing.models import Product, ProductOrder
from billing.schemas.invoices import InvoiceFilterIn
from billing.tests.conftest import inventory, pay, shop
from billing.tests.test_queries_invoices import issue
from hubs.models import Hub, HubMember, Subscription
from hubs.schemas.businesses import BusinessDeleteIn
from hubs.services import deletion
from hubs.tests.conftest import business, ctx_for, make_user, owner, plans, team

__all__ = ["business", "inventory", "make_user", "owner", "plans", "shop", "team"]

HOST = "localhost:8001"
INVOICES = [
    {"key": "name", "label": "Factura"},
    {"key": "date", "label": "Fecha"},
    {"key": "business.name", "label": "Negocio"},
    {"key": "total_cents", "label": "Importe"},
    {"key": "status_label", "label": "Estado"},
]
SUBSCRIPTIONS = [{"key": "modules.name", "label": "Módulos"}, {"key": "next_invoice.total_cents", "label": "Próxima"}]
STATUS = [{"key": "status_label", "label": "Estado"}]
BUSINESSES = [
    {"key": "name", "label": "Negocio"},
    {"key": "status_label", "label": "Estado"},
    {"key": "plan.name", "label": "Plan"},
    {"key": "role_label", "label": "Rol"},
]


def export(ctx, **data):
    """The download asked with ``data`` by ``ctx``, in its language as a request is."""
    op = registry["base.list.export"]
    asked = {"operation": "billing.invoice.list", "format": "xlsx", "title": "Facturas", "columns": INVOICES, **data}
    asked = {**asked, "columns": json.dumps(asked["columns"]), "params": json.dumps(asked.get("params", {}))}
    with translation.override(ctx.language):
        return op(ctx, op.input.model_validate(asked))


def sheet_rows(answer) -> list[list]:
    return [list(row) for row in openpyxl.load_workbook(io.BytesIO(answer.content)).active.values]


def csv_rows(answer) -> list[list[str]]:
    return list(csv.reader(io.StringIO(answer.content.decode("utf-8-sig"))))


def pdf_text(answer) -> str:
    """The PDF's text, with its non-breaking spaces as spaces: the space between an amount and its € reads as one or
    the other depending on the fonts of the machine that prints it."""
    text = "\n".join(page.extract_text() for page in PdfReader(io.BytesIO(answer.content)).pages)
    return text.replace("\xa0", " ")


@pytest.fixture
def paid_inventory(shop, inventory):
    """The shop paying its plan with the module Inventory: a subscription with an amount and a module's name."""
    make_app("inventory")
    pay(shop, modules=["inventory"])


@pytest.fixture
def invoices(business):
    issue(business, 1, total=3629)
    issue(business, 2, status="open", total=1210, on=dt.date(2026, 11, 3))


@pytest.mark.django_db
class TestWhatItWrites:
    def test_an_excel_is_the_whole_list_with_the_tables_columns_and_its_values_in_words(self, owner, invoices):
        answer = export(ctx_for(owner, "es"), params={"sort": "number", "limit": 1})

        assert answer.filename == f"Facturas-{timezone.localdate().isoformat()}.xlsx"
        assert answer.content_type == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        assert sheet_rows(answer) == [
            ["Factura", "Fecha", "Negocio", "Importe", "Estado"],
            ["ABCD-0002", dt.datetime(2026, 11, 3), "Bar Manolo", 12.1, "No cobrada"],
            ["ERP-2026-00001", dt.datetime(2026, 10, 1), "Bar Manolo", 36.29, "Pagada"],
        ]

    def test_its_filters_and_its_search_are_the_tables(self, owner, invoices):
        assert [row[0] for row in sheet_rows(export(ctx_for(owner, "es"), params={"status": "paid"}))[1:]] == [
            "ERP-2026-00001"
        ]
        assert [row[0] for row in sheet_rows(export(ctx_for(owner, "es"), params={"search": "0002"}))[1:]] == ["ABCD-0002"]

    def test_the_csv_of_invoices_is_the_accountants_with_the_filters_it_takes(self, owner, invoices):
        answer = export(ctx_for(owner, "es"), format="csv", params={"status": "paid", "sort": "number", "limit": 1})
        own = billing_queries.invoice_csv(ctx_for(owner, "es"), InvoiceFilterIn(status="paid"))

        assert (answer.filename, answer.content_type, answer.content) == (own.filename, own.content_type, own.content)

    def test_a_pdf_says_when_it_was_downloaded_its_filters_and_its_search(self, owner, invoices):
        answer = export(ctx_for(owner, "es"), format="pdf", shown=["Estado: Pagadas"], params={"search": "ERP"})

        text = pdf_text(answer)
        assert answer.content_type == "application/pdf"
        for said in ("Facturas", "Descargado el", "Estado: Pagadas", "Búsqueda: “ERP”", "36,29 €", "01/10/2026"):
            assert said in text

    def test_a_businesss_status_plan_and_role_are_the_screens_words(self, owner, business):
        answer = export(ctx_for(owner, "es"), operation="hubs.business.list", format="csv", columns=BUSINESSES)

        assert csv_rows(answer) == [["Negocio", "Estado", "Plan", "Rol"], ["Bar Manolo", "Preparando", "Gratis", "Propietario"]]

    def test_a_pdf_of_businesses_cuts_no_word_but_a_long_address(self, owner, business):
        Hub.objects.filter(pk=business.pk).update(
            name="Restaurante La Tahona de Chamberí", slug="restaurante-la-tahona-de-chamberi", status="past_due"
        )
        HubMember.objects.filter(hub=business).update(last_opened_at=dt.datetime(2026, 12, 24, 10, 30, tzinfo=dt.UTC))
        name, *others = BUSINESSES
        opened = {"key": "last_opened_at", "label": "Última apertura"}
        columns = [name, {"key": "host", "label": "Dirección"}, *others, opened]

        text = pdf_text(export(ctx_for(owner, "es"), operation="hubs.business.list", format="pdf", columns=columns))

        for whole in ("Restaurante", "Chamberí", "pendiente", "Gratis", "Propietario", "24/12/2026"):
            assert whole in text
        assert "restaurante-la-tahona-de-chamberi." in "".join(text.split())

    def test_the_next_invoice_is_an_amount_and_the_modules_their_names(self, owner, paid_inventory):
        answer = export(ctx_for(owner, "es"), operation="billing.subscription.list", columns=SUBSCRIPTIONS)

        assert sheet_rows(answer) == [["Módulos", "Próxima"], ["Inventory (es)", 48.39]]

    def test_a_cancelled_plan_says_until_when_as_its_screen_and_has_no_next_invoice(self, owner, shop):
        pay(shop, cancel_at_period_end=True)
        Subscription.objects.filter(hub=shop).update(current_period_end=dt.datetime(2027, 12, 23, 10, tzinfo=dt.UTC))
        columns = [*SUBSCRIPTIONS, {"key": "status_label", "label": "Estado"}]

        answer = export(ctx_for(owner, "es"), operation="billing.subscription.list", format="csv", columns=columns)

        assert csv_rows(answer) == [["Módulos", "Próxima", "Estado"], ["", "", "Hasta el 23 dic 2027"]]

    @pytest.mark.parametrize(
        ("language", "state", "said"),
        [
            ("es", {"status": "deleting"}, "En eliminación"),
            ("en", {"status": "deleting"}, "Being deleted"),
            ("en", {"status": "past_due"}, "Payment due"),
            ("es", {"last_hub_error": "hub_refused"}, "Sin preparar"),
            ("es", {"maintenance": {"frozen": True, "reason": "", "since": None}}, "En pausa por mantenimiento"),
        ],
    )
    def test_a_businesss_status_is_the_words_of_its_pill(self, owner, business, language, state, said):
        Hub.objects.filter(pk=business.pk).update(**state)

        answer = export(ctx_for(owner, language), operation="hubs.business.list", format="csv", columns=STATUS)

        assert csv_rows(answer)[1:] == [[said]]

    def test_the_plan_of_a_deleted_business_is_being_deleted_as_its_pill_says(self, owner, shop):
        pay(shop)
        deletion.business_delete(ctx_for(owner), BusinessDeleteIn(id=shop.id, confirm_name=shop.name))

        answer = export(ctx_for(owner, "es"), operation="billing.subscription.list", format="csv", columns=STATUS)

        assert csv_rows(answer)[1:] == [["En eliminación"]]

    def test_a_paid_invoice_not_issued_yet_is_issuing_as_its_pill_says(self, owner, business):
        issue(business, 1, fiscal_status="issuing")

        answer = export(ctx_for(owner, "es"), columns=STATUS)

        assert sheet_rows(answer)[1:] == [["Emitiéndose"]]

    def test_the_orders_of_a_business_say_their_product_status_address_and_amount(self, owner, business):
        dock = Product.objects.create(slug="dock", name_en="The ERPlora dock", name_es="El dock de ERPlora", price_cents=4500)
        ProductOrder.objects.create(
            hub=business, buyer=owner, product=dock, net_cents=4500, status=ProductOrder.Status.PAID,
            paid_at=timezone.now(), shipping_line1="Calle Mayor 1", shipping_city="Madrid",
        )
        columns = [
            {"key": "product.name", "label": "Producto"},
            {"key": "status", "label": "Estado", "options": {"paid": "Pagado", "shipped": "Enviado"}},
            {"key": "shipping.line1", "label": "Dirección"},
            {"key": "net_cents", "label": "Importe"},
        ]
        params = {"hub_id": str(business.id)}

        answer = export(ctx_for(owner, "es"), operation="billing.order.list", columns=columns, params=params)

        assert sheet_rows(answer) == [
            ["Producto", "Estado", "Dirección", "Importe"],
            ["El dock de ERPlora", "Pagado", "Calle Mayor 1", 45.0],
        ]

    def test_a_csv_is_the_hubs_split_by_commas_with_a_decimal_point_in_any_language(self, owner, paid_inventory):
        answer = export(ctx_for(owner, "es"), operation="billing.subscription.list", format="csv", columns=SUBSCRIPTIONS)

        assert answer.content_type == "text/csv; charset=utf-8"
        assert answer.content.decode("utf-8-sig") == "Módulos,Próxima\nInventory (es),48.39\n"

    def test_a_people_list_reads_as_its_screen_for_its_owner(self, owner, team, business):
        columns = [{"key": "email", "label": "Correo"}, {"key": "status_label", "label": "Estado"}]
        params = {"hub_id": str(business.id), "sort": "email"}

        answer = export(ctx_for(owner, "es"), operation="hubs.member.list", format="csv", columns=columns, params=params)

        assert csv_rows(answer)[1:3] == [["admin@example.com", "Activo"], ["employee@example.com", "Activo"]]

    def test_a_text_a_spreadsheet_would_run_never_runs(self, owner, plans):
        from hubs.tests.conftest import create_business

        create_business(owner, name="=HYPERLINK(\"http://x\")")

        answer = export(ctx_for(owner, "en"), operation="hubs.business.list", format="csv", columns=BUSINESSES[:1])

        assert csv_rows(answer)[1] == ["'=HYPERLINK(\"http://x\")"]

    def test_a_list_without_a_title_is_named_as_a_list(self, owner, invoices):
        assert export(ctx_for(owner, "es"), title=" ").filename.startswith("Lista-")


@pytest.mark.django_db
class TestWhatItRefuses:
    @pytest.mark.parametrize("operation", ["billing.invoice.get", "hubs.business.create", "nothing.at.all"])
    def test_what_is_no_list_is_refused_as_one_nobody_may_download(self, owner, operation):
        with pytest.raises(PermissionDenied) as refused:
            export(ctx_for(owner, "es"), operation=operation)

        assert refused.value.code == "base.list_unknown"

    def test_the_lists_own_permission_and_its_business_apply(self, team, business):
        params = {"hub_id": str(business.id)}

        with pytest.raises(PermissionDenied):
            export(ctx_for(team["employee"], "es"), operation="hubs.member.list", params=params, columns=BUSINESSES)
        with pytest.raises(PermissionDenied):
            export(ctx_for(None, "es"), operation="hubs.business.list", columns=BUSINESSES)

    def test_a_column_that_is_no_field_of_its_rows_is_left_out(self, owner, invoices):
        columns = [INVOICES[0], {"key": "secret", "label": "Nada"}]

        assert sheet_rows(export(ctx_for(owner, "es"), columns=columns))[0] == ["Factura"]

    def test_without_any_column_of_its_rows_nothing_is_written(self, owner, invoices):
        with pytest.raises(InvalidPayload) as refused:
            export(ctx_for(owner, "es"), columns=[{"key": "secret", "label": "Nada"}])

        assert refused.value.code == "base.list_no_columns"

    @pytest.mark.parametrize(
        ("operation", "columns", "file_format"),
        [("billing.invoice.list", INVOICES, "xlsx"), ("billing.invoice.list", INVOICES, "pdf"), ("hubs.business.list", BUSINESSES, "csv")],
    )
    def test_a_list_longer_than_its_format_takes_is_refused_saying_so(
        self, owner, invoices, monkeypatch, operation, columns, file_format
    ):
        monkeypatch.setitem(list_export.MOST, file_format, 0)

        with pytest.raises(InvalidPayload) as refused:
            export(ctx_for(owner, "es"), format=file_format, operation=operation, columns=columns)

        assert refused.value.code == "base.list_too_long"

    def test_what_the_refusal_says_in_each_language(self):
        with translation.override("es"):
            assert list_export.too_long("xlsx") == (
                "Esta lista tiene más de 50.000 filas, el máximo de una descarga: filtra más."
            )
            assert list_export.too_long("pdf") == (
                "Esta lista tiene más de 2.000 filas, el máximo de un PDF: filtra más o descárgala en Excel."
            )
        with translation.override("en"):
            assert list_export.too_long("csv") == (
                "This list has more than 50,000 rows, the most a download takes: filter it more."
            )


@pytest.mark.django_db
class TestItsRoute:
    def test_the_route_answers_the_file_itself(self, owner, invoices):
        client = Client()
        client.force_login(owner)
        query = {"operation": "billing.invoice.list", "format": "pdf", "title": "Facturas", "columns": json.dumps(INVOICES)}

        response = client.get("/api/lists/export", query, HTTP_HOST=HOST)

        assert response.status_code == 200
        assert response["Content-Type"] == "application/pdf"
        assert response["Content-Disposition"].startswith('attachment; filename="Facturas-')
        assert response.content.startswith(b"%PDF")

    def test_a_refusal_is_the_apis_error(self, owner):
        client = Client()
        client.force_login(owner)
        query = {"operation": "nothing.at.all", "format": "csv", "columns": json.dumps(INVOICES)}

        response = client.get("/api/lists/export", query, HTTP_HOST=HOST)

        assert response.status_code == 403
        assert response.json()["error"]["code"] == "base.list_unknown"
