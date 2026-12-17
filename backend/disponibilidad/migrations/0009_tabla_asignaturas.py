from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("disponibilidad", "0008_revisionficha_actualizada_en")]

    operations = [
        migrations.AddField(
            model_name="cursopropuesto",
            name="turno",
            field=models.CharField(
                blank=True, choices=[("M", "Mañana"), ("T", "Tarde"), ("N", "Noche")],
                max_length=1, null=True,
            ),
        ),
        migrations.AddField(
            model_name="periodo",
            name="asignaturas_ofertadas",
            field=models.ManyToManyField(
                blank=True, help_text="Si se deja vacío, se usa el catálogo compartido de asignaturas activas.",
                related_name="periodos_ofertados", to="disponibilidad.asignatura",
            ),
        ),
    ]
