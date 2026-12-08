import test from "node:test";
import assert from "node:assert/strict";
import scheduler from "../worker/release_scheduler.mjs";

test("scheduler failure recovery matrix: no real network",async()=>{
 const realNow=Date.now,realFetch=globalThis.fetch,realLog=console.log;
 let calls=[],dbCalls=[],ready=1,response={ok:true,status:204};
 const epoch=Date.parse("2026-12-08T02:30:00Z");
 const env={GITHUB_DISPATCH_TOKEN:"fixture-token",DB:{prepare(sql){dbCalls.push(sql);return {bind(...args){dbCalls.push(args);return {async first(){return {ready}}}}}}}};
 try{
  console.log=()=>{};
  Date.now=()=>epoch;globalThis.fetch=async(url,options)=>{calls.push({url,options});return response};
  await scheduler.scheduled({scheduledTime:epoch},env);
  assert.equal(calls.length,1);
  assert.deepEqual(JSON.parse(calls[0].options.body),{ref:"main",inputs:{publish:true,warmup:false,release_date:"2026-12-08"}});
  assert.deepEqual(dbCalls[1],["2026-12-08","2026-12-08"]);
  assert.match(dbCalls[0],/PUBLISH_UNCERTAIN/);
  assert.match(dbCalls[0],/PUBLISHED/);
  assert.match(dbCalls[0],/READY/);
  ready=0;await scheduler.scheduled({scheduledTime:epoch},env);assert.equal(calls.length,1);
  ready=2;await scheduler.scheduled({scheduledTime:epoch},env);assert.equal(calls.length,1);
  ready=1;await scheduler.scheduled({scheduledTime:epoch-660000},env);assert.equal(calls.length,1);
  Date.now=()=>epoch-3600000;await scheduler.scheduled({scheduledTime:epoch-3600000},env);assert.equal(calls.length,1);
  Date.now=()=>epoch+4*3600000;await scheduler.scheduled({scheduledTime:epoch+4*3600000},env);assert.equal(calls.length,1);
  Date.now=()=>epoch;await assert.rejects(scheduler.scheduled({scheduledTime:epoch},{...env,GITHUB_DISPATCH_TOKEN:undefined}),/missing/);assert.equal(calls.length,1);
  response={ok:false,status:401};await assert.rejects(scheduler.scheduled({scheduledTime:epoch},env),/401/);
  response={ok:false,status:503};await assert.rejects(scheduler.scheduled({scheduledTime:epoch},env),/503/);
  response={ok:true,status:204};await scheduler.scheduled({scheduledTime:epoch},env);assert.equal(calls.length,4);
 }finally{Date.now=realNow;globalThis.fetch=realFetch;console.log=realLog}
});

test("warmup is date-bound and preparation selects only an allowed workflow",async()=>{
  const previousNow=Date.now, previousFetch=globalThis.fetch;
  const calls=[];
  let post=null;
  const env={GITHUB_DISPATCH_TOKEN:"test",DB:{prepare(){return {bind(){return {async first(){return post;}};}};}}};
  try {
    globalThis.fetch=async(url,opts)=>{calls.push({url,inputs:JSON.parse(opts.body).inputs});return {ok:true,status:204};};
    async function tick(utc) {
      const epoch=Date.parse("2026-12-08T"+utc+"Z");
      Date.now=()=>epoch;
      await scheduler.scheduled({scheduledTime:epoch},env);
    }
    post={ready:1};await tick("02:23:00");
    assert.deepEqual(calls.pop().inputs,{publish:true,warmup:true,release_date:"2026-12-08"});
    post=null;await tick("09:52:00");
    assert.match(calls.pop().url,/phase14-generation.yml\/dispatches$/);
    post={state:"READY"};await tick("09:52:00");
    assert.deepEqual(calls.pop().inputs,{publish:false});
    await tick("13:52:00");assert.equal(calls.length,0);
    post={state:"FAILED"};await assert.rejects(tick("15:52:00"),/unexpected state/);
    assert.equal(calls.length,0);
    // Trailing whitespace or newlines on copied dashboard secret must be trimmed before fetch headers.
    const spacedEnv={...env,GITHUB_DISPATCH_TOKEN:"  fixture-trimmed-token\r\n"};
    let authHeader="", seenRedirect="";
    globalThis.fetch=async(url,opts)=>{authHeader=opts.headers.Authorization;seenRedirect=opts.redirect;calls.push({url,inputs:JSON.parse(opts.body).inputs});return {ok:true,status:204};};
    post={ready:1};
    const epoch=Date.parse("2026-12-08T02:30:00Z");
    Date.now=()=>epoch;
    await scheduler.scheduled({scheduledTime:epoch},spacedEnv);
    assert.equal(authHeader,"Bearer fixture-trimmed-token");
    assert.equal(seenRedirect,"manual");
    globalThis.fetch=async()=>({ok:false,status:302});
    await assert.rejects(scheduler.scheduled({scheduledTime:epoch},spacedEnv),/redirect HTTP 302/);
  } finally {Date.now=previousNow;globalThis.fetch=previousFetch;}
});
