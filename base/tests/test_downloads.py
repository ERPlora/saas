"""A file an operation returns, answered as the file itself: its type, its bytes and its name, also one with accents."""

from types import SimpleNamespace

from base import downloads


def test_the_file_itself_with_its_type_and_its_name():
    document = SimpleNamespace(filename="ERP-2026-00001.pdf", content_type="application/pdf", content=b"%PDF")

    response = downloads.file_response(document)

    assert response["Content-Type"] == "application/pdf"
    assert response["Content-Disposition"] == 'attachment; filename="ERP-2026-00001.pdf"'
    assert response.content == b"%PDF"


def test_a_name_with_accents_travels_encoded():
    document = SimpleNamespace(filename="Facturación-2026-12-08.xlsx", content_type="text/csv", content=b"")

    response = downloads.file_response(document)

    assert response["Content-Disposition"] == "attachment; filename*=utf-8''Facturaci%C3%B3n-2026-12-08.xlsx"


def test_the_openapi_answer_of_a_file_of_each_type():
    assert downloads.binary_answer("application/pdf", "text/csv") == {
        "responses": {
            200: {
                "content": {
                    "application/pdf": {"schema": {"type": "string", "format": "binary"}},
                    "text/csv": {"schema": {"type": "string", "format": "binary"}},
                }
            }
        }
    }
