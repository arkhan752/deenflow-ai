"""Private human-review receipt validation, never a publication authorization."""
import datetime
import json
from roman_urdu_engine import ROOT,ReviewRequired,sha,load_approved_profile,verify_alignment,ENGINE_VERSION
REQUIRED_CHECKS=("word_order","no_additions","no_omissions","meaning_preserved","terms_preserved","names_preserved","spelling","attribution")
def review_digest(candidate):
    audit=candidate["audit"]
    return sha(json.dumps({"audit":audit,"urdu":candidate["urdu"],"roman":candidate["roman"],
                           "alignment":candidate["alignment"],"independent_review":candidate.get("independent_review")},
                          sort_keys=True,ensure_ascii=False,separators=(",",":")).encode())

def validate_receipt(candidate,receipt):
    """Call from trusted private review workflow only; receipt provenance is not
    cryptographically authenticated here. A later gate must verify trusted storage."""
    cfg=json.loads((ROOT/"config/roman_urdu_config.json").read_text(encoding="utf-8"))
    if not isinstance(receipt,dict) or receipt.get("reviewer_id") not in cfg["human_review"]["approved_reviewer_ids"]:
        raise ReviewRequired("Human reviewer not authorized")
    if not isinstance(receipt.get("evidence_id"),str) or not receipt["evidence_id"].strip():
        raise ReviewRequired("Private review evidence missing")
    try:
        timestamp=datetime.datetime.fromisoformat(receipt["reviewed_at"])
        created=datetime.datetime.fromisoformat(candidate["audit"]["created_at"])
        if timestamp.utcoffset()!=datetime.timedelta(0) or not created<=timestamp<=datetime.datetime.now(datetime.timezone.utc):
            raise ValueError()
    except (ValueError,TypeError,KeyError):
        raise ReviewRequired("Review timestamp invalid") from None
    if receipt.get("candidate_sha256")!=review_digest(candidate) or receipt.get("decision")!="APPROVED":
        raise ReviewRequired("Human review digest or decision mismatch")
    checks=receipt.get("checks")
    if not isinstance(checks,dict) or set(checks)!=set(REQUIRED_CHECKS) or any(v is not True for v in checks.values()):
        raise ReviewRequired("Human review checklist incomplete")
    mapping,pin=load_approved_profile()
    audit=candidate["audit"]
    if audit["engine_version"]!=ENGINE_VERSION or pin["sha256"]!=audit["profile_sha256"]:
        raise ReviewRequired("Review bound to outdated engine or profile")
    verify_alignment(candidate["urdu"],candidate["roman"],candidate["alignment"],mapping)
    if sha(candidate["urdu"].encode())!=audit["urdu_sha256"] or sha(candidate["roman"].encode())!=audit["roman_sha256"]:
        raise ReviewRequired("Reviewed content hash mismatch")
    if candidate.get("independent_review",{}).get("status")!="PASS":
        raise ReviewRequired("Independent review not passed")
    return {"status":"RECEIPT_MATCHES_CANDIDATE","publishable":False,
            "receipt_provenance_verified":False,"candidate_sha256":receipt["candidate_sha256"]}
