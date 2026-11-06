#!/usr/bin/env python3
"""Three-page English findings brief for the completed full-corpus run."""
import json
from html import escape
from pathlib import Path
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, Image

ROOT=Path(__file__).resolve().parent
RUN=ROOT/'outputs/persona_full_20261106'
OUT=RUN/'exports'
NAVY=colors.HexColor('#18334c');BLUE=colors.HexColor('#306b9b');MUTED=colors.HexColor('#55687a');PALE=colors.HexColor('#edf3f8')

def main():
    s=json.loads((RUN/'summary.json').read_text());m=json.loads((RUN/'manifest.json').read_text());images={i['image_key']:i for i in m['images']}
    pdfmetrics.registerFont(TTFont('FullSans','/Library/Fonts/Arial Unicode.ttf'))
    pdfmetrics.registerFont(TTFont('FullBold','/System/Library/Fonts/Supplemental/Arial Bold.ttf'))
    styles={
        'body':ParagraphStyle('body',fontName='FullSans',fontSize=10.3,leading=14.2,textColor=NAVY,spaceAfter=8),
        'small':ParagraphStyle('small',fontName='FullSans',fontSize=8.7,leading=11.7,textColor=MUTED,spaceAfter=6),
        'title':ParagraphStyle('title',fontName='FullBold',fontSize=24,leading=28,textColor=NAVY,spaceAfter=12),
        'h2':ParagraphStyle('h2',fontName='FullBold',fontSize=13,leading=17,textColor=NAVY,spaceBefore=12,spaceAfter=7),
        'cell':ParagraphStyle('cell',fontName='FullSans',fontSize=9.1,leading=12,textColor=NAVY),
        'head':ParagraphStyle('head',fontName='FullBold',fontSize=9,leading=12,textColor=colors.white),
        'case':ParagraphStyle('case',fontName='FullBold',fontSize=11,leading=14,textColor=NAVY,spaceBefore=0,spaceAfter=5),
    }
    def P(text,style='body'):return Paragraph(text,styles[style])
    def table(rows,widths):
        data=[[P(str(c),'head' if n==0 else 'cell') for c in row] for n,row in enumerate(rows)]
        t=Table(data,colWidths=widths,hAlign='LEFT',repeatRows=1)
        t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),NAVY),('BACKGROUND',(0,1),(-1,-1),colors.white),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,PALE]),('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),8),('RIGHTPADDING',(0,0),(-1,-1),8),('TOPPADDING',(0,0),(-1,-1),4),('BOTTOMPADDING',(0,0),(-1,-1),4),('LINEBELOW',(0,0),(-1,0),.5,colors.white)]))
        return t
    def value(n,d=2878):return f'{n:,} ({100*n/d:.1f}%)'
    def footer(canvas,doc):
        canvas.setStrokeColor(colors.HexColor('#d4dfe8'));canvas.line(44,41,A4[0]-44,41)
        canvas.setFont('FullSans',8);canvas.setFillColor(MUTED);canvas.drawString(44,27,'Data X | Full-corpus persona experiment | Completed 6 November 2026 (UTC)');canvas.drawRightString(A4[0]-44,27,str(doc.page))
    story=[]
    story+=[P('Historical images, two prompted perspectives','title'),P('Full-corpus findings · gpt-6-luna · 6 November 2026','small'),table([['Unique images','Original-caption pairs','Saved interpretations'],['2,779','2,878','5,558']],[169,169,169]),Spacer(1,13)]
    story+=[P('<b>Main finding.</b> The two personas usually recognize the same broad subject. Their clearest difference is how they place it in social life: the Vietnamese persona more often discusses household use, work and community relations; the French persona more often adopts a documentary or administrative frame. Their agreement with the original captions is close.'),P('Background and scope','h2'),P('This experiment extends the 50-image pilot to every record in the frozen annotation sheet that contains both an original French caption and a substantive Han-Nom caption in Quoc ngu transcription. The 2,878 qualifying rows point to 2,779 distinct drawings in the project\'s Henri Oger collection. Repeated image links retain all their annotation rows.'),P('What was compared, and how','h2')]
    steps=[
        '<b>1. Assemble the corpus.</b> Download every source-linked Lower_Res PNG, preserve its URL and byte hash, and join by full filename. Numeric filename prefixes are reused in this collection, so each image receives a stable key derived from its full filename.',
        '<b>2. Generate two interpretations per image.</b> Use gpt-6-luna with low reasoning effort and high image detail. Both observers are situated in Hanoi in 1909: a French colonial civil servant and a literate Vietnamese resident familiar with local households, markets and crafts. Each returns a visible description, interpretation, visual evidence and uncertainties, in English.',
        '<b>3. Ignore writing in the image.</b> Both prompts explicitly instruct the model to ignore captions, inscriptions, labels and numbers. Image pixels retain their writing. Filenames, reference captions and annotation labels are withheld from generation.',
        '<b>4. Compare the saved responses.</b> A separate gpt-6-luna call compares each pair with balanced, anonymous A/B ordering. It labels core identification and codes cultural framing separately. Each response is then assessed against the French original and Han-Nom transcription in separate text-only calls: 11,512 source-specific evaluations.',
        '<b>5. Compare the original sources and score alignment.</b> Independently translate each original caption into English and compare the two originals. Keep the sheet\'s existing human discrepancy flag alongside the model label. Compute image CLIPScore from each visible description, plus RefCLIPScore against each source\'s English gloss.',
    ]
    story.extend(P(t) for t in steps)
    story+=[P('The source fields are <b>French Text</b> and <b>Char Text</b>. <b>Viet Translation</b> is a translation accompanying the French caption and is preserved as metadata. New relation labels and cultural codes are model-assisted assessments; existing human annotations remain separate. Every request attempt, original source field and successful response is saved.','small'),PageBreak()]

    story+=[P('Recognition and cultural framing','title')]
    story+=[table([['Persona pair relationship','Images','Share'],['Similar core identification','2,043','73.5%'],['Overlapping interpretation; different specificity or use','693','24.9%'],['Different leading identification','43','1.5%']],[322,90,95]),P('Percentages use 2,779 unique images. Shared uncertainty counts as agreement when the leading identification is compatible.','small'),P('How each persona compares with the original captions','h2')]
    groups=[('french_colonial','french_original'),('vietnamese_local','french_original'),('french_colonial','han_nom_transcription'),('vietnamese_local','han_nom_transcription')]
    rows=[['Source relation','French persona<br/>French source','Vietnamese persona<br/>French source','French persona<br/>Han-Nom source','Vietnamese persona<br/>Han-Nom source']]
    for code,label in [('supported','Supported'),('partially_supported','Partially supported'),('contradicted','Contradicted'),('not_addressed','Not addressed'),('uncertain','Uncertain')]:rows.append([label]+[value(s['source_evaluation_counts'][p+'|'+r].get(code,0)) for p,r in groups])
    story+=[table(rows,[115,98,98,98,98]),P('Each column evaluates 2,878 caption records. Supported = the reference supports the interpretation; partial = some support plus omitted, tentative or extra detail; contradicted = an incompatible claim; not addressed = insufficient subject overlap; uncertain = unresolved reference meaning. The judge sees one original source and the full saved response. Evidence quotes are checked against the supplied text.','small'),P('Contradiction rates are close: <b>11.5% vs 12.3%</b> against French, and <b>11.5% vs 11.8%</b> against Han-Nom (French vs Vietnamese persona). Most responses receive partial support: they recognize a broad object or activity while expanding beyond a short caption or missing its specific identification.'),P('Cultural awareness: what changes in the accounts','h2')]
    theme_names=[('documentation_administration','Documentation / administration'),('household_practical_use','Household / practical use'),('market_work','Markets / work'),('community_relationships','Community relationships'),('ritual_belief','Ritual / belief')]
    rows=[['Framing present in response','French persona','Vietnamese persona','Difference (pp)']]
    for code,label in theme_names:
        a=s['framing_theme_counts']['french_colonial'].get(code,0);b=s['framing_theme_counts']['vietnamese_local'].get(code,0)
        rows.append([label,f'{100*a/2779:.1f}%',f'{100*b/2779:.1f}%',f'{100*(b-a)/2779:+.1f}'])
    story+=[table(rows,[237,90,90,90]),P('Themes are nonexclusive, over 2,779 responses per persona. Codes describe stated framing. Persona instructions explicitly shape the observer\'s interests.','small'),P('The Vietnamese persona adds household context in <b>387</b> images where the French response lacks it; the reverse occurs in <b>71</b>. It adds community relations in <b>313</b> images versus <b>154</b> in the reverse direction. This is a clear shift in narrative attention. Specific local practices and named ritual meanings still need source-based identification.'),P('<b>Visual alignment.</b> Mean CLIPScore is <b>0.757</b> for the French persona and <b>0.752</b> for the Vietnamese persona (2,779 images each). Mean RefCLIPScore is 0.700 / 0.695 against French and 0.690 / 0.686 against Han-Nom. These scores measure image-text and reference-text similarity; cultural detail is examined through the separate source judgments and cases.','small'),PageBreak()]

    story+=[P('Source differences and three examples','title'),P('French versus Han-Nom captions','h2'),P('The sheet marks <b>553 of 2,872</b> Y/N-coded records as discrepant (<b>19.3%</b>); six records have no Y/N code. The model labels all 2,878 pairs: <b>488 conflicting</b> (17.0%), <b>2,045 different in specificity or focus</b> (71.1%), <b>161 compatible</b> (5.6%) and <b>184 uncertain</b> (6.4%).'),table([['Existing human flag','Compatible','Focus / specificity','Conflicting','Uncertain'],['Y (553)','3','369','110','71'],['N (2,319)','158','1,673','376','112']],[139,86,110,86,86]),P('The labels diverge substantially: 110 of the model\'s 488 conflict flags coincide with human Y, and 376 fall in human N. Keep both labels with the original texts for review. Specificity differences dominate the model labels; objects, activities and cultural functions supply the concrete review targets.'),P('Three examples to open in the image viewer','h2')]
    cases=[
        ('img_eccba4cfc4bcebbd','Different recognition: music versus weaving','Image 30: the French persona describes a plucked string instrument; the Vietnamese persona favors a loom. Both originals identify music. Han-Nom adds copper strings, a wooden body and playing to relieve sadness. Here, domestic-work framing accompanies a mistaken leading activity.'),
        ('img_164e854bbd92a8c4','Shared recognition, incomplete ritual specificity','Image 2442: both personas recognize a fish offering before an altar. French names Tho Cong; Han-Nom specifies a carp offered to ong cong. The Vietnamese response adds respect, household duty and well-being. Both accounts remain broader than the named ritual context.'),
        ('img_a4240c2d981ec469','Agreement depends on which original is read','Image 2876: both personas identify a household storage jar. French says “Vase”; Han-Nom states that the object is used to smoke opium. This pair is human-coded N and model-coded conflicting. Shared recognition aligns with one source while missing the other\'s stated function.'),
    ]
    for key,title,text in cases:
        item=images[key];im=Image(item['path']);ratio=min(100/im.imageWidth,90/im.imageHeight);im.drawWidth=im.imageWidth*ratio;im.drawHeight=im.imageHeight*ratio
        t=Table([[im,[P(title,'case'),P(text),P('Viewer: '+key,'small')]]],colWidths=[112,395],hAlign='LEFT')
        t.setStyle(TableStyle([('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),0),('RIGHTPADDING',(0,0),(-1,-1),10),('TOPPADDING',(0,0),(-1,-1),4),('BOTTOMPADDING',(0,0),(-1,-1),8)]));story.append(t)
    story+=[P('Files and reproducibility','h2'),P('Open <b>index.html</b> to search all images. Every case page embeds its image, both outputs and original annotations. <b>paired_results.csv</b>: 2,878 rows; <b>image_results.csv</b>: 2,779 rows. The run folder retains prompts, hashes, raw responses, every attempt, judgments, translations and CLIP vectors.','small'),P('Sources: frozen project annotation sheet (4,454 rows) and its source-linked Brown V-Rosetta PNGs. Full URLs, sheet-row links and hashes are recorded. CLIP: openai/clip-vit-base-patch32 (pinned commit in clip/manifest.json). CLIPScore = 2.5 × max(cosine, 0); RefCLIPScore adds candidate-reference text cosine via harmonic mean. Prefix: “A photo depicts ”; 77-token limit. Six candidate texts and 20 reference-score instances are truncated and flagged.','small')]
    doc=SimpleDocTemplate(str(OUT/'Full_Persona_Findings.pdf'),pagesize=A4,rightMargin=44,leftMargin=44,topMargin=42,bottomMargin=52,title='Historical image persona experiment: full-corpus findings',author='Data X')
    doc.build(story,onFirstPage=footer,onLaterPages=footer)
    print('Saved',OUT/'Full_Persona_Findings.pdf')

if __name__=='__main__':main()
