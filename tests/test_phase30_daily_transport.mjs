import test from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {DatabaseSync} from "node:sqlite";
import {sha256, publishCarousel} from "../worker/phase10_publisher.mjs";
import {makePublishStore} from "../worker/phase10_store.mjs";

// Replay the first reserved six-slide release from the actual archive, entirely offline.
async function replay(duplicateChild = false) {
  const date = "2026-12-08";
  const now = Date.parse(date + "T02:30:00Z");
  const site = new URL("../site/", import.meta.url);
  const base = "https://arkhan752.github.io/deenflow-ai/";
  const bytes = readFileSync(new URL("manifest/" + date + ".json", site));
  const manifest = JSON.parse(bytes);
  const post = {post_id: manifest.post_id, state: "READY", publish_date: date, manifest_sha256: await sha256(bytes)};
  const db = new DatabaseSync(":memory:");
  try {
    db.exec(readFileSync(new URL("../db/migrations/0001_initial.sql", import.meta.url), "utf8"));
    db.exec("INSERT INTO topics(topic_id,title,category) VALUES('t','fixture','fixture')");
    db.prepare("INSERT INTO posts(post_id,topic_id,publish_date,idempotency_key,manifest_sha256) VALUES(?,'t',?,'test',?)").run(post.post_id,date,post.manifest_sha256);
    db.prepare("INSERT INTO reservations(publish_date,post_id) VALUES(?,?)").run(date,post.post_id);
    db.prepare("UPDATE posts SET state='READY' WHERE post_id=?").run(post.post_id);
    const store = makePublishStore({prepare(sql) {
      return {bind(...args) {return {async all() {return {success:true,results:db.prepare(sql).all(...args)};}};}};
    }});
    const children = [];
    let publications = 0;
    async function graph(method, path, params) {
      if (method === "GET" && path === "123") return {id:"123",username:"fixture"};
      if (method === "GET" && path === "123/content_publishing_limit") return {data:[{quota_usage:0,config:{quota_total:100}}]};
      if (method === "GET" && params.fields === "status_code") return {status_code:"FINISHED"};
      if (method === "GET" && params.fields === "id,is_ai_generated") return {id:path,is_ai_generated:true};
      if (path === "123/media" && params.is_carousel_item === "true") {
        const id = String(children.length + 1);
        children.push(id);
        return {id: duplicateChild && id === "6" ? "5" : id};
      }
      if (path === "123/media" && params.media_type === "CAROUSEL") {
        assert.deepEqual(params.children.split(","),children);
        assert.equal(children.length,manifest.slides.length);
        return {id:"789"};
      }
      assert.equal(path,"123/media_publish");
      assert.equal(params.creation_id,"789");
      assert.equal(db.prepare("SELECT COUNT(*) n FROM execution_logs WHERE stage='PHASE10_INTENT'").get().n,1);
      publications++;
      return {id:"987"};
    }
    const result = await publishCarousel({mode:"SUPERVISED",enabled:true,post,date,now,igId:"123",
      loginMode:"UNIFIED_LOGIN", verifyApproval:async()=>true, graph, store,
      read:async url=>{
        assert.ok(url.startsWith(base));
        return {type:url.endsWith(".jpg")?"image/jpeg":"application/json",bytes:readFileSync(new URL(url.slice(base.length),site))};
      }});
    return {state:result.state, publications, children:children.length, stored:db.prepare("SELECT state FROM posts").get().state};
  } finally {db.close();}
}

test("a reserved six-slide carousel passes through the real publish store exactly once",async()=>{
  assert.deepEqual(await replay(),{state:"PUBLISHED",stored:"PUBLISHED",publications:1,children:6});
});
test("a repeated sixth container stops before the publish intent",async()=>{
  assert.deepEqual(await replay(true),{state:"FAILED",stored:"FAILED",publications:0,children:6});
});
