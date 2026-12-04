"""Conservative account-budget adapter. Not a billing guarantee.
Owner-confirmed Workers Free is required; never uses paid fallback or AI Gateway.
Uses current analytics PLUS durable outstanding admissions (deliberate double count).
"""
import datetime as dt,json,math,os
from phase9_daily import SmokeError
from phase9_inference import MODELS,budgeted_invoker
from phase9_quota_probe import read_usage
from phase3_cloudflare import api,secret
PROVIDER_FREE_CAP=10000
# Keep 25% provider headroom; retain conservative double accounting.
APP_CAP=7500
# Padded admission estimates, not vendor hard upper bounds. Pin restricted payloads.
# Pricing reference: https://developers.cloudflare.com/workers-ai/platform/pricing/
RATES={MODELS["writer"]:(18182,27273),MODELS["critic"]:(24545,77273)}
def estimate(model,payload):
    if not isinstance(payload,dict):raise SmokeError("AI_PAYLOAD")
    if model in RATES:
        if set(payload)-{"messages","max_tokens","stream","reasoning_effort"} or payload.get("stream") is not False or payload.get("reasoning_effort","low")!="low":raise SmokeError("AI_TEXT_PAYLOAD")
        messages=payload.get("messages");out=payload.get("max_tokens")
        if not isinstance(messages,list) or not 1<=len(messages)<=2 or type(out) is not int or not 1<=out<=1200:raise SmokeError("AI_TEXT_LIMIT")
        if any(not isinstance(m,dict) or set(m)!={"role","content"} or m["role"] not in ("system","user") or not isinstance(m["content"],str) for m in messages):raise SmokeError("AI_TEXT_MESSAGE")
        size=sum(len(m["content"].encode()) for m in messages)
        if not 1<=size<=16000:raise SmokeError("AI_TEXT_SIZE")
        a,b=RATES[model]
        return max(100,math.ceil(2*((size+1024)*a+(out+4096)*b)/1000000))
    if model==MODELS["embedding"]:
        texts=payload.get("text")
        if set(payload)!={"text"} or not isinstance(texts,list) or not 1<=len(texts)<=8 or any(not isinstance(t,str) or not 1<=len(t.encode())<=1024 for t in texts):raise SmokeError("AI_EMBEDDING_LIMIT")
        return 100
    if model==MODELS["image"]:
        if set(payload)!={"prompt","steps"} or not isinstance(payload["prompt"],str) or not 1<=len(payload["prompt"].encode())<=4000 or type(payload["steps"]) is not int or not 1<=payload["steps"]<=4:raise SmokeError("AI_IMAGE_LIMIT")
        return 1000
    raise SmokeError("AI_MODEL_NOT_APPROVED")
def snapshot(read=read_usage):
    if os.environ.get("FREE_PLAN_CONFIRMED")!="true":raise SmokeError("AI_FREE_PLAN_NOT_CONFIRMED")
    row=read()
    now=dt.datetime.now(dt.timezone.utc)
    if row["utc_day"]!=now.date().isoformat() or not 0<=(now-row["checked_at"]).total_seconds()<=60 or type(row["measured_neurons"]) is not int or row["measured_neurons"]<0:raise SmokeError("AI_USAGE_UNKNOWN")
    remaining=max(0,APP_CAP-row["measured_neurons"])
    return {"free_confirmed":True,"remaining_neurons":remaining,"confirmed_at":row["checked_at"]}
def build(query,post_date):
    token=secret("CLOUDFLARE_API_TOKEN")
    def invoke(model,payload):
        return api("/ai/run/"+model,token,"POST",payload)
    return budgeted_invoker(query,invoke,post_date=post_date,quota_snapshot=snapshot,upper_bound=estimate)
