'use strict';
(function(){
const $=id=>document.getElementById(id);
const query=(s,parent=document)=>Array.from(parent.querySelectorAll(s));
// Original retail listings were time-variable. Only SIX exact prices are
// verified as changed on Jan 15; other Jan 15 prices must retain Jan 05
// provenance rather than masquerade as a verified 2003 server price table.
let historicShopDate='2003-01-05';
try{if(localStorage.getItem('4leaf-market-date')==='2003-01-15')historicShopDate='2003-01-15'}catch{}
const routeNames={sky:'포리프 월드맵',city:'켈티카의 거리',rooms:'하이아칸 채팅 타운','dice-channels':'주사위의 잔영 채널 선택',lobby:'주사위의 잔영 대기실',shop:'매직카덴',game:'창세기월드 · 주사위의 잔영','help-screen':'4LEAF 도움말'};
const BASE_CARDS=[
{id:'soldier',name:'솔져',move:1,atk:2,def:2,int:1,point:2,price:180,rank:'normal',portrait:'♟',ability:'방어C'},
{id:'joan',name:'죠안',move:1,atk:3,def:2,int:2,point:3,price:250,rank:'normal',portrait:'♙',ability:'공격C'},
{id:'rashid',name:'라시드',move:2,atk:2,def:2,int:1,point:3,price:350,rank:'normal',portrait:'♘',ability:'이동C'},
{id:'narcia',name:'나르샤',move:1,atk:2,def:2,int:3,point:3,price:390,rank:'normal',portrait:'♗',ability:'지력C'},
{id:'merza',name:'마르자나',move:1,atk:3,def:2,int:2,point:3,price:450,rank:'normal',portrait:'♙',ability:'공격B'},
{id:'iolyn',name:'이올린',move:1,atk:3,def:3,int:2,point:4,price:750,rank:'normal',portrait:'♕',ability:'방어B'},
{id:'christian',name:'크리스티앙',move:2,atk:3,def:3,int:2,point:6,price:2200,rank:'valuable',portrait:'♝',ability:'프리워프'},
{id:'saladin',name:'살라딘',move:1,atk:4,def:4,int:2,point:6,price:5800,rank:'valuable',portrait:'♜',ability:'순간이동'},
{id:'damian',name:'데미안',move:2,atk:2,def:4,int:3,point:6,price:5400,rank:'valuable',portrait:'♞',ability:'블럭'},
{id:'sherazard',name:'셰라자드',move:2,atk:1,def:2,int:5,point:6,price:6300,rank:'valuable',portrait:'♛',ability:'팀 지력+'},
{id:'ironmask',name:'철가면',move:1,atk:4,def:4,int:2,point:7,price:7000,rank:'valuable',portrait:'♚',ability:'디스트로이'},
{id:'schwarz',name:'흑태자',move:2,atk:5,def:3,int:2,point:8,price:26000,rank:'valuable',portrait:'♚',ability:'공격A'}
];
const CHR_SOURCE=window.ORIGINAL_LEAF_CHESSMEN||[];
const HISTORIC_SHOP_PRICE_SNAPSHOT=window.ORIGINAL_LEAF_SHOP_PRICE_SNAPSHOT_20030105||null;
const HISTORIC_SHOP_DELTAS=window.ORIGINAL_LEAF_SHOP_PRICE_CHANGES_20030115||null;
const historicalShopPrice=c=>{
 let archivedName=c.name,exact=true;
 let value=HISTORIC_SHOP_PRICE_SNAPSHOT?.prices?.[archivedName];
 if(!Number.isSafeInteger(value)||value<=0){
  const alias=HISTORIC_SHOP_PRICE_SNAPSHOT?.orthographicAliases?.[c.id];
  if(alias?.chrName!==c.name)return null;
  archivedName=alias.archiveName;exact=false;
  value=HISTORIC_SHOP_PRICE_SNAPSHOT?.prices?.[archivedName];
  if(!Number.isSafeInteger(value)||value<=0)return null;
 }
 const change=historicShopDate==='2003-01-15'?
  HISTORIC_SHOP_DELTAS?.changes?.[archivedName]:null;
 if(change&&change.before===value){
  return {value:change.after,
   evidence:exact?'ARCHIVE-2003-01-15-EXACT-CHANGE':'ARCHIVE-2003-01-15-ALIAS-INFERRED',
   label:archivedName};
 }
 return {value,evidence:exact?'ARCHIVE-2003-01-05-EXACT-NAME':'ARCHIVE-2003-01-05-NAME-ALIAS-INFERRED',
  label:archivedName};
};
const shopPriceEvidenceText=c=>{
 if(c.priceEvidence==='ARCHIVE-2003-01-15-EXACT-CHANGE')return '2003.01.15 변경 시세';
 if(c.priceEvidence==='ARCHIVE-2003-01-15-ALIAS-INFERRED')
  return '2003.01.15 변경 시세·명칭 추정('+c.historicalPriceLabel+')';
 if(c.priceEvidence==='ARCHIVE-2003-01-05-EXACT-NAME')return '2003.01.05 기록 시세';
 if(c.priceEvidence==='ARCHIVE-2003-01-05-NAME-ALIAS-INFERRED')
  return '2003.01.05 시세·명칭 추정('+c.historicalPriceLabel+')';
 return '웹 추정가격 · 원작 시세 미확인';
};
const ABILITY_NAMES={19:'공격C',20:'공격B',21:'공격A',22:'방어C',23:'방어B',24:'이동B',25:'방어B',26:'지력B',27:'지력A',28:'능력 없음',30:'순간이동',31:'팀 지력+',32:'키퍼',33:'프리워프',34:'디스트로이',37:'이동C',38:'공격C',39:'공격B',43:'블럭',56:'흑태자의 힘'};
const LEGACY_IDS={soldier:'c_0096',joan:'c_0078',rashid:'c_0087',narcia:'c_0088',merza:'c_0040',iolyn:'c_0045',christian:'c_0090',saladin:'c_0087',damian:'c_0127',sherazard:'c_0088',ironmask:'c_0091',schwarz:'c_0170'};
const STARTERS=['c_0096','c_0078','c_0040','c_0045'];
const HIGH_PRICES={'살라딘':47000,'셰라자드':46500,'살라딘2':51500,'데미안':49500,'철가면':31000,'흑태자':60000,'크리스티앙':39000};
if(CHR_SOURCE.length>50){
 const originalCards=CHR_SOURCE
 .filter(c=>c.move>=1&&c.move<=2&&c.atk>=1&&c.def>=1&&!['마장기 test','근육이'].includes(c.name))
 .filter(c=>!['근육이','마장기 test','노동자스켈톤'].includes(c.name))
 .map(c=>{
 const historical=historicalShopPrice(c);
 return {id:'c_'+c.id,sourceId:c.id,name:c.name,move:c.move,atk:c.atk,def:c.def,int:c.int,point:Math.max(1,Math.ceil((c.atk+c.def+c.int+c.move)/3)),rank:c.score>=175?'valuable':'normal',
 price:historical?.value??(HIGH_PRICES[c.name]||Math.max(160,Math.round(c.score*18/10)*10)),
 priceEvidence:historical?.evidence||'WEB-INFERRED-PRICE',historicalPriceLabel:historical?.label||null,
 ability:ABILITY_NAMES[c.abilityId]||'능력 '+c.abilityId,abilityId:c.abilityId,element:['Wands','Swords','Cups','Disks','None'][c.element]||'None',score:c.score,portrait:'♟'};});
 BASE_CARDS.splice(0,BASE_CARDS.length,...originalCards);
}
const CARD_MAP=Object.fromEntries(BASE_CARDS.map(c=>[c.id,c]));
function selectHistoricalMarketDate(date){
 if(date!=='2003-01-05'&&date!=='2003-01-15')return false;
 historicShopDate=date;
 for(const c of BASE_CARDS){
  if(!c.sourceId)continue;
  const p=historicalShopPrice({id:c.sourceId,name:c.name});
  if(!p)continue;
  c.price=p.value;c.priceEvidence=p.evidence;c.historicalPriceLabel=p.label;
 }
 try{localStorage.setItem('4leaf-market-date',date)}catch{}
 if(document.getElementById('shop-grid'))drawShop();
 window.dispatchEvent(new CustomEvent('leaf-shop-market-change',
  {detail:{date,changed:date==='2003-01-15'?6:0,provenance:'source-press-only'}}));
 return true;
}
window.__LEAF_HISTORIC_MARKET__={
 setDate:selectHistoricalMarketDate,
 getState:()=>({date:historicShopDate,deltaSource:HISTORIC_SHOP_DELTAS?.source||null,
  changedPrices:historicShopDate==='2003-01-15'?6:0,
  otherPricesVerifiedOnSelectedDate:historicShopDate==='2003-01-05',
  serialRedemptionPriceIsSeparate:true})
};
const DEFAULT_PROFILE={name:'Guest',gp:3000,wins:0,owned:CHR_SOURCE.length>50?STARTERS.slice():['soldier','joan','rashid','narcia'],team:CHR_SOURCE.length>50?['c_0078','c_0096','c_0040']:['joan','soldier','narcia'],serialRedeemed:[]};
const ITEMS=[
{id:'valkyrie',name:'발키리의 창',icon:'⚔',hint:'전투 시 상대 주사위 수의 절반만큼 주사위 추가',sourceId:'0008',battle:true},
{id:'ring',name:'지혜의 반지',icon:'◉',hint:'해당 게임 종료까지 파티 능력 +1',sourceId:'0009'},
{id:'bomb',name:'자폭',icon:'☠',hint:'대전 중 패배를 무효화하고 서로 START 복귀',sourceId:'0010',battle:true},
{id:'wing',name:'날개',icon:'✧',hint:'선택한 1~12칸 전진',sourceId:'0011'},
{id:'step',name:'4칸 전후진',icon:'↔',hint:'선택한 1~4칸 전·후진',sourceId:'0012'},
{id:'flipper',name:'오리발',icon:'♧',hint:'대전 중 패배를 무효화',sourceId:'0013',battle:true},
{id:'charge',name:'어빌리티 50',icon:'✦',hint:'능력 게이지 +50%',sourceId:'0014'},
{id:'charge25',name:'어빌리티 25',icon:'✦',hint:'능력 게이지 +25%',sourceId:'0015'},
{id:'armageddon',name:'아마겟돈',icon:'✹',hint:'모든 체스맨 공격·방어·이동 능력 일시 반감',sourceId:'0016'},
{id:'dove',name:'비둘기',icon:'✧',hint:'5턴 다른 유저와 전투 면역',sourceId:'0017'},
{id:'change',name:'체인지',icon:'⟳',hint:'대전 중 공격·방어 결과 교환',sourceId:'0026',battle:true},
{id:'oddcurse',name:'홀수 저주',icon:'Ⅰ',hint:'전투 중 상대 값이 홀수면 마지막 주사위 제거',sourceId:'0028',battle:true},
{id:'evencurse',name:'짝수 저주',icon:'Ⅱ',hint:'전투 중 상대 값이 짝수면 마지막 주사위 제거',sourceId:'0029',battle:true},
{id:'curse',name:'저주',icon:'♠',hint:'원하는 앞쪽 발판을 저주로 변경',sourceId:'0030'},
{id:'kingbomb',name:'왕폭탄',icon:'✹',hint:'앞쪽 발판에 폭탄 설치',sourceId:'0031'},
{id:'odincurse',name:'오딘의 저주',icon:'☠',hint:'미발매 원작 기획 카드 · 경기 획득 불가',sourceId:'0032',disabled:true},
{id:'keeperA',name:'키퍼 A',icon:'♙',hint:'앞쪽 발판에 강력한 키퍼 소환',sourceId:'0033'},
{id:'keeperB',name:'키퍼 B',icon:'♜',hint:'앞쪽 발판에 중간 키퍼 소환',sourceId:'0034'},
{id:'keeperC',name:'키퍼 C',icon:'♛',hint:'앞쪽 발판에 약한 키퍼 소환',sourceId:'0035'},
{id:'drain25',name:'어빌리티 25 감소',icon:'−',hint:'상대 어빌리티 -25%',sourceId:'0038'},
{id:'drain50',name:'어빌리티 50 감소',icon:'−',hint:'상대 어빌리티 -50%',sourceId:'0039'},
{id:'shoe',name:'여신의 신발',icon:'♘',hint:'3턴 이동 주사위 1개 추가',sourceId:'0040'}
];
const ITEM_MAP=Object.fromEntries(ITEMS.map(i=>[i.id,i]));
const SOURCE_ROUTES=window.ORIGINAL_LEAF_MAPS||{},
 SOURCE_TILES=window.ORIGINAL_LEAF_TILES||{};
// The 2002 source contains 26 real DMP paths, but the extracted client
// metadata names only 25. The 135-cell source map 0170 was silently
// unselectable. Preserve the unmodified archive tables and explicitly
// label an unverified display name; never invent a historical title.
const SOURCE_INFO={...(window.ORIGINAL_LEAF_MAP_INFO||{})};
for(const [id,rows] of Object.entries(SOURCE_ROUTES)){
 if(Array.isArray(rows)&&rows.length>=10&&!SOURCE_INFO[id]){
  SOURCE_INFO[id]={
   title:'이름 미확인 · 원본 DMP '+id,
   mode:null,
   metadataStatus:'ARCHIVE-MAP-PRESENT/TITLE-UNVERIFIED'
  };
 }
}
const SOURCE_IDS=Object.fromEntries(Object.entries(SOURCE_INFO).map(([id,info])=>[info.title,id]));
// 4LEAF OFFICIAL 2003-02-21 map update: specifically "[Non]Stadium",
 // "[Non]한반도", "[Non]악마의 달팽이" disable PLAYER-VS-PLAYER combat.
 // The 2002 Dice source map metadata names the normal variants without
 // [Non], and its 26 DMP routes DO NOT verify the later Non route assets.
 // Do NOT silently turn off PvP on the regular original source maps.
 // No invented [Non] source map/texture is registered until recovered.
const isHistoricalNonBattleTitle=title=>/^\[Non\]/i.test(title);
const MAPS={
'4LEAF':{length:70,non:false,warp:[11,38],keepers:[13,29,47,61],jail:[24],chests:[6,32,52],boost:[17,49],attribute:[20,43],joker:[36]},
'워프게이트':{length:70,non:false,warp:[8,19,30,41,52,63],keepers:[24,45,58],jail:[34],chests:[13,37],boost:[17,56],attribute:[28],joker:[48]},
'PK':{length:70,non:false,warp:[17,53],keepers:[11,26,43,59],jail:[33],chests:[15,46],boost:[9,35],attribute:[25,50],joker:[56]},
'Stadium':{length:62,non:false,warp:[19,45],keepers:[14,27,46],jail:[33],chests:[7,23,42],boost:[15,37],attribute:[28,53],joker:[51]},
'악마의 달팽이':{length:76,non:false,warp:[20,57],keepers:[14,32,49,66],jail:[26,55],chests:[7,38,60],boost:[18,41],attribute:[28,53],joker:[47]}
};
const BOT_NAMES=['티치엘','막시민','보리스','루시안','이스핀','시벨린','루시아'];
const COLORS=['#fff3bf','#91f2d1','#ffb4c4','#abc3ff','#e9b8fb','#ffda80','#ff9bab','#d9efff'];
const PAWNS=['♞','♜','♛','♝','♟','♙','♕','♗'];
/* ACT-05: the 2002 client formats CardData/chm_%d.gif from byte +0x23 of
 * the card's DBInfo/CSItemInfo.dat record (4Leaf.dll 0x40094A0F). The CHR
 * id -> chm_N table in original/card-face-map.js is derived from that record
 * (name + element + score). Card UIs show that face. Actors keep using the
 * card's own SHA256-verified CHR body (imageFor). 0156 has no CSItemInfo
 * face (chm_124 is absent from the 2002 CardData), so it stays the
 * authentic IMG cardback; never borrow another card's art. */
const NEUTRAL_CARD_ART='./original/IMG/avatarback.png';
const originalBodyCardArt=id=>{
 const record=CARD_MAP[id];
 if(!record?.sourceId)return null;
 const body=window.__LEAF_CHR_BODY_MAP__?.resolve?.(record.sourceId);
 return body?.frames?.find(f=>f.index===0)?.url||null;
};
const originalCardFace=id=>{
 const face=window.ORIGINAL_LEAF_CARD_FACES?.[CARD_MAP[id]?.sourceId];
 return Number.isInteger(face)?'./original/CardData/chm_'+face+'.png':null;
};
const imageFor=id=>originalBodyCardArt(id)||NEUTRAL_CARD_ART;
const cardFaceFor=id=>originalCardFace(id)||NEUTRAL_CARD_ART;
const portraitEvidence=id=>originalCardFace(id)
 ?'verified-CSItemInfo-CardData-face':'no-verified-CardData-portrait';
function assignCardImage(image,id){
 const src=cardFaceFor(id);
 image.dataset.cardArtEvidence=portraitEvidence(id);
 image.onerror=()=>{
  image.onerror=null;
  if(src!==NEUTRAL_CARD_ART){
   image.dataset.cardArtEvidence='original-CardData-face-unavailable/cardback-fallback';
   image.src=NEUTRAL_CARD_ART;
  }
 };
 image.src=src;
}
const townAvatar=(i)=>'./original/Registry/sava'+String([0,82,6,1,85][i%5]).padStart(2,'0')+'.png';
let remoteAct=false,remoteBattle=null,remoteBattleSequence=0;
let shopPage=0;
let profile,match=null,route='sky',chosenCard=CHR_SOURCE.length>50?'c_0040':'joan',group='all',currentRoom='샤이닝 브리즈',soundOn=false,audioCtx=null,busy=false,bgm=null,bgmTrack=null;
// A truncated local save may be left by an interrupted browser/PWA write.
// Never erase its original bytes merely because JSON.parse failed at boot.
let unreadableSavedMatchRaw=null;
let nonResumableSavedMatchRaw=null,nonResumableSavedMatchKind='invalid';
const safe=(v,f)=>{
 let raw=null;
 try{
  raw=localStorage.getItem('rog_'+v);
  const value=JSON.parse(raw);
  return value===null?f:value;
 }catch(error){
  if(v==='match'&&raw!==null){
   unreadableSavedMatchRaw=raw;
   // SyntaxError messages can quote source JSON fragments containing names.
   // Log only the error category; never expose the damaged save contents.
   console.warn('4LEAF saved game is unreadable; original storage retained for recovery',error?.name||'parse-error');
  }
  return f;
 }
};
profile=safe('profile',DEFAULT_PROFILE);
if(!profile||!Array.isArray(profile.owned))profile=structuredClone(DEFAULT_PROFILE);
if(CHR_SOURCE.length>50){
 profile.owned=[...new Set(profile.owned.map(id=>LEGACY_IDS[id]||id).filter(id=>CARD_MAP[id]))];
 if(!profile.owned.length)profile.owned=STARTERS.slice();
 profile.team=(profile.team||[]).map(id=>LEGACY_IDS[id]||id).filter(id=>CARD_MAP[id]).slice(0,4);
 if(!profile.team.length)profile.team=DEFAULT_PROFILE.team.slice();
 if(!CARD_MAP[chosenCard])chosenCard=profile.owned[0];
}
// Card serial numbers were verified by the ORIGINAL server, not this static
// browser. We cannot mint or validate redemption codes. Preserve provenance
// ONLY when an imported/saved profile explicitly records a redeemed card.
// Never infer serial ownership from card rarity, CHR ID or shop purchases.
profile.serialRedeemed=Array.isArray(profile.serialRedeemed)
 ?[...new Set(profile.serialRedeemed.map(id=>LEGACY_IDS[id]||id).filter(id=>
   typeof id==='string'&&profile.owned.includes(id)&&Boolean(CARD_MAP[id])))]:[];
// A syntactically valid JSON document can still be an unsafe match: a
// finished game, a missing player, or a truncated schema. The previous
// bootstrap silently rewrote ALL such records to the JSON literal null.
// Keep their exact bytes until the player explicitly starts a new game.
function resumableSavedMatch(m){
 if(!m||typeof m!=='object'||Array.isArray(m)||m.finished)return false;
 if(typeof m.map!=='string'||!Object.hasOwn(MAPS,m.map)&&
    !Object.hasOwn(SOURCE_IDS,m.map))return false;
 if(!['ai','hotseat','network'].includes(m.mode)||
    !Array.isArray(m.tiles)||m.tiles.length<2||m.tiles.length>500||
    !Array.isArray(m.players)||m.players.length<2||m.players.length>8||
    !Number.isInteger(m.active)||m.active<0||m.active>=m.players.length||
    !Number.isInteger(m.round)||m.round<1)return false;
 return m.players.every(p=>p&&typeof p==='object'&&
  typeof p.name==='string'&&Array.isArray(p.team)&&Array.isArray(p.items)&&
  p.effects&&typeof p.effects==='object'&&!Array.isArray(p.effects)&&
  Number.isInteger(p.position)&&p.position>=0&&p.position<m.tiles.length);
}
const savedMatch=safe('match',null);
if(resumableSavedMatch(savedMatch)){
 match=savedMatch;
 // Saved AI games never resume automatic dice turns without fresh consent.
 if(match.mode==='ai')match.botAutoplay=false;
}else if(savedMatch!==null){
 // Do not promote a damaged match to live gameplay. Equally, never erase a
 // completed game's moves, participants, or history merely by opening 4LEAF.
 try{
  nonResumableSavedMatchRaw=localStorage.getItem('rog_match');
  nonResumableSavedMatchKind=savedMatch?.finished===true?'finished':'invalid';
 }catch{}
}
function activePlayer(){return match?.players?.[match.active]||null}
function playerCanAct(){
 if(!(match&&!match.finished&&!busy&&activePlayer()))return false;
 // A paused computer turn is manually rollable. Fresh hotseat players
 // already have bot=false; real network permissions remain unchanged.
 if(activePlayer().bot&&!(match.mode==='ai'&&match.botAutoplay===false))return false;
 if(match.mode==='network'&&!remoteAct){
   const net=window.__LEAF_NET__;
   const ownedSeat=net?.role==='host'?0:net?.role==='guest'?1:null;
   return !!(net?.connected&&ownedSeat!==null&&match.active===ownedSeat);
 }
 return true;
}
function refreshResume(){if(!$('resume-game'))return;$('resume-game').classList.toggle('hidden',!(match&&!match.finished&&MAPS[match.map]))}
 // Resuming never silently re-enables AI autoplay; only the visible AI
 // autoplay control can opt in after a saved game is restored.
 function resumeGameFromUserAction(){
  if(!match||match.finished||!MAPS[match.map])return false;
  busy=false;
  if(match.mode==='ai'){match.botAutoplay=false;persist()}
  navigate('game');
  chat('SYSTEM','기존 경기를 이어합니다.'+(match.mode==='ai'?' 컴퓨터 상대의 자동 진행은 일시정지 상태입니다. AI 자동진행 버튼으로 다시 켤 수 있습니다.':''),'system');
  return true;
 }
function archiveUnreadableSavedMatch(){
 if(unreadableSavedMatchRaw===null)return true;
 try{
  const first='rog_match_invalid_backup_v1';
  const prior=localStorage.getItem(first);
  let target=first;
  if(prior!==null&&prior!==unreadableSavedMatchRaw)
   target=first+'_'+Date.now();
  const existing=localStorage.getItem(target);
  if(existing!==unreadableSavedMatchRaw){
   // Never overwrite a different older recovery snapshot.
   if(existing!==null)throw Error('Recovery key collision');
   localStorage.setItem(target,unreadableSavedMatchRaw);
  }
  unreadableSavedMatchRaw=null;
  return true;
 }catch(error){
  console.warn('4LEAF failed to back up unreadable match; refusing to overwrite its bytes',error);
  return false;
 }
}
function archiveNonResumableSavedMatch(){
 if(nonResumableSavedMatchRaw===null)return true;
 try{
  const root='rog_match_'+nonResumableSavedMatchKind+'_backup_v1';
  const prior=localStorage.getItem(root);
  const target=prior===null||prior===nonResumableSavedMatchRaw
   ?root:root+'_'+Date.now();
  const existing=localStorage.getItem(target);
  if(existing!==nonResumableSavedMatchRaw){
   if(existing!==null)throw Error('Recovery backup key already exists');
   localStorage.setItem(target,nonResumableSavedMatchRaw);
  }
  nonResumableSavedMatchRaw=null;
  return true;
 }catch(error){
  console.warn('4LEAF prior match preservation failed; keeping original storage untouched',error?.name||'storage-error');
  return false;
 }
}
function persist(){
 try{
  localStorage.setItem('rog_profile',JSON.stringify(profile));
  // Initial UI/profile updates must not turn malformed original bytes into
  // the literal 'null'. On a real fresh game, retain a separate exact copy
  // before changing the active match key. If backup fails, fail closed.
  if((unreadableSavedMatchRaw===null||(match&&archiveUnreadableSavedMatch()))&&
     (nonResumableSavedMatchRaw===null||(match&&archiveNonResumableSavedMatch())))
   localStorage.setItem('rog_match',JSON.stringify(match));
 }catch(error){console.warn('4LEAF local game save failed',error)}
 if(match?.mode==='network'&&window.__LEAF_NET__?.connected&&window.__LEAF_NET__.role==='host'){
   window.__LEAF_BRIDGE__?.onState?.(match);
 }
}
function log(text){$('status').textContent=text}
function d(sides=6){return 1+Math.floor(Math.random()*sides)}
function rand(a){return Math.floor(Math.random()*a)}
function diceN(n,sides){let values=[];for(let k=0;k<n;k++)values.push(d(sides));return {values,total:values.reduce((a,b)=>a+b,0)}}
function syncMusic(){if(!soundOn){if(bgm)bgm.pause();return}const track=({sky:'00',city:'01',rooms:'02','dice-channels':'03',lobby:'03',shop:'04',game:'05','help-screen':'06'})[route]||'00';if(bgm&&bgmTrack===track){bgm.play().catch(()=>{});return}if(bgm)bgm.pause();bgm=new Audio('./music/'+track+'.mp3');bgm.loop=true;bgm.volume=.28;bgmTrack=track;bgm.play().catch(()=>{})}
function sfx(freq=500,duration=.07){if(!soundOn)return;try{const AC=window.AudioContext||window.webkitAudioContext;audioCtx=audioCtx||new AC();const o=audioCtx.createOscillator(),g=audioCtx.createGain();o.type='triangle';o.frequency.value=freq;g.gain.setValueAtTime(.038,audioCtx.currentTime);g.gain.exponentialRampToValueAtTime(.001,audioCtx.currentTime+duration);o.connect(g);g.connect(audioCtx.destination);o.start();o.stop(audioCtx.currentTime+duration)}catch{}}
// Single reader-preserving rule for ALL writers sharing the original
// #chat-log: game messages, browser/central social chat and network peers.
// New messages follow only when already at bottom. Retained log max differs
// by writer; both authentic native scroll controllers update together.
function appendChatLine(log,node,max=90){
 if(!log||!node)return;
 const oldTop=log.scrollTop;
 const limit=Math.max(0,log.scrollHeight-log.clientHeight);
 const followLatest=log.clientHeight===0||limit-oldTop<=3;
 log.append(node);
 let removedHeight=0;
 while(log.childElementCount>max){
  const first=log.firstElementChild;
  removedHeight+=first.getBoundingClientRect().height;
  first.remove();
 }
 log.scrollTop=followLatest?log.scrollHeight:Math.max(0,oldTop-removedHeight);
 window.__LEAF_NATIVE_DICE_CHAT_SCROLL__?.refresh?.();
 window.__LEAF_NATIVE_SCROLLBAR__?.update?.();
}
window.__LEAF_CHAT_APPEND__=appendChatLine;
function chat(who,message,type=''){
 const line=document.createElement('div');line.className=type;
 const b=document.createElement('b');b.textContent=who+'　';
 line.append(b,document.createTextNode(String(message)));
 appendChatLine($('chat-log'),line,90);
}
function profileUI(){$('nick').textContent=profile.name;$('profile-name').textContent=profile.name;$('my-name').textContent=profile.name;$('gp').textContent=profile.gp.toLocaleString();$('shop-gp').textContent=profile.gp.toLocaleString();$('wins').textContent=profile.wins+'승';persist()}
function navigate(id){if(!routeNames[id])return;route=id;if(id!=='game')$('app')?.classList.remove('dice-items-open');document.getElementById('app')?.classList.toggle('app-classic-dice',id==='game');$('app').classList.toggle('app-game',id==='game');query('.scene').forEach(s=>s.classList.toggle('hidden',s.id!==id));query('[data-route]').forEach(el=>el.classList.toggle('active',el.dataset.route===id));$('where').textContent=routeNames[id];$('chat-location').textContent=routeNames[id];if(id==='game'&&match){
 drawGame();
 const resumedMatch=match,p=activePlayer();
 if(match.mode==='ai'&&match.botAutoplay===true&&p?.bot&&!busy)
  setTimeout(()=>{if(route==='game'&&match===resumedMatch&&!match.finished&&
   match.botAutoplay===true&&activePlayer()?.bot&&!busy)takeTurn()},500);
}if(id==='shop')drawShop();if(id==='lobby'){drawTeam();refreshResume()}window.dispatchEvent(new CustomEvent('leaf-route-change',{detail:{route:id}}));log(routeNames[id]+'에 입장하였습니다.');syncMusic();sfx(610)}
function modal(title,body,buttons){
 // Original Genesis IMG/dialog.png is the native 292x110 panel. Limit the
 // source-backed frame to short, real GAME confirmations and status text;
 // cards, selectors and battle result layouts retain their own full-size UI.
 // The existing live buttons and resolver callbacks are never duplicated.
 const modalNode=$('modal');
 const simple=route==='game'&&typeof body==='string'&&body.length<=180&&
  Array.isArray(buttons)&&buttons.length>=1&&buttons.length<=3;
 if(simple)modalNode.dataset.nativeDiceDialog='IMG/dialog.png';
 else delete modalNode.dataset.nativeDiceDialog;
 $('modal-title').textContent=title;$('modal-content').replaceChildren();if(typeof body==='string'){$('modal-content').textContent=body}else if(body)$('modal-content').append(body);$('modal-buttons').replaceChildren();buttons.forEach(opt=>{const b=document.createElement('button');b.textContent=opt.label;b.className=opt.primary?'primary':'';
  // Native Dice/IMG/okcancelbut.bmp has exactly two captions. Do not put
  // a misleading screenshot label on Exit/Use/Next or custom game actions.
  if(simple&&opt.label==='확인')b.dataset.originalDiceAction='confirm';
  if(simple&&opt.label==='취소')b.dataset.originalDiceAction='cancel';
  b.onclick=()=>{$('modal').classList.add('hidden');if(opt.run)opt.run()};$('modal-buttons').append(b)});$('modal').classList.remove('hidden')}
function ask(title,body,options){return new Promise(resolve=>modal(title,body,options.map((a,i)=>({label:a,primary:i===0,run:()=>resolve(i)}))))}
function syncNativeDiceEvent(message){
 // The original app's modern #move-log footer is hidden by the restored
 // 2003 game layout. Render the genuine source 244x52 IMG event frame
 // INSIDE the actual visible battlefield instead, sourced exclusively from
 // real recorded match moves, never an invented status or copied screenshot.
 const area=$('board-area');if(!area||!match)return;
 let output=$('dice-native-event');
 if(!output){
  output=document.createElement('output');
  output.id='dice-native-event';
  output.className='dice-native-event';
  output.setAttribute('role','status');
  output.setAttribute('aria-live','polite');
  output.dataset.source='IMG/eventmsgbox.png';
  area.append(output);
 }
 // The visible frame is the actual 244x52 IMG/eventmsgbox.png source
 // artwork. Put the current LIVE player turn in its real text field rather
 // than painting an unrelated 166x93 modern bubble over historic DMP tiles.
 // Turn ownership comes from the already-authoritative match and banner;
 // history/message remains the exact gameplay event, never manufactured.
 const banner=$('dice-turn-banner');
 const headline=banner?.querySelector('.turn-cue-head')?.textContent||
   ((match.active+1)+'P · '+(activePlayer()?.name||'현재 참가자')+' 차례');
 const turn=document.createElement('strong');turn.className='dice-native-turn-heading';
 turn.textContent=headline;
 const detail=document.createElement('small');detail.className='dice-native-event-detail';
 detail.textContent=String(message||'');
 output.replaceChildren(turn,detail);
 output.title=headline+' | '+String(message||'');
 output.dataset.turnOwner=banner?.dataset.turnOwner||'local';
 output.dataset.turnPlayer=String(match.active);
 output.dataset.eventText=String(message||'');
}
function toast(message){
 log(message);
 const logElement=$('move-log');
 if(logElement){
  logElement.textContent=message;
  // IMG/eventmsgbox.png is a 244x52 original event panel. Its clipped
  // one/two-line text is readable and the full authentic event stays in the
  // DOM title and actual match.history; never manufacture gameplay entries.
  logElement.title=String(message);
  logElement.dataset.nativeSource='IMG/eventmsgbox.png';
 }
 syncNativeDiceEvent(message);
}
function rosterByIds(ids){return (ids||[]).map(id=>CARD_MAP[id]).filter(Boolean).slice(0,4)}
function teamStats(ids){
 const cards=(ids||[]).slice(0,4).map(id=>CARD_MAP[id]||null),field=cards.slice(0,3).filter(Boolean);
 const attack=cards[0]||BASE_CARDS[0],defend=cards[1]||attack,assist=cards[2]||null;
 const same=field.length>0&&field.every(c=>c.move===field[0].move);
 return {move:same?field[0].move:1,atk:attack.atk,def:defend.def,int:assist?assist.int:0,
 attackElement:attack.element||'None',defendElement:defend.element||'None',supportElement:assist?.element||'None',
 point:cards.reduce((sum,c)=>sum+(c?.point||0),0),ability:attack.ability,abilityId:attack.abilityId,portrait:attack.portrait,name:attack.name};
}
function elementalModifier(team,kind,attribute=match?.attribute||'NONE'){
 const stats=teamStats(team),attr=String(attribute).toUpperCase(),element=String(
 kind==='attack'?stats.attackElement:kind==='defense'?stats.defendElement:kind==='support'?stats.supportElement:stats.attackElement
 ).toUpperCase();
 if(kind==='attack'&&element==='SWORDS')return attr==='SWORDS'?2:attr==='CUPS'?-2:0;
 if(kind==='defense'&&element==='WANDS')return attr==='WANDS'?2:attr==='DISKS'?-2:0;
 if(kind==='support'&&element==='CUPS')return attr==='CUPS'?2:attr==='SWORDS'?-2:0;
 if(kind==='move'&&element==='DISKS')return attr==='DISKS'?2:attr==='WANDS'?-2:0;
 return 0;
}
function ownedCards(){return profile.owned.filter(x=>CARD_MAP[x])}
function drawTeam(){
 const root=$('team-select');root.replaceChildren();
 const slots=['공격','방어','지력','보유(4번째)'];
 for(let slot=0;slot<4;slot++){
  const b=document.createElement('button');b.className='team-slot';
  const id=profile.team[slot],c=CARD_MAP[id];
  b.innerHTML='<b>'+slots[slot]+'</b><small>'+(c?c.name:'비어 있음')+'</small><small>'+(c?('M'+c.move+' A'+c.atk+' D'+c.def+' I'+c.int):'—')+'</small>';
  b.title=slot===3?'최대 네 장까지 원정대에 소지할 수 있습니다. 네 번째 체스맨은 대기입니다.':'전투와 이동을 담당하는 체스맨을 배치합니다.';
  b.onclick=()=>{
    const div=document.createElement('div'),label=document.createElement('p');
    label.textContent=slots[slot]+' 체스맨 선택 · 원본 주잔은 네 장을 준비하고 세 명까지 팀으로 업을 수 있습니다.';div.append(label);
    const select=document.createElement('select');
    if(slot>0){const blank=document.createElement('option');blank.value='';blank.textContent='비워두기';select.append(blank)}
    ownedCards().filter(x=>!profile.team.includes(x)||profile.team[slot]===x).forEach(id=>{
      const c=CARD_MAP[id],option=document.createElement('option');option.value=id;
      option.textContent=c.name+' / '+c.point+'pt / 이동'+c.move;
      if(profile.team[slot]===id)option.selected=true;select.append(option);
    });
    div.append(select);
    modal('체스맨 원정대',div,[{label:'선택',primary:true,run:()=>{
      const chosen=select.value;
      commitRosterSelection(slot,chosen);
    }},{label:'취소'}]);
  };
  root.append(b);
 }
 const stats=teamStats(profile.team),limit=Number($('point-limit').value);
 const info=document.createElement('div');info.className='fine';
 info.textContent='파티 '+profile.team.filter(Boolean).length+' / 4명 · '+stats.point+' / '+limit+' POINT · 이동 '+stats.move+' / 공격 '+stats.atk+' / 방어 '+stats.def+' / 지력 '+stats.int;
 root.append(info);
 const label=document.createElement('div');label.className='fine';
 label.textContent='첫 3명: 실제 공격·방어·지력 팀 / 4번째: 출전 대기 체스맨';
 root.append(label);
 // The authentic 794x404 Room/roomback.png has a large CHESSMAN INFO table
 // and four selected-party rows. Keep that source bitmap populated by the
 // very same live game profile, not a second unsynchronised mock inventory.
 window.dispatchEvent(new Event('leaf-dice-roster-change'));
}
// Roster changes are transactions, not speculative UI edits. A quota-
// denied profile write used to leave the NEW party visible until reload and
// could then restore an old lineup silently. Validate and save a candidate
// snapshot BEFORE mutating the real party. The original EXE storage format
// is unverified; this is a WEB save-integrity guard, not an original rule.
function commitRosterSelection(slot,id){
 if(!Number.isInteger(slot)||slot<0||slot>3||typeof id!=='string')return false;
 if(slot===0&&!id)return false;
 if(id&&(!CARD_MAP[id]||!profile.owned.includes(id)))return false;
 const next=profile.team.slice(0,4);
 if(id&&next.some((existing,index)=>index!==slot&&existing===id))return false;
 next[slot]=id;
 if(slot===3&&!id)next.splice(3,1);
 try{
  localStorage.setItem('rog_profile',JSON.stringify({...profile,team:next}));
 }catch(error){
  // No existing party or saved game is modified on quota denial.
  console.warn('4LEAF roster selection not persisted; original party retained',
   error?.name||'storage-error');
  modal('체스맨 원정대 저장 실패',
   '장착 변경 사항을 저장하지 못했습니다. 기존 출전 파티를 유지합니다. 저장 공간을 확인한 뒤 다시 시도하세요.',
   [{label:'확인',primary:true}]);
  return false;
 }
 profile.team=next;
 drawTeam();
 return true;
}
// Source Room table adapter: no synthetic chessmen, no independent roster
// state. All writes take the EXACT existing 4LEAF profile/save path.
window.__LEAF_DICE_ROSTER__={
 getState:()=>({
  owned:ownedCards().map(id=>CARD_MAP[id]).filter(Boolean).map(c=>({
   id:c.id,name:c.name,point:c.point,move:c.move,atk:c.atk,
   def:c.def,int:c.int,ability:c.ability,element:c.element||'None'
  })),
  team:profile.team.slice(0,4),
  pointLimit:Number($('point-limit')?.value||12),
  totalPoints:teamStats(profile.team).point
 }),
 equip:(slot,id)=>{
  if(!Number.isInteger(slot)||slot<0||slot>3||typeof id!=='string')return false;
  if(!profile.owned.includes(id)||!CARD_MAP[id])return false;
  if(profile.team.some((current,i)=>i!==slot&&current===id))return false;
  return commitRosterSelection(slot,id);
 },
 chooseSlot:slot=>{
  const buttons=$('team-select')?.querySelectorAll('.team-slot');
  if(!Number.isInteger(slot)||slot<0||slot>=4||!buttons?.[slot])return false;
  buttons[slot].click();return true;
 }
};
// Original CardShop 판매하기 art is source authentic. Later historical
// player retrospectives record a 25% resale rate after stock limits;
// this is SECONDARY historical evidence, not a recovered server sale table.
// The GP quote uses the selected 2002/2004 dated market sale price, and
// remains separately labelled from the official 2003 serial 1000 GP rule.
// https://seore.org/w/주사위의%20잔영?rev=50
const historicalShopResaleGP=card=>Math.max(0,Math.floor((Number(card?.price)||0)/4));
// Original 4LEAF operation notice, 2003-09-18: serial-number REDEEMED
// cards were resold to Magic Carden for exactly 1,000 GP, regardless of
// market purchase price. This is NOT proof of a 1,000 GP resale for all
// ordinary GP-purchased cards; those retain the explicitly inferred rule.
// https://4leafmemorial.geld.kr/959
const shopResaleQuote=card=>profile.serialRedeemed.includes(card?.id)
 ?{gp:1000,source:'original-2003-serial-redemption-1000gp',
   label:'원작 2003년 시리얼 등록 카드 재판매 1,000 GP'}
 :{gp:historicalShopResaleGP(card),source:'historical-secondary-2002-2004-resale-25pct',
   label:'당시 회고자료 기준 판매가 '+historicalShopResaleGP(card).toLocaleString()+' GP (현 시세의 25%, 원본 서버 계산식 미확인)'};
// An inventory/GP change must not become visible until it is durable.
// On localStorage quota/permission failure, restore exactly the previous
// in-memory balances; a later page reload must not silently undo a purchase
// or remove an item whose sale only appeared to complete.
function commitShopTransaction(change){
 const previousGP=profile.gp,previousOwned=profile.owned.slice(),previousSerial=profile.serialRedeemed.slice();
 // A valid imported old profile may store GP as a decimal string. The old
 // sale path used += directly and converted "3000"+1000 into "30001000".
 // Normalize only inside an actual durable transaction; reject unsafe GP
 // rather than accidentally minting or erasing currency. Original 2003
 // resale prices remain separately provenance-labelled by shopResaleQuote.
 const hasValidGPShape=typeof previousGP==='number'||
  (typeof previousGP==='string'&&/^\d+$/.test(previousGP.trim()));
 const normalizedGP=hasValidGPShape?Number(previousGP):NaN;
 if(!Number.isSafeInteger(normalizedGP)||normalizedGP<0){
  modal('매직카덴 GP 확인 필요',
   '저장된 GP 값이 올바르지 않아 거래를 중단했습니다. 보유 카드와 기존 GP 데이터는 변경하지 않았습니다.',
   [{label:'확인',primary:true}]);
  return false;
 }
 const rollback=()=>{
  profile.gp=previousGP;profile.owned=previousOwned;profile.serialRedeemed=previousSerial;
 };
 try{
  profile.gp=normalizedGP;
  change();
  if(!Number.isSafeInteger(profile.gp)||profile.gp<0||
     !Array.isArray(profile.owned)||!Array.isArray(profile.serialRedeemed))
   throw new RangeError('Unsafe CardShop GP or roster transaction');
  localStorage.setItem('rog_profile',JSON.stringify(profile));
 }catch(error){
  rollback();
  console.warn('4LEAF shop transaction not persisted; old balances retained',
   error?.name||'storage-error');
  modal('매직카덴 저장 실패',
   '카드나 GP 변경 사항을 브라우저에 저장하지 못했습니다. 기존 보유 카드와 GP는 유지했습니다. 저장 공간을 확인한 후 다시 시도하세요.',
   [{label:'확인',primary:true}]);
  return false;
 }
 return true;
}
function shopCanSell(card){
 return !!card&&profile.owned.includes(card.id)&&profile.owned.length>1&&
  !profile.team.includes(card.id)&&
  !(match&&!match.finished&&match.players?.some(p=>p.team?.includes(card.id)));
}
// Historical documentation: the early RARE tier existed, but ZERO
// Rare chessman cards were actually issued before the tier was removed.
// Archive https://seore.org/raw/문서:주사위의%20잔영 (secondary
// retrospective, NOT original 2004 EXE classification data).
// Keep the original 2004 screenshot's RARE tab with honest empty stock,
// never fabricate Rare membership from score or price.
const shopPageSize=()=>window.__LEAF_SHOP_ERA__?.getState?.().era==='2004'?8:9;
function shopFiltered(){
 if(group==='rare')return [];
 return BASE_CARDS.filter(c=>group==='all'||c.rank===group);
}
function selectShopCard(id){
 if(!CARD_MAP[id])return;
 chosenCard=id;
 const cards=shopFiltered(),index=cards.findIndex(c=>c.id===id);
 if(index>=0)shopPage=Math.floor(index/shopPageSize());
 drawShop();
}
function drawShop(){
 const root=$('shop-grid'),cards=shopFiltered(),pageSize=shopPageSize(),pages=Math.max(1,Math.ceil(cards.length/pageSize));
 shopPage=Math.max(0,Math.min(pages-1,shopPage));
 if(!cards.slice(shopPage*pageSize,shopPage*pageSize+pageSize).some(c=>c.id===chosenCard)&&cards.length)chosenCard=cards[shopPage*pageSize].id;
 root.replaceChildren();
 for(let i=0;i<pageSize;i++){
   const c=cards[shopPage*pageSize+i],b=document.createElement('button');
   if(!c){
     b.className='shop-card shop-empty';b.disabled=true;b.setAttribute('aria-hidden','true');
     root.append(b);continue;
   }
   b.className='shop-card'+(chosenCard===c.id?' selected':'');
   // The archived CardShop atlas contains distinct original Normal and
   // Valuable card frames; expose the genuine catalog rarity to the skin.
   b.dataset.rank=c.rank==='valuable'?'valuable':'normal';
   b.dataset.cardId=c.id;
   b.dataset.owned=profile.owned.includes(c.id)?'true':'false';
   b.title=c.name+' · '+c.ability+' · '+c.price.toLocaleString()+'GP · '+
    shopPriceEvidenceText(c)+
    ' · '+(profile.owned.includes(c.id)?'보유':'미보유');
   const art=document.createElement('div');art.className='card-art';
   const img=document.createElement('img');img.className='pixel-portrait';img.alt=c.name;assignCardImage(img,c.id);art.append(img);
   const name=document.createElement('b');name.textContent=c.name;
   const state=document.createElement('span');state.className='card-state';state.textContent=profile.owned.includes(c.id)?'OWN':'NEW';
   b.append(art,name,state);
   b.onclick=()=>selectShopCard(c.id);
   root.append(b);
 }
 $('shop-page').textContent=(shopPage+1)+' / '+pages;
 $('shop-prev').disabled=shopPage===0;$('shop-next').disabled=shopPage>=pages-1;
 query('.group-tab').forEach(b=>b.classList.toggle('selected',b.dataset.group===group));
 const owned=$('shop-owned-list');owned.replaceChildren();
 profile.owned.filter(id=>CARD_MAP[id]).forEach(id=>{
   const c=CARD_MAP[id],b=document.createElement('button');b.className='shop-owned-entry';
   b.dataset.cardId=c.id;b.title=c.name+' ('+c.point+'pt)';
   const icon=document.createElement('img');icon.className='shop-owned-portrait';
   icon.alt='';assignCardImage(icon,c.id);icon.loading='lazy';
   const name=document.createElement('span');name.className='shop-owned-name';name.textContent=c.name;
   const ability=document.createElement('small');ability.className='shop-owned-ability';ability.textContent=c.ability;
   b.append(icon,name,ability);
   if(chosenCard===c.id)b.classList.add('selected');
   b.onclick=()=>{if(!shopFiltered().find(x=>x.id===id))group='all';selectShopCard(id)};
   owned.append(b);
 });
 const c=cards.find(c=>c.id===chosenCard)||cards[0]||null;
 if(!c){
   $('shop-selected').textContent=group==='rare'
    ?'2004년 RARE 탭은 원본 사진에 존재합니다. 역사 자료에는 출시된 RARE 체스맨 카드가 0종으로 기록됩니다. 원본 EXE 분류표는 미확인입니다.'
    :'표시할 카드가 없습니다.';
   $('shop-buy').disabled=true;$('shop-sell').disabled=true;
   $('shop-buy').textContent='선택할 카드 없음';
   $('shop-sell').dataset.resaleStatus='unknown-source';
 }
 if(c){
   $('shop-selected').textContent=c.name+' · '+c.ability+' · '+c.element+' / 이동'+c.move+'　공격'+c.atk+'　방어'+c.def+'　지력'+c.int+'　POINT '+c.point+' / '+c.price.toLocaleString()+' GP · '+shopPriceEvidenceText(c);
   $('shop-buy').disabled=profile.owned.includes(c.id)||profile.gp<c.price;
   $('shop-buy').textContent=profile.owned.includes(c.id)?'보유중':(profile.gp<c.price?'GP 부족':'구입하기');
   const sell=$('shop-sell'),canSell=shopCanSell(c);
   sell.disabled=!canSell;
   sell.textContent='판매하기';
   const resale=shopResaleQuote(c);
   sell.dataset.resaleStatus=resale.source;
   sell.dataset.resaleGp=String(resale.gp);
   sell.title=canSell?
    c.name+' · '+resale.label:
    (profile.team.includes(c.id)?'출전 파티에 포함된 카드는 판매할 수 없습니다.':
    (!profile.owned.includes(c.id)?'먼저 해당 카드를 보유해야 합니다.':'마지막 카드나 진행 중 경기 참가 카드는 판매할 수 없습니다.'));
 }
 profileUI();
}
function buildRoomList(){const list=$('room-list');list.replaceChildren();['샤이닝 브리즈','실버 호라이즌','윈트리 아이스','헤이즐리 웨이브','엘핀 포레스트'].forEach((r,i)=>{const b=document.createElement('button');b.textContent=(i+1)+'. '+r+'　('+(['평원','설원','빙원','해양','숲'][i])+')';b.className=r===currentRoom?'selected':'';b.onclick=()=>{currentRoom=r;const roomScene=document.querySelector('#rooms .room-floor');if(roomScene)roomScene.style.backgroundImage='url("./original/ChatRoom/room'+Math.min(i,5)+'.png")';buildRoomList();$('room-title').textContent='하이아칸 · '+r;chat('SYSTEM',r+' 방에 입장했습니다. 다른 이용자와는 연결되지 않습니다.','system')};list.append(b)});$('room-title').textContent='하이아칸 · '+currentRoom}
function buildPeople(){const root=$('town-figures');if(root)root.replaceChildren()}
function originalTileAt(map,index){
 const id=SOURCE_IDS[map];return SOURCE_TILES[id]?.[index]||null;
}
function generateTiles(map){
 const config=MAPS[map],source=SOURCE_TILES[SOURCE_IDS[map]];
 if(source?.length===config.length)return source.map(entry=>entry.type);
 // Historical map file absent: create a playable but visibly labeled fallback only.
 const sourceRoute=SOURCE_ROUTES[SOURCE_IDS[map]],types=[];
 for(let i=0;i<config.length;i++){
   const entry=sourceRoute?.[i];
   let type=(i===0?'start':i===config.length-1?'goal':'normal');
   if(entry?.[3]===10&&entry[5]>=0&&entry[5]<config.length)type='warp';
   types.push(type);
 }
 return types;
}
function pathCoords(){let pts=[],left=0,right=13,top=0,bottom=7;while(left<=right&&top<=bottom){for(let x=left;x<=right;x++)pts.push([x,top]);for(let y=top+1;y<=bottom;y++)pts.push([right,y]);if(top<bottom)for(let x=right-1;x>=left;x--)pts.push([x,bottom]);if(left<right)for(let y=bottom-1;y>top;y--)pts.push([left,y]);left+=1;right-=1;top+=1;bottom-=1}return pts.map(([x,y])=>({x:5.5+x*(89/13),y:8.5+y*(83/7)}))}
let PATH=pathCoords();
function chooseSourcePath(map){const records=SOURCE_ROUTES[SOURCE_IDS[map]];if(!records||records.length<8){PATH=pathCoords();return}
 /* VERIFIED projection (BRD-01/M04, 2026-11-19). DMP (x,y) is an odd-q
    flat-top hex grid: 451 of 452 diagonal route steps in all 26 source maps
    go down-right/left only from odd columns. board.jpg and battle.jpg (map
    0172, cells 14-21) place the native 145x97 TIS at exactly 105 px per DMP
    column and 80 px per row, odd columns 40 px lower, 1:1 scale - the same
    numbers at which the sprite's top faces tessellate edge to edge. */
 const hex=window.__LEAF_CAMERA__?.getState?.().hexProjection||{pitchX:105,pitchY:80,oddColumnDrop:40};
 const size=window.__LEAF_CAMERA__?.getState?.().size||{width:6000,height:3300};
 const xs=records.map(p=>p[0]),ys=records.map(p=>p[1]);const midX=(Math.min(...xs)+Math.max(...xs))/2,midY=(Math.min(...ys)+Math.max(...ys))/2;
 PATH=records.map(p=>({x:50+(p[0]-midX)*hex.pitchX/size.width*100,y:50+((p[1]-midY)*hex.pitchY+(p[0]&1?hex.oddColumnDrop:0)-hex.oddColumnDrop/2)/size.height*100}))}
function installAuthenticMaps(){const list=$('map-select'),entries=Object.entries(SOURCE_INFO).filter(([id])=>SOURCE_ROUTES[id]&&SOURCE_ROUTES[id].length>9);if(!entries.length)return;list.replaceChildren();const rank=['4LEAF','주사위','워프 게이트','PK','악마의 달팽이','한반도','For the Lucky'];entries.sort((a,b)=>{let i=rank.indexOf(a[1].title),j=rank.indexOf(b[1].title);return (i<0?99:i)-(j<0?99:j)});for(const [id,info] of entries){const title=info.title,length=SOURCE_ROUTES[id].length;const old=MAPS[title]||{};const generate=(step,offset)=>Array.from({length:Math.floor(length/step)},(_,i)=>offset+i*step).filter(i=>i>0&&i<length-1);MAPS[title]={length,non:isHistoricalNonBattleTitle(title),warp:old.warp||generate(30,8),keepers:old.keepers||generate(17,13),jail:old.jail||generate(44,25),chests:old.chests||generate(19,6),boost:old.boost||generate(23,17),attribute:old.attribute||generate(29,20),joker:old.joker||generate(41,36)};const opt=document.createElement('option');opt.value=title;
 opt.textContent=title+' · '+length+'칸 [원본 '+id+
  (SOURCE_TILES[id]?' · 발판 복원':' · 경로 복원')+
  (info.metadataStatus?' · 이벤트/이름 미검증':'')+']';
 opt.dataset.originalMapId=id;
 opt.dataset.historicalTitleVerified=String(!info.metadataStatus);
 list.append(opt)}const randomOption=document.createElement('option');randomOption.value='__RANDOM__';randomOption.textContent='랜덤맵 · 원작 2003.02 업데이트';list.append(randomOption);list.value='4LEAF'}
function freshItems(){return Array.from({length:3},()=>{const pool=ITEMS.filter(item=>!item.disabled);return pool[rand(pool.length)].id})}
function newPlayer(id,bot,name,team){return {id,bot,name,team,position:0,jail:0,ability:0,items:freshItems(),effects:{shoe:0,dove:0,clover:0,spade:0,ring:0,armageddon:0,valkyrie:0,oddcurse:0,evencurse:0,block:0,destroy:0,keeper:0},usedItem:false,color:COLORS[id],pawn:PAWNS[id]}}
function startGame(){return startGameWithConfirmation(false)}
function startGameWithConfirmation(replacementConfirmed){let map=$('map-select').value;const limit=Number($('point-limit').value),stats=teamStats(profile.team);if(map==='__RANDOM__'){const candidates=Object.keys(SOURCE_IDS).filter(name=>MAPS[name]&&SOURCE_ROUTES[SOURCE_IDS[name]]?.length>9);map=candidates[rand(candidates.length)]||'4LEAF';}if(!profile.team[0])return modal('파티 구성','공격 체스맨을 선택하세요.',[{label:'확인',primary:true}]);if(stats.point>limit)return modal('소환 POINT 초과','현재 파티는 '+stats.point+'POINT이며 제한은 '+limit+'POINT입니다.',[{label:'확인',primary:true}]);const selectedMode=$('game-mode').value,hotseat=selectedMode!=='ai',bots=selectedMode==='network'?1:Number($('bot-count').value);
 if(selectedMode==='network'&&(!window.__LEAF_NET__?.connected||window.__LEAF_NET__.role!=='host')){
    return modal('온라인 대전 연결','온라인 대전에서는 먼저 상대 브라우저와 연결해야 합니다. 호스트에서 연결을 시작하세요.',[{label:'확인',primary:true}]);
 }
 // Creating a new room must never silently overwrite an unfinished local
 // game. Keep the entire previous match (tiles, positions, items and history)
 // until the player explicitly confirms replacement. This is an added WEB
 // safety rule; the original 2002 client flow is not evidenced here.
 if(match&&!match.finished){
   if(busy)return modal('진행 중인 턴','주사위와 칸 이벤트 처리가 끝난 뒤 다시 시도하세요.',[{label:'확인',primary:true}]);
   if(!replacementConfirmed){
     const protectedMatch=match;
     return modal('진행 중인 경기 보호',
       '진행 중인 '+match.map+' 경기가 저장되어 있습니다. 새 경기를 시작하면 기존 경기의 진행 위치와 기록이 교체됩니다. 계속하시겠습니까?',
       [{label:'기존 경기 유지',primary:true},
        {label:'새 경기 시작',run:()=>{
          // An async network update can change the active saved match while
          // the confirmation is open. Never overwrite that newer state.
          if(match!==protectedMatch)return modal('경기 상태 변경',
            '기존 경기 상태가 변경되었습니다. 현재 경기를 확인한 뒤 다시 시도하세요.',
            [{label:'확인',primary:true}]);
          startGameWithConfirmation(true);
        }}]);
   }
 }
 // A truncated, completed or schema-invalid previous save must be copied
 // byte-for-byte BEFORE replacing the live match object and moving the DMP
 // camera. persist() already refused the disk overwrite when that backup
 // failed, but the old UI still launched a new, silently unsaved match.
 // Failing the preflight leaves BOTH the original saved bytes and the
 // active game untouched. The player can free browser storage and retry.
 if(!archiveUnreadableSavedMatch()||!archiveNonResumableSavedMatch())
  return modal('기존 경기 보존 실패',
   '브라우저 저장 공간 또는 저장 권한 문제로 기존 경기 기록을 백업하지 못했습니다. 기존 데이터는 유지했습니다. 저장 공간을 확인한 후 다시 시작하세요.',
   [{label:'확인',primary:true}]);
 // Creating the next board can change shared DMP projection even before
 // opening it. Retain the previous coordinates until localStorage confirms
 // that the new match really can survive a reload.
 const previousPath=PATH;
 chooseSourcePath(map);
 let players=[newPlayer(0,false,profile.name,profile.team.slice())];for(let i=0;i<bots;i++){const weakTeams=CHR_SOURCE.length>50?[
 // Default opponents must have an actual recovered OBS body. In the old
 // sample, c_0096 (no decoded OBS source) displayed a HUGE synthetic mannequin.
 // Existing saved/user-selected teams are never silently replaced.
 ['c_0045','c_0042','c_0040'],['c_0042','c_0045','c_0043'],['c_0043','c_0044','c_0045'],['c_0044','c_0045','c_0042'],['c_0045','c_0043','c_0047'],['c_0047','c_0048','c_0045'],['c_0048','c_0049','c_0040']]:
 [['rashid','soldier','narcia'],['joan','narcia','soldier'],['soldier','joan','rashid'],['iolyn','soldier','narcia'],['merza','rashid','soldier'],['christian','soldier','joan'],['damian','soldier','narcia']];let team=weakTeams[i].filter((_,j)=>j===0||limit>=8);while(teamStats(team).point>limit)team.pop();players.push(newPlayer(i+1,!hotseat,selectedMode==='network'?(window.__LEAF_NET__?.guestName||'플레이어 2'):(hotseat?'플레이어 '+(i+2):BOT_NAMES[i]),team))}const nextMatch={version:5,map,mode:selectedMode,botAutoplay:selectedMode==='ai',diceRegion:window.__LEAF_LOBBY__?.getState?.().region||null,diceChannel:window.__LEAF_LOBBY__?.getState?.().channel||null,startedAt:Date.now(),tiles:generateTiles(map),players,active:0,round:1,finished:false,winner:-1,attribute:'NONE',message:'주사위를 굴려 주세요.',lastRoll:[],history:[],pending:null};
 // A backup may succeed yet writing the new, larger game state can still
 // fail (quota exceeded / privacy restrictions). Commit BEFORE changing the
 // visible game or the previous in-memory match; localStorage.setItem is
 // synchronous and leaves the old key unchanged when it throws.
 try{localStorage.setItem('rog_match',JSON.stringify(nextMatch))}
 catch(error){
  PATH=previousPath;
  console.warn('4LEAF new game could not be persisted; old match retained',error?.name||'storage-error');
  return modal('경기 저장 실패',
   '브라우저에 새 경기 진행 기록을 저장할 수 없습니다. 기존 경기 데이터는 유지했습니다. 저장 공간이나 권한을 확인한 후 다시 시작하세요.',
   [{label:'확인',primary:true}]);
 }
 match=nextMatch;busy=false;persist();navigate('game');chat('SYSTEM',map+' 게임을 시작했습니다. '+(selectedMode==='network'?'두 기기 온라인 연결':hotseat?'사람 '+(bots+1)+'명이 번갈아 플레이':'컴퓨터 '+bots+'명과 대전')+'.','system');drawGame();persist()}
function appendMove(message){if(!match)return;match.message=message;match.history.push(message);if(match.history.length>90)match.history.shift();toast(message);persist()}
/* Source-proven historical sprite numbers from original Dice/DMP.pak palette headers:
   Korean event labels map 1-to-1 to separate authentic Dice/TIS.pak images. */
const ORIGINAL_TIS_EVENT={
 start:'0024',goal:'0018',normal:'0015',practice:'0043',
 boost:'0001',boost4:'0000',clover:'0006',ability:'0007',
 blessing:'0009',chest:'0010',curse:'0012',doa:'0014',
 arena:'0017',keeper:'0017',prison:'0019',joker:'0020',
 spade:'0021',ability100:'0023',random:'0035',
 kingbomb:'0021',keeperA:'0017',keeperB:'0017',keeperC:'0017'
};
const ORIGINAL_TIS_ATTRIBUTES={WANDS:'0027',SWORDS:'0025',CUPS:'0011',DISKS:'0013'};
const ORIGINAL_TIS_WARPS={'1':'0028','3':'0030','4':'0031'};
function sourceTileGraphic(type,index){
 const original=originalTileAt(match.map,index);
 if(type==='attribute'){
   const attr=(original?.type==='attribute'?original.attribute:match.attribute)||'WANDS';
   return ORIGINAL_TIS_ATTRIBUTES[attr]||'0027';
 }
 if(type==='warp'){
   const group=(original?.type==='warp'?original.warpGroup:'1')||'1';
   return ORIGINAL_TIS_WARPS[group]||'0028';
 }
 return ORIGINAL_TIS_EVENT[type]||ORIGINAL_TIS_EVENT.normal;
}
function drawBoard(){
 if(!match)return;
 const root=$('board-nodes'),svg=$('board-lines');
 const key=match.map+'|'+match.tiles.join(',');
 if(root.dataset.renderKey!==key){
   // Keep genuine Registry actors and their animation state while replacing
   // event tile content (item swaps, map changes and game resumes).
   const existingPawns=$('board-pawns');
   root.dataset.renderKey=key;root.replaceChildren();svg.replaceChildren();
   const cameraSize=window.__LEAF_CAMERA__?.getState?.().size||{width:2650,height:2050};
   const coords=PATH.slice(0,match.tiles.length).map(p=>({
    x:p.x*cameraSize.width/100,y:p.y*cameraSize.height/100}));
   const path=document.createElementNS('http://www.w3.org/2000/svg','polyline');
   path.setAttribute('points',coords.map(p=>p.x+','+p.y).join(' '));
   path.setAttribute('fill','none');path.setAttribute('stroke','#b6a2d5');
   path.setAttribute('stroke-width','4');path.setAttribute('stroke-linejoin','round');path.setAttribute('opacity','.35');svg.append(path);
   const fragment=document.createDocumentFragment();
   coords.forEach((pos,i)=>{
     const type=match.tiles[i],b=document.createElement('div');b.className='tile '+type;
     b.style.left=PATH[i].x+'%';b.style.top=PATH[i].y+'%';b.dataset.tile=i;
     // Genuine original DMP odd-q hex coordinates are unchanged.
     // Full SOURCE 145x97 pixels on the 105x80 (+40 odd column) honeycomb
     // measured in board.jpg/battle.jpg; neighbouring sprites interlock as
     // in the original and are painted in half-row depth order.
     // Original MVE elevation and camera matrix remain unrecovered.
     const dmp=SOURCE_ROUTES[SOURCE_IDS[match.map]]?.[i];
     if(dmp){
      b.dataset.dmpX=String(dmp[0]);
      b.dataset.dmpY=String(dmp[1]);
      b.dataset.dmpCellCode=String(dmp[2]);
     }
     b.dataset.nativeTisSize='145x97';
     b.dataset.dmpLogicalPitch='70x47';
     b.dataset.projectedPitch='105x80-odd-q-hex';
     // Painter order follows the original DMP grid, not route parity.
     // Cells on the same row are sorted by their genuine x coordinate;
     // a row ahead ALWAYS paints over rows behind it. Reserve +1 for actors.
     const sourceY=dmp?dmp[1]:Math.round(PATH[i].y*100);
     const sourceX=dmp?dmp[0]:Math.round(PATH[i].x);
     // Odd-q hex: an odd column sits half a row lower, so painter depth is
     // counted in half rows (2y + column parity), then by column.
     const halfRow=dmp?2*sourceY+(sourceX&1):sourceY;
     b.style.zIndex=String((halfRow*256+sourceX)*8);
     const sourceArt=sourceTileGraphic(type,i);
     b.dataset.originalArt=sourceArt;
     b.style.setProperty('background','url("./original/Tiles/'+sourceArt+'.png") center / 100% 100% no-repeat','important');
     // Preserve the source's existing RGBA transparent pixels and derive
     // its actual click silhouette. Only genuinely opaque exterior mattes
     // require further masking; every DMP tile stays independently playable.
     window.__LEAF_TIS_ALPHA__?.apply(b,sourceArt);
     if(SOURCE_IDS[match.map]){
       const columns=Math.max(8,Math.sqrt(match.tiles.length)*1.6);
       b.style.width=Math.max(2.5,Math.min(5,72/columns))+'%';
       b.style.height=Math.max(4.5,Math.min(9,120/columns))+'%';
     }
     // Native TIS already contains its original art and event symbol.
     // Never paint invented numbers or web font glyphs over source pixels.
     // Keep cell index discoverable through live metadata and a tooltip.
     b.title=(i+1)+'칸 · '+type;
     b.setAttribute('aria-label',b.title);
     b.onclick=event=>{
      // Mouse/touch must hit an ACTUAL original TIS pixel, not the
      // conservative CSS polygon enclosing transparent source corners.
      // Preserve accessibility: keyboard/button.click() has detail=0.
      if(event?.detail>0&&Number.isFinite(event.clientX)&&Number.isFinite(event.clientY)){
       const sourceHit=window.__LEAF_TIS_ALPHA__?.hitPoint(b,event.clientX,event.clientY);
       if(sourceHit?.ready){
        b.dataset.sourcePixelHit=String(sourceHit.hit);
        b.dataset.sourceHitX=String(sourceHit.x);
        b.dataset.sourceHitY=String(sourceHit.y);
        if(!sourceHit.hit)return;
       }
      }
      log((i+1)+'칸 · '+type+' '+match.players.filter(p=>p.position===i).map(p=>p.name).join(', '));
     };
     fragment.append(b);
   });root.append(fragment);
   if(existingPawns)root.append(existingPawns);
 }
 const currentPositions=new Set(match.players.map(p=>p.position));
 query('.tile',root).forEach((node,i)=>node.classList.toggle('player-here',currentPositions.has(i)));
 drawPawns();
}
// Native DMP cell coordinates, not normalized screen percentages, determine
// which recovered 2D side/rear/front OBS block to use. This is a WEB-facing
// inference from the authentic source route, NOT decoded EXE orientation.
// In particular a long diagonal step must never be called horizontal simply
// because screen projection scales X and Y by different amounts.
function sourceDmpTravelFacing(route,fromIndex,toIndex){
 const from=route?.[fromIndex],to=route?.[toIndex];
 if(!from||!to||!Number.isFinite(from[0])||!Number.isFinite(from[1])||
    !Number.isFinite(to[0])||!Number.isFinite(to[1]))return null;
 const dx=to[0]-from[0],dy=to[1]-from[1];
 if(dy<0)return 'away';
 if(dy>0)return 'toward';
 if(dx<0)return 'left';
 if(dx>0)return 'right';
 return 'toward';
}
window.__LEAF_DMP_TRAVEL__={facing:sourceDmpTravelFacing};
function drawPawns(){
 let layer=$('board-pawns');
 const tiles=$('board-nodes');
 if(!layer){layer=document.createElement('div');layer.id='board-pawns';}
 // Old renderer always painted actors in an isolated high-z sibling layer,
 // so distant characters floated ABOVE every nearer original TIS platform.
 // Dissolve the actor wrapper via CSS display:contents and share the true DMP
 // painter order with interactive original event tiles.
 if(tiles&&layer.parentElement!==tiles)tiles.append(layer);
 const players=match.players;
 for(const stale of query('.board-pawn',layer)){
   if(!players.some(p=>String(p.id)===stale.dataset.id))stale.remove();
 }
 for(const p of players){
   let pawn=query('.board-pawn',layer).find(node=>node.dataset.id===String(p.id));
   if(!pawn){
     pawn=document.createElement('div');pawn.className='board-pawn';pawn.dataset.id=String(p.id);
     const name=document.createElement('span');name.className='board-pawn-name';
     pawn.append(name);layer.append(pawn);
   }
   // Genesis War combat chessman identity derives from the actual FIRST
   // chessman card in the player's real team. Never use ChatTown savaNN.
   // Archive full-body frames are still missing; the temporary articulated
   // eight-head web rig advertises inferred source until frames are decoded.
   window.__LEAF_GENESIS_ACTORS__?.mount(pawn,p,imageFor(p.team[0]));
   const point=PATH[Math.min(p.position,PATH.length-1)]||PATH[0];
   const previous=Number(pawn.dataset.position);
   const moved=pawn.dataset.position!==undefined&&previous!==p.position;
   if(moved){
     // Screen direction of this step on the original DMP path (y grows
     // downward). Moving up the board means walking away from the camera:
     // the actor shows its reviewed rear walk frames instead of a front body
     // sliding backwards. Direction choice is INFERRED, not an EXE table.
     const from=PATH[Math.min(previous,PATH.length-1)];
     const dy=from&&point?point.y-from.y:0;
     const dx=from&&point?point.x-from.x:0;
     // Source 1040/1046/1078 OBS side poses are genuine, but using
     // PROJECTED percent deltas made 10 long diagonals in 26 DMP routes
     // incorrectly select a side-walk animation. Only true native row
     // changes may select rear/front. EXE direction thresholds remain unknown.
     const sourceRoute=SOURCE_ROUTES[SOURCE_IDS[match.map]];
     const grounded=sourceDmpTravelFacing(sourceRoute,previous,p.position);
     pawn.dataset.travelFacing=grounded||
      (dy< -0.5?'away':Math.abs(dy)>0.5?'toward':dx<0?'left':'right');
     pawn.dataset.travelFacingBasis=grounded?'original-DMP-XY/web-direction-inference':
      'projected-path/web-fallback';
     // The original source 0..7 bitmap frames take 7*120ms before frame 7
     // appears at the current explicitly WEB-provisional playback interval.
     // A 240ms timeout truncated EVERY real rolled movement to 0..1. Extend
     // the visual source cycle while keeping real DMP step/dice/turn timing
     // and the incomplete-source 12-character still policy untouched.
     const fullWalk=pawn.dataset.actorRig==='original-obs-sprite'&&
       (pawn.dataset.sourceFrontWalkVerified==='true'||
        pawn.dataset.sourceWalkCoverage?.startsWith('8-of-8-'));
     window.__LEAF_GENESIS_ACTORS__?.pose(pawn,'walk',fullWalk?1040:240);
   }
   pawn.dataset.position=String(p.position);
   // Multiple real players may share an ORIGINAL DMP cell. The old 11px
   // offset stacked native 33..80px OBS bodies completely atop one another,
   // making the original second chessman disappear behind a web proxy.
   // Keep every authoritative DMP position unchanged; spread only their
   // rendered feet within the existing 145x97 tile top. Source game engine
   // same-cell formation offsets are not recovered (INFERRED visual spacing).
   const peers=players.filter(q=>q.position===p.position);
   const slot=peers.findIndex(q=>q.id===p.id);
   const columns=Math.min(3,peers.length);
   const column=slot%columns,row=Math.floor(slot/columns);
   const sourceCellOffsetX=Math.round((column-(columns-1)/2)*32+(row%2)*8);
   const sourceCellOffsetY=-row*22;
   pawn.dataset.cellPeerCount=String(peers.length);
   pawn.dataset.cellPeerSlot=String(slot);
   pawn.dataset.formationSource='inferred-visibility-offset/source-DMP-position';
   // CSS calc(45% + -16px) is invalid and silently drops actor anchoring.
   // Always emit a single signed additive operator instead.
   pawn.style.left='calc('+point.x+'% '+(sourceCellOffsetX<0?'-':'+' )+' '+Math.abs(sourceCellOffsetX)+'px)';
   pawn.style.top='calc('+point.y+'% '+(sourceCellOffsetY<0?'-':'+' )+' '+Math.abs(sourceCellOffsetY)+'px)';
   pawn.style.setProperty('--pawn-color',p.color);
   const platform=tiles?.querySelector('.tile[data-tile="'+p.position+'"]');
   const platformDepth=Number(platform?.style.zIndex);
   // Actor stands above THEIR tile, but genuinely front-facing tiles may
   // occlude them. The original height/mesh code is not recovered; this uses
   // only verified DMP planar painter depth, not fabricated elevation.
   // Reserve 8 depth slots for same-cell formations. Rear actors
   // should paint behind the front row regardless of DOM player order.
   const formationRows=Math.ceil(peers.length/columns);
   const depth=Number.isFinite(platformDepth)?platformDepth+1+(formationRows-1-row):0;
   pawn.dataset.formationRow=String(row);
   pawn.style.setProperty('--leaf-pawn-dmp-depth',String(depth));
   pawn.dataset.depthTile=String(p.position);
   pawn.dataset.dmpPainterDepth=String(depth);
   pawn.classList.toggle('pawn-current',match.active===p.id);
   pawn.querySelector('.board-pawn-name').textContent=p.name;
 }
}
function drawBattlePanels(){
 const root=$('battle-player-panels');if(!root||!match)return;
 // Archival 4LEAF board.jpg/battle.jpg: 1/3/5 on the LEFT, 2/4/6 on
 // the RIGHT. These are genuine match players; empty slots are not NPCs.
 const present=new Map(match.players.map((p,i)=>[i,p]));
 const slots=match.players.length>6?4:3;
 // Move the one live turn status into the actual current-player source rail.
 // Never remove it when rebuilding player cards: it must survive every roll.
 const turnBanner=$('dice-turn-banner');
 if(turnBanner)turnBanner.remove();
 root.replaceChildren();
 const left=document.createElement('div'),right=document.createElement('div');
 left.className='battle-team-side left';right.className='battle-team-side right';
 for(let i=0;i<slots*2;i++){
  const p=present.get(i);
  const card=document.createElement('div');
  card.className='battle-side-card'+(p&&match.active===i?' active':'')+(p?' occupied':' vacant');
  card.dataset.slot=String(i+1);
  card.style.setProperty('--player-tint',p?.color||'#53609a');
  // The original top-left of each 4LEAF portrait explicitly labels 1..8.
  const num=document.createElement('span');num.className='battle-side-num';
  num.textContent=(i+1)+'';
  card.append(num);
  if(p){
   const portrait=document.createElement('div');portrait.className='battle-side-portrait';
   const avatar=document.createElement('img');avatar.alt='';
   // Historical 800x600 battle.jpg player rails show player avatar heads.
   // This is NOT the full-body chessman on the board or CardData party HUD.
   // For the local human use their currently selected Registry avatar.
   const savedAvatar=window.__LEAF_SOCIAL__?.getState?.().avatar;
   const avatarSources=['sava00','sava82','sava06','sava01','sava85','sava02',
    'sava84','sava04','sava03','sava83','sava05','sava86'];
   const participantAvatar=p.id===0&&Number.isInteger(savedAvatar)?
    avatarSources[Math.max(0,Math.min(avatarSources.length-1,savedAvatar))]:
    avatarSources[(Number(p.id)||0)%avatarSources.length];
   avatar.src='./original/Registry/'+participantAvatar+'.png';
   avatar.dataset.sourceRole='player-avatar-not-chessman';
   // Preserve genuine source PNG; compute green-key alpha mask on Pages.
   window.__LEAF_REGISTRY_CHROMA__?.apply(avatar,avatar.getAttribute('src'));
   avatar.decoding='async';
   portrait.append(avatar);
   const info=document.createElement('div');info.className='battle-side-info';
   const nick=document.createElement('b');nick.textContent=p.name;
   const attrs=document.createElement('small');
   attrs.textContent=p.jail>0?'감옥 '+p.jail+'턴':(p.position+1)+'칸 · '+p.ability+'%';
   const meter=document.createElement('i');meter.className='battle-side-meter';
   meter.style.width=Math.max(0,Math.min(100,p.ability))+'%';
   info.append(nick,attrs,meter);
   card.append(portrait,info);
   if(match.active===i&&turnBanner){
    card.append(turnBanner);
    card.setAttribute('aria-current','step');
   }
   card.title=(i+1)+'P '+p.name+' · '+attrs.textContent;
  }else{
   card.setAttribute('aria-label',(i+1)+'번 빈 참가자 슬롯');
  }
  (i%2===0?left:right).append(card);
 }
 root.append(left,right);
}
function drawMinimap(){
 const canvas=$('mini-map-canvas');if(!canvas||!match||PATH.length===0)return;
 const context=canvas.getContext('2d');if(!context)return;
 const {width:w,height:h}=canvas;context.clearRect(0,0,w,h);
 context.beginPath();
 PATH.slice(0,match.tiles.length).forEach((p,i)=>{
   const x=7+(p.x/100)*(w-14),y=10+(p.y/100)*(h-17);
   if(!i)context.moveTo(x,y);else context.lineTo(x,y);
 });
 context.strokeStyle='#b5dbf8';context.lineWidth=2;context.stroke();
 PATH.slice(0,match.tiles.length).forEach((point,i)=>{
   if(match.tiles[i]!=='warp'&&match.tiles[i]!=='goal'&&match.tiles[i]!=='start')return;
   const x=7+point.x/100*(w-14),y=10+point.y/100*(h-17);
   context.fillStyle=match.tiles[i]==='goal'?'#ffe58d':match.tiles[i]==='start'?'#86f5a2':'#68dbfa';
   context.fillRect(x-2,y-2,5,5);
 });
 const cameraView=window.__LEAF_CAMERA__?.getState().visible;
 if(cameraView){
  // Real source-camera DMP viewport, not a static guessed minimap box.
  const x=7+cameraView.x*(w-14),y=10+cameraView.y*(h-17);
  const viewW=cameraView.width*(w-14),viewH=cameraView.height*(h-17);
  context.save();
  context.fillStyle='rgba(74,225,246,.12)';
  context.strokeStyle='#b0f3f8';
  context.lineWidth=1.3;
  context.setLineDash([3,2]);
  context.fillRect(x,y,viewW,viewH);
  context.strokeRect(x+.5,y+.5,Math.max(1,viewW-1),Math.max(1,viewH-1));
  context.restore();
 }
 match.players.forEach(p=>{
   const point=PATH[p.position]||PATH[0];if(!point)return;
   const x=7+point.x/100*(w-14),y=10+point.y/100*(h-17);
   context.beginPath();context.arc(x,y,4,0,Math.PI*2);
   context.fillStyle=p.color;context.fill();
   context.lineWidth=1;context.strokeStyle='#131c4f';context.stroke();
 });
}
/* Original archived board.jpg/battle.jpg place four CHESSMAN headshots in a
   genuine bottom-right 2x2 pane. Drive them from the SAME current party used
   by the 2002-era battle rules, not from fabricated preview characters.
   CHR card to CardData facial mapping is not proven; use owned CHR art. */
function drawNativeChessmen(){
 const root=$('dice-native-party'),toggle=$('dice-items-toggle');
 if(!root||!match)return;
 const p=(match.mode==='hotseat'||match.mode==='network'?activePlayer():match.players[0]);
 if(!p)return;
 const sameUser=root.dataset.playerId===String(p.id);
 const selectedIndex=sameUser?Number(root.dataset.selectedIndex)||0:0;
 root.replaceChildren();
 root.dataset.playerId=String(p.id);
 root.dataset.selectedIndex=String(selectedIndex);
 root.dataset.playerName=p.name;
 // The 2004 battle.jpg right-hand ability slots show tiny FULL-BODY
 // Chessmen, not 75x141 CardData facial headshots. Only twenty recovered
 // OBS members have had a human visual check of their true FRONT packet.
 // Reuse the identical source authority used for live DMP/battle actors;
 // never invent a front-facing direction for unreviewed OBS or an FX member.
 const verifiedFront=window.__LEAF_GENESIS_ACTORS__?.getState()
  ?.originalFrontVisualAudited||{};
 for(let i=0;i<4;i++){
  const cardId=p.team?.[i],source=cardId&&CARD_MAP[cardId],role=['공격','방어','지력','대기'][i];
  const slot=document.createElement(source?'button':'div');
  slot.className='dice-chessman-slot'+(source?' occupied':' vacant')+(i===3?' reserve':'');
  slot.dataset.teamIndex=String(i);
  slot.dataset.cardId=source?source.id:'';
  // CardData facial identity is not sourced; the thumbnail and detail may
  // display the card's own verified source CHR body instead.
  slot.dataset.sourceCardArtwork=source?imageFor(source.id):'';
  slot.setAttribute('aria-label',source?(role+' '+source.name+' 체스맨 정보'):(role+' 비어 있음'));
  if(source){
   slot.type='button';
   slot.title=role+' · '+source.name+' / 이동 '+source.move+' 공격 '+source.atk+' 방어 '+source.def+' 지력 '+source.int;
   const img=document.createElement('img');
   img.className='dice-chessman-face';
   // This CHR card's own visually reviewed FRONT takes priority. Otherwise
   // use the SAME card's source-verified original CHR body, never an
   // unsourced CardData facial portrait or another card's OBS art.
   const obsId=source.id.startsWith('c_')?source.id.slice(2):'';
   const auditedIndex=Object.hasOwn(verifiedFront,obsId)
    ?verifiedFront[obsId]:null;
   const sourceMember=window.ORIGINAL_LEAF_OBS_FRAMES?.[obsId];
   const fullBody=auditedIndex===null?null:
    sourceMember?.frames?.find(frame=>frame.index===auditedIndex);
   if(fullBody){
    img.classList.add('dice-chessman-original-obs');
    img.src=fullBody.url;
    img.dataset.originalMember=sourceMember.originalMember||('10'+obsId.slice(2)+'.obs');
    img.dataset.nativeFrontFrame=String(auditedIndex);
    slot.dataset.rightPortraitSource='OBS.pak/verified-front';
    slot.dataset.rightPortraitFacingEvidence='visually-reviewed';
    img.onerror=()=>{
     img.onerror=null;assignCardImage(img,source.id);
     img.classList.remove('dice-chessman-original-obs');
     slot.dataset.rightPortraitSource='CardData/verified-face-fallback';
     slot.dataset.rightPortraitFacingEvidence='source-load-failed';
    };
   }else{
    assignCardImage(img,source.id);
    // Source-owned frame 0 is a real BODY; front pose is not verified.
    slot.dataset.rightPortraitSource=img.src.endsWith(NEUTRAL_CARD_ART.slice(1))
     ?'IMG/avatarback/no-sourced-portrait'
     :'CardData/verified-CSItemInfo-face';
    slot.dataset.rightPortraitFacingEvidence='unknown';
   }
   slot.dataset.portraitEvidence=portraitEvidence(source.id);
   img.alt=source.name;
   img.loading='eager';
   const stamp=document.createElement('span');stamp.className='dice-chessman-moon';
   stamp.setAttribute('aria-hidden','true');
   const name=document.createElement('b');name.textContent=source.name;
   slot.append(img,stamp,name);
   slot.classList.toggle('selected',selectedIndex===i);
   slot.onfocus=()=>{
    root.dataset.selectedIndex=String(i);
    root.querySelectorAll('.dice-chessman-slot').forEach(s=>s.classList.toggle('selected',s===slot));
   };
   slot.onclick=()=>{
    // Source Dice/IMG.pak stats.png 164x125 (original icon/attribute grid).
    // The previous temporary WEB info dialog was a single portrait and
    // paragraph. Restore actual recovered SOURCE UI art, while retaining
    // independently rendered LIVE CardData values. Its exact historical
    // dialog position/data overlay coordinates are still unverified.
    const content=document.createElement('div');
    content.className='dice-native-chessman-detail';
    content.dataset.originalSourceMember='Dice/IMG.pak:stats.png';
    content.dataset.historicalLayoutVerified='false';
    content.dataset.sourceCardId=source.id;
    const media=document.createElement('div');media.className='dice-native-chessman-media';
    const originalStats=document.createElement('img');
    originalStats.className='dice-native-source-stats';
    originalStats.src='./original/IMG/stats.png';
    originalStats.width=164;originalStats.height=125;
    originalStats.alt='원본 4LEAF 체스맨 능력치 패널';
    originalStats.dataset.originalSourceMember='Dice/IMG.pak:stats.png';
    const portrait=document.createElement('img');assignCardImage(portrait,source.id);
    portrait.className='dice-native-card-detail-portrait';
    portrait.alt=source.name;portrait.width=58;portrait.height=62;
    media.append(originalStats,portrait);
    const stats=document.createElement('dl');stats.className='dice-native-live-card-stats';
    for(const [key,label,value] of [
      ['role','역할',role],['move','이동',source.move],
      ['attack','공격',source.atk],['defense','방어',source.def],
      ['intellect','지력',source.int],['ability','능력',source.ability||'없음'],
      ['point','POINT',source.point]]){
      const term=document.createElement('dt');term.textContent=label;
      const number=document.createElement('dd');
      number.dataset.field=key;number.textContent=String(value);
      stats.append(term,number);
    }
    content.append(media,stats);
    modal('체스맨 · '+source.name,content,[{label:'닫기',primary:true}]);
   };
  }else{
   const blank=document.createElement('span');
   blank.className='dice-chessman-empty';
   blank.textContent='—';
   const name=document.createElement('b');name.textContent=role+' 빈 슬롯';
   slot.append(blank,name);
  }
  root.append(slot);
 }
 // Source IMG/selector.png is a genuine four-action icon atlas. Historical
 // icon-to-action mapping is unverified: use safe existing game actions only,
 // and do NOT invent swapping combat roles or new attack mechanics.
 const occupied=[...root.querySelectorAll('button.dice-chessman-slot.occupied')];
 const inspect=$('dice-inspect-tool');
 if(inspect){
  inspect.disabled=occupied.length===0;
  inspect.onclick=()=>{
   const current=occupied.find(s=>s.dataset.teamIndex===root.dataset.selectedIndex)||occupied[0];
   current?.click();
  };
 }
 const next=$('dice-next-tool');
 if(next){
  next.disabled=occupied.length<2;
  next.onclick=()=>{
   const idx=occupied.findIndex(s=>s.dataset.teamIndex===root.dataset.selectedIndex);
   const item=occupied[(idx+1)%occupied.length];
   item?.focus();
  };
 }
 const abilityTool=$('dice-ability-tool');
 if(abilityTool){
  abilityTool.disabled=$('ability-btn')?.disabled!==false;
  abilityTool.onclick=()=>{
   const ability=$('ability-btn');
   if(ability&&!ability.disabled)ability.click();
  };
 }
 const counter=$('dice-item-count');
 if(counter)counter.textContent=String(p.items?.length||0);
 if(toggle){
  toggle.setAttribute('aria-expanded',String($('app')?.classList.contains('dice-items-open')));
  toggle.onclick=()=>{
   const app=$('app');app.classList.toggle('dice-items-open');
   toggle.setAttribute('aria-expanded',String(app.classList.contains('dice-items-open')));
  };
 }
}
// The source client had a visible current-player workflow. In this web
// reconstruction the tiny English ROUND label was not enough to distinguish
// an automatic opponent from the user's actionable turn.
function updateTurnGuidance(){
 const player=activePlayer();if(!player)return;
 const opponent=match.mode==='ai'&&player.bot;
 const role=window.__LEAF_NET__?.role;
 const remote=match.mode==='network'&&(role==='host'?match.active!==0:role==='guest'?match.active!==1:true);
 let headline,detail,owner;
 if(match.finished){headline='경기 종료';detail='결과를 확인하세요.';owner='finished'}
 else if(opponent){headline='상대 AI 차례';detail=busy?'컴퓨터가 주사위와 이동을 처리하고 있습니다.':
  match.botAutoplay===false?'AI 자동진행 일시정지 · 아래 주사위로 상대 턴을 직접 진행하세요.':'AI가 주사위를 굴릴 차례입니다.';owner='opponent'}
 else if(remote){headline='상대방 차례';detail=busy?'상대방 이동 처리 중입니다.':'상대의 조작을 기다리세요.';owner='opponent'}
 else if(match.mode==='hotseat'){headline=player.name+'님의 차례';detail=busy?'주사위·이동·칸 이벤트 처리 중입니다.':'이 참가자가 주사위를 굴리세요.';owner='local'}
 else{headline='내 차례';detail=busy?'주사위·이동·칸 이벤트 처리 중입니다.':'주사위 굴리기 버튼을 눌러 이동하세요.';owner='local'}
 const banner=$('dice-turn-banner');
 if(banner){banner.dataset.turnOwner=owner;banner.dataset.turnPlayer=String(match.active);
  const title=(match.active+1)+'P · '+headline;
  const line='라운드 '+match.round+' · '+title+' · '+player.name+' | '+detail;
  if(banner.dataset.guideText!==line){
   const heading=document.createElement('strong');heading.className='turn-cue-head';heading.textContent=title;
   const description=document.createElement('small');description.className='turn-cue-detail';description.textContent=player.name+' · '+detail;
   banner.replaceChildren(heading,description);
   banner.dataset.guideText=line;
  }
  banner.setAttribute('aria-label',line);
 }
 const indicator=$('turn-indicator');
 if(indicator){indicator.textContent='ROUND '+match.round+' · '+headline+' ('+player.name+')';indicator.dataset.turnOwner=owner}
 const roll=$('roll-btn');if(roll)roll.textContent=opponent&&match.botAutoplay===false?'⚄ AI 턴 직접 굴리기':'⚄ 주사위 굴리기';
}
function drawGame(){if(!match||!MAPS[match.map])return;chooseSourcePath(match.map);
 const controllingOpponent=match.mode==='ai'&&match.botAutoplay===false;
 const p=(match.mode==='hotseat'||match.mode==='network'||controllingOpponent?activePlayer():match.players[0]),stats=teamStats(p.team);
 const toggle=$('dice-ai-autoplay-toggle');
 if(toggle){
  const ai=match.mode==='ai'&&!match.finished;
  toggle.hidden=!ai;
  toggle.textContent=match.botAutoplay?'AI 자동진행: 켜짐':'AI 자동진행: 일시정지';
  toggle.setAttribute('aria-pressed',String(ai&&match.botAutoplay===true));
  toggle.title=match.botAutoplay?'컴퓨터 상대의 자동 주사위 턴을 일시정지합니다.':
   '상대방 턴을 직접 주사위 굴리기로 진행합니다. 눌러 자동 진행을 다시 켤 수 있습니다.';
 }
 const roll=$('roll-btn');
 if(roll){
  const manualBot=controllingOpponent&&activePlayer()?.bot;
  roll.setAttribute('aria-label',manualBot?activePlayer().name+'의 주사위 직접 굴리기':'주사위 굴리기');
  roll.title=manualBot?'컴퓨터 상대의 이번 턴도 사용자가 직접 굴립니다.':
   match.finished?'경기가 끝났습니다. 대기실에서 새 게임을 시작하세요.':
   busy?'현재 주사위와 칸 이벤트 처리 중입니다.':
   match.mode==='network'&&!playerCanAct()?'상대 연결 또는 자신의 차례를 기다리세요.':
   '이번 참가자의 주사위를 굴립니다.';
 }
$('game-map-title').textContent=match.map;const elapsed=Math.floor((Date.now()-(match.startedAt||Date.now()))/1000);$('mini-time').textContent='TIME '+formatGameDuration(Math.max(0,elapsed))+' / GP '+formatGameDuration(match.players.length*90);$('element-label').textContent=match.attribute;$('player-count').textContent=match.players.length;updateTurnGuidance();$('my-name').textContent=p.name;$('my-stats').textContent='이동 '+stats.move+' · 공격 '+stats.atk+' · 방어 '+stats.def+' · 지력 +'+stats.int;$('my-position').textContent=p.jail>0?'감옥 '+p.jail+'턴':p.position===0?'START':p.position===match.tiles.length-1?'GOAL':(p.position+1)+'번째 칸';$('my-portrait').innerHTML='<img class="player-sprite" alt="" src="'+imageFor(p.team[0]||'soldier')+'">';$('ability-fill').style.width=p.ability+'%';$('game-players').replaceChildren();match.players.forEach((user,i)=>{const li=document.createElement('div');li.className=match.active===i?'is-turn':'';li.textContent=(match.active===i?'▶ ':'　')+user.pawn+' '+user.name+' '+(user.position+1)+'칸 · '+user.ability+'%';li.style.color=user.color;$('game-players').append(li)});$('my-items').replaceChildren();p.items.forEach((itemId,i)=>{const item=ITEM_MAP[itemId],btn=document.createElement('button');btn.className='item-card';btn.innerHTML='<span class="item-icon">'+(item?.icon||'✧')+'</span>'+(item?.name||itemId);btn.title=item.hint;btn.disabled=match.finished||!playerCanAct()||p.usedItem||busy;btn.onclick=()=>useItem(i);$('my-items').append(btn)});$('roll-btn').disabled=!playerCanAct();$('ability-btn').disabled=!playerCanAct()||p.ability<100;$('move-log').textContent=match.message;syncNativeDiceEvent(match.message);drawBoard();drawBattlePanels();drawNativeChessmen();drawMinimap();trackActivePawn()}
// An 800px native client camera at 125% fills only a few gigantic tiles
// on a 390px phone. Preserve each 145x97 native TIS sprite and 70x47 DMP
// pitch, but show a wider source-world slice at game start on small screens.
// This is a responsive WEB camera convention, not a recovered EXE setting.
function defaultDiceCameraZoom(){
 const area=$('board-area');
 return area&&area.clientWidth>0&&area.clientWidth<520?.65:1;
}
const mapViewport={zoom:1,panX:0,panY:0,autoFollow:true,lastTurn:null,matchKey:null};
function trackActivePawn(){
 if(!match||!PATH.length)return;
 // Follow a genuine new participant or new match, not on every UI repaint.
 if(mapViewport.matchKey!==match.startedAt||mapViewport.lastTurn!==match.active){
  if(mapViewport.matchKey!==match.startedAt)mapViewport.zoom=defaultDiceCameraZoom();
  mapViewport.autoFollow=true;mapViewport.panX=0;mapViewport.panY=0;
  mapViewport.matchKey=match.startedAt;mapViewport.lastTurn=match.active;
 }
 if(window.__LEAF_CAMERA__){
  // Follow means keep the actual active pawn at the camera's source anchor.
  // A clamped offset from the previous pawn position is NOT a manual pan;
  // otherwise same-turn movement slowly slides the real pawn off-centre.
  if(mapViewport.autoFollow)window.__LEAF_CAMERA__.viewport(mapViewport.zoom,0,0);
  window.__LEAF_CAMERA__.sync(match,PATH);
  let actual=window.__LEAF_CAMERA__.getState();
  // Roll/tile animations repaint the board often. The active pawn must stay
  // inside the actual visible camera rectangle; previous manual pans and
  // small-screen clamps used to leave the actor outside the view entirely.
  if(mapViewport.autoFollow&&actual.visible){
   const pawn=activePlayer(),point=PATH[pawn?.position];
   const v=actual.visible,pX=point?.x/100,pY=point?.y/100;
   if(Number.isFinite(pX)&&Number.isFinite(pY)&&
      (pX<v.x||pX>v.x+v.width||pY<v.y||pY>v.y+v.height)){
    window.__LEAF_CAMERA__.viewport(mapViewport.zoom,0,0);
    window.__LEAF_CAMERA__.sync(match,PATH);
    actual=window.__LEAF_CAMERA__.getState();
   }
  }
  mapViewport.panX=actual.panX;mapViewport.panY=actual.panY;
  return;
 }
 if(!mapViewport.autoFollow||!match||!PATH.length)return;
 const area=$('board-area'),p=activePlayer(),pos=PATH[p.position];if(!pos)return;
 const w=area.clientWidth,h=area.clientHeight,z=mapViewport.zoom;
 const maxX=w*(z-1)/2,maxY=h*(z-1)/2;
 mapViewport.panX=Math.max(-maxX,Math.min(maxX,(50-pos.x)*(w*.76)*z/100));
 mapViewport.panY=Math.max(-maxY,Math.min(maxY,(50-pos.y)*h*z/100));
 applyMapViewport();
}
function applyMapViewport(){
 if(window.__LEAF_CAMERA__){
  const view=window.__LEAF_CAMERA__.viewport(mapViewport.zoom,mapViewport.panX,mapViewport.panY);
  mapViewport.panX=view.panX;mapViewport.panY=view.panY;
  return;
 }
 const world=$('board-world');if(!world)return;
 world.style.transform='translate('+mapViewport.panX+'px,'+mapViewport.panY+'px) scale('+mapViewport.zoom+')';
 const label=$('board-zoom-reset');if(label)label.title='맵 배율 '+Math.round(mapViewport.zoom*100)+'% · 중앙으로 복귀';
}
function zoomBoard(by){
 mapViewport.zoom=Math.max(.65,Math.min(2.4,Math.round((mapViewport.zoom+by)*100)/100));
 if(mapViewport.zoom===1){mapViewport.panX=0;mapViewport.panY=0}
 // Source game zoom buttons must change the real shared world scale even
 // while follow-camera is enabled. Calling sync() alone kept the previous
 // scale forever until a manual drag disabled follow.
 applyMapViewport();
 if(mapViewport.autoFollow)trackActivePawn();
}
function installBoardControls(){
 $('board-zoom-in').onclick=()=>zoomBoard(.25);
 $('board-zoom-out').onclick=()=>zoomBoard(-.25);
 $('board-zoom-reset').onclick=()=>{mapViewport.zoom=defaultDiceCameraZoom();mapViewport.panX=0;mapViewport.panY=0;mapViewport.autoFollow=true;applyMapViewport();trackActivePawn()};
 const area=$('board-area');
 const minimap=$('mini-map-canvas');
 // Native IMG/minimap.png is backed by a genuine 152x112 game canvas,
 // but the original revival disabled interaction. Keep the source art and
 // bind map clicks to the actual full-size recovered DMP camera.
 let draggingMinimap=null;
 function focusMiniPoint(rx,ry){
  if(!match||route!=='game'||!window.__LEAF_CAMERA__?.focusRatio)return null;
  mapViewport.autoFollow=false;
  const view=window.__LEAF_CAMERA__.focusRatio(
   Math.max(0,Math.min(1,rx)),Math.max(0,Math.min(1,ry)));
  mapViewport.panX=view.panX;mapViewport.panY=view.panY;
  return view;
 }
 const readMiniPointer=e=>{
  const b=minimap.getBoundingClientRect();
  if(!b.width||!b.height)return null;
  const x=(e.clientX-b.left)/b.width*minimap.width;
  const y=(e.clientY-b.top)/b.height*minimap.height;
  return [(x-7)/(minimap.width-14),(y-10)/(minimap.height-17)];
 };
 minimap.tabIndex=0;
 minimap.setAttribute('role','button');
 minimap.setAttribute('aria-label',
  '원본 주잔 미니맵 · 클릭 또는 드래그로 DMP 카메라 탐색, 방향키 이동, Home 현재 체스맨 추적');
 minimap.setAttribute('aria-keyshortcuts','ArrowUp ArrowDown ArrowLeft ArrowRight Home');
 minimap.addEventListener('pointerdown',e=>{
  if(e.pointerType==='mouse'&&e.button!==0)return;
  const point=readMiniPointer(e);if(!point)return;
  e.preventDefault();e.stopPropagation();
  draggingMinimap=e.pointerId;
  try{minimap.setPointerCapture(e.pointerId)}catch{}
  focusMiniPoint(...point);
 });
 minimap.addEventListener('pointermove',e=>{
  if(draggingMinimap!==e.pointerId)return;
  const point=readMiniPointer(e);if(point)focusMiniPoint(...point);
 });
 const releaseMini=e=>{
  if(draggingMinimap===e.pointerId)draggingMinimap=null;
 };
 for(const type of ['pointerup','pointercancel','lostpointercapture'])
  minimap.addEventListener(type,releaseMini);
 minimap.addEventListener('keydown',e=>{
  if(e.target!==minimap||route!=='game')return;
  if(e.key==='Home'||e.key==='0'){
   e.preventDefault();
   mapViewport.autoFollow=true;
   mapViewport.panX=mapViewport.panY=0;
   trackActivePawn();return;
  }
  const delta={ArrowLeft:[-.08,0],ArrowRight:[.08,0],
   ArrowUp:[0,-.08],ArrowDown:[0,.08]}[e.key];
  if(!delta)return;
  e.preventDefault();
  const view=window.__LEAF_CAMERA__?.getState().visible;
  if(view)focusMiniPoint(view.x+view.width/2+delta[0],
   view.y+view.height/2+delta[1]);
 });
 window.__LEAF_MINIMAP_NAV__={
  focus:focusMiniPoint,
  onCameraRender:()=>{if(route==='game'&&match)drawMinimap()},
  getState:()=>({
   source:'IMG/minimap.png',canvas:[minimap.width,minimap.height],
   isVisible:getComputedStyle(minimap).pointerEvents!=='none'&&
    minimap.getBoundingClientRect().width>0,
   follow:mapViewport.autoFollow,
   camera:window.__LEAF_CAMERA__?.getState()||null
  })
 };
 // 1450x1120 actual DMP route may be explored at ANY source zoom. The old
 // zoom-only clamp prevented travel beyond a small rectangle of the board.
 const pointers=new Map();let dragging=null,pinch=null;
 const distance=()=>{
  const [a,b]=[...pointers.values()];
  return a&&b?Math.hypot(a.x-b.x,a.y-b.y):0;
 };
 // Original TIS cells are accessible [role=button] but also the actual
 // pan/zoom surface. Only overlay controls block world camera interactions.
 const blocked=e=>Boolean(e.target.closest(
  '#board-zoom-controls,#board-mini,.board-mini,button,input,textarea,select,#battle-visual,#battle-player-panels,[role="button"]:not(.tile):not(.board-pawn)'));
 const pan=(dx,dy)=>{
  mapViewport.autoFollow=false;
  if(window.__LEAF_CAMERA__?.panBy){
   const view=window.__LEAF_CAMERA__.panBy(dx,dy);
   mapViewport.panX=view.panX;mapViewport.panY=view.panY;
  }else{
   mapViewport.panX+=dx;mapViewport.panY+=dy;applyMapViewport();
  }
 };
 area.tabIndex=0;
 area.setAttribute('aria-label','원본 주잔 지형: 드래그로 탐색, 휠 확대, 방향키 이동, 0키 캐릭터 추적');
 area.addEventListener('pointerdown',e=>{
  if((e.pointerType==='mouse'&&e.button!==0)||blocked(e))return;
  pointers.set(e.pointerId,{x:e.clientX,y:e.clientY});
  if(pointers.size===1){
   dragging={id:e.pointerId,x:e.clientX,y:e.clientY,startX:e.clientX,startY:e.clientY,moved:false};
  }else if(pointers.size===2){
   pinch={distance:distance(),zoom:mapViewport.zoom};dragging=null;
   for(const id of pointers.keys())try{area.setPointerCapture(id)}catch{}
  }
 });
 area.addEventListener('pointermove',e=>{
  if(!pointers.has(e.pointerId))return;
  pointers.set(e.pointerId,{x:e.clientX,y:e.clientY});
  if(pointers.size>=2){
   if(!pinch)pinch={distance:distance(),zoom:mapViewport.zoom};
   if(pinch.distance>8){
    mapViewport.zoom=Math.max(.65,Math.min(2.4,
     Math.round(pinch.zoom*distance()/pinch.distance*100)/100));
    mapViewport.autoFollow=false;applyMapViewport();
   }
   return;
  }
  if(!dragging||dragging.id!==e.pointerId)return;
  if(!dragging.moved&&Math.hypot(e.clientX-dragging.startX,e.clientY-dragging.startY)<5)return;
  if(!dragging.moved){
   dragging.moved=true;try{area.setPointerCapture(e.pointerId)}catch{}
  }
  const dx=e.clientX-dragging.x,dy=e.clientY-dragging.y;
  dragging.x=e.clientX;dragging.y=e.clientY;
  pan(dx,dy);
 });
 function release(e){
  pointers.delete(e.pointerId);
  if(pointers.size<2)pinch=null;
  if(pointers.size===1){
   const [id,p]=[...pointers.entries()][0];
   dragging={id,x:p.x,y:p.y,startX:p.x,startY:p.y,moved:false};
  }else dragging=null;
 }
 for(const kind of ['pointerup','pointercancel','lostpointercapture'])
  area.addEventListener(kind,release);
 area.addEventListener('wheel',e=>{
  if(blocked(e))return;
  e.preventDefault();zoomBoard(e.deltaY<0?.2:-.2);
 },{passive:false});
 area.addEventListener('keydown',e=>{
  if(e.target!==area)return;
  const move={ArrowLeft:[48,0],ArrowRight:[-48,0],
   ArrowUp:[0,48],ArrowDown:[0,-48]}[e.key];
  if(move){e.preventDefault();pan(...move);return}
  if(e.key==='+'||e.key==='='){e.preventDefault();zoomBoard(.25)}
  else if(e.key==='-'){e.preventDefault();zoomBoard(-.25)}
  else if(e.key==='0'){
   e.preventDefault();mapViewport.zoom=defaultDiceCameraZoom();
   mapViewport.panX=mapViewport.panY=0;
   mapViewport.autoFollow=true;applyMapViewport();trackActivePawn();
  }
 });
 applyMapViewport();
}
function withUserTurn(){return playerCanAct()}
function useItem(index,selectedStep=null){
 if(!withUserTurn())return;
 const p=activePlayer(),itemId=p.items[index],item=ITEM_MAP[itemId];
 if(!item||p.usedItem)return;
 if(item.battle){
   modal('전투 전용 아이템',item.name+'은(는) 전투 판정 화면에서 사용할 수 있습니다.',[{label:'확인',primary:true}]);return;
 }
 const isGuest=match.mode==='network'&&window.__LEAF_NET__?.role==='guest'&&!remoteAct;
 if(remoteAct)return applyItem(index,selectedStep);
 const apply=(step)=>{
   if(isGuest){
     window.__LEAF_NET__?.send?.({type:'command',action:'item',index,steps:step});
     return;
   }
   applyItem(index,step);
 };
 if(itemId==='wing'||itemId==='step'){
   const div=document.createElement('div'),label=document.createElement('p'),field=document.createElement('input');
   label.textContent=item.name+' · '+item.hint;
   field.type='number';field.min=itemId==='wing'?'1':'-4';field.max=itemId==='wing'?'12':'4';
   field.value=itemId==='wing'?'6':'4';div.append(label,field);
   return modal('아이템 사용',div,[{
     label:'사용',primary:true,run:()=>{
       const n=Math.max(Number(field.min),Math.min(Number(field.max),Number(field.value)||0));
       if(n!==0)apply(n);
     }
   },{label:'취소'}]);
 }
 modal('아이템 · '+item.name,item.hint+' · 이번 턴에 사용하시겠습니까?',[
   {label:'사용',primary:true,run:()=>apply(null)},{label:'취소'}
 ]);
}
async function applyItem(index,steps=null){
 const p=activePlayer(),itemId=p?.items?.[index],item=ITEM_MAP[itemId];
 if(!p||!item||p.usedItem||item.battle)return;
 if(itemId==='wing'||itemId==='step'){
   const n=Math.max(itemId==='wing'?1:-4,Math.min(itemId==='wing'?12:4,Number(steps)||0));
   if(n===0)return;
   consume(index);advance(p,n);appendMove(p.name+' · '+item.name+' '+n+'칸 이동');
   await resolveTile(p);
   drawGame();persist();return;
 }
 consume(index);
 if(!p.effects)p.effects={};
 switch(itemId){
 case 'shoe':p.effects.shoe=3;break;
 case 'dove':p.effects.dove=5;break;
 case 'valkyrie':p.effects.valkyrie=2;break;
 case 'ring':p.effects.ring=(p.effects.ring||0)+1;break;
 case 'armageddon':
   // Historical PC retrospective: caster 3 turns, every other team 2.
   for(const q of match.players){q.effects??={};q.effects.armageddon=q===p?3:2}
   break;
 case 'charge':p.ability=Math.min(100,p.ability+50);break;
 case 'charge25':p.ability=Math.min(100,p.ability+25);break;
 case 'drain25':case 'drain50':{
   match.players.filter(q=>q!==p).forEach(other=>other.ability=Math.max(0,other.ability-(itemId==='drain25'?25:50)));break;
 }
 case 'oddcurse':case 'evencurse':match.players.filter(q=>q!==p).forEach(q=>q.effects[itemId]=1);break;
 case 'curse':match.tiles[Math.min(match.tiles.length-2,p.position+6)]='curse';break;
 case 'odincurse':match.tiles[Math.min(match.tiles.length-2,p.position+6)]='doa';break;
 case 'kingbomb':match.tiles[Math.min(match.tiles.length-2,p.position+6)]='kingbomb';break;
 case 'keeperA':case 'keeperB':case 'keeperC':
   match.tiles[Math.min(match.tiles.length-2,p.position+6)]=itemId;break;
 }
 appendMove(p.name+' · '+item.name+' 사용');drawGame();persist();
}
function consume(index){const p=activePlayer();p.items.splice(index,1);p.usedItem=true;persist()}
function advance(user,distance){const old=user.position;user.position=Math.min(match.tiles.length-1,Math.max(0,old+distance));if(old!==user.position)user.tileArrivalPosition=-1;user.ability=Math.min(100,user.ability+Math.max(0,user.position-old)*4)}
async function useAbility(){
 if(!withUserTurn())return;
 
 const p=activePlayer(),stats=teamStats(p.team);
 if(p.ability<100)return;
 const code=stats.abilityId||0;
 const selection=remoteAct?0:await ask('어빌리티 발동',stats.name+' · '+stats.ability+' / 충전 100%',['발동','취소']);
 if(selection!==0||!withUserTurn())return;
 if(match.mode==='network'&&window.__LEAF_NET__?.role==='guest'&&!remoteAct){
   window.__LEAF_NET__?.send?.({type:'command',action:'ability'});return;
 }
 p.ability=0;
 switch(code){
 case 30:advance(p,1+rand(15));p.effects.scar=(p.effects.scar||0)+1;break;
 case 31:p.effects.teamInt=2;break;
 case 33:case 35:advance(p,1+rand(4));break;
 case 34:p.effects.destroy=2;break;
 case 43:p.effects.block=2;break;
 case 56:p.effects.ultimate=1;break;
 case 37:case 24:advance(p,3);break;
 case 23:case 25:p.effects.block=1;break;
 case 19:case 20:case 21:case 38:case 39:p.effects.valkyrie=2;break;
 case 26:case 27:p.effects.ring=2;break;
 default:p.ability=50;appendMove('이 능력은 아직 세부 효과 확인 중입니다. 절반의 게이지를 반환했습니다.');drawGame();return;
 }
 // Verified six native 2002 winAbility.spr frames, shown only on a real
 // authorized cast. Layout duration is inferred; game logic is not.
 window.__LEAF_ORIGINAL_ABILITY__?.show(p.name,stats.ability);
 appendMove(p.name+' · '+stats.name+' 『'+stats.ability+'』 발동');
 if([30,33,35,37,24].includes(code)){p.ability=0;await resolveTile(p)}
 drawGame();persist();
}
function showBattleScene(attacker,defender,attack,defense,attackerPoints,defenderPoints){
 const area=$('board-area');if(!area)return null;
 document.querySelector('#battle-visual')?.remove();
 const stage=document.createElement('div');stage.id='battle-visual';stage.setAttribute('role','status');
 const head=document.createElement('div');head.className='battle-visual-head';head.textContent='BATTLE';
 const left=document.createElement('div'),right=document.createElement('div');
 left.className='battle-visual-side attacker';right.className='battle-visual-side defender';
 function assemble(panel,player,result,values){
   const actor=document.createElement('div');
   actor.className='battle-visual-actor board-pawn leaf-battle-chessman';
   actor.dataset.duelSide=panel.classList.contains('attacker')?'attacker':'defender';
   // This is the exact match participant, not an unrelated stand-in.
   // Keep this ID on the duel actor so gameplay pose events reach both
   // independent OBS renderers; source-absent keeper remains unassigned.
   if(player?.id!==undefined&&player?.id!==null)
     actor.dataset.id=String(player.id);
   actor.setAttribute('role','img');
   actor.setAttribute('aria-label',player.name+' · 전투 체스맨');
   if(player.team?.length){
     // The actual player's Genesis chessman is also the duel actor.
     // The original full-body model is not in the recovered archive;
     // share the existing inferred rig/poses, not unrelated 4LEAF avatars.
     window.__LEAF_GENESIS_ACTORS__?.mount(actor,player,imageFor(player.team[0]));
     // R14-B: with the original battle roll the attacker waits (idle) for
     // the dice to land; the lunge starts after the totals are shown.
     window.__LEAF_GENESIS_ACTORS__?.pose(actor,
       panel.classList.contains('attacker')&&!window.__LEAF_BATTLE_DICE_ROLL__?'attack':'idle',850);
   }else{
     // Keeper mesh is not recovered. Do not impersonate it with savaNN.
     const placeholder=document.createElement('span');
     placeholder.className='leaf-unrecovered-keeper';
     placeholder.textContent='KEEPER';
     actor.append(placeholder);
     actor.dataset.actorOriginalModelRecovered='false';
   }
   const title=document.createElement('strong');title.textContent=player.name;
   const score=document.createElement('div');score.className='battle-visual-total';score.textContent=String(result).padStart(2,'0');
   // Genuine Dice/OBS.pak 1167.obs: frames 0..9 are the large red-
   // outlined score digits 0..9 (all visually inspected upright from
   // the SHA1-verified original source). Frames 10..19 are the small
   // variants; 20..24 are operator/result art, NOT score digits.
   // Keep the accessible text and source-image load-failure fallback.
   // This verifies the source 2D glyph identity, NOT the original EXE
   // score composition logic or historical rendering timing.
   const numerals=window.ORIGINAL_LEAF_UI_FRAMES?.['1167']?.frames||
    window.ORIGINAL_LEAF_OBS_FRAMES?.['0167']?.frames||[];
   const digits=score.textContent.split('').map(d=>numerals.find(f=>f.index===Number(d)));
   if(digits.length&&digits.every(Boolean)){
    const text=document.createElement('span');text.className='battle-total-text';
    text.textContent=score.textContent;score.textContent='';score.append(text);
    for(const f of digits){
     const img=document.createElement('img');img.className='battle-total-digit';
     img.alt='';img.draggable=false;img.setAttribute('aria-hidden','true');
     img.src=f.url;img.width=f.width;img.height=f.height;
     img.addEventListener('error',()=>score.classList.remove('battle-total-original'));
     score.append(img);
    }
    score.classList.add('battle-total-original');
    score.dataset.numeralSource='original-OBS-1167.obs/digits-0-9-visual-reviewed';
   }else{
    score.dataset.numeralSource=numerals.length?'web-text/source-score-frame-unavailable':'web-text';
   }
   const dice=document.createElement('div');dice.className='battle-visual-dice';
   // Archived board.jpg and battle.jpg display real six-sided dice with
   // visible pip topology, not operating-system Unicode dice characters.
   // These are independent live faces whose pips come ONLY from the actual
   // rolled combat arrays; there are no pasted screenshots or fake results.
   const pipCells={1:[5],2:[1,9],3:[1,5,9],
    4:[1,3,7,9],5:[1,3,5,7,9],6:[1,3,4,6,7,9]};
   values.forEach(eye=>{
    const value=Math.min(6,Math.max(1,Number(eye)||1));
    const die=document.createElement('span');die.className='battle-visual-die';
    die.dataset.eye=String(value);
    die.dataset.source='archived-battle-photo-inferred-3d-pips';
    die.setAttribute('role','img');
    die.setAttribute('aria-label','주사위 '+value+'눈');
    die.title='실제 굴림 '+value;
    for(const cell of pipCells[value]){
     const dot=document.createElement('i');
     dot.className='battle-die-pip';
     dot.dataset.cell=String(cell);
     dot.setAttribute('aria-hidden','true');
     dot.style.gridColumn=String((cell-1)%3+1);
     dot.style.gridRow=String(Math.floor((cell-1)/3)+1);
     die.append(dot);
    }
    // Original result face: Dice/OBS.pak 1171.obs frame (pips-1), the same
    // art as battle.jpg. Face<->value VERIFIED by pip count. The CSS pips
    // above remain only as a fallback if the PNG fails to load.
    const face=window.__LEAF_DICE_FALL__?.originalD6?.()?.faces?.[value-1];
    if(face){
     const art=document.createElement('img');
     art.className='battle-die-original';art.alt='';art.draggable=false;
     art.setAttribute('aria-hidden','true');
     art.src=face.url;art.width=face.width;art.height=face.height;
     art.addEventListener('error',()=>{
      die.classList.remove('battle-die-has-original');
      die.dataset.source='archived-battle-photo-inferred-3d-pips';
     });
     die.classList.add('battle-die-has-original');
     die.dataset.source='original-OBS-1171-face/VERIFIED-by-pip-count';
     die.dataset.originalFrame=String(face.index);
     die.append(art);
    }
    dice.append(die);
   });
   const pedestal=document.createElement('div');pedestal.className='battle-visual-pedestal';
   // Keep fallback geometry available only if the verified archived
   // winBattle.spr PNG fails to load; the native image supersedes it
   // automatically when 355x113 source pixels are ready.
   pedestal.dataset.geometrySource='fallback-only-source-if-missing';
   for(let legIndex=0;legIndex<4;legIndex++){
     const support=document.createElement('span');
     support.className='leaf-battle-platform-leg leaf-battle-platform-leg-'+legIndex;
     support.setAttribute('aria-hidden','true');
     pedestal.append(support);
   }
   const crossbar=document.createElement('span');
   crossbar.className='leaf-battle-platform-crossbar';
   crossbar.setAttribute('aria-hidden','true');
   pedestal.append(crossbar);
   panel.append(title,score,actor,pedestal,dice);
 }
 assemble(left,attacker,attackerPoints,attack.values);assemble(right,defender,defenderPoints,defense.values);
 const vs=document.createElement('div');vs.className='battle-visual-vs';vs.textContent='VS';
 // VERIFIED ARCHIVE SOURCE: Dice/IMG.pak winBattle.spr frame 1 is
 // the *actual* original 355x113 metal dual podium + red VS graphic,
 // not an invented CSS 4-legged platform or a pasted game screenshot.
 // The independently rendered participant sprites, names, live pip
 // results, combat state and game engine remain interactive entities.
 const nativePodiums=document.createElement('img');
 nativePodiums.className='leaf-native-winbattle-podiums';
 nativePodiums.src='./original/SourceSPRExtra/winBattle-01.png';
 nativePodiums.alt='';
 nativePodiums.draggable=false;
 nativePodiums.dataset.originalSourceMember='Dice/IMG.pak:winBattle.spr';
 nativePodiums.dataset.originalFrame='1';
 const nativeHeading=document.createElement('img');
 nativeHeading.className='leaf-native-winbattle-heading';
 nativeHeading.src='./original/SourceSPRExtra/winBattle-00.png';
 nativeHeading.alt='';nativeHeading.draggable=false;
 nativeHeading.dataset.originalSourceMember='Dice/IMG.pak:winBattle.spr';
 nativeHeading.dataset.originalFrame='0';
 stage.dataset.nativeBattlePodium='loading';
 // Recovered winBattle-01.png (355x113) has two upper deck centers
 // near native source pixels [77,34] and [278,34]. The WEB scene must
 // fit each fighter to this LIVE image, not unrelated CSS pixel guesses.
 // 3D MVE camera/podium mesh and shadow lighting remain UNVERIFIED.
 const updateNativeBattleAnchors=()=>{
  if(!stage.isConnected||stage.dataset.nativeBattlePodium!=='ready')return;
  const sprite=nativePodiums.getBoundingClientRect();
  const canvas=stage.getBoundingClientRect();
  if(!(sprite.width>0&&sprite.height>0&&canvas.width>0))return;
  // The 355x113 *image element* may be taller than its actual object-fit
  // bitmap when compressed inside a narrow phone or landscape viewport.
  // object-position:center bottom letterboxes at the TOP. Anchor native
  // fighters to DRAWN source pixels, not the containing IMG's white space.
  const nativeRatio=355/113;
  const imageWidth=Math.min(sprite.width,sprite.height*nativeRatio);
  const imageHeight=imageWidth/nativeRatio;
  const imageLeft=sprite.left+(sprite.width-imageWidth)/2;
  const imageTop=sprite.bottom-imageHeight;
  const left=imageLeft-canvas.left+77*imageWidth/355;
  const right=imageLeft-canvas.left+278*imageWidth/355;
  const sourceDeckY=imageTop+34*imageHeight/113;
  stage.dataset.nativePodiumBitmapFit='object-fit-contain/center-bottom/source-355x113';
  const obsPivot=6; // WEB-inferred OBS foot adjustment; not 2002 MVE plane
  // Both native SPR frames share a signed source pivot: heading
  // (-112,-205), podium (-180,-4). Preserve that 68,-201 offset
  // at the actual object-fit scale instead of a viewport percentage.
  // getBoundingClientRect() is in screen px; the custom properties below
  // are CSS px inside the stage. On a landscape phone the whole frame is
  // drawn at ~0.64, so convert back (k is 1 on desktop).
  const k=canvas.width/(stage.offsetWidth||canvas.width)||1;
  const sourceScale=imageWidth/355;
  stage.style.setProperty('--leaf-native-battle-heading-left',
   ((imageLeft-canvas.left+68*sourceScale)/k)+'px');
  stage.style.setProperty('--leaf-native-battle-heading-top',
   Math.max(0,(imageTop-canvas.top-201*sourceScale)/k)+'px');
  stage.style.setProperty('--leaf-native-battle-heading-width',(222*sourceScale/k)+'px');
  stage.style.setProperty('--leaf-native-battle-heading-height',(42*sourceScale/k)+'px');
  // Scale of the drawn 355x113 source podium; battle.jpg anchor offsets in
  // dice-native-battle-podium.css are source pixels multiplied by this.
  stage.style.setProperty('--leaf-native-podium-scale',String(sourceScale/k));
  stage.style.setProperty('--leaf-native-podium-left-x',(left/k)+'px');
  stage.style.setProperty('--leaf-native-podium-right-x',(right/k)+'px');
  stage.style.setProperty('--leaf-native-podium-actor-bottom',
   ((canvas.bottom-sourceDeckY-obsPivot*k)/k)+'px');
  stage.dataset.nativePodiumActorAnchors='source-winBattle-2d-deck/WEB-depth-inferred';
 };
 nativePodiums.addEventListener('load',()=>{
  if(!stage.isConnected)return;
  stage.dataset.nativeBattlePodium=nativePodiums.naturalWidth===355&&
   nativePodiums.naturalHeight===113?'ready':'fallback';
  updateNativeBattleAnchors();
 });
 nativePodiums.addEventListener('error',()=>{
  if(stage.isConnected)stage.dataset.nativeBattlePodium='fallback';
 });
 nativeHeading.addEventListener('load',()=>{
  if(stage.isConnected&&nativeHeading.naturalWidth===222&&
    nativeHeading.naturalHeight===42)
    stage.dataset.nativeBattleHeading='ready';
 });
 nativeHeading.addEventListener('error',()=>{
  if(stage.isConnected)stage.dataset.nativeBattleHeading='fallback';
 });
 stage.append(nativePodiums,nativeHeading,head,left,vs,right);
 area.append(stage);
 if(typeof ResizeObserver==='function'){
  // Recompute at every native image/viewport resize; release after duel.
  const observer=new ResizeObserver(()=>{
   if(!stage.isConnected){observer.disconnect();return}
   updateNativeBattleAnchors();
  });
  observer.observe(stage);observer.observe(nativePodiums);
 }
 // The dice totals (not actor-side position) determine victory AFTER lunge.
 // Historical hurt/victory poses are not recovered; labels stay UNVERIFIED.
 const podiumOutcome=attackerPoints===defenderPoints?null
  :attackerPoints>defenderPoints?'attacker':'defender';
 stage.dataset.duelOutcome=podiumOutcome?podiumOutcome+'-wins':'none';
 const outcome=lungeMs=>{
  if(!stage.isConnected||!podiumOutcome)return;
  for(const actor of stage.querySelectorAll('.leaf-battle-chessman')){
   const side=actor.dataset.duelSide;
   actor.dataset.duelResult=side===podiumOutcome?'win':'lose';
   if(actor.dataset.chessmanId)window.__LEAF_GENESIS_ACTORS__?.pose(actor,
    side===podiumOutcome?'victory':'hurt',side===podiumOutcome?1050:650);
  }
  stage.dataset.battlePhase='outcome';
 };
 // R14-B order (INFERRED): original D6 roll -> totals -> attacker slot-12
 // lunge -> outcome. Round 11 rule kept: the outcome waits for the
 // attacker's full original lunge (exact tick span, WEB tick ms).
 // Decode R15 original CHR effect sprites while D6 is still rolling.
 // No gameplay result, source tick or damage changes.
 const nativeAttacker=stage.querySelector('.leaf-battle-chessman[data-duel-side="attacker"]');
 if(nativeAttacker?.dataset.chessmanId)
  window.__LEAF_NATIVE_DUEL_FX__?.warm(nativeAttacker.dataset.chessmanId).catch(()=>{});
 const rolled=Promise.resolve(window.__LEAF_BATTLE_DICE_ROLL__?.play(stage)).catch(()=>{});
 stage.battleDiceRolled=rolled;
 rolled.then(()=>{
  if(!stage.isConnected)return;
  const lunger=stage.querySelector('.leaf-battle-chessman[data-duel-side="attacker"]');
  if(window.__LEAF_BATTLE_DICE_ROLL__&&lunger?.dataset.chessmanId)
   window.__LEAF_GENESIS_ACTORS__?.pose(lunger,'attack',850);
  stage.dataset.battlePhase='attack';
  const lungeMs=Number(lunger?.dataset.sourceNativeDurationMs)||0;
  // WebKit may paint attack slot-12 after the JS timer starts; the
  // source 1080ms action had 1029ms visible in an actual iPhone landscape
  // CI run. Add an inferred 100ms WEB paint margin, never skip OBS keys.
  const visibleLungeMs=Math.max(900,lungeMs)+100;
  stage.dataset.duelOutcomeDelayMs=String(visibleLungeMs);
  setTimeout(()=>outcome(lungeMs),visibleLungeMs);
 });
 return stage;
}
function combat(attacker,defender,keeper=false){
 return new Promise(resolve=>{
 const aStat=teamStats(attacker.team),bStat=keeper?{def:defender.def||2,int:0}:{...teamStats(defender.team)};
 const reducedA=attacker.effects?.armageddon>0,reducedB=defender.effects?.armageddon>0;
 // Fourth card is reserve, not a deployed fourth combatant.
 const fieldSize=q=>(q.team||[]).slice(0,3).filter(Boolean).length;
 const fieldA=fieldSize(attacker),fieldB=fieldSize(defender);
 const isSoloA=fieldA===1,isDuoB=fieldB===2;
 const aCount=Math.max(1,(reducedA?Math.max(1,Math.floor(aStat.atk/2)):aStat.atk)+(isSoloA&&attacker.effects?.ring>0?1:0));
 const bCount=Math.max(1,(reducedB?Math.max(1,Math.floor(bStat.def/2)):bStat.def)+(isDuoB&&defender.effects?.ring>0?1:0));
 let attack,defense,aValue,bValue,rerolls=0;
 // Source: actual final-service 2004 screenshot and commentary archived by
 // 4LEAF Memorial (https://4leafmemorial.tistory.com/1577 ,
 // "주사위의 잔영 - 철가면 vs 데미안 이벤트", 2013-03-15).
 // Ironmask Destroy and Damian Block each force EXACTLY 24. The native
 // game cancels both abilities when they clash; the old reconstruction
 // blindly rolled the same unavoidable 24:24 draw one hundred times.
 let neutralizedFixed=false;
 for(let attempt=0;attempt<100;attempt++){
   attack=diceN(aCount,6);defense=diceN(bCount,6);
   aValue=attack.total+(aStat.int||0)+(fieldA>=3?(attacker.effects?.ring||0):0)+(attacker.effects?.teamInt>0?3:0)+elementalModifier(attacker.team,'attack')+elementalModifier(attacker.team,'support');
   bValue=defense.total+(bStat.int||0)+(fieldB>=3?(defender.effects?.ring||0):0)+(defender.effects?.teamInt>0?3:0)+(keeper?0:elementalModifier(defender.team,'defense')+elementalModifier(defender.team,'support'));
   if(attacker.effects?.scar>0)aValue=Math.max(1,aValue-attacker.effects.scar);
   if(defender.effects?.scar>0)bValue=Math.max(1,bValue-defender.effects.scar);
   if(attacker.effects?.ultimate>0)aValue=30;
   if(defender.effects?.ultimate>0)bValue=18;
   if(attacker.effects?.destroy>0)aValue=24;
   if(defender.effects?.block>0)bValue=24;
   // Do NOT keep re-rolling two deterministically fixed faces. Only the
   // demonstrated Destroy-vs-Block pair triggers historic cancellation.
   if(!keeper&&aValue===24&&bValue===24&&
      attacker.effects?.destroy>0&&defender.effects?.block>0){
     attacker.effects.destroy=0;defender.effects.block=0;
     neutralizedFixed=true;
     rerolls++;
     continue;
   }
   if(aValue!==bValue)break;rerolls++;
 }
 const div=document.createElement('div');
 div.innerHTML='<p>'+attacker.name+'의 공격! '+defender.name+'이(가) 방어합니다.'+
 (neutralizedFixed?' · DESTROY/BLOCK 24:24 상쇄! 양측 강제 능력 무효화':'')+
 (rerolls?' · 무승부 '+rerolls+'회 재굴림':'')+'</p><div class="battle-dice"><div>ATTACK<div class="nums">'+attack.values.join('·')+'</div><b>'+aValue+'</b><small>지력 +'+aStat.int+'</small></div><div>DEFENSE<div class="nums">'+defense.values.join('·')+'</div><b>'+bValue+'</b><small>지력 +'+bStat.int+'</small></div></div>';
 const battleStage=showBattleScene(attacker,defender,attack,defense,aValue,bValue);
 // The native 2004 battle stage must remain unobstructed. Keep the
 // SINGLE authoritative modal-buttons element and the original callbacks,
 // but display it in an independent tray at the bottom of the real game
 // canvas rather than overlaying the genuine winBattle.spr podium and VS.
 const battleActions=document.createElement('div');
 battleActions.className='leaf-native-battle-actions';
 battleActions.setAttribute('role','group');
 battleActions.setAttribute('aria-label','실제 전투 결과 및 전투 카드');
 const modalButtons=$('modal-buttons');
 const modalButtonsParent=modalButtons.parentElement;
 const finish=result=>{
   remoteBattle=null;
   if(modalButtons.parentElement===battleActions)modalButtonsParent.append(modalButtons);
   battleActions.remove();
   battleStage?.remove();
   $('modal').classList.remove('battle-present');
   resolve({...result,neutralizedFixed});
 };
 const player=activePlayer();
 const selfInvolved=!keeper&&player&&!player.bot&&(attacker.id===player.id||defender.id===player.id);
 let results={attacker:aValue,defender:bValue,changed:false,negated:false};
 const options=[{label:'결과 확인',primary:true,run:()=>finish(results)}];
 if(selfInvolved&&player.items.includes('change')&&!player.usedItem){
   options.unshift({label:'체인지 카드',run:()=>{player.items.splice(player.items.indexOf('change'),1);player.usedItem=true;finish({attacker:bValue,defender:aValue,changed:true})}});
 }
 if(selfInvolved&&player.items.includes('bomb')&&!player.usedItem){options.unshift({label:'자폭',run:()=>{player.items.splice(player.items.indexOf('bomb'),1);player.usedItem=true;attacker.position=0;if(Number.isInteger(defender.position))defender.position=0;finish({...results,negated:true,mutualReset:true})}})}
 // The historical flipper cancels a loss, never a win.
 if(selfInvolved&&player.items.includes('flipper')&&!player.usedItem&&
    (attacker.id===player.id?aValue<bValue:bValue<aValue)){
   options.unshift({label:'오리발 카드',run:()=>{player.items.splice(player.items.indexOf('flipper'),1);player.usedItem=true;finish({...results,negated:true})}});
 }

 if(selfInvolved&&!player.usedItem){
   // Original single-use battle cards are applied to the current dice roll.
   const yourAttack=attacker.id===player.id,enemyDice=yourAttack?defense:attack;
   const raw=yourAttack?aValue:bValue,opponent=yourAttack?bValue:aValue;
   function pickCard(id,modify){
     if(!player.items.includes(id))return;
     options.unshift({label:ITEM_MAP[id].name,run:()=>{
       player.items.splice(player.items.indexOf(id),1);player.usedItem=true;
       const out=modify();
       finish(out);
     }});
   }
   pickCard('valkyrie',()=>{
     const n=Math.floor(enemyDice.values.length/2);
     const extra=diceN(n,6);
     if(yourAttack)return {...results,attacker:aValue+extra.total};
     return {...results,defender:bValue+extra.total};
   });
   pickCard('oddcurse',()=>{
     const deduction=opponent%2===1?enemyDice.values[enemyDice.values.length-1]:0;
     return yourAttack?{...results,defender:bValue-deduction}:{...results,attacker:aValue-deduction};
   });
   pickCard('evencurse',()=>{
     const deduction=opponent%2===0?enemyDice.values[enemyDice.values.length-1]:0;
     return yourAttack?{...results,defender:bValue-deduction}:{...results,attacker:aValue-deduction};
   });
 }
 modal('⚔ BATTLE · 전투',div,options);
 $('modal').classList.add('battle-present');
 battleActions.append(modalButtons);
 $('board-area').append(battleActions);
 sfx(235,.21);
 if(match?.mode==='network'&&window.__LEAF_NET__?.connected&&player?.id===1&&!player.bot){
   const bid=++remoteBattleSequence;
   remoteBattle={bid,options:options.map(x=>x.label)};
   $('modal-title').textContent='상대 플레이어가 전투 카드를 선택하고 있습니다…';
   window.__LEAF_NET__.send({type:'battle-request',bid,attacker:attacker.name,defender:defender.name,
      attack:aValue,defense:bValue,diceAttack:attack.values,diceDefense:defense.values,
      options:remoteBattle.options});
 }
 if(!selfInvolved||(keeper&&attacker.bot)){
   // R14-B: the automatic confirmation counts from the dice landing, not
   // from the podium appearing, so a bot battle still shows the roll.
   // It also waits for the attacker's full lunge plus a short look at the
   // outcome pose (650ms, WEB) instead of cutting the lunge at 700ms.
   Promise.resolve(battleStage?.battleDiceRolled).then(()=>setTimeout(()=>{const button=query('#modal-buttons button').find(b=>b.textContent==='결과 확인');if(!$('modal').classList.contains('hidden')&&button)button.click()},
    battleStage?.dataset.duelOutcomeDelayMs?Number(battleStage.dataset.duelOutcomeDelayMs)+650:Math.max(350,keeper?600:700)));
 }
 });
}

async function resolveBattle(attacker,defender,keeper){
 window.__LEAF_GENESIS_ACTORS__?.poseByPlayer(attacker.id,'attack',800);
 // Do not play a source OBS 'hurt' pose before actual dice resolution.
 // A blocked/equal attack or a defending winner has NOT been hit yet;
 // only the combat result below may choose the real losing participant.
 const result=await combat(attacker,defender,keeper);
 if(result.neutralizedFixed)appendMove('철가면 DESTROY 24 ↔ 데미안 BLOCK 24 · 능력 충돌 무효화 후 정상 주사위 재굴림');
 if(result.negated){appendMove(result.mutualReset?'자폭: 양측 START 복귀':'오리발 효과: 전투 무효화');drawGame();persist();return}
 const av=result.attacker,bv=result.defender;
 if(av===bv){appendMove('전투 판정이 무효입니다.');return}
 const winner=av>bv?attacker:defender;
 const loser=av>bv?defender:attacker,diff=Math.abs(av-bv);
 if(loser&&Number.isInteger(loser.position)){loser.position=diff>=7?0:Math.max(0,loser.position-diff)}
 appendMove(attacker.name+' '+av+' : '+bv+' '+defender.name+' · '+winner.name+' 승리! '+(keeper?'키퍼 전투':loser.name+' '+(diff>=7?'START 복귀':diff+'칸 후퇴')));
 chat('BATTLE',attacker.name+' '+av+' : '+bv+' '+defender.name,'system');
 drawGame();
 // Match outcome—not the preview attacker/defender role—drives the final
 // original OBS source actor state. The native pixels are authentic, but
 // the old EXE action-to-frame/FPS mapping remains WEB-PROVISIONAL.
 // Keep unrecovered keeper bodies as honest placeholders, never animate a
 // fabricated 2002 model. Actor timers return to idle independently.
 if(winner?.team?.length)
   window.__LEAF_GENESIS_ACTORS__?.poseByPlayer(winner.id,'victory',1050);
 if(loser?.team?.length)
   window.__LEAF_GENESIS_ACTORS__?.poseByPlayer(loser.id,'hurt',650);
}
function randomReleasedTileReward(){const pool=ITEMS.filter(item=>!item.disabled);return pool[rand(pool.length)].id}
function grantItem(user){if(user.items.length<5){const itemId=randomReleasedTileReward();user.items.push(itemId);appendMove(user.name+'이(가) 보물상자에서 '+ITEM_MAP[itemId].name+' 획득!')}else appendMove(user.name+'은 아이템이 가득 찼습니다.')}
// Source rule: the first team on an arena is its incumbent. Record actual
// arrivals, not player-array order; old saves without arrivals use stable order.
function recordTileArrival(p){
 if(p.tileArrivalPosition!==p.position){
  match.tileArrivalSequence=Math.max(0,Number(match.tileArrivalSequence)||0,...match.players.map(q=>Number(q.tileArrivalOrder)||0))+1;
  p.tileArrivalPosition=p.position;p.tileArrivalOrder=match.tileArrivalSequence;
 }
}
function arenaIncumbent(p,pos){return match.players.filter(q=>q!==p&&q.position===pos).sort((a,b)=>(a.tileArrivalPosition===pos?Number(a.tileArrivalOrder)||0:0)-(b.tileArrivalPosition===pos?Number(b.tileArrivalOrder)||0:0))[0]}
async function resolveTile(p,depth=0,arrivalFromWarp=false){
 if(!match||match.finished||depth>5)return;
 const pos=p.position,type=match.tiles[pos];
 recordTileArrival(p);
 if(type==='goal'||pos>=match.tiles.length-1){finishGame(p);return}
 let landed=false;
 if(type==='boost'||type==='boost4'){
   const n=type==='boost4'?4:3;const origin=p.position;
   p.position=Math.min(match.tiles.length-1,origin+n);
   p.ability=Math.min(100,p.ability+(p.position-origin)*3);appendMove(p.name+' +'+n+' 전진!');landed=true;
 }else if(type==='warp'&&!arrivalFromWarp){
   const row=SOURCE_ROUTES[SOURCE_IDS[match.map]]?.[pos];
   const group=originalTileAt(match.map,pos)?.warpGroup;
   let target=(row?.[3]===10&&Number.isInteger(row[5]))?row[5]:-1;
   // Encoded self-targets are real no-ops, never random teleports.
   if(target<0||target>=match.tiles.length){
     const candidate=match.tiles.map((type,i)=>({type,i})).filter(o=>o.type==='warp'&&o.i!==pos&&(!group||originalTileAt(match.map,o.i)?.warpGroup===group)).map(o=>o.i);
     target=candidate.length?candidate[rand(candidate.length)]:pos;
   }
   if(target!==pos){
     p.position=target;appendMove(p.name+' 워프: '+(pos+1)+' → '+(target+1)+' 칸');
     // Reciprocal warp endpoints are arrivals, not another trigger. For
     // one-way links the actual destination's non-warp effect still runs.
     await resolveTile(p,depth+1,true);return;
   }
 }else if(type==='chest'){grantItem(p)}
 else if(type==='blessing'){while(p.items.length<5)p.items.push(randomReleasedTileReward());appendMove(p.name+' 신의 축복: 아이템 가득 충전')}
 else if(type==='curse'){p.items=[];appendMove(p.name+' 신의 저주: 모든 아이템 소실')}
 else if(type==='prison'){p.jail=3;appendMove(p.name+' 감옥 3턴! 더블 주사위로 탈출할 수 있습니다.');window.__LEAF_NATIVE_EVENTS__?.show('jail',p.name)}
 else if(type==='kingbomb'){p.position=0;appendMove(p.name+' 왕폭탄 폭발! START 복귀');match.tiles[pos]='normal'}
 else if(type==='keeperA'||type==='keeperB'||type==='keeperC'){
   // Historical item pool differs from the generic monster tier roster.
   // Secondary period rule: A=Kruger/Majanggi, B=3 dice, C=2 dice.
   // Exact server selection weights are unknown; no invented native model.
   const pool={keeperA:[['크루거',4],['마장기',6]],keeperB:[['고렘',3],['아지다하카',3]],keeperC:[['가이아버그',2],['좀비',2],['해골',2]]}[type];
   const [name,def]=pool[rand(pool.length)];
   await resolveBattle(p,{id:-1,name,def},true);match.tiles[pos]='normal';persist();
 }
 else if(type==='ability'){p.ability=Math.min(100,p.ability+25);appendMove(p.name+' 어빌리티 게이지 +25%');if(p.ability===100)window.__LEAF_NATIVE_EVENTS__?.show('ability',p.name)}
 else if(type==='ability100'){
   const ts=teamStats(p.team),field=(p.team||[]).slice(0,3).filter(Boolean).length,count=Math.max(1,Math.min(4,field>=3?ts.int:(field===2?ts.def:ts.atk)));
   // The original target count is documented; exact historical RNG is not.
   // Uniform sampling without replacement avoids biased random sort while
   // retaining unique preselected eyes and ignoring Wisdom Ring bonuses.
   const eyes=[1,2,3,4,5,6],targets=[];
   for(let i=0;i<count;i++)targets.push(eyes.splice(rand(eyes.length),1)[0]);
   const eye=d(6);
   if(targets.includes(eye)){p.ability=100;appendMove(p.name+' 소울풀 판정 '+eye+' / 목표 '+targets.join(',')+' · 어빌리티 100%!');window.__LEAF_NATIVE_EVENTS__?.show('ability',p.name)}
   else appendMove(p.name+' 소울풀 판정 '+eye+' / 목표 '+targets.join(',')+' · 실패');
 }
 else if(type==='attribute'){match.attribute=originalTileAt(match.map,pos)?.attribute||['WANDS','SWORDS','CUPS','DISKS'][rand(4)];appendMove('맵 속성이 '+match.attribute+'(으)로 변경!')}
 else if(type==='clover'){p.effects.clover=1;p.effects.spade=0;appendMove(p.name+' 클로버: 다음 주사위는 높은 눈')}
 else if(type==='spade'){p.effects.spade=1;p.effects.clover=0;appendMove(p.name+' 스페이드: 다음 주사위는 낮은 눈')}
 else if(type==='doa'){
   const first=d(6),second=d(first),diff=first-second;
   if(diff>=3)p.position=0;else p.position=Math.max(0,p.position-diff*3);
   appendMove(p.name+' DEAD OR ALIVE: '+first+' / '+second+' → '+(diff>=3?'START':diff*3+'칸 후퇴'));
   // Source-authentic winDoa.spr graphic, independent of rolled eyes.
   window.__LEAF_NATIVE_EVENTS__?.show('doa',p.name);
 }else if(type==='keeper'||type==='arena'){
   if(type==='arena'){
     const incumbent=arenaIncumbent(p,pos);
     if(incumbent&&!MAPS[match.map].non&&p.effects.dove<=0&&incumbent.effects.dove<=0)await resolveBattle(p,incumbent,false);
   }else{
     const monsters=[['말벌',1],['박쥐',1],['슬라임',1],['가이아버그',2],['해골',2],['좀비',2],['고렘',3],['아지다하카',3],['카르마타',4],['크루거',4],['마장기',6]];
     const mob=monsters[rand(monsters.length)];
     await resolveBattle(p,{id:-1,name:mob[0],def:mob[1]},true);
   }
 }else if(type==='random'||type==='joker'){
   const choices=['chest','ability','boost','clover','prison','blessing','curse'];
   const next=choices[rand(choices.length)];
   if(type==='random')match.tiles[pos]=next;
   appendMove(p.name+' '+(type==='random'?'물음표(고정)':'조커')+' → '+next);
   match.tiles[pos]=next;
   try{await resolveTile(p,depth+1)}finally{if(type==='joker')match.tiles[pos]='joker';}
   return;
 }
 if(match.tiles[p.position]==='goal'||p.position>=match.tiles.length-1){finishGame(p);return}
 if(landed){await resolveTile(p,depth+1);return}
 if(!match.finished&&!MAPS[match.map].non&&type!=='arena'){
   const opponent=match.players.find(other=>other!==p&&other.position===p.position&&other.effects.dove<=0&&p.effects.dove<=0);
   if(opponent)await resolveBattle(p,opponent,false);
 }
}
function calculateMatchReward(winner,m=match,now=Date.now()){
 const participants=Math.max(2,Math.min(8,m?.players?.length||2));
 const duration=Math.max(0,now-(Number.isFinite(m?.startedAt)?m.startedAt:now));
 const required=participants*90000;
 const historicalBase=m?.map==='4LEAF'?49:['워프게이트','워프 게이트'].includes(m?.map)?29:null;
 const estimated=historicalBase===null;
 const fullReward=(historicalBase??29)+Math.max(0,participants-2)*10;
 const percent=winner?.id===0?1:Math.min(1,Math.max(0,(m?.players?.[0]?.position||0)/Math.max(1,(m?.tiles?.length||1)-1)));
 const eligible=duration>=required;
 return {gp:eligible?Math.floor(fullReward*percent):0,eligible,seconds:Math.floor(duration/1000),minimumSeconds:participants*90,fullReward,estimated};
}
function formatGameDuration(seconds){return String(Math.floor(seconds/60)).padStart(2,'0')+':'+String(seconds%60).padStart(2,'0')}
/* Actual source IMG.pak winResult.spr gives the native 452x88
 * RESULT / PLAYER / CL / COMPLETE / GP / WIN RATE headings.
 * Rows remain live match entities, NOT a pasted screenshot. Historical
 * CL and lifetime win-rate protocols are NOT decoded: show a dash rather
 * than fabricating historical values. Player progress and awarded GP
 * come exclusively from the real current match state.
 */
function nativeMatchResult(winner,rewardInfo,reward){
 const panel=document.createElement('section');
 panel.id='leaf-original-match-result';
 panel.className='leaf-original-match-result';
 panel.dataset.originalMember='Dice/IMG.pak:winResult.spr';
 panel.dataset.originalFrame='0';
 panel.dataset.sourceLayout='source-header/WEB-inferred-data-rows';
 panel.dataset.nativeResult='loading';
 const header=document.createElement('img');
 header.className='leaf-original-result-heading';
 header.src='./original/SourceSPRExtra/winResult-00.png';
 header.alt='';header.draggable=false;
 header.addEventListener('load',()=>{
  if(!panel.isConnected)return;
  panel.dataset.nativeResult=header.naturalWidth===452&&
   header.naturalHeight===88?'ready':'fallback';
 });
 header.addEventListener('error',()=>{
  if(panel.isConnected)panel.dataset.nativeResult='fallback';
 });
 panel.append(header);
 const table=document.createElement('table');
 table.className='leaf-original-result-table';
 const heading=document.createElement('thead'),headRow=document.createElement('tr');
 for(const label of ['PLAYER','CL','COMPLETE','GP','WIN RATE']){
  const th=document.createElement('th');th.scope='col';th.textContent=label;headRow.append(th);
 }
 heading.append(headRow);table.append(heading);
 const body=document.createElement('tbody');
 const finish=Math.max(1,(match?.tiles?.length||1)-1);
 for(const player of match?.players||[]){
  const row=document.createElement('tr');row.dataset.playerId=String(player.id);
  if(player.id===winner.id)row.className='leaf-original-result-winner';
  const percentage=Math.round(Math.max(0,Math.min(100,player.position/finish*100)));
  const cells=[player.name,'—',percentage+'%',
   player.id===winner.id?String(reward):'0','—'];
  cells.forEach((value,index)=>{
   const td=document.createElement('td');td.textContent=value;
   td.dataset.col=['player','cl','complete','gp','win-rate'][index];
   row.append(td);
  });
  body.append(row);
 }
 table.append(body);panel.append(table);
 const details=document.createElement('p');
 details.className='leaf-original-result-description';
 details.textContent=winner.name+' 승리!　획득 GP +'+reward.toLocaleString()+
  ' · 플레이 '+formatGameDuration(rewardInfo.seconds)+
  ' / GP 지급 '+formatGameDuration(rewardInfo.minimumSeconds)+
  (rewardInfo.eligible?'':' · 최소 시간이 충족되지 않아 GP 0')+
  (rewardInfo.estimated?' · ※ 이 맵의 기본 GP는 추정치':'')+
  ' · 게임을 다시 시작할 수 있습니다.';
 panel.append(details);
 return panel;
}
function finishGame(winner){
 // A second GOAL callback (e.g. delayed tile recursion or duplicate remote
 // event) must never credit GP, wins or a modal twice. Reject winners from
 // an older match; do not turn this into a new historical reward claim.
 if(!match||match.finished||!match.players.includes(winner))return false;
 match.finished=true;
 match.winner=winner.id;
 match.message=winner.name+'이(가) GOAL에 도착했습니다!';
 const rewardInfo=calculateMatchReward(winner),reward=rewardInfo.gp;
 profile.gp+=reward;
 if(winner.id===0)profile.wins++;
 profileUI();persist();
 chat('SYSTEM',winner.name+'님이 가장 먼저 GOAL에 도착했습니다! GP +'+reward,'system');
 modal('✦ 주사위의 잔영 · 게임 종료',nativeMatchResult(winner,rewardInfo,reward),
  [{label:'다시 시작',primary:true,run:()=>navigate('lobby')},
   {label:'결과 보기',run:()=>drawGame()}]);
 sfx(925,.4);
 return true;
}
function moveValues(p){
 const stats=teamStats(p.team),extra=p.effects.shoe>0?1:0,values=[];
 const sides=stats.move===2?4:6,n=Math.min(4,(stats.move===2&&!(p.effects.armageddon>0)?2:1)+extra);
 for(let i=0;i<n;i++){
   let v=d(sides);
   if(p.effects.clover)v=(sides===4?3:4)+rand(sides===4?2:3);
   if(p.effects.spade)v=1+rand(sides===4?2:3);
   values.push(v);
 }
 
  p.effects.clover=0;p.effects.spade=0;
 return values;
}
function showDice(values){
 const faces=['⚀','⚁','⚂','⚃','⚄','⚅'];
 const box=$('dice-box');
 // Native D4+D4 source rules plus a genuine shoe bonus can roll THREE D4s.
 // The previous two static HUD placeholders silently discarded the third
 // actual die (although match.lastRoll and movement used all three values).
 // Preserve the original two cells and draw extra independently rolled eyes
 // rather than forging a combined value or changing the authoritative roll.
 if(box){
  box.querySelectorAll('.leaf-extra-roll-eye').forEach(n=>n.remove());
  for(let index=0;index<Math.min(2,values.length);index++){
   const cell=$(index===0?'die1':'die2');
   if(cell){
    cell.textContent=faces[Math.min(5,values[index]-1)];
    cell.dataset.eye=String(values[index]);
    cell.dataset.rollIndex=String(index);
   }
  }
  if(values.length===1){
   const second=$('die2');
   if(second){second.textContent='·';delete second.dataset.eye;}
  }
  values.slice(2).forEach((eye,offset)=>{
   const extra=document.createElement('div');
   extra.className='die leaf-extra-roll-eye';
   extra.textContent=faces[Math.min(5,eye-1)];
   extra.dataset.eye=String(eye);
   extra.dataset.rollIndex=String(offset+2);
   extra.setAttribute('aria-label','추가 주사위 '+(offset+3)+' · '+eye+'눈');
   box.append(extra);
  });
  box.dataset.diceCount=String(values.length);
  box.dataset.actualEyes=values.join(',');
 }
 // These are the ACTUALLY rolled gameplay eyes, not a simulated animation.
 if(match)match.lastRoll=values.slice();
 if(box){
  box.dataset.rollCount=String((Number(box.dataset.rollCount)||0)+1);
  box.setAttribute('role','status');
  box.setAttribute('aria-label','주사위 결과 '+values.join(' + '));
  box.classList.remove('dice-rolled');
  void box.offsetWidth;
  box.classList.add('dice-rolled');
 }
}
const wait=ms=>new Promise(r=>setTimeout(r,ms));
async function computerPrepareTurn(p){
 if(!p.bot||p.jail>0||match.finished)return;
 const itemChoices=['charge','charge25','wing','step','shoe','dove','ring','blessing'];
 if(!p.usedItem){
  const idx=p.items.findIndex(id=>itemChoices.includes(id));
  if(idx>=0){
    const name=p.items[idx];
    if(['wing','step'].includes(name)&&p.position+12<match.tiles.length){
      await applyItem(idx,name==='wing'?8:4);
    }else if(['charge','charge25'].includes(name)&&p.ability<65){
      await applyItem(idx,null);
    }else if(['shoe','dove','ring','blessing'].includes(name)){
      await applyItem(idx,null);
    }
  }
 }
 if(match.finished)return;
 if(p.ability>=100){
   const code=teamStats(p.team).abilityId;
   p.ability=0;
   if(code===30||code===33||code===35||code===37||code===24){
     advance(p,code===30?1+rand(15):1+rand(4));
     if(code===30)p.effects.scar=(p.effects.scar||0)+1;
     appendMove(p.name+' 컴퓨터 어빌리티 발동');
     await resolveTile(p);
   }else if([31,26,27].includes(code))p.effects.teamInt=2;
   else if(code===34)p.effects.destroy=2;
   else if(code===43||code===23||code===25)p.effects.block=2;
   else if(code===56)p.effects.ultimate=1;
   else if([19,20,21,38,39].includes(code))p.effects.valkyrie=2;
   else p.ability=100;
 }
 drawGame();persist();
}
// A failed prison escape consumes a turn too; timed effects cannot freeze.
function tickTurnEffects(p){for(const key of ['shoe','dove','armageddon','valkyrie','block','destroy','keeper','teamInt','ultimate'])if(p.effects[key]>0)p.effects[key]--}
async function takeTurn(){
 if(!match||match.finished||busy)return;
 // Host-authoritative WebRTC: a disconnected peer, or a host acting during
 // the remote guest's turn, must never mutate the saved match.  Remote guest
 // commands are still executed under remoteAct by the connected host.
 if(match.mode==='network'&&(!window.__LEAF_NET__?.connected||(!remoteAct&&!playerCanAct())))return;
 if(match.mode==='network'&&window.__LEAF_NET__?.role==='guest'&&!remoteAct){
   if(playerCanAct())window.__LEAF_NET__?.send?.({type:'command',action:'roll'});
   return;
 }
 busy=true;const p=match.players[match.active];
 // Explicitly reclaim the camera when a roll begins. Manual minimap/pan
 // exploration must never strand the live pawn off-screen during movement.
 mapViewport.autoFollow=true;mapViewport.panX=0;mapViewport.panY=0;
 if(window.__LEAF_CAMERA__)window.__LEAF_CAMERA__.viewport(mapViewport.zoom,0,0);
 try{
 drawGame();if(p.bot&&match.mode==='ai'&&match.botAutoplay===true){
  await wait(250);await computerPrepareTurn(p);if(match.finished){busy=false;return}
 }
 if(p.jail>0){
   const a=d(6),b=d(6);await window.__LEAF_DICE_FALL__?.roll([a,b],{sides:6});showDice([a,b]);
   if(a===b){p.jail=0;appendMove(p.name+' 감옥 탈출! 더블 '+a+'/'+b+' · 이동 턴 진행')}
   else{p.jail--;tickTurnEffects(p);appendMove(p.name+' 감옥 '+p.jail+'턴 남음 (주사위 '+a+'/'+b+')');await wait(p.bot?300:150);busy=false;nextTurn();return}
 }
 const values=moveValues(p),attributeMoveBonus=elementalModifier(p.team,'move'),move=Math.max(1,values.reduce((a,b)=>a+b,0)+attributeMoveBonus);await window.__LEAF_DICE_FALL__?.roll(values,{sides:teamStats(p.team).move===2?4:6});showDice(values);
 p.ability=Math.min(100,p.ability+move*3);
 if(move){
   appendMove(p.name+' 이동 주사위 '+values.join('+')+(attributeMoveBonus>0?' +2':attributeMoveBonus<0?' −2':'')+' = '+move+'칸 ('+match.attribute+')');
   const target=Math.min(match.tiles.length-1,p.position+move),steps=target-p.position;
   if(steps>0)p.tileArrivalPosition=-1;
   for(let i=0;i<steps;i++){
     p.position++;
     if(i===steps-1||i%2===0)drawGame();
     await wait(p.bot?38:60);
   }
   await resolveTile(p);
 }
 drawGame();if(match.finished){busy=false;return}
 tickTurnEffects(p);
 await wait(p.bot?180:100);busy=false;nextTurn();
 }catch(error){
  // A failed event/battle renderer must never lock the real roll control
  // permanently in the disabled busy state.
  busy=false;
  console.error('4LEAF game dice turn failed',error);
  const reason=String(error?.message||error||'알 수 없는 오류').slice(0,110);
  try{appendMove('주사위 처리 오류 · '+reason+' · 다시 시도하세요.');drawGame()}
  catch(drawError){console.error('4LEAF game error recovery failed',drawError);
   const button=$('roll-btn');if(button)button.disabled=false;}
 }
}
function nextTurn(){
 if(!match||match.finished)return;
 match.active=(match.active+1)%match.players.length;
 if(match.active===0)match.round++;
 const p=activePlayer();p.usedItem=false;
 drawGame();persist();
 if(p.bot&&match.mode==='ai'&&match.botAutoplay===true){
  const scheduledMatch=match;
  setTimeout(()=>{if(route==='game'&&match===scheduledMatch&&!busy&&!match.finished&&
   match.botAutoplay===true&&match.players[match.active].bot)takeTurn()},430);
 }
 else appendMove(p.name+' 차례입니다. 주사위를 굴리세요.');
}
/* Recovered Dice/IMG/menu.png contains two independent 29px game menu
   illustrations. Use those source sprites as real clickable controls while
   keeping old match and chessman logic unchanged. The original per-icon
   command mapping is unverified, so these are safe web-side actions only. */
function installNativeDiceMenu(){
 const menu=$('dice-menu-round'),party=$('dice-menu-party');
 if(menu)menu.onclick=()=>{
  if(!match)return;
  const current=activePlayer();
  const body=document.createElement('div');
  const info=document.createElement('p');
  info.textContent='맵 '+match.map+' · '+match.round+'라운드 · '+match.players.length+
    '명 · 현재 차례 '+(current?.name||'없음');
  body.append(info);
  const list=document.createElement('div');
  for(const p of match.players){
   const row=document.createElement('div');
   row.textContent=p.name+' · '+(p.position+1)+'번째 칸 · 어빌리티 '+p.ability+'%';
   list.append(row);
  }
  body.append(list);
  modal('현재 경기 정보',body,[{label:'닫기',primary:true}]);
 };
 if(party)party.onclick=()=>{
  if(!match)return;
  $('dice-inspect-tool')?.click();
 };
}
function toggleBotAutoplay(){
 if(!match||match.mode!=='ai'||match.finished)return;
 match.botAutoplay=!match.botAutoplay;
 const enabled=match.botAutoplay;
 drawGame();persist();
 appendMove(enabled?'컴퓨터 상대 자동 주사위: 켜짐':'컴퓨터 상대 자동 주사위: 일시정지 · 상대 턴도 직접 굴리세요.');
 if(enabled&&activePlayer()?.bot&&!busy){
  const scheduledMatch=match;
  setTimeout(()=>{if(route==='game'&&match===scheduledMatch&&!busy&&!match.finished&&
   match.botAutoplay===true&&activePlayer()?.bot)takeTurn()},430);
 }
}
function init(){installBoardControls();installNativeDiceMenu();
 const botToggle=$('dice-ai-autoplay-toggle');if(botToggle)botToggle.onclick=toggleBotAutoplay;
 installAuthenticMaps();if(match)chooseSourcePath(match.map);profileUI();buildRoomList();buildPeople();drawTeam();drawShop();query('[data-route]').forEach(b=>b.addEventListener('click',()=>navigate(b.dataset.route)));query('.group-tab').forEach(b=>b.addEventListener('click',()=>{group=b.dataset.group;shopPage=0;drawShop()}));$('shop-prev').onclick=()=>{shopPage--;drawShop()};$('shop-next').onclick=()=>{shopPage++;drawShop()};$('point-limit').onchange=drawTeam;$('start-game').onclick=startGame;$('resume-game').onclick=resumeGameFromUserAction;$('roll-btn').onclick=takeTurn;$('ability-btn').onclick=useAbility;$('exit-game').onclick=()=>modal('게임에서 나가기','진행 중인 게임은 브라우저에 보관됩니다. 나갔다가 주사위의 잔영 버튼으로 다시 들어올 수 있습니다.',[{label:'나가기',primary:true,run:()=>navigate('lobby')},{label:'취소'}]);$('shop-buy').onclick=()=>{
 const c=CARD_MAP[chosenCard];if(!c)return;
 if(profile.owned.includes(c.id))return modal('매직카덴',c.name+' 카드는 이미 가지고 있습니다.',[{label:'확인'}]);
 if(profile.gp<c.price)return modal('매직카덴','GP가 부족합니다.',[{label:'확인'}]);
 const offeredPrice=c.price,offeredDate=historicShopDate;
 modal('매직카덴',c.name+' 카드를 '+offeredPrice.toLocaleString()+'GP에 구매하시겠습니까? ('+
   shopPriceEvidenceText(c)+')',[
  {label:'구매',primary:true,run:()=>{
   if(c.price!==offeredPrice||historicShopDate!==offeredDate)return modal(
    '매직카덴 시세 변경','구매 확인 중 시장 기준 날짜 또는 카드 가격이 변경되었습니다. 다시 확인하세요.',
    [{label:'확인',primary:true}]);
   // Revalidate at confirmation too: a pending modal is not an ownership
   // or GP lock, and stale duplicate intent must not overdraw the balance.
   if(profile.owned.includes(c.id))return modal('매직카덴','이미 보유한 카드입니다.',[{label:'확인'}]);
   if(profile.gp<c.price)return modal('매직카덴','GP가 부족합니다.',[{label:'확인'}]);
   if(!commitShopTransaction(()=>{profile.gp-=c.price;profile.owned.push(c.id)}))return;
   profileUI();drawShop();drawTeam();
   chat('매직카덴',c.name+' 카드를 구매했습니다.','system');sfx(830);
  }},
  {label:'취소'}
 ]);
};$('shop-sell').onclick=()=>{
 const c=CARD_MAP[chosenCard];
 if(!shopCanSell(c)){
  modal('매직카덴','선택한 카드가 없거나, 출전·진행 중 경기·마지막 보유 카드이므로 판매할 수 없습니다.',[{label:'확인'}]);
  return;
 }
 const quote=shopResaleQuote(c),gp=quote.gp,offerDate=historicShopDate;
 modal('매직카덴',c.name+' 카드를 판매하시겠습니까? '+quote.label+'.',[{label:'판매',primary:true,run:()=>{
   // Protect against double confirmation, intervening game state and
   // resale of a currently equipped/still active match chessman.
   if(!shopCanSell(c))return;
   if(offerDate!==historicShopDate||gp!==shopResaleQuote(c).gp||
      quote.source!==shopResaleQuote(c).source)
    return modal('매직카덴 시세 변경','판매가가 변경됐습니다. 다시 확인하세요.',
     [{label:'확인',primary:true}]);
   if(!commitShopTransaction(()=>{
    profile.owned=profile.owned.filter(id=>id!==c.id);
    profile.serialRedeemed=profile.serialRedeemed.filter(id=>id!==c.id);
    profile.gp+=gp;
   }))return;
   if(chosenCard===c.id)chosenCard=profile.owned[0]||BASE_CARDS[0]?.id;
   profileUI();drawShop();drawTeam();
   chat('매직카덴',c.name+' 카드 판매 · '+gp.toLocaleString()+' GP ('+
    (quote.source==='original-2003-serial-redemption-1000gp'?'2003년 시리얼 카드 공식 규칙':'원작 회고자료 25% (2차 자료)')+').','system');
   sfx(600);
  }},{label:'취소'}]);
};$('rename').onclick=()=>{const div=document.createElement('div');div.textContent='사용할 닉네임을 입력하세요.';const input=document.createElement('input');input.maxLength=12;input.value=profile.name;div.append(document.createElement('hr'),input);modal('4LEAF 별명 변경',div,[{label:'변경',primary:true,run:()=>{if(!input.value.trim())return;profile.name=input.value.trim().slice(0,12);profileUI();buildPeople();if($('rog-real-user'))$('rog-real-user').textContent='♧ '+profile.name+' (내 기기)';if(match&&!match.finished)match.players[0].name=profile.name;chat('SYSTEM','닉네임이 '+profile.name+'(으)로 변경되었습니다.','system')}},{label:'취소'}])};$('audio').onclick=()=>{soundOn=!soundOn;syncMusic();log(soundOn?'원작 배경음악/효과음 켜짐':'배경음악/효과음 꺼짐');sfx(650)};$('help').onclick=()=>navigate('help-screen');$('chat-form').onsubmit=e=>{e.preventDefault();const input=$('message'),message=input.value.trim();input.value='';if(!message)return;chat(profile.name,message);if(window.__LEAF_NET__?.connected&&match?.mode==='network')window.__LEAF_NET__.send({type:'chat',who:profile.name,text:message});sfx(480);};const list=$('online-list');list.replaceChildren();const selfUser=document.createElement('div');selfUser.id='rog-real-user';selfUser.textContent='♧ '+profile.name+' (내 기기)';list.append(selfUser);setInterval(()=>{$('clock').textContent=new Date().toLocaleTimeString('ko-KR',{hour:'2-digit',minute:'2-digit'})},12000);$('clock').textContent=new Date().toLocaleTimeString('ko-KR',{hour:'2-digit',minute:'2-digit'});chat('SYSTEM','4LEAF Browser에 오신 것을 환영합니다.','system');chat('SYSTEM','원작 화면 재구성 · AI/로컬 대전 · 브라우저 간 직접 연결. 원작 중앙 서버는 지원하지 않습니다.','system');navigate('sky');window.__LEAF_BRIDGE__={getMatch:()=>match,getName:()=>profile.name,onState:null,
 receiveMatch:remote=>{
   // A remote JSON packet can name a real map but omit players/tiles or
   // spoof a local-mode match. Refuse it before any save or live-state change.
   // A genuine finished network match is still admissible: validate its
   // gameplay schema using a non-mutating finished:false view.
   if(window.__LEAF_NET__?.role!=='guest'||!remote||!MAPS[remote.map]||
      remote.mode!=='network'||
      (remote.finished!==undefined&&typeof remote.finished!=='boolean')||
      !resumableSavedMatch({...remote,finished:false}))return false;
   // An incoming remote state is NOT committed merely because a WebRTC
   // packet arrived. Never display an unsaved replacement on quota denial.
   // Corrupt/completed older saves must be backed up before replacement.
   if(!archiveUnreadableSavedMatch()||!archiveNonResumableSavedMatch()){
     modal('기존 경기 보존 실패',
       '기존 경기의 복구본을 저장할 수 없어 상대방의 경기를 적용하지 않았습니다.',
       [{label:'확인',primary:true}]);
     return false;
   }
   try{
     localStorage.setItem('rog_match',JSON.stringify(remote));
   }catch(error){
     console.warn('4LEAF incoming WebRTC match not persisted; prior match retained',
       error?.name||'storage-error');
     modal('연결된 경기 저장 실패',
       '상대방 경기의 진행 상태를 브라우저에 저장하지 못했습니다. 기존 경기는 유지됩니다. 저장 공간을 확인한 후 다시 연결하세요.',
       [{label:'확인',primary:true}]);
     return false;
   }
   match=remote;busy=false;
   if(route!=='game')navigate('game');else drawGame();
   return true;
 },
 setGuestName:name=>{if(window.__LEAF_NET__?.role==='host'&&match?.mode==='network'){
    match.players[1].name=String(name).trim().slice(0,12)||'플레이어 2';drawGame();persist();
 }},
 remoteBattleChoice:(bid,label)=>{
    if(window.__LEAF_NET__?.role!=='host'||!remoteBattle||remoteBattle.bid!==bid||!remoteBattle.options.includes(label))return;
    const opts=query('#modal-buttons button');
    const selection=opts.find(btn=>btn.textContent===label);
    if(selection)selection.click();
 },
 remoteCommand:async(action,index,steps)=>{
   if(window.__LEAF_NET__?.role!=='host'||match?.mode!=='network'||match.active!==1||busy||match.finished||remoteAct)return;
   if(!['roll','ability','item'].includes(action))return;
   if(action==='item'&&(!Number.isInteger(index)||index<0||index>=activePlayer().items.length||!Number.isFinite(Number(steps))))return;
   remoteAct=true;try{
     if(action==='roll')await takeTurn();
     else if(action==='ability')await useAbility();
     else await useItem(index,steps);
   }finally{remoteAct=false}
 }};window.__ROG_TEST__={imageFor,cardFaceFor,portraitEvidence,startGame,drawGame,drawShop,takeTurn,teamStats,generateTiles,getMatch:()=>match,go:navigate,resumeGameFromUserAction,setRoll:()=>{},setMatch:v=>{match=v;drawGame()},getSourceMaps:()=>SOURCE_INFO,getSourceTiles:()=>SOURCE_TILES,getMapRules:()=>MAPS,isNonBattleTitle:isHistoricalNonBattleTitle,resolveTile,finishGame,calculateMatchReward,elementalModifier,resolveBattle,moveValues,activePlayer,playerCanAct,refreshResume};if(match&&!match.finished){log('저장된 경기가 있습니다. 주사위 대기실의 이어하기로 복원하세요.')}refreshResume()}if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',init);else init();
})();