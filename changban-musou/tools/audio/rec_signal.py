"""Recipes for war instruments (horns, gongs, drums, bells), the user interface, musou and game events."""
import numpy as np
from sfxlib import *
from sfxparts import *
from rec_combat import rec_sheath

D5, E5, F5s, A5, B5, D6 = 74, 76, 78, 81, 83, 86      # D major pentatonic (the title music is in D)


def tone(f, tau=0.3, kind='bell', r=None, amp=1.0, dur=None):
    """A short tonal snippet for UI and events. kinds: bell (bronze), wood (block), pluck (string), glass, chime."""
    r = r or R(int(f))
    if kind == 'bell':
        y = modal(n_(dur or tau * 6), f * np.array([1, 2.0, 2.76, 4.07, 5.4]), tau * np.array([1, .55, .4, .25, .15]), np.array([1, .45, .5, .22, .12]), r)
    elif kind == 'wood':
        y = modal(n_(dur or tau * 6), f * np.array([1, 2.38, 4.1]), tau * np.array([1, .5, .25]), np.array([1, .5, .3]), r)
    elif kind == 'pluck':
        y = modal(n_(dur or tau * 6), f * np.array([1, 2, 3, 4, 5]), tau * np.array([1, .7, .5, .35, .25]), np.array([1, .6, .4, .25, .15]), r)
    elif kind == 'glass':
        y = modal(n_(dur or tau * 6), f * np.array([1, 2.32, 4.25, 6.63]), tau * np.array([1, .6, .35, .2]), np.array([1, .5, .3, .15]), r)
    else:   # chime: pure and long
        y = modal(n_(dur or tau * 6), f * np.array([1, 3.0, 5.0]), tau * np.array([1, .3, .15]), np.array([1, .12, .05]), r)
    return amp * y


def seq(notes, kind='bell', tau=0.35, gap=0.1, r=None, amp=1.0, tail=1.2, decay=1.0):
    """Notes (midi) one after the other, `gap` seconds apart."""
    n = n_(gap * len(notes) + tail)
    y = np.zeros(n)
    for i, m in enumerate(notes):
        add_at(y, tone(mtof(m), tau, kind, r, amp * decay ** i), n_(i * gap))
    return y


# ------------------------------------------------------------------ horns
def _horn_note(r, f0, dur, bright=1.0, att=0.12, rel=0.5, formant=800.0, double=True, scoop=0.05, vib=0.004):
    y = brass(r, f0, dur, bright, att, rel, vib, 4.8 + r.uniform(-0.4, 0.4), scoop, formant=formant)
    if double:
        y = y + 0.8 * brass(r, f0 * 1.0045, dur, bright * 0.9, att * 1.2, rel, vib * 1.2, 5.3, scoop * 1.3, formant=formant * 1.1)
    return y


def rec_horn(P, v, r):
    kind = P['kind']
    base = [98.0, 103.8, 110.0][v % 3]
    if kind == 'long':
        y = _horn_note(r, base, 2.2, 1.0, 0.18, 0.8)
        y = mix(y, 0.4 * _horn_note(r, base * 1.5, 2.0, 0.8, 0.3, 0.8, 900, False))
    elif kind == 'short':
        y = _horn_note(r, base * 1.12, 0.55, 1.15, 0.07, 0.3, 900)
    elif kind == 'charge':
        y = np.zeros(n_(3.2))
        for t0, m, d, b in ((0.0, 0, 0.45, 1.0), (0.5, 7, 0.45, 1.1), (1.0, 12, 1.5, 1.25)):
            add_at(y, _horn_note(r, base * 2 ** (m / 12.0), d, b, 0.06, 0.35, 900), n_(t0))
    elif kind == 'retreat':
        y = np.zeros(n_(3.6))
        for t0, m, d, b in ((0.0, 12, 0.6, 1.0), (0.7, 7, 0.6, 0.9), (1.4, 0, 1.6, 0.8)):
            add_at(y, _horn_note(r, base * 2 ** (m / 12.0), d, b, 0.1, 0.45, 750), n_(t0))
    elif kind == 'alarm':
        y = np.zeros(n_(2.4))
        for i in range(3):
            add_at(y, _horn_note(r, base * 1.68, 0.38, 1.3, 0.04, 0.2, 1100), n_(i * 0.58))
    elif kind == 'fanfare':
        y = np.zeros(n_(3.0))
        f = 293.66 * (1 + 0.004 * (v - 1))
        for t0, m, d in ((0.0, 0, 0.3), (0.34, 4, 0.3), (0.68, 7, 1.5)):
            add_at(y, brass(r, f * 2 ** (m / 12.0), d, 1.5, 0.04, 0.4, 0.005, 5.5, 0.03, formant=1500) + 0.6 * brass(r, f * 2 ** ((m + 12) / 12.0), d, 1.4, 0.04, 0.4, 0.005, 5.5, 0.03, formant=2400), n_(t0))
    else:
        raise KeyError(kind)
    y = reverb2(y, 1.6 if kind in ('long', 'retreat', 'charge') else 1.0, 0.3, seed=v + 3)
    return punch(y, par=0.35, drive=1.1)


# ------------------------------------------------------------------ gongs
def rec_gong(P, v, r):
    size = P['size']
    f0 = [180.0, 135.0, 95.0, 120.0][size] * r.uniform(0.96, 1.04)
    dur = [3.4, 5.0, 7.0, 5.2][size]
    y = gong(r, f0, dur, scale=[0.55, 0.9, 1.3, 0.8][size], strike=1.0 + 0.4 * size, bloom=[0.2, 0.35, 0.6, 0.25][size], wash=[0.2, 0.3, 0.45, 1.0][size], brightness=[1.0, 0.9, 0.8, 1.4][size])
    if size >= 2:
        y = y + 1.0 * pk(pad(boom(n_(2.5), f0 * 0.6, f0 * 0.32, 0.2, 0.9), len(y))) * peak(y) * 0.5
    if size == 3:
        y = y + 0.8 * pk(pad(burst(r, 1.5, 3000, 14000, 0.25), len(y))) * peak(y) * 0.4
    y = reverb2(y, 1.8, 0.3, seed=v + 9)
    return punch(y, par=0.3, drive=1.1)


