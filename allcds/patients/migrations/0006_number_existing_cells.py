from django.core.files.base import ContentFile
from django.db import migrations


def number_cells(apps, schema_editor):
    Case = apps.get_model("patients", "Case")
    CaseFile = apps.get_model("patients", "CaseFile")
    for case in Case.objects.iterator():
        images = CaseFile.objects.filter(case=case, is_image=True).order_by("pk")
        number = 0
        for number, image in enumerate(images.iterator(chunk_size=1), 1):
            image.cell_number = number
            suffix = {"image/png": ".png", "image/jpeg": ".jpg", "image/bmp": ".bmp",
                      "image/webp": ".webp", "image/gif": ".gif"}.get(image.content_type, ".img")
            image.image_path.save(f"cases/{case.pk}/cell{number:02d}{suffix}",
                                  ContentFile(bytes(image.content)), save=False)
            image.save(update_fields=["cell_number", "image_path"])
        case.last_cell_number = number
        case.save(update_fields=["last_cell_number"])


def restore_bytes(apps, schema_editor):
    files = apps.get_model("patients", "CaseFile").objects
    for image in files.filter(is_image=True).exclude(image_path="").iterator(chunk_size=1):
        if not image.content:
            with image.image_path.open("rb") as stream:
                files.filter(pk=image.pk).update(content=stream.read())


class Migration(migrations.Migration):
    dependencies = [("patients", "0005_case_last_cell_number_casefile_cell_number_and_more")]
    operations = [migrations.RunPython(number_cells, restore_bytes)]
