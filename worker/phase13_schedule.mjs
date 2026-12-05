// Phase 13: deterministic schedule eligibility. Cannot approve content.
export function scheduledDecision(config,requested,now){
  if(requested!==true)return {allow:false,reason:"AUDIT_OR_MANUAL"};
  if(config?.scheduled_supervised_enabled!==true)return {allow:false,reason:"SCHEDULE_DISABLED"};
  if(config.mode!=="SUPERVISED"||config.publishing_enabled!==true||config.live_transport_enabled!==true)return {allow:false,reason:"PRODUCTION_GATES_CLOSED"};
  if(!Number.isFinite(now))return {allow:false,reason:"CLOCK_INVALID"};
  const local=new Date(now+19800000),mins=local.getUTCHours()*60+local.getUTCMinutes();
  if(!Number.isFinite(mins)||mins<480||mins>=720)return {allow:false,reason:"OUTSIDE_RELEASE_WINDOW"};
  return {allow:true,reason:"SUPERVISED_RECEIPT_REQUIRED"};
}
export function readinessDecision(state,{receiptPresent=false}={}){
  if(state.published_today>0)return "ALREADY_PUBLISHED";
  if(state.uncertain!==0)return "UNRESOLVED_PUBLICATION";
  if(state.ready_today!==1)return "NO_UNIQUE_READY_POST";
  if(state.meta_health!==true)return "META_HEALTH_HOLD";
  if(!receiptPresent)return "TRUSTED_RECEIPT_MISSING";
  return "READY_TO_VALIDATE";
}
