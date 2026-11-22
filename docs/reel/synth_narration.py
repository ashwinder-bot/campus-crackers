"""Synthesise narration.json -> audio/<id>.wav with Piper (local neural TTS) and write audio/durations.json.
   piper-venv/bin/python synth_narration.py <voice.onnx>"""
import json, subprocess, sys, wave
from pathlib import Path

here = Path(__file__).parent
out = here / "audio"
out.mkdir(exist_ok=True)
voice = sys.argv[1]
durs = {}
for s in json.loads((here / "narration.json").read_text()):
    wav = out / f"{s['id']}.wav"
    subprocess.run([sys.executable, "-m", "piper", "-m", voice, "-f", str(wav), "--length-scale", "1.05"],
                   input=s["text"].encode(), check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    with wave.open(str(wav)) as w:
        durs[s["id"]] = round(w.getnframes() / w.getframerate(), 2)
(out / "durations.json").write_text(json.dumps(durs, indent=2))
print(durs, "total narration:", round(sum(durs.values()), 1), "s")
