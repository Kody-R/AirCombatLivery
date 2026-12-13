import fs from 'node:fs';
import assert from 'node:assert/strict';
const path=new URL('../app/src/main/assets/web/viewer.js',import.meta.url);
const {Viewer}=await import('data:text/javascript;base64,'+fs.readFileSync(path).toString('base64'));
let frames=[];globalThis.requestAnimationFrame=f=>frames.push(f);let draws=0;
let mock={c:{isConnected:true},maxFps:30,_draw(){draws++}};
Viewer.prototype.draw.call(mock);Viewer.prototype.draw.call(mock);assert.equal(frames.length,1);frames.shift()();assert.equal(draws,1);assert.equal(mock.drawPending,false);assert(Number.isFinite(mock.lastDrawMs));
mock.c.isConnected=false;Viewer.prototype.draw.call(mock);frames.shift()();assert.equal(draws,1);console.log('Viewer scheduler test passed');
