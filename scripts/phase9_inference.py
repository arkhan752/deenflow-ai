"""Budget-admitted inference gateway for future Phase 9 orchestration.
No automatic calls on import. Callers must supply fresh trusted quota evidence.
"""
from phase9_budget import claim
from phase9_daily import SmokeError
MODELS={"writer":"@cf/openai/gpt-oss-20b","critic":"@cf/meta/llama-4-scout-17b-16e-instruct","backup_critic":"@cf/meta/llama-4-scout-17b-16e-instruct","embedding":"@cf/baai/bge-m3","semantic_calibration":"@cf/baai/bge-m3","image":"@cf/black-forest-labs/flux-1-schnell","source_review":"@cf/openai/gpt-oss-20b","source_review_critic":"@cf/meta/llama-4-scout-17b-16e-instruct"}
def run_admitted(query,invoke,*,model,payload,admission):
    role=admission.get("role")
    if role not in MODELS or MODELS[role]!=model or not isinstance(payload,dict):
        raise SmokeError("Inference model or payload mismatch")
    # Admission is consumed BEFORE network access, including failed requests.
    # Do not retry here. A separately authorized fresh ticket is required.
    claim(query,**admission)
    return invoke(model,payload)

def budgeted_invoker(query,invoke,*,post_date,quota_snapshot,upper_bound,clock=None):
    """Adapter for writer, critic, embedding and image calls.
    quota_snapshot and upper_bound must be trusted server-side providers.
    No provider measurement or fallback is invented here.
    """
    import datetime as dt
    import uuid
    if not all(callable(x) for x in (query,invoke,quota_snapshot,upper_bound)):
        raise SmokeError("Trusted budget providers required")
    clock=clock or (lambda:dt.datetime.now(dt.timezone.utc))
    def call(role,model,payload):
        if role not in MODELS or MODELS[role]!=model:
            raise SmokeError("Inference model mismatch")
        snapshot=quota_snapshot()
        if not isinstance(snapshot,dict) or set(snapshot)!={"free_confirmed","remaining_neurons","confirmed_at"}:
            raise SmokeError("Unknown account quota")
        estimate=upper_bound(model,payload)
        now=clock()
        admission=dict(ticket=uuid.uuid4().hex,post_date=post_date,role=role,utc_day=now.astimezone(dt.timezone.utc).date().isoformat(),upper_neurons=estimate,now=now,**snapshot)
        return run_admitted(query,invoke,model=model,payload=payload,admission=admission)
    return call
