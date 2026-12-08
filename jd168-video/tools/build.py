"""Generate the JD168 HyperFrames composition from the cut list and transcript.

Run:  python3 tools/build.py   (from the project folder)
Inputs: tools/edit.json (cuts, cutaways, montage, text) and tools/words.json (transcript words).
Writes index.html and compositions/{behind,graphics,captions}.html.
"""
import json, html, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
E = json.load(open(os.path.join(ROOT, "tools/edit.json")))
WORDS = json.load(open(os.path.join(ROOT, "tools/words.json")))
W, H, FPS = 1080, 1920, 30


def fr(t):  # snap to frame
    return round(round(t * FPS) / FPS, 4)


# ---------- timeline of host segments ----------
segs = []  # (out_start, out_end, src_start, src_end, name)
t = 0.0
for s in [E["hook"]] + E["segments"]:
    d = fr(s["src"][1] - s["src"][0])
    segs.append({"o0": fr(t), "o1": fr(t + d), "s0": s["src"][0], "s1": s["src"][1], **s})
    t = fr(t + d)
TALK_END = t


def src2out(x, skip_hook=True):
    for g in segs[1 if skip_hook else 0:]:
        if g["s0"] - 1e-3 <= x <= g["s1"] + 1e-3:
            return fr(g["o0"] + x - g["s0"])
    return None


def W2O(word):
    """Map a source word index to output time (first segment after hook that contains it)."""
    return src2out(word)


# montage after talk
mont = []
t = TALK_END
for m in E["montage"]:
    d = fr(m["dur"])
    mont.append({**m, "o0": t, "o1": fr(t + d)})
    t = fr(t + d)
END0 = t
TOTAL = fr(END0 + E["endcard"]["dur"])

# ---------- captions from words ----------
cap_words = []
for g in segs:
    for w in WORDS:
        mid = (w["start"] + w["end"]) / 2
        if g["s0"] <= mid <= g["s1"] and w["start"] >= g["s0"] - 0.15 and w["start"] not in E.get("drop_words", []):
            o0 = g["o0"] + max(w["start"], g["s0"]) - g["s0"]
            o1 = g["o0"] + min(w["end"], g["s1"]) - g["s0"]
            cap_words.append({"text": w["text"], "start": fr(o0), "end": fr(o1), "seg": g["name"]})

groups = []
cur = []
for i, w in enumerate(cap_words):
    if cur:
        prev = cur[-1]
        brk = (
            len(cur) >= 3
            or w["start"] - prev["end"] >= 0.15
            or prev["text"][-1] in ",.!?"
            or w["seg"] != prev["seg"]
            or len(" ".join(x["text"] for x in cur + [w])) > 18
        )
        if brk:
            groups.append(cur)
            cur = []
    cur.append(w)
if cur:
    groups.append(cur)

CAP_HIDE = E.get("caption_hide", [])


def hidden(t0, t1):
    return any(a < t1 and t0 < b for a, b in CAP_HIDE)


def clean(s):
    return s.strip().strip(",.").upper()


# ---------- index.html ----------
host_v, cut_v = [], []
for i, g in enumerate(segs):
    d = fr(g["o1"] - g["o0"])
    host_v.append(
        f'<video id="host-{i}" class="clip" src="assets/footage/host.mp4" data-start="{g["o0"]}" data-duration="{d}" '
        f'data-media-start="{g["s0"]}" data-track-index="{i % 2}" data-has-audio="true" data-volume="1" playsinline></video>'
    )
    if g.get("behind"):
        cut_v.append(
            f'<video id="cut-{i}" class="clip" src="assets/footage/host_cutout.webm" data-start="{g["o0"]}" data-duration="{d}" '
            f'data-media-start="{g["s0"]}" data-track-index="3" muted playsinline data-layout-allow-occlusion></video>'
        )

br = []
for i, c in enumerate(E["cutaways"]):
    o0 = fr(src2out(c["at"]) if "at" in c else c["o0"])
    d = fr(c["dur"])
    cls = "pip" if c.get("pip") else "full"
    br.append(
        f'<div class="br-wrap {cls}" id="brw-{i}"><video id="br-{i}" class="clip" src="assets/broll/{c["clip"]}.mp4" '
        f'data-start="{o0}" data-duration="{d}" data-media-start="{c.get("ms", 0)}" '
        f'data-playback-rate="{c.get("rate", 1)}" data-track-index="5" muted playsinline></video></div>'
    )
    c["_o0"], c["_d"] = o0, d

mv = []
for i, m in enumerate(mont):
    d = fr(m["o1"] - m["o0"])
    mv.append(
        f'<video id="mt-{i}" class="clip" src="assets/broll/{m["clip"]}.mp4" data-start="{m["o0"]}" data-duration="{d}" '
        f'data-media-start="{m.get("ms", 0)}" data-playback-rate="{m.get("rate", 1)}" data-track-index="{i % 2}" '
        f'data-has-audio="true" data-volume="{m.get("vol", 0.55)}" playsinline></video>'
    )
