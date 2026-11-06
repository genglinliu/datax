#!/usr/bin/env python3
"""Verify corpus coverage, source joins, exported values, links and credential exclusion."""
import csv
import hashlib
import json
from pathlib import Path
from collections import Counter
from persona_pilot import key_from_file
from caption_sources import substantive

ROOT=Path(__file__).resolve().parent
RUN=ROOT/'outputs/persona_full_20261106'

def load(p):return json.loads(p.read_text())
def main():
    m=load(RUN/'manifest.json');s=load(RUN/'summary.json');images=m['images'];out=RUN/'exports';checks={}
    source=Path(m['source_csv_path']);assert hashlib.sha256(source.read_bytes()).hexdigest()==m['source_csv_sha256']
    with source.open(encoding='utf-8-sig',newline='') as f:source_rows=list(csv.DictReader(f))
    expected={n for n,row in enumerate(source_rows,2) if substantive(row['French Text']) and substantive(row['Char Text'])}
    observed={a['source_csv_row'] for i in images for a in i['annotations']};assert expected==observed and len(expected)==2878
    assert all(a['fields']==source_rows[a['source_csv_row']-2] for i in images for a in i['annotations'])
    assert len({i['image_key'] for i in images})==len({i['source_image_name'] for i in images})==2779
    hashes=[]
    for i in images:
        r=load(RUN/'image_records'/f"{i['image_key']}.json");h=hashlib.sha256(Path(i['path']).read_bytes()).hexdigest();assert h==r['sha256'];hashes.append(h)
    assert len(set(hashes))==2779
    checks['eligible_source_rows_preserved_exactly']=2878;checks['distinct_images_verified_by_hash']=2779
    for stage,count in [('generation',5558),('caption_pairs',2878),('evaluation',11512),('persona_comparisons',2779)]:
        rs=[load(p) for p in (RUN/stage/'records').glob('*.json')];assert len(rs)==count and all(r['success'] and r['raw_response']['status']=='completed' and r['raw_response']['model']=='gpt-6-luna' for r in rs)
        state=load(RUN/(stage+'_status.json'));assert state['success']==count and state['remaining']==state['failed']==0
        checks[stage+'_completed_records']=count
    assert len(list((out/'cases').glob('*.html')))==2779 and len(list((out/'annotations').glob('*.json')))==2878
    for name,count in [('paired_results',2878),('image_results',2779)]:
        data=load(RUN/(name+'_csv_data.json'))
        with (out/(name+'.csv')).open(encoding='utf-8-sig',newline='') as f:
            reader=csv.DictReader(f);assert reader.fieldnames==data['headers'];rows=list(reader)
        assert len(rows)==count
        for row,values in zip(rows,data['rows']):
            for h,v in zip(data['headers'],values):
                expected='true' if v is True else 'false' if v is False else str(v if v is not None else '')
                assert row[h]==expected,(name,h)
            assert (out/row['case_link']).is_file() and Path(row['local_image_path']).is_file()
            assert row['open_comparison']=='=HYPERLINK("'+row['case_link']+'","View image and results")'
            if 'original_annotation_link' in row:assert (out/row['original_annotation_link']).is_file()
        checks[name+'_csv_rows_and_cells_verified']=count
    # Full source-string and evidence checks also execute in export_full_persona.py.
    checks['source_strings_generation_hashes_and_verbatim_quotes_verified_during_export']=True
    clip=load(RUN/'clip/summary.json');assert clip['candidate_scores']==5558 and clip['source_specific_reference_scores']==11512
    checks['clip_candidate_scores']=5558;checks['source_specific_RefCLIPScores']=11512
    checks['browser']=load(RUN/'qa/browser_check.json')
    assert all(v is True for k,v in checks['browser'].items() if k!='page_errors') and not checks['browser']['page_errors']
    # Scan generated text only; credentials are loaded in memory and never printed.
    key=key_from_file().encode();files_scanned=0
    for f in RUN.rglob('*'):
        if not f.is_file() or f.suffix not in {'.json','.jsonl','.csv','.html','.md','.txt','.log','.py','.mjs'}:continue
        tail=b''
        with f.open('rb') as handle:
            while chunk:=handle.read(1024*1024):
                assert key not in tail+chunk,'Credential found in '+str(f)
                tail=chunk[-len(key):]
        files_scanned+=1
    checks['credential_scan_text_files']=files_scanned;checks['credential_occurrences']=0
    (RUN/'qa/verification.json').write_text(json.dumps(checks,indent=2)+'\n');print(json.dumps(checks,indent=2))

if __name__=='__main__':main()
