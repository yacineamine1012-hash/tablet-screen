# -*- coding: utf-8 -*-
"""
Tablet screen: show the PC screen on an Android 4 tablet browser, with touch control.
Install:  pip install mss pillow pynput
Run:      python tablet_screen.py            (options: --monitor 2 --quality 50 --width 1280)
"""
import argparse, io, random, socket, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

try:  # Windows: use real pixels so touches land in the right place
    import ctypes
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    pass

import mss
from PIL import Image
from pynput.mouse import Button, Controller

p = argparse.ArgumentParser()
p.add_argument("--monitor", type=int, default=1)
p.add_argument("--quality", type=int, default=50)
p.add_argument("--width", type=int, default=1280)
p.add_argument("--port", type=int, default=8000)
args = p.parse_args()

PIN = "%06d" % random.SystemRandom().randrange(10**6)
mouse = Controller()
local = threading.local()
failures = 0

# ES5 only, so the old Android 4 browser can run it.
PAGE = """<!DOCTYPE html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,user-scalable=no">
<style>html,body{margin:0;height:100%;background:#000;overflow:hidden}
img{display:block;width:100%;height:100%}</style></head><body><img id="s">
<script>
var k=location.search.split('k=')[1], s=document.getElementById('s'), last=0;
function next(){var i=new Image();
 i.onload=function(){s.src=i.src;setTimeout(next,5);};
 i.onerror=function(){setTimeout(next,1000);};
 i.src='/f?k='+k+'&n='+new Date().getTime();}
function send(a,e){var t=e.changedTouches[0];
 new Image().src='/t?k='+k+'&a='+a+'&x='+(t.clientX/window.innerWidth)+
 '&y='+(t.clientY/window.innerHeight)+'&n='+new Date().getTime();}
s.addEventListener('touchstart',function(e){e.preventDefault();send('down',e);},false);
s.addEventListener('touchmove',function(e){e.preventDefault();
 var n=new Date().getTime(); if(n-last>40){last=n;send('move',e);}},false);
s.addEventListener('touchend',function(e){e.preventDefault();send('up',e);},false);
next();
</script></body></html>"""


def grabber():
    if not hasattr(local, "sct"):
        local.sct = mss.mss()
    return local.sct


def frame():
    sct = grabber()
    shot = sct.grab(sct.monitors[args.monitor])
    img = Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")
    if img.width > args.width:
        img = img.resize((args.width, img.height * args.width // img.width), Image.BILINEAR)
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=args.quality)
    return buf.getvalue()


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"  # keep connections open = less delay

    def reply(self, code, body=b"", ctype="text/plain"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        global failures
        url = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(url.query).items()}
        if failures >= 20:
            return self.reply(403)
        if q.get("k") != PIN:
            if "k" in q:
                failures += 1
            return self.reply(403, b"Wrong PIN")
        if url.path == "/":
            self.reply(200, PAGE.encode(), "text/html; charset=utf-8")
        elif url.path == "/f":
            self.reply(200, frame(), "image/jpeg")
        elif url.path == "/t":
            m = grabber().monitors[args.monitor]
            x = min(max(float(q["x"]), 0), 1)
            y = min(max(float(q["y"]), 0), 1)
            mouse.position = (m["left"] + int(x * (m["width"] - 1)),
                              m["top"] + int(y * (m["height"] - 1)))
            if q["a"] == "down":
                mouse.press(Button.left)
            elif q["a"] == "up":
                mouse.release(Button.left)
            self.reply(200)
        else:
            self.reply(404)

    def log_message(self, *a):
        pass


def addresses():
    ips = socket.gethostbyname_ex(socket.gethostname())[2]
    return [ip for ip in ips if not ip.startswith("127.")]


print("Open one of these on the tablet:")
for ip in addresses():
    print("  http://%s:%d/?k=%s" % (ip, args.port, PIN))
ThreadingHTTPServer(("0.0.0.0", args.port), Handler).serve_forever()
