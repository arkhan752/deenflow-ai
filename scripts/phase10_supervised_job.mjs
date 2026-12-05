// GitHub Actions supervised entrypoint. Default audit only, no database writes.
// The publish branch requires an independently issued, short-lived READY receipt
// and all production prerequisites; it is NOT enabled by the owner's visual approval.
import {readFileSync,appendFileSync} from "node:fs";
import {scheduledDecision, readinessDecision} from "../worker/phase13_schedule.mjs";
import {runSupervised} from "../worker/phase10_runtime.mjs";
import {istDate,verifyUnifiedHealth,makeGraph} from "../worker/phase10_publisher.mjs";
const cfg=JSON.parse(readFileSync(new URL("../config/publisher_config.json",import.meta.url),"utf8"));
const env=process.env;
function must(v,label){if(!v)throw Error(label);}
async function cf(path,body){
 const response=await fetch("https://api.cloudflare.com/client/v4/accounts/"+env.CLOUDFLARE_ACCOUNT_ID+path,{method:body?"POST":"GET",redirect:"error",signal:AbortSignal.timeout(25000),headers:{Authorization:"Bearer "+env.CLOUDFLARE_D1_API_TOKEN,"Content-Type":"application/json"},...(body?{body:JSON.stringify(body)}:{})});
 must(response.ok,"D1_HTTP");const x=await response.json();must(x.success===true,"D1_RESPONSE");return x.result;
}
async function main(){
 must(/^[a-f0-9]{32}$/i.test(env.CLOUDFLARE_ACCOUNT_ID||"")&&env.CLOUDFLARE_D1_API_TOKEN,"D1_CONFIG");
 const list=await cf("/d1/database?name=deenflow-db&per_page=100");const rows=list.filter(r=>r.name==="deenflow-db");
 must(rows.length===1&&/^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i.test(rows[0].uuid),"D1_DATABASE");
 const scheduled=env.REQUEST_SCHEDULED_PUBLISH==="true";
 const manual=env.REQUEST_SUPERVISED_PUBLISH==="true";
 const schedule=scheduledDecision(cfg,scheduled,Date.now());
 const live=manual||schedule.allow;
 const db={prepare(sql){return {bind(...params){const all=async()=>{
 if(!live&&!/^SELECT\s/i.test(sql))throw Error("READ_ONLY");
 const a=await cf("/d1/database/"+rows[0].uuid+"/query",{sql,params});must(Array.isArray(a)&&a.length===1&&a[0].success===true,"D1_QUERY");return a[0];
 };return {all,first:async()=>{const r=await all();return r.results[0]??null;}};}};}};
 const date=istDate(Date.now());
 const count=async(sql)=>(await db.prepare(sql).bind().first()).n;
 const state={date,mode:cfg.mode,scheduled_request:scheduled,schedule_reason:schedule.reason,ready_today:(await db.prepare("SELECT COUNT(*) AS n FROM posts p JOIN reservations r ON p.post_id=r.post_id AND p.publish_date=r.publish_date WHERE p.state='READY' AND p.publish_date=?").bind(date).first()).n,approved_sources:await count("SELECT COUNT(*) AS n FROM source_registry WHERE rights_status='APPROVED' AND social_media_allowed=1"),approved_relationships:await count("SELECT COUNT(*) AS n FROM editorial_relationships WHERE status='APPROVED'"),real_critic_pass:await count("SELECT COUNT(*) AS n FROM editorial_drafts WHERE kind='VERIFIED_SOURCE' AND state='CRITIC_PASS'"),uncertain:await count("SELECT COUNT(*) AS n FROM posts WHERE state IN ('PUBLISHING','PUBLISH_UNCERTAIN')"),published:await count("SELECT COUNT(*) AS n FROM posts WHERE state='PUBLISHED'")};
 const graph=makeGraph({...env,META_LOGIN_MODE:cfg.login_mode,META_GRAPH_VERSION:cfg.graph_version},(url,opts)=>fetch(url,{...opts,signal:AbortSignal.timeout(20000)}));
 state.meta_health=await verifyUnifiedHealth(graph,env.META_IG_USER_ID);
 state.published_today=(await db.prepare("SELECT COUNT(*) AS n FROM posts WHERE publish_date=? AND state='PUBLISHED' AND instagram_media_id IS NOT NULL").bind(date).first()).n;
 state.readiness=readinessDecision(state,{receiptPresent:Boolean(env.DEENFLOW_READY_SIGNING_KEY&&env.DEENFLOW_READY_CANDIDATE_JSON&&env.DEENFLOW_READY_RECEIPT_JSON)});
 if(env.GITHUB_STEP_SUMMARY)appendFileSync(env.GITHUB_STEP_SUMMARY,"## DeenFlow supervised readiness\n\n    "+JSON.stringify(state)+"\n");
 console.log("SUPERVISED_RUNTIME_AUDIT "+JSON.stringify(state));
 if(!live){console.log("SUPERVISED_AUDIT_ONLY: no publication");return;}
 if(scheduled&&!manual&&state.readiness!=="READY_TO_VALIDATE"){console.log("SCHEDULED_RELEASE_HOLD "+state.readiness);return;}
 must(cfg.mode==="SUPERVISED"&&cfg.publishing_enabled===true&&cfg.live_transport_enabled===true,"SUPERVISED_DISABLED");
 must(state.ready_today===1&&state.uncertain===0&&state.meta_health,"RELEASE_NOT_READY");
 must(env.DEENFLOW_READY_SIGNING_KEY&&env.DEENFLOW_READY_CANDIDATE_JSON&&env.DEENFLOW_READY_RECEIPT_JSON,"TRUSTED_RECEIPT_REQUIRED");
 const result=await runSupervised({config:cfg,env,db,candidate:JSON.parse(env.DEENFLOW_READY_CANDIDATE_JSON),receipt:JSON.parse(env.DEENFLOW_READY_RECEIPT_JSON),confirmed:true});
 console.log("SUPERVISED_RESULT "+JSON.stringify({state:result.state,reason:result.reason??null,ai_label_status:result.ai_label_status??null}));
 must(result.state==="PUBLISHED","PUBLISH_NOT_CONFIRMED");
}
main().catch(()=>{console.error("SUPERVISED_JOB_HOLD: inspect prior sanitized stage; no blind retry");process.exitCode=1;});
