"""The 65 scenes, one per paragraph of narration."""
from __future__ import annotations


import numpy as np
import soundfile as sf
from PIL import Image

from film import DARK, HERE, STAGE, Scene, code, find

A = "server.py"


def L(start, count=1, after="", path=A):
    return find(path, start, count, after)


def opening():
    s = Scene(0, "The backend of My Voice")
    s.html.append('<img class="shot" id="s0-shot" src="assets/screenshot.png" style="left:96px;top:200px;width:1000px">')
    y = 262
    for phrase, name in [
        ("process architecture", "Process architecture"), ("API contract", "API contract"), ("concurrency model", "Concurrency model"),
        ("signal processing", "Signal processing"), ("internals of the speech", "Speech model internals"), ("security boundary", "Security boundary"), ("trade-offs", "Trade-offs and weak spots"),
    ]:
        s.text(1180, y, name, 46, phrase, bold=True)
        y += 88
    return s


def monolith(number=1):
    s = Scene(1, "One process owns everything")
    s.box(620, 230, 700, 700, "", kind="frame", at="One Python process")
    s.text(650, 284, "Python process", 30, "One Python process", color="soft")
    s.box(680, 320, 580, 160, "HTTP server", "requests in, JSON and audio out", "HTTP server")
    s.box(680, 510, 580, 160, "Persistence", "folders and files", "persistence layer")
    s.box(680, 700, 580, 160, "Model runtime", "VoxCPM2 on PyTorch", "model runtime")
    for y, phrase, name in [(320, "no message broker", "Message broker"), (510, "no database", "Database"), (700, "no separate inference", "Inference service")]:
        s.box(1420, y, 400, 160, name, at=phrase, kind="ghost")
        s.cross(1450, y + 30, 340, 100, s.when(phrase) + 0.5)
    s.box(96, 320, 380, 160, "Browser page", "one HTML file, plain JS", "client is a single")
    s.arrow([(476, 400), (680, 400)], "client is a single", both=True)
    s.arrow([(680, 440), (476, 440)], "served by that same")
    s.text(286, 524, "served by that same process", 28, "served by that same", "middle", "soft")
    return s


def local_first():
    s = Scene(2, "Built for one machine")
    for x, phrase, title, sub in [(96, "one machine", "1 machine", "no network hop"), (680, "one GPU", "1 GPU", "one job at a time"), (1264, "usually one user", "1 user", "usually")]:
        s.box(x, 230, 560, 210, title, sub, phrase, "go", 64)
    s.text(96, 560, "What splitting it into services would add", 40, "Splitting it into", bold=True)
    for x, phrase, title, sub in [(96, "serialization", "Serialization", "encode and decode at every hop"), (680, "process supervision", "Process supervision", "something must restart each part"), (1264, "partial failure modes", "Partial failure", "one part down, the others up")]:
        s.box(x, 610, 560, 180, title, sub, phrase)
    s.text(96, 900, "Scaling benefit in return: none", 44, "no scaling benefit", color="go", bold=True)
    return s


def units():
    return code(3, "Four units of code", A, [L("class Engine:", 2), L("def split_text", 2), L("def clean_recording", 2), L("class Voice:", 2), L("class Handler", 3)], [
        ("Engine wraps", ("class Engine", 2), "Engine: the model and its lifecycle"),
        ("Voice is the domain", ("class Voice", 2), "Voice: the domain object, one per folder on disk"),
        ("Handler is the transport", ("class Handler", 3), "Handler: turns HTTP into method calls"),
        ("pair of pure functions", [("def split_text", 2), ("def clean_recording", 2)], "Pure functions: the output depends only on the input"),
        ("so those two can", [("def split_text", 2), ("def clean_recording", 2)], "Testable without a server or a GPU"),
    ])


def bat():
    return code(4, "Stage one: a thin shim", "start.bat", [(1, 9)], [
        ("thin shim", ("@echo off", 9), "start.bat only finds things and hands over"),
        ("changes to its own", 'cd /d "%~dp0"', "%~dp0 is the folder this file sits in"),
        ("sibling files exist", ("if not exist", 3), "Are the app's other files here?"),
        ("Windows launcher", ("py -3.11 --version", 2), "py finds Python 3.11"),
        ("inside a zip", ("if not exist", 3), "Opened inside a zip, only start.bat gets extracted"),
    ], "bat")


def bootstrap():
    p = "start.py"
    return code(5, "Stage two: an isolated environment", p, [L("WITH_NVIDIA =", 2, path=p), L("def has_nvidia_card", 3, path=p), L("if has_nvidia_card()", 4, path=p), L("if not PYTHON.exists()", 4, path=p)], [
        ("builds a virtual", ("if not PYTHON.exists()", 2), "A private interpreter and package folder"),
        ("probes for a CUDA", ("def has_nvidia_card", 3), "Exit code 0 means an NVIDIA driver answered"),
        ("which PyTorch package index", ("if has_nvidia_card()", 4), "The answer picks the package index"),
        ("CUDA 12.8 builds", "WITH_NVIDIA =", "cu128: built for CUDA 12.8"),
        ("CPU-only builds", "WITHOUT_NVIDIA =", "cpu: works anywhere, but slower"),
    ])


def pins():
    return code(6, "Exact versions, on purpose", "requirements.txt", [(1, 10)], [
        ("pinned to exact", ("voxcpm==", 8), "== means this version and no other"),
        ("important pin", ("# Exact versions", 2), "Torch 2.11.0 goes in first, from start.py"),
        ("calls torch.jit.script", "voxcpm==", "The model library calls torch.jit.script"),
        ("the import fails", "# Exact versions", "Gone in Torch 2.16, so the import crashes"),
        ("no lock file", ("voxcpm==", 8), "Not covered: the packages these packages need"),
    ], "text")


def sentinel():
    p = "start.py"
    return code(7, "Setup you can run twice", p, [L("READY = ", 1, path=p), L("pip(\"--upgrade\"", 4, path=p), L("if not READY.exists()", 9, path=p)], [
        ("sentinel file", "READY = ", "A sentinel: its existence is the message"),
        ("only after every", ('pip("--upgrade"', 4), "Written last, so it means every step succeeded"),
        ("setup idempotent", ("if not READY.exists()", 3), "Idempotent: run it again, land in the same state"),
        ("died halfway", ("except (subprocess", 5), "A failed run leaves no marker, so the next run retries"),
    ])


def order():
    return code(8, "Startup order matters", A, [L("try:", 6, "Handler.hosts = {"), L("print(f\"My Voice", 5)], [
        ("binds its socket", "server = Server((", "1. Claim port 8766"),
        ("data migration", "adopt_first_version()", "2. Move old files to the new layout"),
        ("start loading the model", "threading.Thread(", "3. Load the model in the background"),
    ], columns=88)


def single_instance():
    return code(9, "The port is the lock", A, [L("class Server", 3), L("try:", 4, "Handler.hosts = {")], [
        ("single-instance lock", "server = Server((", "Only one process can hold the port"),
        ("the bind fails", ("except OSError", 2), "A second copy exits before touching shared state"),
        ("address reuse by default", ("class Server", 3), "Python's HTTP server allows address reuse by default"),
        ("a second process bind", "# On Windows", "On Windows, that lets two programs share one port"),
        ("disable it on Windows", "allow_reuse_address", "Off on Windows, on everywhere else"),
    ], columns=84)


def states():
    s = Scene(10, "Alive before it is ready")
    s.box(96, 230, 1728, 130, "Main thread: HTTP server answers from the first second", at="HTTP layer is available", kind="go", size=40)
    s.box(96, 480, 420, 180, "loading", "daemon thread", "loads on a daemon", mono=True, size=46)
    s.arrow([(516, 540), (900, 470)], "three states")
    s.arrow([(516, 600), (900, 700)], "three states")
    s.box(900, 400, 420, 150, "ready", at="three states", mono=True, size=46)
    s.box(900, 630, 420, 150, "failed", at="three states", mono=True, size=46)
    s.text(96, 720, "Ends with the process,\nso Ctrl+C works mid-load", 32, "Control C", color="soft")
    s.text(1380, 440, "Liveness", 44, "liveness and readiness", bold=True)
    s.text(1380, 490, "is the process answering?", 32, "liveness and readiness", color="soft")
    s.text(1380, 600, "Readiness", 44, "readiness are separate", bold=True)
    s.text(1380, 650, "can it do inference yet?", 32, "readiness are separate", color="soft")
    return s


