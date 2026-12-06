"""Validate exact user-supplied conditional review remediation; never infer final approval."""
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from phase9_daily import canonical,sha,SmokeError
from phase28_review import label_digest
def need(ok,reason):
    if not ok:raise SmokeError(reason)
def verify(data,cfg):
    old=json.loads((ROOT/"data/topics/archive/phase28_benchmark_v1.json").read_text())
    report=json.loads((ROOT/"data/topics/archive/phase28_review_v1_conditional.json").read_text())
    need(sha(canonical(old).encode())==report["source_dataset_sha256"],"REVIEW_V1_HASH")
    need(old["version"]==1 and data["version"]==cfg["version"]==2 and data["scope"]==old["scope"] and data["label_review"]=="CONDITIONAL_CORRECTIONS_APPLIED_FINAL_SIGNOFF_PENDING","V2_VERSION")
    need(report["verdict"]=="CONDITIONAL_HOLD_CORRECTIONS_REQUIRED" and report["final_signoff"]=="PENDING_EXPLICIT_V2_APPROVAL" and report["reviewer_identity_independently_verified"] is False,"CONDITIONAL_REVIEW")
    required={"P28-similar-21":("similar","related"),"P28-related-07":("related","distinct"),"P28-related-10":("related","distinct"),"P28-related-12":("related","distinct"),"P28-related-20":("related","distinct")}
    before={p["id"]:p for p in old["pairs"]}
    need(len(before)==100 and len(data["pairs"])==100 and [p["id"] for p in data["pairs"]]==[p["id"] for p in old["pairs"]],"V2_IDENTITY_ORDER")
    need(len(report["approved_ids"])==95 and set(report["approved_ids"])==set(before)-set(required),"REVIEW_APPROVED_IDS")
    need(len(report["corrections"])==5 and {x["id"]:(x["old_label"],x["recommended_label"]) for x in report["corrections"]}==required and all(before[x["id"]]["split"]==x["split"] for x in report["corrections"]),"REVIEW_CORRECTION_BINDING")
    for p in data["pairs"]:
        prev=before[p["id"]]
        if p["id"] in required:
            a,b=required[p["id"]]
            need(prev["label"]==a and p=={**prev,"label":b},"CORRECTED_LABEL_MISMATCH")
        else:need(p==prev,"APPROVED_PAIR_CHANGED")
    return {"source_dataset_sha256":report["source_dataset_sha256"],"corrected_dataset_sha256":sha(canonical(data).encode()),"corrected_labels_sha256":label_digest(data),"original_approved_pairs":95,"recommended_corrections_applied":5,"unchanged_text_pairs":100,"final_signoff":"PENDING_EXPLICIT_V2_APPROVAL","reviewer_identity_independently_verified":False}
