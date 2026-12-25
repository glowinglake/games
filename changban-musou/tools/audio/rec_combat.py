"""Recipes for weapons, hits, guard, armor, body, ranged, siege, ground and structure sounds.
Every recipe is rec_x(P, v, r) -> float array (mono or stereo, any level; the builder levels it).  P = the key's params,
v = variant number, r = numpy Generator seeded from key and variant."""
import numpy as np
from sfxlib import *
from sfxparts import *

# ------------------------------------------------------------------ weapon swings
# class -> per kind (dur, f_start, f_end, q, peak_at, low push, extra)
SW = {
    'lblade': {'light': (.20, 7200, 3000, 1.8), 'heavy': (.42, 5200, 1700, 1.3), 'spin': (.55, 5200, 2600, 1.4), 'thrust': (.18, 3600, 6200, 1.7)},
    'hblade': {'light': (.28, 3900, 1400, 1.1), 'heavy': (.62, 3200, 780, 0.95), 'spin': (.72, 3300, 1500, 1.0), 'thrust': (.26, 2300, 3800, 1.1)},
    'polearm': {'light': (.30, 3400, 1500, 1.3), 'heavy': (.55, 3000, 900, 1.1), 'spin': (.70, 3400, 1600, 1.2), 'thrust': (.26, 2600, 4300, 1.5)},
    'blunt': {'light': (.27, 2100, 800, 0.9), 'heavy': (.62, 1800, 420, 0.8), 'spin': (.72, 1900, 700, 0.85), 'thrust': (.25, 1500, 2300, 0.9)},
    'staff': {'light': (.24, 3000, 1500, 3.6), 'heavy': (.46, 2600, 1000, 3.2), 'spin': (.60, 3000, 1300, 3.6), 'thrust': (.20, 2500, 4500, 3.8)},
    'fan': {'light': (.26, 7500, 4200, 0.7), 'heavy': (.46, 6800, 3200, 0.65), 'spin': (.62, 7000, 3800, 0.7), 'thrust': (.2, 5500, 8000, 0.7)},
    'whip': {'light': (.24, 4200, 8200, 1.6), 'heavy': (.40, 3200, 8800, 1.4), 'spin': (.60, 3800, 6400, 1.4), 'thrust': (.20, 4600, 9000, 1.7)},
    'claw': {'light': (.19, 6800, 3400, 2.6), 'heavy': (.34, 5400, 2300, 2.2), 'spin': (.46, 6200, 3000, 2.4), 'thrust': (.17, 4400, 7000, 2.6)},
    'fist': {'light': (.15, 2900, 1200, 1.0), 'heavy': (.28, 2400, 800, 0.9), 'spin': (.40, 2800, 1100, 0.95), 'thrust': (.14, 2000, 3200, 1.0)},
}


def rec_swing(P, v, r):
    c, kind = P['cls'], P['kind']
    dur, f0, f1, q = SW[c][kind]
    k = r.uniform(0.9, 1.1)
    dur *= r.uniform(0.92, 1.08)
    heavy = kind in ('heavy', 'spin')
    peak_at = {'light': 0.36, 'heavy': 0.5, 'spin': 0.5, 'thrust': 0.42}[kind]
    n = n_(dur + 0.08)
    main = whoosh(r, dur, f0 * k, f1 * k, q, peak_at, 2.0 if not heavy else 1.5, low=0.0, lowcut=350.0 if c != 'blunt' else 120.0, n=n)
    if kind == 'spin':      # two passes of the weapon: a second hump at the Doppler turning point
        sec = whoosh(r, dur * 0.55, f1 * 1.4 * k, f0 * 0.9 * k, q, 0.5, 2.0, n=n)
        main = main + 0.7 * delay(sec, dur * 0.42)[:n]
    y = main
    if c in ('lblade', 'claw', 'whip'):
        # thin metallic shimmer riding the air: narrow ring at the moment the edge passes
        rf = r.uniform(3300, 4700) * (1.25 if c == 'claw' else 1.0)
        sh = mix(ping(rf, 0.05 if heavy else 0.025, 1.0, 0, dur=0.3), 0.5 * ping(rf * 1.52, 0.03))
        y = y + 0.10 * pk(pad(delay(sh, dur * peak_at * 0.8), n))
    if c == 'hblade':
        y = y + 0.5 * pk(pad(delay(thump(n_(0.3), 150, 80, 0.07, 0.09), dur * peak_at * 0.6), n)) * (1.0 if heavy else 0.4)
    if c in ('polearm', 'staff'):
        hum = sinef(fdecay(190 * k, 150 * k, n, 0.3)) * bell_env(n, dur, peak_at, 1.5)
        y = y + 0.12 * hum
    if c == 'polearm' and kind == 'thrust':
        wh = vfilter(white(r, n), fsweep(2200, 3400, n), 9.0, 'bp') * bell_env(n, dur, 0.5, 1.5)
        y = y + 0.35 * pk(wh)
    if c == 'blunt':
        y = y + (0.9 if heavy else 0.5) * pk(boom(n, 130 * k, 70 * k, 0.12, 0.16) * bell_env(n, dur * 1.1, peak_at + 0.1, 1.2))
    if c == 'fist':
        y = y + 0.7 * pk(thump(n, 190, 90, 0.03, 0.05)) * np.exp(-tt(n) / 0.06) * 0.6
    if c == 'fan':
        flut = 1 - 0.45 * (0.5 + 0.5 * np.sin(TAU * r.uniform(24, 38) * tt(n) + r.uniform(0, 6)))
        y = y * flut
    if c == 'whip':
        # the crack: a tiny sonic boom at the end of the swing
        tc = dur * (0.62 if kind != 'thrust' else 0.5)
        crack = mix(pk(burst(r, 0.02, 1800, 14000, 0.0016)), 0.5 * pk(ping(2600 * k, 0.012, 1.0, 0, dur=0.08)))
        if v % 2 == 1:        # odd variants are a chain: links rattle along the swing, a softer snap at the end
            y = y * 0.6 + 0.9 * pad(delay(crack, tc), n) + 0.7 * pk(pad(rattle(r, dur * 0.9, 90, 0.5, 1.0, 1500, 6000), n)) * bell_env(n, dur * 0.95, 0.5, 0.8)
        else:
            y = y * 0.7 + 1.4 * pad(delay(crack, tc), n)
    if heavy:
        y = y + 0.28 * pk(lp(white(r, n), 520, 2) * bell_env(n, dur * 1.05, peak_at + 0.04, 1.4))
    y = reverb(y, 0.22, 0.10, seed=v + 2, tail=0.1)
    return y


