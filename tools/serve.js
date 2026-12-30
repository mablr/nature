// serveur statique : node tools/serve.js [port]
const http=require('http'),fs=require('fs'),path=require('path');const root=path.join(__dirname,'..');
const T={html:'text/html',js:'text/javascript',mjs:'text/javascript',json:'application/json',wasm:'application/wasm',mp3:'audio/mpeg',png:'image/png',jpg:'image/jpeg',webp:'image/webp'};
http.createServer((q,r)=>{let p=path.join(root,decodeURIComponent(q.url.split('?')[0]));if(p.endsWith('/'))p+='index.html';
 fs.readFile(p,(e,d)=>{if(e){r.writeHead(404);return r.end()}r.writeHead(200,{'content-type':T[p.split('.').pop()]||'application/octet-stream','cache-control':'no-store'});r.end(d)})}).listen(+process.argv[2]||8123,'127.0.0.1');
