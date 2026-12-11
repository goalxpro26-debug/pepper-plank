#!/usr/bin/env python3
"""Pepper Plank - all audio synthesized locally with numpy. No AI
audio, no downloads. 44.1kHz 16-bit mono WAVs. Music loops are
exactly periodic: notes are scheduled on a grid and decay to silence
well before the loop boundary, so the loop point is clean. The
melodies use a warm Basque rooftop mood: pentatonic bells for the
menu, a light folk groove for the game.
"""
import os
import wave

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "audio", "wav")
os.makedirs(OUT, exist_ok=True)

SR = 44100
rng = np.random.default_rng(20261211)


def write(name, data, peak_db=-3.0):
    data = np.asarray(data, dtype=np.float64)
    peak = np.max(np.abs(data)) + 1e-12
    target = 10 ** (peak_db / 20.0)
    data = np.clip(data * (target / peak), -1.0, 1.0)
    path = os.path.join(OUT, name)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((data * 32767).astype(np.int16).tobytes())
    print("wrote", path, f"{len(data)/SR:.2f}s")


def env(n, attack=0.005, decay=None):
    t = np.arange(n) / SR
    a = np.minimum(1.0, t / attack)
    if decay is None:
        decay = n / SR
    d = np.exp(-t / max(decay, 1e-4))
    return a * d


def sine(freq, dur, amp=0.5, decay=0.15):
    n = int(dur * SR)
    t = np.arange(n) / SR
    return amp * np.sin(2 * np.pi * freq * t) * env(n, decay=decay)


def tri(freq, dur, amp=0.4, decay=0.2):
    n = int(dur * SR)
    t = np.arange(n) / SR
    ph = (freq * t) % 1.0
    wave_ = 4 * np.abs(ph - 0.5) - 1.0
    return amp * wave_ * env(n, decay=decay)


