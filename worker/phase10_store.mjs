// Future D1 publish-state adapter. No Meta calls. Not deployed.
// A crash in PUBLISHING is intentionally not auto-recovered.
export function makePublishStore(db){
  const q=(sql,...v)=>db.prepare(sql).bind(...v);
  async function one(stmt,err){
    const r=await stmt.all();
    if(r.success!==true||!Array.isArray(r.results)||r.results.length!==1)throw Error(err);
    return r.results[0];
  }
  async function claim(post,hash){
    const r=await q("UPDATE posts SET state='PUBLISHING' WHERE post_id=? AND state='READY' AND manifest_sha256=? AND EXISTS(SELECT 1 FROM reservations WHERE reservations.post_id=posts.post_id AND reservations.publish_date=posts.publish_date) AND NOT EXISTS(SELECT 1 FROM posts other WHERE other.post_id<>posts.post_id AND other.state IN ('PUBLISHING','PUBLISH_UNCERTAIN')) RETURNING post_id",post,hash).all();
    if(r.success!==true||!Array.isArray(r.results))throw Error("CLAIM_UNCONFIRMED");
    return r.results.length===1;
  }
  async function container(post,kind,id){
    if(!["child","parent"].includes(kind)||!/^[0-9]{1,32}$/.test(id))throw Error("CONTAINER_RECEIPT");
    await one(q("INSERT INTO execution_logs(run_id,stage,outcome,detail) SELECT ?, 'PHASE10_CONTAINER', ?, ? WHERE EXISTS(SELECT 1 FROM posts WHERE post_id=? AND state='PUBLISHING') AND NOT EXISTS(SELECT 1 FROM execution_logs WHERE run_id=? AND stage='PHASE10_CONTAINER' AND (detail=? OR (outcome='parent' AND ?='parent'))) RETURNING log_id",post,kind,id,post,post,id,kind),"CONTAINER_UNCONFIRMED");
  }
  async function publishIntent(post,parent,expectedChildren=5){
    if(expectedChildren!==5 && expectedChildren!==6)throw Error("INVALID_CHILD_COUNT");
    await one(q("INSERT INTO execution_logs(run_id,stage,outcome,detail) SELECT ?, 'PHASE10_INTENT','PENDING',? WHERE EXISTS(SELECT 1 FROM posts WHERE post_id=? AND state='PUBLISHING') AND EXISTS(SELECT 1 FROM execution_logs WHERE run_id=? AND stage='PHASE10_CONTAINER' AND outcome='parent' AND detail=?) AND (SELECT COUNT(*) FROM execution_logs WHERE run_id=? AND stage='PHASE10_CONTAINER' AND outcome='child')=? AND NOT EXISTS(SELECT 1 FROM execution_logs WHERE run_id=? AND stage='PHASE10_INTENT') RETURNING log_id",post,parent,post,post,parent,post,expectedChildren,post),"INTENT_UNCONFIRMED");
  }
  async function published(post,id){
    if(!/^[0-9]{1,32}$/.test(id))throw Error("INVALID_MEDIA_ID");
    await one(q("UPDATE posts SET state='PUBLISHED',instagram_media_id=?,published_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE post_id=? AND state='PUBLISHING' AND EXISTS(SELECT 1 FROM execution_logs WHERE run_id=? AND stage='PHASE10_INTENT') RETURNING post_id",id,post,post),"PUBLISH_UNCONFIRMED");
  }
  async function failure(post,state){
    if(!["FAILED","PUBLISH_UNCERTAIN"].includes(state))throw Error("INVALID_FAILURE");
    // If a publish intent exists, never mark FAILED even if caller believes it safe.
    await one(q("UPDATE posts SET state=CASE WHEN EXISTS(SELECT 1 FROM execution_logs WHERE run_id=? AND stage='PHASE10_INTENT') THEN 'PUBLISH_UNCERTAIN' ELSE ? END WHERE post_id=? AND state='PUBLISHING' RETURNING post_id",post,state,post),"FAILURE_UNCONFIRMED");
  }
  return {claim,container,publishIntent,published,failure};
}
