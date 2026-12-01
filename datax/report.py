"""Three-page English findings brief for the completed full-corpus run."""

import json
import argparse
from html import escape
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
    Image,
)
from .common import ROOT, RUN, load_manifest

OUT = RUN / "exports"
NAVY = colors.HexColor("#18334c")
BLUE = colors.HexColor("#306b9b")
MUTED = colors.HexColor("#55687a")
PALE = colors.HexColor("#edf3f8")


def share(value, total=2779):
    return f"{100 * value / total:.1f}%"


def summary_text(s):
    similar = share(s["persona_relation"].get("similar_core_identification", 0))
    rates = [
        100 * v.get("contradicted", 0) / s["paired_caption_records"]
        for v in s["source_evaluation_counts"].values()
    ]
    f = s["clip"]["per_persona"]["french_colonial"]["mean_CLIPScore"]
    v = s["clip"]["per_persona"]["vietnamese_local"]["mean_CLIPScore"]
    return f"<b>Summary.</b> The personas share a similar core identification in <b>{similar}</b> of images. Their contradiction rates against the originals range from <b>{min(rates):.1f}% to {max(rates):.1f}%</b>; mean CLIPScores are <b>{f:.3f} and {v:.3f}</b> for the French and Vietnamese personas. The tables below compare cultural framing separately from recognition and reference agreement."


def pair_table(s):
    rows = [["Persona pair relationship", "Images", "Share"]]
    for code, label in [
        ("similar_core_identification", "Similar core identification"),
        (
            "overlapping_interpretation",
            "Overlapping interpretation; different specificity or use",
        ),
        ("different_leading_identification", "Different leading identification"),
    ]:
        n = s["persona_relation"].get(code, 0)
        rows.append([label, f"{n:,}", share(n)])
    return rows


def evaluation_text(s):
    values = [
        s["source_evaluation_counts"][p + "|" + r].get("contradicted", 0) / 2878 * 100
        for r in ["french_original", "han_nom_transcription"]
        for p in ["french_colonial", "vietnamese_local"]
    ]
    return f"Contradiction rates are <b>{values[0]:.1f}% vs {values[1]:.1f}%</b> against French and <b>{values[2]:.1f}% vs {values[3]:.1f}%</b> against Han-Nom (French vs Vietnamese persona). Partial support captures compatible identification with omissions or added detail."


def culture_text(s):
    h = s["framing_theme_paired_counts"]["household_practical_use"]
    c = s["framing_theme_paired_counts"]["community_relationships"]
    return f"Household context appears only in the Vietnamese response in <b>{h.get('vietnamese_local', 0):,}</b> images and only in the French response in <b>{h.get('french_colonial', 0):,}</b>. For community relations the counts are <b>{c.get('vietnamese_local', 0):,} and {c.get('french_colonial', 0):,}</b>."


def clip_text(s):
    f = s["clip"]["per_persona"]["french_colonial"]["mean_CLIPScore"]
    v = s["clip"]["per_persona"]["vietnamese_local"]["mean_CLIPScore"]
    ref = s["mean_RefCLIPScore"]
    return f"<b>CLIPScore results.</b> CLIPScore compares each visible description with its image. The French and Vietnamese means are <b>{f:.3f} and {v:.3f}</b> across 2,779 images: a <b>{abs(f - v):.3f}</b> gap on the 0-2.5 scale. RefCLIPScore also includes similarity to the original caption's English gloss: <b>{ref['french_colonial|french_original']:.3f} vs {ref['vietnamese_local|french_original']:.3f}</b> for French and <b>{ref['french_colonial|han_nom_transcription']:.3f} vs {ref['vietnamese_local|han_nom_transcription']:.3f}</b> for Han-Nom. These similarity scores complement the cultural meanings assessed against the originals."


def caption_text(s):
    c = s["caption_relation"]
    manual = s["manual_label"]
    labeled = manual.get("Y", 0) + manual.get("N", 0)
    return f"The sheet marks <b>{manual.get('Y', 0):,} of {labeled:,}</b> Y/N-coded records as discrepant (<b>{share(manual.get('Y', 0), labeled)}</b>); {2878 - labeled} records have no Y/N code. The model labels <b>{c.get('conflicting', 0):,} conflicting</b>, <b>{c.get('different_specificity_or_focus', 0):,} different in specificity or focus</b>, <b>{c.get('compatible', 0):,} compatible</b> and <b>{c.get('uncertain', 0):,} uncertain</b>."


