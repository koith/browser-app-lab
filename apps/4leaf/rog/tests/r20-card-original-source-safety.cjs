'use strict';
/* ACT-05: a card may show CardData/chm_N only when the 2002 CSItemInfo
   record links it (docs/evidence/act05/card-face-map.json). Otherwise the
   genuine IMG cardback (0156). Test the source, the table and the shop DOM. */
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const {chromium}=require('playwright');
const root=path.resolve(__dirname,'..');
const game=fs.readFileSync(path.join(root,'game.js'),'utf8');
assert.ok(game.includes("const originalBodyCardArt=id=>"),'source card fallback routing missing');
assert.ok(game.includes("const NEUTRAL_CARD_ART='./original/IMG/avatarback.png'"));
assert.ok(!game.includes('(sourceId%59)+1'),'must not resurrect false CardData facial matching');
assert.ok(game.includes('verified-CSItemInfo-CardData-face'));
const evidence=JSON.parse(fs.readFileSync(path.join(root,'docs/evidence/act05/card-face-map.json'),'utf8'));
const FACE=Object.fromEntries(evidence.cards.filter(c=>c.status==='VERIFIED').map(c=>[c.chr,c.face]));
assert.equal(Object.keys(FACE).length,97);
assert.equal(new Set(Object.values(FACE)).size,97,'one face per card');
assert.ok(evidence.cards.every(c=>c.status!=='VERIFIED'||c.face===c.item),'face is the CSItemInfo record byte');
(async()=>{
 const browser=await chromium.launch({headless:true,args:['--no-sandbox']});
 const page=await browser.newPage({viewport:{width:1280,height:850},serviceWorkers:'block'});
 const errors=[];page.on('pageerror',e=>errors.push(String(e)));
 try{
  await page.addInitScript(()=>{window.LEAF_CENTRAL_API_URL='';});
  await page.goto(process.env.FOURLEAF_TEST_URL||'http://127.0.0.1:8765/');
  await page.waitForFunction(()=>window.__LEAF_CHR_BODY_MAP__&&window.__ROG_TEST__);
  const roster=await page.evaluate(()=>{
   const map=window.__LEAF_CHR_BODY_MAP__,ids=Object.keys(map.cards);
   return {cards:ids.length,recovered:ids.filter(id=>!!map.resolve(id)).length,
    missing:ids.filter(id=>!map.resolve(id)),runtimeFaces:window.ORIGINAL_LEAF_CARD_FACES};
  });
  assert.equal(roster.cards,98);assert.equal(roster.recovered,97);
  assert.deepEqual(roster.missing,['0156']);
  assert.deepEqual(roster.runtimeFaces,FACE,'runtime table equals the evidence table');
  await page.evaluate(()=>window.__ROG_TEST__.go('shop'));
  await page.waitForSelector('#shop:not(.hidden) #shop-grid');
  await page.waitForFunction(()=>[...document.querySelectorAll('#shop-grid .shop-card:not(.shop-empty) .pixel-portrait')]
   .every(x=>x.complete&&x.naturalWidth>0),null,{timeout:20000});
  const visible=await page.evaluate(()=>[...document.querySelectorAll('#shop-grid .shop-card:not(.shop-empty)')].map(c=>{
   const id=c.dataset.cardId?.replace(/^c_/,'')||'';
   const img=c.querySelector('.pixel-portrait');
   return {id,src:img?.getAttribute('src'),indicator:img?.dataset.cardArtEvidence,
    decoded:Boolean(img?.complete&&img?.naturalWidth>0)};
  }));
  assert.ok(visible.length>=3,'actual native shop has original cards');
  for(const v of visible){
   const f=FACE[v.id];
   assert.equal(v.src,f?'./original/CardData/chm_'+f+'.png':'./original/IMG/avatarback.png',
    'no unrelated original face may impersonate '+v.id);
   assert.equal(v.decoded,true);
   assert.equal(v.indicator,f?'verified-CSItemInfo-CardData-face':'no-verified-CardData-portrait');
  }
  await page.screenshot({path:'leaf-r20-owned-card-source-safety.png'});
  assert.deepEqual(errors,[]);
  console.log('R20_CARD_FACE_CSITEMINFO_SOURCE_PASS',JSON.stringify({roster,liveShopCards:visible.length,CardDataOriginalFaceMap:'CSItemInfo-verified'}));
 }finally{await browser.close()}
})().catch(e=>{console.error('R20_CARD_OWN_SOURCE_FAIL',e.stack||e);process.exit(1)});
