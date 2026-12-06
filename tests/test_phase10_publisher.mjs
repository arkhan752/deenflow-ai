import test from "node:test";
import assert from "node:assert/strict";
import {istDate,tokenStatus,sha256,publishCarousel,makeGraph,evaluatePilot,validateManifest} from "../worker/phase10_publisher.mjs";
const now=Date.parse("2026-12-04T02:30:00Z"),date="2026-12-04",day=86400000;
async function setup(){
 const jpg=new Uint8Array([255,216,1,2,255,217]),h=await sha256(jpg);
 const m={kind:"VERIFIED_SOURCE",status:"READY",verification_status:"PASS",publishable:true,post_date:date,post_id:"fixture",caption:"Fictional protocol test",source_ids:["test-a","test-b"],slides:Array.from({length:5},(_,i)=>({position:i+1,url:"https://arkhan752.github.io/deenflow-ai/media/"+date+"/slide-"+(i+1)+".jpg",sha256:h,dimensions:[1080,1350]}))};
 const bytes=new TextEncoder().encode(JSON.stringify(m));
 const post={post_id:"fixture",state:"READY",publish_date:date,manifest_sha256:await sha256(bytes)};
 const events=[];let n=100;
 const store={claim:async()=>{events.push("claim");return true;},container:async(_,kind)=>events.push(kind),publishIntent:async()=>events.push("intent"),published:async()=>events.push("published"),failure:async(_,state)=>events.push(state)};
 const graph=async(method,path,params)=>{events.push(method+" "+path);if(method==="GET")return {status_code:"FINISHED"};return {id:String(++n)};};
 const input={mode:"SUPERVISED",enabled:true,post,date,read:async url=>({type:url.endsWith(".jpg")?"image/jpeg":"application/json",bytes:url.endsWith(".jpg")?jpg:bytes}),graph,store,igId:"123",verifyApproval:async()=>true,now,issued:now-day,expires:now+59*day};
 return {input,events,m};
}
test("IST clock and token renewal threshold",()=>{assert.equal(istDate(now),date);assert.equal(tokenStatus(now,now-45*day,now+15*day),"RENEWAL_DUE");assert.equal(tokenStatus(now,now-day,now),"EXPIRED");assert.equal(tokenStatus(now,undefined,undefined),"UNKNOWN");});
test("dry run makes no network or store calls",async()=>{const {input,events}=await setup();assert.equal((await publishCarousel({...input,mode:"DRY_RUN",read:()=>{throw Error("network")}})).state,"DRY_RUN");assert.deepEqual(events,[]);});
test("five children, one parent and only one publish after durable intent",async()=>{const {input,events}=await setup();assert.equal((await publishCarousel(input)).state,"PUBLISHED");assert.equal(events.filter(x=>x==="child").length,5);assert.equal(events.filter(x=>x==="parent").length,1);assert.equal(events.filter(x=>x==="POST 123/media_publish").length,1);assert.ok(events.indexOf("intent")<events.indexOf("POST 123/media_publish"));});
test("duplicate claim cannot call Meta",async()=>{const {input,events}=await setup();input.store.claim=async()=>false;assert.equal((await publishCarousel(input)).state,"SKIP_DUPLICATE");assert.deepEqual(events,[]);});
test("timeout after publish intent is uncertain and never replayed",async()=>{const {input,events}=await setup();const g=input.graph;input.graph=async(...args)=>{if(args[1].endsWith("/media_publish")){events.push("publish-timeout");throw Error("timeout");}return g(...args);};assert.equal((await publishCarousel(input)).state,"PUBLISH_UNCERTAIN");assert.equal(events.filter(x=>x==="publish-timeout").length,1);});
test("processing error fails without publish",async()=>{const {input,events}=await setup();const g=input.graph;input.graph=async(...args)=>args[0]==="GET"?{status_code:"ERROR"}:g(...args);assert.equal((await publishCarousel(input)).state,"FAILED");assert.ok(!events.includes("intent"));});
test("manifest hash or media mutation blocks before claim",async()=>{const {input,events}=await setup();input.post.manifest_sha256="0".repeat(64);await assert.rejects(publishCarousel(input),/MANIFEST_HASH/);assert.deepEqual(events,[]);const v=await setup();const read=v.input.read;v.input.read=async url=>url.endsWith(".jpg")?{type:"image/jpeg",bytes:new Uint8Array([255,216,0,0])}:read(url);await assert.rejects(publishCarousel(v.input),/MEDIA_HASH/);assert.deepEqual(v.events,[]);});
test("approval or expired token fails closed",async()=>{const {input,events}=await setup();assert.equal((await publishCarousel({...input,verifyApproval:async()=>false})).state,"HOLD");assert.equal((await publishCarousel({...input,expires:now})).state,"HOLD");assert.deepEqual(events,[]);});
test("graph client restricts host and keeps token out of URL",async()=>{let seen;const g=makeGraph({META_GRAPH_VERSION:"v27.0",META_IG_USER_ID:"123",META_ACCESS_TOKEN:"fictional-token"},async(url,opts)=>{seen={url,opts};return new Response('{"id":"123"}');});await g("POST","123/media",{image_url:"https://example.invalid/fixture.jpg"});assert.ok(seen.url.startsWith("https://graph.instagram.com/"));assert.ok(!seen.url.includes("fictional-token"));assert.equal(seen.opts.redirect,"error");await assert.rejects(g("GET","https://example.invalid"),/META_PATH/);});

