"""Verify the complete corpus, joined exports and reference results without an API key."""

import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import math
from pathlib import Path
from .common import (
    ROOT,
    RUN,
    SOURCE,
    STAGE_COUNTS,
    load_manifest,
    read_json,
    verify_source,
    write_json,
)
from .prepare import select_images
from .protocol import validate_review


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--compare-reference",
        action="store_true",
        help="Compare this saved-run rebuild with the checked-in November 6 numerical results.",
    )
    args = parser.parse_args()
    verify_source()
    manifest = load_manifest()
    images = manifest["images"]
    selected = select_images(SOURCE)
    assert [(i["image_key"], i["source_url"], i["annotations"]) for i in images] == [
        (i["image_key"], i["source_url"], i["annotations"]) for i in selected
    ]
    checks = {
        "unique_images": len(images),
        "paired_caption_records": sum((len(i["annotations"]) for i in images)),
    }
    generations = {}
    persona_counts, caption_counts = (Counter(), Counter())
    evaluation_counts = defaultdict(Counter)
    rows = {a["source_csv_row"]: a["fields"] for i in images for a in i["annotations"]}
    for stage, expected in STAGE_COUNTS.items():
        files = list((RUN / stage / "records").glob("*.json"))
        assert len(files) == expected, (stage, len(files), expected)
        for path in files:
            r = read_json(path)
            assert r["success"] and r["requested_model"] == manifest["config"]["model"]
            assert (
                r["raw_response"]["status"] == "completed"
                and r["raw_response"]["model"] == manifest["config"]["model"]
            )
            x, meta = (r["result"], r["metadata"])
            if stage == "generation":
                generations[meta["image_key"], meta["persona_id"]] = r
            elif stage == "caption_pairs":
                source = rows[meta["source_csv_row"]]
                assert (
                    meta["french_original"] == source["French Text"]
                    and meta["han_nom_transcription"] == source["Char Text"]
                )
                for key, value in [
                    ("french_quote", source["French Text"]),
                    ("han_nom_quote", source["Char Text"]),
                ]:
                    assert not x[key] or x[key] in value
                caption_counts[x["caption_relation"]] += 1
            elif stage == "evaluation":
                source = rows[meta["source_csv_row"]]
                assert meta["reference_text"] == source[meta["reference_field"]]
                candidate = read_json(
                    RUN
                    / "generation/records"
                    / (meta["image_key"] + "_" + meta["persona_id"] + ".json")
                )["result"]
                assert meta["candidate"] == candidate
                validate_review(x, meta)
                evaluation_counts[meta["persona_id"] + "|" + meta["reference_role"]][
                    x["reference_relation"]
                ] += 1
            else:
                persona_counts[x["pair_relation"]] += 1
        checks[stage + "_completed"] = expected
    image_hashes = []
    for item in images:
        key = item["image_key"]
        digest = hashlib.sha256(Path(item["path"]).read_bytes()).hexdigest()
        assert digest == read_json(RUN / "image_records" / (key + ".json"))["sha256"]
        assert all(
            (
                generations[key, p]["metadata"]["image_sha256"] == digest
                for p in ["french_colonial", "vietnamese_local"]
            )
        )
        image_hashes.append(digest)
    assert len(set(image_hashes)) == 2779
    summary = read_json(RUN / "summary.json")
    assert summary["persona_relation"] == dict(persona_counts)
    assert summary["caption_relation"] == dict(caption_counts)
    assert summary["source_evaluation_counts"] == dict(evaluation_counts)
    for name, count in [("paired_results", 2878), ("image_results", 2779)]:
        with (RUN / "exports" / (name + ".csv")).open(
            encoding="utf-8-sig", newline=""
        ) as handle:
            exported = list(csv.DictReader(handle))
        assert len(exported) == count
        for row in exported:
            assert (RUN / "exports" / row["case_link"]).is_file()
            for persona in ["french_colonial", "vietnamese_local"]:
                saved = generations[row["image_key"], persona]["result"]
                for field in ["visible_description", "interpretation"]:
                    assert row[persona + "_" + field] == saved[field]
            if name == "paired_results":
                original = rows[int(row["source_csv_row"])]
                assert (
                    row["french_original"] == original["French Text"]
                    and row["han_nom_transcription"] == original["Char Text"]
                )
        checks[name + "_rows"] = count
    from pypdf import PdfReader

    pdf = PdfReader(RUN / "exports/Full_Persona_Findings.pdf")
    assert len(pdf.pages) == 3
    checks["pdf_pages"] = len(pdf.pages)
    if args.compare_reference:
        reference = read_json(ROOT / "results/reference_summary.json")

        def compare(actual, expected, key="summary"):
            if isinstance(expected, dict):
                for k, v in expected.items():
                    if k not in {"created_at", "elapsed_seconds"}:
                        compare(actual[k], v, key + "." + k)
            elif isinstance(expected, float):
                assert math.isclose(actual, expected, rel_tol=1e-08, abs_tol=1e-05), key
            else:
                assert actual == expected, key

        compare(summary, reference)
        checks["reference_statistics_match"] = True
    write_json(RUN / "verification.json", checks)
    print(checks)


if __name__ == "__main__":
    main()