def rec_bow(P, v, r):
    part = P['part']
    if part == 'draw':
        dur = r.uniform(0.7, 0.9)
        n = n_(dur)
        cr = creak(r, dur, 30, 80, 400, 1100, 0.45, 6.0, level_env=pw(n, [(0, 0.1), (dur * 0.7, 1), (dur, 0.6)]))
        tone = sinef(fsweep(210, 330, n, 0.5) * (1 + 0.004 * np.sin(TAU * 7 * tt(n)))) * pw(n, [(0, 0), (dur * 0.9, 0.8), (dur, 0.5)], 'lin') * 0.18
        string = vfilter(white(r, n), fsweep(1400, 3200, n, 0.5), 7.0, 'bp') * pw(n, [(0, 0), (dur, 0.35)]) * 0.15
        y = pk(cr) + tone + string
        return reverb(y, 0.25, 0.08, seed=v)
    big = part in ('heavy', 'volley')
    nev = 1 if part != 'volley' else r.integers(9, 15)
    n = n_(1.1 if part != 'volley' else 1.4)
    y = np.zeros(n)
    for i in range(nev):
        rr = r if i == 0 else R(r.integers(1 << 30))
        f0 = rr.uniform(150, 200) * (0.8 if big else 1.0)
        tw = modal(n_(0.6), f0 * np.array([1, 2, 3, 4.05, 5.1]), np.array([.14, .09, .06, .04, .03]) * (1.4 if big else 1.0), np.array([1, .7, .5, .35, .25]), rr)
        snap = mix(pk(burst(rr, 0.01, 1500, 9000, 0.0015)), 0.3 * pk(burst(rr, 0.1, 2500, 8000, 0.03)))
        limb = pk(thump(n_(0.2), 120, 70, 0.02, 0.035)) * (1.2 if big else 0.8)
        air = whoosh(rr, 0.16, 5200, 2500, 1.2, 0.3, 2.0) * 0.4
        s = mix(0.5 * pk(tw), 1.0 * snap, 0.7 * limb, air * 0.8)
        t0 = 0.0 if part != 'volley' else rr.uniform(0, 0.16) if i else 0.0
        add_at(y, s, n_(t0), (1.0 if i == 0 else rr.uniform(0.4, 0.8)) / (1 + 0.1 * nev))
    return reverb(y, 0.35 if big else 0.22, 0.12, seed=v + 4)


def rec_throw(P, v, r):
    heavy = P['heavy']
    dur = 0.34 if heavy else 0.2
    n = n_(dur + 0.05)
    x = whoosh(r, dur, 2600 if heavy else 5200, 900 if heavy else 2400, 1.0 if heavy else 1.5, 0.4, 1.8, low=0.35 if heavy else 0.0, n=n)
    rel = pk(burst(r, 0.03, 600 if heavy else 1500, 3500 if heavy else 7000, 0.006))
    y = x * 0.9 + 0.5 * pad(rel, n)
    if heavy:
        y += 0.6 * pk(thump(n, 140, 70, 0.04, 0.07))
    return reverb(y, 0.25, 0.1, seed=v + 1, tail=0.1)


def rec_sheath(P, v, r):
    draw = P['draw']
    dur = r.uniform(0.32, 0.42) if draw else r.uniform(0.28, 0.36)
    n = n_(dur + 0.45)
    scr = vfilter(white(r, n_(dur)), fsweep(2200, 6800, n_(dur), 1.0) if draw else fsweep(6000, 2400, n_(dur), 1.0), 11.0, 'bp')
    fric = 0.55 + 0.45 * np.abs(smooth_noise(r, n_(dur), 26.0))
    scr = pk(scr * fric * pw(n_(dur), [(0, 0.1), (dur * 0.8, 1), (dur, 0.7)]))
    y = np.zeros(n)
    add_at(y, scr, 0, 0.7)
    if draw:
        rf = r.uniform(3100, 4300)
        add_at(y, mix(ping(rf, 0.22, 1.0, 0, dur=0.8), 0.5 * ping(rf * 2.76, 0.1), 0.3 * ping(rf * 5.4, 0.05)), n_(dur * 0.96), 0.22)
        add_at(y, pk(burst(r, 0.01, 2000, 9000, 0.002)), n_(dur * 0.96), 0.35)
    else:
        add_at(y, pk(thump(n_(0.2), 260, 120, 0.02, 0.04)), n_(dur), 0.6)
        add_at(y, clink(r, r.uniform(1800, 2800), 0.05, 0.8) * 0.5, n_(dur), 1.0)
    return reverb(y, 0.2, 0.08, seed=v)


def rec_whoosh(P, v, r):
    heavy = P['heavy']
    if heavy:
        dur = r.uniform(0.85, 1.1)
        y = whoosh(r, dur, 1700, 260, 0.8, 0.45, 1.5, low=0.7, lowcut=70)
        y += 0.5 * pk(boom(n_(dur), 80, 52, 0.4, 0.5) * bell_env(n_(dur), dur, 0.5, 1.2))
    else:
        dur = r.uniform(0.22, 0.32)
        y = whoosh(r, dur, 4800, 1900, 1.3, 0.4, 1.8, low=0.1, lowcut=300)
    return reverb(y, 0.3, 0.1, seed=v + 3)


