"""Train on everything one person recorded, as a second copy to compare by ear.

    python train.py voices/<id>

This doesn't change the voice model itself. It learns a small add-on for it (a
LoRA adapter), saved in voices/<id>/trained. A few recordings are held back
and never trained on. The add-on is tested on them as it learns, and the
version that does best is kept, so it learns the voice and not just the script.

Progress is printed as one JSON object per line, which server.py shows on the page.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import sys
import time
from pathlib import Path

import librosa
import torch
from huggingface_hub import snapshot_download
from safetensors.torch import save_file
from transformers import get_cosine_schedule_with_warmup
from voxcpm.model.voxcpm2 import LoRAConfig, VoxCPM2Model
from voxcpm.training.packers import AudioFeatureProcessingPacker

HERE = Path(__file__).resolve().parent
MODEL_ID = "openbmb/VoxCPM2"
MIN_RECORDINGS = 10
# server.py loads the voice model with these same settings.
ADAPTER = {"enable_lm": True, "enable_dit": True, "r": 32, "alpha": 32}

STEPS = 150
CHECK_EVERY = 15
PATIENCE = 4  # stop after this many checks in a row without improvement
BATCH = 2
BATCHES_PER_STEP = 2
LEARNING_RATE = 1e-4


def say(**progress) -> None:
    print(json.dumps(progress), flush=True)


class Packer(AudioFeatureProcessingPacker):
    """Remembers each recording's encoded form, because every one is used many times."""

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.encoded: dict[str, torch.Tensor] = {}

    def encode_audio(self, wav: torch.Tensor) -> torch.Tensor:
        key = hashlib.sha1(wav.cpu().numpy().tobytes()).hexdigest()
        if key not in self.encoded:
            self.encoded[key] = super().encode_audio(wav)
        return self.encoded[key]