# ------------------------------------------------------------------ drums
def rec_drum(P, v, r):
    kind = P['kind']
    if kind in ('don', 'ka', 'tanggu', 'boom'):
        y = drum(r, kind, hard=1.0)
        y = reverb2(y, {'don': 1.1, 'ka': 0.7, 'tanggu': 0.8, 'boom': 2.0}[kind], 0.28, seed=v + 2)
        return punch(y, par=0.45, drive=1.3)
    if kind == 'roll':
        dur = 2.0
        y = np.zeros(n_(dur + 1.5))
        t = 0.0
        i = 0
        while t < dur:
            rate = 7.0 + 8.0 * (t / dur)
            add_at(y, drum(R(r.integers(1 << 30)), 'ka' if i % 2 else 'don', hard=1.0), n_(t), (0.18 + 0.82 * (t / dur) ** 1.4) * r.uniform(0.85, 1.0))
            t += 1.0 / rate * r.uniform(0.93, 1.07)
            i += 1
        add_at(y, drum(r, 'don', hard=1.0), n_(dur), 1.0)
        y = reverb2(y, 1.2, 0.3, seed=v)
        return punch(y, par=0.4, drive=1.2)
    if kind == 'march':
        dur = 4.0
        n = n_(dur)
        y = np.zeros(n + n_(1.5))
        beat = 0.5
        for b in range(8):
            if b in (0, 4):
                add_at(y, drum(R(11 + b), 'don'), n_(b * beat), 1.0)
            elif b in (2, 6):
                add_at(y, drum(R(21 + b), 'tanggu'), n_(b * beat), 0.8)
            else:
                add_at(y, drum(R(31 + b), 'ka'), n_(b * beat), 0.5)
            if b % 2 == 1:
                add_at(y, drum(R(41 + b), 'ka'), n_(b * beat + beat * 0.5), 0.25)
        # boots and armor, on the beat
        for b in range(8):
            add_at(y, rattle(R(51 + b), 0.25, 40, 0.1, 1.0), n_(b * beat + 0.01), 0.18)
        y = reverb2(y, 0.9, 0.25, seed=5)
        out = y[:n].copy()
        over = y[n:]
        out[:len(over)] += over                    # the tail runs into the start: a seamless loop
        return out
    raise KeyError(kind)


# ------------------------------------------------------------------ bells
def rec_bell(P, v, r):
    kind = P['kind']
    if kind == 'temple':
        f0 = [146.8, 164.8, 130.8][v % 3] * r.uniform(0.99, 1.01)
        y = bell(r, f0, 7.0, 1.0, True, 1.0, 0.8)
        y = y + 0.6 * pk(pad(boom(n_(0.4), 160, 90, 0.04, 0.1), len(y))) * peak(y)
        return punch(reverb2(y, 2.0, 0.28, seed=v + 4), par=0.25, drive=1.05)
    if kind == 'alarm':
        y = np.zeros(n_(2.6))
        fm, step = [1.0, 1.06, 0.94][v % 3], [0.13, 0.115, 0.145][v % 3]     # each variant: other pitch pair and speed
        for i in range(12):
            add_at(y, bell(R(100 + i + 97 * v), (520 if i % 2 else 620) * fm, 1.0, 0.18, False, 1.0, 1.0), n_(i * step), 1.0 - 0.02 * i)
        return punch(reverb2(y, 0.9, 0.22, seed=v + 4), par=0.3, drive=1.1)
    if kind == 'jingle':
        n = n_(0.36)
        y = np.zeros(n)
        for i in range(int(r.integers(3, 6))):
            f = r.uniform(2300, 5200)
            add_at(y, pk(metal_modes(r, f, 'bronze', 0.05 + 0.03 * r.random(), n_(0.32), 1.0, 0.04)), n_(r.uniform(0, 0.03)), r.uniform(0.5, 1.0))
        y = pk(y) + 0.35 * pk(pad(burst(r, 0.012, 3000, 9000, 0.0015), n))
        return punch(reverb(y, 0.18, 0.07, seed=v + 4), par=0.2, drive=1.05)
    if kind == 'great':
        f0 = [98.0, 110.0, 87.3][v % 3] * r.uniform(0.99, 1.01)
        y = bell(r, f0, 3.4, 1.0, True, 1.0, 0.8)
        y = y + 0.8 * pk(pad(boom(n_(0.6), 120, 55, 0.05, 0.16), len(y))) * peak(y)
        return punch(reverb2(y, 2.4, 0.3, seed=v + 4), par=0.25, drive=1.05)
    if kind == 'cymbal':
        n = n_(3.2)
        d = metal_modes(r, r.uniform(380, 520), 'disc', 1.4, n) * 0.6
        wash = bp(white(r, n), 3500, 15000, 1) * env_ad(n, 0.004, 0.9)
        sizzle = bp(white(r, n), 7000, 16000, 1) * env_ad(n, 0.05, 1.8)
        y = 0.8 * pk(d) + 1.0 * pk(wash) + 0.5 * pk(sizzle)
        return punch(reverb2(y, 1.2, 0.2, seed=v + 4), par=0.3, drive=1.2)
    raise KeyError(kind)


