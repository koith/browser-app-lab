'use strict';
/* Card portrait integrity (ACT-05).
 * The CHR -> CardData/chm_N table comes from the 2002 client: 4Leaf.dll
 * formats CardData/chm_%d.gif with byte +0x23 of the card's
 * DBInfo/CSItemInfo.dat record (docs/evidence/act05/card-face-map.json).
 * Every card must show exactly its own verified face; 0156 has no face in
 * the 2002 data and keeps the original IMG cardback. */
const assert=require('node:assert/strict');
const path=require('node:path');
const fs=require('node:fs');
const {chromium}=require('playwright');
const evidence=JSON.parse(fs.readFileSync(path.resolve(__dirname,'../docs/evidence/act05/card-face-map.json'),'utf8'));
const FACE=Object.fromEntries(evidence.cards.filter(c=>c.status==='VERIFIED').map(c=>[c.chr,c.face]));
(async()=>{
 const browser=await chromium.launch({headless:true,args:['--no-sandbox']});
 const page=await browser.newPage({viewport:{width:800,height:600},serviceWorkers:'block'});
 const errors=[];page.on('pageerror',e=>errors.push(String(e)));
 await page.addInitScript(()=>{window.LEAF_CENTRAL_API_URL='';});
 try{
  await page.goto(process.env.FOURLEAF_TEST_URL||'file://'+path.resolve(__dirname,'../index.html'));
  await page.waitForFunction(()=>window.__ROG_TEST__&&window.__ROG_TEST__.cardFaceFor);
  const rows=await page.evaluate(()=>{
   const T=window.__ROG_TEST__;
   return (window.ORIGINAL_LEAF_CHESSMEN||[]).map(c=>({id:c.id,name:c.name,
    src:T.cardFaceFor('c_'+c.id),evidence:T.portraitEvidence('c_'+c.id)}));
  });
  assert.equal(rows.length,98,'genuine full CHR roster including missing 0156');
  assert.equal(Object.keys(FACE).length,97,'97 CHR cards have a verified CSItemInfo face');
  const faces=new Map();
  for(const r of rows){
   const face=FACE[r.id];
   const expected=face?'./original/CardData/chm_'+face+'.png':'./original/IMG/avatarback.png';
   assert.equal(r.src,expected,r.id+' must show its own CSItemInfo CardData face');
   assert.equal(r.evidence,face?'verified-CSItemInfo-CardData-face':'no-verified-CardData-portrait');
   if(face){assert.ok(!faces.has(face),'chm_'+face+' used by '+faces.get(face)+' and '+r.id);faces.set(face,r.id);}
  }
  assert.deepEqual(rows.filter(r=>!FACE[r.id]).map(r=>r.id),['0156'],'only 0156 lacks a 2002 face');
  const sizes=await page.evaluate(async faces=>Promise.all(faces.map(f=>new Promise(res=>{
   const i=new Image();i.onload=()=>res([f,i.naturalWidth,i.naturalHeight]);i.onerror=()=>res([f,0,0]);
   i.src='./original/CardData/chm_'+f+'.png';}))),[...faces.keys()]);
  assert.deepEqual(sizes.filter(([,w,h])=>!(w>0&&h>0)),[],'every mapped face decodes');
  assert.deepEqual(errors,[]);
  console.log('CARD PORTRAIT CSITEMINFO FACE INTEGRITY PASS',JSON.stringify({
   cards:rows.length,verifiedFaces:faces.size,missing:['0156']}));
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exit(1);});