def polling():
    s = Scene(11, "Asking until the answer changes")
    s.box(96, 210, 420, 100, "Browser page", size=36)
    s.box(1080, 210, 420, 100, "Server", size=36)
    s.raw('<path d="M306 310V960M1290 310V960" stroke="#d98a93" stroke-width="3" stroke-dasharray="4 12"/>')
    t = s.when("polling the state")
    for k, (state, y) in enumerate([("loading", 390), ("loading", 550), ("ready", 710)]):
        a = t + k * 1.6
        s.arrow([(306, y), (1290, y)], a, "GET /api/state", ly=y - 16)
        s.arrow([(1290, y + 58), (306, y + 58)], a + 0.6, state, ly=y + 46, color="go" if state == "ready" else "soft")
        if k:
            s.text(270, y - 40, "3 s", 30, a, "end", "soft")
    s.text(1560, 420, "Alternatives", 38, "Server-sent events", bold=True)
    s.text(1560, 475, "server-sent events\nWebSocket", 30, "Server-sent events", color="soft")
    s.text(1560, 640, "Polling", 38, "polling is stateless", bold=True)
    s.text(1560, 695, "no state to keep", 30, "polling is stateless", color="soft")
    s.text(1560, 740, "heals after a\ndropped request", 30, "recovers by itself", color="soft")
    return s


def snapshot():
    return code(12, "One read returns the whole picture", A, [L('elif path == "/api/state"', 7)], [
        ("aggregate snapshot", ('elif path == "/api/state"', 7), "GET /api/state: everything the page needs, in one reply"),
        ("engine status", ('"status"', 2), "Engine status"),
        ("passage catalogue", '"passages"', "The passages to read"),
        ("every voice with", '"voices"', "Every voice, with what it has recorded"),
        ("coarse-grained read", ('elif path == "/api/state"', 7), "Coarse-grained: more data than needed, never out of step"),
    ])


def endpoints():
    s = Scene(13, "Voices and recordings as resources", DARK)
    rows = [
        ("creates a voice", "POST", "/api/voices", "create a voice"),
        ("uploads raw wave", "POST", "/api/voices/{id}/record/{passage}", "upload a take, as raw WAV bytes"),
        ("DELETE on a voice", "DELETE", "/api/voices/{id}", "remove a voice"),
        ("or on one recording", "DELETE", "/api/voices/{id}/record/{passage}", "remove one take"),
    ]
    times = [s.when(r[0]) for r in rows]
    for k, (_, verb, path, what) in enumerate(rows):
        y = 280 + k * 130
        s.text(96, y, verb, 38, times[k], color="go", mono=True, bold=True)
        s.text(290, y, path, 36, times[k], mono=True)
        s.text(1230, y, what, 34, times[k], color="soft")
    s.from_word = 0
    s.text(96, 850, "The passage ID is the key, so a retake replaces the old take", 38, "replace-by-key", color="go", bold=True)
    s.text(96, 910, "Same request twice, same result: strictly, this should be a PUT", 38, "Strictly by HTTP", color="ink")
    return s


def speak_api():
    s = Scene(14, "POST /api/speak", DARK)
    s.text(96, 210, "Request", 34, 0.2, color="soft")
    s.text(1000, 210, "Response", 34, "response carries", color="soft")
    s.from_word = 0
    for k, (phrase, line) in enumerate([("voice ID", '"voice": "3f9a1c07",'), ("a passage ID", '"passage": "relaxed-1",'), ("the text", '"text": "Hello there.",'), ("a step count", '"steps": 10')]):
        s.text(140, 330 + k * 62, line, 36, phrase, mono=True)
    s.raw('<text x="96" y="272" font-size="36" class="mono" fill="#b8aaa0">{</text><text x="96" y="576" font-size="36" class="mono" fill="#b8aaa0">}</text>')
    s.text(140, 640, "steps is clamped to 5 through 30", 32, "clamped between", color="go")
    s.arrow([(760, 400), (960, 400)], "connection stays open", "one open connection", ly=450, lx=860)
    for k, (phrase, line) in enumerate([("URL to the finished", '"url": "/audio/3f9a1c07/spoken/…wav",'), ("audio duration", '"seconds": 6.0,'), ("wall-clock time", '"took": 3.0')]):
        s.text(1040, 330 + k * 62, line, 34, phrase, mono=True)
    s.raw('<text x="1000" y="272" font-size="36" class="mono" fill="#b8aaa0">{</text><text x="1000" y="514" font-size="36" class="mono" fill="#b8aaa0">}</text>', "response carries")
    s.text(96, 790, "real-time factor", 40, "real-time factor", bold=True)
    s.text(96, 870, "took ÷ seconds = 3.0 ÷ 6.0 = 0.5", 56, "real-time factor", mono=True, color="go")
    s.text(96, 940, "Below 1 is faster than playback. Example values.", 32, "Below one", color="soft")
    return s


def errors():
    return code(15, "Every error leaves through one door", A, [L("if size > MAX_UPLOAD", 4), L("except (ValueError, sf", 5)], [
        ("one place", ("except (ValueError", 5), "One place maps exceptions to status codes"),
        ("raises a value error", ("except (ValueError", 2), "400: the caller can fix it, and the message says how"),
        ("JSON decode error", ("except (ValueError", 2), "Bad JSON is a ValueError subclass, so it lands here too"),
        ("get a 413", ("if size > MAX_UPLOAD", 4), "413: refused before the body is read"),
        ("becomes a 500", ("except Exception", 3), "500: our bug, with a stack trace on the console"),
    ])


def gil():
    s = Scene(16, "Threads that mostly wait")
    names = [("Handler thread 1", 0), ("Handler thread 2", 1), ("GPU", 2)]
    for name, k in names:
        s.text(96, 330 + k * 170, name, 36, "thread-per-connection" if k < 2 else "on the GPU", bold=True)
        s.raw(f'<rect x="480" y="{285 + k * 170}" width="1344" height="70" rx="8" fill="#741522"/>', "thread-per-connection" if k < 2 else "on the GPU")
        s.from_word = 0
    def bar(x, y, w, at, c="#f3c9c2"):
        s.raw(f'<rect x="{x}" y="{y}" width="{w}" height="70" rx="8" fill="{c}"/>', at)
    g = "global interpreter lock"
    for x, k in [(480, 0), (560, 1), (1580, 0), (1680, 1)]:
        bar(x, 285 + k * 170, 60, g)
    s.text(660, 330, "waiting on I/O", 30, "mostly wait on", color="soft")
    s.text(740, 500, "waiting on I/O", 30, "mostly wait on", color="soft")
    bar(660, 285 + 340, 880, "heavy work runs", "#ffb703")
    s.text(1100, 670, "native code, lock released", 32, "heavy work runs", "middle", "#2a1a00", True)
    s.text(96, 860, "The GIL lets one thread run Python bytecode at a time.", 38, g)
    s.text(96, 920, "Here, almost nobody wants it for long.", 38, "isn't the bottleneck", color="go", bold=True)
    return s


def mutex():
    return code(17, "One generation at a time", A, [L("def speak(self, text: str", 16)], [
        ("serialized by a mutex", "with self.lock", "Mutual exclusion: one holder, everyone else waits"),
        ("required for correctness", "with self.lock", "Not just to save memory"),
        ("mutable state between", ("wav = self.model.generate", 7), "The model's attention caches change on every step"),
        ("corrupt each other", ("wav = self.model.generate", 7), "Two interleaved runs would overwrite each other"),
        ("entire request", ("with self.lock", 12), "Held for the whole request, across every chunk"),
    ])


def queue():
    s = Scene(18, "An accidental queue")
    for k in range(4):
        s.box(96 + k * 190, 300, 170, 150, "thread", "blocked", "queue of blocked threads", "ghost", 30)
    s.box(960, 300, 300, 150, "lock", at="single worker", kind="go", size=44)
    s.box(1440, 300, 384, 150, "GPU", "single worker", "single worker", size=44)
    s.arrow([(846, 375), (960, 375)], "single worker")
    s.arrow([(1260, 375), (1440, 375)], "single worker")
    for x, p, t, d in [(96, "no fairness guarantee", "No fairness", "threads can jump the line"), (680, "no backpressure", "No backpressure", "nothing says “too busy”"), (1264, "no cancellation", "No cancellation", "a closed tab still uses the GPU")]:
        s.box(x, 620, 560, 200, t, d, p, size=44)
    return s


