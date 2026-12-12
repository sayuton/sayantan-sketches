"""Sayantan sketch-reel pipeline (runs on GitHub Actions, free).
For every episodes/epNN.json without videos/epNN.mp4:
  1. check the art: every character in the episode needs sprites (assets/chars -> render/sprites)
  2. voice it: ONE Gemini TTS take per character (all their lines, in order), locked voices in config/voices.json,
     split into one clip per line at the pauses (render/align.py). Takes are stored in audio/epNN/ and reused.
  3. build the timeline (tools/sketch.py), mix music + SFX + voices, render the 1080x1920 reel (render/build.py)
  4. commit videos/epNN.mp4 + videos/epNN.txt (caption), so each video has a public link
Voice requests that fail (e.g. the free daily limit) are skipped and retried on the next run.
"""
import base64, glob, json, os, subprocess, sys, time, wave, random

ROOT = os.path.dirname(os.path.abspath(__file__))
if "--plan" in sys.argv:  # episode numbers that still need a video (runs before any third-party import)
    todo = []
    for f in sorted(glob.glob(os.path.join(ROOT, "episodes/ep*.json"))):
        n = json.load(open(f, encoding="utf-8"))["n"]
        if not os.path.exists(os.path.join(ROOT, f"videos/ep{n:02d}.mp4")): todo.append(n)
    print(json.dumps(sorted(set(todo)) or [0])); sys.exit(0)

import requests
sys.path.insert(0, os.path.join(ROOT, "render")); sys.path.insert(0, os.path.join(ROOT, "tools"))
import sketch
from align import split

API = "https://generativelanguage.googleapis.com/v1beta"
CONF = json.load(open(os.path.join(ROOT, "config/voices.json"), encoding="utf-8"))
SPR = os.path.join(ROOT, "render", "sprites")
PREFIX = {"sayantan": "me"}


def find_audio(o):
    if isinstance(o, dict):
        for k in ("inlineData", "inline_data"):
            if isinstance(o.get(k), dict) and o[k].get("data"):
                return base64.b64decode(o[k]["data"])
        if isinstance(o.get("data"), str) and len(o["data"]) > 1000:
            return base64.b64decode(o["data"])
        for v in o.values():
            r = find_audio(v)
            if r: return r
    elif isinstance(o, list):
        for v in o:
            r = find_audio(v)
            if r: return r


def write_audio(raw, path):
    if raw[:4] == b"RIFF":
        open(path, "wb").write(raw)
    else:
        with wave.open(path, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(raw)


def wav_seconds(path):
    with wave.open(path, "rb") as w:
        return w.getnframes() / float(w.getframerate())


def take_ok(path, text):
    s = wav_seconds(path); rate = s / max(len(text), 1) * 100
    lo, hi = CONF.get("min_s_per_100_chars", 3.0), CONF.get("max_s_per_100_chars", 11.0)
    ok = lo <= rate <= hi or (len(text) < 40 and s < 8)
    print(f"  take check: {s:.1f}s for {len(text)} chars = {rate:.2f}s/100ch -> {'OK' if ok else 'REJECTED'}")
    return ok


def voice(who, text, path):
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        print("  no GEMINI_API_KEY secret yet"); return False
    c = CONF["cast"][who]; m, v, st = CONF["model"], c["voice"], c["style"]
    tries = [
        (f"{API}/interactions?key={key}", {"model": m, "input": [{"type": "user_input", "content": [{"type": "text", "text": text,
          "annotations": [{"type": "speech_metadata", "style": st}]}]}], "response_format": {"type": "audio"},
          "generation_config": {"speech_config": [{"voice": v}]}}),
        (f"{API}/models/{m}:generateContent?key={key}", {"contents": [{"parts": [{"text":
          "DIRECTOR'S NOTE (do not read this aloud): " + st + " Leave a clear one-second pause between lines.\n\n"
          "Speak only the lines below, exactly as written, nothing else.\n\n" + text}]}],
          "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": v}}}}}),
    ]
    tmp = path + ".tmp.wav"
    for attempt in range(3):
        for url, body in tries:
            try:
                r = requests.post(url, json=body, timeout=240)
            except Exception as ex:
                print("  voice error", ex); continue
            print(f"  voice {who} try {attempt + 1}", url.split("?")[0].rsplit("/", 1)[-1], r.status_code, r.text[:160] if r.status_code != 200 else "")
            if r.status_code != 200: continue
            a = find_audio(r.json())
            if not a: continue
            write_audio(a, tmp)
            if take_ok(tmp, text):
                os.replace(tmp, path); return True
            os.remove(tmp)
        time.sleep(15 * (attempt + 1))
    return False