def bell(freq, dur, amp=0.5, decay=0.4):
    """Warm bell: fundamental + inharmonic partials."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    out = amp * np.sin(2 * np.pi * freq * t) * env(n, decay=decay)
    out += 0.35 * amp * np.sin(2 * np.pi * freq * 2.76 * t) * env(n, decay=decay * 0.5)
    out += 0.2 * amp * np.sin(2 * np.pi * freq * 5.4 * t) * env(n, decay=decay * 0.3)
    return out


def noise_burst(dur, amp=0.5, cutoff=3000):
    n = int(dur * SR)
    x = rng.standard_normal(n)
    alpha = cutoff / (cutoff + SR)
    y = np.zeros(n)
    for i in range(1, n):
        y[i] = y[i - 1] + alpha * (x[i] - y[i - 1])
    return amp * y * env(n, decay=dur / 3)


def mix_at(base, clip, at):
    n0 = int(at * SR)
    end = min(len(base), n0 + len(clip))
    if end > n0:
        base[n0:end] += clip[:end - n0]
    return base


def note_seq(notes, note_dur, amp=0.4, wave_fn=sine):
    total = int(len(notes) * note_dur * SR)
    out = np.zeros(total)
    for i, f in enumerate(notes):
        if f:
            out = mix_at(out, wave_fn(f, note_dur * 1.05, amp=amp,
                                      decay=note_dur * 0.9), i * note_dur)
    return out


# ------------------------------------------------------------------- SFX ---
# click: bright button blip
write("sfx_click.wav", mix_at(sine(880, 0.08, 0.5, 0.05),
                             sine(1320, 0.06, 0.25, 0.04), 0.0))
# select: wooden tap as a plank is laid
_sl = np.zeros(int(0.12 * SR))
_sl = mix_at(_sl, sine(240, 0.09, 0.5, 0.05), 0.0)
_sl = mix_at(_sl, noise_burst(0.03, 0.3, 4000), 0.0)
write("sfx_select.wav", _sl)
# step: creaking steps on the plank
_st = np.zeros(int(0.5 * SR))
for i, f in enumerate((180, 210, 195, 230)):
    _st = mix_at(_st, tri(f, 0.11, 0.4, 0.07), i * 0.12)
    _st = mix_at(_st, noise_burst(0.03, 0.18, 2500), i * 0.12)
write("sfx_step.wav", _st)
# crack: wood straining
_cr = np.zeros(int(0.25 * SR))
_cr = mix_at(_cr, noise_burst(0.08, 0.55, 6000), 0.0)
_cr = mix_at(_cr, noise_burst(0.06, 0.4, 4500), 0.09)
_cr = mix_at(_cr, tri(150, 0.15, 0.35, 0.08), 0.02)
write("sfx_crack.wav", _cr)
# break: the plank snaps
_br = np.zeros(int(0.55 * SR))
_br = mix_at(_br, noise_burst(0.12, 0.7, 7000), 0.0)
_br = mix_at(_br, sine(320, 0.3, 0.4, 0.12), 0.05)
_br = mix_at(_br, sine(190, 0.35, 0.45, 0.15), 0.12)
_br = mix_at(_br, noise_burst(0.2, 0.3, 1500), 0.15)
write("sfx_break.wav", _br)
# bounce: safe landing on the striped awning (springy boing)
_bo = np.zeros(int(0.45 * SR))
_t = np.arange(len(_bo)) / SR
_freq = 160 + 260 * np.exp(-_t * 6) * np.abs(np.sin(2 * np.pi * 3 * _t))
_phase = np.cumsum(_freq) / SR
_bo = 0.5 * np.sin(2 * np.pi * _phase) * env(len(_bo), decay=0.22)
write("sfx_bounce.wav", _bo)
# fan: ceiling fan whoosh blowing the storm back
_fa = np.zeros(int(0.9 * SR))
_fa = mix_at(_fa, noise_burst(0.85, 0.55, 900), 0.0)
_fa = mix_at(_fa, sine(392, 0.4, 0.18, 0.25), 0.1)
_fa = mix_at(_fa, sine(523, 0.4, 0.18, 0.25), 0.3)
write("sfx_fan.wav", _fa)
# pepper: chime as a pepper string is delivered
write("sfx_pepper.wav",
      mix_at(bell(880, 0.3, 0.45, 0.2),
             bell(1318, 0.4, 0.35, 0.28), 0.09))
# win: everyone home (rising major arpeggio)
write("sfx_win.wav", note_seq([523, 659, 784, 880, 1046, 1318], 0.13, 0.45))
# lose: the storm arrives (descending minor + rumble)
_lo = note_seq([392, 370, 330, 262], 0.22, 0.45, tri)
_lo = mix_at(_lo, noise_burst(0.8, 0.3, 500), 0.0)
write("sfx_lose.wav", _lo)
# tick: soft tap (storm warning)
_tick = np.zeros(int(0.03 * SR))
_tick = mix_at(_tick, sine(1800, 0.03, 0.5, 0.015), 0.0)
_tick = mix_at(_tick, noise_burst(0.02, 0.3, 5000), 0.0)
write("sfx_tick.wav", _tick)

# ------------------------------------------------------------------ music ---
# Menu: calm evening loop, 8s, A minor pentatonic bells, slow.
menu_notes = [440, 0, 523, 0, 659, 0, 523, 0,
              440, 0, 494, 0, 587, 0, 659, 0]
menu = note_seq(menu_notes, 0.5, 0.3, bell)
bass = note_seq([110, 0, 131, 0, 165, 0, 131, 0,
                 110, 0, 123, 0, 147, 0, 165, 0], 0.5, 0.2, tri)
write("bgm_menu.wav", menu + bass)
# Game: light folk groove, 8s, D major bounce, 8th notes at 0.25s.
game_notes = [587, 0, 740, 880, 0, 740, 659, 0,
              587, 0, 659, 740, 0, 587, 494, 0]
game = note_seq(game_notes, 0.25, 0.32)
gbass = note_seq([147, 147, 220, 147, 147, 220, 196, 147,
                  147, 147, 220, 147, 185, 220, 147, 0], 0.25, 0.24, tri)
write("bgm_game.wav", game + gbass)
print("audio done")
