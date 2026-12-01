"""Original caption roles shared by audits and evaluation; translations are never substitutes."""

FRENCH = "French Text"
HAN_NOM = "Char Text"
DIFFERENCE = "1. Difference in French and Character caption"
SOURCE_FIELDS = {"french_original": FRENCH, "han_nom_transcription": HAN_NOM}
MISSING = {"", "na", "n/a", "nan", "none", "null"}


def substantive(value):
    return isinstance(value, str) and value.strip().casefold() not in MISSING


def original_captions(fields):
    return {
        role: {"field": field, "text": fields[field]}
        for role, field in SOURCE_FIELDS.items()
        if substantive(fields.get(field))
    }


def difference_label(value):
    return {"Y": "discrepancy", "N": "no_discrepancy"}.get(
        value.strip().upper(), "unlabeled"
    )
