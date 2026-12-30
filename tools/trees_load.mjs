// decode assets/trees/<nom>.json publie -> raw/trees/pub/<maillage>.{p,n,u,c,i} (f32/u32) pour controle.  node tools/trees_load.mjs nom ...
import fs from 'fs';import {MeshoptDecoder as D} from 'meshoptimizer';await D.ready;const R=new URL('..',import.meta.url).pathname;
for(const f of process.argv.slice(2)){const J=JSON.parse(fs.readFileSync(`${R}assets/trees/${f}.json`));
 for(const [k,m] of Object.entries(J.meshes)){const dec=(s,n,st,mode)=>{const o=new Uint8Array(n*st);D.decodeGltfBuffer(o,n,st,Buffer.from(s,'base64'),mode);return o.buffer};
 const p=new Uint16Array(dec(m.p,m.nv,8,'ATTRIBUTES')),n=new Int8Array(dec(m.n,m.nv,4,'ATTRIBUTES')),u=new Uint16Array(dec(m.u,m.nv,4,'ATTRIBUTES')),c=new Uint8Array(dec(m.c,m.nv,4,'ATTRIBUTES')),i=new Uint8Array(dec(m.i,m.ni,4,'TRIANGLES'));
 const P=new Float32Array(m.nv*3),N=new Float32Array(m.nv*3),U=new Float32Array(m.nv*2),C=new Float32Array(m.nv*4);
 for(let j=0;j<m.nv;j++){for(let q=0;q<3;q++){P[j*3+q]=m.min[q]+p[j*4+q]/65535*m.ext[q];N[j*3+q]=n[j*4+q]/127}for(let q=0;q<2;q++)U[j*2+q]=m.uvMin[q]+u[j*2+q]/65535*m.uvExt[q];for(let q=0;q<4;q++)C[j*4+q]=c[j*4+q]/255}
 const w=(e,a)=>fs.writeFileSync(`${R}raw/trees/pub/${k}.${e}`,Buffer.from(a.buffer));w('p',P);w('n',N);w('u',U);w('c',C);w('i',i)}}
