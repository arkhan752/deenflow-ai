"""Bounded source stock and queue planning; candidate stock is not usable stock."""
from phase14_generation import settings
from phase23_source_library import eligible_topics
from phase27_database import queue
def pending_count(records, resolved):
    return sum(r["run_id"] not in resolved for r in records)
def inventory(query,cfg):
    seeds=settings()["candidate_seeds"];records=queue(query)
    blocked_ayahs={s["ayah_id"] for s in seeds.values()}|{r["ayah_id"] for r in query("SELECT ayah_id FROM used_ayahs")}
    blocked_hadiths={s["hadith_provider_id"] for s in seeds.values()}|{r["source_record_id"] for r in query("SELECT source_record_id FROM used_hadiths")}
    for row in records:
        blocked_ayahs.add(row["detail"]["candidate"]["ayah_id"])
        blocked_hadiths.add(row["detail"]["candidate"]["hadith_provider_id"])
    from phase27_approved import available_pairs
    available=len(available_pairs(query,seeds))
    resolved={r["run_id"] for r in query("SELECT DISTINCT run_id FROM execution_logs WHERE stage IN ('PHASE27_PAIR_APPROVAL','PHASE29_DIRECT_APPROVAL') AND outcome IN ('APPROVED','REVOKED')")}
    pending=pending_count(records,resolved)
    return {"verified_unused":available,"pending_review":pending,"needs_replenishment":available<cfg["minimum_verified_inventory"] and pending<cfg["max_pending_candidates"],"blocked_ayahs":blocked_ayahs,"blocked_hadiths":blocked_hadiths}
