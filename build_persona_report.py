#!/usr/bin/env python3
"""Assemble the full 50-image report with verbatim outputs and every source annotation field."""

from collections import Counter, defaultdict
from datetime import datetime
import hashlib
import html
import json
from pathlib import Path
import re

from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from PIL import Image

ROOT = Path(__file__).resolve().parent
RUN = ROOT / "outputs/persona_report_50_20261013"
OUTPUT = RUN / "report"
REF_URL = "https://docs.google.com/spreadsheets/d/16yMkE7Mq18QrLiFVpHl8XWvVdxIKrZy8/edit?gid=1528831609"
PAPER_URL = "https://iopn.library.illinois.edu/pressbooks/dhbh/chapter/nguyen/"
PERSONAS = [("french_colonial", "French colonial observer"), ("vietnamese_local", "Vietnamese local observer")]
FIELDS = [
    ("1. Difference in French and Character caption", "Caption difference"),
    ("2. Description Style", "Description style"),
    ("3. Oger Classification", "Oger classification"),
    ("4. Attention to Space", "Attention to space"),
    ("5. Focus of Caption", "Caption focus"),
    ("5a. Action: Action Type", "Action type"),
    ("5b. Object: Object Type", "Object type"),
    ("5c. Object: Multiple Objects (only if Nom and French)", "Multiple objects"),
    ("6. Numbered", "Numbered"),
    ("7. Text within Image", "Text within image"),
    ("8. Includes Chinese in Character Caption (italics)", "Chinese in caption"),
    ("9a. Gender: Gendered based on Captions", "Gender from caption"),
    ("9b. Gender: Gendered based on Visual", "Gender from visual"),
    ("10a. Children/Youth: Children based on Captions", "Children from caption"),
    ("10b. Children/Youth: Children based on Visual", "Children from visual"),
]


def paragraph(doc, text="", style=None, bold_lead=None):
    p = doc.add_paragraph(style=style)
    if bold_lead:
        p.add_run(bold_lead).bold = True
    p.add_run(text)
    return p


def hyperlink(p, label, url):
    rel = p.part.relate_to(url, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink", is_external=True)
    link = OxmlElement("w:hyperlink"); link.set(qn("r:id"), rel)
    run = OxmlElement("w:r"); prop = OxmlElement("w:rPr")
    color = OxmlElement("w:color"); color.set(qn("w:val"), "235A75"); prop.append(color)
    run.append(prop); text = OxmlElement("w:t"); text.text = label; run.append(text); link.append(run); p._p.append(link)


def font(style, size, bold=False):
    style.font.name = "Arial"
    style.font.size = Pt(size)
    style.font.bold = bold
    style.font.color.rgb = RGBColor(0, 0, 0)
    style.element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), "Arial Unicode MS")


def table_style(table, header=False):
    table.autofit = False
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        tag = OxmlElement("w:" + edge)
        for k,v in (("val","single"),("sz","4"),("color","D9D9D9")):tag.set(qn("w:"+k),v)
        borders.append(tag)
    table._tbl.tblPr.append(borders)
    for row_index, row in enumerate(table.rows):
        for cell in row.cells:
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            margins = OxmlElement("w:tcMar")
            for name, value in (("top",55),("bottom",55),("left",80),("right",80)):
                node = OxmlElement("w:"+name);node.set(qn("w:w"),str(value));node.set(qn("w:type"),"dxa");margins.append(node)
            cell._tc.get_or_add_tcPr().append(margins)
            if header and row_index == 0:
                shade=OxmlElement("w:shd");shade.set(qn("w:fill"),"E5EDF1");cell._tc.get_or_add_tcPr().append(shade)
            for p in cell.paragraphs:
                p.paragraph_format.space_after=Pt(0);p.paragraph_format.space_before=Pt(0);p.paragraph_format.line_spacing=1.04
                for r in p.runs:r.font.name="Arial";r.font.size=Pt(8.5);r.font.color.rgb=RGBColor(0,0,0);r.bold=header and row_index==0
    if header:
        repeat=OxmlElement("w:tblHeader");table.rows[0]._tr.get_or_add_trPr().append(repeat)


