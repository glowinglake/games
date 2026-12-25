"""Score checks without listening: ranges, clashes, out-of-mode notes, repetition, parallel perfect intervals, and a 'substance' report
(how much the piece develops). Returns warnings (must be reviewed) and metrics (printed)."""
import collections, hashlib
import numpy as np

import musiclib as M


def _pitched(score, layer):
    return [p for p in score.layer_parts(layer) if p.notes and not p.inst['drum'] and not p.inst['name'].startswith(('taiko', 'timp', 'cbd', 'tanggu', 'revcym', 'fx_', 'woodblock', 'temple', 'agogo'))]


def check(score, layer='int'):
    W, Mx = [], {}
    bb = score.bar_beats
    parts = score.layer_parts(layer)
    # 1 ranges and mono overlaps
    for p in parts:
        if p.inst['drum']:
            continue
        lo, hi = p.inst['lo'], p.inst['hi']
        bad = [x for x in p.notes if x[2] < lo or x[2] > hi]
        if bad and not p.inst['name'].startswith(('taiko', 'timp', 'cbd', 'tanggu')):
            W.append(f"range: {p.name} ({p.inst['name']} {M.name_of(lo)}-{M.name_of(hi)}) has {len(bad)} notes outside, e.g. {M.name_of(bad[0][2])} at beat {bad[0][0]:.1f}")
        if p.inst['mono']:
            ns = sorted(p.notes)
            ov = sum(1 for a, b in zip(ns, ns[1:]) if b[0] < a[0] + a[1] - 0.15 and b[0] - a[0] > 0.2)
            if ov > 2:
                W.append(f"mono: {p.name} is a monophonic instrument but {ov} notes overlap")
    # 2 clashes on a half-beat grid
    pp = _pitched(score, layer)
    tot_b = int(score.total_beats() * 2)
    clash_pts = 0
    ex = []
    arr = [[] for _ in range(tot_b)]
    for p in pp:
        if p.inst.get('doc', '').startswith('clash_ok'):
            continue
        for t, d, pitch, v in p.notes:
            if d < 0.9 or v < 30:
                continue
            i0 = int(np.ceil(t * 2 - 1e-6))
            i = i0
            while i < tot_b and i / 2 + 0.12 < t + d:
                arr[i].append((pitch, p.name))
                i += 1
    for i, lst in enumerate(arr):
        bad = False
        for a in range(len(lst)):
            for b in range(a + 1, len(lst)):
                if lst[a][1] == lst[b][1]:
                    continue
                dd = abs(lst[a][0] - lst[b][0])
                if dd in (1, 11, 13) and min(lst[a][0], lst[b][0]) > 40:
                    bad = True
                    if len(ex) < 4:
                        ex.append(f"beat {i / 2:.1f}: {lst[a][1]} {M.name_of(lst[a][0])} vs {lst[b][1]} {M.name_of(lst[b][0])}")
        clash_pts += bad
    Mx['clash_pct'] = round(100 * clash_pts / max(1, tot_b), 1)
    if Mx['clash_pct'] > 6:
        W.append(f"clash: {Mx['clash_pct']}% of half-beats contain a minor-2nd/major-7th/minor-9th between parts (examples: {'; '.join(ex)})")
    # 3 out-of-mode notes
    allowed = getattr(score, 'allowed_pcs', None)
    if allowed:
        out = collections.Counter()
        for p in pp:
            for t, d, pitch, v in p.notes:
                if d >= 0.5 and (pitch % 12) not in allowed:
                    ch = score.harmony.at(t)
                    if ch is None or (pitch % 12) not in ch.pcs:
                        out[p.name] += 1
        for k, v in out.items():
            if v > 6:
                W.append(f"mode: {k} has {v} long notes outside the track's allowed pitch classes and the chord")
        Mx['out_of_mode'] = dict(out)
    # 4 repetition: longest run of identical bars per melodic part
    rep = {}
    for p in pp:
        bars = collections.defaultdict(list)
        for t, d, pitch, v in p.notes:
            b = int(t // bb)
            bars[b].append((round(t - b * bb, 2), pitch))
        keys = [hashlib.md5(str(sorted(bars.get(b, []))).encode()).hexdigest() if bars.get(b) else None for b in range(score.total_bars)]
        run = best = 0
        for a, b in zip(keys, keys[1:]):
            run = run + 1 if (a == b and a is not None) else 0
            best = max(best, run + 1)
        rep[p.name] = best
        lead = p.name.startswith(('lead', 'mel', 'theme', 'solo'))
        if best >= (4 if lead else 12):
            W.append(f"repetition: {p.name} repeats the same bar {best} times in a row")
    Mx['longest_identical_bar_run'] = rep
    # 5 parallel perfect intervals between bass-most and top-most voices at bass onsets
    if pp:
        bass = min(pp, key=lambda p: np.mean([x[2] for x in p.notes]))
        top = max(pp, key=lambda p: np.mean([x[2] for x in p.notes]))
        def at(part, t):
            c = [x for x in part.notes if x[0] <= t + 1e-6 < x[0] + x[1]]
            return max(c, key=lambda x: x[2])[2] if c else None
        par, prev = 0, None
        for t in sorted({x[0] for x in bass.notes if x[1] >= 1}):
            a, b = at(bass, t), at(top, t)
            if a is None or b is None:
                continue
            cur = (b - a) % 12
            if prev and cur == prev[0] and cur in (0, 7) and (b != prev[2] and a != prev[1]):
                par += 1
            prev = (cur, a, b)
        Mx['parallel_perfect'] = par
        if par > 3:
            W.append(f"parallels: {par} parallel 5ths/octaves between {bass.name} and {top.name}")
    # 6 substance
    secs = []
    for name, b0, bars in score.sections:
        t0, t1 = score.at(b0), score.at(b0 + bars)
        act = [p.name for p in parts if any(t0 <= x[0] < t1 for x in p.notes)]
        nn = sum(1 for p in parts for x in p.notes if t0 <= x[0] < t1)
        mac = np.mean([score.macro_at(layer, t0 + (t1 - t0) * k / 8) for k in range(8)])
        reg = [x[2] for p in pp for x in p.notes if t0 <= x[0] < t1]
        secs.append(dict(name=name, bars=bars, parts=len(act), notes_per_bar=round(nn / bars, 1), macro=round(float(mac), 2),
                         reg=(M.name_of(min(reg)), M.name_of(max(reg))) if reg else None))
    Mx['sections'] = secs
    Mx['n_sections'] = len(secs)
    Mx['parts'] = len(parts)
    Mx['bars'] = score.total_bars
    Mx['seconds'] = round(score.duration(), 1)
    Mx['tempo_points'] = len({round(v) for b, v in score.tempo.pts})
    chords = {c.name for _, _, c in score.harmony.seg}
    Mx['distinct_chords'] = len(chords)
    # melodic phrase diversity on lead parts
    leads = [p for p in pp if p.name.startswith(('lead', 'mel', 'theme', 'solo', 'counter'))]
    div = {}
    for p in leads:
        ns = sorted(p.notes)
        ivs = [b[2] - a[2] for a, b in zip(ns, ns[1:])]
        wins = [tuple(ivs[i:i + 6]) for i in range(0, max(0, len(ivs) - 6), 3)]
        div[p.name] = (len(set(wins)), len(wins))
    Mx['lead_phrase_diversity (unique/total 6-interval windows)'] = div
    lv = [s['macro'] for s in secs]
    big = score.id.startswith(('battle', 'boss', 'title'))
    if big and secs and max(lv) - min(lv) < 0.3:
        W.append(f"dynamics: section expression only varies {min(lv)}..{max(lv)}; shape the arc (quiet intro, build, climax, release)")
    if big and len(secs) < 6:
        W.append(f"form: only {len(secs)} sections; a 2:30-4:00 piece needs 6 or more (intro, theme, development, bridge, climax, return)")
    if score.duration() < 150 and getattr(score, 'loop', True) and score.id.startswith('battle'):
        W.append(f"length: battle track is {score.duration():.0f}s, needs 150-240 s")
    if score.duration() > 245 and score.id.startswith('battle'):
        W.append(f"length: battle track is {score.duration():.0f}s, needs 150-240 s")
    if Mx['tempo_points'] < 2 and score.id.startswith(('battle', 'boss', 'title')):
        W.append("tempo: no tempo change at all (add rit./accel. at section joins, or a push in the climax)")
    return W, Mx


def _top_voice(part):
    """one pitch per onset (highest) as (t, pitch) sorted by time, skipping very short notes."""
    by = {}
    for t, d, p, v in part.notes:
        if d >= 0.2:
            by[round(t, 2)] = max(by.get(round(t, 2), 0), p)
    return sorted(by.items())


def motif_scan(score, kingdom, win=7, tol=1):
    """find quotes of the kingdom motif (A1, A2, B phrases, from motifs.py) in the pitched parts: same interval contour within +-tol semitones per step
    (transposed, any rhythm), also inverted or retrograde. returns list of (part, bar, kind, phrase)"""
    import motifs as MO
    km = MO.KINGDOM[kingdom]
    ref = M.Scale('D', {'wei': 'aeolian', 'shu': 'ionian', 'wu': 'mixolydian'}[kingdom], 4)
    pats = {}
    for ph in ('A1', 'A2', 'B', 'cell'):
        txt = ref.mn(km[ph]).split()
        ps = [M.n(t.split('/')[0].lstrip('~^')) for t in txt if not t.startswith('r') and not t.startswith('-')]
        if len(ps) >= 4:
            ps = ps[:win]
            pats[ph] = [b - a for a, b in zip(ps, ps[1:])]
    out = []
    for p in _pitched(score, 'int') + [q for q in score.layer_parts('calm') if q not in _pitched(score, 'int') and not q.inst['drum']]:
        tv = _top_voice(p)
        if len(tv) < 5:
            continue
        pitches = [x[1] for x in tv]
        ivs = [b - a for a, b in zip(pitches, pitches[1:])]
        for name, pat in pats.items():
            k = len(pat)
            for i in range(0, len(ivs) - k + 1):
                seg = ivs[i:i + k]
                for kind, ref_pat in (('direct', pat), ('inverted', [-x for x in pat]), ('retrograde', [-x for x in pat[::-1]])):
                    if all(abs(a - b) <= tol for a, b in zip(seg, ref_pat)) and sum(abs(a - b) for a, b in zip(seg, ref_pat)) <= tol * 2:
                        bar = int(tv[i][0] // score.bar_beats)
                        out.append((p.name, bar, kind, name))
    # unique per (bar, phrase, kind)
    seen, res = set(), []
    for o in out:
        key = (o[1], o[3], o[2])
        if key not in seen:
            seen.add(key)
            res.append(o)
    return sorted(res, key=lambda r: r[1])


def print_report(score, layer='int'):
    W, Mx = check(score, layer)
    print(f"--- score check {score.id} [{layer}]  {Mx['bars']} bars, {Mx['seconds']} s, {Mx['parts']} parts, {Mx['n_sections']} sections, "
          f"{Mx['distinct_chords']} chords, clash {Mx['clash_pct']}%")
    for s in Mx['sections']:
        print(f"    {s['name']:<14} {s['bars']:>3} bars  parts {s['parts']:>2}  notes/bar {s['notes_per_bar']:>6}  expr {s['macro']:.2f}  reg {s['reg']}")
    print('    lead diversity:', Mx['lead_phrase_diversity (unique/total 6-interval windows)'])
    kd = getattr(score, 'kingdom', '')
    if kd in ('wei', 'shu', 'wu'):
        q = motif_scan(score, kd)
        bars = sorted({r[1] for r in q})
        kinds = sorted({r[2] for r in q})
        print(f"    motif quotes ({kd}): {len(bars)} bars with a quote {bars[:30]}  kinds {kinds}  parts {sorted({r[0] for r in q})}")
        if not score.id.startswith('motif') and len(bars) < 3:
            W.append(f"motif: the {kd} motif was found in only {len(bars)} bars; quote it at least 3 times (disguised or not, transposed, inverted, in the bass...)")
        Mx['motif_quote_bars'] = bars
    for w in W:
        print('  WARN', w)
    if not W:
        print('  no warnings')
    return W, Mx
