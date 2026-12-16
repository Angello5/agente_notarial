from django.db import migrations

# Áreas por defecto hasta recibir la lista de la notaría (research.md); se editan en el admin.
AREAS = ("Legal", "Transferencias vehiculares")


def crear(apps, schema_editor):
    Area = apps.get_model("agente", "Area")
    for nombre in AREAS:
        Area.objects.get_or_create(nombre=nombre)


class Migration(migrations.Migration):
    dependencies = [("agente", "0002_criterios")]
    operations = [migrations.RunPython(crear, migrations.RunPython.noop)]
