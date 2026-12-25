'use strict';
// Loopback only. No API, real fixture, credentials, public socket, proxy or TLS.
const {fork}=require('node:child_process'),net=require('node:net'),http=require('node:http'),os=require('node:os');
const [role,num,idx]=process.argv.slice(2), sleep=ms=>new Promise(r=>setTimeout(r,ms));
const ip='127.0.0.1',chunk=5000, rounds=process.env.CREASE_SSE_SOAK==='1'?45:6;
function point(){return {rss:Math.ceil(process.memoryUsage.rss()/1048576),cpu:Math.round((process.cpuUsage().user+process.cpuUsage().system)/1000)}}
function guard(){process.on('disconnect',()=>process.exit());process.on('uncaughtException',e=>{process.send({fatal:e.message});process.exitCode=1})}
if(role==='edge'){
 guard();
 const {serve}=require('./edge.cjs'),e=serve({origin:'http://127.0.0.1:'+num,port:0,limit:chunk,localLab:true});
 e.server.on('listening',()=>process.send({port:e.server.address().port}));
 process.on('message',()=>process.send({edge:{...e.metrics,...point()}}))
}else if(role==='client'){
 guard();
 const sockets=[],expected=Number(idx),lat=[];let connected=0,errors=0,miss=0,reorder=0,done=0,ready=0,bytes=0,stale=0;
 const topics=new Map();
 async function connect(opts){
   for(let i=0;i<expected;i++){
     const id=String(101+i%2),source='127.0.'+(opts.shard+1)+'.'+(opts.step+1);
     const s=net.connect({host:ip,port:Number(num),localAddress:source},()=>{
       s.write('GET /guest/events?match='+id+' HTTP/1.1\r\nHost: localhost\r\nOrigin: http://127.0.0.1:'+opts.origin+
       '\r\nX-Crease-Peer: 2001:db8:'+opts.shard+'::'+(i+1).toString(16)+'\r\nAccept: text/event-stream\r\n\r\n');
     });
     sockets.push(s);
     let buf='',opened=false,prior=0;
     s.on('data',data=>{
       bytes+=data.length;buf+=data.toString();
       if(!opened){
         let n=buf.indexOf('\r\n\r\n');if(n<0)return;
         if(!buf.startsWith('HTTP/1.1 200')){errors++;s.destroy();return}
         opened=true;connected++;buf=buf.slice(n+4);
       }
       let j;
       while((j=buf.indexOf('\n\n'))>=0){
         const msg=buf.slice(0,j);buf=buf.slice(j+2);
         const m=msg.match(/data: (\{[^\n]+\})/);if(!m)continue;
         const x=JSON.parse(m[1]);
         if(x.key!==id||x.base&&x.base!==prior)miss++;
         if(x.cursor<=prior)reorder++;
         if(x.cursor===2)ready++;
         if(x.cursor>2){
           if(x.cursor!==prior+1)miss++;
           const delta=Date.now()-Math.round(x.now*1000);
           lat.push(delta);if(delta>2000)stale++;
           if(x.cursor===rounds+2)done++
         }
         prior=x.cursor
       }
     }).on('error',()=>errors++).on('close',()=>{if(opened)connected--});
     if(i%40===39)await sleep(12);
   }
 }
 process.on('message',args=>{
   if(args.start)return void connect(args);
   if(args.finish)return process.send({final:{...point(),connected,errors,miss,reorder,ready,stale,done,bytes,lat}});
   process.send({client:{connected,errors,ready,done}})
 })
}else{
 const count=Number(role),step=[100,1000,10000,100000].indexOf(count);
 if(step<0)throw Error('Choose 100, 1000, 10000 or 100000');
 const children=[],peers=new Map(),shards=Math.ceil(count/chunk);
 let upstream=0,peakHost=0,peakMem=0,stopped=false,seq=1;
 function halt(reason){if(stopped)return;stopped=true;console.log(JSON.stringify({count,stopped:reason,upstream,peakHost,peakMem}));process.exit(1)}
 const until=setTimeout(()=>halt('timeout'),130000);
 function spawn(...a){
   const c=fork(__filename,a.map(String),{stdio:['ignore','inherit','inherit','ipc']});
   children.push(c);c.on('message',m=>{if(m.fatal)halt(m.fatal)});
   c.on('exit',()=>halt('generator or shard exited early'));return c
 }
 const get=(c,k,arg)=>new Promise(r=>{c.once('message',m=>r(m[k]));if(arg)c.send(arg)});
 function packet(k,seq){
   const label='Synthetic replay '+k;
   const base={id:k,title:label,received:Date.now()/1000,periods:[{team:'A',wickets:2,runs:40+seq,overs:'6.'+(seq%6)}],revision52:'demo-'+seq};
   const diff=seq<=2?{snapshot:{...base,summary:'x'.repeat(650)}}:{base:seq-1,set:base,drop:[]};
   const payload={key:k,cursor:seq,now:Date.now()/1000,until:Date.now()/1000+300,...diff};
   return 'id: '+seq+'\nevent: match52\ndata: '+JSON.stringify(payload)+'\n\n'
 }
 const origin=http.createServer((req,res)=>{
   const k=req.url.split('=')[1];upstream++;
   peers.set(res,k);res.on('close',()=>peers.delete(res));res.setHeader('Content-Type','text/event-stream');res.write(packet(k,1))
 });
 const cpu=()=>os.cpus().reduce((a,c)=>[a[0]+c.times.idle,a[1]+Object.values(c.times).reduce((p,v)=>p+v,0)],[0,0]);
 let prev=cpu(),high=0;
 setInterval(()=>{
   const a=cpu(),load=Math.round(100*(1-(a[0]-prev[0])/(a[1]-prev[1])));prev=a;
   peakHost=Math.max(peakHost,load);peakMem=Math.max(peakMem,Math.ceil((os.totalmem()-os.freemem())/1048576));
   high=load>83?high+1:0;
   if(high>=3||os.freemem()<6*1024**3)halt('host guard')
 },1000);
 origin.listen(0,ip,async()=>{
  const port=origin.address().port,t=Date.now(),clients=[],edges=[];
  for(let j=0;j<shards;j++){
    const e=spawn('edge',port);edges.push(e);
    const p=await get(e,'port'),c=spawn('client',p,Math.min(count,chunk));clients.push(c);
    c.send({start:true,shard:j,origin:port,step});await sleep(150)
  }
  async function waitFor(field){
   const ts=Date.now();
   for(;;){
     const status=await Promise.all(clients.map(c=>get(c,'client',{check:true})));
     if(status.some(x=>x.errors))halt('socket errors '+JSON.stringify(status));
     if(status.reduce((n,x)=>n+x[field],0)===count)return;
     if(Date.now()-ts>20000)halt('deadline '+field+' '+JSON.stringify(status));
     await sleep(150)
   }
  }
  await waitFor('connected');
  function tick(){seq++;for(const [w,k] of peers)w.write(packet(k,seq))}
  tick();await waitFor('ready');const begin=Date.now();
  const before=await Promise.all(edges.map(c=>get(c,'edge',{})));
  for(let i=0;i<rounds;i++){await sleep(2000);tick()}
  await waitFor('done');const seconds=(Date.now()-begin)/1000;
  const after=await Promise.all(edges.map(c=>get(c,'edge',{}))),cl=await Promise.all(clients.map(c=>get(c,'final',{finish:true})));
  const sum=(arr,k)=>arr.reduce((a,b)=>a+b[k],0),lat=cl.flatMap(x=>x.lat).sort((a,b)=>a-b);
  if(sum(cl,'connected')!==count||lat.length!==count*rounds)halt('incomplete fan-out');
  const result={count,lab:'loopback TCP SSE • two synthetic matches • no TLS or API',updates:rounds,shards,seconds,ramp_ms:begin-t,
    upstream,active:sum(cl,'connected'),observed:lat.length,latency_ms:[.5,.95,.99].map(p=>lat[Math.ceil(lat.length*p)-1]),
    miss:sum(cl,'miss'),reorder:sum(cl,'reorder'),over_2s:sum(cl,'stale'),dropped:sum(after,'dropped'),errors:sum(cl,'errors'),
    edge_mib:sum(after,'rss'),clients_mib:sum(cl,'rss'),edge_cpu_cores:(sum(after,'cpu')-sum(before,'cpu'))/(1000*seconds),
    peakHost,peakMem,body_bytes:sum(after,'bytes')-sum(before,'bytes'),tcp_payload_incl_setup:sum(cl,'bytes')};
  stopped=true;console.log(JSON.stringify(result));
  process.exit(result.miss||result.reorder||result.errors||result.dropped||result.observed!==6*count||result.active!==count||upstream!==2*shards?1:0);
 })
}