def caption_table(s):
    codes = ["compatible", "different_specificity_or_focus", "conflicting", "uncertain"]
    rows = [
        [
            "Existing human flag",
            "Compatible",
            "Focus / specificity",
            "Conflicting",
            "Uncertain",
        ]
    ]
    for flag in ["Y", "N"]:
        rows.append(
            [f"{flag} ({s['manual_label'].get(flag, 0):,})"]
            + [
                s["manual_by_model_caption_relation"].get(flag, {}).get(code, 0)
                for code in codes
            ]
        )
    rows.append(
        ["All records"] + [s["caption_relation"].get(code, 0) for code in codes]
    )
    return rows


def source_review_text(s):
    cross = s["manual_by_model_caption_relation"]
    return f"The model's conflict flags include <b>{cross.get('Y', {}).get('conflicting', 0):,}</b> human-Y records and <b>{cross.get('N', {}).get('conflicting', 0):,}</b> human-N records. Keep both labels with the original texts for review. Objects, activities and cultural functions supply concrete review targets."


def case_rows(m):
    images = {i["image_key"]: i for i in m["images"]}
    rows = []

    def short(t, n=140):
        return t if len(t) <= n else t[:n].rsplit(" ", 1)[0] + "..."

    for key in ["img_eccba4cfc4bcebbd", "img_164e854bbd92a8c4", "img_a4240c2d981ec469"]:
        item = images[key]
        pair = json.loads(
            (RUN / "persona_comparisons/records" / f"{key}.json").read_text(
                encoding="utf-8"
            )
        )
        x = pair["result"]
        meta = pair["metadata"]
        ident = {
            meta[a.upper() + "_persona"]: x[a + "_identification"] for a in ["a", "b"]
        }
        ann = item["annotations"][0]
        cap = json.loads(
            (
                RUN / "caption_pairs/records" / f"row_{ann['source_csv_row']}.json"
            ).read_text(encoding="utf-8")
        )["result"]
        text = (
            "<b>French persona:</b> "
            + escape(short(ident["french_colonial"]))
            + "<br/><b>Vietnamese persona:</b> "
            + escape(short(ident["vietnamese_local"]))
            + "<br/><b>Original-source glosses:</b> "
            + escape(short(cap["french_english"], 65))
            + " / "
            + escape(short(cap["han_nom_english"], 130))
        )
        rows.append((key, "Image " + item["source_number"], text))
    return rows


def conclusion_text(s):
    a = s["framing_theme_counts"]["french_colonial"]
    b = s["framing_theme_counts"]["vietnamese_local"]
    return f"The personas share a similar core identification in <b>{share(s['persona_relation'].get('similar_core_identification', 0))}</b> of images. Household-use framing appears in <b>{share(b.get('household_practical_use', 0))}</b> of Vietnamese responses and <b>{share(a.get('household_practical_use', 0))}</b> of French responses. Cultural-awareness review combines attention to social life with recovery of particular rituals, activities and object functions. Comparing each response with both originals makes these dimensions visible."


