from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("disponibilidad", "0010_horario_tentativo")]
    operations = [migrations.AddField(
        model_name="revisionficha", name="carga_no_lectiva_f03", field=models.JSONField(blank=True, null=True),
    )]
