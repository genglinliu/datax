#!/usr/bin/env python3
"""Reproduce the 2,878 original-caption pairs and prepare source-separated review jobs offline."""

import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path

from caption_sources import FRENCH, HAN_NOM, DIFFERENCE, difference_label, original_captions, substantive
from map_reference_annotations import image_name, normalized_name

ROOT = Path(__file__).resolve().parent


def write_lines(path, records):
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records), encoding="utf-8")


def prepare(source, image_dir, run_dir, output):
    with source.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    local = {p.name: p.resolve() for p in image_dir.glob("*.png")}
    pairs = []
    for number, fields in enumerate(rows, 2):
        if not (substantive(fields[FRENCH]) and substantive(fields[HAN_NOM])):
            continue
        name = image_name(fields)
        local_name = name if name in local else normalized_name(name)
        label = difference_label(fields[DIFFERENCE])
        pairs.append({"pair_id": f"csv_row_{number}", "source_csv_row": number,
                      "component_id": fields["Image Number (char_id or table_id)"],
                      "source_image_name": name, "source_image_url": fields["Link to Image"],
                      "local_image_path": str(local[local_name]) if local_name in local else None,
                      "original_captions": original_captions(fields),
                      "manual_discrepancy_raw": fields[DIFFERENCE],
                      "manual_discrepancy": label, "needs_discrepancy_review": label == "unlabeled",
                      "all_source_fields": fields})
    manifest = json.loads((run_dir / "manifest.json").read_text())
    condition = manifest["prompts"].get("image_text_policy", "legacy_text_visible_ocr_allowed")
    paired_path = run_dir / "paired_cases.jsonl"
    if paired_path.exists():
        paired_cases = [json.loads(line) for line in paired_path.read_text().splitlines()]
    else:
        paired_cases = []
        for n, image in enumerate(manifest["images"], 1):
            annotations = [{"source_csv_row": number, "fields": row} for number, row in enumerate(rows, 2)
                           if normalized_name(image_name(row)) == normalized_name(image["name"])]
            records = {}
            for persona in manifest["prompts"]["personas"]:
                record_path = run_dir / "records" / f"{image['id']}_{persona}.json"
                if record_path.exists():
                    records[persona] = json.loads(record_path.read_text())
            paired_cases.append({"case_number": n, "image_id": image["id"], "image_name": image["name"],
                                 "reference": {"annotations": annotations}, "model_outputs": records})
    jobs, availability = [], []
    for case in paired_cases:
        available = Counter()
        for annotation in case["reference"]["annotations"]:
            fields = annotation["fields"]
            for role, caption in original_captions(fields).items():
                available[role] += 1
                for persona, record in case["model_outputs"].items():
                    if not record.get("success"):
                        continue
                    result = record["result"]
                    job = {"job_id": f"{case['image_id']}_{persona}_row{annotation['source_csv_row']}_{role}",
                           "case_number": case["case_number"], "image_id": case["image_id"],
                           "image_name": case["image_name"], "persona_id": persona,
                           "source_csv_row": annotation["source_csv_row"],
                           "reference_role": role, "reference_field": caption["field"],
                           "reference_text": caption["text"],
                           "candidate": {k: result[k] for k in ("visible_description", "interpretation", "visible_evidence", "uncertainties")},
                           "candidate_sha256": hashlib.sha256(json.dumps(result, sort_keys=True, ensure_ascii=False).encode()).hexdigest(),
                           "reference_sha256": hashlib.sha256(caption["text"].encode()).hexdigest(),
                           "generation_condition": condition,
                           "evaluation_status": "pending_source_separated_review"}
                    jobs.append(job)
        availability.append({"case_number": case["case_number"], "image_id": case["image_id"],
                             "original_caption_rows": dict(available),
                             "both_original_sources_available": bool(available["french_original"] and available["han_nom_transcription"])})
    labels = Counter(r["manual_discrepancy"] for r in pairs)
    localized = [r for r in pairs if r["local_image_path"]]
    summary = {"source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
               "source_rows": len(rows), "both_original_caption_rows": len(pairs),
               "distinct_source_image_links": len({p["source_image_url"] for p in pairs}),
               "manual_discrepancy_counts": dict(labels),
               "manual_discrepancy_rate_among_labeled_pairs": labels["discrepancy"] / (labels["discrepancy"] + labels["no_discrepancy"]),
               "local_paired_rows": len(localized),
               "local_paired_images": len({p["local_image_path"] for p in localized}),
               "missing_local_paired_rows": len(pairs) - len(localized),
               "pilot_images": len(availability),
               "pilot_images_with_french_original": sum(bool(a["original_caption_rows"].get("french_original")) for a in availability),
               "pilot_images_with_han_nom_transcription": sum(bool(a["original_caption_rows"].get("han_nom_transcription")) for a in availability),
               "source_separated_review_jobs": len(jobs),
               "review_job_counts_by_source": dict(Counter(j["reference_role"] for j in jobs)),
               "role_mapping": {"French Text": "Original French caption", "Char Text": "Han-Nom caption transcribed into Quoc ngu; not the original glyph string", "Viet Translation": "Translation of the French caption, not a Han-Nom substitute", "English Translation": "Translation of the French caption; not an independent original source"},
               "interpretation": "2,878 is pair eligibility, not the number of discrepancies or unique images. Manual Y flags may include specificity differences; not all are logical contradictions.",
               "legacy_evaluation_status": "Superseded for source-specific and text-ignored claims. Preserve old combined review as exploratory, not a two-source accuracy estimate."}
    output.mkdir(parents=True, exist_ok=True)
    write_lines(output / "caption_pairs.jsonl", pairs)
    write_lines(output / "manual_discrepancies.jsonl", [p for p in pairs if p["manual_discrepancy"] == "discrepancy"])
    write_lines(output / "unlabeled_caption_pairs.jsonl", [p for p in pairs if p["needs_discrepancy_review"]])
    write_lines(output / "local_caption_pairs.jsonl", localized)
    write_lines(output / "missing_local_caption_pairs.jsonl", [p for p in pairs if not p["local_image_path"]])
    if condition == "legacy_text_visible_ocr_allowed":
        write_lines(output / "legacy_source_review_jobs.jsonl", jobs)
    write_lines(output / "source_review_jobs.jsonl", jobs)
    translations = {}
    for job in jobs:
        key = (job["source_csv_row"], job["reference_role"])
        translations[key] = {k: job[k] for k in ("image_name", "source_csv_row", "reference_role", "reference_field", "reference_text", "reference_sha256")}
        translations[key].update(english_text=None, translation_method=None, translator_or_model=None)
    write_lines(output / "reference_translation_requests.jsonl", translations.values())
    write_lines(output / "pilot_caption_availability.jsonl", availability)
    (output / "audit_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n")
    return summary


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path, default=ROOT / "outputs/groundtruth_sources/manual_sheet.csv")
    p.add_argument("--image-dir", type=Path, default=ROOT / "Compiled_Images")
    p.add_argument("--run-dir", "--legacy-run", dest="run_dir", type=Path, default=ROOT / "outputs/persona_report_50_20261013")
    p.add_argument("--output-dir", type=Path, default=ROOT / "outputs/caption_audit_20261105")
    args = p.parse_args()
    print(json.dumps(prepare(args.source, args.image_dir, args.run_dir, args.output_dir), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
