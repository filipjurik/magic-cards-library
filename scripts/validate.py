#!/usr/bin/env python3
"""Validate templates in templates/<author>/<id>/template.json.

Errors fail the check. Review notes (code, risky actions, external URLs,
literal entity ids) do not fail it; they are listed so a human can look.
Exit code 1 if any error. Writes a Markdown report to $GITHUB_STEP_SUMMARY.
"""
import json
import os
import re
import sys
from pathlib import Path

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = ROOT / "templates"
SCHEMA = json.loads((ROOT / "schema" / "template.schema.json").read_text("utf-8"))

MAX_TEMPLATE_BYTES = 3_000_000
MAX_PREVIEW_BYTES = 300_000
MAX_IMAGE_BYTES = 400_000
MAX_IMAGES_TOTAL = 2_000_000

RISKY_SERVICES = ("lock.", "alarm_control_panel.", "script.", "shell_command.", "homeassistant.")
RISKY_ACTIONS = {"url", "call-service", "perform-action", "fire-dom-event", "navigate"}
ENTITY_DOMAINS = (
    "alarm_control_panel|automation|binary_sensor|button|calendar|camera|climate|cover|device_tracker|"
    "fan|humidifier|input_boolean|input_number|input_select|input_text|light|lock|media_player|number|"
    "person|remote|scene|script|select|sensor|siren|sun|switch|timer|update|vacuum|water_heater|weather|zone"
)
ENTITY_RE = re.compile(r"\b(?:%s)\.[a-z0-9_]+\b" % ENTITY_DOMAINS)
SECRET_RES = [
    ("JWT / access token", re.compile(r"eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.")),
    ("Bearer token", re.compile(r"Bearer\s+[A-Za-z0-9._-]{20,}", re.I)),
    ("long hex/base64 secret", re.compile(r"(?i)(token|api[_-]?key|password|secret)\"?\s*[:=]\s*\"?[A-Za-z0-9+/_-]{16,}")),
    ("private IP address", re.compile(r"\b(?:192\.168|10\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}\b")),
]
URL_RE = re.compile(r"https?://[^\s\"')]+", re.I)
SLOT_RE = re.compile(r"@slot:(s\d+)@")
DATA_URI_RE = re.compile(r"^data:([^;,]+)[;,]")


def walk(node, path=""):
    """Yield (path, key, value) for every string value in the structure."""
    if isinstance(node, dict):
        for k, v in node.items():
            yield from walk(v, f"{path}.{k}" if path else str(k))
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from walk(v, f"{path}[{i}]")
    elif isinstance(node, str):
        yield path, node


def walk_dicts(node):
    if isinstance(node, dict):
        yield node
        for v in node.values():
            yield from walk_dicts(v)
    elif isinstance(node, list):
        for v in node:
            yield from walk_dicts(v)