# ------------------------------------------------------------------ hits
def _hit_layers(r, mat, W, htype, k, n):
    """Returns dict of named layers for one impact (W: 0 light, 1 mid, 2 heavy)."""
    L = {}
    f0 = [170, 195, 235][W] * k
    f1 = [100, 76, 52][W] * k
    L['body'] = thump(n, f0, f1, [0.02, 0.028, 0.04][W], [0.03, 0.045, 0.07][W], [1.5, 1.7, 1.9][W])
    L['sub'] = np.sin(TAU * (46 + 8 * r.random()) * tt(n)) * env_ad(n, 0.004, [0.04, 0.06, 0.11][W]) * (0.0, 0.6, 1.0)[W]
    click_f = {'flesh': (1500, 5000), 'leather': (1200, 4000), 'armor': (2500, 9000), 'shield': (1800, 6000), 'wood': (2000, 7000),
               'stone': (2500, 8000), 'metal': (3000, 11000)}[mat]
    L['click'] = burst(r, 0.012, click_f[0], click_f[1], 0.0012 + 0.0004 * W)
    slapf = {'flesh': (400, 2200), 'leather': (350, 1800), 'armor': (600, 2600), 'shield': (300, 1500), 'wood': (500, 2600), 'stone': (700, 3200), 'metal': (800, 3000)}[mat]
    L['slap'] = burst(r, 0.07, slapf[0], slapf[1], [0.010, 0.016, 0.026][W])
    wt = (1.0, 1.35, 1.8)[W]
    if mat in ('flesh', 'leather'):
        sq = bp(white(r, n_(0.2)), 160, 720, 2) * np.exp(-tt(n_(0.2)) / (0.05 * wt))
        L['mat'] = pad(sq, n)
        if mat == 'flesh':
            if htype == 'slash':
                sw = vfilter(white(r, n_(0.09)), fsweep(9500, 2800, n_(0.09), 2.0), 1.6, 'bp') * edec(n_(0.09), 0.025)
                L['edge'] = pad(sw, n) + 0.25 * pad(ping(r.uniform(4200, 6200), 0.012, 1.0), n)
            elif htype == 'pierce':
                L['edge'] = pad(mix(ping(r.uniform(280, 380), 0.04, 1.0, 0, dur=0.2) * 0.8, burst(r, 0.01, 2500, 6500, 0.0015)), n)
            elif htype == 'blunt':
                L['edge'] = pad(mix(ping(r.uniform(1800, 2700), 0.007, 1.0), 0.6 * ping(r.uniform(3000, 4100), 0.005), 0.7 * burst(r, 0.02, 200, 900, 0.01)), n)
            else:
                L['edge'] = pad(ping(r.uniform(2200, 3300), 0.006, 1.0) * (0.0 if W == 0 else 0.5), n)
        else:
            L['edge'] = pad(cloth(r, 0.2, 800, 3200, 0.2) * 0.6, n)
    elif mat == 'armor':
        f = r.uniform(520, 1000)
        L['mat'] = pad(metal_modes(r, f, 'plate', 0.45 + 0.3 * W), n)
        L['edge'] = pad(rattle(r, 0.5, 70, 0.14, 1.0), n)
    elif mat == 'shield':
        f = r.uniform(190, 280)
        L['mat'] = pad(modal(n_(0.4), f * np.array([1, 2.3, 3.7, 5.6]), np.array([.11, .07, .045, .03]) * wt, np.array([1, .6, .4, .25]), r), n)
        L['edge'] = pad(mix(ping(r.uniform(1500, 2000), 0.09, 1.0) * 0.4, rattle(r, 0.3, 30, 0.1, 0.5)), n)
    elif mat == 'wood':
        f = r.uniform(240, 360)
        L['mat'] = pad(modal(n_(0.35), f * np.array([1, 2.4, 4.0, 6.7]), np.array([.08, .05, .035, .02]) * wt, np.array([1, .7, .5, .3]), r), n)
        crk = np.zeros(n_(0.12))
        for _ in range(3):
            add_at(crk, burst(r, 0.02, 900, 6000, 0.003), n_(r.uniform(0, 0.03)), r.uniform(0.5, 1))
        L['edge'] = pad(crk, n)
    elif mat == 'stone':
        L['mat'] = pad(mix(burst(r, 0.12, 0, 5200, 0.03), 0.7 * ping(r.uniform(2600, 4200), 0.012, 1.0)), n)
        L['edge'] = pad(debris(r, 0.4, 150, 0.1, 1200, 8000, 0.7, 0.3), n)
    else:   # metal
        f = r.uniform(750, 1500)
        L['mat'] = pad(metal_modes(r, f, 'bronze', 0.3 + 0.22 * W), n)
        L['edge'] = pad(0.3 * metal_modes(r, f * 1.9, 'bar', 0.2 + 0.12 * W), n)
    return {k_: pad(v_, n) for k_, v_ in L.items()}


def rec_hit(P, v, r):
    mat, w = P['material'], P['weight']
    W = {'light': 0, 'mid': 1, 'heavy': 2}[w]
    ht = P.get('htype')
    crit, subk = P.get('crit', False), P.get('sub', False)
    k = r.uniform(0.9, 1.1)
    n = n_(0.8 + 0.35 * W + (1.2 if subk else 0.0))
    L = _hit_layers(r, mat, W, ht, k, n)
    # per-material layer weights (body, sub, click, slap, material, edge)
    wt = {
        'flesh': (1.00, .30, .30, .90, .75, .35), 'leather': (.85, .25, .22, .90, .50, .35), 'armor': (.80, .25, .75, .40, .75, .40),
        'shield': (.95, .30, .50, .50, .85, .30), 'wood': (.70, .20, .55, .55, .85, .55), 'stone': (.95, .30, .80, .55, .75, .40),
        'metal': (.40, .10, .90, .30, 1.0, .45)}[mat]
    y = (wt[0] * pk(L['body']) + wt[1] * pk(L['sub']) * (W > 0) + wt[2] * pk(L['click']) + wt[3] * pk(L['slap'])
         + wt[4] * pk(L['mat']) + wt[5] * pk(L['edge']) * 0.8)
    if ht == 'blunt' or mat in ('stone',):
        y = y + 0.25 * pk(L['body'])
    if W >= 1:    # debris tail: small pieces, dust and metal bits that fall after the blow
        y = y + [0, 0.10, 0.18][W] * pk(pad(debris(r, 0.5, 60 + 40 * W, 0.12 + 0.05 * W, 900, 7000, 1.0, 0.25 if mat in ('armor', 'metal') else 0.0), n))
    if crit:
        ringf = r.uniform(1500, 2100)
        ring = modal(n_(1.2), ringf * np.array([1, 1.5, 2.0, 3.01, 4.2]), np.array([.55, .4, .3, .2, .12]), np.array([1, .6, .6, .4, .3]), r)
        y = y + 0.35 * pk(pad(ring, n)) + 0.6 * pk(pad(boom(n_(0.8), 95, 38, 0.10, 0.25), n))
        sweep = sinef(fsweep(900, 3800, n_(0.25), 1.2)) * edec(n_(0.25), 0.09)
        y = y + 0.18 * pk(pad(sweep, n))
    if subk:
        drop = boom(n_(1.6), 95, 26, 0.35, 0.55, 1.4)
        y = y + 0.95 * pk(pad(drop, n)) + 0.4 * pk(pad(burst(r, 0.5, 80, 800, 0.15), n))
    y = eq(y, lo_shelf=(110, 3.0 + 1.5 * W))
    rt = (0.22, 0.30, 0.42)[W] + (0.9 if subk else 0) + (0.25 if crit else 0)
    y = reverb(y, rt, (0.10, 0.14, 0.20)[W] + (0.1 if subk else 0), seed=v + 3)
    return punch(y, par=0.5, drive=1.3)


