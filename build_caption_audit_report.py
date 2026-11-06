#!/usr/bin/env python3
"""Prepend an explicit caption-source correction to the unchanged October report."""

import hashlib
import json
from pathlib import Path

from pypdf import PdfReader, PdfWriter
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak

ROOT=Path(__file__).resolve().parent
AUDIT=ROOT/'outputs/caption_audit_20261105'


def main():
    audit=json.loads((AUDIT/'audit_summary.json').read_text())
    baseline=ROOT/'outputs/persona_report_50_20261013/report/Historical_Persona_Report_50.pdf'
    out=AUDIT/'report';out.mkdir(parents=True,exist_ok=True)
    pdfmetrics.registerFont(TTFont('AuditSans','/Library/Fonts/Arial Unicode.ttf'))
    styles=getSampleStyleSheet()
    body=ParagraphStyle('AuditBody',fontName='AuditSans',fontSize=9.8,leading=13.2,spaceAfter=8,textColor=colors.black)
    small=ParagraphStyle('AuditSmall',parent=body,fontSize=8.3,leading=11)
    title=ParagraphStyle('AuditTitle',parent=body,fontName='Helvetica-Bold',fontSize=21,leading=25,spaceAfter=10)
    heading=ParagraphStyle('AuditHeading',parent=body,fontName='Helvetica-Bold',fontSize=12,leading=15,spaceBefore=7,spaceAfter=6)
    cell=ParagraphStyle('AuditCell',parent=body,fontSize=8.7,leading=11,spaceAfter=0)
    content=[]
    def p(s,style=body):content.append(Paragraph(s,style))
    def h(s):p(s,heading)
    def table(headers,rows,widths):
        data=[[Paragraph(str(x),cell) for x in headers]]+[[Paragraph(str(x),cell) for x in row] for row in rows]
        t=Table(data,colWidths=widths,hAlign='LEFT',repeatRows=1)
        t.setStyle(TableStyle([('GRID',(0,0),(-1,-1),.5,colors.HexColor('#d9d9d9')),('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e5edf1')),('VALIGN',(0,0),(-1,-1),'MIDDLE'),('LEFTPADDING',(0,0),(-1,-1),7),('RIGHTPADDING',(0,0),(-1,-1),7),('TOPPADDING',(0,0),(-1,-1),6),('BOTTOMPADDING',(0,0),(-1,-1),6)]))
        content.extend([t,Spacer(1,9)])
    p('Original caption evaluation correction',title)
    p('Data X team report addendum | 5 November 2026',small)
    p('The October experiment is an exploratory baseline with image text visible and reading permitted. Its combined reference grades must not be interpreted as separate accuracy estimates against French and Han-Nom originals, or as results from an ignore-caption condition.')
    p('The pilot HTML foregrounded English Translation. The full report preserved Char Text and its qualitative reviews did use Han-Nom transcriptions, but the review collapsed different sources into a single outcome. The revision must keep the two original caption sources separate.')
    h('Correct source mapping')
    table(['Spreadsheet field','Use in evaluation'],[
        ['French Text','Original French caption'],
        ['Char Text','Han-Nom caption in Quốc ngữ transcription; original glyph strings are not supplied in this field'],
        ['Viet Translation','Translation accompanying French; never substitute for Char Text'],
        ['English Translation','Translation accompanying French; not an independent original source']
    ],[125,364])
    h('The 2878 record subset is reproduced')
    p('From the frozen 4,454-row export, 2,878 records have substantive French Text and Char Text after excluding blanks and NA values. They represent 2,779 distinct image links. Component records sharing an image are preserved rather than merged.')
    table(['Existing manual discrepancy code','Paired records'],[
        ['Y discrepancy',553],['N no discrepancy',2319],['Unlabeled or NA',6],['All eligible paired records',2878]
    ],[364,125])
    p('Thus 2,878 is the eligibility count, not the number of discrepancies. The manual Y rate is 553/2,872 = 19.25% among labeled pairs. A Y flag may reflect specificity or focus differences as well as incompatible claims; six unknown labels require review.',small)
    h('Image coverage and evaluation denominators')
    p('Local images match 844 paired records across 824 images; 2,034 paired records lack a verified local crop. The 50-image pilot has 48 French-original references and 31 Han-Nom references. French versus Han-Nom alignment should be compared on the common 31-image subset, with French-only results on all 48 reported separately.')
    content.append(PageBreak())
    p('Revised experiment and evaluation',title)
    h('Ignore caption and number text in new generations')
    p('The v2 prompt explicitly prohibits reading or using captions, inscriptions, labels, seals, numbering and other writing. Historical context, persona backgrounds and the English response schema are retained. Use 100 fresh responses for the same 50 images; do not relabel the October outputs as v2. Instruction-only ignoring leaves text pixels visible and does not demonstrate that the model cannot use them.')
    h('Keep original caption disagreements visible')
    p('The audit exports all 2,878 French Text versus Char Text pairs, 553 existing discrepancy flags, six unknown cases, and local/missing-image subsets. Viet Translation and English Translation remain secondary translations. A broad French label and a specific Han-Nom label may be compatible; neither historical source is assumed to be an unbiased, exhaustive account of the drawing.')
    h('Evaluate each model output against each original source')
    p('The old outputs yield 158 independent review tasks: 96 against French originals and 62 against Han-Nom transcriptions. Each judge task receives one source caption and the complete candidate without explicit persona condition labels. Outcomes distinguish support, partial support, contradiction, omission and uncertainty. Contradiction requires exact evidence from both texts. Claims absent from a short caption are not automatically false in the image. Automated judgments remain provisional and need expert checking.')
    h('Add CLIPScore as a separate metric')
    p('The metric implementation uses image-text CLIPScore = 2.5 × max(cosine, 0) for English model descriptions, saving truncation, model revision and input provenance. CLIPScore is image-text similarity, not a probability of correctness or a cultural-awareness score. It does not itself compare the candidate with either original caption.')
    p('Optional RefCLIPScore keeps French and Han-Nom references separate and requires independently traced English translations of each original. An English CLIP encoder must not be used to interpret raw French-versus-Vietnamese score differences as caption quality. CLIP still sees visible writing even when the LLM has an ignore-text instruction.')
    h('Completed work and pending results')
    p('Completed: reproducible source audit and exports, corrected reference display, v2 prompt, source-separated review and metric code, eight regression checks and dry runs. Pending: fresh generations, source-specific judgments, source-traced English reference translations and actual CLIP scores. No new model or metric results are claimed by this addendum; CLIP dependencies and weights are not installed in the checked environment.')
    p('The old 70/20/10 agreement counts describe the saved text-visible outputs only. The old combined-reference and cultural-context recovery counts require source-separated re-evaluation. The following 109 pages preserve the October report unchanged, including its original printed page numbers and case index.',small)
    p('Protocol and per-record exports: docs/caption_audit_20261105.md and outputs/caption_audit_20261105/.',small)
    p('Sources: <link href="https://docs.google.com/spreadsheets/d/16yMkE7Mq18QrLiFVpHl8XWvVdxIKrZy8/edit?gid=1528831609" color="#235a75">manual reference spreadsheet</link>; <link href="https://arxiv.org/abs/2104.08718" color="#235a75">CLIPScore paper</link>; <link href="https://github.com/jmhessel/clipscore" color="#235a75">authors code</link>; <link href="https://huggingface.co/openai/clip-vit-base-patch32" color="#235a75">CLIP model card</link>. Counts use the frozen local source export.',small)
    def footer(canvas,doc):
        canvas.setFont('Helvetica',8);canvas.drawRightString(A4[0]-53,24,f'Caption audit | A{doc.page}')
    notice=out/'caption_correction_notice.pdf'
    SimpleDocTemplate(str(notice),pagesize=A4,leftMargin=53,rightMargin=53,topMargin=38,bottomMargin=38,title='Original caption evaluation correction',author='Genglin Liu').build(content,onFirstPage=footer,onLaterPages=footer)
    addition=PdfReader(notice);original=PdfReader(baseline)
    assert len(addition.pages)==2 and len(original.pages)==109
    writer=PdfWriter();writer.append(addition);writer.append(original)
    writer.add_metadata({'/Title':'Historical persona report with original caption audit','/Author':'Genglin Liu','/Subject':'November 5 correction followed by the unchanged October pilot'})
    target=out/'Historical_Persona_Report_50_with_Caption_Audit_20261105.pdf'
    with target.open('wb') as f:writer.write(f)
    merged=PdfReader(target)
    assert len(merged.pages)==111
    for n,page in enumerate(original.pages):
        assert page.get_contents().get_data()==merged.pages[n+2].get_contents().get_data()
    (out/'verification.json').write_text(json.dumps({'page_count':111,'audit_pages':2,'legacy_pages_retained':109,'legacy_content_streams_unchanged':True,'source_sha256':audit['source_sha256'],'legacy_pdf_sha256':hashlib.sha256(baseline.read_bytes()).hexdigest(),'pdf_sha256':hashlib.sha256(target.read_bytes()).hexdigest(),'new_generations_completed':0,'new_source_reviews_completed':0,'clip_scores_computed':0},indent=2)+'\n')
    print(target)


if __name__=='__main__':main()
