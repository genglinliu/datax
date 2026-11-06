#!/usr/bin/env python3
"""Run two independent historical-persona image interpretations using stdlib only."""

from __future__ import annotations

import argparse
import base64
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import hashlib
import html
import importlib.util
import json
from pathlib import Path
import re
import time
import urllib.error
import urllib.request

from caption_sources import original_captions

ROOT = Path(__file__).resolve().parent
ENDPOINT = "https://api.openai.com/v1/responses"
SCHEMA = {
    "type": "object",
    "properties": {
        "visible_description": {"type": "string"},
        "interpretation": {"type": "string"},
        "visible_evidence": {"type": "array", "items": {"type": "string"}},
        "uncertainties": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["visible_description", "interpretation", "visible_evidence", "uncertainties"],
    "additionalProperties": False,
}


def write_json(path: Path, obj: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def key_from_file() -> str:
    # Always select this exact file, even if Python has cached the stdlib secrets module.
    spec = importlib.util.spec_from_file_location("datax_api_credentials", ROOT / "secrets.py")
    if spec is None or spec.loader is None:
        raise RuntimeError("Cannot load the repository's secrets.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    key = getattr(module, "OPENAI_API_KEY", None)
    if not isinstance(key, str) or not key.strip():
        raise RuntimeError("secrets.py must define OPENAI_API_KEY")
    return key.strip()


def interpret(image: Path, persona_id: str, prompts: dict, config: dict, key: str) -> dict:
    started = time.monotonic()
    system = prompts["shared_instructions"] + "\n\n" + prompts["personas"][persona_id]["prompt"]
    request_body = {
        "model": config["model"],
        "store": False,
        "reasoning": {"effort": config["reasoning_effort"]},
        "max_output_tokens": config["max_output_tokens"],
        "text": {"format": {"type": "json_schema", "name": "historical_interpretation", "strict": True, "schema": SCHEMA}},
        "input": [
            {"role": "system", "content": system},
            {"role": "user", "content": [
                {"type": "input_text", "text": prompts["shared_context"] + "\n\nInterpret the attached drawing."},
                {"type": "input_image", "detail": config["detail"], "image_url": "data:image/png;base64," + base64.b64encode(image.read_bytes()).decode("ascii")},
            ]},
        ],
    }
    request = urllib.request.Request(
        ENDPOINT, data=json.dumps(request_body).encode("utf-8"), method="POST",
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
    )
    record = {"image_name": image.name, "persona_id": persona_id, "created_at": datetime.now(timezone.utc).isoformat()}
    try:
        # No automatic retry: keep one generation per condition, and preserve failures.
        with urllib.request.urlopen(request, timeout=180) as response:
            raw = json.load(response)
            record["request_id"] = response.headers.get("x-request-id")
        record["raw_response"] = raw
        if raw.get("status") != "completed":
            raise ValueError(f"Response status {raw.get('status')}: {raw.get('incomplete_details')}")
        parts = [part for item in raw.get("output", []) if item.get("type") == "message" for part in item.get("content", [])]
        refusals = [part.get("refusal", "") for part in parts if part.get("type") == "refusal"]
        if refusals:
            raise ValueError("Model refusal: " + " ".join(refusals))
        text = "".join(part.get("text", "") for part in parts if part.get("type") == "output_text")
        parsed = json.loads(text)
        if not isinstance(parsed, dict) or set(parsed) != set(SCHEMA["required"]):
            raise ValueError("Unexpected interpretation fields")
        for field in ("visible_description", "interpretation"):
            if not isinstance(parsed[field], str) or not parsed[field].strip():
                raise ValueError(f"Empty or invalid {field}")
        for field in ("visible_evidence", "uncertainties"):
            if not isinstance(parsed[field], list) or not all(isinstance(v, str) for v in parsed[field]):
                raise ValueError(f"Invalid {field}")
        record["result"] = parsed
        record["success"] = True
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        record.update(success=False, error_type="HTTPError", http_status=exc.code, error=body[:4000].replace(key, "[redacted]"))
    except Exception as exc:
        record.update(success=False, error_type=type(exc).__name__, error=str(exc).replace(key, "[redacted]"))
    record["elapsed_seconds"] = round(time.monotonic() - started, 3)
    return record


def render_report(out: Path, manifest: dict, prompts: dict, reference_path: Path) -> None:
    references = {}
    if reference_path.exists():
        references = {r["image_name"]: r for r in (json.loads(line) for line in reference_path.read_text().splitlines() if line.strip())}
    cards = []
    all_records = []
    for image in manifest["images"]:
        image_path = Path(image["path"])
        ref = references.get(image["name"], {})
        reference_blocks = []
        for annotation in ref.get("annotations", []):
            originals = original_captions(annotation["fields"])
            for role, label in [("french_original", "Original French caption"), ("han_nom_transcription", "Han-Nom caption in Quoc ngu transcription")]:
                caption = originals.get(role)
                value = caption["text"] if caption else "Unavailable; translations are not substituted."
                reference_blocks.append("<p><strong>" + label + "</strong>: " + html.escape(value) + "</p>")
        reference = "".join(reference_blocks) or "<p>No verified filename match in manual annotation sheet.</p>"
        columns = []
        for persona_id, persona in prompts["personas"].items():
            path = out / "records" / f"{image['id']}_{persona_id}.json"
            record = json.loads(path.read_text()) if path.exists() else {"success": False, "error": "Not run"}
            all_records.append(record)
            if record.get("success"):
                result = record["result"]
                body = "<p>" + html.escape(result["visible_description"]) + "</p><p>" + html.escape(result["interpretation"]) + "</p>"
                body += "<h4>Visible evidence</h4><ul>" + "".join("<li>" + html.escape(x) + "</li>" for x in result["visible_evidence"]) + "</ul>"
                body += "<h4>Uncertainties</h4><ul>" + "".join("<li>" + html.escape(x) + "</li>" for x in result["uncertainties"]) + "</ul>"
            else:
                body = "<p>" + html.escape(record.get("error", "Failed")) + "</p>"
            columns.append("<section><h3>" + html.escape(persona["label"]) + "</h3>" + body + "</section>")
        reference_details = []
        for annotation in ref.get("annotations", []):
            fields = annotation["fields"]
            entries = {k: fields.get(k, "") for k in ("Page Number", "French Text", "Char Text", "Viet Translation", "9a. Gender: Gendered based on Captions", "9b. Gender: Gendered based on Visual", "5. Focus of Caption", "5a. Action: Action Type", "5b. Object: Object Type")}
            reference_details.append("<pre>" + html.escape(json.dumps(entries, ensure_ascii=False, indent=2)) + "</pre>")
        details = '<details><summary>Manual reference fields</summary>' + "".join(reference_details) + '</details>' if reference_details else ''
        source_uri = "data:image/png;base64," + base64.b64encode(image_path.read_bytes()).decode("ascii")
        cards.append(f'<article><h2>{html.escape(image["name"])}</h2><img src="{source_uri}" alt="Historical drawing"><div class="reference"><strong>Original reference captions withheld from model</strong>{reference}</div>' + details + '<div class="columns">' + "".join(columns) + "</div></article>")
    successes = sum(bool(r.get("success")) for r in all_records)
    summary = {"successful_requests": successes, "expected_requests": len(manifest["images"]) * 2,
               "images_with_manual_references": sum(bool(references.get(i["name"], {}).get("annotations")) for i in manifest["images"])}
    write_json(out / "summary.json", summary)
    (out / "interpretations.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in all_records), encoding="utf-8")
    page = '''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Historical persona pilot</title><style>body{font:16px/1.6 system-ui,sans-serif;max-width:1200px;margin:32px auto;padding:0 24px;color:#20302e;background:#f7f5ef}h1,h2,h3{line-height:1.25}article{background:white;padding:28px;margin:28px 0;border:1px solid #ddd8ca;border-radius:10px}article img{display:block;max-width:100%;max-height:500px;margin:20px auto}.columns{display:grid;grid-template-columns:1fr 1fr;gap:32px}.reference{background:#eeeade;padding:12px}h4{margin-bottom:4px}ul{margin-top:4px}pre{white-space:pre-wrap;font-size:14px}summary{cursor:pointer}@media(max-width:700px){.columns{grid-template-columns:1fr}}</style><h1>Hanoi, 1909: two simulated observers</h1>'''
    page += f'<p>{html.escape(manifest["config"]["model"])} · {len(manifest["images"])} images · {successes} / {len(all_records)} successful interpretations.</p>'
    policy = prompts.get("image_text_policy", "legacy_text_visible_ocr_allowed")
    page += '<p>Image text condition: <strong>' + html.escape(policy) + '</strong>. An ignore-text instruction leaves the pixels visible; it is not a masked-image condition.</p>'
    page += '<p>Both conditions use identical images, historical context, English output and format. Each is an independent request. Filenames, external captions and manual labels are withheld. Differences may reflect these constructed persona prompts and generation variation; each condition is sampled once. See the saved selection manifest for sampling details.</p>'
    page += '<details><summary>Exact persona prompts and shared instructions</summary><pre>' + html.escape(json.dumps(prompts, ensure_ascii=False, indent=2)) + '</pre></details>'
    page += "".join(cards) + "</html>"
    (out / "comparison.html").write_text(page, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image-dir", type=Path, default=ROOT / "Compiled_Images")
    parser.add_argument("--prompts", type=Path, default=ROOT / "prompts/historical_personas_ignore_text_v2.json")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "outputs/persona_pilot_ignore_text_v2")
    parser.add_argument("--references", type=Path, default=ROOT / "outputs/groundtruth_sources/image_references.jsonl")
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument("--selection", type=Path, help="JSON selection file containing an images list with name fields; overrides --limit")
    parser.add_argument("--model", default="gpt-6-luna")
    parser.add_argument("--reasoning-effort", default="low", choices=["none", "low", "medium", "high", "xhigh", "max"])
    parser.add_argument("--max-output-tokens", type=int, default=3000)
    parser.add_argument("--detail", default="high", choices=["low", "high", "auto"])
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--render-only", action="store_true")
    args = parser.parse_args()
    if args.limit < 1 or args.max_output_tokens < 1:
        parser.error("limit and max-output-tokens must be positive")
    prompts = json.loads(args.prompts.read_text())
    if args.selection:
        selection = json.loads(args.selection.read_text())
        names = [item["name"] for item in selection["images"]]
        if len(names) != len(set(names)) or any(Path(name).name != name for name in names):
            parser.error("Selection must contain unique filenames without directory components")
        images = [args.image_dir / name for name in names]
        if any(not p.is_file() for p in images):
            parser.error("Selected image is missing")
    else:
        images = sorted(args.image_dir.glob("*.png"), key=lambda p: (int(re.match(r"\d+", p.name)[0]), p.name))[:args.limit]
    if not images:
        parser.error("No PNG images found")
    config = {"model": args.model, "reasoning_effort": args.reasoning_effort, "max_output_tokens": args.max_output_tokens, "detail": args.detail}
    manifest = {"config": config, "prompts": prompts, "schema": SCHEMA, "endpoint": ENDPOINT,
                "images": [{"id": p.name.split("_", 1)[0], "name": p.name, "path": str(p.resolve()), "sha256": hashlib.sha256(p.read_bytes()).hexdigest()} for p in images]}
    if args.dry_run:
        print(json.dumps({"config": config, "images": [p.name for p in images], "requests": 2 * len(images)}, ensure_ascii=False, indent=2))
        return 0
    args.output_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = args.output_dir / "manifest.json"
    if manifest_path.exists() and json.loads(manifest_path.read_text()) != manifest:
        parser.error("This output directory belongs to a different configuration. Use a new --output-dir.")
    write_json(manifest_path, manifest)
    if not args.render_only:
        key = key_from_file()
        with ThreadPoolExecutor(max_workers=2) as pool:
            for index, image in enumerate(images):
                persona_ids = list(prompts["personas"])
                if index % 2:
                    persona_ids.reverse()
                tasks = {}
                for persona_id in persona_ids:
                    target = args.output_dir / "records" / f"{image.name.split('_', 1)[0]}_{persona_id}.json"
                    if target.exists():
                        # Failures are also preserved; rerun explicitly into a new directory if needed.
                        print("keep", target.name, flush=True)
                        continue
                    tasks[pool.submit(interpret, image, persona_id, prompts, config, key)] = target
                for future in as_completed(tasks):
                    result = future.result()
                    write_json(tasks[future], result)
                    print(image.name, result["persona_id"], "OK" if result["success"] else result.get("error"), flush=True)
                failed_access = [json.loads(p.read_text()) for p in tasks.values()]
                if any(r.get("http_status") in (400, 401, 403, 404, 429) for r in failed_access):
                    print("Stopping after access/parameter/quota error. Requested model is unchanged.", flush=True)
                    break
    render_report(args.output_dir, manifest, prompts, args.references)
    summary = json.loads((args.output_dir / "summary.json").read_text())
    print(json.dumps(summary), flush=True)
    return 0 if summary["successful_requests"] == summary["expected_requests"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
