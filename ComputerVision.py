# -*- coding: utf-8 -*-
"""El hareketi ile 5 LED. Python 3.9+ ve güncel Chrome / Edge.
Çalıştırın: py ComputerVision.py
ZIP ile çevrimdışı çalışır. Tek başına ilk açılışta MediaPipe dosyalarını alır.
"""
import hashlib
import http.client
import ipaddress
import json
import re
import threading
import time
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CDN = "https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@1.4.0/"
MODEL = "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task"
HASHES = {
    "hand_landmarker.task": "fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1",
    "vision_bundle.mjs": "17897aaa970254b67480e15e574a07eefff881b837e64e686e0b09ccd1db80e6",
    "wasm/vision_wasm_internal.js": "6923fb81cd329cc178bf6431810b075a5318ed82d4727ed0c14b99b4657159bb",
    "wasm/vision_wasm_internal.wasm": "f576c8eb51efd419e700b13c5802cfb9df1d150e1ada442a73eb1194bb2683e3",
}
FINGERS = ("thumb", "index", "middle", "ring", "pinky")
OFF = "00000"


def assets():
    result = {}
    for name, digest in HASHES.items():
        path = ROOT / "assets" / name
        data = None
        for file in (ROOT / name, path):
            if file.is_file():
                blob = file.read_bytes()
                if hashlib.sha256(blob).hexdigest() == digest:
                    data = blob
                    break
        if data is None:
            print("Indiriliyor:", name, flush=True)
            url = MODEL if name.endswith(".task") else CDN + name
            with urllib.request.urlopen(url, timeout=55) as response:
                data = response.read(25_000_000)
            if hashlib.sha256(data).hexdigest() != digest:
                raise ValueError("Dosya dogrulanamadi: " + name)
            try:
                path.parent.mkdir(parents=True, exist_ok=True)
                if not path.exists():
                    path.write_bytes(data)
            except OSError:
                pass  # Salt okunur dizinde de bellekteki kopyayı kullan.
        mime = {".task": "application/octet-stream", ".wasm": "application/wasm"}
        result["/" + name] = (mime.get(path.suffix, "text/javascript"), data)
    return result


def valid_ip(value):
    ip = ipaddress.IPv4Address(value)
    return any(ip in ipaddress.ip_network(cidr) for cidr in
               ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))


def send(ip, index, bit):
    # Arduino_WebServer.ino her parmak için ayrı bir HTTP GET bekliyor.
    conn = http.client.HTTPConnection(ip, 80, timeout=0.45)
    try:
        mode = "on" if bit == "1" else "off"
        conn.request("GET", f"/led/{FINGERS[index]}/{mode}", headers={"Connection": "close"})
        reply = conn.getresponse()
        if reply.status != 200:
            raise OSError(f"HTTP {reply.status}")
    finally:
        conn.close()


class Panel(threading.Thread):
    """Bekleyen eski kareleri biriktirme. Yalnızca son hedefi uygula."""
    def __init__(self):
        super().__init__(daemon=True)
        self.lock = threading.Lock()
        self.change = threading.Event()
        self.target = ("", OFF, 0)
        self.status = "Bekleniyor"
        self.done = False

    def update(self, ip, bits):
        with self.lock:
            if self.done:
                return "Durduruldu"
            if self.target[0] != ip:
                self.status = "Bağlanıyor" if ip else "Ön izleme"
            self.target = (ip, bits, time.monotonic())
            self.change.set()
            return self.status

    def close(self):
        with self.lock:
            self.done = True
            self.change.set()
        self.join(3)

    def run(self):
        host, known = "", [None] * 5
        retry = 0
        while True:
            self.change.wait(0.08)
            self.change.clear()
            with self.lock:
                ip, bits, last = self.target
                closing = self.done
            if closing:
                ip = ""
            if host != ip:
                if host:
                    for i, old in enumerate(known):
                        if old != "0":
                            try:
                                send(host, i, "0")
                            except (OSError, http.client.HTTPException):
                                pass
                host, known, retry = ip, [None] * 5, 0
            if closing:
                return
            now = time.monotonic()
            if not host or now < retry:
                continue
            stale = now - last > 1.6
            if stale:
                bits = OFF
            # Her yanıttan sonra hedefi yeniden oku. Hatalı komutu onaylanmış sayma.
            for i, bit in enumerate(bits):
                if known[i] == bit:
                    continue
                try:
                    send(host, i, bit)
                    known[i] = bit
                    self.status = "Güncelleniyor"
                    self.change.set()
                except (OSError, http.client.HTTPException) as exc:
                    known = [None] * 5
                    self.status = "ESP32 yanıt vermedi · IP ve Wi-Fi'ı kontrol et"
                    if str(exc).startswith("HTTP "):
                        self.status = f"ESP32 · {exc} · Arduino kodunu kontrol et"
                    retry = time.monotonic() + 0.8
                break
            else:
                self.status = "LED'ler kapalı" if stale else "ESP32 bağlı"


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, mime, body):
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.headers.get("Host") != self.server.host or self.path not in self.server.files:
            return self.send_error(404)
        self.reply(*self.server.files[self.path])

    def do_POST(self):
        if (self.path != "/state" or self.headers.get("Host") != self.server.host
                or self.headers.get("Origin") != "http://" + self.server.host):
            return self.send_error(403)
        try:
            n = int(self.headers["Content-Length"])
            if not 0 < n < 256:
                raise ValueError
            obj = json.loads(self.rfile.read(n))
            ip, bits = obj["ip"], obj["bits"]
            if not isinstance(ip, str) or (ip and not valid_ip(ip)) or not re.fullmatch("[01]{5}", bits):
                raise ValueError
        except (TypeError, KeyError, ValueError):
            return self.send_error(400)
        status = self.server.panel.update(ip, bits)
        self.reply("text/plain; charset=utf-8", status.encode())


