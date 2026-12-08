'use strict';
/* SRC-01: every original image the live app actually loads must be in
 * docs/evidence/src01/resource-provenance.json with a source archive member,
 * a screen use, and the same SHA-256 as the bytes the browser received.
 * Screens: world map, chat town + chat room (balloon), Magic Carden shop
 * (2004 and 2002), dice game on DMP 0172 with a roll and a battle.
 * Regenerate the record with: python3 tools/src01-resource-provenance.py --check */
const assert=require('node:assert/strict');
const crypto=require('node:crypto');
const fs=require('node:fs');
const path=require('node:path');
const {chromium,webkit}=require('playwright');
const BASE=process.env.FOURLEAF_TEST_URL||'http://127.0.0.1:8765/';
const report=JSON.parse(fs.readFileSync(path.join(__dirname,'..','docs','evidence','src01','resource-provenance.json'),'utf8'));
const col=Object.fromEntries(report.columns.map((c,i)=>[c,i]));
const byPath=new Map(report.assets.map(r=>[r[col.path],r]));
(async()=>{
 const engine=process.env.FOURLEAF_BROWSER==='webkit'?webkit:chromium;
 const browser=await engine.launch(engine===chromium?{args:['--no-sandbox']}:{});
 const seen=new Map(),screens={};
 try{
  const ctx=await browser.newContext({viewport:{width:1280,height:900},serviceWorkers:'block'});
  const page=await ctx.newPage();const errors=[];page.on('pageerror',e=>errors.push(String(e)));
  let screen='boot';
  page.on('response',async res=>{
   const u=new URL(res.url());const i=u.pathname.indexOf('/original/');
   if(i<0||!/\.png$/i.test(u.pathname)||res.status()!==200)return;
   const rel=decodeURIComponent(u.pathname.slice(i+'/original/'.length));
   try{const body=await res.body();
    seen.set(rel,{sha:crypto.createHash('sha256').update(body).digest('hex'),screen});
    (screens[screen]||=new Set()).add(rel)}catch{}
  });
  await page.addInitScript(()=>{window.LEAF_CENTRAL_API_URL=''});
  await page.goto(BASE);
  await page.waitForFunction(()=>window.__ROG_TEST__&&window.__LEAF_SOCIAL__);
  await page.waitForTimeout(1500);
  screen='chat';
  await page.evaluate(()=>{window.__LEAF_SOCIAL__.openRegion('north');window.__ROG_TEST__.go('rooms')});
  await page.waitForTimeout(800);
  await page.evaluate(()=>{window.__LEAF_SOCIAL__.openDirectory();window.__LEAF_SOCIAL__.createRoom('SRC-01',4,12)});
  await page.waitForFunction(()=>window.__LEAF_SOCIAL__.getState().view==='room');
  await page.locator('#message').fill('출처 검사');await page.locator('#message').press('Enter');
  await page.waitForTimeout(1500);
  screen='shop';
  await page.evaluate(()=>window.__ROG_TEST__.go('shop'));
  await page.waitForTimeout(800);
  await page.evaluate(()=>window.__LEAF_SHOP_ERA__?.setEra('2002'));
  await page.waitForTimeout(800);
  await page.evaluate(()=>window.__LEAF_SHOP_ERA__?.setEra('2004'));
  await page.waitForTimeout(500);
  screen='dice';
  await page.evaluate(()=>window.__ROG_TEST__.go('lobby'));
  await page.locator('#lobby-create').click();
  await page.locator('#game-mode').selectOption('hotseat');
  await page.evaluate(()=>{const s=document.getElementById('map-select');const o=[...s.options].find(o=>o.dataset.originalMapId==='0172');
   if(o){s.value=o.value;s.dispatchEvent(new Event('change',{bubbles:true}))}});
  await page.locator('#start-game').click();
  await page.waitForSelector('#game:not(.hidden)');
  await page.waitForTimeout(1500);
  await page.locator('#roll-btn').click({timeout:8000}).catch(()=>{});
  await page.waitForTimeout(3000);
  screen='battle';
  await page.evaluate(async()=>{const T=window.__ROG_TEST__,m=T.getMatch();
   m.players[0].team=['c_0040'];m.players[1].team=['c_0063'];T.drawGame();
   // the battle waits for the player's 결과 확인; seeing it render is enough
   await Promise.race([T.resolveBattle(m.players[0],m.players[1],false),new Promise(r=>setTimeout(r,5000))])}).catch(()=>{});
  await page.waitForTimeout(4000);
  // check every loaded original image
  const missing=[],shaDiff=[],unused=[];
  for(const [rel,v] of seen){
   const r=byPath.get(rel);
   if(!r){missing.push(rel);continue}
   if(r[col.sha256]!==v.sha)shaDiff.push(rel);
   if(!r[col.archive]||!r[col.member]||r[col.screenUse]==='UNCLASSIFIED')missing.push(rel+' (no source/use)');
   if(r[col.runtimeUse]==='unreferenced')unused.push(rel);
  }
  const summary={engine:engine.name(),loaded:seen.size,
   byScreen:Object.fromEntries(Object.entries(screens).map(([k,s])=>[k,s.size])),
   byArchive:[...seen.keys()].reduce((a,k)=>{const r=byPath.get(k);const n=r?r[col.archive]:'missing';a[n]=(a[n]||0)+1;return a},{}),
   missing:missing.length,shaDiff:shaDiff.length,loadedButMarkedUnreferenced:unused.length};
  console.log(JSON.stringify(summary));
  assert.ok(seen.size>=150,'the walk loads a broad set of original images ('+seen.size+')');
  for(const s of ['chat','shop','dice','battle'])assert.ok(screens[s]?.size>0,'screen '+s+' loads original images');
  assert.deepEqual(missing,[],'every loaded original image has a source member and a screen use');
  assert.deepEqual(shaDiff,[],'served bytes equal the recorded SHA-256');
  assert.deepEqual(unused,[],'no loaded image is recorded as unreferenced');
  assert.equal(report.totals.misclassified,0,'no ROLL/dice/3D misclassification');
  assert.equal(report.totals.unresolved,0,'every original image resolves to a source member');
  assert.deepEqual(errors,[]);
  if(process.env.LEAF_AUDIT_OUT)fs.writeFileSync(process.env.LEAF_AUDIT_OUT,JSON.stringify(summary,null,1)+'\n');
  console.log('SRC-01 RUNTIME PROVENANCE PASS',engine.name());
 }finally{await browser.close()}
})().catch(e=>{console.error('SRC-01 RUNTIME PROVENANCE FAILED',e.stack||e);process.exit(1)});
