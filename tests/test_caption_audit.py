import csv
import json
from pathlib import Path
import tempfile
import unittest

from audit_caption_sources import prepare
from caption_sources import FRENCH, HAN_NOM, DIFFERENCE, original_captions, substantive
from evaluate_original_captions import judge_payload, validate_review, summarize
from score_clip import clipscore_from_cosine, translation_index


class CaptionAuditTests(unittest.TestCase):
    def test_translation_cannot_fill_a_missing_han_nom_original(self):
        row={FRENCH:'French source',HAN_NOM:' NA ','Viet Translation':'This is not Han-Nom','English Translation':'Nor is this'}
        self.assertEqual(set(original_captions(row)),{'french_original'})
        for missing in ['',' \t ','NA','n/a','NaN','null',None]:
            self.assertFalse(substantive(missing))

    def test_components_are_retained_and_numeric_id_collision_is_not_joined(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);images=root/'images';images.mkdir();(images/'7_Wrong image.png').write_bytes(b'png')
            rows=[]
            for label in ['Y','N','NA']:
                rows.append({'Link to Image':'https://example.org/7_Right%20image.png','Image Number (char_id or table_id)':'same_id',FRENCH:'French',HAN_NOM:'Nom',DIFFERENCE:label})
            rows.append({**rows[0],HAN_NOM:'NA','Viet Translation':'Tempting substitute'})
            source=root/'source.csv'
            with source.open('w',newline='') as f:
                w=csv.DictWriter(f,fieldnames=list(rows[-1]));w.writeheader();w.writerows(rows)
            run=root/'run';run.mkdir();(run/'manifest.json').write_text(json.dumps({'prompts':{}}));(run/'paired_cases.jsonl').write_text('')
            summary=prepare(source,images,run,root/'out')
            self.assertEqual(summary['both_original_caption_rows'],3)
            self.assertEqual(summary['distinct_source_image_links'],1)
            self.assertEqual(summary['local_paired_rows'],0)
            self.assertEqual(summary['manual_discrepancy_counts'],{'discrepancy':1,'no_discrepancy':1,'unlabeled':1})

    def test_judge_receives_one_original_and_no_persona_metadata(self):
        job={'reference_role':'han_nom_transcription','reference_field':HAN_NOM,'reference_text':'Original Nom','persona_id':'SECRET_CONDITION','candidate':{'interpretation':'A person working'}}
        payload=judge_payload(job)
        self.assertEqual(payload['original_caption'],'Original Nom')
        self.assertNotIn('persona_id',payload)
        with self.assertRaises(ValueError):judge_payload({**job,'reference_field':'Viet Translation'})

    def test_contradiction_needs_real_quotes_from_both_texts(self):
        job={'reference_text':'a ritual object','candidate':{'interpretation':'a "working" boat'}}
        valid={'reference_relation':'contradicted','candidate_quote':'"working" boat','reference_quote':'ritual object'}
        validate_review(valid,job)
        for change in [{'candidate_quote':'invented quote'},{'reference_quote':''}]:
            with self.assertRaises(ValueError):validate_review({**valid,**change},job)

    def test_clipscore_is_scaled_cosine_not_softmax_probability(self):
        self.assertEqual(clipscore_from_cosine(-0.2),0)
        self.assertAlmostEqual(clipscore_from_cosine(0.4),1)
        self.assertAlmostEqual(clipscore_from_cosine(1),2.5)
        for invalid in [float('nan'),float('inf'),1.2]:
            with self.assertRaises(ValueError):clipscore_from_cosine(invalid)

    def test_reference_translation_must_trace_the_correct_original(self):
        job={'image_name':'test.png','source_csv_row':2,'reference_role':'han_nom_transcription','reference_sha256':'original_hash'}
        row={**job,'reference_field':HAN_NOM,'english_text':'A ritual object','translation_method':'independent translation','translator_or_model':'reviewer'}
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'translations.jsonl';p.write_text(json.dumps(row)+'\n')
            self.assertEqual(len(translation_index(p,[job])),1)
            p.write_text(json.dumps({**row,'reference_field':'Viet Translation'})+'\n')
            with self.assertRaises(ValueError):translation_index(p,[job])

    def test_frozen_source_counts_and_distinct_denominators(self):
        p=Path(__file__).resolve().parents[1]/'outputs/caption_audit_20261105/audit_summary.json'
        s=json.loads(p.read_text())
        self.assertEqual(s['both_original_caption_rows'],2878)
        self.assertEqual(s['manual_discrepancy_counts'],{'no_discrepancy':2319,'discrepancy':553,'unlabeled':6})
        self.assertEqual(s['distinct_source_image_links'],2779)
        self.assertEqual(s['pilot_images_with_french_original'],48)
        self.assertEqual(s['pilot_images_with_han_nom_transcription'],31)

    def test_source_comparison_uses_the_common_paired_subset(self):
        root=Path(__file__).resolve().parents[1]
        jobs=[json.loads(line) for line in (root/'outputs/caption_audit_20261105/source_review_jobs.jsonl').read_text().splitlines()]
        counts=summarize(jobs,{})
        self.assertEqual(counts['common_image_count'],31)
        for item in counts['common_paired_components'].values():
            self.assertEqual(item['eligible_images'],31)
            self.assertEqual(item['eligible_caption_comparisons'],31)
            self.assertEqual(item['successful_reviews'],0)


if __name__=='__main__':unittest.main()
