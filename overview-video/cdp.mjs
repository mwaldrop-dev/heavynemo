import {spawn} from 'node:child_process';import {mkdtempSync} from 'node:fs';
export async function chrome(port,w=1920,h=1080,dark=true){
  const p=spawn('google-chrome',['--headless=new','--no-sandbox','--hide-scrollbars','--disable-gpu-vsync','--force-device-scale-factor=1',`--remote-debugging-port=${port}`,`--user-data-dir=${mkdtempSync('/tmp/chr')}`,`--window-size=${w},${h}`,'--no-proxy-server','about:blank'],{stdio:'ignore'});
  let t;for(let i=0;i<100;i++){try{t=(await(await fetch(`http://127.0.0.1:${port}/json`)).json()).find(x=>x.type==='page');if(t)break}catch{}await new Promise(r=>setTimeout(r,100))}
  const ws=new WebSocket(t.webSocketDebuggerUrl);await new Promise(r=>ws.onopen=r);let n=0;const q=new Map,logs=[];
  ws.onmessage=e=>{const m=JSON.parse(e.data);if(m.id){const[a,b]=q.get(m.id);q.delete(m.id);m.error?b(new Error(m.error.message)):a(m.result)}else if(m.method==='Runtime.exceptionThrown')logs.push(m.params.exceptionDetails.exception?.description)};
  const send=(method,params={})=>new Promise((a,b)=>{q.set(++n,[a,b]);ws.send(JSON.stringify({id:n,method,params}))});
  await send('Page.enable');await send('Runtime.enable');await send('Emulation.setDeviceMetricsOverride',{width:w,height:h,deviceScaleFactor:1,mobile:false});
  await send('Emulation.setEmulatedMedia',{features:[{name:'prefers-color-scheme',value:dark?'dark':'light'}]});
  const ev=async x=>{const r=await send('Runtime.evaluate',{expression:x,awaitPromise:true,returnByValue:true});if(r.exceptionDetails)throw new Error(r.exceptionDetails.exception?.description||'eval');return r.result.value};
  const shot=async(q=90)=>Buffer.from((await send('Page.captureScreenshot',{format:'jpeg',quality:q,optimizeForSpeed:true})).data,'base64');
  return{send,ev,shot,logs,close:()=>p.kill()};
}
export const wait=ms=>new Promise(r=>setTimeout(r,ms));
