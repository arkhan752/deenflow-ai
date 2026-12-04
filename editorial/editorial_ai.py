"""Separate writer/critic adapters. Only synthetic calls enabled by default."""
import os,sys
from pathlib import Path
from content_engine import config,canonical,strict_json,validate_writer,validate_critic,validate_evidence,verify_draft,EditorialError,sha
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import phase3_cloudflare as cf
WRITER="@cf/openai/gpt-oss-20b"
CRITIC="@cf/meta/llama-4-scout-17b-16e-instruct"
def prompt(role):
    return (ROOT/"editorial/prompts"/(role+".md")).read_text()
def prompt_hash(role):return sha(prompt(role).encode())
def call(role,payload,*,synthetic,budget=None):
    c=config()
    if c["models"][role]!=(WRITER if role=="writer" else CRITIC):
        raise EditorialError("Model ID mismatch")
    if not synthetic:
        # Do not send licensed scripture to cloud processing until a separately
        # authenticated private source and processing-scope gate is integrated.
        raise EditorialError("Real-source cloud processing disabled")
    if os.environ.get("FREE_PLAN_CONFIRMED","").lower()!="true":
        raise EditorialError("Free plan and available quota confirmation required")
    body={"messages":[{"role":"system","content":prompt(role)},{"role":"user","content":canonical(payload)}],"max_tokens":1200 if role=="writer" else 650,"stream":False}
    if role=="writer":body["reasoning_effort"]="low"
    response=budget(role,c["models"][role],body) if budget is not None else cf.api("/ai/run/"+c["models"][role],cf.secret("CLOUDFLARE_API_TOKEN"),"POST",body)
    raw=cf.text_response(response)
    if raw is None and isinstance(response,dict) and isinstance(response.get("response"),dict):raw=response["response"]
    return strict_json(raw)
def write(e,*,synthetic=False,budget=None):
    validate_evidence(e,synthetic=synthetic)
    return validate_writer(call("writer",e,synthetic=synthetic,budget=budget))
def review(e,writer,draft,*,synthetic=False,budget=None):
    verify_draft(e,writer,draft,synthetic=synthetic)
    return validate_critic(call("critic",{"evidence":e,"draft":draft},synthetic=synthetic,budget=budget))