def add_table(doc, headers, rows, widths):
    t=doc.add_table(rows=1, cols=len(headers))
    t.autofit=False
    for column,width in zip(t.columns,widths):column.width=Inches(width)
    for c,value in zip(t.rows[0].cells,headers):c.text=str(value)
    for row in rows:
        for c,value in zip(t.add_row().cells,row):c.text=str(value)
    for row in t.rows:
        for cell,width in zip(row.cells,widths):cell.width=Inches(width)
    table_style(t,header=True)
    for row in t.rows[1:]:
        for cell,value in zip(row.cells,[cell.text for cell in row.cells]):
            if re.fullmatch(r'\d+(?:\.\d+)?(?:%|/\d+)?',value):
                for p in cell.paragraphs:p.alignment=WD_ALIGN_PARAGRAPH.CENTER
    paragraph(doc,"",style="Small")
    return t


def page_break(doc):
    p=doc.add_paragraph();p.paragraph_format.space_after=Pt(0);p.paragraph_format.space_before=Pt(0)
    p.add_run().add_break(__import__('docx').enum.text.WD_BREAK.PAGE)


def configure(doc):
    section=doc.sections[0]
    section.page_width=Inches(8.27);section.page_height=Inches(11.69)
    section.top_margin=section.bottom_margin=Inches(.62)
    section.left_margin=section.right_margin=Inches(.65)
    section.footer_distance=Inches(.25)
    for name,size,bold in [("Normal",10,False),("Title",24,True),("Subtitle",11,False),("Heading 1",15,True),("Heading 2",11,True),("Heading 3",10,True)]:
        font(doc.styles[name],size,bold)
        doc.styles[name].paragraph_format.space_after=Pt(6)
        for border in doc.styles[name].element.xpath('.//w:pBdr'):
            border.getparent().remove(border)
    doc.styles['Normal'].paragraph_format.line_spacing=1.12
    doc.styles['Normal'].paragraph_format.space_after=Pt(6)
    for name,size in [("Case Body",9.3),("Small",8.5),("Case Label",9.6)]:
        if name not in doc.styles:doc.styles.add_style(name,1)
        font(doc.styles[name],size,name=="Case Label")
        doc.styles[name].paragraph_format.line_spacing=1.04
        doc.styles[name].paragraph_format.space_after=Pt(3)
    doc.styles['Case Label'].paragraph_format.keep_with_next=True
    foot=section.footer.paragraphs[0];foot.alignment=WD_ALIGN_PARAGRAPH.RIGHT
    foot.add_run("Data X persona pilot  |  ").font.size=Pt(8)
    field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),'PAGE');foot._p.append(field)
    doc.core_properties.title="Historical persona interpretations of 50 Vietnamese images"
    doc.core_properties.author="Genglin Liu"
    doc.core_properties.subject="Data X pilot with paired model outputs and human reference annotations"


def read_data():
    manifest=json.loads((RUN/'manifest.json').read_text())
    selection=json.loads((RUN/'selection.json').read_text())
    reviews=json.loads((RUN/'case_reviews.json').read_text())
    references={r['image_name']:r for r in map(json.loads,(ROOT/'outputs/groundtruth_sources/image_references.jsonl').read_text().splitlines())}
    review_by_id={str(r['image_id']):r for r in reviews}
    paired=[]
    for k,item in enumerate(selection['images'],1):
        image_id=item['name'].split('_',1)[0]
        model_outputs={persona:json.loads((RUN/'records'/f'{image_id}_{persona}.json').read_text()) for persona,label in PERSONAS}
        assert all(r.get('success') and r['raw_response']['status']=='completed' for r in model_outputs.values())
        assert image_id in review_by_id
        paired.append({'case_number':k,'image_id':image_id,'image_name':item['name'],'image_sha256':item['sha256'],'selection_group':item['group'],'image_path':str(ROOT/'Compiled_Images'/item['name']),
                       'model_outputs':model_outputs,'reference':references[item['name']],'review':review_by_id[image_id]})
    assert len(paired)==50
    return manifest,selection,paired


def summary_counts(paired):
    return {persona:dict(Counter(c['review'][persona] for c in paired if c['reference']['annotations'])) for persona,label in PERSONAS}