def rec_clash(P, v, r):
    w = P['weight']
    if w == 'scrape':
        dur = r.uniform(0.35, 0.5)
        n = n_(dur + 0.5)
        sc = vfilter(white(r, n_(dur)), fsweep(r.uniform(2500, 3500), r.uniform(6500, 9000), n_(dur), 0.8), 14.0, 'bp')
        sc = sc * (0.5 + 0.5 * np.abs(smooth_noise(r, n_(dur), 38.0))) * pw(n_(dur), [(0, 0.3), (dur * 0.5, 1), (dur, 0.3)])
        y = np.zeros(n)
        add_at(y, pk(sc), 0, 0.8)
        add_at(y, metal_modes(r, r.uniform(1500, 2500), 'bar', 0.5), 0, 0.35)
        add_at(y, pk(crackle(r, dur, 90, 3000, 9000, 1.0, tau=0.0008)), 0, 0.5)
        return reverb(y, 0.35, 0.12, seed=v + 5)
    W = {'light': 0, 'mid': 1, 'heavy': 2}[w]
    n = n_(1.8 + 1.4 * W)
    f1 = r.uniform(*[(1700, 3000), (1100, 2000), (650, 1250)][W])
    f2 = f1 * r.uniform(1.07, 1.22)
    a = metal_modes(r, f1, 'bar', 0.45 + 0.5 * W, n)
    b = metal_modes(r, f2, 'bar', 0.4 + 0.45 * W, n)
    tick = mix(pk(burst(r, 0.01, 3000, 12000, 0.0012)), 0.6 * pk(burst(r, 0.04, 800, 4000, 0.008)))
    body = thump(n, 330 - 80 * W, 130 - 30 * W, 0.02, 0.03 + 0.03 * W, 1.6)
    y = 0.8 * pk(a) + 0.6 * pk(b) + 1.0 * pad(tick, n) + (0.35 + 0.3 * W) * pk(body)
    if W == 2:
        y = y + 0.8 * pk(pad(boom(n_(0.7), 120, 52, 0.06, 0.2), n)) + 0.4 * pk(pad(metal_modes(r, f1 * 0.5, 'bronze', 1.4, n_(2.5)), n))
    y = y + 0.15 * pk(pad(rattle(r, 0.35, 60, 0.1, 1.0), n))
    y = reverb(y, 0.5 + 0.5 * W, 0.18, seed=v + 7)
    return punch(y)


