"""Render a timeline to a 1080x1920 reel.  python3 build.py timeline.json out.mp4 [--audio mix.wav] [--preview f1,f2]"""
import sys, json, os, base64, threading, http.server, socketserver, functools, subprocess, time
from playwright.sync_api import sync_playwright
HERE = os.path.dirname(os.path.abspath(__file__)); FPS = 30
tl = json.load(open(sys.argv[1], encoding="utf-8")); out = os.path.abspath(sys.argv[2])
arg = lambda k: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else None
prev = [int(x) for x in arg("--preview").split(",")] if arg("--preview") else None
audio = arg("--audio")
nf = int(max(s["t1"] for s in tl["shots"]) * FPS)
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
Hd = functools.partial(Quiet, directory=HERE)
httpd = socketserver.TCPServer(("127.0.0.1", 0), Hd); port = httpd.server_address[1]
threading.Thread(target=httpd.serve_forever, daemon=True).start()
names = [os.path.splitext(f)[0] for f in os.listdir(os.path.join(HERE, "sprites")) if f.endswith(".png")]
with sync_playwright() as p:
    br = p.chromium.launch(); pg = br.new_page(viewport={"width": 1080, "height": 1920})
    pg.on("pageerror", lambda e: print("[pageerror]", e))
    pg.goto(f"http://127.0.0.1:{port}/scene.html"); pg.wait_for_function("window.ready === true", timeout=60000)
    print("sprites loaded:", pg.evaluate("([tl, n]) => window.setup(tl, n)", [tl, names]))
    if prev:
        for f in prev:
            open(os.path.join(os.path.dirname(out), f"preview_{f}.jpg"), "wb").write(base64.b64decode(pg.evaluate(f"window.renderFrame({f})").split(",")[1]))
        sys.exit(0)
    tmp = out + ".v.mp4"
    ff = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "image2pipe", "-framerate", str(FPS), "-c:v", "mjpeg", "-i", "-",
                           "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
    t0 = time.time()
    for f in range(nf):
        ff.stdin.write(base64.b64decode(pg.evaluate(f"window.renderFrame({f})").split(",")[1]))
        if f % 300 == 0: print(f"frame {f}/{nf} {time.time()-t0:.0f}s", flush=True)
    ff.stdin.close(); ff.wait(); br.close()
if audio:
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", tmp, "-i", audio, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                    "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "48000", "-c:a", "aac", "-b:a", "192k", "-shortest",
                    "-movflags", "+faststart", out], check=True); os.remove(tmp)
else:
    os.replace(tmp, out)
print("done", out)
