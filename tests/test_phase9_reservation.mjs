// Isolated in-memory SQLite adapter for D1 batch transaction semantics.
// All approvals and records here are fictional tests, never persisted.
import test from "node:test";
import assert from "node:assert/strict";
import {DatabaseSync} from "node:sqlite";
import {readFileSync} from "node:fs";
import {reserveReady,readyReceiptDigest,reserveWithReceipt,verifyReadyReceipt} from "../worker/phase9_reservation.mjs";
const h="a".repeat(64);
function setup(){
 const sql=new DatabaseSync(":memory:");
 sql.exec("PRAGMA foreign_keys=ON");
 for(const file of ["0001_initial.sql","0002_topic_intelligence.sql","0003_editorial.sql","0004_daily_automation.sql"])
   sql.exec(readFileSync(new URL("../db/migrations/"+file,import.meta.url),"utf8"));
 sql.exec("INSERT INTO topics(topic_id,title,category) VALUES('fixture-topic','Fixture','fixture'); INSERT INTO topic_concepts VALUES('fixture-topic','fixture-concept','fixture');");
 for(const id of ["fixture-q","fixture-ur","fixture-h"])
   sql.prepare("INSERT INTO source_registry(source_id,provider,edition,source_url,terms_url,source_version,rights_status,social_media_allowed,evidence_id,reviewed_at) VALUES(?, 'fixture','fixture','https://example.invalid','https://example.invalid','1','APPROVED',1,'fixture','2026-12-04')").run(id);
 sql.prepare("INSERT INTO hadith_alias_registry VALUES('fixture-h','fixture-rec','fixture-canon','Fixture reference','fixture','2026-12-04','VERIFIED')").run();
 sql.prepare("INSERT INTO editorial_relationships VALUES('fixture-rel','fixture-topic','1:1','fixture-canon',?,'THEMATIC','fixture','[]','APPROVED','fixture-reviewer','2026-12-04')").run(h);
 sql.prepare("INSERT INTO editorial_drafts(draft_id,kind,evidence_sha256,draft_sha256,writer_json,draft_json,writer_model,writer_prompt_sha256,critic_model,critic_prompt_sha256,critic_json,state,reviewed_at) VALUES('fixture-draft','VERIFIED_SOURCE',?,?,'{}',?,'fixture',?,'fixture',?,'{}','CRITIC_PASS','2026-12-04')").run(h,h,JSON.stringify({publishable:false,mode:"DRY_RUN",slides:[1,2,3,4,5]}),h,h);
 const db={prepare(s){return {s,v:[],bind(...v){this.v=v;return this;}}},async batch(stmts){
   sql.exec("BEGIN");
   try{for(const x of stmts)sql.prepare(x.s).run(...x.v);sql.exec("COMMIT");return stmts.map(()=>({success:true}));}
   catch(e){sql.exec("ROLLBACK");throw e;}
 }};
 const p={kind:"VERIFIED_SOURCE",status:"READY",post_id:"fixture-post",topic_id:"fixture-topic",idempotency_key:"fixture-key",concept_id:"fixture-concept",relationship_id:"fixture-rel",draft_id:"fixture-draft",quran_source_id:"fixture-q",translation_source_id:"fixture-ur",publish_date:"2026-12-05",manifest_sha256:h,evidence_sha256:h,visual_sha256:h,semantic_text_sha256:h,ayah:{id:"1:1",text_sha256:h},hadith:{source_id:"fixture-h",source_record_id:"fixture-rec",canonical_id:"fixture-canon",grade:"صحيح",collection_reference:"Fixture reference",text_sha256:h},embedding_model:"fixture",embedding:Array.from({length:1024},(_,i)=>i===0?1:0),history_ids:[],gates:Object.fromEntries(["source_notices","source_rights","relationship","editorial","semantic","render","visual_review","https","budget","launch_approval"].map(k=>[k,"PASS"]))};
 return {db,sql,p};
}
const trusted=async()=>true;
const count=(sql,t)=>sql.prepare("SELECT count(*) AS n FROM "+t).get().n;
test("atomic READY fixture includes metadata and both reference locks",async()=>{const {db,sql,p}=setup();assert.equal((await reserveReady(db,p,trusted)).state,"READY");for(const t of ["posts","reservations","used_ayahs","used_hadiths","post_topic_metadata"])assert.equal(count(sql,t),1);sql.close();});
test("missing trusted verifier or HOLD never writes",async()=>{const {db,sql,p}=setup();await assert.rejects(reserveReady(db,p,async()=>false),/UNTRUSTED/);p.gates.semantic="HOLD";await assert.rejects(reserveReady(db,p,trusted),/INVALID/);assert.equal(count(sql,"posts"),0);sql.close();});
test("source revoked causes full rollback",async()=>{const {db,sql,p}=setup();sql.exec("UPDATE source_registry SET rights_status='REVOKED' WHERE source_id='fixture-h'");await assert.rejects(reserveReady(db,p,trusted));for(const t of ["posts","reservations","used_ayahs","used_hadiths","post_topic_metadata"])assert.equal(count(sql,t),0);sql.close();});
test("duplicate references rollback second date",async()=>{const {db,sql,p}=setup();await reserveReady(db,p,trusted);const next={...p,post_id:"fixture-next",idempotency_key:"fixture-next-key",publish_date:"2026-12-25",history_ids:[p.post_id]};await assert.rejects(reserveReady(db,next,trusted));for(const t of ["posts","reservations","used_ayahs","used_hadiths"])assert.equal(count(sql,t),1);sql.close();});
test("missing relationship or stale history blocks",async()=>{const {db,sql,p}=setup();await assert.rejects(reserveReady(db,{...p,relationship_id:"missing"},trusted));await assert.rejects(reserveReady(db,{...p,history_ids:["missing"]},trusted));assert.equal(count(sql,"posts"),0);sql.close();});

test("signed receipt binds exact candidate, has short expiry and cannot be replayed into another date",async()=>{
 const {db,sql,p}=setup(),now=Date.parse("2026-12-04T13:17:00Z"),key="fictional-unit-test-key-not-production-123";
 const bytes=x=>new TextEncoder().encode(x),hex=b=>Array.from(new Uint8Array(b),v=>v.toString(16).padStart(2,"0")).join("");
 const receipt={version:1,purpose:"DEENFLOW_READY",payload_sha256:await readyReceiptDigest(p),issued_at:now,expires_at:now+60000};
 const k=await crypto.subtle.importKey("raw",bytes(key),{name:"HMAC",hash:"SHA-256"},false,["sign"]);
 receipt.signature=hex(await crypto.subtle.sign("HMAC",k,bytes(["DEENFLOW_READY_V1",receipt.payload_sha256,String(now),String(now+60000)].join("\n"))));
 assert.equal(await verifyReadyReceipt(p,receipt,key,now),true);
 assert.equal(await verifyReadyReceipt({...p,publish_date:"2026-12-06"},receipt,key,now),false);
 assert.equal(await verifyReadyReceipt(p,receipt,key,now+60000),false);
 assert.equal(await verifyReadyReceipt(p,receipt,key+"wrong",now),false);
 await assert.rejects(reserveWithReceipt(db,p,{...receipt,signature:"0".repeat(64)},key,now),/UNTRUSTED/);
 assert.equal(count(sql,"posts"),0);
 assert.equal((await reserveWithReceipt(db,p,receipt,key,now)).state,"READY");
 await assert.rejects(reserveWithReceipt(db,p,receipt,key,now));
 assert.equal(count(sql,"posts"),1);sql.close();
});