def git(*a):
    return subprocess.run(["git", *a], cwd=ROOT).returncode


def commit(paths, msg):
    git("add", *paths)
    if git("commit", "-m", msg) != 0: return
    for _ in range(8):
        git("pull", "--rebase", "-X", "theirs")
        if git("push") == 0: return
        time.sleep(5 + random.random() * 10)


def episodes():
    for f in sorted(glob.glob(os.path.join(ROOT, "episodes/ep*.json"))):
        yield json.load(open(f, encoding="utf-8"))


def cast(ep):
    return sorted({ln.get("who", b["char"]) for b, ln in sketch.all_lines(ep)} | {b["char"] for b in ep["beats"]})


def missing_art(ep):
    out = []
    for who in cast(ep):
        p = PREFIX.get(who, who)
        if not glob.glob(os.path.join(SPR, p + "_*.png")): out.append(who)
    return out


def voice_episode(ep):
    """Return one mono 44.1 kHz clip per line (in episode order), or None if a voice is not available yet."""
    n = ep["n"]; adir = os.path.join(ROOT, f"audio/ep{n:02d}"); os.makedirs(adir, exist_ok=True)
    per = {}
    for i, (b, ln) in enumerate(sketch.all_lines(ep)):
        per.setdefault(ln.get("who", b["char"]), []).append(i)
    total = sum(len(v) for v in per.values()); clips = [None] * total; new = []
    for who, idx in per.items():
        texts = [sketch.spoken(list(sketch.all_lines(ep))[i][1]) for i in idx]
        full = os.path.join(adir, f"{who}.wav")
        script = "\n\n".join(texts)
        sig = os.path.join(adir, f"{who}.txt")  # re-voice when the lines change
        if os.path.exists(full) and (not os.path.exists(sig) or open(sig, encoding="utf-8").read() != script):
            os.remove(full)
        if not os.path.exists(full):
            if not voice(who, script, full): return None
            open(sig, "w", encoding="utf-8").write(script); new += [full, sig]
        files, edges = split(full, texts, os.path.join(adir, who))
        print(f"  {who}: {len(texts)} lines, cuts at", [round(e, 2) for e in edges])
        for i, f in zip(idx, files):
            clips[i] = sketch.trim(sketch.read_wav(f))
    if new: commit([os.path.relpath(p, ROOT) for p in new], f"voice ep{n:02d}")
    return clips


def backgrounds():
    out = {}
    for p in glob.glob(os.path.join(ROOT, "render", "bg", "bg_*.*")):
        out[os.path.splitext(os.path.basename(p))[0][3:]] = "bg/" + os.path.basename(p)
    return out


def run(ep, clips):
    n = ep["n"]; work = os.path.join(ROOT, "build", f"ep{n:02d}"); os.makedirs(work, exist_ok=True)
    tl = sketch.timeline(ep, clips); bg = backgrounds()
    if bg: tl["bg"] = bg
    tlp = os.path.join(work, "timeline.json"); json.dump(tl, open(tlp, "w", encoding="utf-8"), ensure_ascii=False)
    mix = os.path.join(work, "mix.wav"); sketch.mix(tl, clips, mix, work)
    vid = os.path.join(ROOT, f"videos/ep{n:02d}.mp4"); os.makedirs(os.path.dirname(vid), exist_ok=True)
    r = subprocess.run([sys.executable, "build.py", tlp, vid, "--audio", mix], cwd=os.path.join(ROOT, "render"))
    return r.returncode == 0 and os.path.exists(vid), vid, tl


subprocess.run([sys.executable, os.path.join(ROOT, "tools/prep_sprites.py"), os.path.join(ROOT, "assets/chars"), SPR], check=True)
only = os.environ.get("ONLY")
for ep in sorted(episodes(), key=lambda e: e["n"]):
    n = ep["n"]
    if only and str(n) not in only.split(","): continue
    vid = os.path.join(ROOT, f"videos/ep{n:02d}.mp4")
    if os.path.exists(vid) and not os.environ.get("FORCE"): continue
    print(f"ep{n:02d} {ep['title']}")
    miss = missing_art(ep)
    if miss:
        print(f"  waiting for character art: {', '.join(miss)}"); continue
    clips = voice_episode(ep)
    if clips is None:
        print("  voice not available now, will retry next run"); continue
    ok, vid, tl = run(ep, clips)
    if ok:
        open(vid[:-4] + ".txt", "w", encoding="utf-8").write(ep.get("caption", ""))
        commit([os.path.relpath(vid, ROOT), os.path.relpath(vid[:-4] + ".txt", ROOT)], f"reel ep{n:02d} {ep['title']}")
        print(f"  done: {max(s['t1'] for s in tl['shots']):.1f}s")