# ------------------------------------------------------------------ user interface
def rec_ui(P, v, r):
    k = P['kind']
    pit = [0, 2, 4][v % 3]                        # small pitch variation in tone steps
    base = mtof(D6 + pit - 12)
    if k == 'tick':
        return mix(tone(mtof(D6 + 7 + pit), 0.012, 'wood', r, 1.0, 0.1), 0.4 * pk(burst(r, 0.006, 3000, 9000, 0.001)))
    if k == 'click':
        y = mix(tone(mtof(D5 + 12 + pit), 0.035, 'wood', r), 0.7 * tone(mtof(D5 + pit - 5), 0.05, 'pluck', r), 0.5 * pk(burst(r, 0.01, 2000, 8000, 0.0015)))
        return reverb(y, 0.25, 0.08, seed=v)
    if k == 'confirm':
        y = mix(tone(mtof(D5 + pit), 0.4, 'bell', r), delay(tone(mtof(A5 + pit), 0.55, 'bell', r), 0.09), 0.5 * pk(burst(r, 0.01, 1500, 6000, 0.002)))
        return reverb2(y, 0.7, 0.2, seed=v)
    if k == 'back':
        y = mix(tone(mtof(A5 - 2 + pit), 0.22, 'bell', r), delay(tone(mtof(E5 - 1 + pit), 0.35, 'bell', r), 0.07), 0.4 * pk(burst(r, 0.01, 1000, 4000, 0.002)))
        return reverb2(y, 0.5, 0.14, seed=v)
    if k == 'error':
        n = n_(0.32)
        t = tt(n)
        sq = np.sign(np.sin(TAU * (118 + 4 * v) * t)) * 0.5 + np.sin(TAU * (118 + 4 * v) * t)
        env = np.where((t % 0.15) < 0.1, 1.0, 0.0) * np.minimum(1, (t % 0.15) / 0.004) * (t < 0.3)
        return lp(sq * env, 900, 2)
    if k == 'tab':
        y = mix(tone(mtof(E5 + 12 + pit), 0.05, 'wood', r), 0.5 * delay(tone(mtof(A5 + pit), 0.06, 'wood', r), 0.035))
        return y
    if k == 'slider':
        return tone(mtof(D5 + 12 + [0, 2, 4][v % 3]), 0.018, 'wood', r)
    if k in ('toggle_on', 'toggle_off'):
        up = k == 'toggle_on'
        a, b = (E5 - 2, A5 - 2) if up else (A5 - 2, E5 - 2)
        return mix(tone(mtof(a + 12), 0.06, 'wood', r), delay(tone(mtof(b + 12), 0.09, 'wood', r), 0.05))
    if k == 'page':
        n = n_(0.4)
        x = vfilter(white(r, n), fsweep(3000, 6500, n, 0.8), 1.0, 'bp') * (0.35 + 0.65 * np.abs(smooth_noise(r, n, 40.0))) * bell_env(n, 0.38, 0.35, 1.4)
        return pk(x) + 0.5 * pad(pk(burst(r, 0.02, 500, 3000, 0.006)), n)
    if k == 'scroll':
        return tone(mtof(D5 + 12 + pit), 0.012, 'wood', r) * 0.6
    if k == 'select_hero':
        y = mix(gong(r, 190, 2.0, 0.35, 1.0, 0.1, 0.1, 1.0) * 0.55, tone(mtof(D5 + pit), 0.5, 'bell', r), 0.7 * delay(cloth(r, 0.3, 800, 4000, 0.4), 0.02), 0.5 * pk(thump(n_(0.3), 180, 90, 0.03, 0.08)))
        return reverb2(y, 1.0, 0.25, seed=v)
    if k == 'select_weapon':
        sh = rec_sheath({'draw': True}, v, r)
        y = mix(sh, delay(0.6 * tone(mtof(A5 + 12 + pit), 0.25, 'glass', r), 0.3), delay(pk(thump(n_(0.2), 220, 110, 0.02, 0.05)), 0.33))
        return reverb2(y, 0.6, 0.15, seed=v)
    if k == 'levelup':
        y = seq([D5, F5s, A5, D6], 'bell', 0.5, 0.11, r, 1.0, 1.6)
        y = y + 0.6 * pad(brass(r, 293.66, 0.9, 1.3, 0.05, 0.4, 0.005, 5.5, 0.02, formant=1400), len(y)) * 0.5
        y = y + 0.5 * pad(pk(burst(r, 1.5, 5000, 14000, 0.5)), len(y)) * peak(y) * 0.3
        return punch(reverb2(y, 1.4, 0.3, seed=v), par=0.3, drive=1.1)
    if k == 'unlock':
        y = mix(seq([D5, A5, D6 + 4], 'bell', 0.6, 0.13, r, 1.0, 2.0), 0.35 * pad(gong(r, 160, 2.5, 0.4, 0.5, 0.2, 0.1), n_(3.0)))
        y = y + 0.4 * pad(glass_shards(r, 1.5, 12, 4000, 11000, 0.5, 0.2, 0.2, 0.3), len(y))
        return reverb2(y, 1.5, 0.3, seed=v)
    if k == 'coin':
        y = np.zeros(n_(0.7))
        for i in range(3 + v):
            f = r.uniform(2800, 4600)
            add_at(y, mix(ping(f, 0.05, 1.0), 0.6 * ping(f * 1.504, 0.04), 0.3 * ping(f * 2.51, 0.03)), n_(i * 0.055 + r.uniform(0, 0.01)), 1.0 - 0.1 * i)
        return reverb(y, 0.3, 0.1, seed=v)
    if k == 'buy':
        y = mix(rec_ui({'kind': 'coin'}, v, r), delay(tone(mtof(D5 + 12), 0.25, 'bell', r), 0.2), delay(0.6 * pk(thump(n_(0.2), 200, 100, 0.02, 0.04)), 0.22))
        return reverb2(y, 0.5, 0.15, seed=v)
    if k == 'upgrade':
        hit = mix(metal_modes(r, 620, 'bar', 0.45) * 1.0, 1.2 * pk(burst(r, 0.02, 2000, 9000, 0.002)), 0.9 * pk(thump(n_(0.4), 180, 70, 0.03, 0.1)))
        shine = np.zeros(n_(1.6))
        for i, m in enumerate((A5, D6, F5s + 12, A5 + 12, D6 + 12)):
            add_at(shine, tone(mtof(m), 0.35, 'glass', r), n_(0.08 * i), 0.6)
        y = mix(pad(hit, n_(2.0)), delay(shine, 0.25))
        return punch(reverb2(y, 1.1, 0.25, seed=v), par=0.3, drive=1.2)
    if k == 'equip':
        y = mix(clink(r, r.uniform(1800, 2800), 0.04, 1.0), delay(clink(r, r.uniform(2400, 3600), 0.03, 0.7), 0.05), delay(cloth(r, 0.2, 800, 3000, 0.4), 0.03) * 0.5,
                delay(pk(thump(n_(0.15), 200, 100, 0.02, 0.04)), 0.02) * 0.5)
        return reverb(y, 0.3, 0.1, seed=v)
    if k == 'pause':
        n = n_(0.5)
        x = vfilter(white(r, n), fsweep(3500, 300, n, 1.5), 1.5, 'bp') * bell_env(n, 0.45, 0.4, 1.5)
        return pk(x) * 0.8 + pad(pk(thump(n_(0.3), 140, 60, 0.04, 0.1)), n) * 0.6
    if k == 'resume':
        n = n_(0.4)
        x = vfilter(white(r, n), fsweep(300, 3500, n, 1.5), 1.5, 'bp') * bell_env(n, 0.38, 0.6, 1.5)
        return pk(x) * 0.8 + delay(pad(pk(thump(n_(0.2), 180, 90, 0.03, 0.06)), n_(0.25)), 0.22)[:n] * 0.5
    if k == 'start_battle':
        y = mix(drum(r, 'don'), delay(drum(R(5), 'don'), 0.22) * 0.9, delay(_horn_note(r, 110, 1.0, 1.2, 0.08, 0.4, 900) * 0.5, 0.18))
        return punch(reverb2(y, 1.2, 0.3, seed=v), par=0.4, drive=1.2)
    if k == 'map_move':
        y = mix(tone(mtof(D5 + pit), 0.09, 'wood', r), 0.5 * pk(burst(r, 0.02, 400, 1800, 0.006)))
        return reverb(y, 0.3, 0.1, seed=v)
    if k == 'map_select':
        y = mix(0.6 * gong(r, 200, 1.6, 0.3, 1.0, 0.1, 0.1), tone(mtof(D5 + pit), 0.45, 'bell', r), 0.8 * pk(thump(n_(0.3), 190, 80, 0.03, 0.08)), 0.5 * pk(burst(r, 0.02, 800, 4000, 0.004)))
        return punch(reverb2(y, 0.9, 0.2, seed=v), par=0.3, drive=1.1)
    if k == 'dialog':
        return tone(mtof(D5 + 12 + [0, 2, 4][v % 3]), 0.014, 'wood', r) * 0.7
    if k == 'dialog_next':
        return mix(tone(mtof(A5 + pit), 0.06, 'wood', r), 0.5 * pk(burst(r, 0.01, 800, 3000, 0.003)))
    if k == 'notify':
        return reverb(mix(tone(mtof(A5 + pit), 0.2, 'bell', r), delay(tone(mtof(D6 + pit), 0.3, 'bell', r), 0.1)), 0.4, 0.12, seed=v)
    if k == 'warning':
        y = np.zeros(n_(0.9))
        for i in range(2):
            add_at(y, mix(tone(mtof(D5 + 1), 0.18, 'bell', r) * 0.9, tone(mtof(D5 + 1 + 6), 0.14, 'bell', r) * 0.7, 0.5 * pk(burst(r, 0.02, 600, 3000, 0.004))), n_(i * 0.28))
        return reverb(y, 0.4, 0.12, seed=v)
    if k == 'countdown':
        return mix(tone(mtof(A5 - 12 + pit), 0.2, 'bell', r), 0.5 * pk(burst(r, 0.01, 1000, 5000, 0.002)))
    if k == 'result_tick':
        return tone(mtof(D5 + 12 + [0, 2, 4][v % 3]), 0.014, 'wood', r) * 0.5
    if k == 'rank':
        y = mix(pk(thump(n_(0.6), 150, 52, 0.04, 0.18, 2.0)) * 1.0, pk(burst(r, 0.05, 600, 5000, 0.01)), metal_modes(r, 760, 'bar', 0.5, n_(1.5)) * 0.4, 0.8 * delay(pk(burst(r, 0.2, 2000, 9000, 0.05)), 0.03))
        return punch(reverb2(y, 0.9, 0.22, seed=v), par=0.4, drive=1.3)
    if k == 'rank_s':
        y = mix(seq([D5, F5s, A5, D6], 'bell', 0.6, 0.13, r, 1.0, 2.5),
                np.zeros(n_(3.0)) + 0.0)
        br = np.zeros(n_(3.0))
        for t0, m, d in ((0.0, 0, 0.3), (0.3, 4, 0.3), (0.6, 7, 1.6)):
            add_at(br, brass(r, 293.66 * 2 ** (m / 12.0), d, 1.5, 0.04, 0.5, 0.005, 5.5, 0.03, formant=1500), n_(t0), 0.7)
        cym = bp(white(r, n_(2.5)), 4000, 15000, 1) * env_ad(n_(2.5), 0.01, 0.8)
        y = mix(y, br, 0.5 * pk(cym) * peak(y), delay(drum(r, 'don'), 0.0) * 0.8)
        return punch(reverb2(y, 1.6, 0.3, seed=v), par=0.3, drive=1.1)
    if k == 'save':
        return reverb(mix(tone(mtof(D6), 0.3, 'bell', r), delay(tone(mtof(A5 + 12), 0.4, 'bell', r), 0.08)), 0.5, 0.12, seed=v)
    if k == 'typewriter':
        n = n_(1.4)
        x = vfilter(white(r, n), fsweep(180, 900, n, 0.5), 1.0, 'bp') * bell_env(n, 1.3, 0.5, 1.4)
        y = pk(x) * 0.7 + 0.4 * pad(bell(r, 220, 1.2, 0.5, True, 1.0, 0.0), n)
        return reverb2(y, 1.0, 0.25, seed=v)
    raise KeyError(k)


