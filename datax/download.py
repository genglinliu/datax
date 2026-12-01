"""Fetch the frozen, original-caption-paired image collection with image-level provenance."""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit, urlunsplit, quote, unquote
from PIL import Image
from .common import RUN, load_manifest


def atomic_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    tmp.replace(path)


def download(item):
    target = Path(item["path"])
    target.parent.mkdir(parents=True, exist_ok=True)
    record_path = RUN / "image_records" / f"{item['image_key']}.json"
    if target.exists() and record_path.exists():
        record = json.loads(record_path.read_text(encoding="utf-8"))
        if (
            record.get("success")
            and hashlib.sha256(target.read_bytes()).hexdigest() == record["sha256"]
        ):
            return record
    split = urlsplit(item["source_url"])
    assert split.hostname == "cs.brown.edu"
    url = urlunsplit(
        (
            split.scheme,
            split.netloc,
            quote(unquote(split.path), safe="/:@"),
            split.query,
            "",
        )
    )
    attempts = []
    for attempt in range(1, 5):
        started = time.monotonic()
        try:
            request = urllib.request.Request(
                url, headers={"User-Agent": "DataX historical image research/1.0"}
            )
            with urllib.request.urlopen(request, timeout=60) as response:
                data = response.read(40 * 1024 * 1024 + 1)
                status = response.status
                content_type = response.headers.get("Content-Type")
                final_url = response.url
            if len(data) > 40 * 1024 * 1024:
                raise ValueError("Image exceeds size cap")
            tmp = target.with_suffix(".download")
            tmp.write_bytes(data)
            with Image.open(tmp) as im:
                im.verify()
            with Image.open(tmp) as im:
                width, height = im.size
                fmt = im.format
            if fmt != "PNG":
                raise ValueError(f"Expected original PNG, received {fmt}")
            tmp.replace(target)
            record = {
                "image_key": item["image_key"],
                "source_image_name": item["source_image_name"],
                "source_url": item["source_url"],
                "resolved_url": final_url,
                "success": True,
                "http_status": status,
                "content_type": content_type,
                "bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
                "width": width,
                "height": height,
                "retrieved_at": datetime.now(timezone.utc).isoformat(),
                "attempts": attempts
                + [
                    {
                        "attempt": attempt,
                        "success": True,
                        "elapsed_seconds": round(time.monotonic() - started, 2),
                    }
                ],
            }
            atomic_json(record_path, record)
            return record
        except Exception as exc:
            attempts.append(
                {
                    "attempt": attempt,
                    "success": False,
                    "error_type": type(exc).__name__,
                    "error": str(exc),
                    "elapsed_seconds": round(time.monotonic() - started, 2),
                }
            )
            if isinstance(exc, urllib.error.HTTPError) and exc.code in {
                400,
                401,
                403,
                404,
                410,
            }:
                break
            if attempt < 4:
                time.sleep(2**attempt)
    record = {
        "image_key": item["image_key"],
        "source_image_name": item["source_image_name"],
        "source_url": item["source_url"],
        "success": False,
        "attempts": attempts,
    }
    atomic_json(record_path, record)
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    items = load_manifest()["images"]
    results = []
    started = time.monotonic()
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = [pool.submit(download, item) for item in items]
        for f in as_completed(futures):
            results.append(f.result())
            if len(results) % 50 == 0 or len(results) == len(items):
                summary = {
                    "stage": "download",
                    "processed": len(results),
                    "expected": len(items),
                    "success": sum((r["success"] for r in results)),
                    "failed": sum((not r["success"] for r in results)),
                    "elapsed_seconds": round(time.monotonic() - started),
                }
                atomic_json(RUN / "download_status.json", summary)
                print(json.dumps(summary), flush=True)
    failed = [r for r in results if not r["success"]]
    atomic_json(RUN / "download_failures.json", failed)
    if failed:
        raise SystemExit(
            f"{len(failed)} source images failed; records retained for recovery"
        )


if __name__ == "__main__":
    main()
