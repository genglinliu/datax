#!/usr/bin/env python3
"""Caption PNG images with the OpenAI Responses API."""

from __future__ import annotations

import argparse
import base64
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from openai import OpenAI


DEFAULT_PROMPT = (
    "Describe this image in 1-3 factual English sentences. "
    "Use only what is visible in the image. "
    "Do not infer historical context, cultural meaning, or metadata. "
    "If something is uncertain, say so briefly."
)


def load_api_key() -> str:
    try:
        import secrets as local_secrets  # type: ignore
    except ImportError as exc:
        raise RuntimeError("secrets.py could not be imported.") from exc

    api_key = getattr(local_secrets, "OPENAI_API_KEY", None)
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY was not found in secrets.py.")
    return api_key


def natural_key(path: Path) -> tuple[int, str]:
    match = re.match(r"^(\d+)", path.name)
    number = int(match.group(1)) if match else sys.maxsize
    return number, path.name.lower()


def list_pngs(image_dir: Path, limit: int | None) -> list[Path]:
    images = sorted(image_dir.glob("*.png"), key=natural_key)
    if limit is not None:
        images = images[:limit]
    return images


def encode_png_data_url(image_path: Path) -> str:
    encoded = base64.b64encode(image_path.read_bytes()).decode("utf-8")
    return f"data:image/png;base64,{encoded}"


def load_completed(output_path: Path) -> set[str]:
    if not output_path.exists():
        return set()

    completed: set[str] = set()
    with output_path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            image_name = record.get("image_name")
            if isinstance(image_name, str):
                completed.add(image_name)
    return completed


def usage_to_dict(usage: Any) -> dict[str, Any] | None:
    if usage is None:
        return None
    if hasattr(usage, "model_dump"):
        return usage.model_dump()
    if isinstance(usage, dict):
        return usage
    return None


def caption_image(
    client: OpenAI,
    image_path: Path,
    model: str,
    prompt: str,
    detail: str,
    max_output_tokens: int,
    reasoning_effort: str,
) -> dict[str, Any]:
    response = client.responses.create(
        model=model,
        input=[
            {
                "role": "user",
                "content": [
                    {"type": "input_text", "text": prompt},
                    {
                        "type": "input_image",
                        "image_url": encode_png_data_url(image_path),
                        "detail": detail,
                    },
                ],
            }
        ],
        max_output_tokens=max_output_tokens,
        reasoning={"effort": reasoning_effort},
    )
    caption = response.output_text.strip()
    if not caption:
        usage = usage_to_dict(getattr(response, "usage", None))
        raise RuntimeError(f"model returned an empty caption; usage={usage}")

    return {
        "image_name": image_path.name,
        "image_path": str(image_path),
        "caption": caption,
        "model": model,
        "response_id": response.id,
        "status": response.status,
        "incomplete_details": (
            response.incomplete_details.model_dump()
            if getattr(response, "incomplete_details", None) is not None
            else None
        ),
        "reasoning": {"effort": reasoning_effort},
        "usage": usage_to_dict(getattr(response, "usage", None)),
        "created_at": datetime.now(timezone.utc).isoformat(),
    }


def write_record(output_path: Path, record: dict[str, Any]) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate image-caption pairs for PNG files with GPT-5 mini."
    )
    parser.add_argument("--image-dir", type=Path, default=Path("Compiled_Images"))
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument("--model", default="gpt-5-mini")
    parser.add_argument("--output", type=Path, default=Path("outputs/gpt5mini_captions.jsonl"))
    parser.add_argument("--detail", choices=["low", "high", "auto"], default="high")
    parser.add_argument("--max-output-tokens", type=int, default=512)
    parser.add_argument(
        "--reasoning-effort",
        choices=["minimal", "low", "medium", "high"],
        default="minimal",
    )
    parser.add_argument("--prompt", default=DEFAULT_PROMPT)
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--dry-run", action="store_true", help="List selected images without calling the API.")
    parser.add_argument("--sleep", type=float, default=0.0, help="Seconds to sleep between requests.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    image_dir = args.image_dir
    if not image_dir.exists():
        print(f"Image directory does not exist: {image_dir}", file=sys.stderr)
        return 1

    images = list_pngs(image_dir, args.limit)
    if not images:
        print(f"No PNG images found in {image_dir}", file=sys.stderr)
        return 1

    if args.dry_run:
        print(f"Selected {len(images)} image(s):")
        for image_path in images:
            print(image_path)
        return 0

    if args.overwrite and args.output.exists():
        args.output.unlink()

    completed = set() if args.overwrite else load_completed(args.output)
    client = OpenAI(api_key=load_api_key())

    print(f"Captioning {len(images)} image(s) with {args.model}.")
    print(f"Writing JSONL to {args.output}")

    for index, image_path in enumerate(images, start=1):
        if image_path.name in completed:
            print(f"[{index}/{len(images)}] skip {image_path.name}")
            continue

        print(f"[{index}/{len(images)}] caption {image_path.name}")
        try:
            record = caption_image(
                client=client,
                image_path=image_path,
                model=args.model,
                prompt=args.prompt,
                detail=args.detail,
                max_output_tokens=args.max_output_tokens,
                reasoning_effort=args.reasoning_effort,
            )
        except Exception as exc:
            print(f"Failed on {image_path.name}: {exc}", file=sys.stderr)
            return 1

        write_record(args.output, record)
        if args.sleep:
            time.sleep(args.sleep)

    print("Done.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