ec = E["endcard"]
mv.append(
    f'<video id="end-bg" class="clip" src="assets/broll/{ec["clip"]}.mp4" data-start="{END0}" data-duration="{fr(ec["dur"])}" '
    f'data-media-start="{ec.get("ms", 0)}" data-playback-rate="{ec.get("rate", 1)}" data-track-index="0" muted playsinline></video>'
)

SFXDUR = {"click-soft": 0.36, "glitch-1": 2.63, "impact-bass-1": 2.1, "impact-bass-2": 2.58, "pop": 0.7, "riser": 4.4, "sparkle": 1.8, "whoosh-cinematic": 4.4, "whoosh-short": 0.57, "whoosh": 0.57}
sfx = []
lanes = {}
for i, s in enumerate(E["sfx"]):
    at = s["o"] if "o" in s else src2out(s["at"])
    at = fr(at + s.get("off", 0))
    sfx.append(
        f'<audio id="sfx-{i}" class="clip" src="assets/sfx/{s["file"]}.mp3" data-start="{max(0, at)}" '
        f'data-duration="{SFXDUR[s["file"]]}" data-track-index="{8 + s.get("lane", 0)}" data-volume="{s.get("vol", 0.6)}"></audio>'
    )

# camera keys: list of [out_time, scale, ox, oy] -> applied to both cam layers
cam_js = []
for k in E["camera"]:
    o = k["o"] if "o" in k else (segs[k["seg"]]["o0"] if "seg" in k else src2out(k["at"]))
    o = fr(o)
    if k.get("dur", 0) == 0:
        cam_js.append(f'tl.set(".cam", {{scale: {k["s"]}, x: {k.get("x", 0)}, y: {k.get("y", 0)}}}, {o});')
    else:
        cam_js.append(
            f'tl.to(".cam", {{scale: {k["s"]}, x: {k.get("x", 0)}, y: {k.get("y", 0)}, duration: {k["dur"]}, ease: "{k.get("ease", "power3.out")}"}}, {o});'
        )

# cutaway animations
br_js = []
for i, c in enumerate(E["cutaways"]):
    o0, d = c["_o0"], c["_d"]
    if c.get("pip"):
        br_js.append(
            f'tl.fromTo("#brw-{i}", {{opacity: 0, scale: 0.6, rotation: -6, y: 80}}, {{opacity: 1, scale: 1, rotation: -3, y: 0, duration: 0.45, ease: "back.out(1.6)"}}, {o0});'
        )
        br_js.append(f'tl.to("#brw-{i}", {{opacity: 0, scale: 0.8, y: 60, duration: 0.25, ease: "power3.in"}}, {fr(o0 + d - 0.27)});')
    else:
        br_js.append(
            f'tl.fromTo("#brw-{i}", {{scale: 1.12, filter: "blur(14px)"}}, {{scale: 1.0, filter: "blur(0px)", duration: 0.35, ease: "expo.out"}}, {o0});'
        )
        br_js.append(f'tl.to("#brw-{i}", {{scale: 1.06, duration: {fr(d - 0.4)}, ease: "none"}}, {fr(o0 + 0.36)});')

mt_js = []
for i, m in enumerate(mont):
    d = fr(m["o1"] - m["o0"])
    a, b = m.get("push", [1.08, 1.0])
    mt_js.append(f'tl.fromTo("#mt-{i}", {{scale: {a}}}, {{scale: {b}, duration: {d}, ease: "power2.out"}}, {m["o0"]});')
mt_js.append(f'tl.fromTo("#end-bg", {{scale: 1.15}}, {{scale: 1.0, duration: {fr(ec["dur"])}, ease: "power2.out"}}, {END0});')

# flash at each montage cut
flash_js = ['tl.set("#flash", {opacity: 0}, 0);']
for m in mont[1:]:
    flash_js.append(f'tl.set("#flash", {{opacity: 0.55}}, {m["o0"]}); tl.to("#flash", {{opacity: 0, duration: 0.12, ease: "power2.out"}}, {m["o0"]});')
flash_js.append(f'tl.set("#flash", {{opacity: 0.9}}, {END0}); tl.to("#flash", {{opacity: 0, duration: 0.3, ease: "power2.out"}}, {END0});')
for g in segs[1:]:
    flash_js.append(f'tl.set("#flash", {{opacity: 0.18}}, {g["o0"]}); tl.to("#flash", {{opacity: 0, duration: 0.08}}, {g["o0"]});')

