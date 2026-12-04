// Future internal Worker reservation builder. Not imported by deployed Worker.
// Caller must authenticate independent reviewer and source/media receipts.
// This module never calls Meta or exposes a route.
const hash=x=>typeof x==="string"&&/^[a-f0-9]{64}$/.test(x);
const id=x=>typeof x==="string"&&/^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$/.test(x);
const required=["source_notices","source_rights","relationship","editorial","semantic","render","visual_review","https","budget","launch_approval"];
export async function reserveReady(db,p,verifyTrustedReceipt){
  if(!p||p.kind!=="VERIFIED_SOURCE"||p.status!=="READY"||typeof verifyTrustedReceipt!=="function")throw Error("REAL_RESERVATION_DISABLED");
  if(![p.post_id,p.topic_id,p.idempotency_key,p.concept_id,p.relationship_id,p.draft_id,p.quran_source_id,p.translation_source_id,p.hadith?.source_id,p.hadith?.source_record_id,p.hadith?.canonical_id].every(id)||
    ![p.manifest_sha256,p.evidence_sha256,p.visual_sha256,p.semantic_text_sha256,p.ayah?.text_sha256,p.hadith?.text_sha256].every(hash)||
    !/^\d{4}-\d{2}-\d{2}$/.test(p.publish_date)||!/^[1-9]\d{0,2}:[1-9]\d{0,2}$/.test(p.ayah?.id)||p.hadith?.grade!=="صحيح"||
    typeof p.hadith.collection_reference!=="string"||!p.hadith.collection_reference||p.hadith.collection_reference.length>250||
    typeof p.embedding_model!=="string"||!Array.isArray(p.embedding)||p.embedding.length!==1024||!p.embedding.every(Number.isFinite)||!p.embedding.some(x=>x!==0)||
    !Array.isArray(p.history_ids)||p.history_ids.length>10000||!p.history_ids.every(id)||new Set(p.history_ids).size!==p.history_ids.length||
    !p.gates||required.some(k=>p.gates[k]!=="PASS"))throw Error("INVALID_READY_INPUT");
  // The supplied verifier must be trusted server-side logic, NOT a caller-provided boolean.
  // No such verifier is deployed yet. Offline tests use explicitly fictional receipts.
  if(await verifyTrustedReceipt(p)!==true)throw Error("UNTRUSTED_RECEIPT");
  const q=(sql,...v)=>db.prepare(sql).bind(...v);
  const source="(SELECT source_id FROM source_registry WHERE source_id=? AND rights_status='APPROVED' AND social_media_allowed=1)";
  const active="(state IN ('PUBLISHED','PUBLISHING','PUBLISH_UNCERTAIN') OR EXISTS(SELECT 1 FROM reservations r WHERE r.post_id=posts.post_id))";
  // NOT NULL topic_id enforces all conditional checks inside the same transaction.
  const batch=[
    q("INSERT INTO posts(post_id,topic_id,publish_date,idempotency_key,manifest_sha256) VALUES(?,(SELECT topic_id FROM topics WHERE topic_id=? AND enabled=1 AND NOT EXISTS(SELECT 1 FROM posts WHERE state='PUBLISH_UNCERTAIN') AND (SELECT COUNT(*) FROM posts WHERE "+active+")=json_array_length(?) AND NOT EXISTS(SELECT 1 FROM posts WHERE "+active+" AND post_id NOT IN (SELECT value FROM json_each(?))) AND EXISTS(SELECT 1 FROM editorial_relationships WHERE relationship_id=? AND topic_id=? AND ayah_id=? AND canonical_hadith_id=? AND evidence_sha256=? AND status='APPROVED') AND EXISTS(SELECT 1 FROM editorial_drafts WHERE draft_id=? AND kind='VERIFIED_SOURCE' AND evidence_sha256=? AND state='CRITIC_PASS') AND "+source+" IS NOT NULL),?,?,?)",
       p.post_id,p.topic_id,JSON.stringify(p.history_ids),JSON.stringify(p.history_ids),p.relationship_id,p.topic_id,p.ayah.id,p.hadith.canonical_id,p.evidence_sha256,p.draft_id,p.evidence_sha256,p.translation_source_id,p.publish_date,p.idempotency_key,p.manifest_sha256),
    q("INSERT INTO post_topic_metadata(post_id,concept_id,visual_sha256,semantic_text_sha256,embedding_model,embedding_json,similarity_status,source_relevance_status) VALUES(?,?,?,?,?,?,'PASS','PASS')",p.post_id,p.concept_id,p.visual_sha256,p.semantic_text_sha256,p.embedding_model,JSON.stringify(p.embedding)),
    q("INSERT INTO reservations(publish_date,post_id) VALUES(?,?)",p.publish_date,p.post_id),
    q("INSERT INTO used_ayahs(ayah_id,post_id,source_id,text_sha256) VALUES(?,?,"+source+",?)",p.ayah.id,p.post_id,p.quran_source_id,p.ayah.text_sha256),
    q("INSERT INTO used_hadiths(canonical_id,post_id,source_id,source_record_id,collection_reference,grade,text_sha256) VALUES(?,?,"+source+",?,?,?,?)",p.hadith.canonical_id,p.post_id,p.hadith.source_id,p.hadith.source_record_id,p.hadith.collection_reference,p.hadith.grade,p.hadith.text_sha256),
    q("UPDATE posts SET state='READY' WHERE post_id=? AND state='DRAFT'",p.post_id)
  ];
  // D1 batch is transactional. On timeout, reconcile exact idempotency key before any retry.
  const result=await db.batch(batch);
  if(!Array.isArray(result)||result.length!==batch.length||result.some(r=>r.success!==true))throw Error("RESERVATION_UNCONFIRMED");
  return {post_id:p.post_id,state:"READY"};
}

