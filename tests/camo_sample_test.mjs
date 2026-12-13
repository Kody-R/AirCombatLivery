import assert from 'node:assert/strict';
import fs from 'node:fs';
const src=fs.readFileSync(new URL('../web/camo-sample.js',import.meta.url));
const {hitSample,renderSample}=await import('data:text/javascript;base64,'+src.toString('base64'));
const texture={width:4,height:4,data:new Uint8ClampedArray(Array.from({length:64},(_,i)=>i%4===3?255:((i*37)%220+20)))};
for(const shape of ['Sphere','Cylinder','Panel']){
 const h=hitSample(shape,[0,0,4],[0,0,-1]);assert(h&&h.t>0);assert.equal(hitSample(shape,[8,8,4],[0,0,-1]),null);assert(Math.abs(Math.hypot(...h.n)-1)<1e-8);assert(h.uv.every(x=>x>=0&&x<=1));
 const a=renderSample(texture,100,80,{shape,light:'Studio'});assert.equal(a.length,32000);assert(a.some((v,i)=>i%4===3&&v===255));assert.equal(a[3],0);assert.deepEqual(a,renderSample(texture,100,80,{shape,light:'Studio'}));assert.notDeepEqual(a,renderSample(texture,100,80,{shape,light:'Dusk'}));assert.notDeepEqual(a,renderSample(texture,100,80,{shape,yaw:.8,pitch:.4}));assert.notDeepEqual(a,renderSample(texture,100,80,{shape,opacity:0}));
}
assert.notDeepEqual(renderSample(texture,100,80,{finish:'Gloss'}),renderSample(texture,100,80,{finish:'Matte'}));
assert.notDeepEqual(renderSample(texture,100,80,{shape:'Cylinder'}),renderSample(texture,100,80,{shape:'Panel'}));
console.log('Three sample shapes, ray intersections, lighting, rotation, opacity, material finish and repeatability passed.');
