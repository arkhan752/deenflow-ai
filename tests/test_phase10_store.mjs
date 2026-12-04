import test from "node:test";
import assert from "node:assert/strict";
import {DatabaseSync} from "node:sqlite";
import {readFileSync} from "node:fs";
import {makePublishStore} from "../worker/phase10_store.mjs";
import cron,{auditSchedule} from "../worker/phase10_cron.mjs";
function setup(){
 const sql=new DatabaseSync(":memory:");
 sql.exec("PRAGMA foreign_keys=ON");
 sql.exec(readFileSync(new URL("../db/migrations/0001_initial.sql",import.meta.url),"utf8"));
 sql.exec("INSERT INTO topics(topic_id,title,category) VALUES('t','fixture','fixture'); INSERT INTO posts(post_id,topic_id,publish_date,idempotency_key,manifest_sha256) VALUES('p','t','2026-12-04','k','fixturehash'); INSERT INTO reservations(publish_date,post_id) VALUES('2026-12-04','p'); UPDATE posts SET state='READY' WHERE post_id='p';");
 const db={prepare(s){return {v:[],bind(...v){this.v=v;return this;},async all(){return {success:true,results:sql.prepare(s).all(...this.v)};},async first(){return sql.prepare(s).get(...this.v)||null;}};}};
 return {sql,db,store:makePublishStore(db)};
}
async function prepare(s){assert.equal(await s.claim("p","fixturehash"),true);for(let i=1;i<=5;i++)await s.container("p","child",String(i));await s.container("p","parent","9");}
test("atomic claim and durable unique publish intent",async()=>{const {sql,store}=setup();await prepare(store);assert.equal(await store.claim("p","fixturehash"),false);await store.publishIntent("p","9");await assert.rejects(store.publishIntent("p","9"));await store.published("p","10");assert.deepEqual({...sql.prepare("SELECT state,instagram_media_id FROM posts").get()},{state:"PUBLISHED",instagram_media_id:"10"});sql.close();});
test("failure after intent cannot become retryable",async()=>{const {sql,store}=setup();await prepare(store);await store.publishIntent("p","9");await store.failure("p","FAILED");assert.equal(sql.prepare("SELECT state FROM posts").get().state,"PUBLISH_UNCERTAIN");assert.equal(await store.claim("p","fixturehash"),false);sql.close();});
test("cannot record publish without intent or five distinct children",async()=>{const {sql,store}=setup();await store.claim("p","fixturehash");await store.container("p","child","1");await assert.rejects(store.container("p","child","1"));await store.container("p","parent","9");await assert.rejects(store.publishIntent("p","9"));await assert.rejects(store.published("p","10"));sql.close();});
test("dry-run cron reads READY but cannot publish or claim",async()=>{const {sql,db}=setup();const result=await auditSchedule({DB:db},Date.parse("2026-12-04T02:30:00Z"));assert.equal(result.state,"READY");assert.equal(result.publishing,false);assert.equal(result.token_status,"UNKNOWN");assert.equal(sql.prepare("SELECT state FROM posts").get().state,"READY");const res=await cron.fetch(new Request("https://example.invalid/health"),{});assert.equal((await res.json()).publishing,false);sql.close();});

test("dry-run cron holds with no reservation and never writes",async()=>{
 const {sql,db}=setup();
 const result=await auditSchedule({DB:db},Date.parse("2026-12-05T02:30:00Z"));
 assert.equal(result.date,"2026-12-05");
 assert.equal(result.state,"NO_READY_POST");
 assert.equal(result.publishing,false);
 assert.equal(sql.prepare("SELECT state FROM posts").get().state,"READY");
 sql.close();
});
test("dry-run cron uses IST date boundary and fails closed without DB",async()=>{
 const {sql,db}=setup();
 const result=await auditSchedule({DB:db},Date.parse("2026-12-03T18:30:00Z"));
 assert.equal(result.date,"2026-12-04");
 assert.equal(result.state,"READY");
 await assert.rejects(auditSchedule({},Date.parse("2026-12-04T02:30:00Z")),/DB_NOT_BOUND/);
 for(const [method,path] of [["POST","/health"],["GET","/publish"],["POST","/publish"]]){
  const res=await cron.fetch(new Request("https://example.invalid"+path,{method}),{});
  assert.equal(res.status,404);
 }
 sql.close();
});
