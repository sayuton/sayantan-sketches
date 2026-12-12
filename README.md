# Ek Lok, Sob Mukh: animated sketch reels

Free pipeline that turns Sayantan's sketch scripts into 1080x1920 animated reels.

* **Art:** character images made in Gemini (free) and kept in `assets/chars` as screenshot tiles (`name_t0.jpg` + `name_t1.jpg`).
  `tools/prep_sprites.py` rebuilds clean cut-out sprites from them on every run.
* **Voices:** Gemini TTS (free API key), one locked voice per character in `config/voices.json`.
* **Animation:** `render/scene.html` (lip-sync from the voice, blinks, expression pops, punch zooms, shakes, whip cuts,
  freeze-frames, kinetic hook, word-by-word captions, end card), rendered headless by `render/build.py`.
* **Sound:** original procedural lo-fi bed (`tools/music.py`) + original SFX (`tools/sfx.py`), ducked under dialogue.

## Make a reel
1. Add `episodes/epNN.json` (format in `episodes/README.md`) and commit.
2. GitHub Actions ("Sketch reels") voices it, renders it and commits `videos/epNN.mp4` + `videos/epNN.txt` (caption).
3. Re-render: Actions → Sketch reels → Run workflow → `only: NN`, `force: yes`.

An episode waits (no error) until every character in it has art, and retries voices the next day if the free limit is hit.

## One-time setup
Settings → Secrets and variables → Actions → New repository secret: `GEMINI_API_KEY` (from aistudio.google.com, free).
