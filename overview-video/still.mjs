import {chrome} from './cdp.mjs';import fs from 'node:fs';
const dir=process.argv[2];fs.mkdirSync(dir,{recursive:true});const ts=process.argv.slice(3).map(Number),c=await chrome(9310);await c.send('Page.navigate',{url:'http://127.0.0.1:8123/film.html'});
await new Promise(r=>setTimeout(r,500));const tot=await c.ev('ready');console.log('total',tot,await c.ev('JSON.stringify(STARTS.map(s=>[s.n,s.a]))'));
for(const t of ts){await c.ev(`seek(${t})`);await c.ev('new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))');fs.writeFileSync(`${dir}/${String(t).padStart(6,'0')}.jpg`,await c.shot(85))}
console.log(c.logs);c.close();process.exit()
