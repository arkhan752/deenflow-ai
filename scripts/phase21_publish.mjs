import {readFileSync,existsSync,unlinkSync} from "node:fs";
import {createHmac} from "node:crypto";
import {runSupervised} from "../worker/phase10_runtime.mjs";
import {istDate,makeGraph,verifyUnifiedHealth} from "../worker/phase10_publisher.mjs";
import {verifyReadyReceipt} from "../worker/phase9_reservation.mjs";
const env=process.env,cfg=JSON.parse(readFileSync(new URL("../config/publisher_config.json",import.meta.url))),pilot=JSON.parse(readFileSync(new URL("../config/phase21_pilot.json",import.meta.url)));
const must=(x,m)=>{if(!x)throw Error(m)};
async function cf(path,body){const r=await fetch("https://api.cloudflare.com/client/v4/accounts/"+env.CLOUDFLARE_ACCOUNT_ID+path,{method:body?"POST":"GET",redirect:"error",signal:AbortSignal.timeout(25000),headers:{Authorization:"Bearer "+env.CLOUDFLARE_D1_API_TOKEN,"Content-Type":"application/json"},...(body?{body:JSON.stringify(body)}:{})});must(r.ok,"D1_HTTP");const j=await r.json();must(j.success===true,"D1_RESPONSE");return j.result;}
async function main(){
 must(pilot.enabled===true&&pilot.allow_daily_upload===true&&pilot.mode==="SUPERVISED_PILOT"&&pilot.automatic_unrestricted_mode===false&&pilot.paid_fallback===false&&cfg.min_supervised_posts===7,"PILOT_POLICY");
 const graph=makeGraph({...env,META_LOGIN_MODE:cfg.login_mode,META_GRAPH_VERSION:cfg.graph_version},(url,opts)=>fetch(url,{...opts,signal:AbortSignal.timeout(20000)}));
 must(await verifyUnifiedHealth(graph,env.META_IG_USER_ID),"META_HEALTH");
 if(env.PILOT_LIVE_REQUEST!=="true"){console.log("PILOT META_READ_ONLY_PASS");return;}
 const f=env.RUNNER_TEMP+"/pilot-live-receipt.json";
 if(!existsSync(f)){console.log("PILOT NO_LIVE_RECEIPT; no upload");return;}
 const {candidate,receipt}=JSON.parse(readFileSync(f,"utf8"));unlinkSync(f);
 const key=createHmac("sha256",env.INTERNAL_APP_SECRET).update("DEENFLOW_DAILY_SUPERVISED_PILOT_V1").digest("hex");
 const now=Date.now(),local=new Date(now+19800000),minute=local.getUTCHours()*60+local.getUTCMinutes();
 must(candidate.scope==="DAILY_SUPERVISED_PILOT"&&candidate.publish_date===istDate(now)&&minute>=480&&minute<720&&await verifyReadyReceipt(candidate,receipt,key,now),"RECEIPT_OR_WINDOW");
 const rows=(await cf("/d1/database?name=deenflow-db&per_page=100")).filter(r=>r.name==="deenflow-db");must(rows.length===1,"DB");
 const db={prepare(sql){return{bind(...params){const all=async()=>{const a=await cf("/d1/database/"+rows[0].uuid+"/query",{sql,params});must(Array.isArray(a)&&a.length===1&&a[0].success===true,"D1_QUERY");return a[0]};return{all,first:async()=> (await all()).results[0]??null};}}}};
 const result=await runSupervised({config:{...cfg,mode:"SUPERVISED",publishing_enabled:true,live_transport_enabled:true},env:{...env,DEENFLOW_READY_SIGNING_KEY:key},db,candidate,receipt,confirmed:true,now});
 console.log("PILOT_RESULT "+JSON.stringify(result));
 if(result.state==="SKIP_DUPLICATE")return;
 must(result.state==="PUBLISHED","PUBLISH_NOT_CONFIRMED");
 const row=await db.prepare("SELECT state,instagram_media_id FROM posts WHERE post_id=?").bind(candidate.post_id).first();
 must(row?.state==="PUBLISHED"&&row.instagram_media_id===result.media_id,"READBACK");
 // Preserve disclosure evidence; a readback failure is never a publish retry.
 await db.prepare("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES(?,'PILOT_PUBLICATION','PUBLISHED',?)").bind(candidate.post_id,JSON.stringify({media_id:result.media_id,manifest_sha256:candidate.manifest_sha256,ai_label_status:result.ai_label_status??"UNVERIFIED"})).all();
}
main().catch(e=>{console.error("PILOT_HOLD: "+(String(e.message).match(/^[A-Z_]{1,70}$/)?e.message:"SANITIZED")+"; no blind retry");process.exitCode=1});
