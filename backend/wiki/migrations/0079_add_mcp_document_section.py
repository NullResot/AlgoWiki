from __future__ import annotations

import json
from pathlib import Path

from django.db import migrations


def _load_mcp_page_def() -> dict:
    snapshot_path = (
        Path(__file__).resolve().parents[1]
        / "seed_content"
        / "document_pages_snapshot.json"
    )
    payload = json.loads(snapshot_path.read_text(encoding="utf-8"))
    pages = payload.get("pages", payload)
    for item in pages:
        if item.get("key") == "mcp-api" or item.get("slug") == "mcp-api":
            return item
    raise RuntimeError("Missing 'mcp-api' definition in document_pages_snapshot.json")


def add_mcp_document_section(apps, schema_editor):
    ExtensionPage = apps.get_model("wiki", "ExtensionPage")
    DocumentPageSection = apps.get_model("wiki", "DocumentPageSection")

    item = _load_mcp_page_def()

    page, created = ExtensionPage.objects.get_or_create(
        slug=item["slug"],
        defaults={
            "title": item["page_title"],
            "description": item["description"],
            "content_md": item["content_md"],
            "access_level": item.get("access_level", "public"),
            "is_enabled": item.get("is_enabled", True),
        },
    )
    if not created:
        update_fields = []
        if not str(page.title or "").strip():
            page.title = item["page_title"]
            update_fields.append("title")
        if not str(page.description or "").strip():
            page.description = item["description"]
            update_fields.append("description")
        if not str(page.content_md or "").strip():
            page.content_md = item["content_md"]
            update_fields.append("content_md")
        if not page.is_enabled:
            page.is_enabled = True
            update_fields.append("is_enabled")
        if update_fields:
            page.save(update_fields=update_fields + ["updated_at"])

    section, section_created = DocumentPageSection.objects.get_or_create(
        key=item["key"],
        defaults={
            "title": item["section_title"],
            "page": page,
            "display_order": int(item.get("display_order") or 60),
            "is_visible": item.get("is_visible", True),
        },
    )
    if not section_created and section.page_id is None:
        section.page = page
        section.save(update_fields=["page", "updated_at"])


class Migration(migrations.Migration):

    dependencies = [
        ("wiki", "0078_trickentrymastery"),
    ]

    operations = [
        migrations.RunPython(add_mcp_document_section, migrations.RunPython.noop),
    ]
