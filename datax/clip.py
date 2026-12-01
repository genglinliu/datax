"""Batch CLIPScore and per-original-caption RefCLIPScore with resumable feature caches."""

from datetime import datetime, timezone
import argparse
import hashlib
import json
import os
from pathlib import Path
import time
import numpy as np
from PIL import Image
import torch
from transformers import CLIPModel, CLIPProcessor
from .common import ROOT, RUN, load_manifest, CLIP_MODEL, CLIP_REVISION

OUT = RUN / "clip"


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    temp.replace(path)


def lines(path, rows):
    path.write_text(
        "".join((json.dumps(r, ensure_ascii=False) + "\n" for r in rows)),
        encoding="utf-8",
    )


def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    started = time.monotonic()
    OUT.mkdir(exist_ok=True)
    manifest = load_manifest()
    images = manifest["images"]
    info = {"model_id": CLIP_MODEL, "resolved_commit": CLIP_REVISION}
    device = os.environ.get("DATAX_CLIP_DEVICE", "cpu")
    if device not in {"cpu", "mps", "cuda"}:
        raise ValueError("DATAX_CLIP_DEVICE must be cpu, mps or cuda")
    torch.set_num_threads(6)
    cache_dir = Path(
        os.environ.get("DATAX_MODEL_CACHE", ROOT / ".cache/huggingface")
    ).expanduser()
    model = (
        CLIPModel.from_pretrained(
            info["model_id"], revision=info["resolved_commit"], cache_dir=cache_dir
        )
        .to(device)
        .eval()
    )
    processor = CLIPProcessor.from_pretrained(
        info["model_id"],
        revision=info["resolved_commit"],
        cache_dir=cache_dir,
        use_fast=False,
    )
    config = {
        "model_id": info["model_id"],
        "resolved_commit": info["resolved_commit"],
        "device": device,
        "torch_version": torch.__version__,
        "prefix": "A photo depicts ",
        "token_limit": 77,
        "scale": "2.5 * max(image-text cosine, 0)",
        "candidate_field": "visible_description",
        "reference_policy": "Independent English translations of French Text and Char Text, kept separate per source CSV row",
        "image_condition": manifest["image_condition"],
        "image_batch_size": 32,
        "text_batch_size": 128,
    }
    text_index = {}
    texts = []
    occurrences = []
    generation = {}
    captions = {}

    def add_text(text, metadata):
        if text not in text_index:
            text_index[text] = len(texts)
            texts.append(text)
        index = text_index[text]
        occurrences.append(
            {
                **metadata,
                "text_index": index,
                "text_sha256": hashlib.sha256(text.encode()).hexdigest(),
            }
        )
        return index

    for item in images:
        key = item["image_key"]
        for persona in ["french_colonial", "vietnamese_local"]:
            record = json.loads(
                (RUN / "generation/records" / f"{key}_{persona}.json").read_text(
                    encoding="utf-8"
                )
            )
            assert record["success"]
            generation[key, persona] = add_text(
                record["result"]["visible_description"],
                {"kind": "candidate", "image_key": key, "persona_id": persona},
            )
        for a in item["annotations"]:
            row = a["source_csv_row"]
            record = json.loads(
                (RUN / "caption_pairs/records" / f"row_{row}.json").read_text(
                    encoding="utf-8"
                )
            )
            assert record["success"]
            for role, field in [
                ("french_original", "french_english"),
                ("han_nom_transcription", "han_nom_english"),
            ]:
                captions[row, role] = add_text(
                    record["result"][field],
                    {
                        "kind": "reference_translation",
                        "image_key": key,
                        "source_csv_row": row,
                        "reference_role": role,
                        "source_record": str(
                            RUN / "caption_pairs/records" / f"row_{row}.json"
                        ),
                    },
                )
    config["text_inventory_sha256"] = hashlib.sha256(
        json.dumps(texts, ensure_ascii=False).encode()
    ).hexdigest()
    image_hashes = []
    for item in images:
        expected = json.loads(
            (RUN / "image_records" / f"{item['image_key']}.json").read_text(
                encoding="utf-8"
            )
        )["sha256"]
        assert hashlib.sha256(Path(item["path"]).read_bytes()).hexdigest() == expected
        image_hashes.append(expected)
    config["image_inventory_sha256"] = hashlib.sha256(
        json.dumps(image_hashes).encode()
    ).hexdigest()
    config_path = OUT / "manifest.json"
    if config_path.exists():
        assert json.loads(config_path.read_text(encoding="utf-8")) == config, (
            "Changed CLIP inputs/configuration; use a fresh clip folder"
        )
    else:
        save(config_path, config)
    lines(OUT / "text_occurrences.jsonl", occurrences)
    lines(
        OUT / "texts.jsonl",
        [
            {
                "text_index": n,
                "text": s,
                "sha256": hashlib.sha256(s.encode()).hexdigest(),
            }
            for n, s in enumerate(texts)
        ],
    )
    image_features = []
    for start in range(0, len(images), 32):
        batch = images[start : start + 32]
        path = OUT / "image_batches" / f"{start:06}.npy"
        path.parent.mkdir(exist_ok=True)
        if path.exists():
            features = np.load(path)
        else:
            pictures = []
            for item in batch:
                with Image.open(item["path"]) as im:
                    pictures.append(im.convert("RGB"))
            inputs = processor(images=pictures, return_tensors="pt").to(device)
            with torch.inference_mode():
                vector = model.get_image_features(**inputs).float()
                vector = vector / vector.norm(dim=-1, keepdim=True)
            features = vector.cpu().numpy()
            np.save(path, features)
        assert features.shape == (len(batch), 512)
        image_features.append(features)
        state = {
            "stage": "clip_images",
            "processed": min(start + 32, len(images)),
            "expected": len(images),
            "elapsed_seconds": round(time.monotonic() - started),
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        save(RUN / "clip_status.json", state)
        if start % 256 == 0 or start + 32 >= len(images):
            print(json.dumps(state), flush=True)
    image_features = np.vstack(image_features)
    np.save(OUT / "image_features.npy", image_features)
    text_features = []
    token_lengths = []
    for start in range(0, len(texts), 128):
        batch = texts[start : start + 128]
        prefixed = [config["prefix"] + t for t in batch]
        path = OUT / "text_batches" / f"{start:06}.npy"
        path.parent.mkdir(exist_ok=True)
        lengths = [
            len(x)
            for x in processor.tokenizer(
                prefixed, add_special_tokens=True, truncation=False, verbose=False
            )["input_ids"]
        ]
        if path.exists():
            features = np.load(path)
        else:
            inputs = processor(
                text=prefixed,
                return_tensors="pt",
                padding=True,
                truncation=True,
                max_length=77,
            ).to(device)
            with torch.inference_mode():
                vector = model.get_text_features(**inputs).float()
                vector = vector / vector.norm(dim=-1, keepdim=True)
            features = vector.cpu().numpy()
            np.save(path, features)
        assert features.shape == (len(batch), 512)
        text_features.append(features)
        token_lengths.extend(lengths)
        state = {
            "stage": "clip_texts",
            "processed": min(start + 128, len(texts)),
            "expected": len(texts),
            "elapsed_seconds": round(time.monotonic() - started),
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        save(RUN / "clip_status.json", state)
        if start % 1024 == 0 or start + 128 >= len(texts):
            print(json.dumps(state), flush=True)
    text_features = np.vstack(text_features)
    np.save(OUT / "text_features.npy", text_features)
    scores = []
    reference_scores = []
    for item, image in zip(images, image_features):
        key = item["image_key"]
        for persona in ["french_colonial", "vietnamese_local"]:
            ti = generation[key, persona]
            candidate = text_features[ti]
            cosine = float(image.dot(candidate))
            score = 2.5 * max(cosine, 0)
            scores.append(
                {
                    "image_key": key,
                    "source_image_name": item["source_image_name"],
                    "persona_id": persona,
                    "image_text_cosine": cosine,
                    "CLIPScore": score,
                    "candidate_token_length": token_lengths[ti],
                    "candidate_truncated": token_lengths[ti] > 77,
                }
            )
            for a in item["annotations"]:
                for role in ["french_original", "han_nom_transcription"]:
                    ri = captions[a["source_csv_row"], role]
                    reference = text_features[ri]
                    reference_cosine = float(candidate.dot(reference))
                    refclip = (
                        2 * score * reference_cosine / (score + reference_cosine)
                        if reference_cosine >= 0 and score + reference_cosine
                        else 0.0
                        if reference_cosine == 0
                        else None
                    )
                    reference_scores.append(
                        {
                            "image_key": key,
                            "source_csv_row": a["source_csv_row"],
                            "persona_id": persona,
                            "reference_role": role,
                            "candidate_reference_text_cosine": reference_cosine,
                            "RefCLIPScore": refclip,
                            "reference_image_CLIPScore": 2.5
                            * max(float(image.dot(reference)), 0),
                            "reference_token_length": token_lengths[ri],
                            "reference_truncated": token_lengths[ri] > 77,
                            "candidate_truncated": token_lengths[ti] > 77,
                        }
                    )
    assert len(scores) == 5558 and len(reference_scores) == 11512
    lines(OUT / "scores.jsonl", scores)
    lines(OUT / "reference_scores.jsonl", reference_scores)
    summary = {
        "images": len(images),
        "candidate_scores": len(scores),
        "source_specific_reference_scores": len(reference_scores),
        "unique_texts_encoded": len(texts),
        "truncated_candidate_count": sum((x["candidate_truncated"] for x in scores)),
        "truncated_reference_score_count": sum(
            (x["reference_truncated"] for x in reference_scores)
        ),
        "per_persona": {
            p: {
                "count": len((v := [r for r in scores if r["persona_id"] == p])),
                "mean_CLIPScore": float(np.mean([r["CLIPScore"] for r in v])),
            }
            for p in ["french_colonial", "vietnamese_local"]
        },
        "elapsed_seconds": round(time.monotonic() - started),
    }
    save(OUT / "summary.json", summary)
    save(RUN / "clip_status.json", {"stage": "clip", "complete": True, **summary})
    print(json.dumps(summary), flush=True)


if __name__ == "__main__":
    main()
