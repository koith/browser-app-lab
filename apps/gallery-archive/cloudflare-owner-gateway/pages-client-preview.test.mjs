import test from 'node:test';
import assert from 'node:assert/strict';
import {pagesGateway} from './pages-client.mjs';

const ENDPOINT='https://gallery.example.workers.dev/';
const SHA_O='a'.repeat(64),SHA_P='b'.repeat(64),SIG='c'.repeat(64);
function gateway(){
  const requests=[];
  const fetcher=async(url,init)=>{
    const body=JSON.parse(init.body);requests.push(body);
    const bytes=body.variant==='preview'?123456:body.number===1?18_768_897:400_000;
    const expires=Math.floor(Date.now()/1000)+300;
    const u=new URL('/api/v1/media/'+['mimmi',body.album,body.number,body.variant].join('/'),ENDPOINT);
    u.searchParams.set('h',body.sha256);u.searchParams.set('b',String(bytes));
    u.searchParams.set('e',String(expires));u.searchParams.set('s',SIG);
    return new Response(JSON.stringify({url:u.href,expires_at:expires,sha256:body.sha256,bytes}),{status:200});
  };
  return {g:pagesGateway({endpoint:ENDPOINT,model:'mimmi',fetcher}),requests};
}
const large={ownerAlbum:'djawa-pop-kitty-party',number:1,sha256:SHA_O,bytes:18_768_897,width:5760,height:8640,
  preview:true,preview_sha256:SHA_P};
const small={ownerAlbum:'some-album',number:2,sha256:SHA_O,bytes:400_000,width:3000,height:4000,
  preview:true,preview_sha256:SHA_P};

test('large original thumbnails use the SHA-pinned preview without a known size',async()=>{
  const {g,requests}=gateway();
  const url=await g.asset(large,'cover');
  assert.equal(requests[0].variant,'preview');assert.equal(requests[0].sha256,SHA_P);
  assert.match(url,/\/preview\?/);
  await g.asset(large,'original');
  assert.equal(requests[1].variant,'original');
});

test('ordinary photos keep using the original for thumbnails',async()=>{
  const {g,requests}=gateway();
  await g.asset(small,'cover');
  assert.equal(requests[0].variant,'original');
});
