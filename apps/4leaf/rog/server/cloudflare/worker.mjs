// 4LEAF ChatTown authority on Cloudflare Workers + one Durable Object.
// The request logic is the Node authority's own makeCore (../central.cjs);
// rooms and history persist in Durable Object storage (strongly consistent,
// single writer), so no external database is needed.
import central from '../central.cjs';

const EMPTY={rooms:[],history:[],sequence:0};

export class ChatAuthority{
 constructor(ctx,env){
  this.ctx=ctx;
  const storage=ctx.storage;
  const persistence={kind:'durable-object',broken:false,
   load:async()=>structuredClone((await storage.get('archive'))||EMPTY),
   save:async data=>{await storage.put('archive',data)}};
  this.core=central.makeCore({persistence,noTicker:true,
   env:{LEAF_CENTRAL_ORIGINS:env.LEAF_CENTRAL_ORIGINS||''}});
 }
 async fetch(request){
  const url=new URL(request.url);
  const headers={};for(const [k,v] of request.headers)headers[k.toLowerCase()]=v;
  let response;
  const sink={sent:false,done(status,h,body){if(this.sent)return;this.sent=true;
   response=new Response(status===204?null:body,{status,headers:h})}};
  await this.core.handle({method:request.method,url:url.pathname+url.search,headers,
   remote:headers['cf-connecting-ip']||'unknown',
   body:async limit=>{
    const buf=new Uint8Array(await request.arrayBuffer());
    return buf.length>limit?buf.subarray(0,limit):buf;
   }},sink);
  return response||new Response('{"error":"No response"}',{status:500,headers:{'content-type':'application/json'}});
 }
}

export default{
 async fetch(request,env){
  const url=new URL(request.url);
  if(!url.pathname.startsWith('/api/'))return new Response('4LEAF ChatTown authority',{status:404});
  // Every visitor talks to the same authority, as with the single Node process.
  const stub=env.CHAT.get(env.CHAT.idFromName('chattown-global'));
  return stub.fetch(request);
 }
};