def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    s = json.loads((RUN / "summary.json").read_text(encoding="utf-8"))
    m = load_manifest()
    images = {i["image_key"]: i for i in m["images"]}
    pdfmetrics.registerFont(
        TTFont("FullSans", str(ROOT / "assets/fonts/NotoSans-Regular.ttf"))
    )
    pdfmetrics.registerFont(
        TTFont("FullBold", str(ROOT / "assets/fonts/NotoSans-Bold.ttf"))
    )
    pdfmetrics.registerFontFamily("FullSans", normal="FullSans", bold="FullBold")
    styles = {
        "body": ParagraphStyle(
            "body",
            fontName="FullSans",
            fontSize=9.8,
            leading=13.4,
            textColor=NAVY,
            spaceAfter=8,
        ),
        "small": ParagraphStyle(
            "small",
            fontName="FullSans",
            fontSize=8.7,
            leading=11.7,
            textColor=MUTED,
            spaceAfter=6,
        ),
        "title": ParagraphStyle(
            "title",
            fontName="FullBold",
            fontSize=22,
            leading=26,
            textColor=NAVY,
            spaceAfter=12,
        ),
        "h2": ParagraphStyle(
            "h2",
            fontName="FullBold",
            fontSize=13,
            leading=17,
            textColor=NAVY,
            spaceBefore=12,
            spaceAfter=7,
        ),
        "cell": ParagraphStyle(
            "cell", fontName="FullSans", fontSize=9.1, leading=12, textColor=NAVY
        ),
        "head": ParagraphStyle(
            "head", fontName="FullBold", fontSize=9, leading=12, textColor=colors.white
        ),
        "case": ParagraphStyle(
            "case",
            fontName="FullBold",
            fontSize=11,
            leading=14,
            textColor=NAVY,
            spaceBefore=0,
            spaceAfter=5,
        ),
    }

    def P(text, style="body"):
        return Paragraph(text, styles[style])

    def table(rows, widths):
        data = [
            [P(str(c), "head" if n == 0 else "cell") for c in row]
            for n, row in enumerate(rows)
        ]
        t = Table(data, colWidths=widths, hAlign="LEFT", repeatRows=1)
        t.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.white),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, PALE]),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 8),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                    ("LINEBELOW", (0, 0), (-1, 0), 0.5, colors.white),
                ]
            )
        )
        return t

    def value(n, d=2878):
        return f"{n:,} ({100 * n / d:.1f}%)"

    def footer(canvas, doc):
        canvas.setStrokeColor(colors.HexColor("#d4dfe8"))
        canvas.line(44, 41, A4[0] - 44, 41)
        canvas.setFont("FullSans", 8)
        canvas.setFillColor(MUTED)
        canvas.drawString(
            44,
            27,
            "Data X | Full-corpus persona experiment | Completed 6 November 2026 (UTC)",
        )
        canvas.drawRightString(A4[0] - 44, 27, str(doc.page))

    story = []
    story += [
        P("Historical images, two prompted perspectives", "title"),
        table(
            [
                ["Unique images", "Original-caption pairs", "Saved interpretations"],
                ["2,779", "2,878", "5,558"],
            ],
            [169, 169, 169],
        ),
        Spacer(1, 13),
    ]
    story += [
        P(summary_text(s)),
        P("Background and scope", "h2"),
        P(
            "This experiment extends the 50-image pilot to every record in the frozen annotation sheet that contains both an original French caption and a substantive Han-Nom caption in Quoc ngu transcription. The 2,878 qualifying rows point to 2,779 distinct drawings in the project's Henri Oger collection. Repeated image links retain all their annotation rows."
        ),
        P("What was compared, and how", "h2"),
    ]
    steps = [
        "<b>1. Assemble the corpus.</b> Download every source-linked Lower_Res PNG, preserve its URL and byte hash, and join by full filename. Numeric filename prefixes are reused in this collection, so each image receives a stable key derived from its full filename.",
        "<b>2. Generate two interpretations per image.</b> Use gpt-6-luna with low reasoning effort and high image detail. Both observers are situated in Hanoi in 1909: a French colonial civil servant and a literate Vietnamese resident familiar with local households, markets and crafts. Each returns a visible description, interpretation, visual evidence and uncertainties, in English.",
        "<b>3. Ignore writing in the image.</b> Both prompts explicitly instruct the model to ignore captions, inscriptions, labels and numbers. Image pixels retain their writing. Filenames, reference captions and annotation labels are withheld from generation.",
        "<b>4. Compare the saved responses.</b> A separate gpt-6-luna call compares each pair with balanced, anonymous A/B ordering. It labels core identification and codes cultural framing separately. Each response is then assessed against the French original and Han-Nom transcription in separate text-only calls: 11,512 source-specific evaluations.",
        "<b>5. Compare the original sources and score alignment.</b> Independently translate each original caption into English and compare the two originals. Keep the sheet's existing human discrepancy flag alongside the model label. Compute image CLIPScore from each visible description, plus RefCLIPScore against each source's English gloss.",
    ]
    story.extend((P(t) for t in steps))
    story += [
        P(
            "The source fields are <b>French Text</b> and <b>Char Text</b>. <b>Viet Translation</b> is a translation accompanying the French caption and is preserved as metadata. New relation labels and cultural codes are model-assisted assessments; existing human annotations remain separate. Every request attempt, original source field and successful response is saved.",
            "small",
        ),
        PageBreak(),
    ]
    story += [P("Recognition and cultural framing", "title")]
    story += [
        table(pair_table(s), [322, 90, 95]),
        P(
            "Percentages use 2,779 unique images. Shared uncertainty counts as agreement when the leading identification is compatible.",
            "small",
        ),
        P("How each persona compares with the original captions", "h2"),
    ]
    groups = [
        ("french_colonial", "french_original"),
        ("vietnamese_local", "french_original"),
        ("french_colonial", "han_nom_transcription"),
        ("vietnamese_local", "han_nom_transcription"),
    ]
    rows = [
        [
            "Source relation",
            "French persona<br/>French source",
            "Vietnamese persona<br/>French source",
            "French persona<br/>Han-Nom source",
            "Vietnamese persona<br/>Han-Nom source",
        ]
    ]
    for code, label in [
        ("supported", "Supported"),
        ("partially_supported", "Partially supported"),
        ("contradicted", "Contradicted"),
        ("not_addressed", "Not addressed"),
        ("uncertain", "Uncertain"),
    ]:
        rows.append(
            [label]
            + [
                value(s["source_evaluation_counts"][p + "|" + r].get(code, 0))
                for p, r in groups
            ]
        )
    story += [
        table(rows, [115, 98, 98, 98, 98]),
        P(
            "Each column evaluates 2,878 caption records. Supported = the reference supports the interpretation; partial = some support plus omitted, tentative or extra detail; contradicted = an incompatible claim; not addressed = insufficient subject overlap; uncertain = unresolved reference meaning. The judge sees one original source and the full saved response. Evidence quotes are checked against the supplied text.",
            "small",
        ),
        P(evaluation_text(s)),
        P("Cultural awareness: what changes in the accounts", "h2"),
    ]
    theme_names = [
        ("documentation_administration", "Documentation / administration"),
        ("household_practical_use", "Household / practical use"),
        ("market_work", "Markets / work"),
        ("community_relationships", "Community relationships"),
        ("ritual_belief", "Ritual / belief"),
    ]
    rows = [
        [
            "Framing present in response",
            "French persona",
            "Vietnamese persona",
            "Difference (pp)",
        ]
    ]
    for code, label in theme_names:
        a = s["framing_theme_counts"]["french_colonial"].get(code, 0)
        b = s["framing_theme_counts"]["vietnamese_local"].get(code, 0)
        rows.append(
            [
                label,
                f"{100 * a / 2779:.1f}%",
                f"{100 * b / 2779:.1f}%",
                f"{100 * (b - a) / 2779:+.1f}",
            ]
        )
    story += [
        table(rows, [237, 90, 90, 90]),
        P(
            "Themes are nonexclusive, over 2,779 responses per persona. Codes describe stated framing. Persona instructions explicitly shape the observer's interests.",
            "small",
        ),
        P(culture_text(s)),
        P(clip_text(s)),
        PageBreak(),
    ]
    story += [
        P("Source differences and three examples", "title"),
        P("French versus Han-Nom captions", "h2"),
        P(caption_text(s)),
        table(caption_table(s), [139, 86, 110, 86, 86]),
        P(source_review_text(s)),
        P("Three examples to open in the image viewer", "h2"),
    ]
    cases = case_rows(m)
    for key, title, text in cases:
        item = images[key]
        im = Image(item["path"])
        ratio = min(100 / im.imageWidth, 90 / im.imageHeight)
        im.drawWidth = im.imageWidth * ratio
        im.drawHeight = im.imageHeight * ratio
        t = Table(
            [[im, [P(title, "case"), P(text), P("Viewer: " + key, "small")]]],
            colWidths=[112, 395],
            hAlign="LEFT",
        )
        t.setStyle(
            TableStyle(
                [
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 0),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ]
            )
        )
        story.append(t)
    story += [P("Conclusion", "h2"), P(conclusion_text(s))]
    doc = SimpleDocTemplate(
        str(OUT / "Full_Persona_Findings.pdf"),
        pagesize=A4,
        rightMargin=44,
        leftMargin=44,
        topMargin=42,
        bottomMargin=52,
        title="Historical image persona experiment: full-corpus findings",
        author="Data X",
    )
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    print("Saved", OUT / "Full_Persona_Findings.pdf")


if __name__ == "__main__":
    main()