def job_queue():
    s = Scene(19, "The upgrade path: a real job queue")
    s.text(96, 230, "For one user, the lock is enough.", 38, "that's acceptable", color="soft")
    s.box(96, 340, 330, 170, "Client", at="replace it with", size=42)
    s.box(720, 340, 460, 170, "Bounded queue", "full means “try later”", "bounded job queue", "go", 42)
    s.arrow([(426, 390), (720, 390)], "speak endpoint", "POST", ly=370)
    s.arrow([(720, 460), (426, 460)], "202 Accepted", "202 + job ID", ly=500)
    s.box(1444, 340, 380, 170, "Worker", "owns the GPU", "dedicated worker", size=42)
    s.arrow([(1180, 425), (1444, 425)], "dedicated worker")
    for k in range(4):
        s.box(720 + k * 276, 690, 236, 110, f"chunk {k + 1}", at="between chunks", size=32)
        if k:
            s.raw(f'<circle cx="{702 + k * 276}" cy="745" r="13" fill="#ffb703"/>', "between chunks")
    s.text(720, 870, "At each dot: has this job been cancelled?", 34, "between chunks", color="go", bold=True)
    return s


def capture():
    p = "index.html"
    return code(20, "Raw samples from the microphone", p, [L("registerProcessor('tap'", 3, path=p), L("const stream = await navigator", 6, path=p)], [
        ("in an AudioWorklet", ("registerProcessor", 3), "Runs on the browser's real-time audio thread"),
        ("raw floating-point", "process(inputs)", "Copies each block of float samples out"),
        ("Echo cancellation", "echoCancellation", "All three requested off"),
        ("nonlinear, time-varying", "echoCancellation", "Their artifacts would be learned as part of the voice"),
    ], "javascript", columns=92)


def decode():
    return code(21, "From bytes to numbers", A, [L("def clean_recording", 6)], [
        ("On the server", ("def clean_recording", 2), "The browser sent 16-bit PCM: plain amplitude values"),
        ("32-bit floats", "sf.read", "Decoded to 32-bit floats, one column per channel"),
        ("channels to mono", "audio.mean", "Average the channels into one"),
    ])


def recording():
    """The app's own sums, run on the stand-in recording from the download page."""
    audio, rate = sf.read(HERE / "src/stand-in.mp3", always_2d=True)
    audio = audio.mean(axis=1)
    quiet_room = np.random.default_rng(2).normal(0, 0.0012, len(audio) + 2 * int(rate * 0.44))
    audio = np.pad(audio, int(rate * 0.44)) + quiet_room
    frame = int(rate * 0.02)
    count = len(audio) // frame
    level = np.sqrt((audio[: count * frame].reshape(count, frame) ** 2).mean(axis=1) + 1e-12)
    return audio, rate, frame, level


def envelope_art(s, level, x0=96, w=1728, base=860, tall=560):
    top = level.max()
    step = w / len(level)
    bars = "".join(f'<rect x="{x0 + k * step:.1f}" y="{base - tall * v / top:.1f}" width="{max(1.2, step * 0.72):.1f}" height="{max(2, tall * v / top):.1f}"/>' for k, v in enumerate(level))
    return bars, (lambda v: base - tall * v / top), step


def envelope():
    _, _, _, level = recording()
    loud, quiet = np.percentile(level, 90), np.percentile(level, 5)
    s = Scene(22, "How loud is each 20 milliseconds?", DARK)
    bars, y, _ = envelope_art(s, level)
    s.raw(f'<g fill="#b8aaa0">{bars}</g>', "non-overlapping")
    s.text(96, 200, "RMS level of every 20 ms frame. The download page's sample, with faint room noise added.", 30, "root mean square", color="soft")
    s.raw(f'<path d="M96 {y(loud):.0f}H1824" stroke="#ffb703" stroke-width="5"/>', "90th percentile")
    s.text(1824, y(loud) - 16, "90th percentile: speech level", 34, "90th percentile", "end", "go", True)
    s.raw(f'<path d="M96 {y(quiet) - 3:.0f}H1824" stroke="#ff9d8f" stroke-width="5"/>', "5th percentile")
    s.text(96, 915, "5th percentile: noise floor", 34, "5th percentile", color="#ff9d8f", bold=True)
    s.text(1824, 915, "Robust: one click barely moves a percentile", 34, "robust statistics", "end")
    return s


def threshold():
    _, _, frame, level = recording()
    loud, quiet = np.percentile(level, 90), np.percentile(level, 5)
    cut = max(loud * 0.05, quiet * 2)
    pad_level = level
    voiced = np.flatnonzero(pad_level > cut)
    s = Scene(23, "Finding where the voice starts and ends", DARK)
    db = 20 * np.log10(pad_level / loud)
    x0, w, step = 96, 1728, 1728 / len(db)
    yy = lambda d: 330 + (min(3, d) - 3) * -520 / 63
    bars = "".join(f'<rect x="{x0 + k * step:.1f}" y="{yy(max(-60, d)):.1f}" width="{step * 0.72:.1f}" height="{850 - yy(max(-60, d)):.1f}" fill="{"#f6efe9" if pad_level[k] > cut else "#6a5d55"}"/>' for k, d in enumerate(db))
    s.raw(bars, 0.2)
    s.text(96, 200, "The same recording in decibels", 30, 0.2, color="soft")
    a = yy(20 * np.log10(0.05))
    b = yy(20 * np.log10(quiet * 2 / loud))
    s.raw(f'<path d="M96 {a:.0f}H1824" stroke="#ffb703" stroke-width="5"/>', "26 decibels down")
    s.text(1824, 262, "Yellow: 26 dB under the speech level", 32, "26 decibels down", "end", "go", True)
    s.raw(f'<path d="M96 {b:.0f}H1824" stroke="#ff9d8f" stroke-width="5"/>', "6 decibels up")
    s.text(1824, 304, "Pink: 6 dB over the noise floor", 32, "6 decibels up", "end", "#ff9d8f", True)
    pad = 7.5
    left, right = x0 + (voiced[0] - pad) * step, x0 + (voiced[-1] + 1 + pad) * step
    s.raw(f'<rect x="96" y="330" width="{left - 96:.0f}" height="522" fill="#14110f" opacity=".8"/><rect x="{right:.0f}" y="330" width="{1824 - right:.0f}" height="522" fill="#14110f" opacity=".8"/>', "Trimming runs")
    s.raw(f'<path d="M{left:.0f} 330V880M{right:.0f} 330V880" stroke="#ffb703" stroke-width="6"/>', "Trimming runs")
    s.text(left, 925, "150 ms of padding on each side", 34, "150 milliseconds", color="go", bold=True)
    s.text(right, 925, "Pauses inside are kept", 34, "Pauses in the middle", "end")
    return s


def gates():
    return code(24, "Warnings, and hard stops", A, [L("if len(trimmed) / rate < 4", 10)], [
        ("Clipping is flagged", ("np.abs(audio) > 0.99", 2), "More than 1 sample in 10,000 near full scale"),
        ("Clipping is unrecoverable", ("np.abs(audio) > 0.99", 2), "The real peaks are gone, so only a retake helps"),
        ("noise check compares", ("20 * np.log10(loud / quiet)", 2), "Speech less than 20 dB above the noise floor"),
        ("These are warnings", ("notes = []", 7), "Notes go back with the saved take"),
        ("Hard failures", ("if len(trimmed)", 2), "Errors: silence, only noise, or under 4 seconds"),
    ])


