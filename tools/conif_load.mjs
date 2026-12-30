// décode un assets/*.json en fichiers bruts pour les rendus de contrôle : node conif_load.mjs in.json outdir
import fs from 'fs';import {MeshoptDecoder as D} from 'meshoptimizer';await D.ready;const J=JSON.parse(fs.readFileSync(process.argv[2])),o=process.argv[3];const h={};
for(const [n,m] of Object.entries(J.meshes)){const dec=(s,c,st,mode)=>{const b=new Uint8Array(c*st);D.decodeGltfBuffer(b,c,st,Buffer.from(s,'base64'),mode);return b};
 fs.writeFileSync(`${o}/${n}.p`,dec(m.p,m.nv,8,'ATTRIBUTES'));fs.writeFileSync(`${o}/${n}.n`,dec(m.n,m.nv,4,'ATTRIBUTES'));fs.writeFileSync(`${o}/${n}.u`,dec(m.u,m.nv,4,'ATTRIBUTES'));fs.writeFileSync(`${o}/${n}.c`,dec(m.c,m.nv,4,'ATTRIBUTES'));fs.writeFileSync(`${o}/${n}.i`,dec(m.i,m.ni,4,'TRIANGLES'));h[n]={min:m.min,ext:m.ext,uvMin:m.uvMin,uvExt:m.uvExt}}
fs.writeFileSync(o+'/h.json',JSON.stringify(h));
