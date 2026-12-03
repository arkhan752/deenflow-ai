"""Research-only smoke tests. Never output source text or make Instagram calls."""
import argparse
import json
import sys
from source_common import SourceError,RightsBlocked,rights_gate,config
from quran_source import import_tanzil,ayah,research_translation_probe,quran_foundation_ayah
from hadith_source import research_hadith_probe

def main():
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=["tanzil","research","quran_foundation"])
    args=p.parse_args()
    if args.mode=="tanzil":
        import_tanzil()
        a=ayah(1,1)
        if a["id"]!="1:1" or not a["arabic"]: raise SourceError("Tanzil lookup failed")
        print("TANZIL 1:1 exact text/hash lookup PASS")
        return
    if args.mode=="quran_foundation":
        a=quran_foundation_ayah(1,1)
        print("Optional Quran Foundation authenticated verse key PASS; no publication")
        return
    failures=0
    for label,probe in [("QuranEnc",lambda:research_translation_probe(1,1)),("HadeethEnc",lambda:research_hadith_probe(config()["hadith"]["test_id"]))]:
        try:
            print(label+" RESEARCH: "+json.dumps(probe(),ensure_ascii=True),flush=True)
        except SourceError as e:
            print(label+" RESEARCH FAILED: "+str(e),flush=True)
            failures+=1
    for name in ("quranenc","hadeethenc"):
        try:
            rights_gate(name)
            print(name+" RIGHTS: metadata approval gate passed; publication still disabled")
        except RightsBlocked:
            print(name+" RIGHTS: BLOCKED (no approved edition evidence)")
    print("PHASE4_PRODUCTION_BLOCKED: research-only; no posts, no translation persistence")
    if failures: sys.exit(1)
if __name__=="__main__":
    try: main()
    except SourceError as e:
        print("BLOCKED: "+str(e),file=sys.stderr);sys.exit(1)
