"""D1 private draft store. No writes to posts, reservations or used references."""
from content_engine import canonical,digest,verify_draft,EditorialError
from editorial_ai import WRITER,CRITIC,prompt_hash
def save_before_review(query,e,writer,draft,*,synthetic=True):
    h=verify_draft(e,writer,draft,synthetic=synthetic)
    if not synthetic:raise EditorialError("Real draft persistence not activated")
    draft_id="SYNTH-"+h[:32]
    cols="draft_id,kind,evidence_sha256,draft_sha256,writer_json,draft_json,writer_model,writer_prompt_sha256,state"
    values=[draft_id,"SYNTHETIC",digest(e),h,canonical(writer),canonical(draft),WRITER,prompt_hash("writer"),"DRAFT"]
    query("INSERT INTO editorial_drafts("+cols+") VALUES("+",".join(["?"]*len(values))+") ON CONFLICT(draft_id) DO NOTHING",values)
    row=query("SELECT "+cols+" FROM editorial_drafts WHERE draft_id=?",[draft_id])
    expected=dict(zip(cols.split(","),values))
    if len(row)!=1 or any(row[0].get(k)!=v for k,v in expected.items() if k!="state"):
        raise EditorialError("D1 draft readback mismatch")
    return draft_id,row[0]["state"]
def finish_review(query,draft_id,result):
    if result["status"] not in ("CRITIC_PASS","REJECTED","HOLD") or result["publishable"] is not False:
        raise EditorialError("Invalid review outcome")
    encoded=canonical(result)
    query("UPDATE editorial_drafts SET critic_model=?,critic_prompt_sha256=?,critic_json=?,state=?,reviewed_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE draft_id=? AND state='DRAFT'",
          [CRITIC,prompt_hash("critic"),encoded,result["status"],draft_id])
    row=query("SELECT state,critic_json,critic_model,critic_prompt_sha256 FROM editorial_drafts WHERE draft_id=?",[draft_id])
    if row!=[{"state":result["status"],"critic_json":encoded,"critic_model":CRITIC,"critic_prompt_sha256":prompt_hash("critic")}]:
        raise EditorialError("D1 verdict readback mismatch")
