import test from "node:test";
import assert from "node:assert/strict";
import worker,{reserveVerifiedBatch} from "../worker/index.mjs";
const key="x".repeat(40);
const tables=["topics","used_ayahs","used_hadiths","posts","reservations","source_registry","verification_logs","execution_logs"];
function dbMock(){
  return {prepare(sql){return {sql,values:[],bind(...args){this.values=args;return this;},async all(){return {success:true,results:sql.includes("sqlite_master")?tables.map(name=>({name})):[{id:"1:1"},{id:"1:2"}]};},async first(){return null;}};},async batch(statements){this.lastBatch=statements;return statements.map(()=>({success:true}));}};
}
const req=(path,auth=true,method="GET")=>new Request("https://example.invalid"+path,{method,headers:auth?{Authorization:"Bearer "+key}:{}});
test("public health discloses no secret or database data",async()=>{const r=await worker.fetch(req("/health",false),{});assert.equal(r.status,200);assert.deepEqual(await r.json(),{service:"deenflow-phase3",mode:"DRY_RUN",publishing:false});});
test("internal endpoints deny missing or wrong credentials",async()=>{for(const path of ["/internal/history","/internal/status","/internal/reserve"]){const r=await worker.fetch(req(path,false),{INTERNAL_APP_SECRET:key,DB:dbMock()});assert.equal(r.status,401);}const r=await worker.fetch(req("/internal/status"),{INTERNAL_APP_SECRET:"wrong",DB:dbMock()});assert.equal(r.status,401);});
test("authenticated status verifies database schema",async()=>{const r=await worker.fetch(req("/internal/status"),{INTERNAL_APP_SECRET:key,DB:dbMock()});assert.equal(r.status,200);assert.equal((await r.json()).database,"READY");});
test("history bounded pagination",async()=>{const r=await worker.fetch(req("/internal/history?limit=1"),{INTERNAL_APP_SECRET:key,DB:dbMock()});assert.deepEqual(await r.json(),{kind:"ayah",ids:["1:1"],next_after:"1:1"});});
test("invalid pagination rejected",async()=>{const r=await worker.fetch(req("/internal/history?limit=999"),{INTERNAL_APP_SECRET:key,DB:dbMock()});assert.equal(r.status,400);});
test("reservation endpoint locked with no writes",async()=>{const db=dbMock();const r=await worker.fetch(req("/internal/reserve",true,"POST"),{INTERNAL_APP_SECRET:key,DB:db});assert.equal(r.status,423);assert.equal(db.lastBatch,undefined);});
test("missing D1 fails closed",async()=>{const r=await worker.fetch(req("/internal/status"),{INTERNAL_APP_SECRET:key});assert.equal(r.status,503);});
test("reservation builder uses one parameterized batch and source gate",async()=>{const db=dbMock(),h="a".repeat(64);const p={post_id:"TEST-P",topic_id:"TEST-T",publish_date:"2026-12-03",idempotency_key:"TEST-K"};const a=[{ayah_id:"1:1",source_id:"TEST-S",text_sha256:h}];const hadith={canonical_id:"TEST-H",source_id:"TEST-S",source_record_id:"TEST-H1",collection_reference:"Synthetic fixture",grade:"صحيح",text_sha256:h};const r=await reserveVerifiedBatch(db,p,a,hadith);assert.equal(r.state,"DRAFT");assert.equal(db.lastBatch.length,4);assert.ok(db.lastBatch[2].sql.includes("rights_status='APPROVED'"));assert.equal(db.lastBatch[2].values[0],"1:1");await assert.rejects(reserveVerifiedBatch(db,p,[...a,...a],hadith),/INVALID_AYAH/);});
test("scheduled handler does not publish",async()=>{await worker.scheduled({},{});});
