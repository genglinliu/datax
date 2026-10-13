# Manual annotation sources

Retrieved on October 12, 2026 (America/Los_Angeles).

- Source spreadsheet: https://docs.google.com/spreadsheets/d/16yMkE7Mq18QrLiFVpHl8XWvVdxIKrZy8/edit?gid=1528831609
- Raw CSV export: `manual_sheet.csv`, 4,454 rows and 22 fields. Source export URL: https://docs.google.com/spreadsheets/d/16yMkE7Mq18QrLiFVpHl8XWvVdxIKrZy8/export?format=csv&gid=1528831609
- Raw XLSX export: `manual_workbook.xlsx`. One worksheet, `Sheet1`; no separate codebook worksheet found. Source export URL: https://docs.google.com/spreadsheets/d/16yMkE7Mq18QrLiFVpHl8XWvVdxIKrZy8/export?format=xlsx
- Published methodology and annotator context: Cindy Anh Nguyen, [Critical Readings of a French Colonial Vietnamese Text](https://iopn.library.illinois.edu/pressbooks/dhbh/chapter/nguyen/), sections on material/data structures and content coding.
- Public project: [Vietnamese Visual Texts on OSF](https://osf.io/zpr8c/), linked from [Cindy Nguyen's Social Worlds page](https://cindyanguyen.com/social-worlds/). The root file listing inspected here contains four English-caption minimum-spanning-tree PDFs. It did not expose a separate annotation codebook or a complete expert interpretation benchmark.
- Local Digital CD: `/Users/genglinliu/Downloads/Henri Oger Technique du peuple Annamite - Digital CD File`. The original project notes link https://drive.google.com/file/d/1hjGGB3unNmDaAvgfebxtGQK_0Y8dfjEj/view . Its HTML and JavaScript contain source-caption region coordinates, French captions and their Vietnamese/English translations, and Han-Nom transcriptions. Text/caption rectangles are not automatically diagnostic object annotations.

`image_references.jsonl` is derived by `map_reference_annotations.py`. Each record preserves its source CSV row number, source image filename, and all original field strings. Multiple source components linked to the same image stay separate. No model output is used to fill missing human labels. `mapping_summary.json` contains the source CSV SHA-256, match counts, and unmatched image names.

The filename prefix of a local PNG is not necessarily the spreadsheet's **Image Number (char_id or table_id)**. The matching key is the decoded **Link to Image** filename. Numeric-ID-only joins are unsafe: for example local `3456_Ladle to scoop lacquer..png` has an unverified same-ID candidate named `3456_Papermaking.png` and was deliberately left unmatched. Two accepted filename variants differ only by colon-to-underscore replacement.

These sources support historical-caption comparison and human-coded category evaluation. They do not establish independent free-form interpretation ground truth, inter-annotator agreement, or a comprehensive verified set of craft-component bounding boxes. Confirm the codebook before assigning scores to empty or `NA` fields.
