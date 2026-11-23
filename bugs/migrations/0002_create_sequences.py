from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [("bugs", "0001_initial")]

    operations = [
        migrations.RunSQL(
            "CREATE SEQUENCE IF NOT EXISTS seq_bug START 1;",
            reverse_sql="DROP SEQUENCE IF EXISTS seq_bug;",
        ),
    ]