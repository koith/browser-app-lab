'use strict';
/* P0-CHAT: the ChatTown screen uses the 2002 DChatTownMap geometry
 * (docs/evidence/p0-chat/chattown-native-layout.json). Live DOM only. */
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const {chromium,webkit}=require('playwright');
const E=JSON.parse(fs.readFileSync(path.resolve(__dirname,'../docs/evidence/p0-chat/chattown-native-layout.json'),'utf8')).layout;
const rect=v=>Array.isArray(v)?v:v.rect;
(async()=>{
 const engine=process.env.FOURLEAF_BROWSER==='webkit'?webkit:chromium;
 const browser=await engine.launch(engine===chromium?{args:['--no-sandbox']}:{});
 const context=await browser.newContext({viewport:{width:1280,height:850},serviceWorkers:'block'});
 const a=await context.newPage(),b=await context.newPage(),errors=[];
 try{
  for(const [page,nick] of [[a,'원본마을A'],[b,'원본마을B']]){
   page.on('pageerror',e=>errors.push(String(e)));
   await page.addInitScript(()=>{window.LEAF_CENTRAL_API_URL=''});
   await page.goto(process.env.FOURLEAF_TEST_URL||'http://127.0.0.1:8765/');
   await page.waitForFunction(()=>window.__LEAF_SOCIAL__&&window.__ROG_TEST__&&window.__LEAF_TOWN_NATIVE__);
   await page.evaluate(()=>{window.__LEAF_SOCIAL__.openRegion('north');window.__ROG_TEST__.go('rooms')});
   await page.evaluate(n=>{const p=document.getElementById('profile-name');if(p)p.textContent=n},nick);
  }
  await a.waitForFunction(()=>window.__LEAF_TOWN_NATIVE__.state().frame==='DChatTownMap',null,{timeout:15000});
  const m=await a.evaluate(()=>{
   const s=document.getElementById('social-stage').getBoundingClientRect();
   const box=q=>{const r=document.querySelector(q).getBoundingClientRect();return [r.left-s.left,r.top-s.top,r.width,r.height].map(v=>Math.round(v))};
   const hit=q=>{const e=document.querySelector(q),r=e.getBoundingClientRect();const t=document.elementFromPoint(r.left+r.width/2,r.top+r.height/2);return t===e||e.contains(t)};
   const n=document.getElementById('nick'),msg=document.getElementById('message');
   return {town:box('#social-image-frame'),panel:box('.leaf-town-panel'),channel:box('.leaf-town-channel'),
    chatBar:box('.leaf-town-chatbar'),console:box('#chat-log'),editStrip:box('.leaf-town-strip'),
    nameEdit:box('#nick'),messageEdit:box('#message'),userBar:box('.leaf-town-userbar'),userList:box('#leaf-town-users'),
    limits:[msg.maxLength],hits:[hit('#message'),hit('#nick'),hit('#chat-log'),hit('#leaf-town-users')],
    art:getComputedStyle(document.getElementById('leaf-town-native')).getPropertyValue('--leaf-town-chatbar').startsWith('url("data:image/png')};
  });
  for(const k of ['town','panel','channel','chatBar','console','editStrip','nameEdit','messageEdit','userBar','userList'])
   assert.deepEqual(m[k],rect(E[k]),k+' must sit at the original DChatTownMap rectangle');
  assert.deepEqual(m.limits,[E.messageEdit.textLimit],'original message edit text limit');
  assert.deepEqual(m.hits,[true,true,true,true],'every original control stays a live, clickable DOM control');
  assert.equal(m.art,true,'bars are composed from MainFrame/AgentBtn pixels');
  // Two real participants: both appear in the town user list, chat goes through.
  await a.waitForFunction(()=>{const t=[...document.querySelectorAll('#leaf-town-users li')].map(x=>x.textContent);
   return t.includes('원본마을A')&&t.includes('원본마을B')},null,{timeout:25000});
  const names=await a.$$eval('#leaf-town-users li',l=>l.map(x=>x.textContent));
  assert.ok(names.includes('원본마을A')&&names.includes('원본마을B'),JSON.stringify(names));
  await a.fill('#message','마을 채널 원본 배치 확인');await a.press('#message','Enter');
  await b.waitForFunction(()=>document.getElementById('chat-log').textContent.includes('마을 채널 원본 배치 확인'),null,{timeout:15000});
  // Leaving to the world map still works through the MainFrame tool bar.
  await a.locator('[data-route="sky"]').first().click();
  await a.waitForFunction(()=>!document.documentElement.classList.contains('leaf-town-native'));
  assert.equal(await a.locator('#leaf-town-native').count(),0);
  assert.deepEqual(errors,[]);
  console.log('CHATTOWN NATIVE 2002 LAYOUT PASS',JSON.stringify({engine:engine.name(),users:names.length}));
 }finally{await browser.close()}
})().catch(e=>{console.error('CHATTOWN NATIVE 2002 LAYOUT FAILED',e.stack||e);process.exit(1)});
