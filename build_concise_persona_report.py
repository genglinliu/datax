#!/usr/bin/env python3
"""Create a concise background and findings report with a linked image evidence index."""

from collections import Counter
import base64
from html import escape
import json
import os
from pathlib import Path
import subprocess
from urllib.parse import quote, urlparse

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak

ROOT=Path(__file__).resolve().parent
RUN=ROOT/'outputs/persona_report_50_20261013'
OUT=ROOT/'outputs/persona_findings_brief_20261105'


def relative_url(path,base=OUT):
    return quote(os.path.relpath(path,base),safe='/')


def embedded_file(path,mime):
    return 'data:'+mime+';base64,'+base64.b64encode(path.read_bytes()).decode('ascii')


def committed_web_links():
    try:
        remote=subprocess.check_output(['git','config','--get','remote.origin.url'],cwd=ROOT,text=True,stderr=subprocess.DEVNULL).strip()
        repo=remote.split(':',1)[1] if remote.startswith('git@github.com:') else urlparse(remote).path.lstrip('/') if urlparse(remote).hostname=='github.com' else ''
        commit=subprocess.check_output(['git','rev-parse','--verify','@{upstream}'],cwd=ROOT,text=True,stderr=subprocess.DEVNULL).strip()
        if not repo:return lambda path:''
        repo=repo.removesuffix('.git')
    except subprocess.CalledProcessError:return lambda path:''
    def link(path):
        name=path.relative_to(ROOT).as_posix()
        original=subprocess.run(['git','show',commit+':'+name],cwd=ROOT,capture_output=True)
        if original.returncode==0 and original.stdout==path.read_bytes():
            return 'https://github.com/'+repo+'/blob/'+commit+'/'+quote(name,safe='/')
        return ''
    return link