index = f"""<!doctype html>
<html lang="ms">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width={W}, height={H}" />
    <script src="assets/vendor/gsap.min.js"></script>
    <style>
      :root {{ --ground: #050505; --gold: #f5c542; --red: #e53935; --ink: #ffffff; }}
      * {{ margin: 0; padding: 0; box-sizing: border-box; }}
      html, body {{ margin: 0; width: {W}px; height: {H}px; overflow: hidden; background: var(--ground); }}
      #bg {{ position: absolute; inset: 0; background: var(--ground); }}
      .cam {{ position: absolute; inset: 0; transform-origin: 540px 1050px; }}
      .cam video {{ position: absolute; left: 0; top: 0; width: {W}px; height: {H}px; object-fit: cover; }}
      #camA {{ z-index: 1; }}
      #behind {{ z-index: 2; }}
      #camB {{ z-index: 3; }}
      .br-wrap {{ position: absolute; z-index: 5; overflow: hidden; opacity: 1; }}
      .br-wrap.full {{ inset: 0; }}
      .br-wrap.pip {{ left: 500px; top: 250px; width: 470px; height: 835px; border-radius: 36px; border: 8px solid #fff;
                      box-shadow: 0 30px 80px rgba(0,0,0,.55); opacity: 0; }}
      .br-wrap video {{ position: absolute; left: 0; top: 0; width: 100%; height: 100%; object-fit: cover; }}
      #montage {{ position: absolute; inset: 0; z-index: 4; overflow: hidden; }}
      #montage video {{ position: absolute; left: 0; top: 0; width: {W}px; height: {H}px; object-fit: cover; }}
      #graphics {{ z-index: 7; }}
      #captions {{ z-index: 8; }}
      #flash {{ position: absolute; inset: 0; background: #fff; opacity: 0; z-index: 9; pointer-events: none; }}
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{TOTAL}" data-width="{W}" data-height="{H}">
      <div id="bg"></div>
      <div id="montage">
        {chr(10).join("        " + x for x in mv).strip()}
      </div>
      <div id="camA" class="cam">
        {chr(10).join("        " + x for x in host_v).strip()}
      </div>
      <div id="behind" data-composition-id="behind" data-composition-src="compositions/behind.html" data-start="0"
           data-duration="{TOTAL}" data-track-index="2" data-track-kind="graphics" data-width="{W}" data-height="{H}"></div>
      <div id="camB" class="cam" data-layout-allow-occlusion>
        {chr(10).join("        " + x for x in cut_v).strip()}
      </div>
      {chr(10).join("      " + x for x in br).strip()}
      <div id="graphics" data-composition-id="graphics" data-composition-src="compositions/graphics.html" data-start="0"
           data-duration="{TOTAL}" data-track-index="6" data-track-kind="graphics" data-width="{W}" data-height="{H}"></div>
      <div id="captions" data-composition-id="captions" data-composition-src="compositions/captions.html" data-start="0"
           data-duration="{TOTAL}" data-track-index="7" data-track-kind="captions" data-width="{W}" data-height="{H}"></div>
      <div id="flash"></div>
      {chr(10).join("      " + x for x in sfx).strip()}
    </div>
    <script>
      const tl = gsap.timeline({{ paused: true }});
      tl.set(".cam", {{ scale: 1, x: 0, y: 0 }}, 0);
      {chr(10).join("      " + x for x in cam_js).strip()}
      {chr(10).join("      " + x for x in br_js).strip()}
      {chr(10).join("      " + x for x in mt_js).strip()}
      {chr(10).join("      " + x for x in flash_js).strip()}
      window.__timelines["main"] = tl;
    </script>
  </body>
</html>
"""
open(os.path.join(ROOT, "index.html"), "w").write(index)

# ---------- behind.html (big words behind the host) ----------
bh, bj = [], []
for i, b in enumerate(E["behind"]):
    o0 = fr(b["o"] if "o" in b else src2out(b["at"]))
    d = fr(b["dur"])
    lines = "".join(f'<span class="bl" id="bh-{i}-{j}">{html.escape(l)}</span>' for j, l in enumerate(b["lines"]))
    bh.append(
        f'<div id="bh-{i}" class="clip bw" data-start="{o0}" data-duration="{d}" data-track-index="0" '
        f'style="top:{b["y"]}px;font-size:{b["size"]}px" data-layout-allow-overflow data-layout-allow-overlap>{lines}</div>'
    )
    for j, _ in enumerate(b["lines"]):
        bj.append(
            f'tl.fromTo("#bh-{i}-{j}", {{opacity: 0, y: 120, scale: 1.25, filter: "blur(12px)"}}, '
            f'{{opacity: 1, y: 0, scale: 1, filter: "blur(0px)", duration: 0.45, ease: "expo.out"}}, {fr(o0 + 0.05 + j * 0.12)});'
        )
        bj.append(f'tl.to("#bh-{i}-{j}", {{opacity: 0, y: -60, duration: 0.2, ease: "power3.in"}}, {fr(o0 + d - 0.22)});')

