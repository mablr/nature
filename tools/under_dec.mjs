// decode assets/props/*.json -> dossier de binaires (controle). node under_dec.mjs out.json f1.json f2.json ...
import fs from 'fs';import {MeshoptDecoder as D} from 'meshoptimizer';await D.ready;
const [,,out,...fs_]=process.argv;const R={};
for(const f of fs_){const J=JSON.parse(fs.readFileSync(f));for(const [k,m] of Object.entries(J.meshes)){
 const dec=(s,n,st,mode)=>{const o=new Uint8Array(n*st);D.decodeGltfBuffer(o,n,st,Buffer.from(s,'base64'),mode);return o.buffer};
 const p=new Uint16Array(dec(m.p,m.nv,8,'ATTRIBUTES')),n=new Int8Array(dec(m.n,m.nv,4,'ATTRIBUTES')),u=new Uint16Array(dec(m.u,m.nv,4,'ATTRIBUTES')),c=new Uint8Array(dec(m.c,m.nv,4,'ATTRIBUTES')),i=new Uint32Array(dec(m.i,m.ni,4,'TRIANGLES'));
 const P=[],N=[],U=[],C=[];for(let j=0;j<m.nv;j++){for(let q=0;q<3;q++){P.push(m.min[q]+p[j*4+q]/65535*m.ext[q]);N.push(n[j*4+q]/127)}for(let q=0;q<2;q++)U.push(m.uvMin[q]+u[j*2+q]/65535*m.uvExt[q]);for(let q=0;q<4;q++)C.push(c[j*4+q]/255)}
 R[k]={pos:P,nor:N,uv:U,col:C,idx:[...i],meta:m.meta}}}
fs.writeFileSync(out,JSON.stringify(R));