# ------------------------------------------------------------------ guard, armor
def rec_guard(P, v, r):
    part = P['part']
    if part == 'up':
        n = n_(0.35)
        y = 0.8 * pad(cloth(r, 0.25, 900, 4200, 0.5), n) + 0.5 * pad(rattle(r, 0.2, 40, 0.1), n) + 0.35 * pad(pk(vfilter(white(r, n_(0.12)), fsweep(2500, 5200, n_(0.12)), 9.0, 'bp') * edec(n_(0.12), 0.05)), n)
        add_at(y, pk(thump(n_(0.1), 200, 110, 0.02, 0.03)), n_(0.22), 0.5)
        return reverb(y, 0.22, 0.08, seed=v)
    if part == 'block':
        W = 1 if P['weight'] == 'light' else 2
        sub = dict(P)
        sub.update(material='shield' if r.random() < 0.5 else 'armor', weight='mid' if W == 1 else 'heavy', htype=None, crit=False, sub=False)
        base = rec_hit(sub, v, r)
        ringf = r.uniform(1100, 1900) if W == 1 else r.uniform(700, 1250)
        ring = metal_modes(r, ringf, 'bar', 0.6 if W == 1 else 1.0, len(base))
        y = pk(base, 1.0) + (0.55 if W == 1 else 0.75) * pk(ring) + 0.3 * pk(pad(burst(r, 0.2, 2000, 9000, 0.03), len(base)))
        if W == 2:
            y = y + 0.8 * pk(pad(boom(n_(0.6), 90, 40, 0.08, 0.2), len(base)))
        return y
    if part == 'perfect':
        n = n_(1.5)
        f = r.choice([1760.0, 1975.5, 2093.0, 2349.3]) * r.uniform(0.99, 1.01)
        ring = modal(n, f * np.array([1, 1.5, 2.0, 2.99, 4.02]), np.array([.7, .55, .45, .3, .2]), np.array([1, .7, .5, .35, .25]), r)
        ping_up = sinef(fsweep(900, 3400, n_(0.2), 0.9)) * edec(n_(0.2), 0.08)
        shim = bp(white(r, n), 6000, 12000, 1) * env_ad(n, 0.01, 0.25)
        tick = pk(burst(r, 0.01, 3000, 12000, 0.0012))
        thp = thump(n, 170, 85, 0.02, 0.06)
        y = 0.7 * pk(ring) + 0.4 * pk(pad(ping_up, n)) + 0.3 * pk(shim) + 0.9 * pad(tick, n) + 0.8 * pk(thp)
        return punch(reverb(y, 0.7, 0.22, seed=v + 2))
    if part == 'break':
        n = n_(1.9)
        crack = pk(burst(r, 0.03, 2500, 14000, 0.004))
        shards = glass_shards(r, 1.4, 18, 2200, 10000, 1.0, 0.06, 0.0, 0.14)
        sub = dict(P)
        sub.update(material='armor', weight='heavy', htype=None, crit=False, sub=False)
        body = rec_hit(sub, v, r)
        y = 1.0 * pad(crack, n) + 0.8 * pk(pad(shards, n)) + 1.1 * pk(pad(body, n)) + 0.8 * pk(pad(boom(n_(1.0), 90, 32, 0.12, 0.35), n))
        return punch(reverb(y, 0.9, 0.25, seed=v + 5))
    if part == 'stagger':
        n = n_(0.55)
        y = 0.8 * pad(pk(vfilter(white(r, n_(0.3)), fsweep(5200, 2200, n_(0.3)), 8.0, 'bp') * bell_env(n_(0.3), 0.3, 0.4, 1.4)), n)
        add_at(y, pk(thump(n_(0.25), 150, 70, 0.04, 0.07)), 0, 0.9)
        add_at(y, rattle(r, 0.4, 50, 0.12, 1.0), n_(0.03), 0.5)
        return reverb(y, 0.3, 0.1, seed=v)
    if part == 'bash':
        sub = dict(P)
        sub.update(material='shield', weight='heavy', htype=None, crit=False, sub=False)
        y = rec_hit(sub, v, r)
        return y + 0.4 * pk(pad(rattle(r, 0.3, 60, 0.1), len(y)))
    if part == 'wall':
        n = n_(1.0)
        y = np.zeros(n)
        for i in range(r.integers(8, 13)):
            sub = dict(P)
            sub.update(material='shield', weight='light', htype=None, crit=False, sub=False)
            rr = R(r.integers(1 << 30))
            s = rec_hit(sub, v, rr)
            add_at(y, pk(s) * 0.7, n_(rr.uniform(0, 0.35)), rr.uniform(0.4, 1.0))
        add_at(y, rattle(r, 0.6, 80, 0.2, 1.0), 0, 0.4)
        return reverb(y, 0.5, 0.15, seed=v)
    if part == 'absorb':
        n = n_(0.7)
        body = pk(thump(n, 160, 60, 0.03, 0.11, 2.0))
        grind = pad(pk(vfilter(white(r, n_(0.35)), fsweep(900, 650, n_(0.35)), 6.0, 'bp') * (0.5 + 0.5 * np.abs(smooth_noise(r, n_(0.35), 28)))) * pw(n_(0.35), [(0, 1), (0.35, 0)]), n)
        y = 1.0 * body + 0.6 * grind + 0.5 * pk(pad(metal_modes(r, r.uniform(600, 900), 'plate', 0.5), n)) + 0.4 * pad(pk(burst(r, 0.01, 2000, 8000, 0.0015)), n)
        return punch(reverb(y, 0.3, 0.1, seed=v))
    raise KeyError(part)


def rec_armor(P, v, r):
    kind = P['kind']
    if kind == 'rattle':
        return rattle(r, r.uniform(0.4, 0.6), r.uniform(40, 70), 0.14, 1.0)
    if kind == 'step':
        n = n_(0.25)
        y = np.zeros(n)
        add_at(y, clink(r, r.uniform(1800, 4200), 0.02, 1.0), 0, 1.0)
        add_at(y, clink(r, r.uniform(2400, 5200), 0.015, 1.0), n_(r.uniform(0.02, 0.06)), 0.6)
        add_at(y, pk(thump(n_(0.1), 180, 100, 0.02, 0.025)), 0, 0.5)
        return y
    if kind == 'equip':
        n = n_(1.3)
        y = np.zeros(n)
        add_at(y, pad(pk(vfilter(white(r, n_(0.4)), fsweep(2000, 6000, n_(0.4)), 9.0, 'bp') * (0.6 + 0.4 * np.abs(smooth_noise(r, n_(0.4), 30)))), n_(0.4)), 0, 0.5)
        for t0 in (0.25, 0.5, 0.62):
            add_at(y, clink(r, r.uniform(1600, 3200), 0.03), n_(t0 + r.uniform(0, 0.03)), 0.9)
        add_at(y, rattle(r, 0.6, 60, 0.2, 1.0), n_(0.55), 0.7)
        add_at(y, pk(thump(n_(0.3), 140, 70, 0.04, 0.08)), n_(0.52), 0.7)
        add_at(y, cloth(r, 0.3, 600, 3000, 0.4), n_(0.1), 0.5)
        return reverb(y, 0.4, 0.12, seed=v)
    raise KeyError(kind)


# ------------------------------------------------------------------ launch and body
def rec_launch(P, v, r):
    heavy = P['heavy']
    dur = 0.55 if heavy else 0.4
    n = n_(dur + 0.7)
    air = whoosh(r, dur, 500, 3600 if not heavy else 2800, 0.9, 0.62, 1.4, low=0.3, n=n)
    th = pk(thump(n, 190, 70 if not heavy else 52, 0.03, 0.09 if not heavy else 0.2, 2.0))
    y = 0.9 * air + 1.0 * th + 0.5 * pk(pad(burst(r, 0.05, 600, 3000, 0.012), n))
    y = y + 0.35 * pk(pad(cloth(r, 0.3, 700, 3600, 0.4), n))
    if heavy:
        y = y + 0.9 * pk(pad(boom(n_(0.9), 100, 36, 0.12, 0.3), n))
    return punch(reverb(y, 0.4 if not heavy else 0.7, 0.14, seed=v + 3))


