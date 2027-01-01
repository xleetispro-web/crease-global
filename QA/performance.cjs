// Local preview only. Observe cold mobile render and short loopback load; no provider traffic.
const {chromium}=require('playwright-core');
const http=require('node:http'),url='http://127.0.0.1:'+(Number(process.env.QA_PORT)||18786)+'/';
const pctl=(a,p)=>a.slice().sort((a,b)=>a-b)[Math.min(a.length-1,Math.floor(p*a.length))];
(async()=>{
 const b=await chromium.launch({channel:process.env.QA_BROWSER||'msedge',headless:true});
 try{
 for(const latency of [0,180]){
   const p=await b.newPage({viewport:{width:390,height:844},isMobile:true});
   const session=await p.context().newCDPSession(p);
   await session.send('Network.enable');await session.send('Performance.enable');
   await session.send('Network.emulateNetworkConditions',{offline:false,latency,downloadThroughput:latency?187500:-1,uploadThroughput:latency?90000:-1});
   const t=performance.now();await p.goto(url);await p.locator('.fixture').first().waitFor();
   const ms=Math.round(performance.now()-t);
   const metrics=Object.fromEntries((await session.send('Performance.getMetrics')).metrics.map(x=>[x.name,x.value]));
   console.log({latency,firstFixtureMs:ms,heapMiB:+(metrics.JSHeapUsedSize/1048576).toFixed(2),browserTaskMs:Math.round(metrics.TaskDuration*1000),domNodes:metrics.Nodes});
   await p.close()
 }
 }finally{await b.close()}
 const samples=[],agent=new http.Agent({keepAlive:true,maxSockets:4});
 const begin=performance.now();
 await Promise.all(Array.from({length:4},async()=>{
   for(let i=0;i<15;i++){
     const t=performance.now();
     await new Promise((resolve,reject)=>{
       http.get(url+'guest/feed',{agent},r=>{
         if(r.statusCode!==200)reject(Error(String(r.statusCode)));
         r.resume();r.on('end',resolve)
       }).on('error',reject)
     });
     samples.push(Math.round(performance.now()-t))
   }
 }));
 console.log({requests:samples.length,clients:4,ms:Math.round(performance.now()-begin),median:pctl(samples,.5),p95:pctl(samples,.95)});
 agent.destroy()
})().catch(e=>{console.error(e.message);process.exitCode=1})