def make_server(port=0):
    files = assets()
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.host = "127.0.0.1:" + str(server.server_port)
    server.files = {"/": ("text/html; charset=utf-8", PAGE.encode()),
                    "/favicon.ico": ("image/x-icon", b""), **files}
    server.panel = Panel()
    server.panel.start()
    return server


def main():
    try:
        server = make_server()
    except (OSError, ValueError, http.client.HTTPException) as exc:
        print("Model veya MediaPipe dosyalari acilamadi:", exc)
        print("Interneti kontrol edin veya ZIP paketini tamamen cikartin.")
        return
    with server:
        url = "http://" + server.host + "/"
        print("Chrome / Edge:", url, flush=True)
        print("Bu pencere acik kalsin. Cikis: Ctrl+C", flush=True)
        try:
            webbrowser.open(url)
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.panel.close()


PAGE = r"""
<!doctype html>
<html lang="tr">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>El takibi · LED paneli</title>
<style>
*{box-sizing:border-box}
body{margin:0;background:#09121b;color:#f4f8ff;font:16px/1.48 "Segoe UI",sans-serif}
main{max-width:1000px;margin:4vh auto;padding:0 20px}
header,.row,.foot{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
h1{font-size:clamp(24px,4vw,36px);margin:0;letter-spacing:-1px}
small,label,.foot,#gpu{color:#acc1d4;font-size:14px}
.row{margin:20px 0;align-items:end}
label{flex:1;min-width:145px}input,select,button{display:block;width:100%;margin-top:5px;
font:inherit;font-size:16px;height:44px;border:1px solid #385167;color:white;
border-radius:9px;background:#132433;padding:0 12px;text-overflow:ellipsis}
button{background:#5fe8bd;color:#07281f;font-weight:700;cursor:pointer;border:0;width:auto;padding:0 22px}
button:disabled{opacity:.6;cursor:wait}
#stage{position:relative;background:#03090e;overflow:hidden;border:1px solid #29445a;
border-radius:14px;aspect-ratio:16/9;display:grid;place-items:center}
video,canvas{position:absolute;width:100%;height:100%;object-fit:contain;transform:scaleX(-1)}
#hint{position:relative;color:#bcd2e3;padding:22px;max-width:560px;text-align:center}
#leds{display:grid;grid-template-columns:repeat(5,1fr);gap:8px;margin:12px 0}
#leds div{text-align:center;background:#132433;border:1px solid #263e51;border-radius:10px;
padding:12px 0;color:#b8cbd7;font-size:clamp(11px,2vw,16px)}
#leds div:before{content:"";display:block;border-radius:50%;width:13px;height:13px;
margin:0 auto 6px;background:#43596e}
#leds .on{color:#abffe6;border-color:#42bf9b}
#leds .on:before{background:#58ffcb;box-shadow:0 0 14px #3ef5c3}
#gpu{margin:12px 0}#net{color:#63dfc4}#net.warn,#gpu.warn{color:#ffc87d}
</style>
<main>
<header><div><small>BLM3007 &nbsp; / &nbsp; ESP32</small><h1>El hareketiyle LED kontrolü</h1></div>
<strong id="net" role="status">Ön izleme</strong></header>
<div class="row">
<label>ESP32 IP · isteğe bağlı<input id="ip" inputmode="decimal" placeholder="Örn. 192.168.137.123"></label>
<label>Kamera<select id="camera"><option value="">Varsayılan kamera</option></select></label>
<label>İşlem birimi<select id="mode"><option value="GPU">GPU · WebGL 2</option><option value="CPU">CPU · Yedek</option></select></label>
<button id="start">Kamerayı aç</button>
</div>
<div id="stage"><video muted playsinline></video><canvas></canvas>
<div id="hint">Önce IP alanını boş bırakarak kamerayı dene. LED kontrolü için seri monitördeki ESP32 adresini gir.</div></div>
<div id="leds"><div>Başparmak</div><div>İşaret</div><div>Orta</div><div>Yüzük</div><div>Serçe</div></div>
<div class="foot"><span id="state">Kamera kapalı</span><span id="fps">0 FPS</span></div>
<div id="gpu"></div>
</main>
<script type="module">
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
function display(bits){
  current=bits;
  lamps.forEach((lamp,i)=>lamp.classList.toggle('on',bits[i]==='1'));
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
async function post(now){
  if(!address || pending || (current===sent && now-lastPost<325)) return;
  const id=session;
  pending=true; lastPost=now; sent=current;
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
      post(now);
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
    hint.hidden=true;btn.disabled=false;btn.textContent='Durdur';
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
window.addEventListener('keydown',e=>{if(e.key==='Escape')stop()});
window.addEventListener('pagehide',()=>stop());
fillCameras().catch(()=>{});
</script>
</html>
"""

if __name__ == "__main__":
    main()
