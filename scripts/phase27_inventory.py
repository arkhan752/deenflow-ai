"""Bounded source stock and queue planning; candidate stock is not usable stock."""
from phase14_generation import settings
from phase23_source_library import eligible_topics
from phase27_database import queue
def inventory(query,cfg):
    seeds=settings()["candidate_seeds"];records=queue(query)
    blocked_ayahs={s["ayah_id"] for s in seeds.values()}|{r["ayah_id"] for r in query("SELECT ayah_id FROM used_ayahs")}
    blocked_hadiths={s["hadith_provider_id"] for s in seeds.values()}|{r["source_record_id"] for r in query("SELECT source_record_id FROM used_hadiths")}
    for row in records:
        blocked_ayahs.add(row["detail"]["candidate"]["ayah_id"])
        blocked_hadiths.add(row["detail"]["candidate"]["hadith_provider_id"])
    from phase27_approved import available_pairs
    available=len(available_pairs(query,seeds))
    return {"verified_unused":available,"pending_review":len(records),"needs_replenishment":available<cfg["minimum_verified_inventory"] and len(records)<cfg["max_pending_candidates"],"blocked_ayahs":blocked_ayahs,"blocked_hadiths":blocked_hadiths}
