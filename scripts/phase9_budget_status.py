"""Read-only account budget / durable admission audit. No inference or writes."""
import datetime as dt,json,sys
from phase9_quota_probe import read_usage
from phase9_live_budget import APP_CAP
from phase3_cloudflare import secret
from phase6_seed_d1 import find_db,remote
def main():
    now=dt.datetime.now(dt.timezone.utc);day=now.date().isoformat()
    date=now.astimezone(dt.timezone(dt.timedelta(hours=5,minutes=30))).date().isoformat()
    token=secret("CLOUDFLARE_D1_API_TOKEN");db=find_db(token)
    q=lambda sql,params=None:remote(db,token,sql,params)
    usage=read_usage()
    rows=q("SELECT json_extract(detail,'$.role') AS role,COUNT(*) AS attempts,COALESCE(SUM(json_extract(detail,'$.upper_neurons')),0) AS admitted_neurons FROM execution_logs WHERE stage='PHASE9_AI_ADMISSION' AND json_extract(detail,'$.utc_day')=? GROUP BY role ORDER BY role",[day])
    images=q("SELECT COUNT(*) AS n FROM execution_logs WHERE stage='PHASE9_AI_ADMISSION' AND json_extract(detail,'$.post_date')=? AND json_extract(detail,'$.role')='image'",[date])[0]["n"]
    review=q("SELECT outcome FROM execution_logs WHERE stage='PHASE9_REVIEW_BUNDLE' AND run_id=?",["PRIVATE-REVIEW-PREMIUM-V1-"+date])
    total=sum(x["admitted_neurons"] for x in rows)
    print("PREMIUM_BUDGET_STATUS "+json.dumps({"utc_day":day,"ist_date":date,"measured_neurons":usage["measured_neurons"],"admitted_neurons":total,"remaining_conservative":max(0,APP_CAP-usage["measured_neurons"]-total),"application_cap":APP_CAP,"image_attempts":images,"image_attempt_limit":3,"review_outcomes":[x["outcome"] for x in review],"by_role":rows},sort_keys=True))
if __name__=="__main__":
    try:main()
    except Exception:sys.exit("PREMIUM_BUDGET_STATUS_HOLD")
