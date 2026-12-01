# Data X: historical image interpretation with two personas

This repository reproduces the **6 November 2026 full-corpus experiment**: two historically situated GPT-6 Luna observers interpret the same Vietnamese drawings, followed by separate comparisons with the original French and Han-Nom captions.

The frozen subset contains **2,779 images and 2,878 paired caption records**. Each image receives one French colonial interpretation and one Vietnamese local interpretation, both situated in Hanoi in 1909 and written in English.

## Read the completed findings

- [Three-page findings report](results/Full_Persona_Findings.pdf)
- [Exact numerical summary of the reference run](results/reference_summary.json)
- [Complete image viewer, CSVs and review ZIP on Google Drive](https://drive.google.com/drive/folders/1woCXG07WbDq2kC6ZGifsODsQelq6QRBu)

In the reference run, 73.5% of images received similar core identifications. Cultural framing differed more clearly: the Vietnamese persona discussed household use, work and community relationships more often. Original-caption contradiction rates were close, and mean image CLIPScore was 0.757 versus 0.752 for the French and Vietnamese personas.

## Setup and run

Use **Python 3.12 on macOS or Linux**. From the repository root:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-clip.txt

export OPENAI_API_KEY="your-api-key"

# Check the frozen subset and planned request counts. No network or API calls.
python -m datax reproduce --dry-run

# Download images, run all model stages, score, export, report, verify and package.
python -m datax reproduce --workers 24
```

The full pipeline uses the Responses API and requests `gpt-6-luna` with low reasoning effort. It requires **22,727 successful API responses**, plus any retries. The original run recorded 27,384,966 total input/output tokens across all returned attempts. Model outputs may vary on a fresh run; the checked-in summary preserves the original numerical results.

Successful jobs are skipped when the command is repeated. Every attempt and successful response stays in the run folder. Set `OPENAI_API_KEY` in the environment; credentials are not stored in source files or exports.

For preparing data, exporting saved responses, or building the PDF without local CLIP computation, install only `requirements.txt`.

## Run individual stages

| Command | Produces |
| --- | --- |
| `python -m datax prepare` | Portable manifest of 2,779 images and all 2,878 original-caption records |
| `python -m datax download` | Source-linked PNGs, hashes and download provenance |
| `python -m datax run --stage generation --workers 24` | 5,558 persona interpretations |
| `python -m datax run --stage caption_pairs --workers 24` | 2,878 original-source comparisons and independent English glosses |
| `python -m datax run --stage evaluation --workers 24` | 11,512 separate output-versus-original evaluations |
| `python -m datax run --stage persona_comparisons --workers 24` | 2,779 anonymous A/B comparisons with cultural-framing codes |
| `python -m datax clip` | 5,558 CLIPScores and 11,512 source-specific RefCLIPScores |
| `python -m datax export` | Joined CSVs, aggregate summary, searchable offline viewer and standalone image pages |
| `python -m datax report` | Three-page PDF computed from the current run's results |
| `python -m datax verify` | Source, image, output, evidence-quote, CSV and PDF checks |
| `python -m datax package` | Portable review ZIP containing the PDF, viewer, CSVs and annotations |

All commands default to `runs/full/`. Use `--run-dir PATH` with any command to select another run folder, or set `DATAX_RUN_DIR`. For example:

```bash
python -m datax prepare --run-dir runs/another-run
python -m datax run --run-dir runs/another-run --stage generation --workers 8
```

API stages also accept `--limit N` to process only the first N jobs. The corpus manifest remains the complete frozen subset. Complete all stages before producing the full report.

## Rebuild from saved results

With a complete saved research-run folder, export and report generation use existing responses and scores:

```bash
python -m datax export --run-dir /path/to/saved-run
python -m datax report --run-dir /path/to/saved-run
python -m datax verify --run-dir /path/to/saved-run --compare-reference
python -m datax package --run-dir /path/to/saved-run
```

`--compare-reference` checks counts and labels exactly and aggregate metric means with an absolute tolerance of `1e-5` against `results/reference_summary.json`. It is intended for reanalysis of the original saved responses. A saved research run contains `manifest.json`, `images/`, `image_records/`, the four model-stage folders with `records/` and `attempts/`, and the score JSONL/summary files under `clip/`. Image paths are resolved in the selected run folder, so it can be moved between computers.

The Drive ZIP is the reader-facing review package. Download it, extract the complete folder and open `index.html`. Each image page embeds its PNG, both outputs, original captions and source judgments. Rebuilding numerical exports uses the saved research-run folder or a fresh API run.

## Data and evaluation protocol

`data/annotations.csv` is the frozen 4,454-row, 22-field annotation-sheet export retrieved on 12 October 2026.

Eligibility requires substantive values in **French Text** and **Char Text**, excluding blank/NA placeholders. `Char Text` contains the Han-Nom caption in Quoc ngu transcription. `Viet Translation` and `English Translation` accompany the French caption and stay as metadata. The paired subset retains 553 human Y flags, 2,319 N flags and six unknowns.

Join by the full filename in **Link to Image**. There are 2,779 unique images but only 2,692 unique numeric filename prefixes. Every linked annotation row stays separate; this is why the caption-record and image denominators differ.

- Both generation prompts use the same image, historical setting, language and four output fields. They explicitly ignore image captions, inscriptions and numbers; writing remains visible in the pixels. Filenames, reference captions and human flags are withheld.
- Original-source comparisons use French Text and Char Text and preserve each source's detail in separate English glosses. Human discrepancy flags are withheld from the source-pair judge.
- Each full response is evaluated against one original at a time. The judge receives neither a persona label nor the other caption. Quotes are checked as exact substrings. Invalid responses receive full-JSON retries with feedback; the original attempts are retained.
- Persona comparisons use anonymous A/B ordering, reversed on alternating image indices. Leading identification and nonexclusive cultural-framing themes are coded separately.
- CLIP uses `openai/clip-vit-base-patch32`, pinned to revision `3d74acf9a28c67741b2f4f2ea7635f0aaf6f0268`. CLIPScore is `2.5 * max(image-text cosine, 0)` on `visible_description`. RefCLIPScore adds similarity to one original caption's English gloss via harmonic mean. Prefix: `A photo depicts `; token limit: 77. Truncation flags are saved. These are similarity metrics; source judgments address specific cultural details.

CLIP weights download automatically on the first metric run. CPU is the default, matching the original run; `DATAX_CLIP_DEVICE` optionally selects `mps` or `cuda`. Set `DATAX_MODEL_CACHE` to select a model-cache directory. Image/text feature caches are bound to hashes of their input inventories.

The cleanup validation reproduced every categorical count and all 5,558 image CLIPScores exactly. Recomputing one Han-Nom reference-gloss embedding differed from its original cached vector: two RefCLIPScores changed by at most 0.003304, and aggregate means by at most 0.000001148. The reported three-decimal means remain the same. [Validation details](results/reproduction_check.json) retain this comparison; the checked-in reference summary is unchanged.

Sources: [project annotation spreadsheet](https://docs.google.com/spreadsheets/d/16yMkE7Mq18QrLiFVpHl8XWvVdxIKrZy8/edit?gid=1528831609), its sheet-linked [Brown V-Rosetta PNG collection](https://cs.brown.edu/research/vis/tgurth/vrosetta/Compiled_Images_Lower_Res/), and the [CLIPScore authors' implementation](https://github.com/jmhessel/clipscore).

## Repository layout

```text
datax/                 One Python pipeline: prepare, download, run, clip, export,
                       report, verify and package; frozen persona prompt JSON
data/annotations.csv   Frozen original annotations
assets/fonts/          Openly licensed Noto Sans fonts and license for the PDF
results/               Original full-run summary and final three-page report
tests/                 Offline tests of subset selection, source separation,
                       evidence validation, retries, resume and report values
requirements*.txt      Core and optional CLIP dependencies
```

Generated runs, downloaded images, model weights and local archives are ignored by Git. The pipeline uses standard Python CSV export and bundled fonts, with no Node runtime, private artifact library or machine-specific paths.

```bash
python -m unittest discover -s tests -v
```
