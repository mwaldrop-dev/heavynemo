import {chrome} from './cdp.mjs';import {spawn} from 'node:child_process';import {once} from 'node:events';
const [port,a,b,out]=process.argv.slice(2),c=await chrome(+port);await c.send('Page.navigate',{url:'http://127.0.0.1:8123/film.html'});await new Promise(r=>setTimeout(r,500));await c.ev('ready');
const f=spawn('ffmpeg',['-y','-v','error','-f','image2pipe','-c:v','mjpeg','-r','30','-i','-','-vf','scale=in_range=pc:out_range=tv:out_color_matrix=bt709,format=yuv420p','-c:v','libx264','-preset','medium','-crf','19','-threads','1','-g','60','-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709','-video_track_timescale','30000',out],{stdio:['pipe','inherit','inherit']});
await c.ev('seek('+(+a)+')');
for(let i=Math.round(a*30);i<Math.round(b*30);i++){await c.ev(`seek(${i/30});new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))`);if(!f.stdin.write(await c.shot(95)))await once(f.stdin,'drain')}
f.stdin.end();await once(f,'close');if(c.logs.length)console.log(c.logs);c.close();process.exit();
