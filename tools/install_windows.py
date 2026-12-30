"""Put MARTIN's commands on this PC (Windows). Run it with the Python of MARTIN's own venv; safe to repeat.

  python tools/install_windows.py               `martin`, `martin-web` and `martin-ui` in ~/.local/bin
  python tools/install_windows.py --autostart   and start the daemon at every sign-in
  python tools/install_windows.py --no-autostart
  python tools/install_windows.py --speech      download the voice and the models that hear you (about 770 MB)
"""

import site
import sys
import urllib.request
import winreg
import zipfile
from pathlib import Path

from pip._vendor.distlib.scripts import ScriptMaker

SRC = Path(__file__).resolve().parents[1]
BIN = Path.home() / ".local/bin"
RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
DATA = Path.home() / ".local/share/martin"
# The export made for onnx-asr 0.13; the newer one on main has other files and sizes than martin/asr.py expects.
PARAKEET = "https://huggingface.co/istupakov/parakeet-tdt-0.6b-v2-onnx/resolve/adf8a747f5/"
SPEECH = [      # address, place, bytes, SHA-256 where the host publishes one
    ("https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip", "models/vosk.zip", 41205931, None),
    ("https://raw.githubusercontent.com/snakers4/silero-vad/v5.1.2/src/silero_vad/data/silero_vad.onnx",
     "models/silero_vad.onnx", 2327524, None),
    (PARAKEET + "config.json", "asr/parakeet-tdt-0.6b-v2/config.json", None, None),
    (PARAKEET + "vocab.txt", "asr/parakeet-tdt-0.6b-v2/vocab.txt", None, None),
    (PARAKEET + "nemo128.onnx", "asr/parakeet-tdt-0.6b-v2/nemo128.onnx", None, None),
    (PARAKEET + "decoder_joint-model.int8.onnx", "asr/parakeet-tdt-0.6b-v2/decoder_joint-model.int8.onnx", 8998286,
     "a449f49acd68979d418651dd2dcb737cc0f1bf0225e009e29ee326354edbf7d3"),
    (PARAKEET + "encoder-model.int8.onnx", "asr/parakeet-tdt-0.6b-v2/encoder-model.int8.onnx", 652184014,
     "3e0581fda6ab843888b51e56d7ee78b6d5bc3237ec113af1f732d1d5286aa155"),
]


def commands():
    if sys.prefix == sys.base_prefix:
        raise SystemExit("Run this with the Python in MARTIN's venv.")
    packages = next(p for p in site.getsitepackages() if p.endswith("site-packages"))
    Path(packages, "martin.pth").write_text(str(SRC))              # `import martin` works in this venv
    BIN.mkdir(parents=True, exist_ok=True)
    maker = ScriptMaker(None, str(BIN))
    maker.executable = sys.executable
    maker.variants, maker.clobber = {""}, True
    for spec in ("martin = martin.cli:run", "martin-web = martin.web:run", "martin-ui = martin.uia:run"):
        maker.make(spec, {"interpreter_args": ["-X", "utf8"]})
    print("commands in", BIN)
    sys.path.insert(0, str(SRC))
    from martin import notes
    notes.ensure()
    notes.introduce()
    print("memory in", notes.MEM)


def autostart(on: bool):
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN) as key:
        if on:
            winreg.SetValueEx(key, "MARTIN", 0, winreg.REG_SZ, f'"{pythonw}" -X utf8 -m martin.host.supervise')
        else:
            try:
                winreg.DeleteValue(key, "MARTIN")
            except FileNotFoundError:
                pass
    print("starts at sign-in:", "yes" if on else "no")


def speech():
    from martin import recall_download, voices
    voices.download("en_US-joe-medium")
    for url, place, size, checksum in SPEECH:
        to = DATA / place
        vosk = DATA / "models/vosk-model-small-en-us-0.15"
        if to.exists() or (to.suffix == ".zip" and vosk.is_dir()):
            continue
        print("downloading", to.name, flush=True)
        to.parent.mkdir(parents=True, exist_ok=True)
        if checksum:
            recall_download.download(to, url, size, checksum)
        else:
            part, _ = urllib.request.urlretrieve(url, str(to) + ".part")
            if size and Path(part).stat().st_size != size:
                raise SystemExit(f"{to.name} arrived with the wrong size; run this again.")
            Path(part).replace(to)
        if to.suffix == ".zip":
            with zipfile.ZipFile(to) as z:
                z.extractall(to.parent)
            to.unlink()
    print("speech models in", DATA)


commands()
if "--speech" in sys.argv:
    speech()
if "--autostart" in sys.argv or "--no-autostart" in sys.argv:
    autostart("--autostart" in sys.argv)
