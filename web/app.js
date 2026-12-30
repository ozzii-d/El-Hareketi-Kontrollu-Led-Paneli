import {createGame} from '/game.js';
import {requireName} from '/scoreboard.js';
import '/sound.js';

const $=s=>document.querySelector(s), video=$('video'), layer=$('canvas'), pen=layer.getContext('2d');
const btn=$('#start'), ip=$('#ip'), mode=$('#mode'), camera=$('#camera'), gpu=$('#gpu');
const net=$('#net'), hint=$('#hint'), lamps=[...document.querySelectorAll('#leds div')];
const OFF='00000';
let task=null, stream=null, links=[], active=false, session=0, frameId=0;
let current=OFF, candidate=OFF, since=0, seen=0, lastTime=-1, frames=0, tick=0, address='';
let lastPost=0, sent='', pending=false, hand=false;

function fingers(p){
  // Uzunluk ve açıları elin 3B koordinatlarında ölç. Sağ/sol el aynı kurala uyar.
  const vec=(a,b)=>[p[b].x-p[a].x,p[b].y-p[a].y,p[b].z-p[a].z];
  const dist=(a,b)=>Math.hypot(...vec(a,b));
  function straight(a,b,c){
    const u=vec(a,b),v=vec(b,c);
    return u.reduce((sum,n,i)=>sum+n*v[i],0)/(Math.hypot(...u)*Math.hypot(...v)+1e-10);
  }
  const palm=dist(5,17);
  const thumb=straight(2,3,4)>.64 && dist(4,17)>1.1*palm && dist(4,5)>.52*palm;
  const rest=[8,12,16,20].map(t=>straight(0,t-2,t)>.48 &&
    dist(0,t)>1.10*dist(0,t-2) && dist(t-3,t)>1.45*dist(t-3,t-2));
  return [thumb,...rest].map(Number).join('');
}
const playBtn=$('#play');
const game=createGame(showStatus,
  on=>playBtn.textContent=on?'Oyunu bitir':'Oyunu başlat');

