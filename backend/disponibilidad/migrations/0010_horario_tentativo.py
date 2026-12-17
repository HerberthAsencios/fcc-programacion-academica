from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("disponibilidad", "0009_tabla_asignaturas")]

    operations = [
        migrations.AddField(
            model_name="revisionficha",
            name="horario_tentativo",
            field=models.JSONField(blank=True, default=list),
        ),
    ]
