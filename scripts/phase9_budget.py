"""Phase 9 application-level budget admission, using atomic D1 INSERT.
No API inference. Only future authorized callers may use an admitted ticket once."""
import datetime as dt,json,re
from phase9_daily import date_ok,canonical,SmokeError
LIMITS={"writer":1,"critic":1,"backup_critic":1,"embedding":6,"image":1,"semantic_calibration":8,"source_review":1,"source_review_critic":1}
CAP=10000
def claim(query,*,ticket,post_date,role,utc_day,upper_neurons,remaining_neurons,confirmed_at,now,free_confirmed):
    if free_confirmed is not True or now.tzinfo is None or confirmed_at.tzinfo is None or not 0<=(now-confirmed_at).total_seconds()<=300 or confirmed_at.astimezone(dt.timezone.utc).date()!=now.astimezone(dt.timezone.utc).date():raise SmokeError("Current free-plan/quota confirmation required")
    if utc_day!=now.astimezone(dt.timezone.utc).date().isoformat() or not date_ok(post_date) or role not in LIMITS or not re.fullmatch(r"[a-zA-Z0-9_-]{1,100}",ticket):raise SmokeError("Invalid budget ticket")
    if type(upper_neurons) is not int or type(remaining_neurons) is not int or not 0<upper_neurons<=remaining_neurons<=CAP:raise SmokeError("Unknown or insufficient budget")
    # Count admitted attempts even if a later request fails or times out.
    # Single SQL write serializes simultaneous admissions. Existing tickets are never replayed.
    detail=canonical({"ticket":ticket,"utc_day":utc_day,"post_date":post_date,"role":role,"upper_neurons":upper_neurons})
    key="AI-TICKET-"+ticket
    sql="""INSERT INTO execution_logs(run_id,stage,outcome,detail)
        SELECT ?, 'PHASE9_AI_ADMISSION','ADMITTED',?
        WHERE NOT EXISTS(SELECT 1 FROM execution_logs WHERE run_id=? AND stage='PHASE9_AI_ADMISSION')
        AND (SELECT COUNT(*) FROM execution_logs WHERE stage='PHASE9_AI_ADMISSION' AND json_extract(detail,'$.post_date')=? AND json_extract(detail,'$.role')=?)<?
        AND COALESCE((SELECT SUM(json_extract(detail,'$.upper_neurons')) FROM execution_logs WHERE stage='PHASE9_AI_ADMISSION' AND json_extract(detail,'$.utc_day')=?),0)+?<=?
        RETURNING run_id"""
    result=query(sql,[key,detail,key,post_date,role,LIMITS[role],utc_day,upper_neurons,remaining_neurons])
    if result!=[{"run_id":key}]:
        # Explain a refused insert without replaying it or logging the ticket.
        rows=query("""SELECT
            COUNT(CASE WHEN run_id=? THEN 1 END) AS replay,
            COUNT(CASE WHEN json_extract(detail,'$.post_date')=? AND json_extract(detail,'$.role')=? THEN 1 END) AS attempts,
            COALESCE(SUM(CASE WHEN json_extract(detail,'$.utc_day')=? THEN json_extract(detail,'$.upper_neurons') END),0) AS reserved
            FROM execution_logs WHERE stage='PHASE9_AI_ADMISSION'""",[key,post_date,role,utc_day])
        if len(rows)==1:
            row=rows[0]
            if row["replay"]:raise SmokeError("Budget admission denied: ticket already consumed")
            if row["attempts"]>=LIMITS[role]:raise SmokeError("Budget admission denied: role limit")
            if row["reserved"]+upper_neurons>remaining_neurons:
                print(f"AI_BUDGET_DENIED role={role} reserved={row['reserved']} requested={upper_neurons} remaining={remaining_neurons}",flush=True)
                raise SmokeError("Budget admission denied: UTC quota")
        raise SmokeError("Budget admission denied: unconfirmed insert")
    return {"ticket":ticket,"admitted":True,"single_use":True}