behind = f"""<template>
  <style>
    #root {{ position: absolute; inset: 0; overflow: hidden; }}
    .bw {{ position: absolute; left: 0; width: 100%; text-align: center; font-family: "Archivo Black", sans-serif;
           line-height: 0.86; letter-spacing: -0.02em; text-transform: uppercase; }}
    .bl {{ display: block; background: linear-gradient(180deg, #fff6d0 0%, #f5c542 45%, #c8871a 100%);
           -webkit-background-clip: text; background-clip: text; color: transparent;
           filter: drop-shadow(0 10px 30px rgba(0,0,0,.45)); }}
    .bl:nth-child(2) {{ background: none; color: #fff; -webkit-text-stroke: 0; }}
  </style>
  <div id="root" data-composition-id="behind" data-width="{W}" data-height="{H}">
    {chr(10).join("    " + x for x in bh).strip()}
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
    {chr(10).join("    " + x for x in bj).strip()}
    window.__timelines["behind"] = tl;
  </script>
</template>
"""
os.makedirs(os.path.join(ROOT, "compositions"), exist_ok=True)
open(os.path.join(ROOT, "compositions/behind.html"), "w").write(behind)

# ---------- graphics.html (front layer) ----------
gh, gj = [], []
for i, g in enumerate(E["graphics"]):
    o0 = fr(g["o"] if "o" in g else src2out(g["at"]))
    d = fr(g["dur"])
    gid = f"g{i}"
    kind = g["kind"]
    if kind == "lower":
        inner = (
            f'<div class="lt" id="{gid}-box"><div class="lt-pin" id="{gid}-pin"></div>'
            f'<div><div class="lt-k" id="{gid}-k">{html.escape(g["kicker"])}</div><div class="lt-t" id="{gid}-t">{html.escape(g["title"])}</div></div></div>'
        )
        gj += [
            f'tl.fromTo("#{gid}-box", {{clipPath: "inset(0 100% 0 0 round 22px)"}}, {{clipPath: "inset(0 0% 0 0 round 22px)", duration: 0.5, ease: "expo.out"}}, {o0});',
            f'tl.fromTo("#{gid}-pin", {{scale: 0}}, {{scale: 1, duration: 0.4, ease: "back.out(2.2)"}}, {fr(o0 + 0.12)});',
            f'tl.fromTo("#{gid}-k", {{opacity: 0, x: -20}}, {{opacity: 1, x: 0, duration: 0.3, ease: "power3.out"}}, {fr(o0 + 0.18)});',
            f'tl.fromTo("#{gid}-t", {{opacity: 0, x: -30}}, {{opacity: 1, x: 0, duration: 0.35, ease: "power3.out"}}, {fr(o0 + 0.25)});',
            f'tl.to("#{gid}-box", {{opacity: 0, x: -60, duration: 0.25, ease: "power3.in"}}, {fr(o0 + d - 0.27)});',
        ]
    elif kind == "title":  # event title card
        lines = "".join(f'<div class="tc-l" id="{gid}-l{j}">{html.escape(l)}</div>' for j, l in enumerate(g["lines"]))
        inner = f'<div class="tc" id="{gid}-box"><div class="tc-bar" id="{gid}-bar"></div>{lines}</div>'
        gj.append(f'tl.fromTo("#{gid}-bar", {{scaleX: 0}}, {{scaleX: 1, duration: 0.45, ease: "expo.out"}}, {o0});')
        for j, _ in enumerate(g["lines"]):
            gj.append(
                f'tl.fromTo("#{gid}-l{j}", {{opacity: 0, y: 40, filter: "blur(8px)"}}, {{opacity: 1, y: 0, filter: "blur(0px)", duration: 0.4, ease: "expo.out"}}, {fr(o0 + 0.15 + j * 0.1)});'
            )
        gj.append(f'tl.to("#{gid}-box", {{opacity: 0, y: -40, filter: "blur(8px)", duration: 0.25, ease: "power3.in"}}, {fr(o0 + d - 0.27)});')
    elif kind == "badge":  # prize badge with counter
        inner = (
            f'<div class="bd" id="{gid}-box"><div class="bd-k">{html.escape(g["kicker"])}</div>'
            f'<div class="bd-v"><span class="bd-rm">RM</span><span id="{gid}-num">0</span></div></div>'
        )
        gj += [
            f'tl.fromTo("#{gid}-box", {{scale: 0.2, rotation: -12, opacity: 0}}, {{scale: 1, rotation: -4, opacity: 1, duration: 0.55, ease: "back.out(1.8)"}}, {o0});',
            f'(() => {{ const o = {{v: 0}}; const el = document.querySelector("#{gid}-num"); '
            f'tl.fromTo(o, {{v: 0}}, {{v: {g["value"]}, duration: 0.7, ease: "power3.out", onUpdate: () => {{ el.textContent = Math.round(o.v).toLocaleString("en-US"); }}}}, {fr(o0 + 0.1)}); }})();',
            f'tl.to("#{gid}-box", {{scale: 0.7, opacity: 0, duration: 0.25, ease: "power3.in"}}, {fr(o0 + d - 0.27)});',
        ]
    elif kind == "chips":
        chips = "".join(f'<div class="chip" id="{gid}-c{j}"><span class="dot"></span>{html.escape(c)}</div>' for j, c in enumerate(g["items"]))
        inner = f'<div class="chips" id="{gid}-box">{chips}</div>'
        for j, c in enumerate(g["items"]):
            at = fr(o0 + g.get("gap", 0.6) * j)
            gj.append(
                f'tl.fromTo("#{gid}-c{j}", {{opacity: 0, scale: 0.5, x: -80}}, {{opacity: 1, scale: 1, x: 0, duration: 0.4, ease: "back.out(2)"}}, {at});'
            )
        gj.append(f'tl.to("#{gid}-box", {{opacity: 0, x: 80, duration: 0.25, ease: "power3.in"}}, {fr(o0 + d - 0.27)});')
    elif kind == "date":
        inner = (
            f'<div class="dt" id="{gid}-box"><div class="dt-top" id="{gid}-top">{html.escape(g["month"])}</div>'
            f'<div class="dt-d" id="{gid}-d">{html.escape(g["days"])}</div></div>'
        )
        gj += [
            f'tl.fromTo("#{gid}-box", {{opacity: 0, rotationX: -90, y: -40}}, {{opacity: 1, rotationX: 0, y: 0, duration: 0.55, ease: "back.out(1.6)"}}, {o0});',
            f'tl.to("#{gid}-box", {{opacity: 0, y: -40, duration: 0.25, ease: "power3.in"}}, {fr(o0 + d - 0.27)});',
        ]
    elif kind == "label":  # small kicker label at the top
        inner = f'<div class="lb" id="{gid}-box"><span class="lb-dot" id="{gid}-dot"></span>{html.escape(g["text"])}</div>'
        gj += [
            f'tl.fromTo("#{gid}-box", {{opacity: 0, y: -30, scale: 0.9}}, {{opacity: 1, y: 0, scale: 1, duration: 0.4, ease: "expo.out"}}, {o0});',
            f'tl.to("#{gid}-box", {{opacity: 0, y: -20, duration: 0.2, ease: "power3.in"}}, {fr(o0 + d - 0.22)});',
        ]
    elif kind == "kinetic":  # montage words, one after another
        words = "".join(f'<div class="kw" id="{gid}-w{j}">{html.escape(w)}</div>' for j, w in enumerate(g["words"]))
        inner = f'<div class="kin" id="{gid}-box">{words}</div>'
        for j, (w, wt, wd) in enumerate(zip(g["words"], g["times"], g["durs"])):
            gj.append(
                f'tl.fromTo("#{gid}-w{j}", {{opacity: 0, scale: 1.6, filter: "blur(10px)"}}, {{opacity: 1, scale: 1, filter: "blur(0px)", duration: 0.25, ease: "expo.out"}}, {fr(wt)});'
            )
            gj.append(f'tl.to("#{gid}-w{j}", {{opacity: 0, scale: 0.9, duration: 0.12, ease: "power2.in"}}, {fr(wt + wd - 0.13)});')
    elif kind == "end":
        inner = f"""<div class="ec" id="{gid}-box">
          <div class="ec-scrim" id="{gid}-scrim"></div>
          <div class="ec-k" id="{gid}-k">JD168 · THE J TRICK</div>
          <div class="ec-t" id="{gid}-t1">ANNIVERSARY</div>
          <div class="ec-s" id="{gid}-t2">SNOOKER CHAMPIONSHIP 2026</div>
          <div class="ec-row" id="{gid}-row"><div class="ec-pill">26–31 DIS 2026</div><div class="ec-pill">J TRICK KLANG</div></div>
          <div class="ec-prize" id="{gid}-prize">JUARA <b>RM60,000</b></div>
        </div>"""
        gj += [
            f'tl.fromTo("#{gid}-scrim", {{opacity: 0}}, {{opacity: 1, duration: 0.5, ease: "power2.out"}}, {o0});',
            f'tl.fromTo("#{gid}-k", {{opacity: 0, scaleX: 1.5}}, {{opacity: 1, scaleX: 1, duration: 0.7, ease: "expo.out"}}, {fr(o0 + 0.15)});',
            f'tl.fromTo("#{gid}-t1", {{opacity: 0, scale: 1.8, filter: "blur(14px)"}}, {{opacity: 1, scale: 1, filter: "blur(0px)", duration: 0.5, ease: "expo.out"}}, {fr(o0 + 0.3)});',
            f'tl.fromTo("#{gid}-t2", {{opacity: 0, y: 30}}, {{opacity: 1, y: 0, duration: 0.4, ease: "power3.out"}}, {fr(o0 + 0.55)});',
            f'tl.fromTo("#{gid}-row", {{opacity: 0, y: 30}}, {{opacity: 1, y: 0, duration: 0.4, ease: "power3.out"}}, {fr(o0 + 0.75)});',
            f'tl.fromTo("#{gid}-prize", {{opacity: 0, scale: 0.4}}, {{opacity: 1, scale: 1, duration: 0.5, ease: "back.out(2)"}}, {fr(o0 + 1.0)});',
        ]
    gh.append(
        f'<div id="{gid}" class="clip gfx gfx-{kind}" data-start="{o0}" data-duration="{d}" data-track-index="{g.get("lane", 0)}" '
        f'data-layout-allow-overlap>{inner}</div>'
    )