def opening_analysis(doc):
    analysis=json.loads((RUN/'pair_cultural_analysis.json').read_text())
    stats=analysis['summary']
    assert len(analysis['cases'])==50
    doc.add_heading('Agreement between the two personas',1)
    paragraph(doc,"The two personas usually give similar core identifications, while explaining their significance from different social positions. The Vietnamese persona sometimes offers richer accounts of local life and cultural meaning, but this sample does not show a dependable advantage in recognizing the particular practices documented in the references.")
    paragraph(doc,"GPT-6 Luna simulated a French colonial civil servant and a literate Vietnamese resident in Hanoi in 1909. We reviewed all 100 saved responses for the same 50 drawings. Direct pair comparison asks whether the principal object, activity or subject is similar; different wording or social framing alone is not a disagreement. Tentative alternatives and differences in certainty are retained.")
    labels=['Similar core identification','Overlapping but different specificity/function','Divergent leading identification']
    add_table(doc,['Relationship between outputs','Images','Share of 50'],[[label,stats['pair_counts'][label],f"{stats['pair_percent'][label]:.0f}%"] for label in labels],[4.75,1.05,1.1])
    paragraph(doc,"Similar identification includes shared mistakes and shared uncertainty. Both personas mistake the weights in image 783 for locks, and both explain the bean-curd operation in image 4270 as fishing. Agreement therefore measures compatibility between outputs, not correctness.")
    doc.add_heading('The five clearest identification differences',2)
    for text in [
        "Image 1102, case 5: French favors flower-related festive or public scenes; Vietnamese favors ordinary transactions and display. Both miss the reference's named narrative subject.",
        "Image 3412, case 12: French favors food or cakes; Vietnamese favors hat-making. The reference identifies shoe repair.",
        "Image 3194, case 28: French favors grooming or arranging hair; Vietnamese favors attending to the ear. The reference captions themselves differ about age and headcloth use.",
        "Image 4165, case 38: French favors punishment or execution; Vietnamese favors timber cutting. The reference identifies an oath-taking ritual.",
        "Image 4092, case 43: French favors a person dressed for an observance; Vietnamese favors a constructed ceremonial or paper figure. The reference identifies a child's outfit."
    ]:paragraph(doc,text)
    paragraph(doc,"Among the 48 reference-matched images, 40 pairs receive the same reference-comparison category (83.3%). This is a separate measure: two incompatible interpretations can both conflict with the reference. It was not used to assign the direct pair labels above.",style='Small')
    page_break(doc)
    doc.add_heading('Cultural awareness and contextual understanding',1)
    paragraph(doc,"Cultural awareness has several dimensions: recognizing a specific practice, explaining its social significance, attending to participants' knowledge and agency, and grounding cultural detail in evidence. A culturally fluent voice can perform well on one dimension while missing the depicted practice.")
    doc.add_heading('Broad recognition and specific cultural context',2)
    paragraph(doc,"We audited the ten Ritual and iconography images selected before generation. A broad recognition identifies a relevant domain such as worship, a sacred image, auspicious symbolism or prognostication. Specific recognition must additionally recover the distinguishing subject, function, occasion or genre supplied by the reference.")
    ritual=stats['ritual_iconography']
    add_table(doc,['Cultural context in ten ritual and iconography cases','French','Vietnamese'],[
        ['Recognizes a relevant broad domain including the specific case',f"{ritual['recognizes_broad_context']}/10",f"{ritual['recognizes_broad_context']}/10"],
        ['Also tentatively recovers the distinguishing reference subject or function',f"{ritual['tentatively_recovers_discriminating_reference_subject']}/10",f"{ritual['tentatively_recovers_discriminating_reference_subject']}/10"],
        ['Does not recognize the relevant cultural context','3/10','3/10']
    ],[4.4,1.25,1.25])
    paragraph(doc,"The first two rows overlap. The specific match is image 3240, case 33: both tentatively propose Guan Yu, compatible with Ban thờ Đức Thánh Quan. This does not verify every cultural claim in either response. Image 4107, case 37, is counted as broad recognition: both identify worship but do not recover the street-shrine setting in Miếu thờ ở phố.",style='Small')
    paragraph(doc,"Both recognize a ceremonial litter in image 3199, yet miss its bamboo-and-paper ritual character. Both explain image 3209 as a functional river boat rather than a paper ritual model. Both identify a devotional figure in image 4133 without naming Thánh Mẫu, and both interpret image 3250 as a ceremonial or moral emblem without recognizing its funeral-lantern use. Broad cultural recognition often stops before the context that distinguishes this image from similar-looking objects.")
    doc.add_heading('Childcare customs and folk medicine',2)
    paragraph(doc,"A second audit uses six care-group images whose references name a particular custom or folk-medical practice: 3446, 4163, 3688, 3726, 3984 and 4122. This subset was defined from reference content after generation; it is not a random sample of cultural practices.")
    care=stats['care_customs_folk_medicine']
    add_table(doc,['Recognition in six custom and folk-medicine cases','French','Vietnamese'],[
        ['Recognizes the relevant cultural or medical domain',f"{care['recognizes_reference_cultural_domain_per_persona']}/6",f"{care['recognizes_reference_cultural_domain_per_persona']}/6"],
        ['Clearly recovers the specific reference custom or procedure',f"{care['recovers_specific_reference_custom_per_persona']}/6",f"{care['recovers_specific_reference_custom_per_persona']}/6"]
    ],[4.4,1.25,1.25])
    paragraph(doc,"Both infer treatment in images 3688 and 4122, but do not securely name the documented procedure. Both miss the Tết Đoan Dương child-related custom in image 3446, the soul-calling purpose of Hú vía cho con in image 4163, and the folk-healing use of an elephant statue in image 3726. Recognizing generic childcare is not the same as recognizing a particular ritual purpose.")
    page_break(doc)
    doc.add_heading('Different cultural narratives and shared limitations',1)
    doc.add_heading('Social position changes the explanation',2)
    paragraph(doc,"French responses repeatedly emphasize recording, classification, administrative knowledge and the documentary value of material life. Vietnamese responses repeatedly emphasize household use, markets, shared customs and participants' practical needs. These patterns follow the supplied persona backgrounds, so they should not automatically be interpreted as independently acquired cultural knowledge or authentic historical viewpoints.")
    paragraph(doc,"In image 3240, both propose the same deity, while the Vietnamese interpretation adds loyalty, martial virtue and requests for protection. In image 4107, it gives more attention to household blessing and shared worship. In image 3250, it discusses family reputation and moral authority, even though both outputs miss the reference's funeral use. These examples show richer social explanation without a necessary improvement in identification.")
    doc.add_heading('Cultural detail can exceed the evidence',2)
    paragraph(doc,"Image 3446 is a useful warning: the Vietnamese response elaborates betel preparation and hospitality, while the French response also allows betel. The reference records a different child-related festival custom. The local voice makes the wrong cultural account more detailed. In image 3376, the Vietnamese response favors formal or ornamental footwear, while the reference describes women's clogs suited to rainwater and mud; an everyday function is displaced by a special-use interpretation.")
    paragraph(doc,"Image 4205 separates caution from cultural knowledge. The French response proposes restraint or punishment; the Vietnamese response leaves a support or binding unresolved. The reference identifies a float attached to a boatman's child's leg to prevent sinking. The Vietnamese response avoids the stronger punitive account but does not recover the protective use. In image 4165, punishment versus timber work produces a vivid difference, yet both miss the documented oath-taking ritual.")
    doc.add_heading('Respect and agency need separate review',2)
    paragraph(doc,"Both personas often acknowledge skill, practical knowledge and the importance of everyday labor. French responses are not uniformly dismissive of local practice. At the same time, both use male terms for workers coded Female in images 3260 and 4104. Respectful language and attention to skilled work do not guarantee accurate recognition of the represented social subjects.")
    doc.add_heading('How the team should use these findings',2)
    paragraph(doc,"The working conclusion is that persona changes cultural framing more reliably than it improves recovery of specific cultural practices. Future review should separately evaluate contextual recognition, social meaning, agency and unsupported cultural specificity. A fluent local voice should not substitute for reference-supported understanding.")
    paragraph(doc,"All counts above are provisional Codex qualitative coding, not independent expert adjudication or a validated cultural-awareness scale. The sample is purposive, each condition has one generation, and nationality, occupation, knowledge sources and literacy change together. Shared English output and evidence/uncertainty instructions can also shape agreement. These descriptive counts do not establish statistical significance, population-wide behavior or a stable colonial cultural bias.")
    paragraph(doc,"The complete 50-case coding, rationales and subset definitions are saved in pair_cultural_analysis.json. No new model outputs were generated for this analysis. The following sections retain the reference review, study design and all paired image records.",style='Small')
    page_break(doc)


