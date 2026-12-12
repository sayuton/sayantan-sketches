"""Original synthesized SFX mixed over the music bed, from the timeline. python3 sfx.py timeline.json music.wav out.wav"""
import sys, json, wave, numpy as np
SR = 44100; tl = json.load(open(sys.argv[1]))
with wave.open(sys.argv[2]) as w:
    ch = w.getnchannels(); x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
mus = x.reshape(-1, ch) if ch > 1 else np.stack([x, x], 1)
n = len(mus); out = mus.copy(); rng = np.random.default_rng(7)
def add(t0, sig, g=1.0):
    i = int(t0 * SR)
    if i >= n or i < 0: return
    m = min(len(sig), n - i); out[i:i + m] += g * sig[:m, None]
def whoosh(d=0.35):
    t = np.arange(int(d * SR)) / SR; nz = rng.standard_normal(len(t)); y = np.zeros_like(nz); a = 0.02 + 0.35 * (t / d); acc = 0
    for i in range(len(nz)): acc += a[i] * (nz[i] - acc); y[i] = acc
    return y * np.sin(np.pi * t / d) ** 2 * 0.5
def pop(): t = np.arange(int(0.14 * SR)) / SR; return 0.5 * np.sin(2 * np.pi * (700 + 900 * np.exp(-t * 40)) * t) * np.exp(-t * 30)
def hit(): t = np.arange(int(0.5 * SR)) / SR; return 0.8 * np.sin(2 * np.pi * (45 + 80 * np.exp(-t * 25)) * t) * np.exp(-t * 7) + 0.15 * rng.standard_normal(len(t)) * np.exp(-t * 40)
def scratch():
    t = np.arange(int(0.45 * SR)) / SR; f = 300 + 900 * np.abs(np.sin(2 * np.pi * 3.2 * t)); ph = np.cumsum(f) / SR
    return 0.35 * np.sign(np.sin(2 * np.pi * ph)) * np.exp(-t * 3) * (0.6 + 0.4 * rng.standard_normal(len(t)) * 0.3)
def ding(): t = np.arange(int(0.6 * SR)) / SR; return 0.35 * np.exp(-t * 6) * (np.sin(2 * np.pi * 1568 * t) + 0.4 * np.sin(2 * np.pi * 3136 * t))
def riser(d=1.0): t = np.arange(int(d * SR)) / SR; return 0.18 * rng.standard_normal(len(t)) * (t / d) ** 2 + 0.12 * np.sin(2 * np.pi * (200 + 1200 * t / d) * t) * (t / d)
for i, at in enumerate(tl.get('hook', {}).get('at', [])): add(at, hit() if i else pop(), 0.9)
for sh in tl['shots'][1:]: add(sh['t0'] - 0.17, whoosh(), 0.8)
for e in tl.get('fx', []):
    if e['type'] == 'pop': add(e['t'], pop(), 0.9)
    if e['type'] == 'punch': add(e['t'], hit(), 0.5)
    if e['type'] == 'freeze': add(e['t'] - 0.9, riser(0.9), 0.6); add(e['t'], scratch(), 0.9)
    if e['type'] == 'shake': add(e['t'], hit(), 0.4)
if tl.get('end'): add(tl['end']['t0'], ding(), 0.8)
# duck the music under SFX slightly
out = out / max(1.0, np.abs(out).max() / 0.95)
with wave.open(sys.argv[3], 'wb') as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((out * 32767).astype(np.int16).tobytes())
print('ok')
