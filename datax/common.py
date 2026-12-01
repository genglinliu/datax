"""Shared paths and frozen experiment settings; no API calls at import time."""

from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import uuid

ROOT = Path(__file__).resolve().parents[1]
RUN = Path(os.environ.get("DATAX_RUN_DIR", ROOT / "runs/full")).expanduser().resolve()
SOURCE = ROOT / "data/annotations.csv"
SOURCE_SHA256 = "e3086b2be4fb5dfb0754b82fd812272fa05a2c147dee4dc3acfcc419d14827f7"
ENDPOINT = "https://api.openai.com/v1/responses"
MODEL = "gpt-6-luna"
CONFIG = {
    "model": MODEL,
    "reasoning_effort": "low",
    "max_output_tokens": 3000,
    "detail": "high",
}
CLIP_MODEL = "openai/clip-vit-base-patch32"
CLIP_REVISION = "3d74acf9a28c67741b2f4f2ea7635f0aaf6f0268"
STAGE_COUNTS = {
    "generation": 5558,
    "caption_pairs": 2878,
    "evaluation": 11512,
    "persona_comparisons": 2779,
}


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + "." + uuid.uuid4().hex + ".tmp")
    temp.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    temp.replace(path)


def api_key():
    key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not key:
        raise RuntimeError("Set OPENAI_API_KEY before running an API stage.")
    return key


def load_manifest():
    """Resolve image paths locally, including archives created on another machine."""
    manifest = read_json(RUN / "manifest.json")
    if manifest["source_csv_sha256"] != SOURCE_SHA256:
        raise ValueError("This run uses a different annotation snapshot.")
    for image in manifest["images"]:
        image["path"] = str(RUN / "images" / (image["image_key"] + ".png"))
    return manifest


@contextmanager
def stage_lock(stage):
    """Avoid concurrent writers for one run/stage (macOS and Linux)."""
    import fcntl

    RUN.mkdir(parents=True, exist_ok=True)
    with (RUN / (stage + ".lock")).open("a+") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def verify_source():
    if hashlib.sha256(SOURCE.read_bytes()).hexdigest() != SOURCE_SHA256:
        raise ValueError("Frozen annotations.csv checksum mismatch.")
