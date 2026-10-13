#!/usr/bin/env python3
"""Join the project's manual annotations to local PNGs without treating IDs as row numbers."""

import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import unquote, urlparse

ROOT = Path(__file__).resolve().parent
SOURCE_URL = "https://docs.google.com/spreadsheets/d/16yMkE7Mq18QrLiFVpHl8XWvVdxIKrZy8/edit?gid=1528831609"


def image_name(row):
    return unquote(urlparse(row["Link to Image"]).path.rsplit("/", 1)[-1])


def normalized_name(name):
    # macOS filenames replace colons with underscores. Never join on numeric ID alone.
    return name.replace(":", "_")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ROOT / "outputs/groundtruth_sources/manual_sheet.csv")
    parser.add_argument("--image-dir", type=Path, default=ROOT / "Compiled_Images")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "outputs/groundtruth_sources")
    args = parser.parse_args()
    rows = list(csv.DictReader(args.source.open(encoding="utf-8-sig", newline="")))
    exact, normalized, numeric = defaultdict(list), defaultdict(list), defaultdict(list)
    for row_number, row in enumerate(rows, start=2):
        name = image_name(row)
        annotation = {"source_csv_row": row_number, "source_image_name": name, "fields": row}
        exact[name].append(annotation)
        normalized[normalized_name(name)].append(annotation)
        match = re.match(r"^(\d+)_", name)
        if match:
            numeric[match[1]].append(annotation)
    records = []
    for p in sorted(args.image_dir.glob("*.png"), key=lambda p: int(p.name.split("_", 1)[0])):
        annotations = exact[p.name]
        method = "exact_link_filename"
        if not annotations:
            annotations = normalized[normalized_name(p.name)]
            method = "colon_to_underscore_filename" if annotations else "unmatched"
        records.append({"image_name": p.name, "image_id": p.name.split("_", 1)[0], "match_method": method,
                        "annotations": annotations, "unverified_same_id_candidates": numeric[p.name.split("_", 1)[0]] if not annotations else []})
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "image_references.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records), encoding="utf-8")
    summary = {"source_url": SOURCE_URL, "retrieved_at": datetime.now(timezone.utc).isoformat(),
               "source_sha256": hashlib.sha256(args.source.read_bytes()).hexdigest(),
               "source_rows": len(rows), "source_columns": list(rows[0]), "local_images": len(records),
               "match_counts": dict(Counter(r["match_method"] for r in records)),
               "matched_images": sum(bool(r["annotations"]) for r in records),
               "matched_annotation_rows": sum(len(r["annotations"]) for r in records),
               "unmatched_images": [r["image_name"] for r in records if not r["annotations"]],
               "reference_type": "Human-coded historical components and source captions/translations, not verified free-form interpretation ground truth.",
               "missing_values": "Preserve blank and NA as recorded. A blank is not a negative label. Codebook definitions require confirmation.",
               "duplicate_policy": "Preserve all rows per linked image; one drawing may have multiple text components."}
    (args.output_dir / "mapping_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: summary[k] for k in ("source_rows", "local_images", "match_counts", "matched_images", "matched_annotation_rows")}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
