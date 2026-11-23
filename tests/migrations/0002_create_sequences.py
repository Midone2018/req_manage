from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [("tests", "0001_initial")]

    operations = [
        migrations.RunSQL(
            "CREATE SEQUENCE IF NOT EXISTS seq_test_case START 1000;",
            reverse_sql="DROP SEQUENCE IF EXISTS seq_test_case;",
        ),
    ]