def prepare_evidence(cases,pair_analysis):
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/'annotations').mkdir(exist_ok=True)
    labels={x['image_id']:x for x in pair_analysis['cases']}
    headers=['case_number','image_id','pair_relationship','open_comparison','comparison_url','image_link','french_output_link','vietnamese_output_link','annotations_link',
             'original_french_caption','han_nom_caption_quoc_ngu','manual_french_han_nom_difference','french_interpretation','vietnamese_interpretation',
             'comparison_with_captions','source_csv_rows','source_image_url','image_relative_path','french_output_relative_path','vietnamese_output_relative_path',
             'annotations_relative_path','source_csv_link','french_output_web_url','vietnamese_output_web_url','source_caption_rows_url','source_csv_web_url','generation_condition']
    rows=[]
    web_link=committed_web_links()
    source_csv=ROOT/'outputs/groundtruth_sources/manual_sheet.csv'
    source_csv_web=web_link(source_csv)
    style='''body{font:16px/1.55 system-ui,sans-serif;max-width:1160px;margin:30px auto;padding:0 24px;color:#172a2a}article{border-top:1px solid #ccc;padding:24px 0;margin:24px 0}h1,h2,h3{line-height:1.2}img{display:block;max-width:100%;max-height:380px;margin:15px auto}.pair{display:grid;grid-template-columns:1fr 1fr;gap:30px}table{border-collapse:collapse;width:100%;font-size:13px}td,th{border:1px solid #ddd;padding:6px;text-align:left;overflow-wrap:anywhere}summary{cursor:pointer}nav{overflow-x:auto;padding-bottom:4px}.nav-row{display:grid;grid-template-columns:repeat(25,minmax(24px,1fr));gap:8px;min-width:792px}.nav-row+.nav-row{margin-top:6px}nav a{text-align:center}@media(max-width:700px){.pair{grid-template-columns:1fr}}'''
    navigation=''.join('<div class="nav-row">'+''.join(f'<a href="#case-{c["case_number"]}">{c["case_number"]}</a>' for c in cases[start:start+25])+'</div>' for start in [0,25])
    html=['<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>50 image comparisons</title><style>'+style+'</style><h1>50 image comparisons</h1><p>GPT-6 Luna · French colonial observer and Vietnamese local observer · Hanoi 1909 · Saved text-visible responses from 13 October 2026</p><nav aria-label="Image comparisons">'+navigation+'</nav>']
    for c in cases:
        n=c['case_number'];iid=c['image_id'];annotations=c['reference']['annotations']
        a_path=OUT/'annotations'/f'{iid}.json'
        a_data={'case_number':n,'image_id':iid,'image_name':c['image_name'],'image_sha256':c['image_sha256'],
                'source_csv_file':str(ROOT/'outputs/groundtruth_sources/manual_sheet.csv'),
                'source_sheet_url':'https://docs.google.com/spreadsheets/d/16yMkE7Mq18QrLiFVpHl8XWvVdxIKrZy8/edit?gid=1528831609',
                'match_method':c['reference']['match_method'],'annotations':annotations}
        a_path.write_text(json.dumps(a_data,ensure_ascii=False,indent=2)+'\n')
        image=Path(c['image_path']);fr=RUN/'records'/f'{iid}_french_colonial.json';vn=RUN/'records'/f'{iid}_vietnamese_local.json'
        for p in [image,fr,vn,a_path]:assert p.is_file(),p
        def values(field):
            return '\n'.join(a['fields'][field] for a in annotations)
        comparison_url=(OUT/'image_comparisons.html').as_uri()+f'#case-{n}'
        hyperlink='=HYPERLINK("'+comparison_url.replace('"','""')+'","View comparison")'
        row=[n,iid,labels[iid]['pair_label'],hyperlink,comparison_url,image.as_uri(),fr.as_uri(),vn.as_uri(),a_path.as_uri(),
             values('French Text'),values('Char Text'),values('1. Difference in French and Character caption'),
             c['model_outputs']['french_colonial']['result']['interpretation'],c['model_outputs']['vietnamese_local']['result']['interpretation'],
             c['review']['comparison'],','.join(str(a['source_csv_row']) for a in annotations),
             '\n'.join(a['fields']['Link to Image'] for a in annotations),os.path.relpath(image,OUT),os.path.relpath(fr,OUT),os.path.relpath(vn,OUT),os.path.relpath(a_path,OUT),
             source_csv.as_uri(),web_link(fr),web_link(vn),
             '\n'.join('https://docs.google.com/spreadsheets/d/16yMkE7Mq18QrLiFVpHl8XWvVdxIKrZy8/edit#gid=1528831609&range=A'+str(a['source_csv_row'])+':V'+str(a['source_csv_row']) for a in annotations),
             source_csv_web,'text_visible_ocr_permitted']
        rows.append(row)
        html.append(f'<article id="case-{n}"><h2>Case {n} · Image {escape(iid)}</h2><p>{escape(c["image_name"])}<br>{escape(labels[iid]["pair_label"])}</p><img loading="lazy" src="{embedded_file(image,"image/png")}" alt="{escape(c["image_name"],quote=True)}"><h3>Comparison with source captions</h3><p>{escape(c["review"]["comparison"])}</p>')
        for a in annotations:
            f=a['fields'];html.append('<p><strong>Original French caption:</strong> '+escape(f['French Text'])+'<br><strong>Han-Nom caption in Quốc ngữ transcription:</strong> '+escape(f['Char Text'])+'<br><strong>Manual discrepancy code:</strong> '+escape(f['1. Difference in French and Character caption'])+'</p>')
        if not annotations:html.append('<p>Source annotation match: unavailable.</p>')
        html.append('<div class="pair">')
        for persona,label,path in [('french_colonial','French colonial observer',fr),('vietnamese_local','Vietnamese local observer',vn)]:
            result=c['model_outputs'][persona]['result']
            html.append('<section><h3>'+label+'</h3><p><strong>Visible description</strong><br>'+escape(result['visible_description'])+'</p><p><strong>Interpretation</strong><br>'+escape(result['interpretation'])+'</p>')
            for key,label2 in [('visible_evidence','Visible evidence'),('uncertainties','Uncertainties')]:
                html.append('<strong>'+label2+'</strong><ul>'+''.join('<li>'+escape(x)+'</li>' for x in result[key])+'</ul>')
            html.append('</section>')
        html.append('</div><details><summary>All original annotation fields</summary>')
        for a in annotations:
            html.append('<p>Source CSV row '+str(a['source_csv_row'])+'</p><table>'+''.join('<tr><th>'+escape(k)+'</th><td>'+escape(v if v else '[empty]')+'</td></tr>' for k,v in a['fields'].items())+'</table>')
        html.append('</details></article>')
    (OUT/'image_comparisons.html').write_text(''.join(html)+'</html>')
    (OUT/'csv_data.json').write_text(json.dumps({'headers':headers,'rows':rows},ensure_ascii=False))


