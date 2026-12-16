'use strict';
const fs=require('fs'),assert=require('node:assert/strict'),path=require('node:path'),crypto=require('node:crypto');
const root=__dirname;
const state=JSON.parse(fs.readFileSync(path.join(root,'version.json'),'utf8'));
assert.match(state.version,/^v\d+\.\d+\.\d+(-beta\.\d+)?$/);
assert.equal(state.policy.monthly_charge_krw,0);
assert.equal(state.policy.payment_card_required,false);
assert.ok(state.progress.physically_acquired_web_images>=0);
assert.equal(state.progress.web_albums_with_complete_sequence,5);
assert.ok(state.progress.primary_cloud_verified_images>0);
assert.equal(state.progress.gallery_live_source_hotlinks,0);
// The release counter is explicitly historical; never treat it as live inventory.
assert.ok(Number.isSafeInteger(state.progress.gallery_physically_stored_pages_images)&&state.progress.gallery_physically_stored_pages_images>=0);
assert.equal(state.storage.intended_primary.provider,'TeraBox Basic');
assert.equal(state.storage.intended_primary.availability,'connected');
assert.equal(state.storage.intended_primary.remote_verified_images,state.progress.primary_cloud_verified_images);
const owner=JSON.parse(fs.readFileSync(path.join(root,'owner-index.json'),'utf8'));
assert.ok(owner.physical_originals_indexed>=state.progress.primary_cloud_verified_images);
assert.equal(state.storage.intended_primary.r2_required,false);
for(const page of ['index.html']){
 const html=fs.readFileSync(path.join(root,page),'utf8');
 const mainVersion=html.match(/<small\b[^>]*id="app-version"[^>]*>([^<]+)<\/small>/);
 assert.equal(mainVersion?.[1]?.trim(),state.version,page+' main version must match version.json');
 assert.ok(!html.includes('ZIP 2개를'),page+' should not claim two ZIPs');
}
const data=JSON.parse(fs.readFileSync(path.join(root,'stored-albums.json'),'utf8'));
const actuallyOnPages=data.albums.reduce((n,x)=>n+(x.images?.length||0),0);
// Physical local-file identity, not a historical numeric ceiling, is the invariant.
assert.equal(data.physical_verified_image_count,actuallyOnPages,'manifest count must match physical rows');
const paths=new Set();
for(const album of data.albums){
 assert.match(album.id,/^[a-z0-9][a-z0-9-]{1,100}$/);
 for(const photo of album.images){
  assert.match(photo.url,new RegExp('^stored-albums/'+album.id+'/[a-zA-Z0-9._-]+\\.(?:jpe?g|png|webp|avif)
assert.equal(state.archiving_engine.bundle_generation,false);
assert.equal(state.archiving_engine.mode,'individual_files');
assert.ok(state.archiving_engine.open_source_crawler.includes('gallery-dl'));
assert.ok(fs.readFileSync(path.join(root,'index.html'),'utf8').includes('id=\"app-version\"'));
assert.ok(!fs.readFileSync(path.join(root,'index.html'),'utf8').includes("fetch('source-viewer-albums.json'"),'Source-only photos must never be displayed');
assert.ok(!fs.readFileSync(path.join(root,'index.html'),'utf8').includes('href="zip-gallery.html"'));
assert.ok(fs.readFileSync(path.join(root,'zip-gallery.html'),'utf8').includes('location.replace("./")'));
console.log('YUI_VERSION_AND_STORAGE_STATUS_PASS',state.version,'historical_web_snapshot',state.progress.physically_acquired_web_images,'public_pages_photos',actuallyOnPages,'terabox_verified_snapshot',state.progress.primary_cloud_verified_images,'bundle_generation',false);
));
  assert.equal(paths.has(photo.url),false,'duplicate physical path');
  paths.add(photo.url);
  assert.ok(!photo.ownerAlbum&&!photo.vaultAlbum,'owner-only row counted as public Pages');
  const full=fs.realpathSync(path.join(root,photo.url));
  assert.ok(full.startsWith(fs.realpathSync(path.join(root,'stored-albums'))+path.sep),'file escapes local storage');
  const raw=fs.readFileSync(full);
  assert.equal(raw.length,photo.bytes,'physical byte count');
  assert.equal(crypto.createHash('sha256').update(raw).digest('hex'),photo.sha256,'physical SHA');
 }
}
assert.equal(state.archiving_engine.bundle_generation,false);
assert.equal(state.archiving_engine.mode,'individual_files');
assert.ok(state.archiving_engine.open_source_crawler.includes('gallery-dl'));
assert.ok(fs.readFileSync(path.join(root,'index.html'),'utf8').includes('id=\"app-version\"'));
assert.ok(!fs.readFileSync(path.join(root,'index.html'),'utf8').includes("fetch('source-viewer-albums.json'"),'Source-only photos must never be displayed');
assert.ok(!fs.readFileSync(path.join(root,'index.html'),'utf8').includes('href="zip-gallery.html"'));
assert.ok(fs.readFileSync(path.join(root,'zip-gallery.html'),'utf8').includes('location.replace("./")'));
console.log('YUI_VERSION_AND_STORAGE_STATUS_PASS',state.version,'previously_collected_web_photos',405,'public_pages_photos',actuallyOnPages,'terabox_verified_snapshot',state.progress.primary_cloud_verified_images,'bundle_generation',false);
