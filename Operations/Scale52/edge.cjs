'use strict';
// Optional visitor-only SSE shard. Behind a same-origin, rate limited HTTPS proxy on this machine.
// It never accepts a caller-supplied upstream, credentials or account requests.
const http=require('node:http'),https=require('node:https'),net=require('node:net');
function serve({origin,limit=5000,port=9276,localLab=false}){
 const target=new URL(origin);
 if(target.username||target.password||target.pathname!=='/'||target.search||target.hash||
    (localLab?target.protocol!=='http:'||target.hostname!=='127.0.0.1':target.protocol!=='https:'))throw Error('Invalid public origin');
 if(!Number.isSafeInteger(limit)||limit<1||limit>12000)throw Error('Invalid admission limit');
 const topics=new Map(),metrics={peers:0,dropped:0,sent:0,bytes:0,source:0,frames:0,rejected:0,peak:0};
 const last=new Map();
 function send(w,msg){
   if(w.destroyed||w.writableLength+msg.length>262144||w.writableNeedDrain){metrics.dropped++;w.destroy();return}
   metrics.bytes+=Buffer.byteLength(msg);metrics.sent++;w.write(msg)
 }
 function attach(k,t){
   metrics.source++;
   const h=localLab?http:https;
   const req=h.get(new URL('/guest/events?match='+k,target),{headers:{Origin:target.origin,Accept:'text/event-stream','Cache-Control':'no-store'}},response=>{
     if(response.statusCode!==200||!/^text\/event-stream\b/i.test(response.headers['content-type']||'')){response.destroy();t.stop();return}
     let buf='';
     response.setEncoding('utf8');
     response.on('data',chunk=>{
       buf+=chunk;
       if(buf.length>524288)return t.stop();
       let end;
       while((end=buf.indexOf('\n\n'))>=0){
         const frame=buf.slice(0,end);buf=buf.slice(end+2);
         if(frame.startsWith(':')){for(const w of t.clients)send(w,': ping\n\n');continue}
         if(/^retry: \d+$/.test(frame))continue;
         const m=frame.match(/^id: (\d+)\nevent: match52\ndata: ([^\r\n]+)$/);
         if(!m)return t.stop();
         try{
           const x=JSON.parse(m[2]);
           if(x.key!==k||!Number.isSafeInteger(x.cursor)||x.cursor!==Number(m[1])||!Number.isFinite(x.until)||!Number.isFinite(x.now)||
              x.until<=Date.now()/1000||x.now>x.until||x.now<Date.now()/1000-20)throw Error();
           let f=x.snapshot;
           if(!f){
             if(x.base!==t.cursor||x.cursor<=t.cursor)throw Error();
             f={...t.card,...x.set};for(const name of x.drop)delete f[name];
           }
           if(f.id!==k||f.forecast&&f.forecast.reference52!==f.revision52)throw Error();
           t.cursor=x.cursor;t.card=f;t.until=x.until;t.at=Date.now();
           t.full='id: '+x.cursor+'\nevent: match52\ndata: '+JSON.stringify({key:k,now:x.now,until:x.until,cursor:x.cursor,snapshot:f})+'\n\n';
           metrics.frames++;
           const wire=frame+'\n\n';
           for(const w of t.clients){
             send(w,w.started52?wire:t.full);w.started52=true
           }
         }catch{return t.stop()}
       }
     });
     response.on('error',t.stop).on('end',t.stop).on('close',t.stop);
   });
   t.req=req;req.setTimeout(21000,t.stop);req.on('error',t.stop)
 }
 const server=http.createServer((req,res)=>{
   const m=req.url.match(/^\/guest\/events\?match=([1-9]\d{0,14})$/),ip=req.headers['x-crease-peer'];
   function reject(status){metrics.rejected++;res.writeHead(status,{'Connection':'close'});res.end()}
   if(!m||req.method!=='GET'||req.headers.authorization||req.headers.cookie||
       req.headers.origin!==target.origin||req.headers.accept!=='text/event-stream'||!net.isIP(ip||''))return reject(403);
   const k=m[1];
   if(metrics.peers>=limit||(!topics.has(k)&&topics.size>=64)||(last.get(ip)||0)>=5)return reject(503);
   let t=topics.get(k);
   if(!t){
     t={clients:new Set(),stop:()=>{
       if(topics.get(k)!==t)return;
       topics.delete(k);t.req?.destroy();for(const w of t.clients)w.destroy()
     }};
     topics.set(k,t);attach(k,t)
   }
   last.set(ip,(last.get(ip)||0)+1);t.clients.add(res);
   metrics.peers++;metrics.peak=Math.max(metrics.peers,metrics.peak);
   res.on('close',()=>{
     t.clients.delete(res);metrics.peers--;
     if(last.get(ip)<=1)last.delete(ip);else last.set(ip,last.get(ip)-1);
     if(!t.clients.size)t.stop()
   });
   res.on('error',()=>res.destroy());
   res.writeHead(200,{'Content-Type':'text/event-stream','Cache-Control':'no-store','X-Content-Type-Options':'nosniff','X-Accel-Buffering':'no'});
   send(res,'retry: 8000\n\n');
   // Late joiners already got a fresh HTTP snapshot. Never serve a stale authorization from memory.
   if(t.full&&Date.now()-t.at<500&&Date.now()/1000<t.until){send(res,t.full);res.started52=true}
 });
 server.headersTimeout=6000;server.maxConnections=limit+32;
 const timer=setInterval(()=>{for(const t of topics.values())if(t.until&&t.until<=Date.now()/1000)t.stop()},500);timer.unref();
 server.listen(port,'127.0.0.1',2048);
 return {server,metrics,close(){clearInterval(timer);for(const t of topics.values())t.stop();server.close()}}
}
module.exports={serve};
if(require.main===module)serve({origin:process.env.CREASE_PUBLIC_ORIGIN,limit:Number(process.env.CREASE_EDGE_LIMIT||5000),port:Number(process.env.CREASE_EDGE_PORT||9276)});