# ------------------------------------------------------------------ musou
def _shimmer(r, n, freqs, lvl=1.0, rate=0.7):
    t = tt(n)
    y = np.zeros(n)
    for f in freqs:
        y += np.sin(TAU * f * t + r.uniform(0, 6)) * (0.6 + 0.4 * np.sin(TAU * rate * r.uniform(0.7, 1.4) * t + r.uniform(0, 6)))
    return lvl * y / len(freqs)


def rec_musou(P, v, r):
    part = P['part']
    if part == 'start':
        dur = 2.6
        n = n_(dur + 2.0)
        t = tt(n)
        rise = vfilter(white(r, n), fsweep(250, 9000, n, 0.6), 1.8, 'bp') * pw(n, [(0, 0), (1.1, 0.7), (1.3, 1.0), (1.32, 0.0)])
        low = sinef(fsweep(55, 110, n, 0.5)) * pw(n, [(0, 0), (1.2, 1.0), (1.3, 0.0)]) * 0.6
        sw = _shimmer(r, n, [587.3, 880, 1174.7, 1760, 2349], 0.6, 1.5) * pw(n, [(0, 0), (1.1, 0.6), (1.32, 1.0), (1.4, 0.0), (1.6, 0.35), (3.0, 0.0)])
        T = 1.3
        impact = mix(boom(n_(2.5), 120, 28, 0.25, 0.9, 1.4), 1.2 * thump(n_(1.0), 200, 55, 0.04, 0.22, 2.2), 0.9 * pk(burst(r, 0.4, 500, 9000, 0.06)), 0.4 * gong(r, 140, 3.0, 0.7, 0.5, 0.4, 0.3))
        y = np.zeros(n)
        add_at(y, pk(rise), 0, 0.9)
        add_at(y, low, 0, 0.7)
        add_at(y, pk(sw), 0, 0.5)
        add_at(y, pk(impact), n_(T), 1.6)
        add_at(y, pk(brass(r, 146.8, 1.4, 1.3, 0.05, 0.6, 0.005, 5.0, 0.0, formant=900)), n_(T), 0.45)
        y = reverb2(y, 1.8, 0.28, seed=v + 3)
        return punch(y, par=0.4, drive=1.2)
    if part == 'charge':
        dur = 1.5
        n = n_(dur + 0.6)
        rise = vfilter(white(r, n), fsweep(250, 6500, n, 0.7), 1.6, 'bp') * pw(n, [(0, 0), (dur * 0.9, 1.0), (dur, 0.7), (dur + 0.4, 0)])
        low = sinef(fsweep(48, 120, n, 0.6)) * pw(n, [(0, 0), (dur * 0.9, 0.8), (dur + 0.3, 0)])
        sw = _shimmer(r, n, [440.0, 587.3, 880, 1174.7, 1760], 0.6, 1.2) * pw(n, [(0, 0), (dur * 0.9, 0.8), (dur + 0.4, 0)])
        y = 0.8 * pk(rise) + 0.7 * pk(low) + 0.5 * pk(sw)
        for i, t0 in enumerate(np.linspace(0.1, dur - 0.1, 6)):                    # a pulse that gets faster
            add_at(y, pk(thump(n_(0.25), 100, 50, 0.04, 0.07, 1.8)), n_(t0 * (0.9 + 0.1 * i / 6)), 0.35 + 0.1 * i)
        return punch(reverb2(y, 1.0, 0.22, seed=v + 3), par=0.3, drive=1.1)
    if part == 'ready':
        n = n_(2.2)
        y = np.zeros(n)
        for i, m in enumerate((D5, F5s, A5)):
            add_at(y, tone(mtof(m), 0.7, 'bell', r), n_(0.14 * i), 0.8)
        add_at(y, _shimmer(r, n_(1.6), [880, 1174.7, 1480, 1760], 0.5, 1.0) * pw(n_(1.6), [(0, 0), (0.4, 1), (1.6, 0)]), n_(0.3), 0.5)
        for t0 in (0.0, 0.18, 0.62, 0.8):
            add_at(y, pk(thump(n_(0.3), 90, 45, 0.04, 0.09, 2.0)), n_(t0), 0.9 if t0 in (0.0, 0.62) else 0.6)
        return punch(reverb2(y, 1.2, 0.25, seed=v), par=0.35, drive=1.2)
    if part == 'end':
        n = n_(1.6)
        x = vfilter(white(r, n), fsweep(4000, 300, n, 1.2), 1.4, 'bp') * pw(n, [(0, 0.4), (0.15, 1), (1.4, 0)])
        y = pk(x) * 0.6 + 0.6 * pad(tone(mtof(D5 - 12), 0.6, 'bell', r), n)
        y = y + 0.6 * pad(pk(thump(n_(0.5), 100, 40, 0.1, 0.2)), n)
        return reverb2(y, 1.2, 0.25, seed=v)
    if part == 'loop':
        return _musou_loop(P['flavor'], r)
    if part == 'finisher':
        return _musou_finisher(P['flavor'], v, r)
    raise KeyError(part)


