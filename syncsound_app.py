"""SyncSound: send your laptop's audio (YouTube, Spotify, files) to several speakers.

Needs VB-CABLE. Switches Windows output to the cable and back by itself. Run:
    python syncsound_app.py
"""
import json
import os
import tkinter as tk
from pathlib import Path
from tkinter import messagebox

import numpy as np
import sounddevice as sd
from pycaw.constants import DEVICE_STATE, EDataFlow, ERole
from pycaw.pycaw import AudioUtilities

SETTINGS_FILE = Path(os.environ["APPDATA"]) / "SyncSound" / "settings.json"

apis = sd.query_hostapis()
WASAPI = next(i for i, a in enumerate(apis) if "WASAPI" in a["name"])
devices = [(i, d) for i, d in enumerate(sd.query_devices()) if d["hostapi"] == WASAPI]

cable = next(((i, d) for i, d in devices
              if "CABLE Output" in d["name"] and d["max_input_channels"] >= 2), None)
if cable is None:
    messagebox.showerror("SyncSound", "VB-CABLE not found. Install it and restart.")
    raise SystemExit

RATE = int(cable[1]["default_samplerate"])
SIZE = RATE * 5                      # 5 seconds of audio history
ring = np.zeros((SIZE, 2), dtype="float32")
written = 0                          # total frames captured so far
BASE_MS = 200                        # safety buffer
SETTINGS = sd.WasapiSettings(auto_convert=True)


def capture(data, frames, time, status):
    global written
    ring[np.arange(written, written + frames) % SIZE] = data
    written += frames


class Speaker:
    def __init__(self, device):
        self.device = device
        self.stream = None
        self.volume = 0.8
        self.delay_ms = 0
        self.pos = 0
        self.resync = True

    def play(self, out, frames, time, status):
        target = written - int((BASE_MS + self.delay_ms) * RATE / 1000)
        # Jump back into line after a delay change or if this speaker drifts
        if self.resync or abs(target - self.pos) > RATE * 0.08:
            self.pos, self.resync = target, False
        if self.pos < 0 or self.pos + frames > written:
            out.fill(0)
        else:
            out[:] = np.clip(
                ring[np.arange(self.pos, self.pos + frames) % SIZE] * self.volume, -1, 1)
        self.pos += frames

    def start(self):
        self.resync = True
        self.stream = sd.OutputStream(
            device=self.device, samplerate=RATE, channels=2, dtype="float32",
            latency="high", callback=self.play, extra_settings=SETTINGS)
        self.stream.start()

    def stop(self):
        if self.stream:
            self.stream.close()
            self.stream = None


def load_settings():
    try:
        return json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_settings():
    SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
    SETTINGS_FILE.write_text(json.dumps(config, indent=2), encoding="utf-8")


def set_output(device_id):
    AudioUtilities.SetDefaultDevice(
        device_id, [ERole.eConsole, ERole.eMultimedia, ERole.eCommunications])


def switch_to_cable():
    """Make the cable the default output and remember what to go back to."""
    active = AudioUtilities.GetAllDevices(
        EDataFlow.eRender.value, DEVICE_STATE.ACTIVE.value)
    cable_in = next((d for d in active if "CABLE Input" in d.FriendlyName), None)
    if cable_in is None:
        messagebox.showerror("SyncSound", "CABLE Input is missing or disabled.")
        raise SystemExit
    current = AudioUtilities.GetSpeakers().id
    if current != cable_in.id:
        config["previous_output"] = current
        save_settings()  # kept even if the app is force-closed
    set_output(cable_in.id)
    previous = config.get("previous_output")
    ids = [d.id for d in active]
    if previous in ids:
        return previous
    return next((i for i in ids if i != cable_in.id), None)


config = load_settings()
root = tk.Tk()
root.title("SyncSound")
rows = {}


def add_row(row, device, name):
    speaker = Speaker(device)
    saved = config.get("speakers", {}).get(name, {})
    speaker.volume = saved.get("volume", 80) / 100
    speaker.delay_ms = saved.get("delay", 0)
    on = tk.BooleanVar(value=saved.get("on", False))
    rows[name] = (speaker, on)

    def toggle():
        try:
            speaker.start() if on.get() else speaker.stop()
        except sd.PortAudioError as error:
            speaker.stop()
            on.set(False)
            messagebox.showerror("SyncSound", f"Could not open {name}\n{error}")

    def set_volume(value):
        speaker.volume = float(value) / 100

    def set_delay(value):
        speaker.delay_ms = int(float(value))
        speaker.resync = True

    tk.Checkbutton(root, text=name, variable=on, command=toggle, anchor="w"
                   ).grid(row=row, column=0, sticky="w", padx=10)
    volume = tk.Scale(root, from_=0, to=250, orient="horizontal",
                      label="Volume", length=180, command=set_volume)
    volume.set(speaker.volume * 100)
    volume.grid(row=row, column=1, padx=10)
    delay = tk.Scale(root, from_=0, to=600, resolution=10, orient="horizontal",
                     label="Delay (ms)", length=220, command=set_delay)
    delay.set(speaker.delay_ms)
    delay.grid(row=row, column=2, padx=10)
    if on.get():
        toggle()


def close():
    saved = config.setdefault("speakers", {})
    for name, (speaker, on) in rows.items():
        saved[name] = {"on": on.get(), "volume": round(speaker.volume * 100),
                       "delay": speaker.delay_ms}
        speaker.stop()
    try:
        save_settings()
    finally:
        root.destroy()


previous_output = switch_to_cable()
try:
    source = sd.InputStream(device=cable[0], samplerate=RATE, channels=2,
                            dtype="float32", callback=capture)
    source.start()
    outputs = [(i, d) for i, d in devices
               if d["max_output_channels"] >= 2 and "CABLE" not in d["name"]]
    for row, (i, d) in enumerate(outputs):
        add_row(row, i, d["name"])
    root.protocol("WM_DELETE_WINDOW", close)
    root.mainloop()
    source.close()
finally:
    if previous_output:
        set_output(previous_output)