def check(tpl_path: Path):
    errors, notes = [], []
    rel = tpl_path.relative_to(ROOT).as_posix()
    parts = tpl_path.relative_to(TEMPLATES).parts
    if len(parts) != 3 or parts[2] != "template.json":
        return [f"{rel}: expected templates/<author>/<id>/template.json"], notes, None
    author_dir, id_dir = parts[0], parts[1]

    raw = tpl_path.read_bytes()
    if len(raw) > MAX_TEMPLATE_BYTES:
        errors.append(f"file is {len(raw)//1000} kB, limit is {MAX_TEMPLATE_BYTES//1000} kB")
    try:
        data = json.loads(raw.decode("utf-8"))
    except Exception as e:  # noqa: BLE001
        return [f"invalid JSON: {e}"], notes, None

    for err in sorted(Draft202012Validator(SCHEMA).iter_errors(data), key=lambda e: list(e.path)):
        loc = ".".join(str(p) for p in err.path) or "(root)"
        errors.append(f"schema: {loc}: {err.message}")
    if errors and not isinstance(data.get("meta"), dict):
        return errors, notes, None

    meta = data.get("meta", {})
    if meta.get("author") != author_dir:
        errors.append(f"meta.author '{meta.get('author')}' must equal folder '{author_dir}'")
    if meta.get("id") != id_dir:
        errors.append(f"meta.id '{meta.get('id')}' must equal folder '{id_dir}'")

    preview = tpl_path.parent / "preview.png"
    if preview.exists():
        if preview.stat().st_size > MAX_PREVIEW_BYTES:
            errors.append(f"preview.png is {preview.stat().st_size//1000} kB, limit is {MAX_PREVIEW_BYTES//1000} kB")
        if preview.read_bytes()[:8] != b"\x89PNG\r\n\x1a\n":
            errors.append("preview.png is not a PNG file")

    # slots
    slots = {s.get("id") for s in data.get("slots", []) if isinstance(s, dict)}
    used = set()
    images_total = 0
    for p, s in walk(data.get("payload", {})):
        used.update(SLOT_RE.findall(s))
        m = DATA_URI_RE.match(s)
        if m:
            if not m.group(1).startswith("image/") or m.group(1) == "image/svg+xml" and "<script" in s.lower():
                errors.append(f"{p}: data URI of type '{m.group(1)}' is not an allowed image")
            size = len(s) * 3 // 4
            images_total += size
            if size > MAX_IMAGE_BYTES:
                errors.append(f"{p}: embedded image is {size//1000} kB, limit is {MAX_IMAGE_BYTES//1000} kB")
    for key, s in walk(data.get("assets", {})):
        m = DATA_URI_RE.match(s)
        if m:
            images_total += len(s) * 3 // 4
    if images_total > MAX_IMAGES_TOTAL:
        errors.append(f"embedded images total {images_total//1000} kB, limit is {MAX_IMAGES_TOTAL//1000} kB")
    for u in sorted(used - slots):
        errors.append(f"payload uses @slot:{u}@ but it is not declared in 'slots'")
    for u in sorted(slots - used):
        notes.append(f"slot '{u}' is declared but never used")

    # secrets (errors) and review notes
    code, urls, entities, risky = [], set(), set(), set()
    for p, s in walk(data):
        if s.startswith("data:"):
            continue
        for label, rx in SECRET_RES:
            if rx.search(s):
                errors.append(f"{p}: looks like a {label}; remove it")
        if "[[[" in s:
            code.append(p)
        urls.update(URL_RE.findall(s))
        if "@slot:" not in s:
            entities.update(ENTITY_RE.findall(s))
    for d in walk_dicts(data.get("payload", {})):
        act = d.get("action")
        if isinstance(act, str) and act in RISKY_ACTIONS:
            risky.add(act)
        for k in ("service", "perform_action"):
            v = d.get(k)
            if isinstance(v, str) and v.startswith(RISKY_SERVICES):
                risky.add(v)
        for k in ("entity", "entity_id"):
            v = d.get(k)
            if isinstance(v, str) and v and not v.startswith("@slot:") and ENTITY_RE.fullmatch(v):
                entities.add(v)
    if code:
        notes.append(f"contains JavaScript templates `[[[ ]]]` in {len(code)} place(s), e.g. `{code[0]}`")
    if risky:
        notes.append("risky actions: " + ", ".join(sorted(f"`{r}`" for r in risky)))
    if urls:
        notes.append("external addresses: " + ", ".join(f"`{u}`" for u in sorted(urls)[:5]) + (" …" if len(urls) > 5 else ""))
    if entities:
        notes.append("literal entity ids (should be slots?): " + ", ".join(f"`{e}`" for e in sorted(entities)[:8]) + (" …" if len(entities) > 8 else ""))
    return errors, notes, meta


def main():
    files = sorted(TEMPLATES.glob("**/*.json"))
    report, failed, seen = [], False, {}
    for f in files:
        errors, notes, meta = check(f)
        rel = f.relative_to(ROOT).as_posix()
        if meta:
            key = (meta.get("author"), meta.get("id"))
            if key in seen:
                errors.append(f"duplicate template {key[0]}/{key[1]} (also in {seen[key]})")
            seen[key] = rel
        status = "❌" if errors else ("👀" if notes else "✅")
        report.append(f"### {status} `{rel}`")
        for e in errors:
            report.append(f"- **error:** {e}")
            print(f"::error file={rel}::{e}")
        for n in notes:
            report.append(f"- review: {n}")
            print(f"::notice file={rel}::{n}")
        failed |= bool(errors)
    if not files:
        report.append("No templates yet.")
    text = "## Template check\n\n" + "\n".join(report) + "\n"
    print(text)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as fh:
            fh.write(text)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
