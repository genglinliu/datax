"""Freeze all records containing both substantive original captions."""

import argparse
from collections import defaultdict
from datetime import datetime, timezone
import csv
import hashlib
from pathlib import Path
from urllib.parse import unquote, urlparse
from .common import (
    CONFIG,
    ROOT,
    RUN,
    SOURCE,
    SOURCE_SHA256,
    read_json,
    verify_source,
    write_json,
)
from .sources import FRENCH, HAN_NOM, substantive


def select_images(source):
    groups = defaultdict(list)
    with Path(source).open(encoding="utf-8-sig", newline="") as handle:
        for row_number, fields in enumerate(csv.DictReader(handle), 2):
            if not (substantive(fields[FRENCH]) and substantive(fields[HAN_NOM])):
                continue
            url = fields["Link to Image"]
            name = unquote(urlparse(url).path.rsplit("/", 1)[-1])
            if not name or Path(name).name != name:
                raise ValueError("Invalid source image filename.")
            groups[name].append({"source_csv_row": row_number, "fields": fields})
    images = []
    for index, name in enumerate(
        sorted(groups, key=lambda s: (int(s.split("_", 1)[0]), s)), 1
    ):
        urls = {a["fields"]["Link to Image"] for a in groups[name]}
        if len(urls) != 1:
            raise ValueError("Multiple source URLs for " + name)
        key = "img_" + hashlib.sha256(name.encode()).hexdigest()[:16]
        images.append(
            {
                "index": index,
                "image_key": key,
                "source_number": name.split("_", 1)[0],
                "source_image_name": name,
                "source_url": next(iter(urls)),
                "path": "images/" + key + ".png",
                "annotations": groups[name],
            }
        )
    if len({i["image_key"] for i in images}) != len(images):
        raise ValueError("Image key collision.")
    return images


def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    verify_source()
    images = select_images(SOURCE)
    assert len(images) == 2779 and sum((len(i["annotations"]) for i in images)) == 2878
    prompts = read_json(ROOT / "datax/personas.json")
    if (RUN / "manifest.json").exists():
        old = read_json(RUN / "manifest.json")
        expected = [(i["image_key"], i["source_url"], i["annotations"]) for i in images]
        observed = [
            (i["image_key"], i["source_url"], i["annotations"]) for i in old["images"]
        ]
        if (
            old["config"] != CONFIG
            or old["prompts"] != prompts
            or old["source_csv_sha256"] != SOURCE_SHA256
            or (expected != observed)
        ):
            raise ValueError("Changed corpus or protocol; choose a new --run-dir.")
    else:
        write_json(
            RUN / "manifest.json",
            {
                "created_at": datetime.now(timezone.utc).isoformat(),
                "reference_run_date": "2026-11-06",
                "source_csv_path": "data/annotations.csv",
                "source_csv_sha256": SOURCE_SHA256,
                "eligible_caption_records": 2878,
                "unique_images": 2779,
                "config": CONFIG,
                "prompts": prompts,
                "image_condition": "Source-linked Compiled_Images_Lower_Res PNG for every image; all writing remains in pixels but prompt prohibits using it",
                "record_key": "SHA256 of the complete source filename, not the numeric prefix",
                "images": images,
            },
        )
    (RUN / "images").mkdir(parents=True, exist_ok=True)
    print("Frozen 2,779 images / 2,878 original-caption pairs in", RUN)


if __name__ == "__main__":
    main()
