'use strict';
/* DIE-02 / M07: all 4 D4 and all 6 D6 results replayed twice in live
 * Chromium/WebKit with the original move-roll logic of the 2002 Dice.dll
 * (docs/evidence/m07/dice-mode0-native.json): 33 ms ticks, slot 20 loops
 * while the die falls and bounces (vy+=5, floor 300, vy=10-vy), the die
 * rests on slot (result-1) once slot 20 ends with y==300 and vy<=5.
 * No dice roll result or match-state mutation is allowed.
 */
const {chromium,webkit}=require('playwright');
const assert=require('node:assert/strict');
(async()=>{
 const engine=process.env.FOURLEAF_BROWSER==='webkit'?webkit:chromium;
 const browser=await engine.launch({headless:true,...(engine===chromium?{args:['--no-sandbox']}:{})});
 const page=await browser.newPage({viewport:{width:1280,height:900},serviceWorkers:'block'});
 const errors=[];page.on('pageerror',e=>errors.push(e.message));
 try{
  await page.addInitScript(()=>{
   window.LEAF_CENTRAL_API_URL='';
   // Fixed reproducible browser seed: deterministic real game setup, not a
   // new production RNG. The visual fixture supplies each die outcome exactly.
   let state=0x4c454146;
   Math.random=()=>((state=(Math.imul(state,1664525)+1013904223)>>>0)/4294967296);
  });
  await page.goto(process.env.FOURLEAF_TEST_URL||'http://127.0.0.1:8765/',{waitUntil:'domcontentloaded'});
  await page.waitForFunction(()=>window.__ROG_TEST__&&window.__LEAF_DICE_FALL__&&window.ORIGINAL_LEAF_DICE_BLOCKS);
  const verified=await page.evaluate(()=>window.__LEAF_DICE_FALL__.diceBlocksReady);
  assert.deepEqual(verified,{'1171':true,'1223':true},
   'both original D6/D4 block SHA-256 sets must pass');
  await page.locator('[data-route="lobby"]').first().click();
  await page.locator('#lobby-create').click();
  await page.locator('#game-mode').selectOption('hotseat');
  await page.locator('#bot-count').selectOption('1');
  await page.locator('#start-game').click();
  await page.waitForSelector('#game:not(.hidden)');
  const before=await page.evaluate(()=>JSON.stringify(window.__ROG_TEST__.getMatch()));
  const report={};
  // Fixed exhaustive replay: every genuine D4/D6 source face, twice, same game state.
  for(let replay=1;replay<=2;replay++)for(const sides of [4,6])for(let result=1;result<=sides;result++){
   const out=await page.evaluate(async({sides,result})=>{
    const table=window.__LEAF_DICE_FALL__.originalRollTable(sides);
    if(!table)return {failure:'no native original table '+sides};
    const log=[];
    const observe=new MutationObserver(()=>{
     const piece=document.querySelector('#leaf-dice-fall-layer .leaf-fall-piece');
     const img=piece?.querySelector('img');
     if(img)log.push({phase:piece.dataset.rollPhase||'',frame:img.dataset.frame||'',url:img.getAttribute('src')});
    });
    observe.observe(document.body,{subtree:true,attributes:true,attributeFilter:['src','data-frame']});
    let piece=null;
    const watch=setInterval(()=>{piece=document.querySelector('#leaf-dice-fall-layer .leaf-fall-piece')||piece},5);
    let values;
    try{values=await window.__LEAF_DICE_FALL__.roll([result],{sides})}
    finally{clearInterval(watch);observe.disconnect()}
    const rest=table.rest[result-1].frames[0];
    const plan=window.__LEAF_DICE_FALL__.nativeMoveRollPlan([result],[sides],1);
    return {values,log,rest:rest.url,restKey:rest.block+':'+rest.index,
     tumble:piece?.dataset.tumbleSource,role:piece?.dataset.rollTableRole,
     settle:piece?.dataset.nativeSettleTicks,sounds:piece?.dataset.nativeBounceSounds,
     fall:table.fall.frames.map(f=>f.block+':'+f.index),
     member:table.member,planTicks:plan.ticks,planMs:plan.durationMs,
     M:window.__LEAF_DICE_FALL__.nativeMoveRoll};
   },{sides,result});
   assert.ok(!out.failure,JSON.stringify(out));
   assert.deepEqual(out.values,[result],'original animation must not modify engine result');
   assert.equal(out.tumble,'original-OBS-'+out.member+'/Dice.dll-mode0-slot20+rest-slot'+(result-1));
   assert.match(out.role,/Dice\.dll-mode0-slot20-loop\+rest-slot\(r-1\)\/33ms-tick-VERIFIED/);
   assert.deepEqual([out.M.tickMs,out.M.gravity,out.M.floor,out.M.bounce,out.M.settleVy,out.M.flightTicks],
    [33,5,300,10,5,60],'original Dice.dll mode-0 constants');
   const falls=out.log.filter(x=>x.phase==='fall/slot20'&&x.frame.includes(':')).map(x=>x.frame);
   assert.ok(falls.length>=8,'slot-20 source tumble must render many original frames: '+falls.length);
   assert.ok(falls.every(x=>out.fall.includes(x)),'only slot-20 frames while falling');
   assert.equal(out.log.filter(x=>x.frame.startsWith('2:')&&out.member==='1171').length,0,'no slot-12 impact frames in a move roll');
   assert.equal(out.log.at(-1).url,out.rest,'die rests on original rest slot (result-1)');
   const idx=Number(out.restKey.split(':')[1]);
   assert.equal(idx,(sides===6?6:4)+result-1,'rest frame shows the result');
   assert.equal(out.settle,'62');assert.equal(out.planTicks,62);assert.equal(out.planMs,2046);
   assert.equal(out.sounds,'10:3000:100,28:3000:95,42:3000:85,52:3000:65,58:3000:25,60:3000:-55,61:3000:-215');
   report['replay'+replay+'-D'+sides+'-'+result]={fallObserved:falls.length,settleTicks:out.settle};
  }
  assert.equal(Object.keys(report).length,20,'D4×4 + D6×6 replay twice = 20 independent original animation outcome checks');
  assert.equal(await page.evaluate(()=>JSON.stringify(window.__ROG_TEST__.getMatch())),before,
   'presentation cannot mutate real saved match or RNG');
  const tampered=await page.evaluate(async()=>{
   const m=window.ORIGINAL_LEAF_DICE_BLOCKS.members['1171'];
   const old=m.blocks[0].frames[0].sha256;
   m.blocks[0].frames[0].sha256='0'.repeat(64);
   const script=document.createElement('script');
   script.src='./dice-fall.js?integrity-test='+Date.now();
   await new Promise((resolve,reject)=>{script.onload=resolve;script.onerror=reject;document.head.append(script)});
   const ready=await window.__LEAF_DICE_FALL__.diceBlocksReady;
   const rejected=window.__LEAF_DICE_FALL__.originalRollTable(6)===null;
   m.blocks[0].frames[0].sha256=old;
   return {ready,rejected};
  });
  assert.equal(tampered.ready['1171'],false);
  assert.equal(tampered.rejected,true,'tampered original dice block must be refused');
  assert.deepEqual(errors,[],'source roll must not throw browser errors');
  console.log('REAL ORIGINAL D4/D6 ROLL TABLE CHROMIUM/WEBKIT PASS',JSON.stringify({engine:engine.name(),report}));
 }finally{await browser.close()}
})().catch(e=>{console.error('REAL ORIGINAL D4/D6 ROLL TABLE FAILED',e.stack||e);process.exit(1)});