graphics = f"""<template>
  <style>
    #root {{ position: absolute; inset: 0; overflow: hidden; font-family: "Montserrat", sans-serif; color: #fff; }}
    .gfx {{ position: absolute; inset: 0; }}
    /* lower third */
    .lt {{ position: absolute; left: 120px; top: 1290px; display: flex; align-items: center; gap: 22px; padding: 22px 34px 22px 24px;
           background: rgba(10,10,12,.82); border-left: 10px solid var(--gold, #f5c542); border-radius: 22px; }}
    .lt-pin {{ width: 54px; height: 54px; border-radius: 50% 50% 50% 0; transform: rotate(-45deg); background: #e53935;
               box-shadow: inset 0 0 0 14px #e53935, inset 0 0 0 40px #fff; }}
    .lt-k {{ font-size: 28px; font-weight: 700; letter-spacing: .14em; color: #f5c542; }}
    .lt-t {{ font-size: 54px; font-weight: 900; letter-spacing: -.01em; line-height: 1.05; }}
    /* title card */
    .tc {{ position: absolute; left: 120px; right: 120px; top: 330px; text-align: left; padding: 30px 36px;
           background: linear-gradient(180deg, rgba(8,8,10,.86), rgba(8,8,10,.72)); border-radius: 26px; }}
    .tc-bar {{ width: 140px; height: 10px; background: #f5c542; border-radius: 5px; margin-bottom: 18px; transform-origin: left center; }}
    .tc-l {{ font-family: "Archivo Black", sans-serif; font-size: 50px; line-height: 1.08; text-transform: uppercase; }}
    .tc-l:nth-child(3) {{ color: #f5c542; font-size: 84px; }}
    .tc-l:nth-child(4) {{ font-family: "Montserrat"; font-weight: 800; font-size: 36px; letter-spacing: .08em; color: #ddd; }}
    /* prize badge */
    .bd {{ position: absolute; left: 200px; right: 200px; top: 340px; padding: 24px 0 30px; text-align: center; border-radius: 30px;
           background: linear-gradient(160deg, #ffe082, #f5c542 40%, #c8871a); color: #111; box-shadow: 0 24px 60px rgba(0,0,0,.5); }}
    .bd-k {{ font-weight: 900; font-size: 34px; letter-spacing: .2em; }}
    .bd-v {{ font-family: "Archivo Black", sans-serif; font-size: 118px; line-height: 1; }}
    .bd-rm {{ font-size: 60px; margin-right: 8px; vertical-align: 38px; }}
    /* chips */
    .chips {{ position: absolute; left: 120px; top: 360px; display: flex; flex-direction: column; gap: 22px; align-items: flex-start; }}
    .chip {{ font-weight: 900; font-size: 46px; padding: 18px 30px; background: rgba(10,10,12,.85); border-radius: 999px;
             display: flex; align-items: center; gap: 18px; border: 3px solid rgba(245,197,66,.8); }}
    .dot {{ width: 22px; height: 22px; border-radius: 50%; background: #f5c542; }}
    .chip:nth-child(2) .dot {{ background: #e53935; }}
    /* date */
    .dt {{ position: absolute; left: 700px; top: 330px; width: 250px; border-radius: 24px; overflow: hidden; text-align: center;
           background: #fff; color: #111; box-shadow: 0 24px 60px rgba(0,0,0,.45); }}
    .dt-top {{ background: #e53935; color: #fff; font-weight: 900; font-size: 34px; letter-spacing: .12em; padding: 10px 0; }}
    .dt-d {{ font-family: "Archivo Black"; font-size: 76px; padding: 8px 0 14px; }}
    /* label */
    .lb {{ position: absolute; left: 0; right: 0; margin: 0 auto; width: max-content; top: 310px; font-weight: 900; font-size: 36px;
           letter-spacing: .16em; padding: 14px 28px; background: #e53935; border-radius: 12px; display: flex; gap: 14px; align-items: center; }}
    .lb-dot {{ width: 18px; height: 18px; border-radius: 50%; background: #fff; }}
    /* kinetic */
    .kin {{ position: absolute; left: 0; right: 0; top: 820px; height: 300px; }}
    .kw {{ position: absolute; left: 0; right: 0; text-align: center; font-family: "Archivo Black"; font-size: 150px; line-height: 1;
           color: #fff; text-shadow: 0 8px 40px rgba(0,0,0,.6); opacity: 0; }}
    .kw:nth-child(even) {{ color: #f5c542; }}
    /* end card */
    .ec {{ position: absolute; inset: 0; text-align: center; }}
    .ec-scrim {{ position: absolute; inset: 0; background: radial-gradient(ellipse at 50% 45%, rgba(0,0,0,.55), rgba(0,0,0,.88)); }}
    .ec-k {{ position: absolute; left: 0; right: 0; top: 560px; font-weight: 800; font-size: 40px; letter-spacing: .18em; color: #f5c542; }}
    .ec-t {{ position: absolute; left: 0; right: 0; top: 630px; font-family: "Archivo Black"; font-size: 132px; line-height: 1;
             background: linear-gradient(180deg, #fff6d0, #f5c542 50%, #c8871a); -webkit-background-clip: text; background-clip: text; color: transparent; }}
    .ec-s {{ position: absolute; left: 0; right: 0; top: 790px; font-weight: 900; font-size: 50px; letter-spacing: .04em; }}
    .ec-row {{ position: absolute; left: 0; right: 0; top: 900px; display: flex; justify-content: center; gap: 20px; }}
    .ec-pill {{ font-weight: 900; font-size: 38px; padding: 14px 26px; border: 3px solid #fff; border-radius: 999px; }}
    .ec-prize {{ position: absolute; left: 0; right: 0; margin: 0 auto; width: max-content; top: 1030px; font-weight: 800; font-size: 50px;
                 padding: 16px 40px; background: #e53935; border-radius: 18px; }}
    .ec-prize b {{ font-family: "Archivo Black"; font-weight: 400; color: #fff; }}
  </style>
  <div id="root" data-composition-id="graphics" data-width="{W}" data-height="{H}">
    {chr(10).join("    " + x for x in gh).strip()}
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
    {chr(10).join("    " + x for x in gj).strip()}
    window.__timelines["graphics"] = tl;
  </script>
</template>
"""
open(os.path.join(ROOT, "compositions/graphics.html"), "w").write(graphics)

