// Phase 3 backend foundation. Production write/publish paths fail closed.
// No Meta credentials, external fetches, or scheduled publication.
const TABLES = ["topics","used_ayahs","used_hadiths","posts","reservations","source_registry","verification_logs","execution_logs"];
const headers = {"Content-Type":"application/json; charset=utf-8","Cache-Control":"no-store","X-Content-Type-Options":"nosniff"};
function json(body,status=200){return new Response(JSON.stringify(body),{status,headers});}
async function authorized(request,env){
  const expected=env.INTERNAL_APP_SECRET;
  const actual=request.headers.get("Authorization") || "";
  if(typeof expected!=="string" || expected.length<32 || expected.length>512 || actual.length>520) return false;
  const encoder=new TextEncoder();
  const [a,b]=await Promise.all([crypto.subtle.digest("SHA-256",encoder.encode(actual)),crypto.subtle.digest("SHA-256",encoder.encode("Bearer "+expected))]);
  const aa=new Uint8Array(a),bb=new Uint8Array(b);
  let diff=0;for(let i=0;i<aa.length;i++) diff|=aa[i]^bb[i];
  return diff===0;
}
async function schemaReady(db){
  if(!db) return false;
  const r=await db.prepare("SELECT name FROM sqlite_master WHERE type='table'").all();
  if(r.success!==true) return false;
  const names=new Set(r.results.map(x=>x.name));
  return TABLES.every(t=>names.has(t));
}
function safeID(s){return typeof s==="string" && /^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$/.test(s);}
async function handle(request,env){
  const url=new URL(request.url),path=url.pathname;
  if(path==="/health"){
    if(request.method!=="GET") return json({error:"METHOD_NOT_ALLOWED"},405);
    return json({service:"deenflow-phase3",mode:"DRY_RUN",publishing:false});
  }
  if(!["/internal/history","/internal/status","/internal/reserve"].includes(path))return json({error:"NOT_FOUND"},404);
  if(!await authorized(request,env))return json({error:"UNAUTHORIZED"},401);
  if(!env.DB)return json({error:"DB_NOT_BOUND"},503);
  if(path==="/internal/reserve"){
    if(request.method!=="POST")return json({error:"METHOD_NOT_ALLOWED"},405);
    // Do not reserve unverified scripture or references. Phase 4–7 supplies
    // verified-source record validation, canonical IDs and reviewed hashes.
    // Atomic reservation batch is implemented separately and unit-tested.
    return json({error:"RESERVATIONS_DISABLED",mode:"DRY_RUN"},423);
  }
  if(request.method!=="GET")return json({error:"METHOD_NOT_ALLOWED"},405);
  if(path==="/internal/status"){
    const id=url.searchParams.get("post_id");
    if(id!==null&&!safeID(id))return json({error:"INVALID_POST_ID"},400);
    if(!await schemaReady(env.DB))return json({error:"SCHEMA_NOT_READY"},503);
    if(id===null)return json({mode:"DRY_RUN",database:"READY",publishing:false,reservations:false});
    const row=await env.DB.prepare("SELECT post_id,publish_date,state FROM posts WHERE post_id=?").bind(id).first();
    return row?json({post:row,mode:"DRY_RUN",publishing:false}):json({error:"POST_NOT_FOUND"},404);
  }
  const kind=url.searchParams.get("kind")||"ayah";
  const after=url.searchParams.get("after")||"";
  const rawLimit=url.searchParams.get("limit")||"100";
  if(!["ayah","hadith"].includes(kind)||(!safeID(after)&&after!=="")||!/^\d{1,3}$/.test(rawLimit)||Number(rawLimit)<1||Number(rawLimit)>200)return json({error:"INVALID_PAGINATION"},400);
  const sql=kind==="ayah"?"SELECT ayah_id AS id FROM used_ayahs WHERE ayah_id>? ORDER BY ayah_id LIMIT ?":"SELECT canonical_id AS id FROM used_hadiths WHERE canonical_id>? ORDER BY canonical_id LIMIT ?";
  const r=await env.DB.prepare(sql).bind(after,Number(rawLimit)+1).all();
  if(r.success!==true) return json({error:"DB_UNAVAILABLE"},503);
  const rows=r.results.slice(0,Number(rawLimit));
  return json({kind,ids:rows.map(r=>r.id),next_after:r.results.length>rows.length?rows[rows.length-1].id:null});
}
export default {
  async fetch(request,env){
    try{return await handle(request,env);}catch{return json({error:"BACKEND_UNAVAILABLE"},503);}
  },
  async scheduled(){
    // No cron schedule installed during Phase 3. Even an invoked handler cannot publish.
    console.log("DeenFlow Phase 3 scheduled handler: DRY_RUN; no publication.");
  }
};

