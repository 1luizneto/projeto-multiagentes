# 006c: migration de dados — cria, na biblioteca, uma entrada equivalente
# pra cada prompt já existente (todos com benchmark_config preenchido antes
# desta mudança), e liga a cópia original a essa entrada nova via
# source_prompt. Nenhuma linha existente é removida/movida — só linhas
# novas são inseridas, e source_prompt (campo novo, vazio por padrão) é
# preenchido nas linhas já existentes. Ver specs/006c-prompts-reutilizaveis/
# data-model.md, "Migration de dados".

from django.db import migrations


def backfill_prompt_library(apps, schema_editor):
    TextPrompt = apps.get_model("benchmarks", "TextPrompt")
    MultimodalPrompt = apps.get_model("benchmarks", "MultimodalPrompt")

    multimodal_ids = set(
        MultimodalPrompt.objects.values_list("textprompt_ptr_id", flat=True)
    )

    existing_copies = list(
        TextPrompt.objects.filter(
            benchmark_config__isnull=False, source_prompt__isnull=True
        )
    )

    for prompt in existing_copies:
        if prompt.id in multimodal_ids:
            mp = MultimodalPrompt.objects.get(pk=prompt.id)
            library_entry = MultimodalPrompt.objects.create(
                benchmark_config=None,
                label=prompt.label,
                text=prompt.text,
                expected_response=prompt.expected_response,
                is_active=prompt.is_active,
                image_base64=mp.image_base64,
                image_format=mp.image_format,
                image_size=mp.image_size,
                can_be_skipped=mp.can_be_skipped,
                skip_reason=mp.skip_reason,
            )
        else:
            library_entry = TextPrompt.objects.create(
                benchmark_config=None,
                label=prompt.label,
                text=prompt.text,
                expected_response=prompt.expected_response,
                is_active=prompt.is_active,
            )
        prompt.source_prompt_id = library_entry.id
        prompt.save(update_fields=["source_prompt"])


def reverse_backfill(apps, schema_editor):
    TextPrompt = apps.get_model("benchmarks", "TextPrompt")

    # Entradas de biblioteca que têm pelo menos uma cópia apontando pra
    # elas via source_prompt são, por construção desta migration, as que
    # ela mesma criou (nenhum outro código, nesta altura da história das
    # migrations, cria entrada de biblioteca com copies associadas).
    library_ids = list(
        TextPrompt.objects.filter(benchmark_config__isnull=True)
        .filter(copies__isnull=False)
        .values_list("id", flat=True)
        .distinct()
    )
    TextPrompt.objects.filter(source_prompt_id__in=library_ids).update(
        source_prompt=None
    )
    TextPrompt.objects.filter(id__in=library_ids).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("benchmarks", "0008_textprompt_source_prompt_and_more"),
    ]

    operations = [
        migrations.RunPython(backfill_prompt_library, reverse_backfill),
    ]
