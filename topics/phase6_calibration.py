"""Bounded Phase 6 live smoke and small editorial calibration. No scripture."""
from topic_ai import embeddings,propose
from topic_engine import cosine,load_library,select_daily,Hold
import json
# Original planning labels, paired deliberately. This is a screening set,
# not an independently reviewed production calibration dataset.
LABELS=["Walidain ka ehtiram","Maa baap ki izzat","Waqt ki pabandi","Time par kaam karna",
        "Sachai","Sach bolna","Padosiyon ki madad","Bimaron ki ayadat"]
PAIRS=[(0,1,"similar"),(2,3,"similar"),(4,5,"similar"),(0,2,"distinct"),(1,4,"distinct"),(3,6,"distinct"),(6,7,"related")]
def main():
    vectors=embeddings(LABELS)
    print("EMBEDDING_LIVE_PASS dimension="+str(len(vectors[0])))
    rows=[]
    for i,j,label in PAIRS:
        score=cosine(vectors[i],vectors[j])
        verdict="REJECT" if score>=.82 else "HOLD" if score>=.75 else "PASS"
        rows.append({"pair":[i,j],"expected":label,"score":round(score,6),"decision":verdict})
    print("EDITORIAL_SCREENING "+json.dumps(rows,separators=(",",":")))
    lib=load_library()
    selection=select_daily("2026-12-04",lib,[],"live-calibration-fixture",history_complete=True)
    try:
        result=propose(selection,lib)
        assert result["publishable"] is False
        print("GPT_ELIGIBLE_TOPIC_PROPOSAL_PASS")
    except Hold as exc:
        # Original deterministic selection is already verified. An invalid AI
        # proposal must not alter it or be mistaken for a valid model result.
        print("GPT_PROPOSAL_HOLD: "+str(exc)+"; deterministic selection remains available")
    print("NO_PRODUCTION_CALIBRATION_CLAIM; no source text or post created")
if __name__=="__main__":
    main()
