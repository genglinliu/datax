"""Join every full-run record without collapsing duplicate annotation rows."""

from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean
import argparse
import base64
import csv
import hashlib
import html
import json
from .common import RUN, load_manifest

OUT = RUN / "exports"
PERSONAS = ["french_colonial", "vietnamese_local"]
ROLES = ["french_original", "han_nom_transcription"]
LABELS = {
    "french_colonial": "French colonial persona",
    "vietnamese_local": "Vietnamese local persona",
    "french_original": "Original French caption",
    "han_nom_transcription": "Han-Nom caption (Quoc ngu transcription)",
}
FRENCH = "French Text"
NOM = "Char Text"
DIFF = "1. Difference in French and Character caption"


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def record(stage, name):
    path = RUN / stage / "records" / (name + ".json")
    r = load(path)
    assert r["success"], str(path)
    assert (
        r["requested_model"] == "gpt-6-luna"
        and r["raw_response"]["status"] == "completed"
    )
    return r


def jl(path):
    return [json.loads(s) for s in path.read_text(encoding="utf-8").splitlines()]


def esc(s):
    return html.escape(str(s))


def human(s):
    return s.replace("_", " ")


def pct(n, d):
    return round(100 * n / d, 3)


def flat(x):
    return "\n".join(
        (s for v in x.values() for s in (v if isinstance(v, list) else [v]))
    )


CSS = "body{font:16px/1.55 system-ui,sans-serif;color:#192c40;background:#f5f7fa;margin:0}main{max-width:1120px;margin:auto;padding:32px}h1{line-height:1.2}h2{margin-top:30px}h3{margin:8px 0}a{color:#155a92}article,.card{background:white;border:1px solid #dce3eb;border-radius:10px;padding:20px;margin:16px 0}.grid{display:grid;grid-template-columns:1fr 1fr;gap:18px}.grid .card{margin:0}img{display:block;max-width:100%;max-height:680px;margin:auto}.muted{color:#566679;font-size:14px}.tag{display:inline-block;background:#eaf0f7;padding:3px 8px;border-radius:5px;margin:3px;font-size:13px}blockquote{margin:10px 0;border-left:3px solid #b9c9da;padding-left:12px}details{margin:10px 0}table{border-collapse:collapse;width:100%}td,th{text-align:left;vertical-align:top;padding:8px;border-bottom:1px solid #e3e7eb;overflow-wrap:anywhere}input,select,button{font:inherit;padding:8px;margin:4px}nav{display:flex;gap:18px}p{overflow-wrap:anywhere}@media(max-width:760px){main{padding:16px}.grid{grid-template-columns:1fr}}"


def document(title, body, script=""):
    return (
        '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'
        + esc(title)
        + "</title><style>"
        + CSS
        + "</style><main>"
        + body
        + "</main>"
        + script
        + "</html>"
    )


