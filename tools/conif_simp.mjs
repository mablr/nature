// node conif_simp.mjs dir  : lit pos.f32 (3) uv.f32 (2) nor.f32(3) idx.u32, args.json {targets:[tris],flags,wuv,wnor} -> out<i>.u32
import fs from 'fs';import {MeshoptSimplifier as S} from 'meshoptimizer';await S.ready;
const d=process.argv[2]+'/',A=JSON.parse(fs.readFileSync(d+'args.json'));const f=(n,T)=>{const b=fs.readFileSync(d+n);return new T(b.buffer.slice(b.byteOffset,b.byteOffset+b.length))};
const P=f('pos.f32',Float32Array),U=f('uv.f32',Float32Array),N=f('nor.f32',Float32Array);let I=f('idx.u32',Uint32Array);const n=P.length/3,a=new Float32Array(n*5);
for(let i=0;i<n;i++){a[i*5]=U[i*2];a[i*5+1]=U[i*2+1];for(let k=0;k<3;k++)a[i*5+2+k]=N[i*3+k]}
A.targets.forEach((t,i)=>{const fl=A.flags[i]||[];let [J,e]=S.simplifyWithAttributes(I,P,3,a,5,[A.wuv,A.wuv,A.wnor,A.wnor,A.wnor],null,t*3,1,fl);
 console.log(t,'->',J.length/3,'err',e.toFixed(4));fs.writeFileSync(d+`out${i}.u32`,Buffer.from(J.buffer,J.byteOffset,J.byteLength));if(A.chain)I=J;});
