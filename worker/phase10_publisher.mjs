// Phase 10 publisher candidate. Not imported by live Worker. No default live transport.
const BASE="https://arkhan752.github.io/deenflow-ai/";
const hex=x=>typeof x==="string"&&/^[a-f0-9]{64}$/.test(x);
const numeric=x=>typeof x==="string"&&/^[0-9]{1,32}$/.test(x);
export function istDate(now){return new Date(now+19800000).toISOString().slice(0,10);}
export function tokenStatus(now,issued,expires){
  if(!Number.isFinite(now)||!Number.isFinite(issued)||!Number.isFinite(expires)||issued>now||expires<=issued)return "UNKNOWN";
  if(now>=expires)return "EXPIRED";
  if(now-issued>=45*86400000||expires-now<=15*86400000)return "RENEWAL_DUE";
  return "CURRENT";
}
// Unified Login has no assumed 60-day lifetime. Check the current credential
// against the exact target account and available publishing quota before every attempt.
export async function verifyUnifiedHealth(graph,igId){
  if(typeof graph!=="function"||!numeric(igId))return false;
  try{
    const account=await graph("GET",igId,{fields:"id,username"});
    if(String(account?.id)!==igId||typeof account.username!=="string"||!account.username.trim())return false;
    const limit=await graph("GET",igId+"/content_publishing_limit",{fields:"config,quota_usage"});
    if(!Array.isArray(limit?.data)||limit.data.length!==1)return false;
    const row=limit.data[0],used=row?.quota_usage,total=row?.config?.quota_total;
    return Number.isSafeInteger(used)&&used>=0&&Number.isSafeInteger(total)&&total>used;
  }catch{return false;}
}
export async function sha256(bytes){return Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",bytes)),x=>x.toString(16).padStart(2,"0")).join("");}
export async function validateManifest(bytes,post,date){
  if(!(bytes instanceof Uint8Array)||bytes.length>65536||!hex(post.manifest_sha256)||await sha256(bytes)!==post.manifest_sha256)throw Error("MANIFEST_HASH");
  const m=JSON.parse(new TextDecoder("utf-8",{fatal:true}).decode(bytes));
  const revisedDec7=m.post_id==="SUPERVISED-2026-12-07-IMAN-04"&&date==="2026-12-07";
  if(m.kind!=="VERIFIED_SOURCE"||m.status!=="READY"||m.verification_status!=="PASS"||m.publishable!==true||m.post_date!==date||post.publish_date!==date||m.post_id!==post.post_id||
     !Array.isArray(m.slides)||m.slides.length!==(m.release_scope==="DAILY_SUPERVISED_REVIEWED"&&!revisedDec7?6:5)||typeof m.caption!=="string"||!m.caption.trim()||m.caption.length>2200||
     !Array.isArray(m.source_ids)||m.source_ids.length<2||m.source_ids.some(s=>typeof s!=="string"||s.startsWith("FIXTURE")))throw Error("MANIFEST_GATE");
  if(m.release_scope==="DAILY_SUPERVISED_REVIEWED" && (/[#＃]/u.test(m.caption)||m.caption.length>650))throw Error("CAPTION_STYLE");
  for(let i=0;i<m.slides.length;i++){const s=m.slides[i];if(s.position!==i+1||s.url!==BASE+"media/"+date+"/slide-"+(i+1)+".jpg"||!hex(s.sha256)||JSON.stringify(s.dimensions)!=="[1080,1350]")throw Error("MEDIA_GATE");}
  return m;
}
export async function verifiedMedia(m,read){
  for(const s of m.slides){const r=await read(s.url,512000);
    if(r.type!=="image/jpeg"||!(r.bytes instanceof Uint8Array)||r.bytes.length<4||r.bytes.length>512000||r.bytes[0]!==255||r.bytes[1]!==216||await sha256(r.bytes)!==s.sha256)throw Error("MEDIA_HASH");}
}
export function makeGraph(env,fetcher){
  if(typeof fetcher!=="function"||!/^v[0-9]{2}\.0$/.test(env.META_GRAPH_VERSION)||!numeric(env.META_IG_USER_ID)||typeof env.META_ACCESS_TOKEN!=="string"||!env.META_ACCESS_TOKEN)throw Error("META_CONFIG");
  const mode=env.META_LOGIN_MODE??"INSTAGRAM_LOGIN";
  const hosts=Object.freeze({UNIFIED_LOGIN:"https://graph.facebook.com",INSTAGRAM_LOGIN:"https://graph.instagram.com"});
  if(!Object.hasOwn(hosts,mode))throw Error("META_LOGIN_MODE");
  const base=hosts[mode]+"/"+env.META_GRAPH_VERSION+"/";
  return async function graph(method,path,params={}){
    if(!/^(?:me|[0-9]{1,32})(?:\/(?:media|media_publish|content_publishing_limit))?$/.test(path)||!["GET","POST"].includes(method))throw Error("META_PATH");
    const data=new URLSearchParams(params);const url=base+path+(method==="GET"?"?"+data:"");
    const r=await fetcher(url,{method,redirect:"error",headers:{Authorization:"Bearer "+env.META_ACCESS_TOKEN,...(method==="POST"?{"Content-Type":"application/x-www-form-urlencoded"}:{})},...(method==="POST"?{body:data.toString()}:{})});
    if(!r.ok)throw Error("META_HTTP_"+r.status);
    const text=await r.text();if(text.length>32768)throw Error("META_RESPONSE_LIMIT");
    const value=JSON.parse(text);if(value.error)throw Error("META_ERROR");return value;
  };
}
// Pure acceptance check; input must be obtained by an authenticated server-side
// verifier, never from an untrusted manifest. A test carousel is not a pilot post.
export function evaluatePilot(records,{cropVerified=false,unresolvedIncidents=1,ownerLaunchApproved=false}={}){
  if(!Array.isArray(records)||cropVerified!==true||unresolvedIncidents!==0||ownerLaunchApproved!==true)return false;
  const dates=new Set(),ids=new Set(),media=new Set();
  for(const r of records){
    if(r?.mode!=="SUPERVISED"||r.kind!=="VERIFIED_SOURCE"||r.state!=="PUBLISHED"||r.review_status!=="APPROVED"||!hex(r.manifest_sha256)||!numeric(r.instagram_media_id)||typeof r.post_id!=="string"||!r.post_id||!/^\d{4}-\d{2}-\d{2}$/.test(r.publish_date))return false;
    const date=new Date(r.publish_date+"T00:00:00Z");
    if(!Number.isFinite(date.getTime())||date.toISOString().slice(0,10)!==r.publish_date||dates.has(r.publish_date)||ids.has(r.post_id)||media.has(r.instagram_media_id))return false;
    dates.add(r.publish_date);ids.add(r.post_id);media.add(r.instagram_media_id);
  }
  const ordered=[...dates].sort();
  let streak=0,previous=null;
  for(const d of ordered){const t=Date.parse(d+"T00:00:00Z");streak=previous!==null&&t-previous===86400000?streak+1:1;previous=t;}
  return streak>=2;
}
// All storage methods must be atomic CAS with durable receipts; mock implementations
// are used in tests. No production store/transport wiring is enabled yet.
export async function publishCarousel({mode,enabled,post,date,read,graph,store,igId,verifyApproval,wait=async()=>{},now=Date.now(),issued,expires,loginMode="INSTAGRAM_LOGIN",verifyPilot}){
  if(mode!=="SUPERVISED"&&mode!=="AUTO"||enabled!==true)return {state:"DRY_RUN"};
  if(!numeric(igId)||post?.state!=="READY"||date!==istDate(now)||!["UNIFIED_LOGIN","INSTAGRAM_LOGIN"].includes(loginMode)||typeof verifyApproval!=="function"||await verifyApproval(post)!==true)return {state:"HOLD"};
  if(mode==="AUTO"&&(typeof verifyPilot!=="function"||await verifyPilot()!==true))return {state:"HOLD"};
  if(loginMode==="INSTAGRAM_LOGIN"?tokenStatus(now,issued,expires)!=="CURRENT":!await verifyUnifiedHealth(graph,igId))return {state:"HOLD"};
  const r=await read(BASE+"manifest/"+date+".json",65536);
  const m=await validateManifest(r.bytes,post,date);
  await verifiedMedia(m,read);
  if(!await store.claim(post.post_id,post.manifest_sha256))return {state:"SKIP_DUPLICATE"};
  let publishing=false;
  const create=async params=>{const r=await graph("POST",igId+"/media",params);if(!numeric(r.id))throw Error("CONTAINER_ID");return r.id;};
  const ready=async id=>{for(let i=0;i<5;i++){const r=await graph("GET",id,{fields:"status_code"});if(r.status_code==="FINISHED")return;if(r.status_code!=="IN_PROGRESS")throw Error("CONTAINER_STATUS");if(i<4)await wait(12000);}throw Error("CONTAINER_TIMEOUT");};
  try{
    const children=[];
    for(const s of m.slides){const id=await create({image_url:s.url,is_carousel_item:"true"});await store.container(post.post_id,"child",id);await ready(id);children.push(id);}
    if(new Set(children).size!==m.slides.length)throw Error("DUPLICATE_CHILD");
    // Native Instagram AI disclosure belongs on the carousel parent only.
    const parent=await create({media_type:"CAROUSEL",children:children.join(","),caption:m.caption,is_ai_generated:"true"});
    await store.container(post.post_id,"parent",parent);await ready(parent);
    // Durable intent is recorded BEFORE the one and only media_publish request.
    await store.publishIntent(post.post_id,parent,m.slides.length);publishing=true;
    const result=await graph("POST",igId+"/media_publish",{creation_id:parent});
    if(!numeric(result.id))throw Error("PUBLISH_RESPONSE");
    await store.published(post.post_id,result.id);
    // Publication is already durable. Disclosure readback must never cause a replay.
    let aiLabelStatus="UNVERIFIED";
    try{
      const media=await graph("GET",result.id,{fields:"id,is_ai_generated"});
      if(String(media?.id)===result.id){
        if(media.is_ai_generated===true)aiLabelStatus="VERIFIED";
        else if(media.is_ai_generated===false)aiLabelStatus="NOT_APPLIED";
      }
    }catch{/* Readback may be unavailable; never send a second publish. */}
    if(aiLabelStatus!=="VERIFIED")console.warn("AI_LABEL_REVIEW_REQUIRED "+aiLabelStatus);
    return {state:"PUBLISHED",media_id:result.id,ai_label_status:aiLabelStatus};
  }catch{
    // Any ambiguity after intent requires reconciliation, never automatic replay.
    await store.failure(post.post_id,publishing?"PUBLISH_UNCERTAIN":"FAILED");
    return {state:publishing?"PUBLISH_UNCERTAIN":"FAILED"};
  }
}