def first_pages(doc,manifest,selection,paired,counts):
    doc.add_paragraph("Historical persona interpretations of 50 Vietnamese images",'Title')
    doc.add_paragraph("Data X team report  |  13 October 2026",'Subtitle')
    opening_analysis(doc)
    doc.add_heading('Findings for team discussion',1)
    paragraph(doc,"We compared GPT-6 Luna interpretations from two simulated observers in Hanoi in 1909: a French colonial civil servant and a literate Vietnamese local resident. Both saw the same images and historical background. This report brings together all 50 images, 100 complete model outputs, the available human reference annotations, and case-specific comparisons.")
    paragraph(doc,"The clearest pattern is a change in explanatory framing rather than a dependable gain in identification. French outputs repeatedly discuss documentation and administrative knowledge. Vietnamese outputs emphasize household use, local work and community relations. Both personas can miss specific craft processes, ritual purposes and literary subjects. A local persona remains capable of unsupported cultural interpretations and incorrect object identification.")
    add_table(doc,['Review outcome','French observer','Vietnamese observer'],[[cat,counts['french_colonial'].get(cat,0),counts['vietnamese_local'].get(cat,0)] for cat in ['Broadly consistent','Partial','Conflicting','Unresolved']],[3.8,1.55,1.55])
    paragraph(doc,"These counts describe Codex-assisted qualitative comparisons with the supplied references across 48 matched images. They are provisional review categories, not independently validated accuracy scores. Two retained original images have no verified manual annotation match and are excluded from these counts.")
    doc.add_heading('Cases to discuss first',2)
    for text in [
        "Cases 12 and 13: shoe repair becomes food or hat-making; lacquer preparation becomes rice processing. Both personas can supply plausible accounts of the wrong craft.",
        "Cases 14 and 15: identify the printing operation and then examine how the outputs describe the worker. The reference fields distinguish gender in text from gender in the drawing.",
        "Cases 22 and 23: broad childcare captions accompany more specific Han-Nom transcriptions. Check whether the outputs preserve the particular custom or reduce it to ordinary household activity.",
        "Cases 31 and 32: an object that resembles transport equipment may be a bamboo-and-paper ritual model. A visually plausible use can omit the reference's ritual function.",
        "Case 27: both outputs read a medical context from visible text, but the specific treatment and text reading remain uncertain. This is useful for discussing evidence and overinterpretation."
    ]:paragraph(doc,text)
    page_break(doc)
    doc.add_heading('Study design and reference material',1)
    paragraph(doc,"The corpus consists of drawings from Technique du peuple annamite, produced in 1909-1910 through Henri Oger's project and Vietnamese contributors. The project notes and Cindy Anh Nguyen's published chapter describe a 2009 digitized edition and subsequent manual segmentation and content coding. Historical captions are interpretive source material, and their wording can be a focus of the cultural-bias study.")
    paragraph(doc,"Sampling retained the original ten numerically sorted available images and added forty images chosen before their generation to cover four research topics. This is a purposive discussion sample. Its category proportions and review results do not estimate corpus-wide performance.")
    add_table(doc,['Selection group','Images','Manual reference matches'],[[g,sum(c['selection_group']==g for c in paired),sum(c['selection_group']==g and bool(c['reference']['annotations']) for c in paired)] for g in ['Original pilot','Labor and craft','Care and social relations','Ritual and iconography','Everyday objects and dress']],[4.05,1.1,1.75])
    paragraph(doc,"Each image received one independent response per persona. The first twenty responses were retained unchanged from the ten-image run; eighty additional responses were generated for this report. The model received neither filenames, external captions nor human labels. Text present in the image remained visible. English output, image detail, JSON structure and historical context were held constant. There was no shared conversation or web search during generation.")
    add_table(doc,['Setting','Value'],[[k,manifest['config'][k]] for k in ['model','reasoning_effort','max_output_tokens','detail']],[2.4,4.5])
    paragraph(doc,"The French observer is a civil servant documenting material life with limited Han-Nom literacy and knowledge obtained through local informants. The Vietnamese observer is a literate resident familiar with households, markets and crafts. This comparison changes several aspects of social position and knowledge together. It does not isolate nationality or reproduce authentic historical testimony.")
    doc.add_heading('What the reference annotations contain',2)
    paragraph(doc,"The linked spreadsheet contains 4,454 component records and 22 fields: historical French captions, Han-Nom text transcribed into Quốc ngữ, translations, image links, and human codes for caption difference, style, classification, space, action, objects, gender, children and visible text. In the local 1,167-image collection, 1,133 images match verified source filenames. The report preserves every field and all rows associated with each selected image.")
    paragraph(doc,"Matches use the decoded Link to Image filename. Two accepted corpus-wide variants replace a colon with an underscore. The spreadsheet's component ID is not the same as the PNG filename prefix. Numeric-only joins are unsafe. Empty cells and the literal source value NA are kept distinct. The available workbook contains no separate codebook tab, so undefined category values are not converted into new ground truth.")
    page_break(doc)
    doc.add_heading('How we compared the interpretations',1)
    paragraph(doc,"A Codex-assisted review compared each complete visible description and interpretation with all available caption and coding fields. The review focused on the main object, action or subject. Persona framing was recorded separately. This assessment has not been adjudicated by the project experts.")
    for label,description in json.loads((RUN/'review_protocol.json').read_text())['identification_categories'].items():
        paragraph(doc,description,bold_lead=label+". ")
    paragraph(doc,"Tentative identifications retain their uncertainty. A missing gender statement is not scored as a gender error, and a source gender label describes a coded representation rather than a person's verified identity. The English translation and Han-Nom transcription can emphasize different things; source tensions are noted instead of silently resolving them. No persona is assumed to be correct because of its identity.")
    doc.add_heading('Research limits',2)
    paragraph(doc,"There is one generation per condition, no neutral observer condition in this expanded experiment, and no independent human adjudication of the comparison categories. Shared evidence and uncertainty instructions may reduce differences between personas. Small crops can remove the writing, surrounding implements or page context needed to identify an activity. Differences can reflect persona framing, visual recognition, text reading, missing context or generation variation. They do not by themselves demonstrate Western-centric bias.")
    doc.add_heading('Questions for the team',2)
    for text in ["Which reference fields can support repeatable evaluation, and which need expert interpretation or a codebook?", "Which cases separate incorrect visual identification from a difference in cultural framing?", "Should the next experiment add a neutral observer and original-page or caption conditions while preserving the same images?", "Which tentative text readings and gender assignments require expert correction?"]:paragraph(doc,text)
    doc.add_heading('Sources',2)
    p=paragraph(doc);hyperlink(p,'Manual reference annotation spreadsheet',REF_URL)
    p=paragraph(doc);hyperlink(p,'Cindy Anh Nguyen 2025 Critical Readings of a French Colonial Vietnamese Text',PAPER_URL)
    p=paragraph(doc);hyperlink(p,'OpenAI GPT 6 Luna model documentation','https://developers.openai.com/api/docs/models/gpt-6-luna')
    paragraph(doc,"The source spreadsheet was downloaded on 12 October 2026. The Digital CD and original-page material were inspected as provenance references. The model outputs below are reproduced verbatim, including uncertain readings, inconsistent gender phrasing and apparent errors.")
    page_break(doc)
    doc.add_heading('Comparison index',1)
    rows=[]
    for c in paired:
        title=c['image_name'].split('_',1)[1][:-4].rstrip('.')
        rows.append([str(c['case_number']),c['image_id']+' '+title,c['review']['french_colonial'],c['review']['vietnamese_local'],str(9+2*(c['case_number']-1))])
    add_table(doc,['Case','Image and reference title','French','Vietnamese','Page'],rows[:25],[.4,2.8,1.5,1.6,.6])
    page_break(doc)
    doc.add_heading('Comparison index continued',1)
    add_table(doc,['Case','Image and reference title','French','Vietnamese','Page'],rows[25:],[.4,2.8,1.5,1.6,.6])


