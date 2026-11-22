# Demo reel pipeline

`../CampusCrackers_Reel.mp4` (git-ignored; ~3.6 MB, ~102 s) was produced entirely by these scripts:

1. `reel_server.py` — real app + real evaluation corpus, with an **extractive stand-in** instead of an LLM and word-matching embeddings. Throwaway demo admin password `demo-pass-123` (local only; not a real credential).
2. `narration.json` → `synth_narration.py` — local neural TTS (Piper, `en_US-lessac-medium`) → `audio/*.wav` (git-ignored).
3. `record_reel.mjs` — drives Chromium through the UI with Playwright (adds an "OFFLINE DEMO" badge, captions and a cursor) and records video. Needs `playwright-core@1.63.0` (matches the locally cached Chromium/ffmpeg).
4. `make_cards.mjs` — intro and end cards (they state that narration is AI-generated and the model is a stand-in).
5. `compose_reel.sh` — mixes video, narration (delayed to each scene) and cards with ffmpeg.

The reel never claims real-model results. Re-record with a real key using `../REEL_SCRIPT.md`.
