"""Selective semantic classifier. Review is an abstention, never a PASS.
No religious content approval or production activation."""
import math
from topic_engine import cosine,Hold
def classify(score,review,hard,exact=False):
    if type(score) not in (int,float) or not math.isfinite(score) or not -1<=score<=1 or not -1<=review<hard<=1:raise Hold("Invalid calibration score")
    if exact or score>=hard:return "REJECT"
    return "HOLD" if score>=review else "PASS"
def assess(pairs,vectors,policy):
    if len(vectors)!=2*len(pairs):raise Hold("Calibration vector count")
    rows=[]
    for i,p in enumerate(pairs):
        score=round(cosine(vectors[2*i],vectors[2*i+1]),6)
        rows.append({"id":p["id"],"split":p["split"],"label":p["label"],"score":score,"exact":p["a"]==p["b"]})
    train=[r for r in rows if r["split"]=="train" and r["label"]=="similar"]
    if len(train)<4:raise Hold("Training coverage")
    review=round(min(policy["maximum_review_threshold"],min(r["score"] for r in train)-policy["train_review_margin"]),6)
    hard=policy["hard_reject_threshold"]
    test=[{**r,"decision":classify(r["score"],review,hard,r["exact"])} for r in rows if r["split"]=="test"]
    counts={label:sum(r["label"]==label for r in test) for label in ("similar","distinct","related","exact")}
    duplicate_misses=sum(r["label"] in ("similar","exact") and r["decision"]=="PASS" for r in test)
    distinct_rejects=sum(r["label"]=="distinct" and r["decision"]=="REJECT" for r in test)
    distinct_pass=sum(r["label"]=="distinct" and r["decision"]=="PASS" for r in test)
    distinct_holds=sum(r["label"]=="distinct" and r["decision"]=="HOLD" for r in test)
    exact_reject=sum(r["label"]=="exact" and r["decision"]=="REJECT" for r in test)
    acceptance=policy["acceptance"]
    coverage=counts["similar"]>=acceptance["min_test_similar"] and counts["distinct"]>=acceptance["min_test_distinct"] and counts["exact"]>=acceptance["min_test_exact"]
    passed=coverage and duplicate_misses<=acceptance["duplicate_misses"] and distinct_rejects<=acceptance["distinct_hard_rejects"] and exact_reject/counts["exact"]>=acceptance["exact_copy_reject_rate"] and distinct_pass/counts["distinct"]>=acceptance["min_distinct_auto_pass_rate"]
    return {"scope":policy["scope"],"review_threshold":review,"hard_threshold":hard,"counts":counts,"duplicate_misses":duplicate_misses,"distinct_hard_rejects":distinct_rejects,"distinct_auto_pass":distinct_pass,"distinct_holds":distinct_holds,"exact_copy_rejects":exact_reject,"distinct_auto_pass_rate":round(distinct_pass/max(1,counts["distinct"]),6),"heldout":test,"train":[r for r in rows if r["split"]=="train"],"supervised_benchmark":"PASS" if passed else "HOLD","independent_dataset_review":False,"production_autonomous_calibrated":False}