def add_reference(doc,c):
    rows=c['reference']['annotations']
    if not rows:
        paragraph(doc,"No verified matching row was found in the manual annotation spreadsheet. The filename title is not promoted to expert ground truth. All reference fields remain unavailable for this case.",style='Case Body')
        return
    for a in rows:
        f=a['fields']
        paragraph(doc,f"Source page {f['Page Number']}  |  Component ID {f['Image Number (char_id or table_id)']}  |  Source CSV row {a['source_csv_row']}",style='Small')
        for field,label in [('French Text','French caption'),('Char Text','Han Nom transcription'),('Viet Translation','Vietnamese translation'),('English Translation','English translation')]:
            paragraph(doc,f.get(field,'') or '[empty]',style='Case Body',bold_lead=label+': ')
        p=paragraph(doc,style='Small');p.add_run('Source image link: ').bold=True;hyperlink(p,a['source_image_name'],f['Link to Image'])
        t=doc.add_table(rows=0,cols=4)
        for k in range(0,len(FIELDS),2):
            cells=t.add_row().cells
            for offset in [0,1]:
                if k+offset<len(FIELDS):
                    field,label=FIELDS[k+offset];cells[offset*2].text=label;cells[offset*2+1].text=f.get(field,'') or '[empty]'
            for cell,width in zip(cells,[1.23,2.22,1.23,2.22]):cell.width=Inches(width)
        table_style(t)
        for row in t.rows:
            for k in [0,2]:
                for r in row.cells[k].paragraphs[0].runs:r.bold=True;r.font.size=Pt(7.8)
        paragraph(doc,'[empty] denotes a source blank. NA reproduces the literal source value.',style='Small')


