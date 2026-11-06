# Full-corpus historical persona experiment

Completed 6 November 2026 (UTC and America/Los_Angeles). This is a fresh ignore-image-text run, separate from the October 50-image pilot.

## Read and share

- `exports/Full_Persona_Findings.pdf`: three-page English brief, with background, exact comparisons, findings and three illustrated cases.
- `exports/index.html`: offline search, relation/manual-flag filters and pages of 50 images. Open it directly in a browser. Keep `cases/` next to it when copying the viewer. Each individual case HTML embeds its image and original annotations and can also be opened on its own.
- `exports/paired_results.csv`: 2,878 rows, one per original-caption pair. Includes both outputs, both originals, human and model discrepancy labels, four source judgments, CLIP metrics, evidence, annotations and links.
- `exports/image_results.csv`: 2,779 rows, one per unique image. Preserves lists of linked annotation rows.
- `exports/image_results.jsonl`: full joined records, including raw API responses and original annotations, one JSON object per image. This large research export stays outside the lightweight sharing bundle.
- `shareable_report.zip`: the PDF, offline viewer/case folder, both CSVs, all original annotation exports and a short readme. Extract the whole ZIP before opening the viewer. It excludes API credentials, model weights and the full raw API archive.

The CSV comparison links are relative to each CSV's folder. `case_absolute_url` and raw-output paths additionally identify this machine's research files. Original-image links point to the source website. All 22 original annotation fields are preserved in the per-row JSON files and the case pages; French-derived translation columns remain original metadata.

## Frozen corpus and source fields

The annotation sheet snapshot was retrieved on 12 October 2026 and contains 4,454 rows and 22 fields. The source CSV is copied to `sources/manual_sheet.csv`; SHA-256: e3086b2be4fb5dfb0754b82fd812272fa05a2c147dee4dc3acfcc419d14827f7. Source provenance is retained alongside it. This experiment uses that snapshot rather than assuming the live sheet has the same contents.

Paired eligibility requires substantive `French Text` AND `Char Text`, excluding blank/NA placeholders. This yields 2,878 annotation records and 2,779 unique source-image URLs/filenames. All 2,779 downloaded PNG byte hashes are distinct. Only 2,692 numeric filename prefixes are unique; full-filename hash keys prevent cross-image collisions. There are 99 additional annotation rows beyond one per image, all retained.

- `French Text`: original French caption.
- `Char Text`: Han-Nom caption in Quoc ngu transcription.
- `Viet Translation` / `English Translation`: translations accompanying the French caption; not substitutes for the Han-Nom source.
- Existing discrepancy labels: 553 Y, 2,319 N, six unknown. Keep these separate from model judgments.

Every image is downloaded from its sheet-linked `Compiled_Images_Lower_Res` PNG URL, including images that also existed in the local full-resolution collection. Source URL, dimensions, hash and download details are in `image_records/`.

## Generation and evaluation protocol

Use `gpt-6-luna`, low reasoning effort, high image detail and a 3,000 output-token ceiling for generation. `manifest.json` embeds the complete v2 persona prompts and configuration. Both constructed observers are in Hanoi in 1909; outputs are English. One successful response is retained for each image/persona. The prompt explicitly ignores all writing and numbers, while writing remains visible in the input pixels. Source filenames, captions and human labels are absent from generation requests. No October pilot output is reused.

1. Generate 5,558 interpretations (2 per image), with visible description, interpretation, visual evidence and uncertainties.
2. Compare 2,878 original caption pairs and produce independent English glosses for each source. The same request sees both originals and is instructed to translate each at its own specificity. The human discrepancy flag and sheet translations are withheld.
3. Assess every full output against each original source separately: 2 personas x 2 sources x 2,878 records = 11,512 text-only reviews. Persona labels, the other caption and human flags are withheld. Support, partial support, contradiction, not-addressed and uncertain categories are retained separately; absent caption details are not automatically image errors.
4. Compare 2,779 persona pairs with anonymous A/B ordering, reversed on alternating image indices. Code leading subject separately from nonexclusive cultural-framing themes. Mapping back to each persona is saved in metadata.
5. Compute 5,558 candidate CLIPScores and 11,512 per-source RefCLIPScores using the saved visible descriptions and independently generated English glosses. CLIP uses the same image pixels; it scores visual/text similarity. See `clip/manifest.json` for encoder revision, preprocessing and device, and `clip/environment.txt` for dependencies.