function showStatus(stage,title,detail='',kind=''){
  $('#game').textContent=stage;
  const hud=$('#hud');
  hud.hidden=false;hud.className=kind;
  hud.querySelector('b').textContent=title;
  hud.querySelector('small').textContent=detail;
}
function paint(bits){
  lamps.forEach((lamp,i)=>lamp.classList.toggle('on',bits[i]==='1'));
}
function display(bits){
  current=bits;
  paint(bits);
}
function stable(points,now){
  if(!points){
    candidate=current; since=now;
    if(now-seen>380 && current!==OFF) display(OFF);
    return;
  }
  seen=now;
  const next=fingers(points);
  if(next!==candidate){candidate=next; since=now}
  if(now-since>=75 && current!==next) display(next);
}
function skeleton(points){
  const w=layer.width,h=layer.height;
  pen.clearRect(0,0,w,h);
  if(!points) return;
  pen.strokeStyle='#fafafa'; pen.lineWidth=2; pen.beginPath();
  for(const {start:a,end:b} of links){
    pen.moveTo(points[a].x*w,points[a].y*h); pen.lineTo(points[b].x*w,points[b].y*h);
  }
  pen.stroke();
  points.forEach((p,i)=>{
    pen.beginPath();pen.arc(p.x*w,p.y*h,i>0&&i%4===0?6:3,0,2*Math.PI);
    pen.fillStyle=i>0&&i%4===0&&current[i/4-1]==='1'?'#54ffc5':'#ffa956';pen.fill();
  });
}
async function post(now,bits){
  if(!address || pending || (bits===sent && now-lastPost<325)) return;
  const id=session;
  pending=true; lastPost=now; sent=bits;
  try{
    const response=await fetch('/state',{method:'POST',body:JSON.stringify({ip:address,bits:sent}),
      signal:AbortSignal.timeout(1250)});
    if(!response.ok) throw Error();
    const msg=await response.text();
    if(id===session){
      net.textContent=msg; net.className=/yanıt|HTTP/.test(msg)?'warn':'';
    }
  }catch(e){
    if(id===session){net.textContent='Python bağlantısını kontrol et';net.className='warn'}
  }finally{if(id===session)pending=false}
}
function stop(message='Kamera kapalı. Yeniden başlatabilirsin.'){
  game.stop();playBtn.disabled=true;$('#hud').hidden=true;
  $('#game').textContent='Oynamak için önce kamerayı aç.';
  active=false; session++; cancelAnimationFrame(frameId);
  if(address) navigator.sendBeacon('/state',JSON.stringify({ip:'',bits:OFF}));
  address='';pending=false;
  if(stream)stream.getTracks().forEach(t=>t.stop());
  stream=null;video.srcObject=null;
  try{task?.close()}catch(e){console.warn(e)}
  task=null;skeleton(null);display(OFF);
  btn.textContent='Kamerayı aç';btn.disabled=ip.disabled=camera.disabled=mode.disabled=false;
  hint.textContent=message;hint.hidden=false;
  $('#state').textContent='Kamera kapalı';$('#fps').textContent='0 FPS';
  net.textContent='Beklemede';net.className='';gpu.textContent='';
}
function loop(){
  if(!active)return;
  if(video.readyState>=2 && video.currentTime!==lastTime){
    lastTime=video.currentTime;
    const now=performance.now();
    try{
      const res=task.detectForVideo(video,now);
      hand=!!res.landmarks.length;
      stable(res.worldLandmarks[0],now); skeleton(res.landmarks[0]);
      $('#state').textContent=hand?'El algılandı · '+current.split('0').join('').length+' parmak açık':'El görünmüyor';
      frames++;
      if(now-tick>=1000){
        $('#fps').textContent=Math.round(frames*1000/(now-tick))+' FPS';tick=now;frames=0;
      }
      const out=game.update(current,now);
      paint(out);
      post(now,out);
    }catch(err){stop('El takibi kesildi. '+err.message+' · CPU seçeneğini de deneyebilirsin.');return}
  }
  frameId=requestAnimationFrame(loop);
}
async function fillCameras(){
  const chosen=camera.value;
  const devices=await navigator.mediaDevices.enumerateDevices();
  camera.replaceChildren(new Option('Varsayılan kamera',''));
  for(const d of devices.filter(d=>d.kind==='videoinput'&&d.deviceId)){
    camera.add(new Option(d.label||'Kamera '+camera.length,d.deviceId));
  }
  if([...camera.options].some(o=>o.value===chosen))camera.value=chosen;
}
async function start(){
  const host=ip.value.trim().replace(/^http:\/\//i,'').replace(/\/$/,'');
  if((ip.value.trim() && !host) || (host && (!/^(10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.)/.test(host) ||
      host.split('.').length!==4 || !host.split('.').every(x=>/^(0|[1-9]\d{0,2})$/.test(x)&&+x<256)))){
    hint.textContent='Sadece yerel IPv4 adresini yaz veya IP alanını boş bırak.';return;
  }
  const id=++session;
  btn.disabled=ip.disabled=camera.disabled=mode.disabled=true;
  hint.textContent='Kamera izni bekleniyor…';
  let phase='Kamera';
  try{
    const source=await navigator.mediaDevices.getUserMedia({audio:false,video:{
      width:{ideal:960},height:{ideal:540},frameRate:{ideal:30},
      ...(camera.value?{deviceId:{exact:camera.value}}:{facingMode:'user'})
    }});
    if(id!==session){source.getTracks().forEach(t=>t.stop());return}
    stream=source;
    stream.getVideoTracks()[0].onended=()=>{if(id===session)stop('Kamera bağlantısı kesildi.')};
    video.srcObject=stream;await video.play();if(id!==session)return;
    fillCameras().catch(()=>{});
    layer.width=video.videoWidth;layer.height=video.videoHeight;
    hint.textContent='El modeli yükleniyor…';phase='Model';
    const {FilesetResolver,HandLandmarker}=await import('/vision_bundle.mjs');
    const files=await FilesetResolver.forVisionTasks(location.origin+'/wasm');
    if(id!==session)return;
    links=HandLandmarker.HAND_CONNECTIONS;
    const options={baseOptions:{modelAssetPath:'/hand_landmarker.task',delegate:mode.value},
      runningMode:'VIDEO',numHands:1};
    let label='CPU · Yedek mod', is5070=false;
    if(mode.value==='GPU'){
      phase='GPU';
      const surface=document.createElement('canvas');
      const gl=surface.getContext('webgl2',{powerPreference:'high-performance',antialias:false});
      if(!gl)throw Error('WebGL 2 açılamadı.');
      surface.addEventListener('webglcontextlost',()=>{if(id===session)stop('GPU bağlantısı kesildi. Kamerayı tekrar aç.')});
      options.canvas=surface;
      const debug=gl.getExtension('WEBGL_debug_renderer_info');
      const name=debug?gl.getParameter(debug.UNMASKED_RENDERER_WEBGL):gl.getParameter(gl.RENDERER);
      is5070=/RTX\s*5070/i.test(name);
      label='WebGL 2 · '+name+(is5070?'':' · RTX 5070 doğrulanamadı. Windows grafik ayarlarında tarayıcıya yüksek performans ver.');
    }
    const detector=await HandLandmarker.createFromOptions(files,options);
    if(id!==session){detector.close();return}
    task=detector;gpu.textContent=label;gpu.className=is5070?'':'warn';
    hint.hidden=true;btn.disabled=false;btn.textContent='Durdur';playBtn.disabled=false;
    $('#game').textContent='Hazır, oyunu başlatabilirsin.';
    address=host;net.textContent=host?'Bağlanıyor':'Ön izleme';
    active=true;lastTime=-1;sent='';lastPost=0;
    candidate=OFF;since=seen=frames=0;tick=performance.now();loop();
  }catch(err){
    if(id!==session)return;
    const msg=phase==='Kamera'?'Kameraya izin ver, kamerayı kullanan diğer uygulamaları kapat ve doğru kamerayı seç.':
      phase==='GPU'?'Tarayıcıda grafik hızlandırmayı açıp yeniden başlat veya CPU seç.':'ZIP dosyasını tamamen çıkartıp tekrar aç.';
    stop(phase+' · '+msg+' ('+err.message+')');
  }
}
btn.onclick=()=>active?stop():start();
playBtn.onclick=()=>{
  if(game.running)game.stop();
  else if(requireName())game.start();
};
window.addEventListener('keydown',e=>{if(e.key==='Escape')stop()});
window.addEventListener('pagehide',()=>stop());
fillCameras().catch(()=>{});