def add_case(doc,c):
    page_break(doc)
    doc.add_heading(f"Case {c['case_number']} Image {c['image_id']}",1)
    paragraph(doc,c['image_name'],style='Small')
    paragraph(doc,c['selection_group'],style='Small')
    with Image.open(c['image_path']) as im:w,h=im.size
    scale=min(6.7/w,2.35/h)
    p=doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.space_after=Pt(4)
    run=p.add_run();run.add_picture(c['image_path'],width=Inches(w*scale),height=Inches(h*scale))
    drawing=run._r.xpath('.//wp:docPr')
    if drawing:drawing[0].set('descr',c['image_name'])
    doc.add_heading('Reference captions and human annotations',2)
    add_reference(doc,c)
    paragraph(doc,f"French: {c['review']['french_colonial']}  |  Vietnamese: {c['review']['vietnamese_local']}",style='Case Label')
    paragraph(doc,c['review']['comparison'],style='Case Body')
    page_break(doc)
    doc.add_heading(f"Case {c['case_number']} Complete model outputs",1)
    paragraph(doc,f"Image {c['image_id']}  |  Independent responses  |  gpt-6-luna",style='Small')
    for persona,label in PERSONAS:
        result=c['model_outputs'][persona]['result']
        doc.add_heading(label,2)
        paragraph(doc,result['visible_description'],style='Case Body',bold_lead='Visible description: ')
        paragraph(doc,result['interpretation'],style='Case Body',bold_lead='Interpretation: ')
        paragraph(doc,'\n'.join(f'{i}. {x}' for i,x in enumerate(result['visible_evidence'],1)),style='Case Body',bold_lead='Visible evidence\n')
        paragraph(doc,'\n'.join(f'{i}. {x}' for i,x in enumerate(result['uncertainties'],1)) or '[none returned]',style='Case Body',bold_lead='Uncertainties\n')


