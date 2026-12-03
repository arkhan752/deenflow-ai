"""Conservative editorial screening with disjoint held-out examples.
English glosses are fixed original planning descriptions, not translated scripture.
"""
import json,math
from pathlib import Path
from topic_ai import embeddings
from topic_engine import cosine,Hold
ROOT=Path(__file__).resolve().parents[1]
def labels_and_scores(rows,embed):
    labels=[x["gloss"] for row in rows for x in (row["a"],row["b"])]
    vectors=[]
    for i in range(0,len(labels),8):vectors.extend(embed(labels[i:i+8]))
    return [{"id":row["id"],"label":row["label"],"split":row["split"],
             "score":round(cosine(vectors[2*i],vectors[2*i+1]),6)} for i,row in enumerate(rows)]
def calibrate(scores):
    train=[r for r in scores if r["split"]=="train"]
    test=[r for r in scores if r["split"]=="test"]
    positive=[r["score"] for r in train if r["label"]=="similar"]
    if len(positive)<3 or len(test)<6:raise Hold("Insufficient screening labels")
    # Keep a margin and never increase the former hold threshold.
    review=max(-1,min(.75,min(positive)-.05))
    hard=.82
    def classify(score):return "REJECT" if score>=hard else "HOLD" if score>=review else "PASS"
    checks=[dict(r,decision=classify(r["score"])) for r in test]
    misses=sum(r["label"]=="similar" and r["decision"]=="PASS" for r in checks)
    false_rejects=sum(r["label"]=="distinct" and r["decision"]=="REJECT" for r in checks)
    return {"review_threshold":round(review,6),"hard_threshold":hard,"heldout":checks,
            "similar_misses":misses,"distinct_false_rejects":false_rejects,
            "screening_status":"PASS" if misses==0 and false_rejects==0 else "HOLD",
            "production_calibrated":False,
            "limitation":"Small developer-authored gloss set; real full-post and independent editorial validation required."}
def main():
    rows=json.loads((ROOT/"data/topics/semantic_screening.json").read_text())["pairs"]
    scores=labels_and_scores(rows,embeddings)
    report=calibrate(scores)
    print("PHASE6_CALIBRATION "+json.dumps({"scores":scores,**report},separators=(",",":")),flush=True)
if __name__=="__main__":main()
