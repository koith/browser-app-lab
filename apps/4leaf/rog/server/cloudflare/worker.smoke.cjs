'use strict';
// Smoke test for the Cloudflare authority (wrangler dev locally, or the
// deployed URL): two real sessions, a user room, seats, chat, snapshot, and
// durability across a Durable Object restart (FOURLEAF_RESTART_CMD).
const assert=require('node:assert/strict');
const BASE=(process.env.FOURLEAF_CENTRAL_URL||'http://127.0.0.1:8788').replace(/\/$/,'');
const ORIGIN=process.env.FOURLEAF_CENTRAL_ORIGIN||'';
const SEATS=require('../chat-room-seats.json').seats;
const call=async(method,path,token,body)=>{
 const headers={'content-type':'application/json'};
 if(token)headers.authorization='Bearer '+token;if(ORIGIN)headers.origin=ORIGIN;
 // A pooled keep-alive socket dies with a restarted dev server; retry once.
 const go=()=>fetch(BASE+path,{method,headers,body:body?JSON.stringify(body):undefined});
 const r=await go().catch(()=>new Promise(ok=>setTimeout(ok,500)).then(go));
 return {code:r.status,data:r.status===204?null:await r.json(),cors:r.headers.get('access-control-allow-origin')};
};
(async()=>{
 const health=await call('GET','/api/health');
 assert.equal(health.code,200);assert.equal(health.data.archive,'durable-object');
 if(ORIGIN)assert.equal(health.cors,ORIGIN,'trusted Pages origin is allowed');
 const a=(await call('POST','/api/session',null,{nick:'구름A'})).data;
 const b=(await call('POST','/api/session',null,{nick:'구름B'})).data;
 assert.match(a.token,/^[a-f0-9]{64}$/);assert.notEqual(a.id,b.id);
 const area='?region=north&district='+encodeURIComponent('실버 호라이즌');
 const list=await call('GET','/api/rooms'+area,a.token);
 assert.equal(list.code,200);assert.equal(list.data.rooms.filter(r=>r.preset).length,8,'eight permanent rooms');
 const name='CF 원본방 '+Date.now().toString(36);
 const made=await call('POST','/api/rooms',a.token,{region:'north',district:'실버 호라이즌',name,capacity:4,background:4});
 assert.equal(made.code,201);const id=made.data.room.id;
 for(const u of [a,b])assert.equal((await call('POST','/api/rooms/'+id+'/join',u.token,{})).code,200);
 const want={x:SEATS[4][0][0],y:SEATS[4][0][1]};
 const both=await Promise.all([a,b].map(u=>call('POST','/api/presence',u.token,{position:want})));
 assert.deepEqual(both.map(x=>x.code),[200,200]);
 const pos=both.map(x=>x.data.position.x+','+x.data.position.y);
 assert.equal(new Set(pos).size,2,'one authority gives two different native seats');
 assert.ok(pos.includes(want.x+','+want.y));
 const sent=await call('POST','/api/chat',a.token,{text:'클라우드플레어 채팅 확인'});
 assert.equal(sent.code,201);
 const seen=await call('GET','/api/snapshot?after=0',b.token);
 assert.equal(seen.data.peers.length,2);
 assert.ok(seen.data.entries.some(e=>e.text==='클라우드플레어 채팅 확인'));
 if(process.env.FOURLEAF_RESTART_CMD){
  require('node:child_process').execSync(process.env.FOURLEAF_RESTART_CMD,{stdio:'inherit'});
  const c=(await call('POST','/api/session',null,{nick:'구름C'})).data;
  const again=await call('GET','/api/rooms'+area,c.token);
  assert.ok(again.data.rooms.some(r=>r.id===id&&r.name===name),'user room survives a restart');
  assert.equal((await call('POST','/api/rooms/'+id+'/join',c.token,{})).code,200);
  const hist=await call('GET','/api/snapshot?after=0',c.token);
  assert.ok(hist.data.entries.some(e=>e.text==='클라우드플레어 채팅 확인'),'history survives a restart');
 }
 // Leave no QA room in the (possibly public) authority.
 const owner=process.env.FOURLEAF_RESTART_CMD?(await call('POST','/api/session',null,{resume:a.token,nick:'구름A'})).data:a;
 const closed=await call('POST','/api/rooms/'+id+'/close',owner.token,{});
 assert.equal(closed.code,200,'the smoke room is closed again');
 console.log('CLOUDFLARE CHAT AUTHORITY SMOKE PASS',JSON.stringify({base:BASE,room:id,seats:pos}));
})().catch(e=>{console.error('CLOUDFLARE CHAT AUTHORITY SMOKE FAILED',e.stack||e);process.exit(1)});