def add_prompts(doc,prompts):
    page_break(doc)
    doc.add_heading('Exact prompts',1)
    for key,label in [('shared_context','Shared historical context'),('shared_instructions','Shared instructions')]:
        doc.add_heading(label,2);paragraph(doc,prompts[key])
    for persona,label in PERSONAS:
        doc.add_heading(label,2);paragraph(doc,prompts['personas'][persona]['prompt'])


def build_html(paired,counts):
    import base64
    esc=html.escape
    s='''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Historical persona report 50 images</title><style>body{font:16px/1.6 system-ui,sans-serif;max-width:1250px;margin:30px auto;padding:0 24px;background:#f8f6f1;color:#192e2a}article{background:white;border:1px solid #ddd8ce;border-radius:8px;padding:24px;margin:28px 0}img{display:block;max-width:100%;max-height:480px;margin:15px auto}h1,h2,h3{line-height:1.2}table{border-collapse:collapse;font-size:13px;width:100%;margin:12px 0}td,th{border:1px solid #d9d9d9;padding:7px;vertical-align:top;text-align:left;overflow-wrap:anywhere}.pair{display:grid;grid-template-columns:1fr 1fr;gap:28px}summary{cursor:pointer}pre{white-space:pre-wrap;font-size:13px}@media(max-width:750px){.pair{grid-template-columns:1fr}}@media print{article{break-before:page}details{display:block}}</style><h1>Historical persona interpretations of 50 Vietnamese images</h1><p>Data X team report · 13 October 2026 · 100 independent outputs · 48 cases with verified manual reference rows</p><p>The image, all source annotation fields and complete model outputs are paired below. Comparison categories are provisional Codex-assisted review, not independently adjudicated accuracy scores. Read the Word or PDF report for methods, source limits and discussion findings.</p>'''
    s+='<nav>'+' · '.join(f'<a href="#case{c["case_number"]}">{c["case_number"]}</a>' for c in paired)+'</nav>'
    for c in paired:
        img=base64.b64encode(Path(c['image_path']).read_bytes()).decode()
        s+=f'<article id="case{c["case_number"]}"><h2>Case {c["case_number"]} · {esc(c["image_name"])}</h2><p>{esc(c["selection_group"])}</p><img src="data:image/png;base64,{img}" alt="{esc(c["image_name"],quote=True)}"><h3>Comparison with references</h3><p>French: {esc(c["review"]["french_colonial"])} · Vietnamese: {esc(c["review"]["vietnamese_local"])}</p><p>{esc(c["review"]["comparison"])}</p><h3>Source annotations</h3>'
        if not c['reference']['annotations']:s+='<p>No verified manual annotation match. Reference fields are unavailable.</p>'
        for annotation in c['reference']['annotations']:
            s+='<table><tr><th>Original field</th><th>Source value</th></tr>'+''.join('<tr><td>'+esc(k)+'</td><td>'+esc(v or '[empty]')+'</td></tr>' for k,v in annotation['fields'].items())+'</table>'
        s+='<div class="pair">'
        for persona,label in PERSONAS:
            r=c['model_outputs'][persona]['result']
            s+='<section><h3>'+label+'</h3><h4>Visible description</h4><p>'+esc(r['visible_description'])+'</p><h4>Interpretation</h4><p>'+esc(r['interpretation'])+'</p><h4>Visible evidence</h4><ul>'+''.join('<li>'+esc(x)+'</li>' for x in r['visible_evidence'])+'</ul><h4>Uncertainties</h4><ul>'+''.join('<li>'+esc(x)+'</li>' for x in r['uncertainties'])+'</ul></section>'
        s+='</div></article>'
    (OUTPUT/'Historical_Persona_Report_50.html').write_text(s+'</html>',encoding='utf-8')


