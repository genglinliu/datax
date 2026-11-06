#!/usr/bin/env python3
"""CLIPScore for English model descriptions, with optional separately translated original references."""

import argparse
from collections import Counter
import hashlib
from importlib.metadata import version
import json
import math
from pathlib import Path

from caption_sources import SOURCE_FIELDS, substantive
from persona_pilot import write_json

ROOT = Path(__file__).resolve().parent


def clipscore_from_cosine(cosine):
    if not math.isfinite(cosine) or not -1.0001 <= cosine <= 1.0001:
        raise ValueError("Expected a finite normalized image-text cosine")
    return 2.5 * max(cosine, 0.0)


def translation_index(path, jobs):
    if not path:return {}
    expected = {(j["image_name"], j["source_csv_row"], j["reference_role"]): j for j in jobs}
    result = {}
    for row in map(json.loads, path.read_text().splitlines()):
        key = (row["image_name"], row["source_csv_row"], row["reference_role"])
        if key not in expected:raise ValueError("Translation does not match a scored original reference")
        source = expected[key]
        if row.get("reference_field") != SOURCE_FIELDS[row["reference_role"]] or row.get("reference_sha256") != source["reference_sha256"]:
            raise ValueError("Translation provenance does not match the original source")
        if not all(substantive(row.get(k)) for k in ["english_text", "translation_method", "translator_or_model"]):
            raise ValueError("Every supplied translation needs English text and translation provenance")
        if key in result:raise ValueError("Duplicate translation key")
        result[key] = row
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--jobs",type=Path,default=ROOT/'outputs/caption_audit_20261105/source_review_jobs.jsonl')
    p.add_argument("--image-dir",type=Path,default=ROOT/'Compiled_Images')
    p.add_argument("--translations",type=Path,help="English translations independently traced to French Text or Char Text; never use Viet Translation as Han-Nom")
    p.add_argument("--candidate-field",choices=['visible_description','interpretation'],default='visible_description')
    p.add_argument("--output-dir",type=Path,default=ROOT/'outputs/caption_audit_20261105/clip_scores')
    p.add_argument("--revision",default='main',help="Hugging Face revision; resolved model commit is saved")
    p.add_argument("--device",default='cpu')
    p.add_argument("--run",action='store_true',help="Load model weights and compute scores; otherwise validate inputs without model downloads")
    args=p.parse_args()
    jobs=[json.loads(s) for s in args.jobs.read_text().splitlines()]
    translations=translation_index(args.translations,jobs)
    candidates={}
    for job in jobs:
        name=job['image_name']
        if Path(name).name != name:raise ValueError("Image filename contains a directory")
        image=args.image_dir/name
        if not image.is_file():raise ValueError(f"Missing image: {name}")
        key=(name,job['persona_id'])
        c=candidates.setdefault(key,{'image_name':name,'persona_id':job['persona_id'],'text':job['candidate'][args.candidate_field], 'generation_condition':job['generation_condition'],'references':{}})
        if c['text'] != job['candidate'][args.candidate_field]:raise ValueError("Inconsistent candidate across source review jobs")
        tkey=(name,job['source_csv_row'],job['reference_role'])
        if tkey in translations:
            c['references'][tkey]=translations[tkey]
    plan={'status':'dry_run_no_model_loaded','candidate_images':len({k[0] for k in candidates}),'image_persona_candidates':len(candidates),'candidate_field':args.candidate_field,'eligible_original_reference_records':len({(j['image_name'],j['source_csv_row'],j['reference_role']) for j in jobs}),'approved_english_reference_records':len(translations),'reference_metrics':'Separate French and Han-Nom; unavailable without source-traced English translations','scale':'2.5 * max(image_text_cosine, 0), range 0 to 2.5; not a probability or percent accuracy','image_pixels':'Original pixels, including visible writing; an LLM ignore-text instruction does not affect CLIP','scope':'Only reference-eligible review jobs supplied; two unmatched pilot images are excluded'}
    if not args.run:
        print(json.dumps(plan,indent=2));return
    try:
        import torch
        from PIL import Image
        from transformers import CLIPModel, CLIPProcessor
    except ImportError as exc:
        p.error(f"CLIP dependencies unavailable ({exc.name}); install requirements-clip.txt in a research environment. No scores computed.")
    model_id='openai/clip-vit-base-patch32'
    model=CLIPModel.from_pretrained(model_id,revision=args.revision).to(args.device).eval()
    processor=CLIPProcessor.from_pretrained(model_id,revision=args.revision)
    config={**plan,'status':'scored','model_id':model_id,'requested_revision':args.revision,'resolved_commit':getattr(model.config,'_commit_hash',None),'prefix':'A photo depicts ','max_tokens':77,'device':args.device,'torch_version':version('torch'),'transformers_version':version('transformers'),'jobs_sha256':hashlib.sha256(args.jobs.read_bytes()).hexdigest(),'translations_sha256':hashlib.sha256(args.translations.read_bytes()).hexdigest() if args.translations else None}
    manifest=args.output_dir/'manifest.json'
    if manifest.exists() and json.loads(manifest.read_text()) != config:p.error('Changed metric configuration; choose a new output directory')
    write_json(manifest,config)
    rows=[]
    for c in candidates.values():
        refs=list(c['references'].values());texts=[c['text']]+[x['english_text'] for x in refs]
        prefixed=[config['prefix']+t for t in texts]
        token_lengths=[len(x) for x in processor.tokenizer(prefixed,add_special_tokens=True,truncation=False)['input_ids']]
        with Image.open(args.image_dir/c['image_name']) as im:
            inputs=processor(text=prefixed,images=[im.convert('RGB')],return_tensors='pt',padding=True,truncation=True,max_length=77).to(args.device)
        with torch.inference_mode():
            output=model(**inputs)
            image=output.image_embeds[0].float();text=output.text_embeds.float()
            image=image/image.norm();text=text/text.norm(dim=-1,keepdim=True)
            cosine=float(image.dot(text[0]).cpu())
            ref_cosines=[float(text[0].dot(t).cpu()) for t in text[1:]]
        row={k:c[k] for k in ['image_name','persona_id','generation_condition']}
        row.update(candidate_field=args.candidate_field,candidate_token_length=token_lengths[0],candidate_truncated=token_lengths[0]>77,image_sha256=hashlib.sha256((args.image_dir/c['image_name']).read_bytes()).hexdigest(),candidate_sha256=hashlib.sha256(c['text'].encode()).hexdigest(),image_text_cosine=cosine,CLIPScore=clipscore_from_cosine(cosine),reference_metrics={})
        for role in SOURCE_FIELDS:
            relevant=[(ref,sim,length) for ref,sim,length in zip(refs,ref_cosines,token_lengths[1:]) if ref['reference_role']==role]
            entry={'status':'unavailable_no_source_traced_english_translation'}
            if relevant:
                maximum=max(sim for _,sim,_ in relevant)
                entry={'status':'computed_from_english_translation_of_this_original_source','max_candidate_reference_text_cosine':maximum,'reference_count':len(relevant),'source_csv_rows':[ref['source_csv_row'] for ref,_,_ in relevant],'any_reference_truncated':any(length>77 for _,_,length in relevant)}
                if maximum>=0:
                    score=row['CLIPScore'];entry['RefCLIPScore']=2*score*maximum/(score+maximum) if score+maximum else 0.0
                else:entry['RefCLIPScore_status']='not_computed_negative_reference_similarity'
            row['reference_metrics'][role]=entry
        rows.append(row)
        print(c['image_name'],c['persona_id'],f"CLIPScore={row['CLIPScore']:.4f}",flush=True)
    args.output_dir.mkdir(parents=True,exist_ok=True)
    (args.output_dir/'scores.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows))
    summary={'scored_candidates':len(rows),'truncated_candidates':sum(r['candidate_truncated'] for r in rows),'per_persona':{persona:{'count':sum(r['persona_id']==persona for r in rows),'mean_CLIPScore':sum(r['CLIPScore'] for r in rows if r['persona_id']==persona)/sum(r['persona_id']==persona for r in rows)} for persona in sorted({r['persona_id'] for r in rows})},'not_a_ground_truth_discrepancy_flag':True}
    write_json(args.output_dir/'summary.json',summary)


if __name__=='__main__':main()
