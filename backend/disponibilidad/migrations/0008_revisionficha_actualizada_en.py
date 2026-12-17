from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("disponibilidad", "0007_datos_docente"),
    ]

    operations = [
        migrations.AddField(
            model_name="revisionficha",
            name="actualizada_en",
            field=models.DateTimeField(blank=True, editable=False, null=True),
        ),
    ]
