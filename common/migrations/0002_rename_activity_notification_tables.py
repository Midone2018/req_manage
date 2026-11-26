from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("common", "0001_initial"),
    ]

    operations = [
        migrations.AlterModelTable(
            name="activities",
            table="activities",
        ),
        migrations.AlterModelTable(
            name="notification",
            table="notifications",
        ),
    ]