// Receipt binds the entire READY candidate, not a caller-supplied PASS boolean.
// A separate trusted approval service must hold the HMAC key and issue receipts
// only after independent source, editorial, visual and owner verification.
const utf8=x=>new TextEncoder().encode(x);
const toHex=b=>Array.from(new Uint8Array(b),x=>x.toString(16).padStart(2,"0")).join("");
function canonical(value){
  if(value===null||typeof value==="string"||typeof value==="boolean")return JSON.stringify(value);
  if(typeof value==="number"&&Number.isFinite(value))return JSON.stringify(value);
  if(Array.isArray(value))return "["+value.map(canonical).join(",")+"]";
  if(value&&typeof value==="object"&&Object.getPrototypeOf(value)===Object.prototype)return "{"+Object.keys(value).sort().map(k=>JSON.stringify(k)+":"+canonical(value[k])).join(",")+"}";
  throw Error("RECEIPT_CANONICAL");
}
export async function readyReceiptDigest(candidate){
  const encoded=utf8(canonical(candidate));
  if(encoded.length>131072)throw Error("RECEIPT_SIZE");
  return toHex(await crypto.subtle.digest("SHA-256",encoded));
}
export async function verifyReadyReceipt(candidate,receipt,key,now=Date.now()){
  try{
    if(typeof key!=="string"||utf8(key).length<32||!receipt||receipt.version!==1||receipt.purpose!=="DEENFLOW_READY"||!hash(receipt.payload_sha256)||!hash(receipt.signature)||!Number.isSafeInteger(now)||!Number.isSafeInteger(receipt.issued_at)||!Number.isSafeInteger(receipt.expires_at)||receipt.issued_at>now||receipt.expires_at<=now||receipt.expires_at-receipt.issued_at>900000||receipt.expires_at<=receipt.issued_at)return false;
    if(await readyReceiptDigest(candidate)!==receipt.payload_sha256)return false;
    const message=["DEENFLOW_READY_V1",receipt.payload_sha256,String(receipt.issued_at),String(receipt.expires_at)].join("\n");
    const imported=await crypto.subtle.importKey("raw",utf8(key),{name:"HMAC",hash:"SHA-256"},false,["verify"]);
    const signature=Uint8Array.from(receipt.signature.match(/../g),x=>parseInt(x,16));
    return await crypto.subtle.verify("HMAC",imported,signature,utf8(message));
  }catch{return false;}
}
export async function reserveWithReceipt(db,candidate,receipt,serverKey,now=Date.now()){
  // This function is not routed or deployed until an independent trusted signer
  // is configured. DB uniqueness and current approvals still apply in reserveReady.
  return reserveReady(db,candidate,p=>verifyReadyReceipt(p,receipt,serverKey,now));
}
