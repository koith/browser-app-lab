/* P0-CHAT: original ChatTown (DChatTownMap) screen of the 2002 client.
 * 4Leaf.dll DChatTownMap::OnCreate (0x400418F5..0x40042E90) builds, inside
 * the 800x565 agent area:
 *   town backdrop 794x404 at (0,0)                       ChatTown/NorthBack|SouthBack
 *   panel (0,404) 794x124 from MainFrame/Pannel (0,0,322,124), 1px edges x=0/793
 *   channel strip (633,382) 161x24 from MainFrame/AgentBtn (97,0)
 *   chat bar (10,414) 426x113, 9-slice MainFrame/AgentBtn (0,0,34,30)
 *     console (15,424) 397x77, scroll (416,424) 13x98,
 *     edit strip (15,505) 397x17 from AgentBtn (0,35), name (19,505) 70x18
 *     (limit 20), message (94,505) 316x18 (limit 60)
 *   user list bar (444,414) 340x113, same 9-slice
 *     list (449,424) 310x98 in two columns, scroll (765,424) 13x98
 * See docs/evidence/p0-chat/chattown-native-layout.json. The live messenger
 * and the live town people list are moved into these rectangles; nothing is
 * painted from a screenshot. Narrow screens keep the regular layout. */
(function(){
 'use strict';
 const $=id=>document.getElementById(id);
 const L=Object.freeze({
  town:[0,0,794,404],panel:[0,404,794,124],channel:[633,382,161,24],
  chatBar:[10,414,426,113],console:[15,424,397,77],chatScroll:[416,424,13,98],
  editStrip:[15,505,397,17],nameEdit:[19,505,70,18],messageEdit:[94,505,316,18],
  userBar:[444,414,340,113],userList:[449,424,310,98],userScroll:[765,424,13,98]});
 // MainFrame/AgentBtn 9-slice pieces (x,y,w,h) as listed by OnCreate.
 const SLICE={tl:[0,0,10,6],l:[0,7,10,16],bl:[0,24,10,6],t:[11,0,16,2],c:[11,7,16,16],
  b:[11,28,16,2],tr:[28,0,6,6],r:[28,7,6,16],br:[28,24,6,6]};
 const wide=()=>window.matchMedia('(min-width:801px) and (min-height:700px)').matches;
 const active=()=>Boolean($('rooms')?.classList.contains('native-town-scene')&&
  !$('rooms')?.classList.contains('hidden')&&wide());
 let art=null,artPending=false,messenger=null,layer=null;
 const load=src=>new Promise((ok,no)=>{const i=new Image();i.onload=()=>ok(i);i.onerror=no;i.src=src});
 function barFrame(agent,w,h){
  const c=document.createElement('canvas');c.width=w;c.height=h;
  const x=c.getContext('2d');x.imageSmoothingEnabled=false;
  const p=(k,dx,dy,dw,dh)=>{const s=SLICE[k];x.drawImage(agent,s[0],s[1],s[2],s[3],dx,dy,dw,dh)};
  const lw=10,rw=6,th=6,bh=6;
  p('c',lw,th,w-lw-rw,h-th-bh);
  p('t',lw,0,w-lw-rw,2);p('b',lw,h-2,w-lw-rw,2);
  p('l',0,th,lw,h-th-bh);p('r',w-rw,th,rw,h-th-bh);
  p('tl',0,0,lw,th);p('tr',w-rw,0,rw,th);p('bl',0,h-bh,lw,bh);p('br',w-rw,h-bh,rw,bh);
  return c.toDataURL('image/png');
 }
 function compose(){
  if(art||artPending||location.protocol==='file:')return;
  artPending=true;
  Promise.all([load('./original/MainFrame/pannel.png'),load('./original/MainFrame/agentbtn.png')])
   .then(([pannel,agent])=>{
    const c=document.createElement('canvas');c.width=794;c.height=124;
    const x=c.getContext('2d');x.imageSmoothingEnabled=false;
    // Pannel 0..321 is laid repeatedly across 794px (style 0x40000; tiling
    // INFERRED), with its 1px edge column (x=322) at both ends.
    for(let dx=1;dx<793;dx+=322)x.drawImage(pannel,0,0,Math.min(322,793-dx),124,dx,0,Math.min(322,793-dx),124);
    x.drawImage(pannel,322,0,1,124,0,0,1,124);x.drawImage(pannel,322,0,1,124,793,0,1,124);
    const strip=document.createElement('canvas');strip.width=397;strip.height=17;
    strip.getContext('2d').drawImage(agent,0,35,397,17,0,0,397,17);
    const channel=document.createElement('canvas');channel.width=161;channel.height=24;
    channel.getContext('2d').drawImage(agent,97,0,161,24,0,0,161,24);
    art={panel:c.toDataURL('image/png'),chatBar:barFrame(agent,426,113),userBar:barFrame(agent,340,113),
     strip:strip.toDataURL('image/png'),channel:channel.toDataURL('image/png')};
    artPending=false;sync();
   }).catch(()=>{artPending=false;if(layer)layer.dataset.nativeFrame='error'});
 }
 const place=(el,[x,y,w,h])=>{Object.assign(el.style,{left:x+'px',top:y+'px',width:w+'px',height:h+'px'})};
 function ensureLayer(frame){
  if(layer&&layer.parentElement===frame)return layer;
  layer?.remove();
  layer=document.createElement('div');layer.id='leaf-town-native';
  layer.innerHTML='<div class="leaf-town-panel"></div><div class="leaf-town-channel"></div>'+
   '<div class="leaf-town-chatbar"></div><div class="leaf-town-strip"></div>'+
   '<div class="leaf-town-userbar"></div><ul id="leaf-town-users" class="leaf-town-users" aria-label="채널 사용자"></ul>';
  frame.append(layer);
  place(layer.querySelector('.leaf-town-panel'),L.panel);
  place(layer.querySelector('.leaf-town-channel'),L.channel);
  place(layer.querySelector('.leaf-town-chatbar'),L.chatBar);
  place(layer.querySelector('.leaf-town-strip'),L.editStrip);
  place(layer.querySelector('.leaf-town-userbar'),L.userBar);
  place(layer.querySelector('#leaf-town-users'),L.userList);
  return layer;
 }
 function users(){
  const list=layer?.querySelector('#leaf-town-users');if(!list)return;
  const people=window.__LEAF_SOCIAL__?.getState?.().people||[];
  const names=people.map(p=>String(p.nick||'Guest'));
  if(list.dataset.names===names.join('\n'))return;
  list.dataset.names=names.join('\n');
  list.replaceChildren(...names.map(n=>{const li=document.createElement('li');li.textContent=n;return li}));
 }
 function restore(){
  // The messenger is never moved (social-chat re-renders the stage); only
  // its town positioning is removed.
  if(messenger?.dataset.townNative){messenger.removeAttribute('data-town-native');
   messenger.style.removeProperty('--leaf-town-x');messenger.style.removeProperty('--leaf-town-y')}
  layer?.remove();layer=null;
  if(document.documentElement.classList.contains('leaf-town-native'))
   document.documentElement.classList.remove('leaf-town-native');
 }
 function sync(){
  messenger||=document.querySelector('#main > .messenger')||document.querySelector('.messenger');
  if(!active()){if(layer||messenger?.dataset.townNative||document.documentElement.classList.contains('leaf-town-native'))restore();return}
  const frame=$('social-stage');if(!frame)return;
  if(!document.documentElement.classList.contains('leaf-town-native'))
   document.documentElement.classList.add('leaf-town-native');
  ensureLayer(frame);
  if(messenger){
   const r=frame.getBoundingClientRect();
   messenger.style.setProperty('--leaf-town-x',r.left+'px');
   messenger.style.setProperty('--leaf-town-y',r.top+'px');
   if(messenger.dataset.townNative!=='true')messenger.dataset.townNative='true';
  }
  const message=$('message');
  if(message&&message.maxLength!==60)message.maxLength=60;
  if(art){
   layer.style.setProperty('--leaf-town-panel','url("'+art.panel+'")');
   layer.style.setProperty('--leaf-town-chatbar','url("'+art.chatBar+'")');
   layer.style.setProperty('--leaf-town-userbar','url("'+art.userBar+'")');
   layer.style.setProperty('--leaf-town-strip','url("'+art.strip+'")');
   layer.style.setProperty('--leaf-town-channel','url("'+art.channel+'")');
   if(layer.dataset.nativeFrame!=='DChatTownMap')layer.dataset.nativeFrame='DChatTownMap';
  }else compose();
  users();
 }
 window.__LEAF_TOWN_NATIVE__={layout:L,slice:SLICE,sync,state:()=>({active:active(),
  frame:layer?.dataset.nativeFrame||'pending',users:layer?.querySelectorAll('#leaf-town-users li').length||0})};
 let busy=false,queued=false;
 const tick=()=>{if(busy)return;if(queued)return;queued=true;
  // Microtask, not requestAnimationFrame: a background tab may never paint,
  // and the town layout must still be undone when its user enters a room.
  queueMicrotask(()=>{queued=false;busy=true;try{sync()}catch(e){console.error('4LEAF town frame',e)}finally{busy=false}})};
 new MutationObserver(tick).observe(document.documentElement,{subtree:true,attributes:true,attributeFilter:['class']});
 window.addEventListener('resize',tick);
 window.addEventListener('scroll',tick,true);
 setInterval(()=>{if(active())users()},1500);
 if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',tick);else tick();
})();
