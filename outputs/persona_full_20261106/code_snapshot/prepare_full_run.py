import csv,json,hashlib
from pathlib import Path
from collections import defaultdict,Counter
from urllib.parse import unquote,urlparse
from caption_sources import FRENCH,HAN_NOM,DIFFERENCE,substantive
root=Path.cwd();out=root/'outputs/persona_full_20261106';out.mkdir(parents=True,exist_ok=True)
source=root/'outputs/groundtruth_sources/manual_sheet.csv'
with source.open(encoding='utf-8-sig',newline='') as f:rows=list(csv.DictReader(f))
groups=defaultdict(list)
for n,row in enumerate(rows,2):
 if substantive(row[FRENCH]) and substantive(row[HAN_NOM]):
  url=row['Link to Image'];name=unquote(urlparse(url).path.rsplit('/',1)[-1]);assert Path(name).name==name
  groups[name].append({'source_csv_row':n,'fields':row})
images=[]
for n,name in enumerate(sorted(groups,key=lambda s:(int(s.split('_',1)[0]),s)),1):
 key='img_'+hashlib.sha256(name.encode()).hexdigest()[:16]
 urls=list(dict.fromkeys(a['fields']['Link to Image'] for a in groups[name]));assert len(urls)==1
 images.append({'index':n,'image_key':key,'source_number':name.split('_',1)[0],'source_image_name':name,'source_url':urls[0],'path':str(out/'images'/f'{key}.png'),'annotations':groups[name]})
assert len(images)==2779 and sum(len(i['annotations']) for i in images)==2878
prompts=json.loads((root/'prompts/historical_personas_ignore_text_v2.json').read_text())
manifest={'created_local':'2026-11-06','source_csv_path':str(source),'source_csv_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'eligible_caption_records':2878,'unique_images':2779,'config':{'model':'gpt-6-luna','reasoning_effort':'low','max_output_tokens':3000,'detail':'high'},'prompts':prompts,'image_condition':'Source-linked Compiled_Images_Lower_Res PNG for every image; all writing remains in pixels but prompt prohibits using it','record_key':'SHA256 of the complete source filename, not the numeric prefix','stages':['download','generate','caption_pairs','evaluate_original_sources','compare_personas','clip','export'],'images':images}
p=out/'manifest.json'
if p.exists():assert json.loads(p.read_text())==manifest
else:p.write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
for name in ['images','image_records','generation/records','generation/attempts','caption_pairs/records','caption_pairs/attempts','evaluation/records','evaluation/attempts','persona_comparisons/records','persona_comparisons/attempts','exports','logs']:(out/name).mkdir(parents=True,exist_ok=True)
print('Frozen',len(images),'images and',manifest['eligible_caption_records'],'paired caption records; unique filename hashes assigned.')