def rec_bodyfall(P, v, r):
    kind = P['kind']
    if kind == 'roll':
        dur = r.uniform(0.7, 0.9)
        n = n_(dur)
        x = vfilter(white(r, n), 700 + 400 * smooth_noise(r, n, 6.0), 1.2, 'bp')
        bump = 0.4 + 0.6 * np.abs(np.sin(TAU * r.uniform(3.5, 6) * tt(n) * (1 - 0.3 * tt(n) / dur)))
        y = pk(x * bump * bell_env(n, dur, 0.4, 1.0)) + 0.6 * pk(rattle(r, dur, 20, 0.5, 0.8))
        return reverb(y, 0.25, 0.08, seed=v)
    n = n_(1.4 if kind != 'light' else 0.9)
    y = np.zeros(n)
    W = {'light': 0.7, 'heavy': 1.2, 'armor': 1.0, 'wall': 1.3}[kind]
    th = pk(thump(n, 150 * (1.2 - W * 0.2), 65 / W ** 0.5, 0.03, 0.08 * W, 1.8))
    y += th * 1.0
    y += 0.6 * pk(pad(burst(r, 0.12, 100, 1200, 0.03 * W), n))
    y += 0.35 * pk(pad(cloth(r, 0.35, 400, 2500, 0.3), n))
    if kind in ('heavy', 'armor', 'wall'):
        add_at(y, pk(thump(n_(0.2), 130, 60, 0.03, 0.06)), n_(r.uniform(0.12, 0.2)), 0.45)
        y += 0.5 * pk(pad(boom(n_(0.7), 90, 36, 0.08, 0.2), n)) * (1.0 if kind != 'armor' else 0.6)
    if kind == 'armor':
        y += 0.9 * pk(pad(rattle(r, 0.8, 90, 0.28, 1.0), n))
        y += 0.5 * pk(pad(metal_modes(r, r.uniform(600, 1000), 'plate', 0.8), n))
    if kind == 'wall':
        y += 0.9 * pk(pad(modal(n_(0.4), r.uniform(240, 340) * np.array([1, 2.4, 4.0]), np.array([.08, .05, .03]), np.array([1, .6, .4]), r), n))
        y += 0.7 * pk(pad(debris(r, 0.8, 90, 0.25, 900, 7000, 1.0, 0.3), n))
    return punch(reverb(y, 0.4, 0.14, seed=v + 1))


# ------------------------------------------------------------------ arrows and siege
def _shaft(r, n, lvl=1.0):
    f = r.uniform(380, 520)
    vib = 1 + 0.02 * np.sin(TAU * 18 * tt(n))
    s = sinef(f * vib) * edec(n, 0.13) + 0.5 * sinef(f * 2.7 * vib) * edec(n, 0.07)
    return lvl * s


def rec_arrow(P, v, r):
    part = P['part']
    if part in ('fly', 'fire'):
        dur = r.uniform(0.28, 0.4)
        n = n_(dur + 0.05)
        x = vfilter(white(r, n), fsweep(3200, 1500, n, 1.6), 5.5, 'bp') * bell_env(n, dur, 0.45, 2.0)
        x = pk(x) * (1 + 0.25 * np.sin(TAU * r.uniform(110, 160) * tt(n)))
        y = 0.8 * pk(x) + 0.35 * pk(whoosh(r, dur, 1100, 480, 1.0, 0.5, 1.6, n=n))
        if part == 'fire':
            fl = lp(white(r, n), 1800, 2) * (0.5 + 0.5 * smooth_noise(r, n, 40.0)) * bell_env(n, dur * 1.2, 0.5, 1.0)
            y = y + 0.55 * pk(fl) + 0.5 * pk(crackle(r, dur, 140, 700, 6000, 1.0, n))
        return y
    if part == 'volley':
        n = n_(1.7)
        y = np.zeros(n)
        for i in range(r.integers(18, 28)):
            rr = R(r.integers(1 << 30))
            d = rr.uniform(0.3, 0.55)
            s = vfilter(white(rr, n_(d)), fsweep(rr.uniform(2400, 3800), rr.uniform(900, 1500), n_(d)), 5.0, 'bp') * bell_env(n_(d), d, 0.5, 2.0)
            add_at(y, pk(s), n_(rr.uniform(0, 1.0)), rr.uniform(0.3, 1.0))
        bed = bp(white(r, n), 300, 1400, 2) * bell_env(n, 1.7, 0.5, 1.5)
        return pk(y) * 0.8 + 0.25 * pk(bed)
    n = n_(0.7)
    base = {'flesh': dict(f0=165, f1=82, tau=0.045, lo=400, hi=2200), 'armor': dict(f0=200, f1=95, tau=0.04, lo=800, hi=3400),
            'shield': dict(f0=170, f1=100, tau=0.05, lo=500, hi=2400), 'wood': dict(f0=240, f1=140, tau=0.03, lo=900, hi=4500),
            'ground': dict(f0=120, f1=68, tau=0.05, lo=200, hi=1400)}[part]
    th = pk(thump(n, base['f0'], base['f1'], 0.02, base['tau'], 1.8))
    sl = pk(burst(r, 0.05, base['lo'], base['hi'], 0.012))
    y = 1.0 * th + 0.7 * pad(sl, n)
    if part != 'ground':
        y += (0.35 if part == 'flesh' else 0.55) * pad(pk(_shaft(r, n_(0.5))), n) * (0.8 if part in ('shield', 'wood') else 0.6)
    if part == 'armor':
        y += 0.6 * pk(pad(clink(r, r.uniform(2800, 4500), 0.02), n)) + 0.4 * pk(pad(metal_modes(r, r.uniform(900, 1500), 'plate', 0.3), n))
    if part == 'wood':
        y += 0.8 * pk(pad(modal(n_(0.2), np.array([720.0, 1560.0, 2500.0]), np.array([.03, .02, .012]), np.array([1, .6, .3]), r), n))
    if part == 'ground':
        y += 0.5 * pk(pad(debris(r, 0.2, 100, 0.05, 600, 4000, 1.0), n))
    return punch(reverb(y, 0.25, 0.08, seed=v + 2))