def fe(x, frac=0.3):
    """Fade out the last `frac` of a snippet (a component that stops abruptly would click)."""
    m = max(8, int(len(x) * frac))
    x = x.copy()
    x[-m:] *= np.cos(np.linspace(0, np.pi / 2, m)) ** 2
    return x


def _loop_noise(r, n, fn):
    return circ_filter_noise(r, n, fn)


def _musou_loop(fl, r):
    dur = 3.2
    n = n_(dur)
    t = tt(n)
    f1 = 1.0 / dur
    # heartbeat pulse of the cast: four soft thumps per loop, wrapped
    buf = np.zeros(n + n_(1.0))
    for i in range(4):
        add_at(buf, pk(thump(n_(0.5), 85, 42, 0.05, 0.14, 2.0)), n_(i * dur / 4), 0.8 if i % 2 == 0 else 0.55)
    pulse = buf[:n].copy()
    pulse[:len(buf) - n] += buf[n:]
    bed = _loop_noise(r, n, lambda x: lp(x, 250, 2)) * 0.5
    y = 0.8 * pulse + 0.25 * pk(bed)
    if fl == 'blade':
        tex = _loop_noise(r, n, lambda x: vfilter(x, 1800 + 1000 * np.sin(TAU * 2 * f1 * np.arange(len(x)) / SR), 2.0, 'bp'))
        shim = np.zeros(n + n_(1.0))
        for tk in r.uniform(0, dur, 10):
            add_at(shim, metal_modes(r, r.uniform(1800, 4200), 'bar', 0.25), n_(tk))
        sh = shim[:n].copy(); sh[:len(shim) - n] += shim[n:]
        y = y + 0.55 * pk(tex) + 0.5 * pk(sh)
    elif fl == 'earth':
        rum = _loop_noise(r, n, lambda x: lp(x, 140, 3)) * 1.0
        deb = np.zeros(n + n_(1.0))
        for tk in r.uniform(0, dur, 22):
            add_at(deb, burst(r, 0.05, 400, 4000, 0.01), n_(tk), r.uniform(0.2, 1.0))
        d2 = deb[:n].copy(); d2[:len(deb) - n] += deb[n:]
        y = y + 0.9 * pk(rum) + 0.4 * pk(d2) + 0.3 * np.sin(TAU * 9 * f1 * t) * 0.5
    elif fl == 'fire':
        roar = _loop_noise(r, n, lambda x: lp(x, 1400, 2) * (0.6 + 0.4 * smooth_noise(r, len(x), 9)))
        cr = np.zeros(n + n_(0.5))
        for tk in r.uniform(0, dur, 90):
            add_at(cr, burst(r, 0.02, 800, 6000, 0.003), n_(tk), r.uniform(0.1, 1.0))
        c2 = cr[:n].copy(); c2[:len(cr) - n] += cr[n:]
        y = y + 0.9 * pk(roar) + 0.5 * pk(c2)
    elif fl == 'ice':
        wind = _loop_noise(r, n, lambda x: bp(x, 2500, 7000, 2))
        sp = np.zeros(n + n_(1.0))
        for tk in r.uniform(0, dur, 18):
            add_at(sp, tone(r.uniform(2800, 7500), 0.08, 'glass', r), n_(tk), r.uniform(0.2, 1.0))
        s2 = sp[:n].copy(); s2[:len(sp) - n] += sp[n:]
        y = y + 0.4 * pk(wind) + 0.7 * pk(s2) + 0.25 * np.sin(TAU * 275 * f1 * t) * (0.6 + 0.4 * np.sin(TAU * 4 * f1 * t))
    elif fl == 'lightning':
        buzz = sum(np.sin(TAU * 38 * f1 * k * t + k) / k for k in range(1, 18)) * 0.3
        cr = np.zeros(n + n_(0.5))
        for tk in r.uniform(0, dur, 60):
            add_at(cr, burst(r, 0.015, 2500, 12000, 0.0015) * 1.0, n_(tk), r.uniform(0.2, 1.0))
        c2 = cr[:n].copy(); c2[:len(cr) - n] += cr[n:]
        siz = _loop_noise(r, n, lambda x: hp(x, 5000, 2))
        y = y + 0.5 * pk(lp(buzz, 3500, 2)) + 0.8 * pk(c2) + 0.3 * pk(siz)
    elif fl == 'wind':
        sw = _loop_noise(r, n, lambda x: vfilter(x, 700 + 500 * np.sin(TAU * 2 * f1 * np.arange(len(x)) / SR), 1.5, 'bp'))
        wh = _loop_noise(r, n, lambda x: vfilter(x, 2200 + 700 * np.sin(TAU * 3 * f1 * np.arange(len(x)) / SR + 1), 8.0, 'bp'))
        y = y + 0.9 * pk(sw) + 0.35 * pk(wh)
    elif fl == 'water':
        fl1 = _loop_noise(r, n, lambda x: bp(x, 300, 1800, 2))
        fl2 = _loop_noise(r, n, lambda x: bp(x, 2000, 7000, 1))
        bub = np.zeros(n + n_(0.5))
        for tk in r.uniform(0, dur, 26):
            f = r.uniform(300, 1200)
            m_ = n_(0.05)
            add_at(bub, sinef(np.linspace(f, f * 1.8, m_)) * edec(m_, 0.015), n_(tk), r.uniform(0.2, 0.8))
        b2 = bub[:n].copy(); b2[:len(bub) - n] += bub[n:]
        y = y + 0.8 * pk(fl1) + 0.4 * pk(fl2) + 0.35 * pk(b2)
    elif fl == 'light':
        pad_ = _shimmer(r, n, [293.66 * k for k in (1, 2, 3, 4, 5, 6)] + [440 * k for k in (1, 2, 3)], 1.0, 2 * f1)
        sp = np.zeros(n + n_(1.0))
        for tk in r.uniform(0, dur, 12):
            add_at(sp, tone(mtof(r.choice([D6, A5 + 12, F5s + 12, D6 + 12])), 0.25, 'chime', r), n_(tk), r.uniform(0.2, 0.7))
        s2 = sp[:n].copy(); s2[:len(sp) - n] += sp[n:]
        y = y + 0.9 * pk(pad_) + 0.5 * pk(s2)
    elif fl == 'dark':
        dr = sum(np.sin(TAU * (55 * k + d * f1) * t + k) / k for k, d in ((1, 0), (2, 1), (3, -2)))
        wh = _loop_noise(r, n, lambda x: vfilter(x, 500 + 300 * np.sin(TAU * 2 * f1 * np.arange(len(x)) / SR), 6.0, 'bp'))
        y = y + 0.8 * pk(lp(np.tile(dr, 3), 300, 2)[n:2 * n]) + 0.3 * pk(wh) + 0.3 * pk(_loop_noise(r, n, lambda x: lp(x, 180, 2)))
    elif fl == 'poison':
        hiss = _loop_noise(r, n, lambda x: bp(x, 3500, 9000, 1))
        bub = np.zeros(n + n_(0.5))
        for tk in r.uniform(0, dur, 30):
            f = r.uniform(200, 700)
            m_ = n_(0.06)
            add_at(bub, sinef(np.linspace(f, f * 2.0, m_)) * edec(m_, 0.02), n_(tk), r.uniform(0.2, 1.0))
        b2 = bub[:n].copy(); b2[:len(bub) - n] += bub[n:]
        y = y + 0.45 * pk(hiss) + 0.9 * pk(b2) + 0.4 * pk(_loop_noise(r, n, lambda x: lp(x, 200, 2)))
    st = np.stack([y, np.roll(y, n_(0.011)) * 0.96], axis=1)       # a little width, still seamless (np.roll)
    return st