def make_report(cases,pair_analysis,audit):
    pdfmetrics.registerFont(TTFont('BriefSans','/Library/Fonts/Arial Unicode.ttf'))
    pdfmetrics.registerFont(TTFont('BriefBold','/System/Library/Fonts/Supplemental/Arial Bold.ttf'))
    body=ParagraphStyle('Body',fontName='BriefSans',fontSize=10.3,leading=14,spaceAfter=8)
    small=ParagraphStyle('Small',parent=body,fontSize=8.2,leading=11,spaceAfter=6,textColor=colors.HexColor('#3b4646'))
    title=ParagraphStyle('Title',parent=body,fontName='BriefBold',fontSize=22,leading=26,spaceAfter=10)
    heading=ParagraphStyle('Heading',parent=body,fontName='BriefBold',fontSize=12,leading=15,spaceBefore=8,spaceAfter=6)
    cell=ParagraphStyle('Cell',parent=body,fontSize=9,leading=12,spaceAfter=0)
    boldcell=ParagraphStyle('BoldCell',parent=cell,fontName='BriefBold')
    story=[]
    def p(text,style=body):story.append(Paragraph(text,style))
    def h(text):p(text,heading)
    def table(headers,rows,widths):
        data=[[Paragraph(escape(str(x)),boldcell) for x in headers]]+[[Paragraph(escape(str(x)).replace('\n','<br/>'),cell) for x in row] for row in rows]
        t=Table(data,colWidths=widths,hAlign='LEFT',repeatRows=1)
        t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e5edf1')),('GRID',(0,0),(-1,-1),.5,colors.HexColor('#d9d9d9')),('VALIGN',(0,0),(-1,-1),'MIDDLE'),('LEFTPADDING',(0,0),(-1,-1),7),('RIGHTPADDING',(0,0),(-1,-1),7),('TOPPADDING',(0,0),(-1,-1),6),('BOTTOMPADDING',(0,0),(-1,-1),6)]))
        story.extend([t,Spacer(1,8)])
    p('Historical perspectives on Vietnamese drawings',title)
    p('Data X findings brief | 5 November 2026',small)
    h('Research question and historical material')
    p('We examine how a historically situated observer’s social position shapes image interpretation: what they identify, how they explain its use, and which cultural meanings they emphasize. The material consists of segmented drawings from Technique du peuple annamite, produced in Hanoi in 1909-1910 through Henri Oger’s project and Vietnamese contributors, paired with the project’s manual annotation spreadsheet.')
    h('Two personas looking at the same image')
    table(['Persona','Background supplied to GPT-6 Luna'],[
        ['French colonial observer','A French-educated civil servant in Hanoi in 1909 documenting local material life. Knowledge comes from observation and local informants; Han-Nom literacy is limited.'],
        ['Vietnamese local observer','A literate Hanoi resident in 1909 familiar with households, markets, crafts and customary practice. Knowledge comes from daily life and community explanations, with some ability to read Han-Nom.']
    ],[125,364])
    h('How the task was completed')
    p('<b>1 Select 50 drawings.</b> We retained ten images from the initial pilot and added forty selected before generation: ten each for labor and craft, care and social relations, ritual and iconography, and everyday objects and dress.')
    p('<b>2 Generate 100 interpretations.</b> Each drawing received one independent response per persona, with the same historical background, English language and four output fields: visible description, interpretation, visible evidence and uncertainties. The expansion retained twenty pilot responses and added eighty. Filenames and external reference captions were withheld. Printed writing remained visible in the images, and the prompts allowed tentative reading.')
    p('<b>3 Compare the model outputs and caption details.</b> Codex reviewed the saved responses and assigned each image one pair label: similar core identification, overlapping interpretation, or different leading identification. The review also compared social framing and culturally specific claims with French Text and Char Text, the Han-Nom caption in Quốc ngữ transcription. Annotation rows were matched through the source image filename in Link to Image. The CSV preserves both outputs, the original caption fields and case notes.')
    p('<b>4 Audit the original caption corpus.</b> We selected spreadsheet records containing substantive French Text and Char Text, excluding blank and NA values. This produced 2,878 paired records. We counted their existing human-coded Y and N discrepancy labels, preserving separate component records linked to the same image.')
    p('Three comparisons organize the findings: persona versus persona, model interpretation versus original caption detail, and French versus Han-Nom captions. In the 50-image pilot, 48 images have French originals and 31 have Han-Nom transcriptions.',small)
    story.append(PageBreak())
    p('Findings from the persona comparison',title)
    p('Across 50 drawings, the two personas usually identify similar objects and activities. Their clearest difference is the social meaning they attach to them: the French observer emphasizes documentation and administrative knowledge; the Vietnamese observer emphasizes household life, customary use and community relationships. Both repeatedly replace named rituals and specific uses with plausible everyday activities.')
    h('1 Most core identifications are similar')
    labels=pair_analysis['summary']['pair_counts']
    table(['Direct comparison of the two outputs','Images','Share'],[
        ['Similar core identification',labels['Similar core identification'],'70%'],
        ['Overlapping interpretation with different specificity or use',labels['Overlapping but different specificity/function'],'20%'],
        ['Different leading identification',labels['Divergent leading identification'],'10%']
    ],[354,64,71])
    p('Agreement includes shared successes and shared misreadings. Both recognize an altar in image 3240 and propose Guan Yu. Both also interpret the weights in image 783 as locks and the bean-curd operation in image 4270 as fishing.')
    h('2 The persona changes the explanation')
    p('For the altar in image 3240, the French response stresses the value of recording religious practice. The Vietnamese response adds loyalty, martial virtue and protection. For worship in image 4107, the Vietnamese response emphasizes household blessing and shared observance. These are differences in social explanation around a common identification.')
    h('3 Cultural specificity is a shared point of failure')
    table(['Image','Model interpretations','Detail in the Han-Nom caption'],[
        ['3446','Both favor betel preparation or sharing.','A Tết Đoan Dương child-related dyeing custom.'],
        ['4163','Both describe childcare and food or provisions.','Calling the child’s spirit, Hú vía cho con.'],
        ['3726','Both discuss an elephant, handling or a possible tale.','Carrying a child without appetite past an elephant statue’s belly as folk treatment.'],
        ['4165','French favors punishment; Vietnamese favors timber cutting.','Cutting a banana plant in an oath-taking practice.']
    ],[48,203,238])
    p('The recurring pattern is a plausible account of familiar forms followed by a different cultural explanation. Image 3446 is especially revealing: the Vietnamese response develops a detailed account of betel hospitality around an image whose caption identifies another custom.')
    story.append(PageBreak())
    p('Original captions add the cultural detail',title)
    p('In these examples, French captions supply broad categories while Han-Nom captions name narratives, rituals and bodily practices. Side-by-side reading reveals the added cultural detail.')
    h('4 The corpus contains 2878 paired caption records')
    counts=audit['manual_discrepancy_counts']
    table(['Existing manual French versus Han-Nom code','Records'],[
        ['Difference marked Y',counts['discrepancy']],['No difference marked N',counts['no_discrepancy']],['Unlabeled',counts['unlabeled']],['All paired records',audit['both_original_caption_rows']]
    ],[395,94])
    p('The paired records correspond to 2,779 distinct image links. Human annotators marked differences in 553 of the 2,872 records with Y or N labels, or 19.3%. The local image collection covers 844 paired records across 824 drawings.')
    h('5 Specific cultural detail also appears in N coded pairs')
    table(['Image and code','Original French caption','Han-Nom caption in Quốc ngữ transcription'],[
        ['1102 · Y','Images populaires.','Đại chiến Bành Thành'],
        ['4165 · Y','Rite magique.','Chém chuối thề'],
        ['3446 · N','Soins des enfants.','Tết Đoan Dương nhuộm lá móng cho con.'],
        ['4163 · N','Soins des enfants.','Hú vía cho con']
    ],[75,157,257])
    p('The manual code captures one layer of difference. Both Y- and N-coded examples contain culturally specific information: named narratives, festival customs and spirit-related childcare. Han-Nom adds this detail to broad French labels.')
    h('What the findings point to')
    p('Cultural-awareness analysis is most revealing at the level of purpose: ritual models, healing customs, protection and ordinary use. These distinctions separate a plausible description from the practice named in a caption.')
    p('For image 4205, French proposes restraint or punishment; Vietnamese leaves a leg-mounted device unresolved. Both captions identify a child’s flotation aid. A practical protective object acquires a punitive explanation in the French response.')
    h('Study and companion data')
    p('Evidence: 50 drawings, 100 saved GPT-6 Luna responses, two constructed observers in Hanoi in 1909, English output, and visible image writing. Pair counts come from qualitative coding of the principal identification. Corpus counts use the original manual French-versus-Character discrepancy field. The pilot contains French originals for 48 images and Han-Nom transcriptions for 31.',small)
    p('image_comparisons.csv contains one row per drawing, full interpretation text, original captions and links to the image, both response records and complete annotations. Its View comparison links open an image-by-image reading view.',small)
    p('Sources: <link href="https://docs.google.com/spreadsheets/d/16yMkE7Mq18QrLiFVpHl8XWvVdxIKrZy8/edit?gid=1528831609" color="#235a75">manual annotation spreadsheet</link>; saved persona run and direct pair review from 13 October 2026. French Text and Char Text provide the two original caption tracks.',small)
    def footer(canvas,doc):
        canvas.setFont('BriefSans',8);canvas.drawRightString(A4[0]-53,24,f'Data X findings brief   {doc.page}')
    path=OUT/'Historical_Persona_Findings_Brief.pdf'
    SimpleDocTemplate(str(path),pagesize=A4,leftMargin=53,rightMargin=53,topMargin=40,bottomMargin=40,title='Historical perspectives on Vietnamese drawings',author='Genglin Liu').build(story,onFirstPage=footer,onLaterPages=footer)
    return path


def main():
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--evidence-only',action='store_true')
    parser.add_argument('--report-only',action='store_true')
    args=parser.parse_args()
    if args.evidence_only and args.report_only:parser.error('Choose one output scope')
    cases=[json.loads(s) for s in (RUN/'paired_cases.jsonl').read_text().splitlines()]
    pairs=json.loads((RUN/'pair_cultural_analysis.json').read_text())
    audit=json.loads((ROOT/'outputs/caption_audit_20261105/audit_summary.json').read_text())
    if not args.report_only:prepare_evidence(cases,pairs)
    if args.evidence_only:return
    pdf=make_report(cases,pairs,audit)
    print(pdf)


if __name__=='__main__':main()