// Internal building block: caller must later validate canonical source records,
// rights, exact hashes, and grade before calling; not exposed by the HTTP Worker.
export async function reserveVerifiedBatch(db,p,ayahs,hadith){
  if(!safeID(p.post_id)||!safeID(p.topic_id)||!safeID(p.idempotency_key)||
     !/^\d{4}-\d{2}-\d{2}$/.test(p.publish_date)||!Array.isArray(ayahs)||ayahs.length<1||ayahs.length>30)throw new Error("INVALID_RESERVATION");
  const isHash=s=>typeof s==="string"&&/^[a-f0-9]{64}$/.test(s);
  const ids=new Set();
  for(const a of ayahs){
    if(!/^\d{1,3}:\d{1,3}$/.test(a.ayah_id)||ids.has(a.ayah_id)||!safeID(a.source_id)||!isHash(a.text_sha256))throw new Error("INVALID_AYAH");
    ids.add(a.ayah_id);
  }
  if(!safeID(hadith.canonical_id)||!safeID(hadith.source_id)||!safeID(hadith.source_record_id)||typeof hadith.collection_reference!=="string"||!hadith.collection_reference||hadith.collection_reference.length>250||hadith.grade!=="صحيح"||!isHash(hadith.text_sha256))throw new Error("INVALID_HADITH");
  // The INSERT into posts intentionally fails NOT NULL if the topic is disabled/missing.
  const statements=[db.prepare("INSERT INTO posts(post_id,topic_id,publish_date,idempotency_key) VALUES (?,(SELECT topic_id FROM topics WHERE topic_id=? AND enabled=1),?,?)").bind(p.post_id,p.topic_id,p.publish_date,p.idempotency_key),
    db.prepare("INSERT INTO reservations(publish_date,post_id) VALUES (?,?)").bind(p.publish_date,p.post_id)];
  // Conditional source lookup fails NOT NULL if approval is missing, within the same transaction.
  const source="(SELECT source_id FROM source_registry WHERE source_id=? AND rights_status='APPROVED' AND roman_script_allowed=1 AND social_media_allowed=1)";
  for(const a of ayahs)statements.push(db.prepare("INSERT INTO used_ayahs(ayah_id,post_id,source_id,text_sha256) VALUES (?,?,"+source+",?)").bind(a.ayah_id,p.post_id,a.source_id,a.text_sha256));
  statements.push(db.prepare("INSERT INTO used_hadiths(canonical_id,post_id,source_id,source_record_id,collection_reference,grade,text_sha256) VALUES (?,?,"+source+",?,?,?,?)").bind(hadith.canonical_id,p.post_id,hadith.source_id,hadith.source_record_id,hadith.collection_reference,hadith.grade,hadith.text_sha256));
  const result=await db.batch(statements);
  if(!Array.isArray(result)||result.length!==statements.length||result.some(x=>x.success!==true))throw new Error("RESERVATION_NOT_CONFIRMED");
  return {post_id:p.post_id,state:"DRAFT"};
}
