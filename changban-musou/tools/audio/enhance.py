"""Per-stem DSP enhancement module for Banners of Han music mastering.

Transforms dry GM soundfont stems into rich, expressive, punchy modern Three Kingdoms
orchestral-rock stems using zero external dependencies (numpy + scipy + pedalboard).
"""
import numpy as np
from scipy import signal
from pedalboard import (
    Pedalboard, HighpassFilter, LowpassFilter, LowShelfFilter, HighShelfFilter,
    PeakFilter, Compressor, Distortion, Gain, Chorus, Delay,
)


def _soft_tube(x, drive=1.0, asym=0.14):
    """Asymmetric tube waveshaper adding rich even + odd harmonics."""
    y = np.tanh((x + asym * x * np.abs(x)) * drive) - np.tanh(asym * 0.0)
    return y.astype(np.float32)


def _haas_widen(x, sr, delay_ms=11.0, mix=0.28):
    """Subtle Haas stereo widening keeping mono center intact."""
    d = max(1, int(sr * delay_ms * 0.001))
    if d >= len(x):
        return x
    mid = (x[:, 0] + x[:, 1]) * 0.5
    side = (x[:, 0] - x[:, 1]) * 0.5
    dl = np.concatenate([np.zeros(d, np.float32), mid[:-d]])
    w = np.stack([mid + side + mix * dl, mid - side - mix * dl], 1)
    return (w * 0.88).astype(np.float32)


def proc_guitar(x, sr, lead=False):
    """Multi-stage tube amp + 4x12 cabinet shaping + stereo thickness for rock guitars."""
    pre = Pedalboard([
        HighpassFilter(95 if lead else 82),
        PeakFilter(780, gain_db=4.5 if lead else 3.8, q=1.1),
        PeakFilter(2100, gain_db=2.8 if lead else 1.8, q=1.0),
    ])
    y = pre(x.T, sr).T.astype(np.float32)
    rms = np.sqrt((y ** 2).mean()) + 1e-6
    gain = (2.6 if lead else 2.2) / max(rms * 5.0, 0.35)
    gain = np.clip(gain, 1.3, 4.2)
    y = _soft_tube(y * gain, drive=1.5 if lead else 1.35, asym=0.12) * (0.42 / np.sqrt(gain))
    cab = Pedalboard([
        LowShelfFilter(115, gain_db=2.2 if not lead else 0.8),
        PeakFilter(380, gain_db=-2.2, q=1.2),     # clear boxy mud
        PeakFilter(2400, gain_db=3.2 if lead else 2.6, q=1.1),  # amp bite
        LowpassFilter(5800 if lead else 5200),    # eliminate GM fizz
        Compressor(threshold_db=-20, ratio=2.8, attack_ms=6, release_ms=95),
    ])
    y = cab(y.T, sr).T.astype(np.float32)
    if lead:
        y = _haas_widen(y, sr, delay_ms=14.0, mix=0.22)
        dl = Pedalboard([Delay(delay_seconds=0.24, feedback=0.20, mix=0.12)])
        y = dl(y.T, sr).T.astype(np.float32)
    return y


def proc_erhu(x, sr):
    """Wooden python-skin resonator formants + silky bow saturation + lush micro-chorus."""
    fb = Pedalboard([
        HighpassFilter(230),
        PeakFilter(540, gain_db=2.5, q=2.0),     # wooden resonator warmth
        PeakFilter(1450, gain_db=3.8, q=1.6),    # signature singing erhu formant
        PeakFilter(2850, gain_db=2.6, q=1.8),    # bow silk presence
        HighShelfFilter(6200, gain_db=1.8),
        LowpassFilter(11000),
        Chorus(rate_hz=1.35, depth=0.18, centre_delay_ms=9.0, feedback=0.0, mix=0.22),
        Compressor(threshold_db=-22, ratio=2.2, attack_ms=12, release_ms=140),
    ])
    y = fb(x.T, sr).T.astype(np.float32)
    y = 0.88 * y + 0.12 * _soft_tube(y * 1.8, drive=1.1, asym=0.08)
    return _haas_widen(y, sr, delay_ms=12.0, mix=0.24)


def proc_plucked_cn(x, sr):
    """Shimmering guzheng/pipa/yangqin: wood body warmth + crisp attack + stereo spread."""
    fb = Pedalboard([
        HighpassFilter(110),
        PeakFilter(300, gain_db=2.0, q=1.0),
        PeakFilter(3200, gain_db=2.8, q=1.2),
        HighShelfFilter(6500, gain_db=2.6),
        Compressor(threshold_db=-20, ratio=2.0, attack_ms=14, release_ms=90),
    ])
    y = fb(x.T, sr).T.astype(np.float32)
    return _haas_widen(y, sr, delay_ms=16.0, mix=0.26)


