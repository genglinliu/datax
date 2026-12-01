import csv
import io
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from datax.common import CONFIG, ROOT, SOURCE, read_json, verify_source
from datax.prepare import select_images
from datax.protocol import judge_payload, validate_review
from datax import run


class FakeResponse(io.BytesIO):
    def __init__(self, result):
        raw = {
            "status": "completed",
            "model": "gpt-6-luna",
            "usage": {},
            "output": [
                {
                    "type": "message",
                    "content": [{"type": "output_text", "text": json.dumps(result)}],
                }
            ],
        }
        super().__init__(json.dumps(raw).encode())
        self.headers = {"x-request-id": "test-request"}


class PipelineTests(unittest.TestCase):
    def test_frozen_corpus_and_all_annotation_rows(self):
        verify_source()
        images = select_images(SOURCE)
        self.assertEqual(len(images), 2779)
        self.assertEqual(sum(len(i["annotations"]) for i in images), 2878)
        self.assertEqual(len({i["source_number"] for i in images}), 2692)
        self.assertTrue(all(not Path(i["path"]).is_absolute() for i in images))

    def test_full_filename_join_preserves_duplicates_and_missing_nom(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "source.csv"
            fields = ["French Text", "Char Text", "Viet Translation", "Link to Image"]
            rows = [
                dict(zip(fields, ["F", "N", "T", "https://example.org/7_One.png"])),
                dict(zip(fields, ["F2", "N2", "T", "https://example.org/7_One.png"])),
                dict(zip(fields, ["F3", "N3", "T", "https://example.org/7_Two.png"])),
                dict(
                    zip(
                        fields,
                        [
                            "F4",
                            " NA ",
                            "Tempting substitute",
                            "https://example.org/8_Three.png",
                        ],
                    )
                ),
            ]
            with source.open("w", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=fields)
                writer.writeheader()
                writer.writerows(rows)
            images = select_images(source)
            self.assertEqual(len(images), 2)
            self.assertEqual(len({i["image_key"] for i in images}), 2)
            self.assertEqual([len(i["annotations"]) for i in images], [2, 1])

    def test_reference_payload_has_only_one_original(self):
        job = {
            "reference_role": "han_nom_transcription",
            "reference_field": "Char Text",
            "reference_text": "Original Nom",
            "candidate": {"interpretation": "A boat"},
            "persona_id": "hidden",
            "manual_label": "Y",
        }
        payload = judge_payload(job)
        self.assertEqual(
            set(payload), {"original_caption_source", "original_caption", "candidate"}
        )
        with self.assertRaises(ValueError):
            judge_payload({**job, "reference_field": "Viet Translation"})

    def test_contradiction_requires_verbatim_quotes(self):
        job = {
            "reference_text": "ritual object",
            "candidate": {"interpretation": "a working boat"},
        }
        valid = {
            "reference_relation": "contradicted",
            "candidate_quote": "working boat",
            "reference_quote": "ritual object",
        }
        validate_review(valid, job)
        for changed in [{"candidate_quote": "invented"}, {"reference_quote": ""}]:
            with self.assertRaises(ValueError):
                validate_review({**valid, **changed}, job)

    def test_retry_retains_both_answers_and_resume_makes_no_request(self):
        job = {
            "reference_text": "ritual object",
            "candidate": {"interpretation": "a working boat"},
        }
        valid = {
            "reference_relation": "contradicted",
            "candidate_quote": "working boat",
            "reference_quote": "ritual object",
        }
        invalid = {**valid, "reference_quote": "altered quote"}
        manifest = {"config": CONFIG}
        body = run.base_body(manifest, "test instructions", {}, run.EVAL_SCHEMA, "test")
        run.FATAL.clear()
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(run, "RUN", Path(tmp)),
            patch.object(
                run.urllib.request,
                "urlopen",
                side_effect=[FakeResponse(invalid), FakeResponse(valid)],
            ) as fetch,
            patch.object(run.time, "sleep"),
        ):
            result = run.request_record(
                "evaluation",
                "test",
                body,
                job,
                "test-only-key",
                lambda r: validate_review(r, job),
            )
            self.assertTrue(result["success"])
            self.assertEqual(fetch.call_count, 2)
            attempts = sorted((Path(tmp) / "evaluation/attempts/test").glob("*.json"))
            self.assertEqual(len(attempts), 2)
            self.assertEqual(read_json(attempts[0])["invalid_result"], invalid)
            self.assertNotIn("test-only-key", "".join(p.read_text() for p in attempts))
            fetch.reset_mock()
            self.assertTrue(
                run.request_record(
                    "evaluation",
                    "test",
                    body,
                    job,
                    "test-only-key",
                    lambda r: validate_review(r, job),
                )["success"]
            )
            fetch.assert_not_called()

    def test_pair_judge_is_blind_and_order_reverses(self):
        candidates = {
            "french_colonial": {"interpretation": "alpha object"},
            "vietnamese_local": {"interpretation": "beta object"},
        }
        with (
            patch.object(
                run, "load_generation", side_effect=lambda item, who: candidates[who]
            ),
            patch.object(
                run, "request_record", return_value={"success": True}
            ) as request,
        ):
            for index, expected in [(1, "vietnamese_local"), (2, "french_colonial")]:
                run.pair_task(
                    {"config": CONFIG},
                    {"index": index, "image_key": "test"},
                    "test-key",
                )
                args = request.call_args.args
                payload = json.loads(args[2]["input"][1]["content"])
                self.assertEqual(set(payload), {"A", "B"})
                self.assertEqual(payload["A"], candidates[expected])
                self.assertNotIn("persona_id", args[2]["input"][1]["content"])
                self.assertEqual(args[3]["A_persona"], expected)

    def test_original_prompts_and_schemas_are_frozen(self):
        from datax.protocol import GENERATION_SCHEMA, EVAL_PROMPT, EVAL_SCHEMA

        values = {
            "personas": read_json(ROOT / "datax/personas.json"),
            "generation_schema": GENERATION_SCHEMA,
            "evaluation_prompt": EVAL_PROMPT,
            "evaluation_schema": EVAL_SCHEMA,
            "caption_pair_prompt": run.CAPTION_PROMPT,
            "caption_pair_schema": run.CAPTION_SCHEMA,
            "persona_comparison_prompt": run.PAIR_PROMPT,
            "persona_comparison_schema": run.PAIR_SCHEMA,
        }
        hashes = {
            k: hashlib.sha256(
                json.dumps(v, ensure_ascii=False, sort_keys=True).encode()
            ).hexdigest()
            for k, v in values.items()
        }
        self.assertEqual(
            hashes,
            read_json(ROOT / "results/reproduction_check.json")["protocol_sha256"],
        )

    def test_reference_summary_denominators(self):
        summary = read_json(ROOT / "results/reference_summary.json")
        self.assertEqual(sum(summary["persona_relation"].values()), 2779)
        for counts in summary["source_evaluation_counts"].values():
            self.assertEqual(sum(counts.values()), 2878)

    def test_report_uses_current_counts(self):
        from datax.report import pair_table

        summary = {
            "persona_relation": {
                "similar_core_identification": 100,
                "overlapping_interpretation": 200,
                "different_leading_identification": 2479,
            }
        }
        rows = pair_table(summary)
        self.assertEqual(rows[1][1], "100")
        self.assertEqual(rows[1][2], "3.6%")


if __name__ == "__main__":
    unittest.main()
