"""Read-only Cloudflare account analytics diagnostic. Never authorizes inference.
Analytics is delayed/sampled, not a billing admission guarantee.
"""
import datetime as dt,json,math,os,sys,urllib.request,urllib.error
from phase3_cloudflare import account_id,secret,SmokeError
from phase10_meta_preflight import NoRedirect
QUERY="""query Usage($account: string!, $day: Date!) {
 viewer { accounts(filter: {accountTag: $account}) {
 aiInferenceAdaptiveGroups(limit: 100, filter: {date: $day}) {
 count sum { totalNeurons }
 } } }
}"""
def parse_usage(obj):
    if not isinstance(obj,dict):raise SmokeError("AI_ANALYTICS_QUERY_REJECTED")
    if obj.get("errors"):
        # Classify provider errors without exposing raw messages/account IDs.
        messages=" ".join(str(e.get("message","")).lower() for e in obj["errors"] if isinstance(e,dict))
        if any(x in messages for x in ("permission","not authorized","not authorised","access denied","forbidden","authentication","not allowed")):raise SmokeError("AI_ANALYTICS_PERMISSION_REQUIRED")
        if any(x in messages for x in ("unknown type","unknown argument","cannot query field","invalid variable","variable ","filter")):raise SmokeError("AI_ANALYTICS_SCHEMA_REJECTED")
        raise SmokeError("AI_ANALYTICS_QUERY_REJECTED")
    try:accounts=obj["data"]["viewer"]["accounts"];rows=accounts[0]["aiInferenceAdaptiveGroups"]
    except (KeyError,TypeError,IndexError):raise SmokeError("AI_ANALYTICS_SCHEMA") from None
    if len(accounts)!=1 or not isinstance(rows,list) or not rows or len(rows)>=100:raise SmokeError("AI_ANALYTICS_INCOMPLETE")
    total=0
    for row in rows:
        n=row.get("sum",{}).get("totalNeurons")
        if type(n) not in (int,float) or not math.isfinite(n) or n<0:raise SmokeError("AI_ANALYTICS_SCHEMA")
        total+=n
    return math.ceil(total)
RANGE_QUERY="""query UsageRange($account: string!, $start: Date!, $end: Date!) {
 viewer { accounts(filter: {accountTag: $account}) {
 aiInferenceAdaptiveGroups(limit: 100, filter: {date_geq: $start, date_leq: $end}) {
 count sum { totalNeurons }
 } } }
}"""
def usage_with_range(request,account,day):
    """If the daily dataset is explicitly empty, use a nonempty two-day sum.
    Previous-day usage is counted against today's cap (conservative overcount).
    Permission, malformed, truncated or empty range results still fail closed.
    """
    date=day.isoformat()
    daily=request(QUERY,{"account":account,"day":date})
    try:return parse_usage(daily),"CURRENT_UTC_DAY"
    except SmokeError as error:
        if str(error)!="AI_ANALYTICS_INCOMPLETE":raise
        accounts=daily.get("data",{}).get("viewer",{}).get("accounts")
        if not isinstance(accounts,list) or len(accounts)!=1 or accounts[0].get("aiInferenceAdaptiveGroups")!=[]:raise
    previous=(day-dt.timedelta(days=1)).isoformat()
    both=request(RANGE_QUERY,{"account":account,"start":previous,"end":date})
    return parse_usage(both),"CURRENT_AND_PREVIOUS_UTC_DAY"
def read_usage():
    token=secret("CLOUDFLARE_ANALYTICS_API_TOKEN")
    start=dt.datetime.now(dt.timezone.utc)
    day=start.date().isoformat()
    def request(query,variables):
        req=urllib.request.Request("https://api.cloudflare.com/client/v4/graphql",data=json.dumps({"query":query,"variables":variables}).encode(),headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"},method="POST")
        try:
            with urllib.request.build_opener(NoRedirect()).open(req,timeout=20) as r: raw=r.read(262145)
            if len(raw)>262144:raise SmokeError("AI_ANALYTICS_RESPONSE_LIMIT")
            return json.loads(raw)
        except urllib.error.HTTPError as e:raise SmokeError("AI_ANALYTICS_HTTP_"+str(e.code)) from None
    used,scope=usage_with_range(request,account_id(),start.date())
    checked=dt.datetime.now(dt.timezone.utc)
    if checked.date()!=start.date():raise SmokeError("AI_ANALYTICS_DAY_CHANGED")
    return {"utc_day":day,"measured_neurons":used,"checked_at":checked,"measurement_scope":scope}
def main():
    result=read_usage()
    print("AI_ANALYTICS_PASS: utc_day="+result["utc_day"]+" measured_neurons="+str(result["measured_neurons"])+"; diagnostic only, not a current available-quota guarantee")
if __name__=="__main__":
    try:main()
    except SmokeError as e:
        msg=str(e);sys.exit(msg if msg.startswith("AI_ANALYTICS_") else "AI_ANALYTICS_HOLD")
    except Exception:sys.exit("AI_ANALYTICS_HOLD")
