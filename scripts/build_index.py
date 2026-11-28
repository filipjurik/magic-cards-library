#!/usr/bin/env python3
"""Generate index.json from templates/<author>/<id>/template.json."""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main():
    entries = []
    for f in sorted((ROOT / "templates").glob("*/*/template.json")):
        raw = f.read_bytes()
        data = json.loads(raw.decode("utf-8"))
        meta = data["meta"]
        folder = f.parent.relative_to(ROOT).as_posix()
        entries.append({
            "id": meta["id"],
            "author": meta["author"],
            "name": meta["name"],
            "description": meta.get("description", ""),
            "version": meta["version"],
            "type": data["type"],
            "tags": meta.get("tags", []),
            "license": meta.get("license", ""),
            "min_version": meta.get("min_version", ""),
            "path": f"{folder}/template.json",
            "preview": f"{folder}/preview.png" if (f.parent / "preview.png").exists() else None,
            "size": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(),
            "requires": data.get("requires", {}).get("custom_cards", []),
            "slots": len(data.get("slots", [])),
        })
    entries.sort(key=lambda e: (e["author"], e["id"]))
    index_path = ROOT / "index.json"
    old = json.loads(index_path.read_text("utf-8")) if index_path.exists() else {}
    new = {"magic_cards_index": 1, "generated": old.get("generated"), "templates": entries}
    # Only bump the timestamp when the content really changed, so the bot does not commit for nothing.
    if new["templates"] != old.get("templates"):
        new["generated"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    index_path.write_text(json.dumps(new, ensure_ascii=False, indent=2) + "\n", "utf-8")
    print(f"{len(entries)} template(s) in index.json")


if __name__ == "__main__":
    main()