# ---------- captions.html  ("Snooker Tape" style) ----------
KEY = {"KLANG", "JD168", "ANNIVERSARY", "BUNTING", "PREPARATION", "26", "DESEMBER", "31", "TOURNAMENT", "RM60,000", "NEGARA", "MALAYSIA", "GO"}
ch, cj = [], []
n = 0
for gi, grp in enumerate(groups):
    t0, t1 = grp[0]["start"], grp[-1]["end"]
    if hidden(t0, t1):
        continue
    nxt = groups[gi + 1][0]["start"] if gi + 1 < len(groups) else t1 + 0.3
    end = fr(min(max(t1 + 0.12, t0 + 0.4), nxt))
    t0 = fr(max(0.1, t0 - 0.03))
    spans = []
    for j, w in enumerate(grp):
        txt = clean(w["text"])
        k = txt in KEY
        cls = "cw key" if k else "cw"
        rot = (-3 if (gi + j) % 2 == 0 else 2) if k else 0
        tape = f'<span class="tape" id="tp-{n}-{j}" style="--r:{rot}deg"></span>' if k else ""
        spans.append(
            f'<span class="{cls}" id="cw-{n}-{j}">{tape}<span class="mask"><span class="tx" id="tx-{n}-{j}">{html.escape(txt)}</span></span>'
            f'<span class="ball" id="bl-{n}-{j}"></span></span>'
        )
    ch.append(f'<div id="cg-{n}" class="clip cg" data-start="{t0}" data-duration="{fr(end - t0)}" data-track-index="0">{"".join(spans)}</div>')
    cj.append(f'tl.fromTo("#cg-{n}", {{opacity: 0}}, {{opacity: 1, duration: 0.01}}, {t0});')
    for j, w in enumerate(grp):
        k = clean(w["text"]) in KEY
        # every word is in place from the group start, revealed by a rise; the spoken word gets the ball
        rt = fr(t0 + j * 0.05)
        cj.append(f'tl.fromTo("#tx-{n}-{j}", {{yPercent: 105}}, {{yPercent: 0, duration: 0.22, ease: "expo.out"}}, {rt});')
        if k:
            cj.append(f'tl.fromTo("#tp-{n}-{j}", {{scaleX: 0}}, {{scaleX: 1, duration: 0.2, ease: "power4.out"}}, {rt});')
        ws_t = fr(max(t0, w["start"]))
        we_t = fr(max(ws_t + 0.12, min(w["end"], grp[j + 1]["start"] if j + 1 < len(grp) else end - 0.05)))
        cj.append(f'tl.fromTo("#bl-{n}-{j}", {{scale: 0, y: -30}}, {{scale: 1, y: 0, duration: 0.18, ease: "back.out(3)"}}, {ws_t});')
        cj.append(f'tl.to("#bl-{n}-{j}", {{scale: 0, duration: 0.08, ease: "power2.in"}}, {we_t});')
        if not k:
            cj.append(f'tl.fromTo("#tx-{n}-{j}", {{color: "#ffffff"}}, {{color: "#ffe28a", duration: 0.06}}, {ws_t});')
            cj.append(f'tl.to("#tx-{n}-{j}", {{color: "#ffffff", duration: 0.1}}, {we_t});')
    # exit: words drop back into their masks
    for j in range(len(grp)):
        cj.append(f'tl.to("#tx-{n}-{j}", {{yPercent: -105, duration: 0.12, ease: "power3.in"}}, {fr(end - 0.13)});')
    cj.append(f'tl.set("#cg-{n}", {{opacity: 0}}, {fr(end - 0.001)});')
    n += 1

