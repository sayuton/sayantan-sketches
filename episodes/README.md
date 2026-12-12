# Episode format

```json
{
  "n": 3, "title": "Window", "post": "2026-12-19",
  "hook": ["US client chhutite gele", "amader ki hoy?"],
  "end": {"title": "Window", "sub": "Sayantan Pakrashi · sketches", "small": "Ek lok. Sob mukh."},
  "caption": "Text posted with the reel",
  "beats": [
    {"set": "B", "char": "brad", "ui": "video", "uiName": "Brad (US) · Weekly sync", "cam": {"k": 1.08, "k1": 1.12, "y": 1900},
     "lines": [{"text": "I *mean* it, Sayantan.", "expr": "smug",
                "fx": [{"type": "punch", "word": "mean", "dur": 0.9, "amt": 0.16}]}]},
    {"set": "A", "char": "sayantan", "expr": "shocked", "dur": 1.0, "fx": [{"type": "pop", "at": 0.15, "text": "!"}]}
  ]
}
```

* **beat** = one camera shot. `char` = who is on screen. `set`: A Sayantan's room, B Brad's office, C team lead's office,
  L living room, Q queue at night, M Ma's doorway (painted sets fall back to A until a background image exists).
* **line**: `text` = caption (`*word*` is highlighted), `say` = what the voice speaks (Bengali script for Bengali lines;
  leave it out for English lines), `who` (default: the beat's char), `expr`, `pose`, `gap` (pause before),
  `after` (pause after), `fx`.
* **silent beat**: `dur` seconds instead of `lines` (reaction shots).
* **expr / pose with art**: smug, shocked, laughing, exhausted (facepalm), worried, phone, point. Others just talk.
* **fx**: `punch` (zoom hit), `shake`, `pop` (sticker: text, x, y, bg), `flash`, `freeze` (text, dur).
  Timing: `at` (seconds from start), `atEnd` (seconds from line end), or `word` (on that word).
* **beat extras**: `ui` video | phone | clock, `uiName`, `uiSub`, `clock`, `buzz` (phone buzz, s), `ended` ("end" = call ends after the last line),
  `noHeadphones`, `noDesk`, `tilt`, `pre`, `post`.
* Characters: sayantan, brad, lead, ma, baba, pishi, dadu, friend.