def response_html(r):
    return "".join(
        (
            "<h3>"
            + esc(human(k).capitalize())
            + "</h3>"
            + (
                "<ul>" + "".join(("<li>" + esc(s) + "</li>" for s in v)) + "</ul>"
                if isinstance(v, list)
                else "<p>" + esc(v) + "</p>"
            )
            for k, v in r.items()
        )
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--include-raw-jsonl",
        action="store_true",
        help="Also write the large full-record JSONL archive.",
    )
    args = parser.parse_args()
    OUT.mkdir(exist_ok=True)
    (OUT / "cases").mkdir(exist_ok=True)
    (OUT / "annotations").mkdir(exist_ok=True)
    m = load_manifest()
    images = m["images"]
    assert len(images) == 2779
    clip = {(r["image_key"], r["persona_id"]): r for r in jl(RUN / "clip/scores.jsonl")}
    refclip = {
        (r["image_key"], r["persona_id"], r["source_csv_row"], r["reference_role"]): r
        for r in jl(RUN / "clip/reference_scores.jsonl")
    }
    counts = defaultdict(Counter)
    themes = defaultdict(Counter)
    theme_pairs = defaultdict(Counter)
    evalcounts = defaultdict(Counter)
    evaltypes = defaultdict(Counter)
    captiontypes = Counter()
    cross = defaultdict(Counter)
    source_contradictions = defaultdict(Counter)
    paired_differences = defaultdict(Counter)
    pair_rows = []
    image_rows = []
    allcases = []
    index = []
    examples = []
    for item in images:
        key = item["image_key"]
        image_record = load(RUN / "image_records" / f"{key}.json")
        assert (
            image_record["sha256"]
            == hashlib.sha256(Path(item["path"]).read_bytes()).hexdigest()
        )
        gen = {p: record("generation", key + "_" + p) for p in PERSONAS}
        assert all(
            (
                g["metadata"]["image_sha256"] == image_record["sha256"]
                for g in gen.values()
            )
        )
        pair = record("persona_comparisons", key)
        pr = pair["result"]
        counts["persona_relation"][pr["pair_relation"]] += 1
        persona_themes = {
            pair["metadata"][a.upper() + "_persona"]: set(pr[a + "_framing_themes"])
            for a in ["a", "b"]
        }
        for p in PERSONAS:
            themes[p].update(persona_themes[p])
        for theme in set.union(*persona_themes.values()):
            theme_pairs[theme][
                "both"
                if all((theme in persona_themes[p] for p in PERSONAS))
                else next((p for p in PERSONAS if theme in persona_themes[p]))
            ] += 1
        for a in ["a", "b"]:
            assert pr[a + "_evidence_quote"] in flat(
                gen[pair["metadata"][a.upper() + "_persona"]]["result"]
            )
        case = {
            "image": item,
            "provenance": image_record,
            "generation": gen,
            "persona_comparison": pair,
            "caption_records": [],
            "clip": {p: clip[key, p] for p in PERSONAS},
        }
        for ann in item["annotations"]:
            row = ann["source_csv_row"]
            fields = ann["fields"]
            caption = record("caption_pairs", "row_" + str(row))
            cr = caption["result"]
            assert (
                caption["metadata"]["french_original"] == fields[FRENCH]
                and caption["metadata"]["han_nom_transcription"] == fields[NOM]
            )
            for f, s in [
                ("french_quote", fields[FRENCH]),
                ("han_nom_quote", fields[NOM]),
            ]:
                assert not cr[f] or cr[f] in s
            counts["caption_relation"][cr["caption_relation"]] += 1
            counts["manual_label"][fields[DIFF]] += 1
            captiontypes.update(set(cr["difference_types"]))
            cross[fields[DIFF]][cr["caption_relation"]] += 1
            evaluations = {}
            refs = {}
            out = {
                "source_csv_row": row,
                "image_key": key,
                "source_number": item["source_number"],
                "source_image_name": item["source_image_name"],
                "case_link": "cases/" + key + ".html",
                "original_image_url": item["source_url"],
                "local_image_path": item["path"],
                "image_sha256": image_record["sha256"],
                "original_annotation_link": "annotations/row_" + str(row) + ".json",
                "french_original": fields[FRENCH],
                "han_nom_transcription": fields[NOM],
                "manual_discrepancy_label": fields[DIFF],
                **{"caption_" + k: v for k, v in cr.items()},
                "persona_relation": pr["pair_relation"],
                "identification_comparison": pr["identification_comparison"],
                "cultural_framing_comparison": pr["cultural_framing_comparison"],
                "caption_analysis_record": str(
                    RUN / "caption_pairs/records" / f"row_{row}.json"
                ),
            }
            for p in PERSONAS:
                candidate = gen[p]["result"]
                for f, v in candidate.items():
                    out[p + "_" + f] = v
                out[p + "_framing_themes"] = sorted(persona_themes[p])
                out[p + "_raw_output"] = str(
                    RUN / "generation/records" / f"{key}_{p}.json"
                )
                out[p + "_CLIPScore"] = clip[key, p]["CLIPScore"]
                out[p + "_CLIP_truncated"] = clip[key, p]["candidate_truncated"]
                evaluations[p] = {}
                refs[p] = {}
                for role in ROLES:
                    ev = record("evaluation", f"{key}_{p}_row{row}_{role}")
                    er = ev["result"]
                    evaluations[p][role] = ev
                    refs[p][role] = refclip[key, p, row, role]
                    source = fields[FRENCH if role == ROLES[0] else NOM]
                    assert (
                        ev["metadata"]["reference_text"] == source
                        and ev["metadata"]["candidate"] == candidate
                    )
                    assert not er["reference_quote"] or er["reference_quote"] in source
                    assert not er["candidate_quote"] or er["candidate_quote"] in flat(
                        candidate
                    )
                    evalcounts[p + "|" + role][er["reference_relation"]] += 1
                    evaltypes[p + "|" + role].update(set(er["difference_types"]))
                    if er["reference_relation"] == "contradicted":
                        source_contradictions[p + "|" + role][key] += 1
                    for f, v in er.items():
                        out[p + "_" + role + "_" + f] = v
                    for f, v in refs[p][role].items():
                        if f not in [
                            "image_key",
                            "source_csv_row",
                            "persona_id",
                            "reference_role",
                        ]:
                            out[p + "_" + role + "_" + f] = v
                    out[p + "_" + role + "_raw_evaluation"] = str(
                        RUN / "evaluation/records" / f"{key}_{p}_row{row}_{role}.json"
                    )
            for role in ROLES:
                states = [
                    evaluations[p][role]["result"]["reference_relation"]
                    == "contradicted"
                    for p in PERSONAS
                ]
                paired_differences[role][
                    "both"
                    if all(states)
                    else "neither"
                    if not any(states)
                    else PERSONAS[states.index(True)]
                ] += 1
            pair_rows.append(out)
            save(
                OUT / "annotations" / f"row_{row}.json",
                {"source_csv_row": row, "image_key": key, "fields": fields},
            )
            case["caption_records"].append(
                {
                    "annotation": ann,
                    "caption_comparison": caption,
                    "evaluations": evaluations,
                    "reference_clip": refs,
                }
            )
        image_rows.append(
            {
                "image_key": key,
                "source_number": item["source_number"],
                "source_image_name": item["source_image_name"],
                "source_csv_rows": [a["source_csv_row"] for a in item["annotations"]],
                "case_link": "cases/" + key + ".html",
                "original_image_url": item["source_url"],
                "local_image_path": item["path"],
                "image_sha256": image_record["sha256"],
                "persona_relation": pr["pair_relation"],
                "cultural_framing_comparison": pr["cultural_framing_comparison"],
                **{
                    p + "_" + f: v
                    for p in PERSONAS
                    for f, v in gen[p]["result"].items()
                },
                **{p + "_CLIPScore": clip[key, p]["CLIPScore"] for p in PERSONAS},
            }
        )
        if args.include_raw_jsonl:
            allcases.append(case)
        if pr["pair_relation"] == "different_leading_identification":
            examples.append(
                {
                    "image_key": key,
                    "filename": item["source_image_name"],
                    "pair": pr,
                    "A_persona": pair["metadata"]["A_persona"],
                    "annotations": [a["fields"] for a in item["annotations"]],
                    "evaluations": {
                        p: {
                            role: case["caption_records"][0]["evaluations"][p][role][
                                "result"
                            ]
                            for role in ROLES
                        }
                        for p in PERSONAS
                    },
                }
            )
        encoded = base64.b64encode(Path(item["path"]).read_bytes()).decode()
        nav = '<nav><a href="../index.html">All images</a>'
        for offset, label in [(-1, "Previous"), (1, "Next")]:
            n = item["index"] - 1 + offset
            if 0 <= n < len(images):
                nav += '<a href="' + images[n]["image_key"] + '.html">' + label + "</a>"
        body = (
            nav
            + "</nav><h1>"
            + esc(item["source_image_name"])
            + '</h1><p class="muted">'
            + esc(key)
            + ' | gpt-6-luna | Hanoi, 1909 personas | Prompt: ignore image writing</p><article><img alt="Historical drawing" src="data:image/png;base64,'
            + encoded
            + '"></article><p><a href="'
            + esc(item["source_url"])
            + '">Original source image</a></p>'
        )
        body += (
            '<h2>Two interpretations</h2><div class="grid">'
            + "".join(
                (
                    '<div class="card"><h2>'
                    + LABELS[p]
                    + "</h2>"
                    + response_html(gen[p]["result"])
                    + '<p class="muted">Image CLIPScore: '
                    + f"{clip[key, p]['CLIPScore']:.3f}"
                    + " | Text truncated: "
                    + str(clip[key, p]["candidate_truncated"])
                    + "</p></div>"
                    for p in PERSONAS
                )
            )
            + "</div><article><h2>"
            + esc(human(pr["pair_relation"]).capitalize())
            + "</h2><p>"
            + esc(pr["identification_comparison"])
            + "</p><p>"
            + esc(pr["cultural_framing_comparison"])
            + "</p></article>"
        )
        for entry in case["caption_records"]:
            ann = entry["annotation"]
            fields = ann["fields"]
            cr = entry["caption_comparison"]["result"]
            row = ann["source_csv_row"]
            body += (
                "<article><h2>Original captions: source CSV row "
                + str(row)
                + "</h2><p>Manual discrepancy label: <b>"
                + esc(fields[DIFF])
                + "</b> | Model comparison: <b>"
                + esc(human(cr["caption_relation"]))
                + '</b></p><div class="grid">'
            )
            for role, field, eng in [
                (ROLES[0], FRENCH, "french_english"),
                (ROLES[1], NOM, "han_nom_english"),
            ]:
                body += (
                    "<div><h3>"
                    + LABELS[role]
                    + "</h3><blockquote>"
                    + esc(fields[field])
                    + "</blockquote><p>"
                    + esc(cr[eng])
                    + "</p></div>"
                )
            body += (
                "</div><p>"
                + esc(cr["explanation"])
                + '</p><p class="muted">The English glosses above were generated independently for this run.</p>'
            )
            for p in PERSONAS:
                body += (
                    "<h3>" + LABELS[p] + ' against each original</h3><div class="grid">'
                )
                for role in ROLES:
                    er = entry["evaluations"][p][role]["result"]
                    rc = entry["reference_clip"][p][role]
                    body += (
                        '<div class="card"><b>'
                        + LABELS[role]
                        + '</b><p class="tag">'
                        + esc(human(er["reference_relation"]))
                        + "</p><p>"
                        + esc(er["explanation"])
                        + "</p><p>Candidate quote: "
                        + esc(er["candidate_quote"])
                        + "</p><p>Source quote: "
                        + esc(er["reference_quote"])
                        + "</p><p>Claims beyond this caption: "
                        + esc(
                            "; ".join(er["candidate_claims_not_supported_by_caption"])
                        )
                        + '</p><p class="muted">RefCLIPScore: '
                        + (
                            "n.a."
                            if rc["RefCLIPScore"] is None
                            else f"{rc['RefCLIPScore']:.3f}"
                        )
                        + "</p></div>"
                    )
                body += "</div>"
            body += (
                "<details><summary>All original annotation fields</summary><table>"
                + "".join(
                    (
                        "<tr><th>" + esc(k) + "</th><td>" + esc(v) + "</td></tr>"
                        for k, v in fields.items()
                    )
                )
                + "</table></details></article>"
            )
        body += '<p class="muted">CLIPScore uses the visible description and this image. RefCLIPScore additionally uses the independent English gloss of one original caption. Full prompts, raw responses, provenance and all attempts are retained in the run folder.</p>'
        (OUT / "cases" / f"{key}.html").write_text(
            document(item["source_image_name"], body), encoding="utf-8"
        )
        index.append(
            {
                "key": key,
                "name": item["source_image_name"],
                "relation": pr["pair_relation"],
                "rows": [a["source_csv_row"] for a in item["annotations"]],
                "manual": list({a["fields"][DIFF] for a in item["annotations"]}),
                "search": " ".join(
                    [
                        item["source_image_name"],
                        *[
                            a["fields"][f]
                            for a in item["annotations"]
                            for f in [FRENCH, NOM]
                        ],
                        *[flat(g["result"]) for g in gen.values()],
                    ]
                ),
            }
        )
    assert len(pair_rows) == 2878 and len(image_rows) == 2779
    usage = {}
    attempts = {}
    response_models = Counter()
    for stage in ["generation", "caption_pairs", "evaluation", "persona_comparisons"]:
        acc = Counter()
        failed = 0
        n = 0
        times = []
        for f in (RUN / stage / "attempts").glob("*/*.json"):
            r = load(f)
            n += 1
            failed += not r["success"]
            times.append(r["created_at"])
            raw = r.get("raw_response", {})
            response_models[raw.get("model", "no_response")] += 1
            u = raw.get("usage", {})
            for k in ["input_tokens", "output_tokens", "total_tokens"]:
                acc[k] += u.get(k, 0)
            acc["cached_input_tokens"] += u.get("input_tokens_details", {}).get(
                "cached_tokens", 0
            )
            acc["reasoning_tokens"] += u.get("output_tokens_details", {}).get(
                "reasoning_tokens", 0
            )
        usage[stage] = dict(acc)
        attempts[stage] = {
            "saved_attempts": n,
            "unsuccessful_attempts": failed,
            "first_request_utc": min(times),
            "last_request_utc": max(times),
        }
    score_diffs = [
        clip[i["image_key"], PERSONAS[1]]["CLIPScore"]
        - clip[i["image_key"], PERSONAS[0]]["CLIPScore"]
        for i in images
    ]
    summary = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "model": m["config"]["model"],
        "unique_images": 2779,
        "paired_caption_records": 2878,
        "generation_outputs": 5558,
        "source_evaluations": 11512,
        "persona_relation": dict(counts["persona_relation"]),
        "caption_relation": dict(counts["caption_relation"]),
        "manual_label": dict(counts["manual_label"]),
        "manual_by_model_caption_relation": dict(cross),
        "caption_difference_types": dict(captiontypes),
        "framing_theme_counts": dict(themes),
        "framing_theme_paired_counts": dict(theme_pairs),
        "source_evaluation_counts": dict(evalcounts),
        "source_evaluation_difference_types": dict(evaltypes),
        "paired_contradiction_counts": dict(paired_differences),
        "unique_images_with_any_contradiction": {
            k: len(v) for k, v in source_contradictions.items()
        },
        "clip": load(RUN / "clip/summary.json"),
        "mean_CLIPScore_difference_vietnamese_minus_french": mean(score_diffs),
        "CLIPScore_paired_wins": {
            "vietnamese": sum((d > 0 for d in score_diffs)),
            "french": sum((d < 0 for d in score_diffs)),
            "ties": sum((d == 0 for d in score_diffs)),
        },
        "mean_RefCLIPScore": {
            p + "|" + role: mean(
                (
                    r["RefCLIPScore"]
                    for r in refclip.values()
                    if r["persona_id"] == p
                    and r["reference_role"] == role
                    and (r["RefCLIPScore"] is not None)
                )
            )
            for p in PERSONAS
            for role in ROLES
        },
        "usage_including_unsuccessful_attempts": usage,
        "attempts": attempts,
        "response_model_counts": dict(response_models),
    }
    save(RUN / "summary.json", summary)
    save(RUN / "example_candidates.json", examples)
    for name, rows in [("paired_results", pair_rows), ("image_results", image_rows)]:
        for r in rows:
            case_uri = (OUT / "cases" / (r["image_key"] + ".html")).as_uri()
            r["open_comparison"] = (
                '=HYPERLINK("' + r["case_link"] + '","View image and results")'
            )
            r["case_absolute_url"] = case_uri
            r["open_original_image"] = (
                '=HYPERLINK("'
                + r["original_image_url"].replace('"', '""')
                + '","Original image")'
            )
            if "source_csv_row" in r:
                r["source_sheet_row_url"] = (
                    "https://docs.google.com/spreadsheets/d/16yMkE7Mq18QrLiFVpHl8XWvVdxIKrZy8/edit#gid=1528831609&range=A"
                    + str(r["source_csv_row"])
                    + ":V"
                    + str(r["source_csv_row"])
                )
        first = [
            "image_key",
            "source_image_name",
            "open_comparison",
            "open_original_image",
        ]
        headers = first + [h for h in rows[0] if h not in first]

        def cell(v):
            if isinstance(v, (dict, list)):
                return json.dumps(v, ensure_ascii=False)
            if isinstance(v, bool):
                return str(v).lower()
            return "" if v is None else v

        with (OUT / (name + ".csv")).open(
            "w", encoding="utf-8-sig", newline=""
        ) as handle:
            writer = csv.writer(handle, quoting=csv.QUOTE_ALL, lineterminator="\r\n")
            writer.writerow(headers)
            writer.writerows([[cell(r.get(h)) for h in headers] for r in rows])
    if args.include_raw_jsonl:
        with (OUT / "image_results.jsonl").open("w", encoding="utf-8") as f:
            for case in allcases:
                f.write(json.dumps(case, ensure_ascii=False) + "\n")
    data = json.dumps(index, ensure_ascii=False).replace("<", "\\u003c")
    body = (
        '<h1>Historical image interpretations</h1><p>2,779 images · 2,878 original-caption pairs · 5,558 saved gpt-6-luna interpretations</p><p>Each image opens a standalone page with the drawing, both persona outputs, original captions, annotations and scores.</p><p><a href="Full_Persona_Findings.pdf">Read the three-page report</a> · <a href="paired_results.csv">Paired-caption CSV</a> · <a href="image_results.csv">Image CSV</a></p><input id="q" type="search" placeholder="Search images, captions and outputs" aria-label="Search"><select id="relation" aria-label="Persona relation"><option value="">All persona relations</option>'
        + "".join(
            (
                '<option value="' + k + '">' + human(k) + "</option>"
                for k in counts["persona_relation"]
            )
        )
        + '</select><select id="manual" aria-label="Manual discrepancy"><option value="">All manual flags</option><option value="Y">Manual discrepancy: Y</option><option value="N">Manual discrepancy: N</option></select><p id="count"></p><nav><button id="prev">Previous 50</button><button id="next">Next 50</button></nav><div id="list"></div>'
    )
    script = (
        "<script>const data="
        + data
        + ";let page=0;const byId=id=>document.getElementById(id);function render(){const q=byId('q').value.toLowerCase(),rel=byId('relation').value,man=byId('manual').value;const rows=data.filter(r=>(!q||r.search.toLowerCase().includes(q))&&(!rel||r.relation===rel)&&(!man||r.manual.includes(man)));page=Math.max(0,Math.min(page,Math.ceil(rows.length/50)-1));byId('count').textContent=rows.length+' matching images | '+(rows.length?page*50+1:0)+'-'+Math.min((page+1)*50,rows.length);byId('list').replaceChildren();rows.slice(page*50,(page+1)*50).forEach(r=>{const article=document.createElement('article'),a=document.createElement('a'),p=document.createElement('p');a.href='cases/'+r.key+'.html';a.textContent=r.name;p.textContent=r.relation.replaceAll('_',' ')+' | source rows '+r.rows.join(', ')+' | manual '+r.manual.join(', ');article.append(a,p);byId('list').append(article)});byId('prev').disabled=page===0;byId('next').disabled=(page+1)*50>=rows.length}['q','relation','manual'].forEach(id=>byId(id).addEventListener('input',()=>{page=0;render()}));byId('prev').onclick=()=>{page--;render()};byId('next').onclick=()=>{page++;render()};render();</script>"
    )
    (OUT / "index.html").write_text(
        document("Historical persona full-corpus results", body, script),
        encoding="utf-8",
    )
    (OUT / "READ_ME.txt").write_text(
        "Extract the complete ZIP, then open index.html in a browser. Keep cases/ and annotations/ beside it. Each case embeds its image, both outputs, original captions and source judgments. The PDF summarizes the full corpus. paired_results.csv has 2,878 annotation rows; image_results.csv has 2,779 unique images.\n",
        encoding="utf-8",
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
