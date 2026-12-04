import test from "node:test";
import assert from "node:assert/strict";
import {runSupervised,readBounded} from "../worker/phase10_runtime.mjs";
import {istDate} from "../worker/phase10_publisher.mjs";
import {readyReceiptDigest} from "../worker/phase9_reservation.mjs";
const now=Date.now();
const config={mode:"SUPERVISED",publishing_enabled:true,live_transport_enabled:true,login_mode:"UNIFIED_LOGIN",graph_host:"https://graph.facebook.com",graph_version:"v27.0"};
const candidate={kind:"VERIFIED_SOURCE",status:"READY",post_id:"p1",publish_date:istDate(now),manifest_sha256:"a".repeat(64),gates:Object.fromEntries(["source_notices","source_rights","relationship","editorial","semantic","render","visual_review","https","budget","launch_approval"].map(k=>[k,"PASS"]))};
const env={DEENFLOW_READY_SIGNING_KEY:"fictional-test-key-only-1234567890123456"};
const deny=()=>{throw Error("unexpected external call");};
async function receipt(){
 const payload_sha256=await readyReceiptDigest(candidate);
 const issued_at=now-1000,expires_at=now+60000;
 const bytes=s=>new TextEncoder().encode(s);
 const key=await crypto.subtle.importKey("raw",bytes(env.DEENFLOW_READY_SIGNING_KEY),{name:"HMAC",hash:"SHA-256"},false,["sign"]);
 const raw=await crypto.subtle.sign("HMAC",key,bytes(["DEENFLOW_READY_V1",payload_sha256,String(issued_at),String(expires_at)].join("\n")));
 return {version:1,purpose:"DEENFLOW_READY",payload_sha256,issued_at,expires_at,signature:Array.from(new Uint8Array(raw),x=>x.toString(16).padStart(2,"0")).join("")};
}
test("runtime is inert unless supervised, explicitly confirmed and enabled",async()=>{
 for(const c of [{...config,mode:"DRY_RUN"},{...config,mode:"AUTO"},{...config,live_transport_enabled:false}]){
 assert.equal((await runSupervised({config:c,env,candidate,confirmed:true,now,db:{prepare:deny},fetcher:deny})).reason,"RELEASE_NOT_ENABLED");
 }
 assert.equal((await runSupervised({config,env,candidate,now,db:{prepare:deny},fetcher:deny})).reason,"RELEASE_NOT_ENABLED");
});
test("invalid or missing signed receipt stops before database or Meta",async()=>{
 assert.equal((await runSupervised({config,env,candidate,confirmed:true,now,db:{prepare:deny},fetcher:deny})).reason,"APPROVAL_RECEIPT");
});
test("valid receipt does not bypass missing READY reservation or current gates",async()=>{
 const r=await receipt();
 const db={prepare:()=>({bind:()=>({first:async()=>null})})};
 assert.equal((await runSupervised({config,env,candidate,receipt:r,confirmed:true,now,db,fetcher:deny})).reason,"READY_RESERVATION");
 let calls=0;const db2={prepare:()=>({bind:()=>({first:async()=>++calls===1?{post_id:"p1",publish_date:istDate(now),state:"READY",manifest_sha256:candidate.manifest_sha256}:{outcome:"HOLD"}})})};
 assert.equal((await runSupervised({config,env,candidate,receipt:r,confirmed:true,now,db:db2,fetcher:deny})).reason,"CURRENT_GATE");
});
test("bounded media rejects arbitrary host and oversize data",async()=>{
 await assert.rejects(readBounded("https://example.com/a.jpg",100,deny),/RUNTIME_MEDIA_URL/);
 const url="https://arkhan752.github.io/deenflow-ai/media/2026-12-04/slide-1.jpg";
 await assert.rejects(readBounded(url,2,async()=>new Response(new Uint8Array([1,2,3]))),/RUNTIME_MEDIA_LIMIT/);
 const r=await readBounded(url,3,async()=>new Response(new Uint8Array([1,2,3]),{headers:{"content-type":"image/jpeg"}}));
 assert.deepEqual([...r.bytes],[1,2,3]);assert.equal(r.type,"image/jpeg");
});