captions = f"""<template>
  <style>
    #root {{ position: absolute; inset: 0; overflow: visible; }}
    .cg {{ position: absolute; left: 60px; right: 60px; top: 1110px; display: flex; flex-wrap: wrap; justify-content: center;
           align-items: center; gap: 6px 22px; overflow: visible; opacity: 0; }}
    .cw {{ position: relative; display: inline-flex; align-items: center; padding-bottom: 34px; }}
    .mask {{ display: inline-block; overflow: hidden; padding: 4px 2px 0; }}
    .tx {{ display: inline-block; font-family: "League Gothic", sans-serif; font-size: 118px; line-height: 0.95;
           letter-spacing: 0.01em; text-transform: uppercase; color: #fff;
           text-shadow: 0 4px 0 #0b3d24, 0 10px 24px rgba(0,0,0,.55); }}
    .key .tx {{ font-family: "Archivo Black", sans-serif; font-size: 70px; line-height: 1.12; color: #111;
                text-shadow: none; padding: 0 18px; }}
    .tape {{ position: absolute; left: -6px; right: -6px; top: 2px; bottom: 32px; background: linear-gradient(180deg, #ffe07a, #f5c542 55%, #d99a1e);
             transform: rotate(var(--r)) skewX(-10deg); transform-origin: left center; border-radius: 6px;
             box-shadow: 0 10px 26px rgba(0,0,0,.45), inset 0 -6px 0 rgba(0,0,0,.12); }}
    .ball {{ position: absolute; left: 50%; bottom: 0; width: 34px; height: 34px; margin-left: -17px; border-radius: 50%;
             background: radial-gradient(circle at 35% 30%, #fff 0 12%, #ff6b5f 22%, #d4201a 60%, #7d0d0a 100%);
             box-shadow: 0 6px 10px rgba(0,0,0,.45); transform: scale(0); }}
  </style>
  <div id="root" data-composition-id="captions" data-width="{W}" data-height="{H}">
    {chr(10).join("    " + x for x in ch).strip()}
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
    {chr(10).join("    " + x for x in cj).strip()}
    window.__timelines["captions"] = tl;
  </script>
</template>
"""
open(os.path.join(ROOT, "compositions/captions.html"), "w").write(captions)

# ---------- transcript files ----------
with open(os.path.join(ROOT, "TRANSCRIPT.md"), "w") as f:
    f.write("# Transkrip\n\n## Penuh (sumber IMG_6137.MOV)\n\n")
    for s in E["full_transcript"]:
        f.write(f"- `{s[0]:05.2f}–{s[1]:05.2f}` {s[2]}\n")
    f.write("\n## Selepas suntingan (masa dalam video akhir)\n\n")
    for g in segs:
        txt = " ".join(w["text"] for w in cap_words if w["seg"] == g["name"])
        f.write(f"- `{g['o0']:05.2f}–{g['o1']:05.2f}` **{g['name']}** ({g['s0']:.2f}–{g['s1']:.2f} sumber): {txt}\n")
    f.write(f"- `{TALK_END:05.2f}–{END0:05.2f}` **montaj** b-roll persiapan\n- `{END0:05.2f}–{TOTAL:05.2f}` **kad penutup**\n")

print(json.dumps({"talk_end": TALK_END, "montage_end": END0, "total": TOTAL,
                  "segs": [(g["name"], g["o0"], g["o1"]) for g in segs], "groups": n}, indent=0))