test("Unified Login transport uses fixed Facebook Graph host and rejects arbitrary mode",async()=>{
 const env={META_LOGIN_MODE:"UNIFIED_LOGIN",META_GRAPH_VERSION:"v27.0",META_IG_USER_ID:"123",META_ACCESS_TOKEN:"fixture"};
 let seen;
 const g=makeGraph(env,async(url,opts)=>{seen={url,opts};return new Response('{"id":"123"}');});
 await g("GET","123",{fields:"id,username"});
 assert.equal(seen.url,"https://graph.facebook.com/v27.0/123?fields=id%2Cusername");
 assert.equal(seen.opts.headers.Authorization,"Bearer fixture");
 assert.equal(seen.opts.redirect,"error");
 assert.throws(()=>makeGraph({...env,META_LOGIN_MODE:"https://example.invalid"},async()=>{}),/META_LOGIN_MODE/);
});

test("Unified token with no expiry uses live account and quota validation",async()=>{
 const {input,events}=await setup();const g=input.graph;
 input.graph=async(method,path,params)=>{
   if(method==="GET"&&path==="123")return {id:"123",username:"fixture"};
   if(method==="GET"&&path==="123/content_publishing_limit")return {data:[{quota_usage:0,config:{quota_total:100}}]};
   return g(method,path,params);
 };
 assert.equal((await publishCarousel({...input,loginMode:"UNIFIED_LOGIN",issued:undefined,expires:undefined})).state,"PUBLISHED");
 assert.equal(events.filter(x=>x==="POST 123/media_publish").length,1);
});
test("Unified revoked, wrong account and exhausted quota fail before claim",async()=>{
 for(const mode of ["revoked","wrong","exhausted","unknown"]){
  const {input,events}=await setup();
  input.graph=async(method,path)=>{
   if(mode==="revoked")throw Error("META_HTTP_401");
   if(path==="123")return {id:mode==="wrong"?"999":"123",username:"fixture"};
   return {data:[{quota_usage:100,config:mode==="unknown"?{}:{quota_total:100}}]};
  };
  assert.equal((await publishCarousel({...input,loginMode:"UNIFIED_LOGIN"})).state,"HOLD");
  assert.deepEqual(events,[]);
 }
});

