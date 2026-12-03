"""Read-only diagnostic of synthetic editorial verdicts; never log model text."""
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from phase6_seed_d1 import find_db,remote
from phase3_cloudflare import secret,SmokeError
def main():
    token=secret("CLOUDFLARE_D1_API_TOKEN");db=find_db(token)
    rows=remote(db,token,"SELECT state,critic_json FROM editorial_drafts WHERE kind='SYNTHETIC' ORDER BY created_at DESC LIMIT 3")
    for row in rows:
        value=json.loads(row["critic_json"]) if row["critic_json"] else {}
        verdict=value.get("verdict") or {}
        print("SYNTHETIC_VERDICT "+json.dumps({"state":row["state"],"checks":verdict.get("checks",{}),"issue_counts":{k:len(verdict.get(k,[])) for k in ("critical_errors","religious_risks","language_errors","source_mismatches","safe_corrections")}}),flush=True)
    print("PRODUCTION_ROW_COUNTS "+json.dumps({t:remote(db,token,"SELECT COUNT(*) AS n FROM "+t)[0]["n"] for t in ("posts","reservations","used_ayahs","used_hadiths")}),flush=True)
if __name__=="__main__":main()
