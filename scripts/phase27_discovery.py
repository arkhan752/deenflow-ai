"""Bounded official-provider discovery; titles are processed in memory only."""
import re
from source_common import read_json,positive_id,SourceError
from hadith_source import BASE
def discover(cfg,day,blocked_ayahs,blocked_hadiths,fetch=read_json):
    catalog,_=fetch(BASE+"/categories/list/?language=en")
    if not isinstance(catalog,list):raise SourceError("CATEGORY_SCHEMA")
    categories={positive_id(x["id"]):x for x in catalog if isinstance(x,dict) and "id" in x}
    rules=cfg["topics"];limit=cfg["max_new_candidates"];out=[]
    # Rotate topics and bounded pages over successive calendar days.
    offset=day.toordinal()%len(rules)
    for i in range(min(len(rules),cfg["max_category_requests"])):
        rule=rules[(offset+i)%len(rules)]
        cat=categories.get(rule["category_id"])
        if not cat or str(cat.get("title","")).casefold()!=rule["category_title"].casefold():continue
        count=int(cat.get("hadeeths_count",0))
        if count<=0:continue
        page=1+(day.toordinal()//len(rules))%max(1,(count+cfg["page_size"]-1)//cfg["page_size"])
        url=BASE+"/hadeeths/list/?language=en&category_id="+rule["category_id"]+"&page="+str(page)+"&per_page="+str(cfg["page_size"])
        obj,_=fetch(url)
        if not isinstance(obj,dict) or not isinstance(obj.get("data"),list):raise SourceError("LIST_SCHEMA")
        for row in obj["data"]:
            if not isinstance(row,dict):raise SourceError("RECORD_SCHEMA")
            hid=positive_id(row.get("id"))
            if hid in blocked_hadiths or not isinstance(row.get("title"),str):continue
            terms=[k for k in rule["keywords"] if re.search(r"\b"+re.escape(k)+r"\b",row["title"],re.I)]
            if not terms:continue
            ayah=next((a for a in rule["ayah_ids"] if a not in blocked_ayahs),None)
            if ayah is None:break
            out.append({"topic_id":rule["topic_id"],"ayah_id":ayah,"hadith_provider_id":hid,"category_id":rule["category_id"],"matched_keywords":terms})
            blocked_ayahs.add(ayah);blocked_hadiths.add(hid)
            if len(out)>=limit:return out
    return out
