"""Conservative topical triage. Matching metadata is not religious approval."""
def triage(candidate,evidence,cfg):
    rule=next((r for r in cfg["topics"] if r["topic_id"]==candidate["topic_id"]),None)
    if not rule or candidate["category_id"]!=rule["category_id"] or candidate["ayah_id"] not in rule["ayah_ids"] or not candidate["matched_keywords"] or not set(candidate["matched_keywords"])<=set(rule["keywords"]):
        return "HOLD_TOPIC_MISMATCH"
    if not evidence.get("canonical_id"):return "HOLD_CANONICAL_REFERENCE"
    return "HOLD_QUALIFIED_RELIGIOUS_REVIEW"