def normalize():
    audio, rate, _, _ = recording()
    s = Scene(25, "Same peak every time", DARK)
    n = 430
    seg = np.abs(audio[: len(audio) // n * n].reshape(n, -1)).max(axis=1)
    seg = seg / seg.max()
    def wave(scale, color, ident):
        step = 1500 / n
        return "".join(f'<rect x="{96 + k * step:.1f}" y="{-v * scale:.1f}" width="2.4" height="{max(2, 2 * v * scale):.1f}" fill="{color}"/>' for k, v in enumerate(seg))
    i = s.raw(f'<g transform="translate(0 560)"><g id="s25-wave">{wave(300, "#f6efe9", 0)}</g></g>')
    s.tweens.append('tl.set("#s25-wave",{scaleY:.32,svgOrigin:"0 0"},B);')
    t = s.when("peak normalization to")
    s.tweens.append(f'tl.fromTo("#s25-wave",{{scaleY:.32,svgOrigin:"0 0"}},{{scaleY:.7,svgOrigin:"0 0",duration:1.1,ease:"power3.inOut"}},B+{t:.2f});')
    s.raw('<path d="M96 350H1620M96 770H1620" stroke="#ffb703" stroke-width="4"/>', "peak normalization to")
    s.text(1650, 340, "0.7", 52, "peak normalization to", color="go", bold=True)
    s.text(1650, 385, "about −3 dB", 28, "3 decibels below", color="soft")
    s.raw('<path d="M96 260H1620M96 860H1620" stroke="#6a5d55" stroke-width="3" stroke-dasharray="10 9"/>')
    s.text(1650, 268, "1.0 full scale", 28, None, color="soft")
    s.text(96, 930, "One gain for every sample keeps the dynamics", 34, "single linear gain", bold=True)
    s.text(1824, 930, "Better match by ear: a LUFS target", 34, "loudness-based target", "end", "go", True)
    return s


def tree():
    s = Scene(26, "The database is a folder", DARK)
    rows = [
        ("Persistence is the", 0, "voices/", ""),
        ("Each voice is", 1, "3f9a1c07/", "8 random hex characters = 32 bits"),
        ("JSON metadata file", 2, "voice.json", "name and creation time"),
        ("a recordings folder", 2, "recordings/", ""),
        ("keyed by passage", 3, "relaxed-1.wav", "file name = passage ID"),
        ("a spoken folder", 2, "spoken/", ""),
        ("timestamped outputs", 3, "20261225-014512-482913.wav", "file name = when it was made"),
    ]
    for k, (p, depth, name, what) in enumerate(rows):
        y = 270 + k * 96
        s.text(96 + depth * 84, y, name, 44, p, mono=True, bold=depth < 2)
        if what:
            s.text(1130, y, what, 34, p, color="go" if k == 1 else "soft")
    return s


def surrogate():
    return code(27, "An ID that means nothing", A, [L("voice = cls(secrets.token_hex(4))", 5), L("def all(cls)", 3)], [
        ("surrogate key", "secrets.token_hex(4)", "Surrogate key: an ID with no business meaning"),
        ("display name is only", "about = {", "The name is only data, so any characters are safe"),
        ("scans the directory", ("def all(cls)", 3), "Listing reads every voice.json: linear time"),
        ("only source of truth", ("def all(cls)", 3), "No index, no cache, nothing to invalidate"),
    ])


def race():
    s = Scene(28, "Two requests, one name")
    for k, y in enumerate((260, 470)):
        p = "Two simultaneous requests"
        s.from_word = 0
        s.text(96, y + 72, f"Request {'AB'[k]}", 40, p, bold=True)
        s.box(420 + k * 90, y, 420, 120, "Is “Sam” free?", "yes", "both pass", size=34)
        s.box(1130 + k * 90, y, 420, 120, "Create “Sam”", at="time-of-check to", kind="go", size=34)
        s.arrow([(840 + k * 90, y + 60), (1130 + k * 90, y + 60)], "time-of-check to")
    s.text(96, 690, "Time-of-check to time-of-use: the answer went stale before it was used", 38, "time-of-use race", color="go", bold=True)
    s.box(420, 800, 420, 120, "write to a temp file", at="temporary file", size=34)
    s.box(1130, 800, 420, 120, "atomic rename", at="atomic rename", size=34)
    s.arrow([(840, 860), (1130, 860)], "atomic rename")
    s.text(96, 870, "Safe file writes", 40, "standard fix", bold=True)
    return s


def migration():
    return code(29, "Moving old data into the new layout", A, [L("def adopt_first_version", 11)], [
        ("startup migration", ("def adopt_first_version", 2), "Schema evolution, without a database"),
        ("single-voice layout", "old = [", "Version one kept its files next to server.py"),
        ("voice directory", ("named = [", 2), "They move into a voice called “My voice”"),
        ("never overwrites", ("if not target.exists()", 2), "Never overwrites, so it can run on every start"),
    ])


def model_card():
    s = Scene(30, "The model: VoxCPM2")
    s.text(96, 430, "2 billion", 190, "two billion parameters", bold=True, color="go")
    s.text(104, 500, "parameters", 44, "two billion parameters")
    s.text(1120, 340, "Open weights", 60, "open weights", bold=True)
    s.text(1120, 400, "Apache 2.0 license", 38, "Apache 2.0", color="soft")
    for x, w, p, t in [(96, 560, "tokenizer-free", "tokenizer-free"), (690, 420, "diffusion autoregressive", "diffusion"), (1144, 560, "autoregressive", "autoregressive")]:
        s.box(x, 680, w, 150, t, at=p, size=54)
    return s


def wave_path(x, y, w, h, n=60, seed=1):
    rng = np.random.default_rng(seed)
    v = np.abs(np.sin(np.linspace(0, 9, n))) * (0.35 + 0.65 * rng.random(n))
    return "".join(f'<rect x="{x + k * w / n:.0f}" y="{y - a * h:.0f}" width="{w / n * .55:.1f}" height="{max(3, 2 * a * h):.0f}" fill="#ffb703"/>' for k, a in enumerate(v))


def representation():
    s = Scene(31, "Tokens, or continuous vectors")
    s.text(96, 250, "Many speech models", 36, "Many speech models", bold=True)
    s.raw(wave_path(96, 370, 340, 60), "Many speech models")
    s.box(560, 310, 380, 120, "codebook", at="fixed codebook", size=38)
    s.arrow([(450, 370), (560, 370)], "fixed codebook")
    s.arrow([(940, 370), (1060, 370)], "predict those tokens")
    s.text(1090, 384, "417  92  1003  88 …", 42, "predict those tokens", mono=True)
    s.text(1090, 440, "rounded to the nearest entry: detail lost", 32, "throws away detail", color="go", bold=True)
    s.raw('<path d="M96 510H1824" stroke="#d98a93" stroke-width="2"/>', "VoxCPM2 works")
    s.text(96, 590, "VoxCPM2", 36, "VoxCPM2 works", bold=True)
    s.raw(wave_path(96, 740, 340, 60), "continuous vectors")
    s.box(560, 680, 300, 120, "encoder", at="compresses the waveform", size=38)
    s.arrow([(450, 740), (560, 740)], "compresses the waveform")
    rng = np.random.default_rng(3)
    cells = "".join(f'<rect x="{980 + c * 34}" y="{672 + r * 34}" width="30" height="30" fill="#ffb703" opacity="{0.15 + 0.85 * rng.random():.2f}"/>' for r in range(4) for c in range(6))
    s.arrow([(860, 740), (970, 740)], "compact latent space")
    s.raw(cells, "compact latent space")
    s.text(1082, 850, "latents", 34, "compact latent space", "middle", "soft")
    s.box(1300, 680, 260, 120, "decoder", at="matching decoder", size=38)
    s.arrow([(1194, 740), (1300, 740)], "matching decoder")
    s.arrow([(1560, 740), (1640, 740)], "back into sound")
    s.raw(wave_path(1656, 740, 168, 60, 30), "back into sound")
    s.text(560, 920, "Together: a variational autoencoder, or VAE", 34, "back into sound", color="soft")
    return s


def numbers():
    s = Scene(32, "160 milliseconds at a time")
    for x, w, p, big, small in [(96, 420, "16 kilohertz audio", "16,000", "samples a second"), (700, 420, "25 latent vectors", "25", "latents a second,\n64 numbers each"), (1304, 520, "6.25 steps", "6.25", "patches a second")]:
        s.box(x, 220, w, 210, big, small, p, "go" if x > 1300 else "box", 84)
        if x == 96: s.arrow([(516, 325), (700, 325)], "downsamples by 640", "÷ 640")
        if x == 700:
            s.arrow([(1120, 325), (1304, 325)], "Four consecutive", "÷ 4")
    rng = np.random.default_rng(8)
    cells = "".join(f'<rect x="{96 + c * 21}" y="{560 + r * 44}" width="18" height="40" fill="#ffb703" opacity="{0.12 + 0.88 * rng.random():.2f}"/>' for r in range(4) for c in range(64))
    s.from_word = 0
    s.raw(cells, "4 by 64 matrix")
    s.text(1480, 640, "one patch", 40, "4 by 64 matrix", bold=True)
    s.text(1480, 690, "4 × 64 numbers", 32, "4 by 64 matrix", color="soft")
    s.text(1480, 734, "160 ms of sound", 32, "160 milliseconds", color="soft")
    s.text(96, 880, "A 10 second line is about 63 steps", 48, "ten second line", color="go", bold=True)
    return s


def nyquist():
    audio, rate = sf.read(HERE / "src/copy.mp3", always_2d=True)
    audio = audio.mean(axis=1)
    n, hop = 1024, max(1, (len(audio) - 1024) // 860)
    frames = np.stack([audio[k : k + n] * np.hanning(n) for k in range(0, len(audio) - n, hop)])
    mag = 20 * np.log10(np.abs(np.fft.rfft(frames)) + 1e-6)
    top_bin = int(n * 16000 / rate)
    mag = np.clip((mag[:, :top_bin].T[::-1] - mag.max() + 85) / 80, 0, 1)
    ramp = np.array([[20, 17, 15], [140, 28, 43], [255, 183, 3], [255, 244, 238]], float)
    pos = mag * 3
    lo = np.clip(pos.astype(int), 0, 2)
    rgb = ramp[lo] + (ramp[lo + 1] - ramp[lo]) * (pos - lo)[..., None]
    Image.fromarray(rgb.astype(np.uint8)).resize((1300, 620), Image.BICUBIC).save(HERE / "project/assets/spectrogram.png")
    s = Scene(33, "What the microphone never told it", DARK)
    s.html.append('<img id="s33-pic" src="assets/spectrogram.png" style="position:absolute;left:96px;top:250px;width:1300px;height:620px">')
    s.show("s33-pic", "produces 48 kilohertz", 0)
    s.text(96, 210, "Spectrogram of speech this app generated: time runs right, frequency runs up", 30, "produces 48 kilohertz", color="soft")
    for y, t in [(258, "16 kHz"), (570, "8 kHz"), (868, "0")]:
        s.text(1416, y, t, 28, "produces 48 kilohertz", color="soft", mono=True)
        s.from_word = 0
    s.raw('<path d="M96 560H1396" stroke="#fff4ee" stroke-width="5" stroke-dasharray="16 10"/>', "up to 8 kilohertz")
    s.text(1530, 700, "From your\nrecording", 42, "up to 8 kilohertz", bold=True)
    s.text(1530, 380, "Filled in by\nthe decoder", 42, "everything above that", color="go", bold=True)
    s.text(96, 940, "16 kHz in, 48 kHz out. Input can only carry frequencies up to half its sample rate.", 34, "It isn't measured")
    return s


NODES = [
    (96, "Local encoder", "12 layers\npatch → embedding"),
    (548, "Main language\nmodel", "28 layers, width 2048\nwhat comes next"),
    (1000, "Residual\nlanguage model", "8 layers\nfine acoustic detail"),
    (1452, "Diffusion\ntransformer", "12 layers\nmakes the next patch"),
]


def network(number, head, upto, first):
    """The same diagram in four scenes. Each adds the part it explains."""
    s = Scene(number, head)
    for k in range(upto):
        x, t, sub = NODES[k]
        s.box(x, 300, 372, 250, t, sub, first if k == upto - 1 else None, "go" if k == upto - 1 else "box", 38)
        if k:
            s.arrow([(x - 80, 425), (x, 425)], first if k == upto - 1 else None)
            s.from_word = 0
    return s


def net1():
    s = network(34, "Four networks make each patch", 1, "First, a local encoder")
    for k in range(1, 4):
        i = s.box(NODES[k][0], 300, 372, 250, at="four networks", kind="ghost")
        s.from_word = 0
    s.text(96, 700, "Text and audio in one sequence", 38, "single sequence", bold=True)
    for k in range(12):
        audio = k >= 6
        s.raw(f'<rect x="{96 + k * 104}" y="750" width="92" height="92" rx="8" fill="{"#ffb703" if audio else "#f3c9c2"}"/><text x="{142 + k * 104}" y="806" font-size="26" text-anchor="middle" fill="#2a1a00">{"audio" if audio else "text"}</text>', s.when("single sequence") + k * 0.06)
    return s


def net2():
    s = network(35, "The language model plans the speech", 2, "main language model")
    s.text(96, 670, "Causal: each position sees only what came before", 32, "causal", bold=True)
    for k in range(8):
        now = k == 5
        s.raw(f'<rect x="{96 + k * 104}" y="710" width="92" height="92" rx="8" fill="{"#ffb703" if now else "#f3c9c2" if k < 5 else "none"}" stroke="#d98a93" stroke-width="2.5"/>', "attends only to")
    s.text(1000, 670, "Scalar quantization", 36, "scalar quantization", bold=True)
    pts = "M1000 900" + "".join(f" H{1000 + 92 * (k + 1)} V{900 - 24 * (k + 1)}" for k in range(8))
    s.raw(f'<path d="M1000 900L1736 708" stroke="#f3c9c2" stroke-width="3" stroke-dasharray="8 8" fill="none"/><path d="{pts}" stroke="#ffb703" stroke-width="5" fill="none"/>', "rounds each value")
    s.text(1000, 960, "rounding keeps the plan, drops the fine texture", 32, "coarse structure", color="soft")
    return s


def net3():
    s = network(36, "A second model restores the detail", 3, "residual language model")
    s.text(96, 740, "Rounded plan", 38, "quantized state", bold=True)
    s.arrow([(400, 728), (1080, 728), (1080, 552)], "quantized state")
    s.text(96, 860, "Exact audio embedding", 38, "unquantized audio", bold=True)
    s.arrow([(540, 848), (1290, 848), (1290, 552)], "unquantized audio")
    s.text(1400, 790, "Out: what the\nrounding removed", 40, "recovers the acoustic", color="go", bold=True)
    return s


def net4():
    s = network(37, "Each new patch feeds the next one", 4, "diffusion transformer")
    s.arrow([(734, 300), (734, 230), (1580, 230), (1580, 300)], "both of those states", "plan", ly=214, lx=1160)
    s.arrow([(1638, 550), (1638, 730), (282, 730), (282, 550)], "encoded, and fed back", "new patch, fed back in", ly=714, lx=960, color="go")
    for k in range(9):
        s.raw(f'<rect x="{96 + k * 120}" y="820" width="106" height="80" rx="8" fill="#ffb703"/>', s.when("feedback loop") + k * 0.28)
    s.text(1200, 874, "autoregressive", 48, "autoregressive means", bold=True)
    return s


def euler_grid(steps=10):
    """The time grid from voxcpm's UnifiedCFM.forward, with its default coefficient of 1."""
    t = np.linspace(1, 0, steps + 1)
    return t + (np.cos(np.pi / 2 * t) - 1 + t)


def flow():
    """A two-dimensional toy: points follow the straight-line flow from noise to a ring."""
    s = Scene(38, "From noise to speech, one slope at a time")
    rng = np.random.default_rng(5)
    n, steps = 170, 9
    ang = rng.random(n) * 2 * np.pi
    data = np.stack([np.cos(ang) * 230, np.sin(ang) * 230], 1) + rng.normal(0, 9, (n, 2))
    noise = rng.normal(0, 150, (n, 2))
    noise *= np.minimum(1, 320 / np.hypot(*noise.T))[:, None]  # keep the dots clear of the caption
    dots = "".join(f'<circle id="s38-d{k}" cx="{560 + a:.0f}" cy="{580 + b:.0f}" r="8" fill="#ffb703"/>' for k, (a, b) in enumerate(noise))
    s.raw(dots, "Gaussian noise")
    s.raw('<circle cx="560" cy="580" r="230" fill="none" stroke="#f3c9c2" stroke-width="3" stroke-dasharray="6 12"/>', "leads to clean data")
    s.from_word = 0
    t0 = s.when("Euler's method")
    for j in range(steps):
        t = t0 + 0.4 + j * 0.62
        for k in range(n):
            dx, dy = (data[k] - noise[k]) * (j + 1) / steps
            s.tweens.append(f'tl.to("#s38-d{k}",{{x:{dx:.0f},y:{dy:.0f},duration:.42,ease:"power2.inOut"}},B+{t:.2f});')
    s.text(1040, 330, "Velocity field", 48, "velocity field", bold=True)
    s.text(1040, 385, "from here, which way is clean data?", 34, "predicts which direction", color="soft")
    s.text(1040, 520, "Start from pure noise", 48, "Gaussian noise", bold=True)
    s.text(1040, 640, "Euler's method", 48, "Euler's method", color="go", bold=True)
    s.text(1040, 700, "evaluate the slope, take a step, repeat", 34, "evaluate the slope", color="soft")
    s.text(96, 975, "A toy in two dimensions. The real model moves 4 × 64 numbers.", 30, "Euler's method", color="soft")
    return s


def grid():
    s = Scene(39, "Ten steps, nine evaluations")
    g = euler_grid()
    x = lambda t: 1700 - t * 1480
    s.raw('<path d="M220 480H1700" stroke="#f3c9c2" stroke-width="4"/>', "number of Euler steps")
    s.text(220, 420, "noise", 34, "number of Euler steps", "middle", "soft")
    s.text(1700, 420, "clean", 34, "number of Euler steps", "middle", "soft")
    u = np.linspace(1, 0, 11)
    t_warp = s.when("warped with a cosine")
    s.from_word = 0
    for k in range(11):
        s.raw(f'<circle id="s39-p{k}" cx="{x(u[k]):.0f}" cy="480" r="15" fill="#ffb703"/>', "number of Euler steps")
        s.from_word = 0
        s.tweens.append(f'tl.to("#s39-p{k}",{{x:{x(g[k]) - x(u[k]):.0f},duration:.9,ease:"power2.inOut"}},B+{t_warp:.2f});')
    mid = (x(g[0]) + x(g[1])) / 2
    s.raw(f'<rect x="{x(g[0]):.0f}" y="466" width="{x(g[1]) - x(g[0]):.0f}" height="28" fill="#fff4ee" opacity=".9"/>', "zero velocity on purpose")
    s.text(220, 560, "step 1: zero velocity", 34, "zero velocity on purpose", bold=True)
    s.text(96, 720, "steps", 34, "ten steps means", color="soft")
    s.text(96, 820, "10", 110, "ten steps means", bold=True)
    s.text(420, 720, "network evaluations per patch", 34, "nine network evaluations", color="soft")
    s.text(420, 820, "9", 110, "nine network evaluations", bold=True, color="go")
    s.text(1040, 720, "More steps cost more here only:", 34, "Raising the count", color="soft")
    s.box(1040, 750, 380, 100, "Diffusion part", "grows", "only the diffusion part", "go", 32)
    s.box(1444, 750, 380, 100, "Language models", "same", "stays the same", size=32)
    return s


def guidance():
    s = Scene(40, "Pushing past the prediction")
    o, un, co = (330, 850), (760, 640), (900, 440)
    ex = (2 * co[0] - un[0], 2 * co[1] - un[1])
    s.raw(f'<circle cx="{o[0]}" cy="{o[1]}" r="14" fill="#fff4ee"/>', "batch of two")
    s.arrow([o, co], "once with the conditioning")
    s.text(co[0] - 30, co[1] - 6, "with text and voice", 34, "once with the conditioning", "end", "ink", True)
    s.arrow([o, un], "once without it")
    s.text(un[0] + 30, un[1] + 34, "without them", 34, "once without it", color="ink", bold=True)
    s.arrow([un, co], "extrapolates from", dash=True)
    s.arrow([co, ex], "past the conditional", color="go")
    s.text(ex[0] + 34, ex[1] + 24, "the direction used", 38, "past the conditional", color="go", bold=True)
    s.text(1180, 560, "scale = 2", 72, "default of 2", mono=True, bold=True)
    s.text(1180, 640, "Higher follows the text and speaker\nmore tightly, with less variety", 34, "Higher guidance", color="soft")
    s.text(1180, 780, "Two evaluations per step, in one batch", 34, "Higher guidance", color="soft")
    return s


def cache():
    s = Scene(41, "Remember, and know when to stop")
    s.text(96, 230, "KV cache", 48, "KV cache", bold=True)
    s.text(96, 282, "keys and values of every earlier position", 32, "keys and values", color="soft")
    t = s.when("stored instead of")
    for k in range(36):
        x, y = 96 + (k % 18) * 54, 320 + (k // 18) * 54
        s.raw(f'<rect x="{x}" y="{y}" width="46" height="46" rx="5" fill="none" stroke="#d98a93" stroke-width="2"/>', "keys and values")
        s.raw(f'<rect x="{x}" y="{y}" width="46" height="46" rx="5" fill="#ffb703"/>', t + k * 0.09)
    s.text(1180, 300, "8,192", 84, "8192 positions", bold=True, color="go")
    s.text(1180, 350, "positions, reserved up front", 32, "8192 positions", color="soft")
    s.text(1180, 450, "about 300 MB", 48, "300 megabytes", bold=True)
    s.text(1180, 498, "this is what the lock protects", 32, "mutex protects", color="soft")
    s.raw('<path d="M96 570H1824" stroke="#d98a93" stroke-width="2"/>', "stop head")
    s.text(96, 650, "Stop head", 48, "stop head", bold=True)
    for k, p in enumerate(["after each patch"] * 6):
        s.box(96 + k * 170, 700, 150, 90, "stop" if k == 5 else "go on", at=s.when(p) + k * 0.25, kind="go" if k == 5 else "box", size=30)
    s.text(1180, 650, "Length cap", 48, "a length cap", bold=True)
    s.text(1180, 702, "set by the number of text tokens", 32, "number of text tokens", color="soft")
    s.text(1180, 800, "Hit the limit? Generate again,", 34, "bad case")
    s.text(1180, 846, "up to 3 attempts in total.", 34, "three attempts")
    return s


def in_context():
    s = Scene(42, "The voice is in the input, not the weights")
    s.box(700, 330, 520, 380, "Model weights", "frozen: identical for\neveryone who uses it", "never changes the", size=48)
    s.box(96, 330, 400, 160, "Recording", "who is speaking", "input sequence", "go", 42)
    s.box(96, 550, 400, 160, "Text", "what to say", "input sequence", size=42)
    s.arrow([(496, 410), (700, 460)], "input sequence")
    s.arrow([(496, 630), (700, 580)], "input sequence")
    s.box(1424, 440, 400, 160, "Speech", "in that voice", "input sequence", size=42)
    s.arrow([(1220, 520), (1424, 520)], "input sequence")
    s.text(96, 860, "Zero-shot", 56, "zero-shot means", color="go", bold=True)
    s.text(96, 920, "the voice arrives at inference time, with no training step", 36, "supplied at inference", color="soft")
    return s


SEQ = [(96, 60, "", "#fff4ee"), (164, 330, "recording", "#ffb703"), (502, 60, "", "#fff4ee"), (580, 300, "transcript", "#f3c9c2"), (888, 330, "new text", "#fff4ee"), (1236, 330, "recording", "#ffb703")]


def bar(s, k, at):
    x, w, t, c = SEQ[k]
    return s.raw(f'<rect x="{x}" y="440" width="{w}" height="130" rx="10" fill="{c}"/><text x="{x + w / 2}" y="516" font-size="34" font-weight="700" text-anchor="middle" fill="#2a1a00">{t}</text>', at)


def sequence():
    s = Scene(43, "One recording, two jobs")
    for k, p in [(1, "isolated reference"), (0, "start and end tokens"), (2, "start and end tokens"), (3, "transcript of the recording"), (4, "the new text"), (5, "Last comes the recording")]:
        bar(s, k, p)
        if k == 1:
            s.text(329, 400, "reference", 38, p, "middle", bold=True)
    s.from_word = 0
    s.text(329, 640, "who is speaking", 36, "who is speaking", "middle", "go")
    s.text(735, 640, "what it says", 36, "transcript of the recording", "middle", "soft")
    s.text(1053, 640, "what to say next", 36, "directly by the new", "middle", "soft")
    s.text(1401, 400, "prefix", 38, "audio prefix", "middle", bold=True)
    s.text(1401, 640, "already spoken", 36, "audio prefix", "middle", "go")
    s.text(96, 860, "The model reads this row from left to right, then continues it.", 38, "audio prefix")
    return s


def continuation():
    s = Scene(44, "It thinks it is mid-sentence")
    for k in range(6):
        bar(s, k, None)
    s.arrow([(735, 440), (735, 330), (1401, 330), (1401, 440)], "already spoken the first", "these two must match exactly", ly=312)
    t = s.when("most probable continuation")
    for k in range(6):
        s.raw(f'<rect x="{1580 + k * 41}" y="440" width="35" height="130" rx="6" fill="none" stroke="#ffb703" stroke-width="4"/>', t + k * 0.3)
    s.text(1824, 640, "the new speech", 36, "most probable continuation", "end", "go", True)
    s.text(96, 760, "Same voice, room, pace and mood", 44, "same voice", bold=True)
    s.text(96, 860, "Skip a word while recording", 40, "skip a word", bold=True)
    s.text(96, 912, "and the alignment slips: words repeat or go missing", 36, "repeated or dropped", color="soft")
    return s


def chunking():
    return code(45, "Long text goes in pieces", A, [L("CHUNK_CHARS = 280"), L("def split_text", 14)], [
        ("chunked at sentence", "for sentence in re.split", "Split after . ! or ?"),
        ("target of 280", ["CHUNK_CHARS", "len(current) + len(sentence)"], "Close a chunk before it passes 280 characters"),
        ("longer sentence", ("else:", 2), "One long sentence stays whole"),
        ("conditioned on the original", ("def split_text", 2), "Every chunk copies the same recording, so no drift"),
        ("intonation resets", ("def split_text", 2), "The cost: each chunk starts its melody fresh"),
        ("200 milliseconds", "chunks.append((current, 0.2))", "0.2 seconds between chunks"),
        ("half a second", "chunks.append((current, 0.5))", "0.5 seconds between paragraphs"),
    ])


def reencode():
    return code(46, "Work it does again and again", A, [L("for chunk, pause in split_text", 11)], [
        ("re-encoded for every", ("for chunk, pause", 1), "This loop runs once per chunk"),
        ("once per role", ["prompt_wav_path", "reference_wav_path"], "Same file, encoded twice on every pass"),
        ("Encoding it once", ["prompt_wav_path", "reference_wav_path"], "Encode once per request, or cache it per recording"),
    ])


def in_development():
    s = Scene(47, "Written, but not released")
    s.box(96, 260, 820, 560, "", kind="frame", at="open pull request")
    s.text(140, 340, "In the open pull request", 44, "open pull request", bold=True)
    s.text(140, 420, "Everything so far:\none recording copied,\nno training", 38, "open pull request", color="soft")
    s.box(1004, 260, 820, 560, "", kind="ghost", at="Two more changes")
    s.text(1048, 340, "Written, not merged", 44, "Two more changes", bold=True, color="go")
    s.text(1048, 430, "1. More reference audio", 40, "changes are written")
    s.text(1048, 500, "2. LoRA training", 40, "changes are written")
    s.text(1048, 640, "Not in the pull request.\nNot on your PC yet.", 38, "not installed on", color="soft")
    return s


def four_refs():
    p = "dev/server.py"
    return code(48, "Up to four recordings as reference", p, [L("SOUND_LIKE = 4", path=p), L("def reference(self", 11, path=p)], [
        ("up to four", "SOUND_LIKE", "Four, instead of one"),
        ("same mood first", ("mood = PASSAGES", 2), "Recordings in the same mood sort to the front"),
        ("isolated reference", ("rate, parts", 7), "Joined into one reference file"),
        ("prompt sets the delivery", ("def reference", 2), "Prompt: how to say it"),
        ("gives more evidence", ("def reference", 2), "Reference: what the voice is like"),
    ], label="in development: server.py", columns=92)


def lora():
    s = Scene(49, "LoRA: a thin correction to a frozen matrix")
    s.box(96, 300, 420, 420, "W", "frozen", "base weights stay", size=90)
    s.text(580, 540, "+", 90, "additive update", "middle", bold=True)
    s.box(650, 300, 90, 420, "B", at="two thin matrices", kind="go", size=56)
    s.text(790, 535, "×", 70, "two thin matrices", "middle", bold=True)
    s.box(840, 465, 420, 90, "A", at="two thin matrices", kind="go", size=56)
    s.text(695, 780, "rank 32", 40, "rank is 32", "middle", "go", True)
    s.text(1360, 340, "Applied to", 34, "The targets are", color="soft")
    s.text(1360, 400, "query, key, value\nand output projections", 40, "query, key", bold=True)
    s.text(1360, 540, "in", 34, "in both language", color="soft")
    s.text(1360, 595, "both language models,\nthe diffusion transformer", 34, "in both language", bold=True)
    s.raw('<rect x="96" y="860" width="1500" height="44" rx="6" fill="#741522" stroke="#d98a93" stroke-width="2"/>', "five gigabytes")
    s.text(1620, 892, "model: 5 GB", 32, "five gigabytes", color="soft")
    s.from_word = 0
    s.raw('<rect x="96" y="920" width="22" height="44" rx="4" fill="#ffb703"/>', "about 72 megabytes")
    s.text(140, 953, "one person's adapter: 72 MB", 32, "about 72 megabytes", color="go", bold=True)
    return s


def recipe():
    p = "dev/train.py"
    return code(50, "The training recipe", p, [L("STEPS = 150", 6, path=p), L("weight.data = weight.data", 1, path=p), L("optimizer = torch.optim.AdamW", 2, path=p), L("if score < best", 5, path=p)], [
        ("optimizer is AdamW", ["LEARNING_RATE = 1e-4", ("optimizer = torch", 2)], "Warm up for 10 steps, then follow a cosine down"),
        ("Batches of two", ("BATCH = 2", 2), "2 clips × 2 accumulation steps = 4 clips per update"),
        ("Frozen weights are", "weight.data = weight.data", "Frozen weights in 16-bit, the adapter in 32-bit"),
        ("With 24 recordings", "CHECK_EVERY", "21 recordings to learn from, 3 held back as the test"),
        ("reuse fixed random", "CHECK_EVERY", "Same random noise at each check, so scores compare"),
        ("best checkpoint", ("if score < best", 3), "Keep only the best version"),
        ("training stops after", ["PATIENCE", ("elif step - best_step", 2)], "Four checks without improvement ends it"),
    ], label="in development: train.py")


def process():
    p = "dev/server.py"
    return code(51, "A separate process for training", p, [L("self.model = self.adapter = None", 4, path=p), L("self.trainer = subprocess.Popen", 9, path=p), L('self.status, self.detail = "loading", "Loading the voice model"', 2, path=p)], [
        ("separate process", ("self.trainer = subprocess.Popen", 3), "train.py gets its own process"),
        ("unloads the model", ("self.model = self.adapter", 4), "First, give the video memory back"),
        ("one JSON object", ("for line in self.trainer.stdout", 5), "Progress arrives as one JSON object per line"),
        ("reloads the model", ('self.status, self.detail = "loading"', 2), "Then load the voice model again"),
        ("fault isolation", ("self.trainer = subprocess.Popen", 3), "If training crashes, the server lives on"),
    ], label="in development: server.py", columns=92)


def results():
    s = Scene(52, "The loss improved. The likeness didn't.")
    s.text(96, 240, "Validation loss, lower is better", 34, "validation loss fell", color="soft")
    s.text(96, 350, "0.830", 90, "from 0.830", bold=True)
    s.arrow([(400, 320), (560, 320)], "to 0.786")
    s.text(600, 350, "0.786", 90, "to 0.786", bold=True, color="go")
    s.text(96, 500, "Speaker similarity, higher is better", 34, "speaker similarity did", color="soft")
    x = lambda v: 520 + (v - 0.90) * 34000
    s.raw(f'<path d="M520 540V850" stroke="#d98a93" stroke-width="3"/>', "speaker similarity did")
    for y, v, name, p, c in [(550, 0.907, "Trained adapter", "0.907 with", "#ffb703"), (655, 0.908, "One recording", "0.908 with", "#f3c9c2"), (760, 0.929, "Real vs real", "score 0.929", "#fff4ee")]:
        s.text(490, y + 52, name, 34, p, "end", bold=True)
        s.raw(f'<rect x="520" y="{y}" width="{x(v) - 520:.0f}" height="78" rx="6" fill="{c}"/>', p)
        s.text(x(v) + 20, y + 54, f"{v:.3f}", 40, p, bold=True)
    s.text(520, 888, "Bars start at 0.90. One public dataset voice, four test lines.", 28, "score 0.929", color="soft")
    s.text(96, 965, "The loss was a stand-in for the goal, and the two came apart", 40, "proxy metric", color="go", bold=True)
    return s


def refs_result():
    s = Scene(53, "More reference audio: a small, early lead")
    x = lambda v: 560 + (v - 0.905) * 78000
    s.text(96, 250, "Speaker similarity", 34, "slightly better than", color="soft")
    for y, name, one, four, p in [(400, "Voice one", 0.908, 0.912, "0.912 against"), (580, "Voice two", 0.910, 0.918, "0.918 against")]:
        s.text(96, y + 14, name, 42, p, bold=True)
        s.raw(f'<path d="M{x(one):.0f} {y}H{x(four):.0f}" stroke="#f3c9c2" stroke-width="6"/><circle cx="{x(one):.0f}" cy="{y}" r="20" fill="#f3c9c2"/><circle cx="{x(four):.0f}" cy="{y}" r="20" fill="#ffb703"/>', p)
        s.text(x(one), y - 40, f"one: {one:.3f}", 32, p, "end" if four - one < .005 else "middle", "soft")
        s.text(x(four), y - 40, f"four: {four:.3f}", 32, p, "start" if four - one < .005 else "middle", "go", True)
    t = s.when("seven of eight")
    for k in range(8):
        s.raw(f'<rect x="{96 + k * 78}" y="730" width="64" height="64" rx="8" fill="{"#ffb703" if k < 7 else "none"}" stroke="#ffb703" stroke-width="4"/>', t + k * 0.08)
    s.text(760, 776, "7 of 8 lines won", 40, "seven of eight", bold=True)
    s.text(1140, 776, "too few to call it proven", 36, "far too small", color="soft")
    s.text(96, 900, "Not tested yet: your voice, and training on a graphics card", 38, "None of these tests", color="go", bold=True)
    return s


def threat():
    s = Scene(54, "Who is trusted, and who isn't")
    s.box(96, 240, 1060, 640, "", kind="frame", at="same machine")
    s.text(136, 300, "This computer", 38, "same machine", color="soft")
    s.box(150, 350, 440, 160, "Local programs", "trusted", "same machine", size=40)
    s.box(660, 350, 440, 160, "My Voice", at="same machine", kind="go", size=40)
    s.box(1384, 350, 440, 160, "The network", "not trusted", "don't trust the network", "ghost", 40)
    s.box(660, 640, 440, 160, "Other websites", "not trusted, but running\nin your own browser", "don't trust websites", "ghost", 40)
    return s


def loopback():
    s = Scene(55, "Only this computer can connect")
    s.box(1300, 380, 524, 240, "My Voice", "127.0.0.1:8766", "binding to", "go", 50)
    s.box(96, 280, 460, 150, "This computer", at="loopback interface", size=40)
    s.arrow([(556, 355), (1300, 450)], "loopback interface", "accepted", ly=370)
    s.box(96, 580, 460, 150, "Phone on the Wi-Fi", at="won't accept", kind="ghost", size=40)
    s.arrow([(556, 655), (1000, 580)], "won't accept", dash=True)
    s.raw('<path d="M1020 520L1080 620M1080 520L1020 620" stroke="#ffb703" stroke-width="12" stroke-linecap="round"/>', "from other devices")
    s.text(1050, 690, "refused by the operating system", 34, "from other devices", "middle", "soft")
    return s




def headers():
    return code(56, "Two headers stop two attacks", A, [L("def allowed(self)", 9)], [
        ("two attacks", ("def allowed(self)", 9), "Runs before every GET, POST and DELETE"),
        ("cross-site request forgery", "origin = self.headers", "Forgery: another site sends the request"),
        ("Origin header against", 'origin.removeprefix("http://") in self.hosts', "Origin must be our own page"),
        ("DNS rebinding", 'self.headers.get("Host")', "Rebinding: evil.example now points at 127.0.0.1"),
        ("checking the Host", 'self.headers.get("Host") in self.hosts', "Host still says evil.example, so it's refused"),
    ])


def missing_origin():
    return code(57, "The trust assumption, in one line", A, [L("def allowed(self)", 9)], [
        ("missing Origin header", "origin is None", "No Origin means the caller isn't a web page"),
        ("no authentication", "origin is None", "So any program on this computer can use any voice"),
    ])


def traversal():
    return code(58, "Define what's valid, reject the rest", A, [L('elif match := re.fullmatch(r"/audio/', 2), L("def find(cls", 5), L("def add_voice", 4)], [
        ("strict regular expressions", 're.fullmatch(r"/audio/', "The whole path has to match, not just part of it"),
        ("exactly eight hex", 're.fullmatch(r"[0-9a-f]{8}"', "Eight hex characters: ../ can't get through"),
        ("allowlist validation", [("def find(cls", 5), 're.fullmatch(r"/audio/'], "Allowlist: name what's valid"),
        ("Consent is also", 'ask.get("consent") is not True', "Checked on the server, not just on the page"),
        ("records a claim", 'ask.get("consent") is not True', "It records a claim. It can't verify one."),
    ])


ITEMS = [("Testing", "no automated tests yet"), ("Durability", "atomic writes and one lock"), ("Job model", "queue, cancel, stream"), ("Evaluation", "bigger test set, two metrics")]


def review(number, head, now, first=None):
    s = Scene(number, head)
    for k, (t, sub) in enumerate(ITEMS):
        y = 240 + k * 175
        active = k == now
        at = first if first and active else (0.3 + k * 0.35 if now is None else None)
        i = s.raw(f'<text x="96" y="{y + 60}" font-size="64" font-weight="700" fill="{"#ffb703" if active or now is None else "#d98a93"}">{k + 1}</text><text x="180" y="{y + 56}" font-size="50" font-weight="700" fill="{"#fff4ee" if active or now is None else "#e0a3aa"}">{t}</text>', at)
        if now is None:
            s.text(180, y + 104, sub, 32, at, color="soft")
    if now is not None:
        s.raw('<path d="M680 240V900" stroke="#d98a93" stroke-width="2"/>')
    return s


def review_open():
    return review(59, "Design review: what I'd raise", None)


def review_tests():
    s = review(60, "First, tests", 0)
    s.text(740, 290, "Easy to test today", 34, "easy to test", color="soft")
    s.from_word = 0
    for k, (p, t) in enumerate([("The pure functions", "pure functions"), ("the validation", "validation"), ("the routing", "routing")]):
        s.box(740 + k * 366, 320, 340, 110, t, at=p, size=34)
    s.text(740, 540, "Automated test suite: none yet", 44, "no automated test", bold=True, color="go")
    s.text(740, 660, "Start with clean_recording", 44, "I'd start with", bold=True)
    s.text(740, 715, "make a signal with a known noise level,\nand check that the warning appears", 34, "synthetic signals", color="soft")
    return s


def review_durable():
    s = review(61, "Second, safe writes", 1)
    s.box(740, 260, 510, 130, "Atomic writes", "audio and metadata", "atomic writes", size=40)
    s.box(1290, 260, 534, 130, "One lock", "around creating a voice", "a lock around", size=40)
    s.text(740, 500, "Deleting a voice while a request waits", 38, "race on delete", bold=True)
    s.box(740, 550, 320, 110, "speak waits", at="request for it is", size=34)
    s.box(1122, 550, 320, 110, "voice deleted", at="request for it is", size=34)
    s.box(1504, 550, 320, 110, "speak runs", at="that request fails", size=34)
    s.arrow([(1060, 605), (1122, 605)], "request for it is")
    s.arrow([(1442, 605), (1504, 605)], "that request fails")
    s.text(740, 790, "Now: 500", 54, "fails with a 500", bold=True)
    s.text(1290, 790, "Should be: 404", 54, "clean 404", bold=True, color="go")
    return s


def review_jobs():
    s = review(62, "Third, a job model with streaming", 2)
    for k, (p, t) in enumerate([("a bounded queue", "bounded queue"), ("cancellation", "cancellation"), ("progress reporting", "progress")]):
        s.box(740 + k * 366, 250, 340, 110, t, at=p, size=34)
    s.text(740, 470, "Now: buffer everything", 34, "Streaming belongs", bold=True)
    s.raw('<rect x="740" y="500" width="860" height="70" rx="8" fill="#741522" stroke="#d98a93" stroke-width="2.5"/>', "Streaming belongs")
    s.text(1620, 546, "first sound", 32, "Streaming belongs", bold=True)
    s.text(740, 670, "Streaming: patch by patch", 34, "patch by patch", bold=True)
    t = s.when("patch by patch")
    for k in range(20):
        s.raw(f'<rect x="{740 + k * 43}" y="700" width="37" height="70" rx="5" fill="#ffb703"/>', t + k * 0.12)
    s.text(740, 820, "first sound here", 32, "time to first sound", color="go", bold=True)
    s.text(740, 900, "The catch: no automatic retry while streaming", 36, "doesn't work in streaming")
    return s


def review_eval():
    s = review(63, "Fourth, measure it properly", 3)
    s.text(740, 290, "Speaker similarity", 44, "speaker similarity", bold=True)
    s.arrow([(780, 560), (1080, 360)], "cosine similarity", color="go")
    s.arrow([(780, 560), (1130, 460)], "cosine similarity")
    s.text(1100, 350, "real voice", 32, "real and the generated", color="go", bold=True)
    s.text(1150, 468, "generated voice", 32, "real and the generated", bold=True)
    s.text(1450, 390, "angle between two\nvoice embeddings", 32, "real and the generated", color="soft")
    s.text(740, 680, "Word error rate", 44, "word error rate", bold=True)
    s.text(740, 735, "transcribe the output, compare it with the script:\ncatches skipped and repeated words", 34, "running speech recognition", color="soft")
    s.text(740, 890, "Naturalness still needs human ears", 40, "Neither one measures", bold=True, color="go")
    return s


def closing():
    s = Scene(64, "The whole design")
    for x, p, big, small in [(96, "one process", "1 process", "server, storage, model"), (680, "one GPU", "1 GPU", "one job at a time"), (1264, "one lock", "1 lock", "keeps the caches safe")]:
        s.box(x, 230, 560, 220, big, small, p, "go", 72)
    for y, p, t in [(580, "State lives in", "State lives in plain files"), (670, "The signal processing", "Signal processing protects the input"), (760, "a frozen model", "A frozen model clones in context"), (850, "each limit has", "Each limit has a known way past it")]:
        s.text(96, y, t, 50, p, bold=True)
    return s


SCENES = [
    opening, monolith, local_first, units, bat, bootstrap, pins, sentinel, order, single_instance, states, polling, snapshot, endpoints,
    speak_api, errors, gil, mutex, queue, job_queue, capture, decode, envelope, threshold, gates, normalize, tree, surrogate, race, migration,
    model_card, representation, numbers, nyquist, net1, net2, net3, net4, flow, grid, guidance, cache, in_context, sequence, continuation,
    chunking, reencode, in_development, four_refs, lora, recipe, process, results, refs_result, threat, loopback, headers, missing_origin,
    traversal, review_open, review_tests, review_durable, review_jobs, review_eval, closing,
]
