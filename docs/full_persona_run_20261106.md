# Completed full-corpus persona run

The full ignore-image-text experiment completed on 6 November 2026 using the same `gpt-6-luna` API model. The frozen 2,878 paired annotation records correspond to 2,779 unique images. Every source-linked PNG was downloaded and both persona interpretations were generated afresh: 5,558 successful outputs, 2,878 original-caption comparisons, 2,779 persona comparisons and 11,512 separate original-source evaluations. All final records succeeded. CLIPScore and source-specific RefCLIPScore are complete.

Results and provenance are in [`outputs/persona_full_20261106/`](../outputs/persona_full_20261106/README.md). The three-page English brief and offline viewer are in its `exports/` folder. All prompts, request attempts, raw responses, original annotations, source hashes and score vectors are retained. The October pilot and November 5 audit remain historical records of their respective conditions.

Core identification is similar for 2,043 images (73.5%), overlapping for 693 (24.9%), and different for 43 (1.5%). The Vietnamese persona more often discusses household use (87.2% vs 75.9%), markets/work (44.6% vs 36.1%) and community relationships (23.5% vs 17.7%); the French persona more often adopts a documentary/administrative framing (74.5% vs 13.9%). These are nonexclusive model-coded themes over 2,779 outputs per persona.

Against the original French captions, the French and Vietnamese personas have 330/2,878 (11.5%) and 355/2,878 (12.3%) contradiction flags. Against Han-Nom transcriptions, the corresponding counts are 332 (11.5%) and 341 (11.8%). Partial support is the most frequent relation in every group. Mean image CLIPScore is 0.757 versus 0.752. Cultural framing shifts more clearly than reference agreement.

The original human discrepancy flag remains separate: 553 Y, 2,319 N and six unknowns. The source-pair model labels 488 conflicting, 2,045 different in specificity/focus, 161 compatible and 184 uncertain. Only 110 strict model-conflict flags coincide with human Y, while 376 fall in human N. The exports retain the cross-tabulation, original source strings and explanations for review.

`French Text` and `Char Text` are the compared originals; French-derived `Viet Translation` is preserved as metadata. The prompt ignores image writing while the image pixels retain it. Full-filename keys avoid collisions between the 2,779 source images' 2,692 distinct numeric prefixes. Repeated caption rows remain separate throughout evaluation.
