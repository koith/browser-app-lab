'use strict';
/* 2026-10-18 actual phone screenshot regression. The original TIS pixels
 * are 145x97; no adjacent horizontal/vertical DMP source cell may overlap
 * in the rendered board. The default match must show genuine OBS bodies,
 * never giant 112px CSS chessmen. No 2002 MVE claim is made.
 */
const {chromium}=require('playwright');
const assert=require('node:assert/strict');
const path=require('node:path');
(async()=>{
 const browser=await chromium.launch({headless:true,args:['--no-sandbox']});
 try{
  const page=await browser.newPage({viewport:{width:844,height:390},
   deviceScaleFactor:2,isMobile:true,hasTouch:true,serviceWorkers:'block'});
  const errors=[];page.on('pageerror',e=>errors.push(String(e)));
  await page.addInitScript(()=>{window.LEAF_CENTRAL_API_URL='';});
  await page.goto(process.env.FOURLEAF_TEST_URL||
   'file://'+path.resolve(__dirname,'../index.html'));
  await page.waitForFunction(()=>window.__ROG_TEST__&&window.__LEAF_CAMERA__&&
   window.__LEAF_GENESIS_ACTORS__&&window.ORIGINAL_LEAF_OBS_FRAMES);
  await page.locator('[data-route="lobby"]').first().click();
  await page.locator('#lobby-create').click();
  await page.locator('#game-mode').selectOption('hotseat');
  await page.locator('#bot-count').selectOption('1');
  await page.locator('#map-select').selectOption('4LEAF');
  await page.locator('#start-game').click();
  await page.waitForSelector('#game:not(.hidden)');
  // This test requires two actual source-OBS silhouettes, so select two
  // CHR-verified published bodies instead of the user's saved/default team,
  // which may legally reference an unpublished original body.
  await page.evaluate(()=>{
   const m=window.__ROG_TEST__.getMatch();
   m.players[0].team=['c_0056']; // original member OBS/1040
   m.players[1].team=['c_0088']; // original member OBS/1071
   window.__ROG_TEST__.drawGame();
  });
  await page.waitForFunction(()=>[...document.querySelectorAll('#board-nodes>.tile')]
   .length===104&&[...document.querySelectorAll('#board-pawns .leaf-chess-original-obs')]
   .length===2,null,{timeout:15000});
  await page.waitForFunction(()=>[...document.querySelectorAll('#board-pawns .board-pawn')]
   .every(p=>p.dataset.actorRig==='original-obs-sprite'||
     p.dataset.actorRig==='original-card-portrait-fallback'),null,{timeout:15000});
  const proof=await page.evaluate(()=>{
   const camera=window.__LEAF_CAMERA__.getState();
   const board=[...document.querySelectorAll('#board-nodes>.tile')];
   const actors=[...document.querySelectorAll('#board-pawns .board-pawn')];
   const source=window.ORIGINAL_LEAF_MAPS['0172'];
   const dims=board.map(t=>({x:Number(t.dataset.dmpX),y:Number(t.dataset.dmpY),
    rect:t.getBoundingClientRect(),index:Number(t.dataset.tile),
    native:[t.offsetWidth,t.offsetHeight]}));
   const horizontal=[],vertical=[];
   for(let i=0;i<dims.length;i++)for(let j=0;j<i;j++){
    const a=dims[i],b=dims[j],dx=Math.abs(a.x-b.x),dy=Math.abs(a.y-b.y);
    // Odd-q hex, measured in board.jpg/battle.jpg (BRD-01): a column step is
    // 105/145 of a tile across and 40/97 down; a row step is 80/97 down.
    // Screen units, so the check holds at any phone scale.
    if(dx===1&&dy===0)horizontal.push({
     ids:[a.index,b.index],err:Math.max(Math.abs(Math.abs(a.rect.x-b.rect.x)-a.rect.width*105/145),
      Math.abs(Math.abs(a.rect.y-b.rect.y)-a.rect.height*40/97))});
    if(dx===0&&dy===1)vertical.push({
     ids:[a.index,b.index],err:Math.max(Math.abs(Math.abs(a.rect.y-b.rect.y)-a.rect.height*80/97),
      Math.abs(a.rect.x-b.rect.x))});
   }
   return {
    count:board.length,sourceCells:source.length,
    area:document.querySelector('#board-area').getBoundingClientRect().width,
    size:camera.size,pitch:camera.projectedPitch,
    sourceGrid:camera.sourceGrid,
    actors:actors.map(p=>({
     id:p.dataset.chessmanId,rig:p.dataset.actorRig,
     source:p.dataset.actorSource,
     cssRigVisible:getComputedStyle(p.querySelector('.leaf-chess-actor')).display,
     native:p.querySelector('.leaf-chess-original-obs')?.getAttribute('src'),
     nativeReady:p.querySelector('.leaf-chess-original-obs')?.naturalWidth>15
    })),
    horizontal,vertical,
    nativeSizes:dims.every(x=>x.native[0]===145&&x.native[1]===97),
    originalTileCount:board.filter(t=>t.dataset.tisAlpha==='ready').length,
    fakeBodies:document.querySelectorAll('#board-pawns .board-pawn[data-actor-rig="inferred-8head"]').length,
    fakeCards:document.querySelectorAll('#board-pawns .leaf-chess-original-card-fallback:not([hidden])').length
   };
  });
  assert.equal(proof.count,104,'real DMP still has 104 interactive cells');
  assert.equal(proof.sourceCells,104);
  assert.ok(proof.nativeSizes,'all tile artwork has exact source 145x97 dimensions');
  assert.ok(proof.horizontal.length>=10,'actual horizontal DMP source neighbors audited');
  assert.ok(proof.vertical.length>=10,'actual vertical DMP source neighbors audited');
  assert.ok(proof.horizontal.every(x=>x.err<=1.5),
   'column neighbours sit on the original 105x40 hex step '+JSON.stringify(proof.horizontal.filter(x=>x.err>1.5)));
  assert.ok(proof.vertical.every(x=>x.err<=1.5),
   'row neighbours sit on the original 80 px hex row step '+JSON.stringify(proof.vertical.filter(x=>x.err>1.5)));
  assert.ok(proof.pitch.x===105&&proof.pitch.y===80&&proof.pitch.oddColumnDrop===40,
   'camera uses the 105x80 (+40) projection measured in board.jpg/battle.jpg');
  assert.equal(proof.actors.length,2,'no bogus non-player actor');
  assert.ok(proof.actors.every(a=>a.cssRigVisible==='none'&&
    (a.rig==='original-obs-sprite'?a.native?.includes('/OBS/')&&a.nativeReady:
     a.rig==='original-card-portrait-fallback')),
   'true CHR bodies must show original sprite when published, else genuine CardData portrait');
  assert.equal(proof.fakeBodies,0,'the giant default fake stickman is gone');
  assert.equal(proof.fakeCards,proof.actors.filter(a=>a.rig==='original-card-portrait-fallback').length,
   'unpublished original body must use CardData fallback, never a guessed actor');
  assert.deepEqual(errors,[]);
  await page.screenshot({path:'leaf-iphone-original-board-no-overlap.png'});
  // A real iPhone rotates into a much shorter viewport. Verify source
  // TIS pixel sizes and actual control hit targets stay functional; simply
  // having the buttons somewhere below an invisible 500px CSS min-height
  // is NOT an acceptable landscape recreation.
  await page.setViewportSize({width:844,height:390});
  await page.waitForTimeout(300);
  const landscape=await page.evaluate(()=>{
   const size=(sel)=>{
    const el=document.querySelector(sel),r=el?.getBoundingClientRect();
    if(!el||!r)return null;
    const hit=document.elementFromPoint(r.left+r.width/2,r.top+r.height/2);
    return {x:r.x,y:r.y,w:r.width,h:r.height,
      visible:getComputedStyle(el).visibility!=='hidden'&&r.width>0&&r.height>0,
      topmost:hit===el||el.contains(hit),interceptor:hit?.id||hit?.className?.toString().slice(0,60)};
   };
   const boards=[...document.querySelectorAll('#board-nodes>.tile')];
   return {
    screen:[innerWidth,innerHeight],app:size('#app'),board:size('#board-area'),
    roll:size('#roll-btn'),zoom:size('#board-zoom-reset'),
    tiles:boards.length,
    originalSizes:boards.every(t=>t.offsetWidth===145&&t.offsetHeight===97),
    actorRigs:[...document.querySelectorAll('#board-pawns .board-pawn')].map(a=>a.dataset.actorRig),
    visibleTiles:boards.filter(t=>getComputedStyle(t).visibility==='visible').length
   };
  });
  const fit=await page.evaluate(()=>window.__LEAF_PHONE_FIT__?.getState?.());
  assert.ok(fit.deviceWidth<=844&&fit.deviceHeight<=390&&fit.scale>0&&fit.scale<.7,'original frame fits visible landscape area');
  assert.ok(fit.landscape&&fit.layoutWidth===800&&fit.layoutHeight===600&&landscape.screen[1]===390,'entire 800x600 design frame scales into the real landscape viewport');
  assert.equal(landscape.tiles,104,'turning the iPhone cannot erase original DMP source cells');
  assert.ok(landscape.originalSizes,'landscape must preserve exact native 145x97 TIS PNG pixels');
  assert.ok(landscape.actorRigs.length===2&&landscape.actorRigs.every(a=>
   ['original-obs-sprite','original-card-portrait-fallback'].includes(a)),
   'rotation may not replace actual CHR actor with fabricated web figure');
  assert.ok(landscape.app.x>=-2&&landscape.app.x+landscape.app.w<=844+2&&landscape.app.y>=-2&&landscape.app.y+landscape.app.h<=390+2,'whole original window must fit without zoom or clipping');
   assert.ok(landscape.board.visible&&landscape.board.h>=80,
   'physical board must remain visible on rotated phone: '+JSON.stringify(landscape));
  assert.ok(landscape.visibleTiles>=1,'at least one native tile should be on-screen');
  assert.ok(landscape.roll.visible&&landscape.roll.y>=0&&
   landscape.roll.y+landscape.roll.h<=landscape.screen[1]&&landscape.roll.topmost,
   'real original roll control must stay completely on-screen and touchable in landscape: '+
   JSON.stringify(landscape));
  await page.screenshot({path:'leaf-iphone-landscape-original-board-input.png'});
  console.log('IPHONE ORIGINAL BOARD NONOVERLAP + AUTHENTIC OBS PASS',JSON.stringify({
   tiles:proof.count,pitch:proof.pitch,source:proof.sourceGrid,
   horizontal:proof.horizontal.length,vertical:proof.vertical.length,
   minHorizontalGap:Math.min(...proof.horizontal.map(x=>x.gap)),
   minVerticalGap:Math.min(...proof.vertical.map(x=>x.gap)),
   chessmen:proof.actors
  }));
 }finally{await browser.close()}
})().catch(error=>{console.error('IPHONE 4LEAF REGRESSION FAILED',error.stack||error);process.exit(1)});