def rec_siege(P, v, r):
    part = P['part']
    if part == 'ballista':
        n = n_(1.5)
        f0 = r.uniform(80, 105)
        tw = modal(n, f0 * np.array([1, 2.02, 3.05, 4.1, 5.2]), np.array([.35, .25, .17, .11, .08]), np.array([1, .8, .6, .4, .3]), r)
        thk = pk(thump(n, 200, 70, 0.02, 0.07, 2.0))
        crk = pk(burst(r, 0.03, 600, 5000, 0.006))
        air = whoosh(r, 0.5, 3200, 700, 1.0, 0.25, 1.8, n=n)
        y = 0.9 * pk(tw) + 1.0 * thk + 0.8 * pad(crk, n) + 0.5 * air + 0.5 * pk(pad(creak(r, 0.25, 35, 60, 200, 520), n))
        return punch(reverb(y, 0.7, 0.2, seed=v + 1))
    if part == 'catapult':
        n = n_(2.0)
        cr = pk(creak(r, 0.45, 25, 40, 160, 380, 0.5, 5.0, level_env=pw(n_(0.45), [(0, 0.2), (0.4, 1), (0.45, 0.0)])))
        snap = pk(burst(r, 0.04, 400, 5000, 0.008))
        wh = pk(thump(n, 100, 46, 0.05, 0.22, 1.8))
        arm = pk(modal(n_(0.8), np.array([95.0, 190.0, 330.0, 540.0]) * r.uniform(0.95, 1.05), np.array([.3, .2, .12, .08]), np.array([1, .8, .6, .4]), r))
        air = whoosh(r, 0.9, 2000, 350, 0.9, 0.3, 1.5, low=0.4, n=n_(1.0))
        y = np.zeros(n)
        add_at(y, cr, 0, 0.45)
        add_at(y, snap, n_(0.42), 1.0)
        add_at(y, wh, n_(0.42), 1.1)
        add_at(y, arm, n_(0.42), 0.7)
        add_at(y, air, n_(0.45), 0.5)
        return punch(reverb(y, 0.9, 0.22, seed=v + 3))
    if part == 'impact':
        n = n_(3.2)
        b = boom(n, 95, 28, 0.15, 0.55, 1.5)
        th = thump(n, 170, 52, 0.04, 0.2, 2.0)
        crater = bp(white(r, n_(1.2)), 60, 600, 2) * env_ad(n_(1.2), 0.01, 0.35)
        deb = debris(r, 2.2, 220, 0.6, 400, 7000, 1.0, 0.45)
        crk = burst(r, 0.1, 500, 6000, 0.02)
        y = 1.0 * pk(b) + 1.0 * pk(th) + 0.7 * pk(pad(crater, n)) + 0.55 * pk(pad(deb, n)) + 0.6 * pk(pad(crk, n))
        return punch(reverb(y, 1.4, 0.3, seed=v + 5))
    if part == 'rock':
        n = n_(1.5)
        th = thump(n, 150, 55, 0.04, 0.14, 2.0)
        deb = debris(r, 1.0, 150, 0.3, 500, 7500, 1.0, 0.4)
        y = pk(th) + 0.6 * pk(pad(burst(r, 0.08, 400, 5000, 0.015), n)) + 0.6 * pk(pad(deb, n))
        return punch(reverb(y, 0.6, 0.18, seed=v + 4))
    raise KeyError(part)


# ------------------------------------------------------------------ stomps, slams, structures
def rec_stomp(P, v, r):
    size = P['size']
    S = [0.55, 0.8, 1.15, 1.6][size]
    n = n_(1.0 + 0.7 * size)
    k = r.uniform(0.92, 1.08)
    body = thump(n, 170 * k, 62 * k / S ** 0.4, 0.035, 0.055 * S + 0.03, 1.7)
    sub = boom(n, 74 * k, 33 * k, 0.05 * S, 0.12 * S + 0.05, 1.3)
    crack = pk(burst(r, 0.04, 700, 6000, 0.005 + 0.003 * size))
    rumble = pad(bp(brown(r, n_(1.8)), 30, 240, 2) * env_ad(n_(1.8), 0.02, 0.2 * S + 0.1), n)
    deb = pad(debris(r, 0.5 + 0.35 * size, 90 + 40 * size, 0.16 + 0.04 * size, 500, 6500, 1.0, 0.35), n)
    y = 1.0 * pk(body) + (0.22 + 0.14 * size) * pk(sub) + 0.75 * pad(crack, n) + 0.30 * pk(rumble) + (0.25 + 0.12 * size) * pk(deb)
    if P.get('crack'):
        gr = pad(creak(r, 0.9, 28, 55, 100, 280, 0.6, 3.0, level_env=pw(n_(0.9), [(0, 0.2), (0.3, 1), (0.9, 0)])), n)
        cl = pad(crackle(r, 0.8, 120, 400, 3500, 1.0, n_(0.8), 0.004), n)
        y = y * 0.6 + 0.9 * pk(gr) + 0.7 * pk(cl)
    if P.get('wave'):
        sw = vfilter(white(r, n), fsweep(200, 3400, n, 0.7), 1.2, 'bp') * pw(n, [(0, 0.2), (0.35, 1), (0.9, 0.0)])
        y = y * 0.8 + 0.7 * pk(sw)
        for i, t0 in enumerate((0.0, 0.2, 0.4)):
            add_at(y, pk(boom(n_(0.5), 70, 36, 0.05, 0.15)), n_(t0), 0.45 / (1 + i))
    if P.get('boom'):
        y = 1.0 * pk(boom(n, 62 * k, 28, 0.2, 0.7 + 0.15 * v)) + 0.5 * pk(body)
    if size >= 2:
        y = y + 0.4 * pk(pad(pad_tail(r, n), n))
    y = eq(y, lo_shelf=(90, 3.0))
    y = reverb(y, 0.45 + 0.25 * size, 0.16 + 0.03 * size, seed=v + 2)
    return punch(y, par=0.5, drive=1.3)


def pad_tail(r, n):
    return lp(white(r, n), 400, 2) * env_ad(n, 0.1, 0.5)


