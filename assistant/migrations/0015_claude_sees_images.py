"""Every Claude model sees images and reads a PDF whole, a scanned one too. A Claude model added in the admin before
Claude Haiku became the model that answers kept «images» off, and then a photo or a scanned invoice reached it as a
note in its place. It runs once, at the deploy: what is chosen afterwards in the admin is kept."""

from django.db import migrations


def claude_sees(apps, schema_editor):
    models_ = apps.get_model("assistant", "AIModel").objects.using(schema_editor.connection.alias)
    models_.filter(provider__kind="anthropic").update(supports_vision=True)


class Migration(migrations.Migration):
    dependencies = [
        ("assistant", "0014_doc_chunk_text_search"),
    ]

    operations = [
        migrations.RunPython(claude_sees, migrations.RunPython.noop),
    ]
