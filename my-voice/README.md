# My Voice

Record your own voice, then type anything and hear it spoken in that voice.

1. Double-click `start.bat`. The first time it sets itself up, which downloads about
   4 GB of software and 5 GB for the voice model. After that it opens in seconds.
2. On the **Record** tab, read a passage out loud, the way you'd really say it.
   One passage is enough to start. A few in each mood gives you more ways to sound.
3. On the **Speak** tab, type something, pick which recording to sound like, and press Speak.

Your recordings are saved in `recordings/` and new speech in `spoken/`. Both stay on this
computer, and git is told to ignore them. Nothing is uploaded.

## Getting the most natural copy

- Read the words exactly as written. If you trip over one, record it again.
- Talk like you're talking to a friend. The copy picks up your energy as well as your voice.
- Use a quiet room, with the mic about a hand's width from your mouth.
- The recording you pick sets the mood, so choose an excited one for excited lines.
- Not quite right? Press Speak again. Every take comes out a little different.

## Using it from another app

While My Voice is running, any program on this computer can ask it to speak:

    POST http://localhost:8765/api/speak
    {"text": "Hello there.", "passage": "relaxed-1", "steps": 10}

The reply has a `url` for the finished WAV file.

The voice model is [VoxCPM2](https://huggingface.co/openbmb/VoxCPM2) (Apache 2.0).
Only copy a voice when the person it belongs to has said yes.
