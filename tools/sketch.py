"""Turn an episode (episodes/epNN.json) plus its voice clips into a render timeline and a final audio mix.

Episode format (see episodes/README.md):
  beats[]: one camera shot each. Keys: set, char, ui, uiName, uiSub, cam, expr, pose, tilt, noHeadphones, noDesk, clock ...
           (passed straight to the renderer), plus
           lines[]  - {who, text (caption, *word* = highlight), say (what the voice speaks), expr, pose, gap, hold, fx[]}
           dur      - length of a silent beat (no lines)
           pre/post - padding before the first line / after the last line
           buzz     - phone buzz, seconds after the beat starts
           ended    - "Call ended" overlay, seconds after the beat starts, or "end" (just after the last line)
           fx[]     - {type: punch|shake|pop|flash|freeze, at (s after beat start) | word (on a line) ...}
"""
import json, os, re, subprocess, sys, wave
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); SR = 44100; FPS = 30
CHARS = {
    "sayantan": {"label": "SAYANTAN", "color": "#ffb547"},
    "brad": {"label": "BRAD · US MANAGER", "color": "#7cc4ff"},
    "lead": {"label": "TEAM LEAD", "color": "#6be39a"},
    "ma": {"label": "MA", "color": "#ff9ec4"},
    "baba": {"label": "BABA", "color": "#c7a6ff"},
    "pishi": {"label": "PISHI", "color": "#ff8f70"},
    "dadu": {"label": "DADU", "color": "#9fe0d0"},
    "friend": {"label": "FRIEND", "color": "#f4e37a"},
}
PREFIX = {"sayantan": "me"}
SHOT_SKIP = {"lines", "dur", "pre", "post", "buzz", "ended", "fx"}


def all_lines(ep):
    for b in ep["beats"]:
        for ln in b.get("lines", []):
            yield b, ln


def spoken(ln):
    return ln.get("say") or re.sub(r"\*", "", ln["text"])


def read_wav(path):
    with wave.open(path) as w:
        ch, sr, n = w.getnchannels(), w.getframerate(), w.getnframes()
        x = np.frombuffer(w.readframes(n), np.int16).astype(np.float32) / 32768
    x = x.reshape(-1, ch).mean(1)
    if sr != SR:
        x = np.interp(np.arange(int(len(x) * SR / sr)) * sr / SR, np.arange(len(x)), x).astype(np.float32)
    return x


def trim(x, thr=0.02, pad=0.04):
    a = np.where(np.abs(x) > thr)[0]
    if not len(a): return x
    return x[max(0, a[0] - int(pad * SR)): a[-1] + int(pad * SR * 2)]


def envelope(x):
    hop = SR // FPS; n = max(1, len(x) // hop)
    rms = np.array([np.sqrt(np.mean(x[i * hop:(i + 1) * hop] ** 2) + 1e-12) for i in range(n)])
    ref = np.percentile(rms, 90) + 1e-6
    e = np.clip((rms / ref - 0.12) / 0.75, 0, 1) ** 0.8
    e = np.convolve(e, [0.25, 0.5, 0.25], "same")
    return [round(float(v), 3) for v in e]


