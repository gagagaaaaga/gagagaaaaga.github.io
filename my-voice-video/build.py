"""Write the HyperFrames project: one composition per chapter, plus the narration.

    python build.py
    cd project && npx hyperframes render
"""
from __future__ import annotations

import json
import shutil

import numpy as np
import soundfile as sf

from film import CSS, HERE, WORDS, esc
from scenes import SCENES

CARD, GAP, RATE = 2.4, 0.45, 24000
OUT = HERE / "project"


def narration(k: int) -> np.ndarray:
    audio, _ = sf.read(HERE / f"narration/{k:03d}.ogg")
    loud = np.flatnonzero(np.abs(audio) > 0.01)
    return audio[max(0, loud[0] - 1200) : loud[-1] + 3600]


def bars(audio: np.ndarray, key: str) -> str:
    """The app's own recording waveform, drawn from this chapter's narration."""
    level = np.array([np.abs(p).max() for p in np.array_split(audio[: RATE * 9], 144)])
    level = np.sqrt(level / level.max())
    return "".join(f'<rect class="{key}-bar" x="{96 + i * 12}" y="{840 - 110 * v:.0f}" width="7" height="{max(5, 220 * v):.0f}" fill="#ffb703"/>' for i, v in enumerate(level))


def chapter(key: str, title: str, numbers: list[int]) -> tuple[str, float, list[np.ndarray]]:
    clips = [narration(k) for k in numbers]
    body = [
        f'<section id="{key}-card" class="clip card" data-start="0" data-duration="{CARD}" data-track-index="1"><h1 id="{key}-title">{esc(title)}</h1>'
        f'<svg viewBox="0 0 1920 1080" width="1920" height="1080" style="position:absolute;inset:0">{bars(clips[0], key)}</svg></section>'
    ]
    tweens = [
        f'tl.fromTo("#{key}-title",{{opacity:0,y:24}},{{opacity:1,y:0,duration:.5,ease:"power3.out"}},.05);',
        f'tl.fromTo(".{key}-bar",{{scaleY:.03,transformOrigin:"50% 50%"}},{{scaleY:1,duration:.5,ease:"power2.out",stagger:.009}},.15);',
    ]
    at, sound = CARD, [np.zeros(int(CARD * RATE))]
    for k, clip in zip(numbers, clips):
        scene = SCENES[k]()
        length = len(clip) / RATE + GAP
        body.append(
            f'<section id="s{k}" class="clip scene" data-start="{at:.3f}" data-duration="{length:.3f}" data-track-index="1" '
            f'style="background:{scene.look["bg"]}">{scene.body()}</section>'
        )
        tweens.append(f'B={at:.3f};tl.fromTo("#s{k}-head",{{opacity:0,y:16}},{{opacity:1,y:0,duration:.4,ease:"power3.out"}},B);')
        tweens += scene.tweens
        sound += [clip, np.zeros(int(round(length * RATE)) - len(clip))]
        at += length
    page = (
        f'<template><style>{CSS}</style><div id="root" data-composition-id="{key}" data-width="1920" data-height="1080" data-duration="{at:.3f}">'
        + "".join(body)
        + f'</div><script>window.__timelines=window.__timelines||{{}};{{const tl=gsap.timeline({{paused:true}});let B=0;\n'
        + "\n".join(tweens)
        + f'\ntl.set({{}},{{}},{at:.3f});window.__timelines["{key}"]=tl;}}</script></template>'
    )
    (OUT / "compositions" / f"{key}.html").write_text(page, encoding="utf-8")
    return key, at, sound


def main() -> None:
    (OUT / "compositions").mkdir(parents=True, exist_ok=True)
    shutil.copy(HERE / "src/screenshot.png", OUT / "assets/screenshot.png")
    titles = list(dict.fromkeys(w["chapter"] for w in WORDS))
    hosts, start, sound, plan = [], 0.0, [], []
    for c, title in enumerate(titles, 1):
        key, length, clips = chapter(f"c{c:02d}", title, [w["i"] for w in WORDS if w["chapter"] == title])
        # Whole frames, so each chapter can be rendered on its own and joined exactly.
        frames = int(np.ceil(length * 30))
        clips.append(np.zeros(int(frames * RATE / 30) - sum(map(len, clips))))
        sound += clips
        hosts.append(
            f'<div id="{key}" data-composition-id="{key}" data-composition-src="compositions/{key}.html" data-start="{start:.4f}" '
            f'data-duration="{frames / 30:.4f}" data-track-index="1" data-track-kind="graphics" data-width="1920" data-height="1080"></div>'
        )
        plan.append({"key": key, "title": title, "start": start, "frames": frames})
        start += frames / 30
    sf.write(OUT / "assets/narration.wav", np.concatenate(sound), RATE)
    (OUT / "chapters.json").write_text(json.dumps(plan, indent=1), encoding="utf-8")
    (OUT / "index.html").write_text(
        '<!doctype html><html lang="en"><head><meta charset="utf-8"><title>My Voice backend</title><script src="assets/gsap.min.js"></script>'
        "<style>html,body{margin:0;background:#14110f}</style></head><body>"
        f'<div id="root" data-composition-id="main" data-start="0" data-duration="{start:.4f}" data-fps="30" data-width="1920" data-height="1080">'
        + "".join(hosts)
        + f'<audio id="narration" src="assets/narration.wav" data-start="0" data-duration="{start:.4f}" data-track-index="2" data-volume="1"></audio></div>'
        '<script>window.__timelines=window.__timelines||{};window.__timelines["main"]=gsap.timeline({paused:true});</script></body></html>',
        encoding="utf-8",
    )
    print(f"{len(titles)} chapters, {start / 60:.1f} minutes")


if __name__ == "__main__":
    main()
