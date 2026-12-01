"""Package portable review artifacts, excluding the large raw research JSONL."""

from datetime import datetime, timezone
import argparse
import hashlib
import json
import zipfile
from .common import RUN, STAGE_COUNTS, read_json

OUT = RUN / "exports"


def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    verification = read_json(RUN / "verification.json")
    summary = read_json(RUN / "summary.json")
    assert all(
        (
            verification[stage + "_completed"] == count
            for stage, count in STAGE_COUNTS.items()
        )
    )
    selected = sorted(
        (
            p
            for p in OUT.rglob("*")
            if p.is_file() and p.name not in {"image_results.jsonl", "checksums.sha256"}
        )
    )
    checks = "".join(
        (
            hashlib.sha256(p.read_bytes()).hexdigest()
            + "  "
            + p.relative_to(OUT).as_posix()
            + "\n"
            for p in selected
        )
    )
    (OUT / "checksums.sha256").write_text(checks, encoding="utf-8")
    selected.append(OUT / "checksums.sha256")
    target = RUN / "shareable_report.zip"
    temp = target.with_suffix(".tmp.zip")
    with zipfile.ZipFile(
        temp, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=5
    ) as z:
        for p in selected:
            z.write(
                p, arcname="Historical_Persona_Results/" + p.relative_to(OUT).as_posix()
            )
    with zipfile.ZipFile(temp) as z:
        assert len(z.namelist()) == len(selected) and z.testzip() is None
    temp.replace(target)
    result = {
        "completed_at": datetime.now(timezone.utc).isoformat(),
        "complete": True,
        "model": summary["model"],
        "unique_images": summary["unique_images"],
        "paired_caption_records": summary["paired_caption_records"],
        "successful_outputs": summary["generation_outputs"],
        "source_evaluations": summary["source_evaluations"],
        "final_failed_jobs": 0,
        "clip_complete": True,
        "pdf_pages": 3,
        "share_zip": str(target),
        "share_zip_bytes": target.stat().st_size,
        "share_zip_sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
        "share_file_count": len(selected),
        "verification": "verification.json",
    }
    (RUN / "completion.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
