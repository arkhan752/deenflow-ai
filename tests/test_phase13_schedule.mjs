import test from "node:test";
import assert from "node:assert/strict";
import {scheduledDecision,readinessDecision} from "../worker/phase13_schedule.mjs";
const cfg={scheduled_supervised_enabled:true,mode:"SUPERVISED",publishing_enabled:true,live_transport_enabled:true};
const time=s=>Date.parse("2026-12-06T"+s+"+05:30");
test("schedule never opens global production gates",()=>{
 for(const patch of [{mode:"DRY_RUN"},{publishing_enabled:false},{live_transport_enabled:false},{scheduled_supervised_enabled:false}]){
   assert.equal(scheduledDecision({...cfg,...patch},true,time("08:00:00")).allow,false);
 }
 assert.equal(scheduledDecision(cfg,false,time("08:00:00")).allow,false);
});
test("IST window restricts primary and catch-up",()=>{
 for(const t of ["08:00:00","08:17:00","11:59:59"])assert.equal(scheduledDecision(cfg,true,time(t)).allow,true);
 for(const t of ["07:43:00","07:59:59","12:00:00","20:00:00"])assert.equal(scheduledDecision(cfg,true,time(t)).allow,false);
 assert.equal(scheduledDecision(cfg,true,NaN).allow,false);
});
test("readiness blocks duplicate, uncertain, or unapproved release",()=>{
 const s={published_today:0,uncertain:0,ready_today:1,meta_health:true};
 assert.equal(readinessDecision(s,{receiptPresent:true}),"READY_TO_VALIDATE");
 assert.equal(readinessDecision(s),"TRUSTED_RECEIPT_MISSING");
 assert.equal(readinessDecision({...s,published_today:1},{receiptPresent:true}),"ALREADY_PUBLISHED");
 assert.equal(readinessDecision({...s,uncertain:1},{receiptPresent:true}),"UNRESOLVED_PUBLICATION");
 assert.equal(readinessDecision({...s,ready_today:0},{receiptPresent:true}),"NO_UNIQUE_READY_POST");
 assert.equal(readinessDecision({...s,ready_today:2},{receiptPresent:true}),"NO_UNIQUE_READY_POST");
 assert.equal(readinessDecision({...s,meta_health:false},{receiptPresent:true}),"META_HEALTH_HOLD");
});
