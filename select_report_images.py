#!/usr/bin/env python3
"""Freeze a 50-image purposive sample before generating the additional interpretations."""

from collections import Counter
import hashlib
import json
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "outputs/persona_report_50_20261013"
OLD = ROOT / "outputs/persona_pilot_gpt6luna_20261012"
GROUPS = {
    "Labor and craft": [3260, 3412, 3428, 4104, 4180, 4268, 4270, 3133, 3141, 4246],
    "Care and social relations": [2670, 3446, 4163, 3688, 3726, 3984, 4122, 3194, 2632, 4217],
    "Ritual and iconography": [3199, 3209, 3240, 3250, 3436, 4133, 4107, 4165, 3265, 3289],
    "Everyday objects and dress": [3376, 3362, 4092, 4174, 4205, 3424, 3109, 3137, 3179, 3164],
}


def main():
    refs = {r["image_name"]: r for r in (json.loads(line) for line in (ROOT / "outputs/groundtruth_sources/image_references.jsonl").read_text().splitlines())}
    files = {int(p.name.split("_", 1)[0]): p for p in (ROOT / "Compiled_Images").glob("*.png")}
    original = json.loads((OLD / "manifest.json").read_text())
    selected = [{"name": i["name"], "group": "Original pilot", "reason": "Retained from the first ten numerically sorted available images", "reuse_records_from": str(OLD / "records")} for i in original["images"]]
    for group, ids in GROUPS.items():
        for image_id in ids:
            p = files[image_id]
            assert refs[p.name]["annotations"], f"Missing verified annotations for {p.name}"
            selected.append({"name": p.name, "group": group, "reason": "Purposive coverage of this research topic using source captions and human-coded annotations; chosen before new generations"})
    assert len(selected) == len({i["name"] for i in selected}) == 50
    for item in selected:
        item["sha256"] = hashlib.sha256((ROOT / "Compiled_Images" / item["name"]).read_bytes()).hexdigest()
    selection = {"date_local": "2026-10-13", "sample_size": 50, "method": "Ten original convenience-sample images plus forty purposively chosen annotated images, ten per topic group. Groups are analyst selection labels, not new expert annotations. No selection uses newly generated model outputs.", "not_population_representative": True,
                 "annotation_coverage": sum(bool(refs[i["name"]]["annotations"]) for i in selected), "images": selected}
    OUT.mkdir(parents=True, exist_ok=True)
    target = OUT / "selection.json"
    if target.exists():
        assert json.loads(target.read_text()) == selection, "Existing selection differs"
    else:
        target.write_text(json.dumps(selection, ensure_ascii=False, indent=2) + "\n")
    records = OUT / "records"
    records.mkdir(exist_ok=True)
    for item in original["images"]:
        for persona_id in original["prompts"]["personas"]:
            name = f"{item['id']}_{persona_id}.json"
            source = OLD / "records" / name
            dest = records / name
            if dest.exists():
                assert dest.read_bytes() == source.read_bytes()
            else:
                shutil.copy2(source, dest)
    (OUT / "reuse_provenance.json").write_text(json.dumps({"source_run": str(OLD), "source_config": original["config"], "source_prompts_sha256": hashlib.sha256(json.dumps(original["prompts"], sort_keys=True).encode()).hexdigest(), "reused_images": 10, "reused_generations": 20, "new_generations_planned": 80}, indent=2) + "\n")
    print(json.dumps({"images": 50, "annotation_coverage": selection["annotation_coverage"], "groups": dict(Counter(i["group"] for i in selected)), "new_requests": 80}, indent=2))


if __name__ == "__main__":
    main()
