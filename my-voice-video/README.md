# My Voice explainer video

Python that builds a 25 minute engineering walkthrough of the My Voice backend.
[HyperFrames](https://github.com/heygen-com/hyperframes) renders the pages it writes to video.

    pip install -r requirements.txt
    python make_video.py            the whole video
    python make_video.py 60 90      only seconds 60 to 90, to check a change

Needs Python 3.11 or newer, Node.js 22.19 or newer, and FFmpeg. The video is written to `video.mp4`.

- `scenes.py`: the 65 scenes, one per paragraph of narration
- `film.py`: the building blocks for a scene: code, boxes, arrows, and timing to the spoken words
- `build.py`: joins the scenes into chapters and writes the HyperFrames project
- `narration/`: the AI narration (Kokoro, a stock voice), with the time of every word in `words.json`
- `src/`: a copy of the app's code from when the video was made, so its line numbers stay right

`src/dev/` is the training code as it was in development. The Inter and JetBrains Mono fonts
use the SIL Open Font License, and GSAP uses its own free license.