def rec_debris(P, v, r):
    part = P['part']
    if part == 'rock':
        n = n_(1.5)
        y = debris(r, 1.3, 130, 0.45, 600, 7500, 1.0, 0.45, n)
        y += 0.3 * pk(pad(thump(n_(0.3), 110, 60, 0.03, 0.07), n)) * 0.5
        return reverb(pk(y), 0.4, 0.14, seed=v)
    if part == 'wall':
        n = n_(2.6)
        crack = pk(burst(r, 0.2, 500, 5000, 0.03))
        y = 1.0 * pk(thump(n, 140, 46, 0.05, 0.2, 2.0)) + 0.9 * pad(crack, n) + 0.7 * pk(pad(bp(brown(r, n_(1.6)), 40, 400, 2) * env_ad(n_(1.6), 0.02, 0.45), n))
        y = y + 0.9 * pk(pad(debris(r, 2.0, 260, 0.55, 400, 7000, 1.0, 0.45), n)) + 0.4 * pk(pad(boom(n_(1.2), 70, 30, 0.1, 0.4), n))
        return punch(reverb(y, 1.2, 0.25, seed=v + 1))
    if part == 'gate_open':
        n = n_(2.6)
        cr = creak(r, 1.5, 30, 60, 260, 800, 0.5, 6.0, level_env=pw(n_(1.5), [(0, 0), (0.3, 1), (1.2, 1), (1.5, 0)]))
        hinge = vfilter(white(r, n_(0.9)), fsweep(900, 2500, n_(0.9)), 16.0, 'bp') * (0.4 + 0.6 * np.abs(smooth_noise(r, n_(0.9), 14))) * bell_env(n_(0.9), 0.9, 0.6, 1.5)
        bar = mix(pk(thump(n_(0.3), 120, 55, 0.03, 0.08)), 0.8 * pk(modal(n_(0.4), np.array([240.0, 560.0, 1400.0]), np.array([.06, .04, .02]), np.array([1, .6, .3]), r)))
        y = np.zeros(n)
        add_at(y, bar, 0, 0.9)
        add_at(y, cr, n_(0.15), 0.7)
        add_at(y, pk(hinge), n_(0.6), 0.45)
        add_at(y, pk(thump(n_(0.6), 80, 38, 0.1, 0.25)), n_(1.65), 0.8)
        add_at(y, pk(burst(r, 0.1, 400, 3000, 0.02)), n_(1.65), 0.5)
        return reverb(y, 1.0, 0.22, seed=v + 4)
    if part == 'gate_slam':
        n = n_(2.4)
        th = thump(n, 110, 36, 0.06, 0.28, 2.0)
        wood = modal(n_(0.5), r.uniform(150, 220) * np.array([1, 2.3, 3.9, 6.1]), np.array([.14, .09, .06, .04]), np.array([1, .7, .5, .3]), r)
        bolts = rattle(r, 1.0, 70, 0.3, 1.0, 600, 4500)
        y = 1.0 * pk(th) + 0.9 * pk(pad(wood, n)) + 0.6 * pk(pad(bolts, n)) + 0.8 * pad(pk(burst(r, 0.05, 400, 5000, 0.01)), n) + 0.7 * pk(pad(boom(n_(1.4), 62, 30, 0.1, 0.4), n))
        return punch(reverb(y, 1.3, 0.28, seed=v + 5))
    if part == 'gate_break':
        n = n_(2.4)
        y = np.zeros(n)
        add_at(y, pk(thump(n_(1.0), 120, 42, 0.05, 0.2, 2.0)), 0, 1.0)
        for t0 in (0.0, 0.03, 0.07, 0.12, 0.17):
            add_at(y, pk(burst(r, 0.05, 700, 6500, 0.007)), n_(t0), r.uniform(0.5, 1.0))
        add_at(y, pk(modal(n_(0.5), r.uniform(150, 250) * np.array([1, 2.4, 4.1]), np.array([.12, .07, .04]), np.array([1, .6, .4]), r)), 0, 0.8)
        add_at(y, debris(r, 1.8, 200, 0.5, 600, 7000, 1.0, 0.3), n_(0.05), 0.9)
        add_at(y, pk(boom(n_(1.3), 75, 30, 0.1, 0.35)), 0, 0.7)
        return punch(reverb(y, 1.1, 0.25, seed=v + 2))
    if part in ('wood_crack', 'wood_break'):
        brk = part == 'wood_break'
        n = n_(1.5 if brk else 0.6)
        y = np.zeros(n)
        for i, t0 in enumerate((0.0, r.uniform(0.01, 0.03), r.uniform(0.03, 0.07))):
            add_at(y, mix(pk(burst(r, 0.04, 800, 7000, 0.005)), 0.6 * pk(modal(n_(0.15), r.uniform(900, 1600) * np.array([1, 1.7, 2.9]), np.array([.02, .014, .01]), np.array([1, .6, .4]), r))), n_(t0), 1.0 - 0.2 * i)
        add_at(y, pk(modal(n_(0.4), r.uniform(220, 360) * np.array([1, 2.4, 4.0]), np.array([.09, .05, .03]), np.array([1, .6, .4]), r)), 0, 0.7)
        add_at(y, pk(thump(n_(0.3), 130, 70, 0.03, 0.06)), 0, 0.6)
        if brk:
            add_at(y, debris(r, 1.2, 140, 0.35, 700, 6500, 1.0, 0.4), n_(0.06), 0.9)
            add_at(y, pk(thump(n_(0.3), 110, 60, 0.03, 0.07)), n_(0.32), 0.5)
            add_at(y, pk(thump(n_(0.3), 100, 55, 0.03, 0.06)), n_(0.52), 0.35)
        return punch(reverb(y, 0.4, 0.14, seed=v))
    if part == 'creak':
        dur = r.uniform(1.4, 1.9)
        y = creak(r, dur, 12, 38, 120, 420, 0.6, 5.0, level_env=pw(n_(dur), [(0, 0), (dur * 0.25, 1), (dur * 0.8, 0.7), (dur, 0)]))
        return reverb(y, 0.5, 0.15, seed=v)
    if part == 'banner':
        dur = r.uniform(1.6, 2.2)
        n = n_(dur)
        env = (0.35 + 0.65 * np.abs(smooth_noise(r, n, 5.0))) * pw(n, [(0, 0), (0.2, 1), (dur - 0.4, 0.8), (dur, 0)])
        flap = np.abs(np.sin(TAU * r.uniform(5, 8) * tt(n)) ** 6)
        x = vfilter(white(r, n), 1100 + 600 * smooth_noise(r, n, 4.0), 0.9, 'bp') * (0.3 + 0.7 * flap) * env
        return pk(x)
    raise KeyError(part)


RECIPES = {
    'swing': rec_swing, 'bow': rec_bow, 'throw': rec_throw, 'sheath': rec_sheath, 'whoosh': rec_whoosh, 'hit': rec_hit,
    'clash': rec_clash, 'guard': rec_guard, 'armor': rec_armor, 'launch': rec_launch, 'bodyfall': rec_bodyfall, 'arrow': rec_arrow,
    'siege': rec_siege, 'stomp': rec_stomp, 'debris': rec_debris,
}