All model-assisted judgments use gpt-6-luna and strict structured output. Evidence quotes are validated as source substrings. Invalid responses receive full-JSON retries with feedback; exact source substrings may be suggested to resolve punctuation/spelling mismatches. All attempts remain saved, including invalid outputs, error messages and retry feedback. The successful final record links to its successful attempt. The code never silently edits a model answer to pass a quote check. For audit, `summary.json` separates successful results and all attempted requests.

CLIPScore = 2.5 * max(image-text cosine, 0), without softmax. RefCLIPScore is its harmonic mean with candidate-reference text cosine. Encoder: `openai/clip-vit-base-patch32`, revision `3d74acf9a28c67741b2f4f2ea7635f0aaf6f0268`; prefix `A photo depicts `; 77-token limit. Six of 5,558 candidate descriptions and 20 of 11,512 reference-score instances truncate. Feature batches and full token-length flags are retained. Scoring ran on CPU.

## Result and provenance layout

- `manifest.json`: frozen corpus, prompts, all original annotation fields and generation configuration.
- `generation/`, `caption_pairs/`, `evaluation/`, `persona_comparisons/`: `stage_manifest.json`, `records/` and `attempts/` (actual manifest filenames are visible within each folder).
- `image_records/`, `images/`: source and exact model-input PNGs.
- `clip/`: score JSONL files, translations/text inventory, feature vectors and versioned configuration.
- `summary.json`: counts, theme frequencies, source relation tables, human/model cross-tabulation, CLIP means, saved attempts and API usage.
- `logs/`: stage logs; `preflight/`: image/model availability probes.
- `code_snapshot/`: final scripts, prompts and SHA-256 hashes, without credentials.
- `qa/`: CSV/source checks, browser tests and rendered PDF pages.

## Resume or rebuild

Run commands from the repository root. Successful API records are skipped on resume; incomplete records are retried. The runner takes the already-authorized key from the local ignored `secrets.py`, never from saved output. API calls require network access. Do not copy the credential file into this run or a share bundle.

```bash
python3 prepare_full_run.py
python3 download_full_images.py
python3 -u run_full_persona.py --stage generation --workers 96
python3 -u run_full_persona.py --stage caption_pairs --workers 64
# After generation and caption pairs finish:
python3 -u run_full_persona.py --stage evaluation --workers 128
python3 -u run_full_persona.py --stage persona_comparisons --workers 96
# The pinned CLIP environment and model cache are already installed locally:
.venv/persona_clip/bin/python -I -u score_full_clip.py
python3 export_full_persona.py
# Use bundled Node with @oai/artifact-tool available through a node_modules symlink:
node build_full_csv.mjs outputs/persona_full_20261106
# Use bundled Python with reportlab and the documented local fonts:
python3 build_full_persona_report.py
python3 verify_full_persona.py
python3 -m unittest discover -s tests -v
```

Use Python isolated mode (`-I`) for PyTorch/Transformers. The repository's credential filename `secrets.py` otherwise shadows Python's standard-library `secrets` during dependency imports. The API runner loads its key explicitly and safely; ML scoring needs no key. The scoring cache is resumable for the frozen manifest/configuration.

## Recorded API usage

All returned usage, including unsuccessful attempts with a response: 18,439,338 input tokens; 8,945,628 output tokens; 27,384,966 total tokens. Per-stage token counts, cached input tokens, reasoning tokens and request timestamps are in `summary.json`. Requests without a returned usage record remain recorded as attempts.

Git tracks the analysis code, original API records/attempts, source metadata, reports, CSVs and offline HTML cases. The ZIP, large joined JSONL, CSV authoring intermediates, downloaded PNGs and CLIP feature caches remain local and are reproducible from the tracked source records.
