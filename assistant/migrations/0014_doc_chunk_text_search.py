"""The documentation is searched by its words (Postgres's full-text search), not by fingerprints computed by a provider.

The excerpts already indexed stay: their ``search`` column is filled when it is added. Going back empties the index
before the fingerprint column returns, because no fingerprint can be computed here: the next ``index_docs`` of that
version fills it again.
"""

import django.contrib.postgres.indexes
import django.contrib.postgres.search
from django.contrib.postgres.search import SearchVector
from django.db import migrations
from django.db.models import Case, When


def words(config: str) -> SearchVector:
    return SearchVector("heading", weight="A", config=config) + SearchVector("text", weight="B", config=config)


def read_the_words(apps, schema_editor):
    DocChunk = apps.get_model("assistant", "DocChunk")
    DocChunk.objects.using(schema_editor.connection.alias).update(
        search=Case(When(lang="es", then=words("spanish")), default=words("english"))
    )


class Migration(migrations.Migration):

    dependencies = [
        ('assistant', '0013_tool_choice'),
    ]

    operations = [
        migrations.RemoveField(
            model_name='docchunk',
            name='embedding',
        ),
        migrations.RunSQL(migrations.RunSQL.noop, reverse_sql="DELETE FROM assistant_docchunk"),
        migrations.AddField(
            model_name='docchunk',
            name='search',
            field=django.contrib.postgres.search.SearchVectorField(editable=False, null=True),
        ),
        migrations.RunPython(read_the_words, migrations.RunPython.noop),
        migrations.AddIndex(
            model_name='docchunk',
            index=django.contrib.postgres.indexes.GinIndex(fields=['search'], name='assistant_docchunk_search'),
        ),
    ]
