// Only the exact first supervised release; never handles future unreviewed posts.
import {readFileSync,unlinkSync} from "node:fs";
import {createHmac} from "node:crypto";
import {verifyReadyReceipt} from "../worker/phase9_reservation.mjs";
import {publishCarousel,makeGraph,istDate,verifyUnifiedHealth} from "../worker/phase10_publisher.mjs";
import {makePublishStore} from "../worker/phase10_store.mjs";
import {readBounded} from "../worker/phase10_runtime.mjs";
const config=JSON.parse(readFileSync(new URL("../config/first_live_release.json",import.meta.url)));
const publisher=JSON.parse(readFileSync(new URL("../config/publisher_config.json",import.meta.url)));
const env=process.env;
function must(x,label){if(!x)throw Error(label);}
async function cf(path,body){
 const r=await fetch("https://api.cloudflare.com/client/v4/accounts/"+env.CLOUDFLARE_ACCOUNT_ID+path,{method:body?"POST":"GET",redirect:"error",signal:AbortSignal.timeout(25000),headers:{Authorization:"Bearer "+env.CLOUDFLARE_D1_API_TOKEN,"Content-Type":"application/json"},...(body?{body:JSON.stringify(body)}:{})});
 must(r.ok,"D1_HTTP");const j=await r.json();must(j.success===true,"D1_RESPONSE");return j.result;
}
async function main(){
 must(config.enabled===true&&config.scope==="EXACT_FIRST_SUPERVISED_RELEASE_ONLY"&&config.autonomous_enabled===false&&config.paid_fallback===false&&istDate(Date.now())===config.target_date&&config.target_date==="2026-12-05","FIRST_RELEASE_SCOPE");
 must(/^[a-f0-9]{32}$/i.test(env.CLOUDFLARE_ACCOUNT_ID||"")&&env.CLOUDFLARE_D1_API_TOKEN&&env.INTERNAL_APP_SECRET&&env.RUNNER_TEMP,"SECRETS");
 const path=env.RUNNER_TEMP+"/first-ready-receipt.json";
 const {candidate,receipt}=JSON.parse(readFileSync(path,"utf8"));unlinkSync(path);
 const key=createHmac("sha256",env.INTERNAL_APP_SECRET).update("DEENFLOW_FIRST_SUPERVISED_V1").digest("hex");
 must(candidate.scope==="FIRST_SUPERVISED_ONLY"&&candidate.post_id===config.post_id&&candidate.publish_date===config.target_date&&candidate.stage_sha256===config.stage_sha256&&candidate.editorial_report_sha256===config.editorial_report_sha256&&await verifyReadyReceipt(candidate,receipt,key),"RECEIPT");
 const rows=(await cf("/d1/database?name=deenflow-db&per_page=100")).filter(r=>r.name==="deenflow-db");
 must(rows.length===1&&/^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i.test(rows[0].uuid),"DB");
 const db={prepare(sql){return{bind(...params){const all=async()=>{const a=await cf("/d1/database/"+rows[0].uuid+"/query",{sql,params});must(Array.isArray(a)&&a.length===1&&a[0].success===true,"D1_QUERY");return a[0];};return {all,first:async()=>{const a=await all();return a.results[0]??null;}};}};}};
 const post=await db.prepare("SELECT p.post_id,p.publish_date,p.state,p.manifest_sha256 FROM posts p JOIN reservations r ON r.post_id=p.post_id AND r.publish_date=p.publish_date WHERE p.post_id=?").bind(config.post_id).first();
 must(post?.state==="READY"&&post.publish_date===config.target_date&&post.manifest_sha256===candidate.manifest_sha256,"READY");
 for(const id of config.source_ids){const r=await db.prepare("SELECT rights_status,social_media_allowed,commercial_allowed FROM source_registry WHERE source_id=?").bind(id).first();must(r?.rights_status==="APPROVED"&&r.social_media_allowed===1&&r.commercial_allowed===0,"RIGHTS_CHANGED");}
 const graph=makeGraph({...env,META_LOGIN_MODE:publisher.login_mode,META_GRAPH_VERSION:publisher.graph_version},(url,opts)=>fetch(url,{...opts,signal:AbortSignal.timeout(20000)}));
 must(await verifyUnifiedHealth(graph,env.META_IG_USER_ID),"META_HEALTH");
 console.log("FIRST_PUBLISH_PREFLIGHT_PASS");
 const result=await publishCarousel({mode:"SUPERVISED",enabled:true,post,date:config.target_date,read:readBounded,graph,store:makePublishStore(db),igId:env.META_IG_USER_ID,verifyApproval:async p=>p.post_id===candidate.post_id&&p.manifest_sha256===candidate.manifest_sha256&&await verifyReadyReceipt(candidate,receipt,key),wait:ms=>new Promise(r=>setTimeout(r,ms)),loginMode:"UNIFIED_LOGIN"});
 console.log("FIRST_SUPERVISED_PUBLISH_RESULT "+JSON.stringify(result));
 must(result.state==="PUBLISHED","PUBLICATION_NOT_CONFIRMED");
 const row=await db.prepare("SELECT state,instagram_media_id FROM posts WHERE post_id=?").bind(config.post_id).first();
 must(row?.state==="PUBLISHED"&&row.instagram_media_id===result.media_id,"PUBLISH_READBACK");
 console.log("FIRST_SUPERVISED_PUBLISHED_READBACK_PASS "+result.media_id);
}
main().catch(e=>{console.error("FIRST_SUPERVISED_PUBLISH_HOLD: no automatic retry; inspect D1 and Meta");process.exitCode=1;});
