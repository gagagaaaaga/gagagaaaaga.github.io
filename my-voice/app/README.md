# My Voice

Record a voice, then type anything and hear it spoken in that voice. Everyone who uses
the computer can have their own.

## What you need

- Windows and Python 3.11 (`winget install Python.Python.3.11`)
- About 15 GB of free disk space, and internet for the first run
- An NVIDIA graphics card with 8 GB of memory or more is best. Without one it still
  works, but slowly: about 30 seconds of waiting for a 6 second line in our test.

## Getting started

1. If this came as a zip, right-click it and choose **Extract All** first. Then double-click
   `start.bat` in the extracted folder. The first time it sets itself up, which downloads about
   4 GB of software (less without an NVIDIA card) and 5 GB for the voice model.
2. Type the person's name and start recording.
3. On the **Record** tab, read a passage out loud, the way you'd really say it.
   One passage is enough to start. Four or more copy better, because My Voice listens to
   several at once, and a few in each mood gives you more ways to sound.
4. On the **Speak** tab, type something, pick which recording to sound like, and press Speak.

To add someone else, press **Add a voice**. Use the menu beside it to switch.

## Training a second copy

With 10 or more passages recorded, press **Train this voice** on the Speak tab. It learns
from all of them and saves a second copy to compare. It needs an NVIDIA graphics card, so
close games first. Speaking waits until it's done.

Afterwards, choose the copy under **Which copy** and say the same line with each. Keep
whichever sounds more like the person. In our one test the two came out about the same, so
trust your ears. The copy you already have is never changed.

## Letting people use it from a phone

Install [Tailscale](https://tailscale.com/download), which is free, and sign in. Then double-click
`share.bat`. It starts a website version on this computer and prints a link that works on any phone,
laptop or PC. The people you send it to don't need Tailscale. The first time, it asks you to turn on
Funnel, which is the part that makes public links.

Each visitor's recordings stay in their own browser, and are sent here only to be copied. Temporary
copies are deleted within about an hour, or the next time you start it if you close the window
sooner. The link stops working when you close the window. Anyone who has the link can use it, so
only give it to people you trust.

## Privacy and permission

Each person's recordings and speech are saved in their own folder under `voices/`.
They stay on this computer, git is told to ignore them, and nothing is uploaded.
**Delete this voice** removes all of it.

Only copy a voice when the person it belongs to has said yes, and don't use it to make
people think they really said something.

## Getting the most natural copy

- Read the words exactly as written. If you trip over one, record it again.
- Talk like you're talking to a friend. The copy picks up your energy as well as your voice.
- Use a quiet room, with the mic about a hand's width from your mouth.
- The recording you pick sets the mood, so choose an excited one for excited lines.
- Not quite right? Press Speak again. Every take comes out a little different.

## Using it from another app

While My Voice is running, any program on the same computer can ask it to speak:

    GET  http://localhost:8766/api/state      lists the voices and their recordings
    POST http://localhost:8766/api/speak
    {"voice": "<id from the list>", "text": "Hello there.", "passage": "relaxed-1", "steps": 10, "trained": false}

The reply has a `url` for the finished WAV file.

The voice model is [VoxCPM2](https://huggingface.co/openbmb/VoxCPM2) (Apache 2.0).
