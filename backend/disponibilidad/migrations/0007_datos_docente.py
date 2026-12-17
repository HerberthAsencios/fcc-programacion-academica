from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("disponibilidad", "0006_auditoria"),
    ]

    operations = [
        migrations.AddField(
            model_name="revisionficha",
            name="telefono",
            field=models.CharField(blank=True, default="", max_length=30),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name="revisionficha",
            name="correo",
            field=models.EmailField(blank=True, default="", max_length=254),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name="revisionficha",
            name="horas_dedicacion",
            field=models.DecimalField(blank=True, null=True, max_digits=6, decimal_places=2),
        ),
    ]