class Trainer:
    def __init__(self, clips: list[tuple[str, Path]]) -> None:
        model = VoxCPM2Model.from_local(
            snapshot_download(MODEL_ID), optimize=False, training=True, lora_config=LoRAConfig(**ADAPTER)
        )
        # The model's own weights stay fixed, so they can be stored at half size.
        # Only the add-on learns, and it keeps full precision.
        for name, weight in model.named_parameters():
            if "lora_" not in name and "audio_vae" not in name:
                weight.data = weight.data.to(torch.bfloat16)
        self.device = model.device
        self.packer = Packer(
            dataset_cnt=1,
            max_len=model.config.max_length,
            patch_size=model.config.patch_size,
            feat_dim=model.config.feat_dim,
            audio_vae=model.audio_vae.to(self.device),
        )
        rate = model.audio_vae.sample_rate
        del model.audio_vae
        self.model = model.to(self.device)
        self.weights = [w for w in model.parameters() if w.requires_grad]
        self.clips = [
            (
                torch.tensor(model.text_tokenizer(text), dtype=torch.int32),
                torch.from_numpy(librosa.load(path, sr=rate)[0]),
            )
            for text, path in clips
        ]
        held_back = max(2, len(clips) // 8)
        gap = len(clips) // held_back
        self.held_back = list(range(gap // 2, len(clips), gap))[:held_back]
        self.lessons = [i for i in range(len(clips)) if i not in self.held_back]

    def loss(self, pairs: list[tuple[int, int | None]]) -> torch.Tensor:
        """How far off the model is on each (recording to say, recording to sound like)."""
        pad = torch.nn.utils.rnn.pad_sequence
        empty = torch.zeros(0)
        batch = self.packer(
            text_tokens=pad([self.clips[i][0] for i, _ in pairs], True, -100).to(self.device),
            audio_tokens=pad([self.clips[i][1] for i, _ in pairs], True, -100.0).to(self.device),
            ref_audio_tokens=pad(
                [empty if ref is None else self.clips[ref][1] for _, ref in pairs] + [torch.zeros(1)], True, -100.0
            )[:-1].to(self.device),
            task_ids=torch.ones(len(pairs), dtype=torch.int32),
            dataset_ids=torch.zeros(len(pairs), dtype=torch.int32),
            is_prompts=[False] * len(pairs),
        )
        names = ("text_tokens", "text_mask", "audio_feats", "audio_mask", "loss_mask", "position_ids", "labels")
        with torch.autocast(torch.device(self.device).type, dtype=torch.bfloat16):
            out = self.model(**{name: batch[name] for name in names})
        return out["loss/diff"] + out["loss/stop"]

    @torch.no_grad()
    def check(self) -> float:
        """Score the held back recordings, with the same random draws every time."""
        self.model.eval()
        state = torch.get_rng_state()
        cuda = torch.cuda.get_rng_state_all() if torch.cuda.is_available() else []
        total = 0.0
        for seed in range(4):
            torch.manual_seed(seed)
            for i in self.held_back:
                total += self.loss([(i, self.lessons[(i + seed) % len(self.lessons)])]).item()
        torch.set_rng_state(state)
        if cuda:
            torch.cuda.set_rng_state_all(cuda)
        self.model.train()
        return total / (4 * len(self.held_back))

    def next_batches(self) -> list[list[tuple[int, int | None]]]:
        """Half the time, also give another recording as the voice to match, as when speaking."""
        batches = []
        for _ in range(BATCHES_PER_STEP):
            batch = []
            for _ in range(BATCH):
                if not self.queue:
                    self.queue = random.sample(self.lessons, len(self.lessons))
                clip = self.queue.pop()
                other = random.choice([i for i in self.lessons if i != clip])
                batch.append((clip, other if random.random() < 0.5 else None))
            batches.append(batch)
        return batches

    def run(self, steps: int, save_to: Path) -> dict:
        optimizer = torch.optim.AdamW(self.weights, lr=LEARNING_RATE, weight_decay=0.01)
        schedule = get_cosine_schedule_with_warmup(optimizer, min(10, steps // 5), steps)
        self.queue: list[int] = []
        first = best = self.check()
        best_step = 0
        say(step=0, steps=steps, score=round(first, 4))
        self.model.train()
        for step in range(1, steps + 1):
            for batch in self.next_batches():
                (self.loss(batch) / BATCHES_PER_STEP).backward()
            torch.nn.utils.clip_grad_norm_(self.weights, 1.0)
            optimizer.step()
            schedule.step()
            optimizer.zero_grad(set_to_none=True)
            if step % CHECK_EVERY and step != steps:
                say(step=step, steps=steps)
                continue
            score = self.check()
            say(step=step, steps=steps, score=round(score, 4))
            if score < best:
                best, best_step = score, step
                self.save(save_to)
            elif step - best_step >= PATIENCE * CHECK_EVERY:
                break
        return {"first": round(first, 4), "best": round(best, 4), "best_step": best_step}

    def save(self, path: Path) -> None:
        adapter = {n: w.detach().cpu().contiguous() for n, w in self.model.named_parameters() if "lora_" in n}
        partial = path.with_suffix(".partial")
        save_file(adapter, partial)
        partial.replace(path)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("voice", type=Path)
    parser.add_argument("--steps", type=int, default=STEPS)
    args = parser.parse_args()

    passages = json.loads((HERE / "passages.json").read_text(encoding="utf-8"))
    clips = [(p["text"], args.voice / "recordings" / f"{p['id']}.wav") for p in passages]
    clips = [(text, path) for text, path in clips if path.exists()]
    if len(clips) < MIN_RECORDINGS:
        say(error=f"Record at least {MIN_RECORDINGS} passages first.")
        return 1

    began = time.time()
    random.seed(0)
    torch.manual_seed(0)
    folder = args.voice / "trained"
    folder.mkdir(exist_ok=True)
    fresh = folder / "new.safetensors"
    fresh.unlink(missing_ok=True)
    try:
        result = Trainer(clips).run(args.steps, fresh)
    except torch.cuda.OutOfMemoryError:
        say(error="The graphics card ran out of memory. Close games and other big apps, then try again.")
        return 1
    if not fresh.exists():
        say(error="Training didn't get any closer than the copy you already have, so nothing was changed.")
        return 1
    fresh.replace(folder / "lora_weights.safetensors")
    result |= {"recordings": len(clips), "minutes": round((time.time() - began) / 60, 1)}
    result["trained"] = time.strftime("%Y-%m-%d %H:%M")
    (folder / "about.json").write_text(json.dumps(result), encoding="utf-8")
    say(done=True, **result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
