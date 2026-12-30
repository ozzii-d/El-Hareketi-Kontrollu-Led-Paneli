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
    server.files = {url: (mime, (WEB / name).read_bytes())
                    for url, (name, mime) in PAGES.items()}
    server.files["/favicon.ico"] = ("image/x-icon", b"")
    server.files.update(files)
    server.panel = Panel()
    server.panel.start()
    return server


def main():
    try:
        server = make_server(8765)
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


WEB = ROOT / "web"
PAGES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/game.js": ("game.js", "text/javascript; charset=utf-8"),
    "/scoreboard.js": ("scoreboard.js", "text/javascript; charset=utf-8"),
    "/sound.js": ("sound.js", "text/javascript; charset=utf-8"),
}


if __name__ == "__main__":
    main()
