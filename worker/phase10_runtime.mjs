// Supervised publisher runtime, called from a trusted server-side job.
// No default credentials, public routes, automatic approval or cron activation.
import {publishCarousel,makeGraph,istDate,sha256} from "./phase10_publisher.mjs";
import {makePublishStore} from "./phase10_store.mjs";
import {verifyReadyReceipt} from "./phase9_reservation.mjs";
const BASE="https://arkhan752.github.io/deenflow-ai/";
const hash=x=>typeof x==="string"&&/^[a-f0-9]{64}$/.test(x);
const gates=["source_notices","source_rights","relationship","editorial","semantic","render","visual_review","https","budget","launch_approval"];
export async function readBounded(url,limit,fetcher=fetch){
  if(!url.startsWith(BASE)||!/^https:\/\/arkhan752\.github\.io\/deenflow-ai\/(?:manifest\/\d{4}-\d{2}-\d{2}\.json|media\/\d{4}-\d{2}-\d{2}\/slide-[1-6]\.jpg)$/.test(url))throw Error("RUNTIME_MEDIA_URL");
  const r=await fetcher(url,{redirect:"error",signal:AbortSignal.timeout(20000)});
  if(!r.ok||!r.body)throw Error("RUNTIME_MEDIA_HTTP");
  const reader=r.body.getReader(),chunks=[];let size=0;
  try{for(;;){const x=await reader.read();if(x.done)break;size+=x.value.length;if(size>limit)throw Error("RUNTIME_MEDIA_LIMIT");chunks.push(x.value);}}
  finally{await reader.cancel().catch(()=>{});}
  const bytes=new Uint8Array(size);let offset=0;for(const c of chunks){bytes.set(c,offset);offset+=c.length;}
  return {bytes,type:r.headers.get("content-type")?.split(";")[0]};
}
export async function runSupervised({config,env,db,candidate,receipt,confirmed=false,now=Date.now(),fetcher=fetch,wait=ms=>new Promise(r=>setTimeout(r,ms))}){
  if(confirmed!==true||config.mode!=="SUPERVISED"||config.publishing_enabled!==true||config.live_transport_enabled!==true)return {state:"HOLD",reason:"RELEASE_NOT_ENABLED"};
  if(config.login_mode!=="UNIFIED_LOGIN"||config.graph_host!=="https://graph.facebook.com"||!candidate||candidate.kind!=="VERIFIED_SOURCE"||candidate.status!=="READY"||candidate.publish_date!==istDate(now)||!hash(candidate.manifest_sha256)||gates.some(k=>candidate.gates?.[k]!=="PASS"))return {state:"HOLD",reason:"CANDIDATE_GATE"};
  if(!await verifyReadyReceipt(candidate,receipt,env.DEENFLOW_READY_SIGNING_KEY,now))return {state:"HOLD",reason:"APPROVAL_RECEIPT"};
  const post=await db.prepare("SELECT p.post_id,p.publish_date,p.state,p.manifest_sha256 FROM posts p JOIN reservations r ON r.post_id=p.post_id AND r.publish_date=p.publish_date WHERE p.post_id=?").bind(candidate.post_id).first();
  if(!post||post.state!=="READY"||post.publish_date!==candidate.publish_date||post.manifest_sha256!==candidate.manifest_sha256)return {state:"HOLD",reason:"READY_RESERVATION"};
  // Recheck approval registry at execution, not only at receipt issuance.
  for(const gate of gates){
    const row=await db.prepare("SELECT outcome FROM verification_logs WHERE post_id=? AND gate=? ORDER BY log_id DESC LIMIT 1").bind(post.post_id,gate).first();
    if(row?.outcome!=="PASS")return {state:"HOLD",reason:"CURRENT_GATE"};
  }
  const sourceIds=[candidate.quran_source_id,candidate.translation_source_id,candidate.hadith?.source_id];
  for(const id of sourceIds){
    const row=await db.prepare("SELECT rights_status,social_media_allowed FROM source_registry WHERE source_id=?").bind(id).first();
    if(row?.rights_status!=="APPROVED"||row.social_media_allowed!==1)return {state:"HOLD",reason:"CURRENT_SOURCE_RIGHTS"};
  }
  const read=(url,limit)=>readBounded(url,limit,fetcher);
  const graph=makeGraph({...env,META_LOGIN_MODE:config.login_mode,META_GRAPH_VERSION:config.graph_version},(url,opts)=>fetcher(url,{...opts,signal:AbortSignal.timeout(20000)}));
  return publishCarousel({mode:"SUPERVISED",enabled:true,post,date:post.publish_date,read,graph,store:makePublishStore(db),igId:env.META_IG_USER_ID,verifyApproval:async p=>p.post_id===candidate.post_id&&p.manifest_sha256===candidate.manifest_sha256&&await verifyReadyReceipt(candidate,receipt,env.DEENFLOW_READY_SIGNING_KEY,Date.now()),wait,now,loginMode:config.login_mode});
}
