"""Soft lo-fi bed for comedy sketches (original, procedural, no copyright). python3 music.py seconds out.wav [buzz_t] [callend_t]"""
import sys, wave, numpy as np
SR = 44100; dur = float(sys.argv[1]); out = sys.argv[2]
buzz = float(sys.argv[3]) if len(sys.argv) > 3 else None; cend = float(sys.argv[4]) if len(sys.argv) > 4 else None
buzz = None if buzz is not None and buzz < 0 else buzz; cend = None if cend is not None and cend < 0 else cend
rng = np.random.default_rng(3); n = int(dur * SR); t = np.arange(n) / SR
L = np.zeros(n); R = np.zeros(n)
bpm = 84; beat = 60 / bpm; f = lambda m: 440 * 2 ** ((m - 69) / 12)
def add(buf, t0, sig, g=1.0):
    i = int(t0 * SR)
    if i >= n: return
    buf[i:i + len(sig)] += g * sig[:n - i]
def rhodes(m, d):
    tt = np.arange(int(d * SR)) / SR; fr = f(m)
    env = np.minimum(1, tt / 0.01) * np.exp(-tt * 1.6)
    s = np.sin(2 * np.pi * fr * tt + 1.2 * np.exp(-tt * 3) * np.sin(2 * np.pi * fr * 7 * tt)) + 0.25 * np.sin(2 * np.pi * fr * 2 * tt) * np.exp(-tt * 3)
    trem = 1 + 0.15 * np.sin(2 * np.pi * 4.5 * tt)
    return s * env * trem
prog = [[53, 57, 60, 64], [52, 55, 59, 62], [50, 53, 57, 60], [48, 52, 55, 59]]  # Fmaj7 Em7 Dm7 Cmaj7
bar = beat * 4
for k in range(int(dur / bar) + 1):
    ch = prog[k % 4]; t0 = k * bar
    for j, m in enumerate(ch):
        sig = rhodes(m, bar * 1.1) * 0.07
        add(L, t0 + j * 0.012, sig * (1.1 - j * 0.15)); add(R, t0 + j * 0.012, sig * (0.6 + j * 0.15))
    # soft re-strike on beat 3
    for j, m in enumerate(ch[1:]): sig = rhodes(m + 12, beat * 2) * 0.025; add(L, t0 + 2 * beat + 0.37 * beat, sig); add(R, t0 + 2 * beat + 0.37 * beat, sig)
    # bass
    bt = np.arange(int(bar * SR)) / SR; bass = 0.16 * np.sin(2 * np.pi * f(ch[0] - 12) * bt) * np.minimum(1, bt / 0.02) * np.exp(-bt * 0.9)
    add(L, t0, bass); add(R, t0, bass)
for k in range(int(dur / beat) + 1):
    t0 = k * beat
    if k % 4 in (0, 2):
        kt = np.arange(int(0.3 * SR)) / SR; kick = 0.32 * np.sin(2 * np.pi * (48 + 60 * np.exp(-kt * 28)) * kt) * np.exp(-kt * 10); add(L, t0, kick); add(R, t0, kick)
    if k % 4 in (1, 3):
        st = np.arange(int(0.25 * SR)) / SR; sn = 0.06 * rng.standard_normal(len(st)) * np.exp(-st * 14); sn = np.convolve(sn, np.ones(6) / 6, 'same'); add(L, t0, sn * 0.8); add(R, t0, sn)
    for h in (0, 0.5):
        ht = np.arange(int(0.06 * SR)) / SR; hat = np.diff(np.concatenate([[0], 0.03 * rng.standard_normal(len(ht)) * np.exp(-ht * 70)])); sw = 0.06 * beat if h else 0
        add(L, t0 + h * beat + sw, hat * 0.7); add(R, t0 + h * beat + sw, hat)
crackle = np.zeros(n); idx = rng.integers(0, n, int(dur * 9)); crackle[idx] = rng.uniform(-0.05, 0.05, len(idx)); crackle = np.convolve(crackle, [1, -0.5], 'same')
hiss = np.convolve(rng.standard_normal(n) * 0.004, np.ones(20) / 20, 'same')
L += crackle + hiss; R += crackle + hiss
fade = np.minimum(1, t / 0.8) * np.minimum(1, (dur - t) / 2.0); L *= fade; R *= fade
# light low-pass (warmth)
k = np.ones(5) / 5; L = np.convolve(L, k, 'same'); R = np.convolve(R, k, 'same')
if cend is not None:
    for i, fr in enumerate((660, 495)):
        tt = np.arange(int(0.18 * SR)) / SR; s = 0.09 * np.sin(2 * np.pi * fr * tt) * np.exp(-tt * 14); add(L, cend + i * 0.13, s); add(R, cend + i * 0.13, s)
if buzz is not None:
    for i in range(2):
        tt = np.arange(int(0.35 * SR)) / SR; s = 0.10 * np.sign(np.sin(2 * np.pi * 150 * tt)) * np.convolve(np.ones(len(tt)), [1], 'same') * np.minimum(1, tt / 0.02) * np.minimum(1, (0.35 - tt) / 0.03)
        s = np.convolve(s, np.ones(30) / 30, 'same'); add(L, buzz + i * 0.5, s); add(R, buzz + i * 0.5, s)
mx = max(np.abs(L).max(), np.abs(R).max()); L = L / mx * 0.8; R = R / mx * 0.8
d = (np.stack([L, R], 1) * 32767).astype(np.int16)
with wave.open(out, 'wb') as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(d.tobytes())
print('ok', out)