def timeline(ep, clips=None):
    """clips: list (one per line, in order) of mono float arrays at 44.1 kHz, or None to estimate timing."""
    tl = {"title": ep["title"], "chars": {}, "shots": [], "lines": [], "fx": []}
    t = 0.0; k = 0
    for i, b in enumerate(ep["beats"]):
        t0 = t; cur = t0 + b.get("pre", 0.3 if i == 0 else 0.15)
        for j, ln in enumerate(b.get("lines", [])):
            who = ln.get("who", b["char"])
            tl["chars"].setdefault(who, CHARS.get(who, {"label": who.upper(), "color": "#ffffff"}))
            lt0 = cur + ln.get("gap", 0.0 if j == 0 else 0.3)
            if clips and clips[k] is not None:
                d = len(clips[k]) / SR; env = envelope(clips[k])
            else:
                d = 0.36 * len(spoken(ln).split()) + 0.35; env = None
            L = {"t0": round(lt0, 3), "t1": round(lt0 + d, 3), "who": who, "text": ln["text"]}
            for key in ("expr", "pose", "hold"):
                if key in ln: L[key] = ln[key]
            if env: L["env"] = env
            tl["lines"].append(L)
            for e in ln.get("fx", []):
                e = dict(e)
                if "word" in e:
                    plain = re.sub(r"\*", "", ln["text"]); pos = plain.lower().find(e.pop("word").lower())
                    e["t"] = lt0 + d * max(0, pos) / max(1, len(plain))
                elif "atEnd" in e:
                    e["t"] = lt0 + d + e.pop("atEnd")
                else:
                    e["t"] = lt0 + e.pop("at", 0)
                e["t"] = round(e["t"], 3); tl["fx"].append(e)
            cur = lt0 + d + ln.get("after", 0); k += 1
        t1 = max(cur + b.get("post", 0.3) if b.get("lines") else t0, t0 + b.get("dur", 0))
        shot = {kk: v for kk, v in b.items() if kk not in SHOT_SKIP}
        shot.update(t0=round(t0, 3), t1=round(t1, 3))
        if "ended" in b: shot["ended"] = round(cur + 0.25 if b["ended"] == "end" else t0 + b["ended"], 3); tl["callEnd"] = shot["ended"]
        if "buzz" in b: tl["buzz"] = round(t0 + b["buzz"], 3)
        for e in b.get("fx", []):
            e = dict(e); e["t"] = round(t0 + e.pop("at", 0), 3); tl["fx"].append(e)
        tl["chars"].setdefault(b["char"], CHARS.get(b["char"], {"label": b["char"].upper(), "color": "#fff"}))
        tl["shots"].append(shot); t = t1
    hook = ep.get("hook", [])
    if hook:
        at = [0.05 + 0.55 * i for i in range(len(hook))]
        tl["hook"] = {"lines": hook, "at": at, "t1": round(at[-1] + 1.4, 2)}
    end = dict(ep.get("end", {"title": ep["title"], "sub": "", "small": "Ek lok. Sob mukh."}))
    end["t0"] = round(t, 3); tl["end"] = end
    tl["shots"][-1]["t1"] = round(t + ep.get("endDur", 2.2), 3)
    tl["fx"].sort(key=lambda e: e["t"])
    return tl


def write_wav(path, st):
    st = np.clip(st, -1, 1)
    with wave.open(path, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((st * 32767).astype(np.int16).tobytes())


def mix(tl, clips, out, work):
    """music bed (ducked under dialogue) + SFX from the timeline + voices."""
    os.makedirs(work, exist_ok=True)
    dur = max(s["t1"] for s in tl["shots"]); n = int(dur * SR)
    music = os.path.join(work, "music.wav"); silent = os.path.join(work, "silent.wav"); sfx = os.path.join(work, "sfx.wav")
    args = [sys.executable, os.path.join(HERE, "music.py"), f"{dur:.2f}", music]
    if tl.get("buzz") is not None or tl.get("callEnd") is not None:
        args += [str(tl.get("buzz", -99)), str(tl.get("callEnd", -99))]
    subprocess.run(args, check=True)
    write_wav(silent, np.zeros((n, 2)))
    subprocess.run([sys.executable, os.path.join(HERE, "sfx.py"), _dump(tl, work), silent, sfx], check=True)
    mus = _stereo(music, n); fx = _stereo(sfx, n)
    voice = np.zeros(n, np.float32); mask = np.zeros(n, np.float32)
    for L, c in zip(tl["lines"], clips or [None] * len(tl["lines"])):
        i = int(L["t0"] * SR)
        if c is not None and i < n:
            c = c / (np.sqrt(np.mean(c ** 2)) + 1e-6) * 0.1  # about -20 dBFS RMS per line
            m = min(len(c), n - i); voice[i:i + m] += c[:m]
        a, b = int((L["t0"] - 0.15) * SR), int((L["t1"] + 0.25) * SR); mask[max(0, a):min(n, b)] = 1
    ker = np.ones(int(0.2 * SR)) / int(0.2 * SR); mask = np.convolve(mask, ker, "same")
    duck = (0.55 - 0.38 * mask)[:, None]
    st = mus * duck + fx * 0.55 + voice[:, None]
    st = st / max(1.0, np.abs(st).max() / 0.97)
    write_wav(out, st)


def _dump(tl, work):
    p = os.path.join(work, "timeline.json"); json.dump(tl, open(p, "w", encoding="utf-8"), ensure_ascii=False); return p


def _stereo(path, n):
    with wave.open(path) as w:
        ch = w.getnchannels(); x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
    x = x.reshape(-1, ch) if ch > 1 else np.stack([x, x], 1)
    out = np.zeros((n, 2), np.float32); m = min(n, len(x)); out[:m] = x[:m]; return out


if __name__ == "__main__":  # local test without voices: python3 tools/sketch.py episodes/ep01.json out_dir
    ep = json.load(open(sys.argv[1], encoding="utf-8")); od = sys.argv[2]; os.makedirs(od, exist_ok=True)
    tl = timeline(ep); json.dump(tl, open(os.path.join(od, "timeline.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    mix(tl, None, os.path.join(od, "mix.wav"), od); print("ok", max(s["t1"] for s in tl["shots"]), "s")
