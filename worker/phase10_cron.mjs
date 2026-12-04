// Dedicated publisher dry-run entry point. No external network, no writes to posts.
// Cron must be explicitly installed on a Free Worker after owner confirmation.
import {istDate,tokenStatus} from "./phase10_publisher.mjs";
const headers={"Content-Type":"application/json","Cache-Control":"no-store"};
const response=(x,status=200)=>new Response(JSON.stringify(x),{status,headers});
export async function auditSchedule(env,now=Date.now()){
  const date=istDate(now);
  if(!env.DB)throw Error("DB_NOT_BOUND");
  const row=await env.DB.prepare("SELECT p.state FROM posts p JOIN reservations r ON r.post_id=p.post_id AND r.publish_date=p.publish_date WHERE p.publish_date=?").bind(date).first();
  const token=tokenStatus(now,Date.parse(env.META_TOKEN_ISSUED_AT||""),Date.parse(env.META_TOKEN_EXPIRES_AT||""));
  return {date,state:row?.state||"NO_READY_POST",mode:"DRY_RUN",publishing:false,token_status:token};
}
export default {
  async fetch(request,env){
    const path=new URL(request.url).pathname;
    if(request.method!=="GET"||path!=="/health")return response({error:"NOT_FOUND"},404);
    return response({service:"deenflow-publisher",mode:"DRY_RUN",publishing:false});
  },
  async scheduled(controller,env){
    try{const status=await auditSchedule(env,controller.scheduledTime);console.log("PUBLISHER_DRY_RUN "+JSON.stringify(status));}
    catch{console.log("PUBLISHER_DRY_RUN_HOLD");throw Error("PUBLISHER_AUDIT_FAILED");}
  }
};