def _musou_finisher(fl, v, r):
    n = n_(4.5)
    k = r.uniform(0.95, 1.05)
    core = mix(boom(n_(3.0), 105 * k, 26, 0.3, 1.0, 1.4) * 1.0, 1.1 * thump(n_(1.2), 210 * k, 52, 0.05, 0.22, 2.3), 0.9 * pk(burst(r, 0.35, 400, 9000, 0.05)),
               0.8 * pk(burst(r, 0.02, 2500, 12000, 0.002)))
    y = np.zeros(n)
    add_at(y, pk(core), 0, 1.6)
    flav = np.zeros(n)

    def put(snip, i, g=1.0):
        add_at(flav, fe(snip), i, g)
    if fl == 'blade':
        put(metal_modes(r, r.uniform(900, 1400), 'bar', 1.6, n_(3.5)), 0, 0.7)
        put(whoosh(r, 0.5, 6500, 1500, 1.2, 0.3, 1.5), 0, 0.8)
        put(pk(sinef(fsweep(800, 3600, n_(0.4), 1.0)) * edec(n_(0.4), 0.15)), 0, 0.4)
    elif fl == 'earth':
        put(pk(bp(brown(r, n_(3.0)), 30, 250, 2) * env_ad(n_(3.0), 0.02, 0.9)), 0, 1.0)
        put(debris(r, 3.0, 300, 0.9, 400, 7000, 1.0, 0.4), n_(0.05), 1.0)
        for i, t0 in enumerate((0.15, 0.35, 0.6)):
            put(pk(boom(n_(1.0), 80, 32, 0.08, 0.3)), n_(t0), 0.6 / (1 + i))
        put(pk(creak(r, 1.4, 25, 50, 90, 240, 0.6, 3.0)), n_(0.2), 0.5)
    elif fl == 'fire':
        put(pk(lp(white(r, n_(3.5)), 1600, 2) * (0.6 + 0.4 * smooth_noise(r, n_(3.5), 12)) * env_ad(n_(3.5), 0.03, 1.0)), 0, 1.0)
        put(crackle(r, 3.0, 160, 600, 6000, 1.0, n_(3.0)), n_(0.1), 0.8)
        put(whoosh(r, 1.0, 1400, 300, 0.8, 0.3, 1.4, low=0.5), 0, 0.8)
    elif fl == 'ice':
        put(glass_shards(r, 3.0, 40, 2200, 11000, 1.0, 0.1, 0.0, 0.5), 0, 1.0)
        put(tone(mtof(A5 + 12), 0.9, 'glass', r), n_(0.05), 0.6)
        put(pk(bp(white(r, n_(2.0)), 5000, 14000, 1) * env_ad(n_(2.0), 0.02, 0.5)), 0, 0.6)
    elif fl == 'lightning':
        for t0 in (0.0, 0.05, 0.13):
            put(pk(burst(r, 0.06, 800, 14000, 0.008)), n_(t0), 1.0 - t0 * 3)
        put(pk(crackle(r, 1.8, 220, 1500, 12000, 1.0)), n_(0.1), 0.8)
        put(pk(bp(brown(r, n_(3.8)), 35, 300, 2) * env_ad(n_(3.8), 0.15, 1.2)), n_(0.2), 0.9)
    elif fl == 'wind':
        put(whoosh(r, 1.4, 1800, 250, 0.9, 0.25, 1.4, low=0.7), 0, 1.0)
        put(pk(vfilter(white(r, n_(2.2)), fsweep(2500, 700, n_(2.2), 0.8), 6.0, 'bp') * env_ad(n_(2.2), 0.05, 0.8)), 0, 0.5)
    elif fl == 'water':
        put(pk(bp(white(r, n_(3.0)), 200, 5000, 2) * env_ad(n_(3.0), 0.04, 0.9)), 0, 1.0)
        for tk in r.uniform(0.1, 1.6, 22):
            f = r.uniform(300, 1300)
            m_ = n_(0.05)
            put(sinef(np.linspace(f, f * 1.9, m_)) * edec(m_, 0.015), n_(tk), r.uniform(0.2, 0.7))
    elif fl == 'light':
        put(_shimmer(r, n_(3.5), [293.66 * k for k in (1, 2, 3, 4, 5, 6, 8)], 1.0, 1.0) * env_ad(n_(3.5), 0.02, 1.2), 0, 1.0)
        put(seq([D5, A5, D6, F5s + 12], 'chime', 0.8, 0.07, r, 1.0, 2.0), n_(0.05), 0.8)
    elif fl == 'dark':
        put(pk(lp(sum(np.sin(TAU * (45 * 2 ** (d / 12.0)) * tt(n_(3.5)) + d) for d in (0, 0.3, -0.4)), 260, 2) * env_ad(n_(3.5), 0.05, 1.4)), 0, 1.0)
        put(pk(whoosh(r, 1.4, 600, 150, 1.0, 0.7, 1.2)), 0, 0.7)
        put(pk(vfilter(white(r, n_(3.0)), fsweep(500, 250, n_(3.0), 0.6), 7.0, 'bp') * env_ad(n_(3.0), 0.2, 1.0)), 0, 0.4)
    elif fl == 'poison':
        put(pk(bp(white(r, n_(3.0)), 3000, 10000, 1) * env_ad(n_(3.0), 0.03, 0.9)), 0, 0.8)
        for tk in r.uniform(0.1, 2.2, 30):
            f = r.uniform(200, 700)
            m_ = n_(0.07)
            put(sinef(np.linspace(f, f * 2.0, m_)) * edec(m_, 0.02), n_(tk), r.uniform(0.2, 0.9))
    y = y + 0.9 * flav
    y = eq(y, lo_shelf=(100, 3.0))
    y = reverb2(y, 2.4, 0.3, seed=v + 11)
    return punch(y, par=0.5, drive=1.3)


