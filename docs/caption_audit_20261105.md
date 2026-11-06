# Original caption audit and evaluation revision

**6 November update:** The full-corpus run is now complete. See [completed-run findings](full_persona_run_20261106.md) and the [run archive](../outputs/persona_full_20261106/README.md). The status below records the 5 November audit stage.

The collaborator's correction requires a source-separated evaluation and a new generation condition. The October report preserved and used Han-Nom transcriptions in qualitative case reviews, but foregrounded the French-derived English caption in its pilot HTML and collapsed the available references into one review grade. Its percentages are not separate French-caption and Han-Nom-caption accuracy estimates. The original prompts also explicitly permitted reading text in the image. Those results are not an ignore-caption benchmark.

## Correct caption fields

| Source column | Role in evaluation |
|---|---|
| French Text | Original French caption; evaluate separately |
| Char Text | Han-Nom caption in Quốc ngữ transcription; evaluate separately |
| Viet Translation | Translation accompanying the French caption; never substitute for Char Text |
| English Translation | Translation accompanying the French caption; never treat as an independent original source |

The source export's exact Han-Nom glyph strings are not in Char Text. This column is the available transcription, and should be labeled as such. Missing Char Text remains unavailable even when Viet Translation has a value.

## Reproduced counts

Using the frozen 4,454-row CSV, retain rows with substantive French Text AND Char Text, excluding blanks and literal NA/missing markers. The result is **2,878 paired component records**, with **2,779 distinct image links**. Multiple records for the same image remain distinct.

The existing manual field `1. Difference in French and Character caption` labels **553 Y**, **2,319 N**, and **6 unknown** in that subset. The observed discrepancy rate is 553/2,872 = **19.25% among labeled pairs**; 2,878 is not the discrepancy count. Y may capture unequal specificity or different focus as well as incompatible descriptions. It is not automatically a logical contradiction. N does not establish that every detail is equivalent. The six unknown rows need review rather than forced labels.

The current local collection matches **844 paired records across 824 images**. Another **2,034 paired records** do not have a verified matching local image. All captions can be audited now, but full-corpus image generation or CLIP scoring requires obtaining those images. Original-page images are not automatically interchangeable with the segmented crops.

In the existing 50-image pilot, **48 images have French originals and 31 have Han-Nom transcriptions**. Of the 31 paired pilot records, 5 have manual Y and 26 have N. The two source-specific denominators must remain visible. To compare the model's relative alignment with French versus Han-Nom, use the common 31-image subset; French-only results on all 48 can be reported separately.

## What changes in the three requested tasks

1. **Ignore caption and number text.** `prompts/historical_personas_ignore_text_v2.json` preserves the persona backgrounds, historical setting and English response schema, but prohibits reading or using captions, inscriptions, labels, seals, numbering and other writing as evidence. `persona_pilot.py` now defaults to this version and a fresh output directory. The legacy prompt is preserved. Instruction-only ignoring leaves text pixels present; it does not prove the model cannot use them. A text-masked condition would require a separate validated image set, especially where writing is part of the object.
2. **Flag French versus Han-Nom discrepancies.** `audit_caption_sources.py` exports all 2,878 eligible pairs, the 553 existing discrepancy flags, six unknowns and local/missing-image subsets. The comparison is French Text versus Char Text. All 22 original fields are retained for inspection. The source filename from Link to Image remains the matching key; numeric component IDs are not drawing filenames.
3. **Flag output discrepancies with each original caption and add CLIPScore.** Each saved output gets one review task for each available original source. Existing results produce **158 tasks: 96 French and 62 Han-Nom**. `evaluate_original_captions.py` supplies the judge with one original caption and the full candidate, without condition labels or translated substitute references. It distinguishes support, partial support, contradiction, omission and uncertainty, and validates verbatim evidence for contradiction. A claim absent from a short caption is not automatically false in the image. These are provisional automated reviews, not independent expert annotations.

`score_clip.py` implements the Hessel image-text CLIPScore scale, **2.5 × max(cosine, 0)**, on English model descriptions using `openai/clip-vit-base-patch32`. It records token truncation, input hashes, device and resolved model revision. It scores visible descriptions by default because long persona paragraphs can exceed CLIP's token budget and mix depiction with social commentary. This is a similarity measure, not a correctness probability or a cultural-awareness score.

Optional RefCLIPScore is kept separate for French and Han-Nom and requires independently source-traced English translations. `reference_translation_requests.jsonl` lists 79 needed original-source records for the pilot. Existing Viet Translation is not a Han-Nom reference. Raw French-versus-Vietnamese scores from an English CLIP encoder would conflate language coverage with caption quality. A multilingual encoder would be a separately named metric and require its own validation. CLIP still sees the original text pixels even when the LLM was prompted to ignore them.

## Status and reproducible commands

Completed: source audit and exports, revised prompt, corrected reference display, separate review and metric implementations, eight regression checks, and dry-run validation. **No new paid model generations, source-review judgments, English reference translations or CLIP scores have been produced in this revision.** CLIP dependencies/weights are not installed in the checked environment; the dry run does not load a model.

```bash
python3 audit_caption_sources.py
python3 -m unittest discover -s tests -v

# New generation condition, 50 images and 100 fresh responses. Dry-run by default here.
python3 persona_pilot.py --selection outputs/persona_report_50_20261013/selection.json --output-dir outputs/persona_report_ignore_text_20261105 --dry-run
# Remove --dry-run to generate. Existing October records must not be reused as v2.

# Rebuild reference jobs after the new run, using its manifest and records.
python3 audit_caption_sources.py --run-dir outputs/persona_report_ignore_text_20261105 --output-dir outputs/caption_audit_ignore_text_20261105
python3 evaluate_original_captions.py --jobs outputs/caption_audit_ignore_text_20261105/source_review_jobs.jsonl --output-dir outputs/caption_audit_ignore_text_20261105/reviews
# Add --run to perform source-separated reviews.

python3 score_clip.py
# To compute actual scores, install requirements-clip.txt in a research environment,
# then add --run. Source-separated RefCLIPScore also needs --translations FILE.
```

The old 70/20/10 pair-agreement counts remain descriptive of the saved text-visible outputs, subject to their original qualitative-review limits. They do not describe the new ignore-text condition. The old combined-reference and cultural-context recovery counts need source-separated re-evaluation before being interpreted as alignment with French versus Han-Nom originals. Retain both source disagreements instead of resolving them into one supposedly unbiased ground truth.

## Sources

- [Manual source spreadsheet](https://docs.google.com/spreadsheets/d/16yMkE7Mq18QrLiFVpHl8XWvVdxIKrZy8/edit?gid=1528831609). Counts above use the frozen export saved locally, not an assumed updated live count.
- [CLIPScore paper](https://arxiv.org/abs/2104.08718) and [authors' code](https://github.com/jmhessel/clipscore). Distinguish reference-free CLIPScore from reference-augmented RefCLIPScore.
- [OpenAI CLIP model card](https://huggingface.co/openai/clip-vit-base-patch32). Standard CLIP's language limitations matter for the French and Vietnamese references.
- [OpenAI image-input documentation](https://developers.openai.com/api/docs/guides/images-vision). The new condition changes the instruction, not the supplied image pixels.
