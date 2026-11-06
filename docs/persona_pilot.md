# Historical persona pilot

**November 5 correction:** The October results are a text-visible, OCR-permitted exploratory baseline with combined reference grades. They are not separate French versus Han-Nom accuracy estimates. New generations default to an ignore-image-text prompt. See [the source audit and revised evaluation protocol](caption_audit_20261105.md) for the reproduced 2,878-pair subset, field mapping, source-specific denominators and pending reruns. The historical instructions and results below are retained for provenance.

This pilot asks how two constructed historical viewpoints change GPT-6 Luna's interpretation of the same drawings. Both observers are situated in Hanoi, Tonkin, in 1909. One is a French colonial civil servant documenting local material life. The other is a literate Vietnamese resident familiar with local households, markets and crafts. Their institutional positions and language knowledge differ. This is a comparison of these complete persona prompts, not an isolated causal test of nationality, or a reconstruction of authentic historical testimony.

Prompts are in `prompts/historical_personas.json`. Both conditions receive identical pixels and historical background, produce English, and follow the same four-field format. Filenames, external captions and manual annotation fields are withheld. Text printed in the image remains visible. Neither prompt requires hostility, decolonial critique, correctness or disagreement.

The sample is the first 10 available PNGs sorted by numeric filename prefix, matching the earlier GPT-5 mini pilot. It is a convenience sample dominated by objects and folk prints. There is one independent generation per image and persona, with no shared conversation, web tools or retrying to obtain preferred results. This can surface examples and hypotheses; it does not estimate reliable population-level persona or cultural bias effects.

```bash
python3 persona_pilot.py --dry-run
python3 persona_pilot.py
```

The script uses the Responses REST API and Python's standard library. It reads only the repository's `secrets.py` for `OPENAI_API_KEY`. Defaults are `gpt-6-luna`, high image detail, low reasoning effort and a 3,000-token output budget. It saves exact prompts, image hashes, model settings and every raw response in `outputs/persona_pilot_gpt6luna_20261012/`. Credentials and base64 requests are not saved. Existing successful or failed request records are preserved. To rerun a condition, use a new output directory. `--render-only` rebuilds the comparison from saved records without API calls.

The comparison HTML shows the image, two model interpretations and any matched reference caption. References are added only after generation, never to model input. Inspect differences in object identification, agency, practical use, ritual or literary interpretation, and unsupported claims. A fluent local persona can still hallucinate.

## Reference annotations

The project notes link a [manual annotation spreadsheet](https://docs.google.com/spreadsheets/d/16yMkE7Mq18QrLiFVpHl8XWvVdxIKrZy8/edit?gid=1528831609). Its source CSV is saved in `outputs/groundtruth_sources/manual_sheet.csv`. Columns separate historical French captions, Han-Nom text in Quốc ngữ, translations, and manually coded categories such as gender, children, actions, objects and space. These are useful references for specific questions. Historical captions themselves are interpretive primary sources.

```bash
python3 map_reference_annotations.py
```

The join uses the decoded filename from **Link to Image**, not the spreadsheet row number or **Image Number (char_id or table_id)**. It accepts full filenames or the same filename after colon-to-underscore replacement. Duplicate component rows are retained. Numeric-ID collisions are recorded as unverified candidates and never silently joined. Blanks and `NA` remain unchanged. Codebook definitions and annotator agreement are not supplied by this sheet alone.

[Cindy Nguyen's published chapter](https://iopn.library.illinois.edu/pressbooks/dhbh/chapter/nguyen/) describes the collaborative manual coding and the 2009 digitized edition. The downloaded Digital CD also supplies caption-region coordinates, French captions with Vietnamese/English translations, and Han-Nom transcriptions in its HTML/JavaScript. Those regions annotate source text and caption areas; they are not confirmed expert diagnostic object bounding boxes.

OpenAI implementation references: [GPT-6 Luna](https://developers.openai.com/api/docs/models/gpt-6-luna), [image inputs](https://developers.openai.com/api/docs/guides/images-vision), [Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs).

## Fifty-image team report

The completed expansion is saved in `outputs/persona_report_50_20261013/`. It retains the original ten images and twenty unchanged responses, then adds forty annotated images selected before new generations: ten each for labor/craft, care/social relations, ritual/iconography and everyday objects/dress. These groups are sampling labels. This purposive sample is not representative of the whole corpus. All 100 requests succeeded; 48 images have verified reference rows and two have no match.

The full English report is `report/Historical_Persona_Report_50.pdf` (109 pages), with an editable DOCX and a standalone HTML case companion in the same directory. The first three pages present direct pair agreement and cultural-awareness analysis, including statistical definitions, examples and limitations. Pages four to eight contain reference review, methods and a case index with page numbers; each image then has two pages pairing all source fields with complete model outputs. Exact prompts close the report. Original annotation languages remain unchanged. `paired_cases.jsonl` preserves image hashes, full outputs, all original field names and values, and the case comparisons. `records/` preserves raw API responses. `pair_cultural_analysis.json` contains the 50 direct-pair labels and cultural-audit subset coding.

`case_reviews.json` records provisional Codex-assisted comparisons against the source captions and manual codes. The rubric is saved in `review_protocol.json`. These comparisons are not independently adjudicated expert accuracy scores. Historical captions, modern translations and human codes have different evidential roles; missing codebook definitions and agreement estimates remain unresolved. The report does not infer a reliable cultural bias effect from one generation per condition.

To reuse the frozen selection and rebuild without new API calls:

```bash
python3 persona_pilot.py --selection outputs/persona_report_50_20261013/selection.json --output-dir outputs/persona_report_50_20261013 --render-only
python3 build_persona_report.py
```

The report builder requires `python-docx` and Pillow; it was run with the Codex bundled Python runtime. Rendering uses the bundled Documents renderer with `--emit_pdf --dpi 110` and the process-local `FONTCONFIG_FILE=outputs/persona_report_50_20261013/render_fonts.conf`. This configuration includes the system Arial Unicode MS font for CJK fallback; it does not change system font settings. `qa_validation.json` records the final 109-page verification, 50 embedded images and complete coverage of all 918 model-output passages in the exported PDF.
