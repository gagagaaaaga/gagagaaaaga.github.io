---
title: My Voice
emoji: 🎙️
colorFrom: red
colorTo: yellow
sdk: gradio
sdk_version: 6.34.0
python_version: "3.12"
app_file: app.py
pinned: false
license: apache-2.0
short_description: Read a passage, type anything, hear it in your voice
models:
  - openbmb/VoxCPM2
---

# My Voice, on the web

Works in any browser, on a phone, laptop or PC. Read a passage out loud, type
something, and hear it in your own voice.

The whole page is written in Python with Gradio, and made to run on a Hugging Face
ZeroGPU Space, where a shared graphics card does the work. To try it on a computer:

    pip install -r requirements.txt "gradio==6.34.0" spaces
    python app.py

**Where recordings go:** they are kept in the visitor's own browser. Each time someone
presses Speak, a few are sent to the server to be copied. The server's temporary
copies are deleted automatically, within about an hour.