# ------------------------------------------------------------------ events
def rec_event(P, v, r):
    k = P['kind']
    if k == 'ko_tick':
        m = D5 + 12 + [0, 2, 4, 7, 9, 12][v % 6]
        y = mix(tone(mtof(m), 0.07, 'pluck', r), 0.8 * pk(thump(n_(0.12), 220, 120, 0.02, 0.025)), 0.5 * pk(burst(r, 0.01, 2500, 9000, 0.0015)))
        return y
    if k == 'ko_ms':
        y = mix(gong(r, 180, 3.5, 0.5, 1.0, 0.2, 0.2) * 0.8, delay(drum(r, 'don'), 0.0), delay(drum(R(3), 'don'), 0.25) * 0.8)
        return punch(reverb2(y, 1.2, 0.25, seed=v), par=0.4, drive=1.2)
    if k == 'ko_ms_big':
        y = mix(gong(r, 130, 5.0, 0.9, 1.4, 0.3, 0.4), drum(r, 'don'), delay(drum(R(3), 'don'), 0.2), delay(drum(R(4), 'don'), 0.4) * 1.1,
                delay(_horn_note(r, 110, 1.2, 1.2, 0.06, 0.5, 900), 0.1) * 0.8)
        return punch(reverb2(y, 1.6, 0.3, seed=v), par=0.4, drive=1.2)
    if k == 'ko_ms_huge':
        y = np.zeros(n_(6.0))
        add_at(y, gong(r, 100, 6.0, 1.2, 1.6, 0.5, 0.6), 0, 1.0)
        add_at(y, rec_drum({'kind': 'roll'}, v, R(8)), 0, 0.8)
        for t0, m, d in ((1.0, 0, 0.4), (1.5, 7, 0.4), (2.0, 12, 2.0)):
            add_at(y, _horn_note(r, 110 * 2 ** (m / 12.0), d, 1.3, 0.06, 0.5, 900), n_(t0), 0.9)
        add_at(y, pk(bp(white(r, n_(3.5)), 4000, 15000, 1) * env_ad(n_(3.5), 0.02, 1.0)), n_(1.9), 0.6)
        add_at(y, cheer_bed(r, 3.0) * pw(n_(3.0), [(0, 0), (0.4, 1), (2.4, 0.8), (3.0, 0)]), n_(1.8), 0.5)
        add_at(y, drum(r, 'don'), n_(2.0), 1.2)
        return punch(reverb2(y, 2.0, 0.28, seed=v), par=0.35, drive=1.2)
    if k == 'combo':
        y = mix(seq([A5, D6, F5s + 12], 'bell', 0.5, 0.06, r, 1.0, 1.8), 0.5 * pk(thump(n_(0.3), 200, 90, 0.03, 0.07)))
        return reverb2(y, 1.0, 0.22, seed=v)
    if k == 'officer_down':
        n = n_(4.5)
        y = np.zeros(n)
        add_at(y, mix(boom(n_(3.5), 100, 24, 0.3, 1.2, 1.4), 1.0 * thump(n_(1.0), 190, 48, 0.05, 0.2, 2.2), 0.8 * pk(burst(r, 0.3, 300, 8000, 0.06))), 0, 1.5)
        add_at(y, gong(r, 110, 5.0, 1.0, 1.2, 0.4, 0.4), n_(0.05), 0.8)
        gasp = vfilter(white(r, n_(0.7)), fsweep(900, 1700, n_(0.7), 0.5), 1.6, 'bp') * pw(n_(0.7), [(0, 0), (0.3, 1), (0.7, 0)])
        add_at(y, pk(gasp), n_(0.3), 0.7)
        add_at(y, cheer_bed(r, 1.6) * pw(n_(1.6), [(0, 0), (0.15, 1), (1.6, 0)]), n_(0.35), 0.35)
        return punch(reverb2(y, 2.0, 0.3, seed=v), par=0.4, drive=1.2)
    if k == 'ally_down':
        y = np.zeros(n_(4.5))
        add_at(y, _horn_note(r, 82.4, 2.0, 0.8, 0.2, 0.9, 600), 0, 1.0)
        for i in range(6):
            add_at(y, drum(R(60 + i), 'don'), n_(1.0 + i * 0.55), 0.7 * 0.7 ** i)
        return punch(reverb2(y, 2.0, 0.3, seed=v), par=0.3, drive=1.1)
    if k == 'base_cap':
        y = np.zeros(n_(5.0))
        add_at(y, pk(cloth(r, 0.9, 500, 3500, 0.4, 0.5)), 0, 0.7)
        add_at(y, rec_horn({'kind': 'charge'}, v, r), n_(0.3), 0.9)
        for i in range(4):
            add_at(y, drum(R(70 + i), 'don' if i % 2 == 0 else 'tanggu'), n_(0.4 + i * 0.35), 0.8)
        add_at(y, cheer_bed(r, 2.0) * pw(n_(2.0), [(0, 0), (0.3, 1), (2.0, 0)]), n_(1.0), 0.4)
        return reverb2(y, 1.4, 0.2, seed=v)
    if k == 'base_lost':
        y = np.zeros(n_(4.5))
        add_at(y, _horn_note(r, 110, 1.6, 0.9, 0.12, 0.8, 700) * 1.0, 0, 1.0)
        add_at(y, brass(r, 110, 1.6, 0.8, 0.1, 0.8, 0.004, 5, 0.0, glide=fsweep(110, 73, n_(2.4), 1.0), formant=700), n_(1.4), 0.8)
        add_at(y, gong(r, 95, 4.0, 0.9, 1.0, 0.3, 0.3), n_(1.5), 0.6)
        return punch(reverb2(y, 2.0, 0.3, seed=v), par=0.3, drive=1.1)
    if k == 'obj_new':
        y = mix(tone(mtof(D5), 0.5, 'bell', r), delay(tone(mtof(A5), 0.6, 'bell', r), 0.16), 0.5 * pk(thump(n_(0.3), 180, 80, 0.03, 0.07)))
        return reverb2(y, 1.0, 0.2, seed=v)
    if k == 'obj_done':
        y = mix(seq([D5, F5s, A5], 'bell', 0.5, 0.1, r, 1.0, 1.5), delay(gong(r, 190, 2.0, 0.4, 0.8, 0.1, 0.1), 0.0) * 0.5)
        return reverb2(y, 1.0, 0.2, seed=v)
    if k == 'reinf':
        y = np.zeros(n_(4.5))
        add_at(y, rec_horn({'kind': 'charge'}, v, r), 0, 1.0)
        add_at(y, cheer_bed(r, 3.0) * pw(n_(3.0), [(0, 0), (0.8, 1), (2.4, 1), (3.0, 0)]), n_(0.9), 0.55)
        for i in range(4):
            add_at(y, drum(R(80 + i), 'don'), n_(1.0 + 0.3 * i), 0.8)
        return punch(reverb2(y, 1.6, 0.25, seed=v), par=0.3, drive=1.1)
    if k == 'battle_start':
        y = np.zeros(n_(5.0))
        add_at(y, rec_drum({'kind': 'roll'}, v, r), 0, 0.9)
        add_at(y, rec_horn({'kind': 'long'}, v, r), n_(1.8), 1.0)
        add_at(y, drum(r, 'don'), n_(2.0), 1.2)
        add_at(y, gong(r, 140, 4.0, 0.8, 1.2, 0.3, 0.3), n_(2.0), 0.6)
        return punch(reverb2(y, 1.8, 0.28, seed=v), par=0.3, drive=1.1)
    if k == 'heartbeat':
        y = np.zeros(n_(1.4))
        add_at(y, pk(thump(n_(0.4), 100 + 8 * v, 48, 0.05, 0.1, 2.0)), 0, 1.0)
        add_at(y, pk(thump(n_(0.4), 90 + 8 * v, 42, 0.05, 0.1, 2.0)), n_(0.22), 0.75)
        add_at(y, pk(burst(r, 0.05, 80, 500, 0.01)), 0, 0.3)
        return reverb2(y, 0.5, 0.12, seed=v)
    if k == 'gold':
        y = rec_ui({'kind': 'coin'}, v, r)
        return y
    if k == 'health':
        n = n_(0.8)
        y = mix(sinef(fsweep(300, 900, n_(0.25), 0.8)) * edec(n_(0.25), 0.08), 0.8 * delay(tone(mtof(A5), 0.3, 'glass', r), 0.12), 0.6 * delay(tone(mtof(D6), 0.35, 'glass', r), 0.2),
                0.5 * pk(thump(n_(0.2), 200, 100, 0.02, 0.05)))
        return reverb2(y, 0.6, 0.15, seed=v)
    if k == 'item':
        y = mix(clink(r, r.uniform(1800, 2600), 0.05, 1.0), delay(clink(r, r.uniform(2600, 3600), 0.04, 0.8), 0.06), 0.6 * delay(cloth(r, 0.2, 600, 3000, 0.4), 0.02), 0.6 * pk(thump(n_(0.2), 190, 90, 0.02, 0.05)))
        return reverb2(y, 0.5, 0.12, seed=v)
    if k == 'rare':
        y = np.zeros(n_(2.6))
        for i, m in enumerate((D6, F5s + 12, A5 + 12, D6 + 12, F5s + 24)):
            add_at(y, tone(mtof(m), 0.5, 'glass', r), n_(0.07 * i), 0.8)
        add_at(y, glass_shards(r, 1.6, 14, 4500, 12000, 0.6, 0.15, 0.1, 0.3), n_(0.1), 0.5)
        add_at(y, pk(thump(n_(0.4), 160, 70, 0.04, 0.1)), 0, 0.5)
        return reverb2(y, 1.5, 0.3, seed=v)
    if k == 'chest':
        y = np.zeros(n_(1.8))
        add_at(y, pk(modal(n_(0.1), np.array([900.0, 2100.0]), np.array([.015, .01]), np.array([1, .5]), r)), 0, 0.8)
        add_at(y, creak(r, 0.8, 25, 45, 300, 800, 0.5, 6.0), n_(0.12), 0.7)
        add_at(y, pk(thump(n_(0.3), 140, 65, 0.03, 0.08)), n_(0.95), 0.9)
        add_at(y, mix(clink(r, 2200, 0.05), 0.6 * tone(mtof(A5 + 12), 0.3, 'glass', r)), n_(0.98), 0.6)
        return reverb(y, 0.5, 0.15, seed=v)
    if k == 'fire_attack':
        n = n_(4.5)
        y = np.zeros(n)
        add_at(y, pk(lp(white(r, n_(4.0)), 1500, 2) * (0.6 + 0.4 * smooth_noise(r, n_(4.0), 10)) * pw(n_(4.0), [(0, 0), (1.0, 1), (3.0, 0.8), (4.0, 0)])), 0, 0.9)
        add_at(y, crackle(r, 3.5, 140, 600, 6000, 1.0, n_(3.5)), n_(0.3), 0.7)
        add_at(y, pk(boom(n_(1.5), 90, 36, 0.1, 0.4)), n_(0.4), 0.9)
        for i in range(3):
            add_at(y, _horn_note(r, 138, 0.36, 1.3, 0.04, 0.2, 1000), n_(0.2 + i * 0.52), 0.6)
        return punch(reverb2(y, 1.6, 0.25, seed=v), par=0.35, drive=1.2)
    raise KeyError(k)


RECIPES = {'horn': rec_horn, 'gong': rec_gong, 'drum': rec_drum, 'bell': rec_bell, 'ui': rec_ui, 'musou': rec_musou, 'event': rec_event}