def proc_wind_cn(x, sr, reed=False):
    """Airy bamboo presence for dizi/xiao or focused warm reed tone for suona."""
    if reed:
        fb = Pedalboard([
            HighpassFilter(220),
            PeakFilter(1250, gain_db=2.4, q=1.4),
            PeakFilter(2600, gain_db=-1.6, q=2.2),  # tame nasal GM honk
            PeakFilter(4200, gain_db=2.0, q=1.2),
            LowpassFilter(9500),
            Compressor(threshold_db=-20, ratio=2.4, attack_ms=10, release_ms=120),
        ])
    else:
        fb = Pedalboard([
            HighpassFilter(260),
            PeakFilter(1800, gain_db=1.8, q=1.2),
            HighShelfFilter(5200, gain_db=3.0),     # bamboo membrane shimmer
            Compressor(threshold_db=-22, ratio=1.8, attack_ms=15, release_ms=130),
        ])
    y = fb(x.T, sr).T.astype(np.float32)
    return _haas_widen(y, sr, delay_ms=10.0, mix=0.18)


def proc_drums(x, sr, big=False):
    """Sub-fundamental weight + crisp transient crack + parallel punch compression."""
    fb = Pedalboard([
        HighpassFilter(32 if big else 38),
        PeakFilter(68 if big else 85, gain_db=3.8 if big else 2.6, q=1.1),
        PeakFilter(280, gain_db=-1.8, q=1.2),     # remove cardboard boom
        PeakFilter(3400 if big else 4200, gain_db=2.4, q=1.0),
        HighShelfFilter(8500, gain_db=1.5),
    ])
    dry = fb(x.T, sr).T.astype(np.float32)
    smash = Pedalboard([
        Compressor(threshold_db=-24, ratio=4.5, attack_ms=8, release_ms=85),
        Gain(4.0),
    ])
    par = smash(dry.T, sr).T.astype(np.float32)
    y = dry * 0.72 + par * 0.28
    # Gentle saturation glues big taiko hits without clipping
    return (0.85 * y + 0.15 * np.tanh(y * 1.4)).astype(np.float32)


def proc_orch(x, sr, brass=False, choir=False):
    """Warm orchestral polish: brass bite/growl, silky strings sheen, wide lush choir."""
    if brass:
        fb = Pedalboard([
            PeakFilter(220, gain_db=1.8, q=0.9),
            PeakFilter(1600, gain_db=2.2, q=1.0),
            HighShelfFilter(5500, gain_db=1.5),
            Compressor(threshold_db=-19, ratio=2.2, attack_ms=14, release_ms=160),
        ])
        y = fb(x.T, sr).T.astype(np.float32)
        return (0.90 * y + 0.10 * _soft_tube(y * 1.4, drive=1.15, asym=0.08)).astype(np.float32)
    if choir:
        fb = Pedalboard([
            HighpassFilter(120),
            PeakFilter(950, gain_db=1.5, q=1.1),
            HighShelfFilter(6000, gain_db=2.4),
        ])
        return _haas_widen(fb(x.T, sr).T.astype(np.float32), sr, delay_ms=18.0, mix=0.30)
    fb = Pedalboard([
        PeakFilter(400, gain_db=-0.8, q=1.0),
        HighShelfFilter(6500, gain_db=2.2),
    ])
    return _haas_widen(fb(x.T, sr).T.astype(np.float32), sr, delay_ms=11.0, mix=0.14)


def process_stem(x, inst_name, sr):
    """Dispatch enhancement by instrument catalog name."""
    if inst_name in ("gtr_dist", "gtr_dist2", "gtr_mute", "gtr_od"):
        return proc_guitar(x, sr, lead=False)
    if inst_name in ("gtr_lead", "synth_lead"):
        return proc_guitar(x, sr, lead=True)
    if inst_name in ("erhu", "erhu_v", "gaohu", "violin_solo"):
        return proc_erhu(x, sr)
    if inst_name in ("guzheng", "guzheng2", "pipa", "pipa2", "yangqin", "ruan"):
        return proc_plucked_cn(x, sr)
    if inst_name in ("dizi", "dizi2", "xiao", "flute"):
        return proc_wind_cn(x, sr, reed=False)
    if inst_name == "suona":
        return proc_wind_cn(x, sr, reed=True)
    if inst_name in ("taiko", "cbd", "timp"):
        return proc_drums(x, sr, big=True)
    if inst_name in ("tanggu", "tanggu2", "kit_power", "kit_std", "kit_orch", "kit_march", "kit_marchbd", "kit_marchten"):
        return proc_drums(x, sr, big=False)
    if inst_name in ("horn", "horn2", "horn_solo", "trumpet", "trombone", "brass", "brass_low", "synbrass", "synbrass2"):
        return proc_orch(x, sr, brass=True)
    if inst_name in ("choir", "choir_ooh", "choir_low", "solo_vox"):
        return proc_orch(x, sr, choir=True)
    if inst_name in ("vn1", "vn2", "va", "vc", "vn1_fast", "vn2_fast", "va_fast", "vc_fast", "str_ens"):
        return proc_orch(x, sr)
    return x