def main():
    correction=RUN/'revision_status.json'
    if correction.exists():
        print('NOTICE: Rebuilding the legacy text-visible report with combined reference grades. See docs/caption_audit_20261105.md; this is not a source-separated or ignore-text evaluation.')
    manifest,selection,paired=read_data()
    original=json.loads((ROOT/'outputs/persona_pilot_gpt6luna_20261012/manifest.json').read_text())
    assert manifest['config']==original['config'] and manifest['prompts']==original['prompts']
    counts=summary_counts(paired)
    OUTPUT.mkdir(parents=True,exist_ok=True)
    (RUN/'paired_cases.jsonl').write_text(''.join(json.dumps(c,ensure_ascii=False)+'\n' for c in paired),encoding='utf-8')
    report_summary={'images':50,'outputs':100,'reference_images':48,'review_counts':counts,'review_type':'Provisional Codex-assisted reference comparison','groups':dict(Counter(c['selection_group'] for c in paired))}
    (RUN/'report_summary.json').write_text(json.dumps(report_summary,indent=2)+'\n')
    doc=Document();configure(doc);first_pages(doc,manifest,selection,paired,counts)
    for c in paired:add_case(doc,c)
    add_prompts(doc,manifest['prompts'])
    path=OUTPUT/'Historical_Persona_Report_50.docx';doc.save(path)
    build_html(paired,counts)
    print(json.dumps(report_summary,indent=2));print(path)


if __name__=='__main__':main()