test("AUTO requires trusted completed supervised pilot before any network or DB calls",async()=>{
 const {input,events}=await setup();
 assert.equal((await publishCarousel({...input,mode:"AUTO"})).state,"HOLD");
 assert.equal((await publishCarousel({...input,mode:"AUTO",verifyPilot:async()=>false})).state,"HOLD");
 assert.deepEqual(events,[]);
});
test("pilot requires 2 consecutive actual reviewed daily publications and no unresolved incidents",()=>{
 const rows=Array.from({length:2},(_,i)=>({mode:"SUPERVISED",kind:"VERIFIED_SOURCE",state:"PUBLISHED",review_status:"APPROVED",manifest_sha256:"a".repeat(64),instagram_media_id:String(100+i),post_id:"p"+i,publish_date:"2026-12-"+String(i+1).padStart(2,"0")}));
 const conditions={cropVerified:true,unresolvedIncidents:0,ownerLaunchApproved:true};
 assert.equal(evaluatePilot(rows,conditions),true);
 assert.equal(evaluatePilot(rows.slice(1),conditions),false);
 assert.equal(evaluatePilot([...rows.slice(0,1),{...rows[1],publish_date:"2026-12-09"}],conditions),false);
 assert.equal(evaluatePilot(rows,{...conditions,cropVerified:false}),false);
 assert.equal(evaluatePilot(rows,{...conditions,unresolvedIncidents:1}),false);
 assert.equal(evaluatePilot(rows,{...conditions,ownerLaunchApproved:false}),false);
 for(const patch of [{kind:"SYNTHETIC"},{review_status:"HOLD"},{state:"FAILED"},{publish_date:rows[1].publish_date},{instagram_media_id:rows[1].instagram_media_id}]){
  assert.equal(evaluatePilot([{...rows[0],...patch},...rows.slice(1)],conditions),false);
 }
});

test("native AI label goes on parent only and is verified on published media",async()=>{
 const {input,events}=await setup();const base=input.graph;const creates=[];let mediaId;
 input.graph=async(method,path,params)=>{
   if(method==="POST"&&path==="123/media")creates.push({...params});
   if(method==="GET"&&params.fields==="id,is_ai_generated"){assert.equal(path,mediaId);return {id:mediaId,is_ai_generated:true};}
   const result=await base(method,path,params);
   if(path==="123/media_publish")mediaId=result.id;
   return result;
 };
 const result=await publishCarousel(input);
 assert.equal(result.ai_label_status,"VERIFIED");assert.equal(creates.length,6);
 for(const child of creates.slice(0,5))assert.equal(Object.hasOwn(child,"is_ai_generated"),false);
 assert.equal(creates[5].media_type,"CAROUSEL");assert.equal(creates[5].is_ai_generated,"true");
 assert.equal(events.filter(x=>x==="POST 123/media_publish").length,1);
});
test("AI label rejection on parent never calls media_publish",async()=>{
 const {input,events}=await setup();const base=input.graph;
 input.graph=async(method,path,params)=>{if(method==="POST"&&params.media_type==="CAROUSEL"){assert.equal(params.is_ai_generated,"true");throw Error("META_HTTP_400");}return base(method,path,params);};
 assert.equal((await publishCarousel(input)).state,"FAILED");assert.ok(!events.includes("intent"));assert.ok(!events.includes("POST 123/media_publish"));
});
test("AI label readback false or unavailable never replays an already published post",async()=>{
 for(const mode of ["false","error"]){
  const {input,events}=await setup();const base=input.graph;
  input.graph=async(method,path,params)=>{if(method==="GET"&&params.fields==="id,is_ai_generated"){if(mode==="error")throw Error("READBACK");return {id:path,is_ai_generated:false};}return base(method,path,params);};
  const result=await publishCarousel(input);
  assert.equal(result.state,"PUBLISHED");assert.equal(result.ai_label_status,mode==="false"?"NOT_APPLIED":"UNVERIFIED");
  assert.equal(events.filter(x=>x==="POST 123/media_publish").length,1);assert.ok(!events.includes("PUBLISH_UNCERTAIN"));assert.ok(!events.includes("FAILED"));
 }
});
test("only the selected Dec 7 daily release requires five, and never accepts its old six",async()=>{
 const {m}=await setup();
 async function check(post_id,post_date,n){
  const v={...m,post_id,post_date,release_scope:"DAILY_SUPERVISED_REVIEWED",slides:Array.from({length:n},(_,i)=>({...m.slides[0],position:i+1,url:"https://arkhan752.github.io/deenflow-ai/media/"+post_date+"/slide-"+(i+1)+".jpg"}))};
  const bytes=new TextEncoder().encode(JSON.stringify(v));
  return validateManifest(bytes,{post_id,publish_date:post_date,manifest_sha256:await sha256(bytes)},post_date);
 }
 const id="SUPERVISED-2026-12-07-IMAN-04";
 assert.equal((await check(id,"2026-12-07",5)).slides.length,5);
 await assert.rejects(check(id,"2026-12-07",6),/MANIFEST_GATE/);
 await assert.rejects(check("different","2026-12-07",5),/MANIFEST_GATE/);
 assert.equal((await check("different","2026-12-08",6)).slides.length,6);
});
