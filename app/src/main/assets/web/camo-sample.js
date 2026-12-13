// Dependency-free orthographic ray renderer for standard material samples.
// Uses the actual generated 2D texture; lighting is a cosmetic approximation.
const dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2];
const norm=a=>{const n=Math.hypot(...a)||1;return a.map(x=>x/n)};
const rotate=(v,yaw,pitch)=>{const [x,y,z]=v,c=Math.cos(yaw),s=Math.sin(yaw),a=Math.cos(pitch),b=Math.sin(pitch),q=y*a-z*b,r=y*b+z*a;return [x*c+r*s,q,-x*s+r*c]};
const TAU=2*Math.PI,clamp=(v,a=0,b=1)=>Math.max(a,Math.min(b,v));
export function hitSample(shape,o,d){
 let t=Infinity,n,p,uv;
 const at=t=>o.map((x,i)=>x+t*d[i]);
 if(shape==='Sphere'){
  const b=dot(o,d),c=dot(o,o)-1,disc=b*b-c;if(disc<0)return null;t=-b-Math.sqrt(disc);if(t<0)return null;p=at(t);n=norm(p);uv=[.5+Math.atan2(p[0],p[2])/TAU,.5-Math.asin(clamp(p[1],-1,1))/Math.PI];
 }else if(shape==='Cylinder'){
  const a=d[0]**2+d[2]**2,b=o[0]*d[0]+o[2]*d[2],c=o[0]**2+o[2]**2-.74**2,disc=b*b-a*c;
  if(a>1e-9&&disc>=0)for(const v of [(-b-Math.sqrt(disc))/a,(-b+Math.sqrt(disc))/a]){const q=at(v);if(v>=0&&v<t&&Math.abs(q[1])<=1){t=v;p=q;n=norm([q[0],0,q[2]]);uv=[.5+Math.atan2(q[0],q[2])/TAU,(1-q[1])/2]}}
  if(Math.abs(d[1])>1e-9)for(const side of [-1,1]){const v=(side-o[1])/d[1],q=at(v);if(v>=0&&v<t&&q[0]**2+q[2]**2<=.74**2){t=v;p=q;n=[0,side,0];uv=[.5+q[0]/1.48,.5-q[2]/1.48]}}
 }else { // thick rectangular material coupon with independently mapped faces
  const half=[1.04,.80,.18];let near=-Infinity,far=Infinity,axis=0,sign=1;
  for(let i=0;i<3;i++){if(Math.abs(d[i])<1e-9){if(Math.abs(o[i])>half[i])return null;continue}let a=(-half[i]-o[i])/d[i],b=(half[i]-o[i])/d[i],lo=Math.min(a,b),hi=Math.max(a,b);if(lo>near){near=lo;axis=i;sign=d[i]>0?-1:1}far=Math.min(far,hi);if(near>far)return null}if(near<0)return null;t=near;p=at(t);n=[0,0,0];n[axis]=sign;uv=axis===2?[.5+p[0]/(2*half[0]),.5-p[1]/(2*half[1])]:axis===0?[.5+p[2]/(2*half[2]),.5-p[1]/(2*half[1])]:[.5+p[0]/(2*half[0]),.5-p[2]/(2*half[2])];
 }
 return Number.isFinite(t)?{t,p,n,uv}:null;
}
const lights={Studio:[[-.65,.85,1],.34,.77,[1,.98,.94]],Daylight:[[.65,1,.8],.43,.74,[1,.99,.93]],Overcast:[[0,1,1],.72,.31,[.94,.98,1]],'Raking light':[[-1,.15,.27],.23,.91,[1,.98,.94]],Dusk:[[.85,.45,.25],.29,.68,[1,.84,.66]],Unlit:[[0,0,1],1,0,[1,1,1]]};
const finishes={Original:.76,Matte:.95,Gloss:.22,'Ultra Matte':1,'Military Matte':.92,Satin:.65,'Semi-Gloss':.38,'Metallic Gray':.5,Ceramic:.72,Polymer:.85,'Carbon Composite':.72,'Distressed Matte':.95,'Oxidized Metal':.9,'Factory Fresh':.55,'Sun Bleached':.95,'Polished Plating':.10,'Brushed Plating':.32,'Satin Plating':.48};
export function renderSample(texture,w,h,{shape='Sphere',light='Studio',yaw=.1,pitch=-.2,finish='Original',opacity=100}={}){
 const out=new Uint8ClampedArray(w*h*4),[world,ambient,direct,tint]=lights[light]||lights.Studio,L=rotate(norm(world),yaw,pitch),V=rotate([0,0,1],yaw,pitch),H=norm(L.map((x,i)=>x+V[i])),d=V.map(x=>-x),r=finishes[finish]??.76,plated=finish.endsWith('Plating'),metal=plated?1:finish==='Metallic Gray'?.55:finish==='Oxidized Metal'?.35:.04,alpha=clamp(opacity/100),scale=Math.min(w,h)/2.65;
 for(let y=0;y<h;y++)for(let x=0;x<w;x++){
  const i=(y*w+x)*4,px=(x-w/2)/scale,py=(h/2-y)/scale,o=rotate([px,py,4],yaw,pitch),hit=hitSample(shape,o,d);
  if(!hit)continue;
  const [u,v]=hit.uv,tx=Math.min(texture.width-1,Math.max(0,Math.floor(u*texture.width))),ty=Math.min(texture.height-1,Math.max(0,Math.floor(v*texture.height))),j=(ty*texture.width+tx)*4,n=hit.n,nd=Math.max(0,dot(n,L)),spec=light==='Unlit'?0:Math.pow(Math.max(0,dot(n,H)),4+Math.pow(1-r,2)*150)*(.035+(1-r)*.5+metal*.1)*direct,shade=ambient+direct*nd;
  for(let c=0;c<3;c++){let base=texture.data[j+c]*alpha+144*(1-alpha);out[i+c]=clamp(plated&&light!=='Unlit'?base*(.24+.48*nd+.45*Math.pow(Math.max(0,dot(n,H)),2+6*r)+.35*spec)*tint[c]:base*shade*tint[c]+255*spec,0,255)}out[i+3]=255;
 }
 return out;
}
export class SampleViewer{
 constructor(canvas){this.canvas=canvas;this.ctx=canvas.getContext('2d');this.opts={shape:'Sphere',light:'Studio',yaw:.1,pitch:-.2,finish:'Original',opacity:100};this.texture=null;this.pending=false;canvas.tabIndex=0;let drag=null;canvas.addEventListener('pointerdown',e=>{if(e.button!==0)return;drag=[e.clientX,e.clientY];canvas.setPointerCapture(e.pointerId)});canvas.addEventListener('pointermove',e=>{if(!drag)return;this.opts.yaw+=(e.clientX-drag[0])*.012;this.opts.pitch=clamp(this.opts.pitch+(e.clientY-drag[1])*.012,-1.5,1.5);drag=[e.clientX,e.clientY];this.draw()});for(const event of ['pointerup','pointercancel','lostpointercapture'])canvas.addEventListener(event,()=>drag=null);canvas.addEventListener('keydown',e=>{if(!['ArrowLeft','ArrowRight','ArrowUp','ArrowDown'].includes(e.key))return;e.preventDefault();this.opts.yaw+=(e.key==='ArrowRight'?.15:e.key==='ArrowLeft'?-.15:0);this.opts.pitch=clamp(this.opts.pitch+(e.key==='ArrowDown'?.15:e.key==='ArrowUp'?-.15:0),-1.5,1.5);this.draw()})}
 setTexture(img){const c=document.createElement('canvas');c.width=img.naturalWidth;c.height=img.naturalHeight;const ctx=c.getContext('2d',{willReadFrequently:true});ctx.drawImage(img,0,0);this.texture=ctx.getImageData(0,0,c.width,c.height);this.draw()}
 set(opts){Object.assign(this.opts,opts);this.draw()}
 reset(){this.set({yaw:.1,pitch:-.2})}
 draw(){if(this.pending||!this.texture)return;this.pending=true;requestAnimationFrame(()=>{this.pending=false;const {width:w,height:h}=this.canvas;const data=renderSample(this.texture,w,h,this.opts);this.ctx.putImageData(new ImageData(data,w,h),0,0)})}
}
