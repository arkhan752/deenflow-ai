"""Budget-admitted inference gateway for future Phase 9 orchestration.
No automatic calls on import. Callers must supply fresh trusted quota evidence.
"""
from phase9_budget import claim
from phase9_daily import SmokeError
MODELS={"writer":"@cf/openai/gpt-oss-20b","critic":"@cf/meta/llama-4-scout-17b-16e-instruct","embedding":"@cf/baai/bge-m3","image":"@cf/black-forest-labs/flux-1-schnell"}
def run_admitted(query,invoke,*,model,payload,admission):
    role=admission.get("role")
    if role not in MODELS or MODELS[role]!=model or not isinstance(payload,dict):
        raise SmokeError("Inference model or payload mismatch")
    # Admission is consumed BEFORE network access, including failed requests.
    # Do not retry here. A separately authorized fresh ticket is required.
    claim(query,**admission)
    return invoke(model,payload)
