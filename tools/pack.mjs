// raw json (listes de fichiers .f32/.u32) -> assets json meshopt+base64.  node tools/pack.mjs in.json out.json
import fs from 'fs';import path from 'path';import {MeshoptEncoder as E} from 'meshoptimizer';
await E.ready;const [,,inp,out]=process.argv;const dir=path.dirname(inp);const J=JSON.parse(fs.readFileSync(inp));
const rd=(f,T)=>{const b=fs.readFileSync(path.join(dir,f));return new T(b.buffer.slice(b.byteOffset,b.byteOffset+b.length))};
const res={v:1,meshes:{}};
for(const m of J){
 const P=rd(m.pos,Float32Array),N=rd(m.nor,Float32Array),U=rd(m.uv,Float32Array),C=rd(m.col,Float32Array);let I=rd(m.idx,Uint32Array);
 const [remap,nv]=E.reorderMesh(I,true,true); // I réécrit en place
 const min=[1e9,1e9,1e9],max=[-1e9,-1e9,-1e9],um=[1e9,1e9],uM=[-1e9,-1e9];
 for(let i=0;i<P.length;i++){min[i%3]=Math.min(min[i%3],P[i]);max[i%3]=Math.max(max[i%3],P[i])}
 for(let i=0;i<U.length;i++){um[i%2]=Math.min(um[i%2],U[i]);uM[i%2]=Math.max(uM[i%2],U[i])}
 const ext=max.map((v,i)=>Math.max(v-min[i],1e-5)),ue=uM.map((v,i)=>Math.max(v-um[i],1e-5));
 const p=new Uint16Array(nv*4),n=new Int8Array(nv*4),u=new Uint16Array(nv*2),c=new Uint8Array(nv*4);
 for(let i=0;i<remap.length;i++){const j=remap[i];if(j===0xffffffff)continue;
  for(let k=0;k<3;k++){p[j*4+k]=Math.round((P[i*3+k]-min[k])/ext[k]*65535);n[j*4+k]=Math.round(Math.max(-1,Math.min(1,N[i*3+k]))*127)}
  for(let k=0;k<2;k++)u[j*2+k]=Math.round((U[i*2+k]-um[k])/ue[k]*65535);
  for(let k=0;k<4;k++)c[j*4+k]=Math.round(Math.max(0,Math.min(1,C[i*4+k]))*255)}
 const enc=(a,s)=>Buffer.from(E.encodeGltfBuffer(new Uint8Array(a.buffer),nv,s,'ATTRIBUTES')).toString('base64');
 res.meshes[m.name]={nv,ni:I.length,min,ext,uvMin:um,uvExt:ue,p:enc(p,8),n:enc(n,4),u:enc(u,4),c:enc(c,4),i:Buffer.from(E.encodeGltfBuffer(new Uint8Array(I.buffer),I.length,4,'TRIANGLES')).toString('base64'),...(m.meta?{meta:m.meta}:{})};
}
fs.writeFileSync(out,JSON.stringify(res));console.log(out,(fs.statSync(out).size/1024).toFixed(0)+' Ko',Object.entries(res.meshes).map(([k,m])=>k+':'+m.ni/3+'t/'+m.nv+'v').join(' '));
