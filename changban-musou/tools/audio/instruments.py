"""Instrument catalog for the music renderer: which soundfont preset plays each part, its playable range, and its place in the mix.
sf: 'msg' = MuseScore General (sf3), 'gu' = GeneralUser GS (sf2)
pan -1..1, role = level offset in dB against the calibrated reference (0 = lead voice), send = reverb send 0..1,
hp/lp = filter corner (Hz, 0 = off), eq = [(kind, freq, gain_db, q)] kind in low|high|peak, comp = (threshold_db, ratio) or None,
bend = pitch-bend range in semitones that the renderer sets (RPN) for slides, drive = soft saturation amount (0..1)
"""
import os
from collections import OrderedDict

HERE = os.path.dirname(os.path.abspath(__file__))
SF = {"msg": os.path.expanduser("~/civ-theme/soundfonts/MuseScore_General.sf3"),
      "gu": os.path.expanduser("~/civ-theme/soundfonts/GeneralUser-GS.sf2")}

CAT: "OrderedDict[str, dict]" = OrderedDict()


def inst(name, prog, lo, hi, bank=0, sf="msg", drum=False, pan=0.0, role=0.0, send=0.3, hp=0, lp=0, eq=(), comp=None,
         bend=2, drive=0.0, width=1.0, jit=0.008, perc=False, doc="", mono=False, cal=None):
    CAT[name] = dict(name=name, prog=prog, bank=bank, sf=sf, drum=drum, lo=lo, hi=hi, pan=pan, role=role, send=send, hp=hp, lp=lp,
                     eq=list(eq), comp=comp, bend=bend, drive=drive, width=width, jit=jit, perc=perc, doc=doc, mono=mono, cal=cal)


# ---------------------------------------------------------------- strings (orchestral sections from MuseScore General)
inst("vn1", 49, 55, 100, bank=20, pan=-0.45, role=0, send=0.30, hp=140, doc="1st violins, slow legato sustain")
inst("vn2", 49, 55, 96, bank=25, pan=-0.25, role=-1.5, send=0.30, hp=140, doc="2nd violins, slow legato")
inst("va", 49, 48, 88, bank=30, pan=0.25, role=-1.5, send=0.30, hp=90, doc="violas, slow legato")
inst("vc", 49, 36, 81, bank=40, pan=0.45, role=-1.5, send=0.28, hp=50, doc="celli, slow legato")
inst("cb", 49, 26, 60, bank=50, pan=0.15, role=-3, send=0.20, hp=30, width=0.6, doc="double basses, slow legato")
inst("vn1_fast", 48, 55, 100, bank=20, pan=-0.45, role=-1, send=0.28, hp=140, doc="1st violins, fast attack (ostinato, marcato)")
inst("vn2_fast", 48, 55, 96, bank=25, pan=-0.25, role=-2, send=0.28, hp=140, doc="2nd violins, fast attack")
inst("va_fast", 48, 48, 88, bank=30, pan=0.25, role=-2, send=0.28, hp=90, doc="violas, fast attack")
inst("vc_fast", 48, 36, 81, bank=40, pan=0.45, role=-2, send=0.26, hp=50, doc="celli, fast attack (driving)")
inst("cb_fast", 48, 26, 60, bank=50, pan=0.15, role=-3, send=0.2, hp=30, width=0.6, doc="basses, fast attack")
inst("vn_trem", 44, 55, 100, bank=20, pan=-0.2, role=-4, send=0.35, hp=140, doc="violins tremolo")
inst("va_trem", 44, 48, 88, bank=30, pan=0.2, role=-4, send=0.35, hp=90, doc="violas tremolo")
inst("vc_trem", 44, 36, 81, bank=40, pan=0.4, role=-4, send=0.35, hp=50, doc="celli tremolo")
inst("vn_pizz", 45, 55, 96, bank=20, pan=-0.2, role=-6, send=0.25, hp=100, jit=0.004, doc="violins pizzicato")
inst("vc_pizz", 45, 36, 72, bank=40, pan=0.3, role=-5, send=0.22, hp=40, jit=0.004, doc="celli pizzicato")
inst("cb_pizz", 45, 28, 55, bank=50, pan=0.2, role=-4, send=0.2, hp=30, jit=0.004, width=0.6, doc="basses pizzicato")
inst("violin_solo", 40, 55, 100, pan=-0.15, role=0, send=0.40, hp=150, bend=12, mono=True, doc="solo violin (bend 12 for slides)")
inst("viola_solo", 41, 48, 88, pan=0.1, role=0, send=0.38, hp=100, bend=12, mono=True, doc="solo viola")
inst("cello_solo", 42, 36, 81, pan=0.2, role=0, send=0.35, hp=60, bend=12, mono=True, doc="solo cello")
inst("str_ens", 49, 36, 96, pan=0.0, role=-3, send=0.32, hp=80, doc="full string ensemble (one patch), pads")
# ---------------------------------------------------------------- woodwinds
inst("flute", 73, 60, 96, pan=-0.2, role=-1, send=0.30, hp=200, bend=12, mono=True)
inst("piccolo", 72, 74, 108, pan=0.1, role=-6, send=0.30, hp=400, mono=True)
inst("oboe", 68, 58, 92, pan=0.2, role=-1, send=0.30, hp=180, mono=True)
inst("eh", 69, 52, 81, pan=0.15, role=-1, send=0.32, hp=120, mono=True, doc="english horn")
inst("clarinet", 71, 50, 94, pan=0.0, role=-2, send=0.30, hp=150, mono=True)
inst("bassoon", 70, 34, 75, pan=0.2, role=-2, send=0.30, hp=50, mono=True)
# ---------------------------------------------------------------- brass
inst("horn", 60, 34, 82, pan=0.4, role=-1, send=0.30, hp=60, doc="french horns (section patch, polyphonic)")
inst("horn2", 60, 34, 82, pan=0.55, role=-2, send=0.30, hp=60)
inst("horn_solo", 60, 34, 82, pan=0.0, role=0.5, send=0.42, hp=60, mono=True, doc="solo horn")
inst("trumpet", 56, 55, 88, pan=-0.3, role=-1, send=0.30, hp=150, mono=True, bend=12)
inst("trombone", 57, 40, 75, pan=0.3, role=-1, send=0.25, hp=60)
inst("tuba", 58, 26, 58, pan=0.1, role=-3, send=0.20, hp=30, width=0.6)
inst("brass", 61, 36, 86, pan=0.0, role=-1.5, send=0.28, hp=60, doc="brass section stabs and fanfares")
inst("brass_low", 57, 28, 64, pan=0.15, role=-2, send=0.22, hp=30, doc="trombone low brass, low stabs/ostinatos (use ranges below 60)")
inst("synbrass", 62, 36, 84, pan=0.0, role=-4, send=0.25, hp=80, doc="synth brass 1, modern layer")
inst("synbrass2", 63, 36, 84, pan=0.0, role=-4, send=0.25, hp=80)
# ---------------------------------------------------------------- choir and voices
inst("choir", 52, 48, 84, pan=0.0, role=-2, send=0.52, hp=120, doc="choir aahs (mixed)")
inst("choir_ooh", 53, 48, 84, pan=0.0, role=-3, send=0.55, hp=120)
inst("choir_low", 52, 36, 64, pan=0.0, role=-1, send=0.50, hp=60, doc="choir aahs for male register (use notes below C4)")
inst("solo_vox", 85, 52, 84, pan=0.0, role=-1, send=0.45, hp=140, mono=True)
inst("synth_voice", 54, 48, 84, pan=0.0, role=-4, send=0.5, hp=140)
# ---------------------------------------------------------------- Chinese instruments (nearest soundfont patches, shaped by EQ)
inst("erhu", 110, 62, 96, pan=-0.20, role=1.2, send=0.34, hp=250, bend=12, mono=True, jit=0.012,
     eq=[("peak", 1600, 3.0, 1.2), ("peak", 3200, 2.0, 1.0), ("low", 300, -3, 0.7)],
     doc="erhu stand-in: Fiddle patch (nasal, bowed), EQ'd; play with slides ('~') and vibrato; real erhu range D4-D7")
inst("erhu_v", 40, 62, 96, pan=-0.20, role=0.5, send=0.34, hp=250, bend=12, mono=True, jit=0.012,
     eq=[("peak", 1800, 3.0, 1.2), ("peak", 3500, 2.0, 1.0), ("low", 280, -3, 0.7)], doc="erhu alternative: solo violin patch, EQ'd")
inst("gaohu", 40, 69, 100, pan=-0.30, role=-2, send=0.30, hp=400, bend=12, mono=True,
     eq=[("peak", 2500, 3.0, 1.0)], doc="gaohu: high bright bowed lead")
inst("pipa", 105, 45, 91, pan=0.35, role=-1, send=0.25, hp=120, jit=0.006, perc=True,
     eq=[("peak", 2200, 2.0, 1.0)], doc="pipa stand-in: banjo patch; use ':%' tremolo for lunzhi rolls")
inst("pipa2", 16, 52, 88, bank=16, pan=0.35, role=-2, send=0.25, hp=150, jit=0.006, perc=True, doc="pipa/liuqin alternative: mandolin (tremolo)")
inst("ruan", 24, 40, 84, pan=0.5, role=-3, send=0.22, hp=90, jit=0.006, perc=True, doc="ruan/zhongruan: nylon guitar")
inst("guzheng", 107, 43, 96, pan=-0.40, role=-1, send=0.40, hp=100, jit=0.006, perc=True, doc="guzheng stand-in: koto; play glissandi with run()")
inst("guzheng2", 107, 43, 96, bank=8, pan=-0.40, role=-1, send=0.40, hp=100, jit=0.006, perc=True, doc="guzheng alternative: taisho koto")
inst("yangqin", 15, 48, 93, pan=0.2, role=-3, send=0.35, hp=150, jit=0.006, perc=True, doc="yangqin: dulcimer")
inst("harp", 46, 24, 103, pan=-0.5, role=-5, send=0.38, hp=70, jit=0.006, perc=True)
inst("dizi", 73, 62, 96, pan=0.25, role=-1, send=0.33, hp=300, bend=12, mono=True, jit=0.010,
     eq=[("peak", 3500, 3.0, 1.0), ("high", 7000, 2.0, 0.7)], doc="dizi stand-in: flute with bright EQ; trills and grace notes")
inst("dizi2", 75, 60, 96, pan=0.25, role=-2, send=0.33, hp=300, bend=12, mono=True, jit=0.010, doc="dizi alternative: pan flute (breathy)")
inst("xiao", 77, 55, 91, pan=0.2, role=-2, send=0.40, hp=200, bend=12, mono=True, jit=0.012, doc="xiao: shakuhachi (breathy, low)")
inst("suona", 111, 55, 91, pan=0.0, role=-0.5, send=0.30, hp=200, bend=12, mono=True, jit=0.010,
     eq=[("peak", 1400, 2.0, 1.0), ("peak", 3000, 1.5, 1.0)], doc="suona stand-in: shenai (loud nasal reed); slides and mordents")
inst("sheng", 21, 55, 91, pan=0.1, role=-4, send=0.3, hp=200, doc="sheng stand-in: accordion (chords)")
inst("bells", 14, 60, 96, pan=0.3, role=-6, send=0.45, hp=250, perc=True, doc="tubular bells / bianzhong bells")
inst("glock", 9, 72, 108, pan=0.3, role=-8, send=0.4, hp=400, perc=True)
inst("marimba", 12, 48, 96, pan=-0.2, role=-4, send=0.3, hp=100, jit=0.004, perc=True)
inst("vibes", 11, 53, 89, pan=0.2, role=-6, send=0.4, hp=150, perc=True)
inst("celesta", 8, 60, 108, pan=0.4, role=-8, send=0.4, hp=300, perc=True)
inst("woodblock", 115, 60, 84, pan=-0.3, role=-8, send=0.2, hp=300, jit=0.003, perc=True, doc="muyu / wooden fish")
inst("temple", 115, 60, 62, bank=1, pan=0.3, role=-8, send=0.2, hp=300, jit=0.003, perc=True, doc="temple blocks")
inst("agogo", 113, 60, 90, pan=0.3, role=-10, send=0.25, hp=500, jit=0.003, perc=True)
# ---------------------------------------------------------------- rhythm section
inst("gtr_dist", 30, 40, 84, pan=-0.75, role=-1.8, send=0.14, hp=80, drive=0.15, jit=0.003, perc=True, doc="distortion guitar (power chords, riffs)")
inst("gtr_dist2", 30, 40, 84, pan=0.75, role=-1.8, send=0.14, hp=80, drive=0.15, jit=0.003, perc=True, doc="second distortion guitar (pan right, double tracking)")
inst("gtr_mute", 28, 36, 84, pan=-0.5, role=-3, send=0.12, hp=80, drive=0.1, jit=0.003, perc=True, doc="palm-muted guitar (chugging)")
inst("gtr_od", 29, 40, 88, pan=-0.4, role=-3, send=0.20, hp=80, drive=0.1, jit=0.004, perc=True, doc="overdrive guitar (leads, rhythm)")
inst("gtr_lead", 29, 55, 91, pan=0.1, role=-1, send=0.30, hp=200, bend=12, mono=True, drive=0.15, doc="overdrive guitar solo")
inst("gtr_clean", 27, 40, 88, pan=-0.4, role=-5, send=0.3, hp=100, jit=0.004, perc=True)
inst("gtr_nylon", 24, 40, 88, pan=0.4, role=-5, send=0.25, hp=100, jit=0.004, perc=True)
inst("bass_pick", 34, 28, 67, pan=0.0, role=-1, send=0.04, hp=30, width=0.3, jit=0.003, perc=True, doc="picked electric bass (driving)")
inst("bass_finger", 33, 28, 67, pan=0.0, role=-1, send=0.04, hp=30, width=0.3, jit=0.003, perc=True)
inst("bass_slap", 36, 28, 67, pan=0.0, role=-2, send=0.04, hp=30, width=0.3, jit=0.003, perc=True)
inst("bass_syn", 38, 24, 60, pan=0.0, role=-3, send=0.02, hp=25, width=0.3, jit=0.003, doc="synth bass 1 (sub layer)")
inst("bass_syn2", 39, 24, 60, pan=0.0, role=-3, send=0.02, hp=25, width=0.3, jit=0.003)
inst("pad_warm", 89, 36, 84, pan=0.0, role=-8, send=0.4, hp=120, doc="warm pad")
inst("pad_halo", 94, 48, 96, pan=0.0, role=-8, send=0.5, hp=150)
inst("pad_atmos", 99, 36, 96, pan=0.0, role=-9, send=0.5, hp=100)
inst("pad_sweep", 95, 36, 96, pan=0.0, role=-9, send=0.5, hp=120)
inst("synth_lead", 81, 55, 96, pan=0.0, role=-4, send=0.25, hp=200, bend=12, mono=True)
inst("organ", 19, 36, 84, pan=0.0, role=-6, send=0.4, hp=60, doc="church organ (grave pedal tones)")
inst("orch_hit", 55, 36, 84, pan=0.0, role=-5, send=0.3, hp=80, jit=0.003, perc=True)
# ---------------------------------------------------------------- percussion (melodic patches)
inst("taiko", 116, 30, 72, pan=0.0, role=0.2, send=0.28, hp=28, jit=0.004, perc=True, comp=(-18, 2.2),
     doc="taiko drum patch: pitched; low notes (36-48) = big odaiko, high (55-67) = smaller drums")
inst("timp", 47, 29, 55, pan=0.0, role=0, send=0.32, hp=28, jit=0.004, perc=True, doc="timpani")
inst("cbd", 116, 30, 60, bank=8, pan=0.0, role=-2, send=0.30, hp=28, jit=0.004, perc=True, doc="concert bass drum (bank 8)")
inst("tanggu", 117, 48, 84, pan=-0.1, role=-3, send=0.22, hp=60, jit=0.003, perc=True, doc="tanggu stand-in: melodic tom (tight, flat war drum)")
inst("tanggu2", 117, 48, 84, bank=8, pan=0.1, role=-3, send=0.22, hp=60, jit=0.003, perc=True, doc="tanggu alternative: melodic tom 2")
inst("revcym", 119, 36, 84, pan=0.0, role=-4, send=0.4, hp=250, jit=0.0, doc="reverse cymbal riser (one long note)")
inst("fx_breath", 121, 36, 84, pan=0.0, role=-10, send=0.4, hp=200)
inst("fx_noise", 120, 36, 84, pan=0.0, role=-14, send=0.2, hp=200, jit=0.0)
# ---------------------------------------------------------------- drum kits (channel 9)
inst("kit_std", 0, 35, 81, bank=128, drum=True, pan=0.0, role=-3, send=0.22, hp=35, jit=0.004, perc=True, comp=(-18, 2.0), doc="GM standard kit")
inst("kit_power", 16, 35, 81, bank=128, drum=True, pan=0.0, role=-3, send=0.22, hp=35, jit=0.004, perc=True, comp=(-18, 2.0), doc="power kit (rock)")
inst("kit_orch", 48, 35, 81, bank=128, drum=True, pan=0.0, role=-3, send=0.28, hp=35, jit=0.004, perc=True, doc="orchestra kit (concert bass drum, snare, cymbals, timpani)")
inst("kit_march", 56, 48, 76, bank=128, drum=True, cal=[50, 55, 57, 60], pan=0.0, role=-3, send=0.25, hp=35, jit=0.004, perc=True, doc="marching snare kit: mapped keys 48-60 and 72-76 (snare hits at different pitches/types); probe it")
inst("kit_marchbd", 59, 37, 91, bank=128, drum=True, cal=[37, 49, 61, 73], pan=0.0, role=-3, send=0.25, hp=35, jit=0.004, perc=True, doc="marching bass drums")
inst("kit_marchten", 96, 36, 96, bank=128, drum=True, cal=[36, 43, 48, 60], pan=0.0, role=-3, send=0.25, hp=35, jit=0.004, perc=True, doc="marching tenor drums (tom runs)")
inst("kit_marchcym", 58, 70, 94, bank=128, drum=True, cal=[72, 76, 80, 84], pan=0.0, role=-4, send=0.28, hp=200, jit=0.004, perc=True, doc="marching cymbals")
inst("kit_808", 25, 35, 81, bank=128, drum=True, pan=0.0, role=-4, send=0.15, hp=30, jit=0.003, perc=True, doc="TR-808 kit (sub kick, modern layer)")
inst("kit_elec", 24, 35, 81, bank=128, drum=True, pan=0.0, role=-4, send=0.15, hp=30, jit=0.003, perc=True)

# GM drum notes by name (for kits)
DN = dict(kick=36, kick2=35, snare=38, snare2=40, sidestick=37, clap=39, hat_c=42, hat_p=44, hat_o=46,
          tom_lo=41, tom_flo=43, tom_l=45, tom_lm=47, tom_hm=48, tom_h=50,
          crash=49, crash2=57, ride=51, china=52, splash=55, ridebell=53, tamb=54, cowbell=56, bongo_h=60, bongo_l=61,
          conga_h=63, conga_l=64, timbale_h=65, timbale_l=66, agogo_h=67, agogo_l=68, cabasa=69, maracas=70, claves=75, wood_h=76, wood_l=77,
          triangle=81, bell_tree=84, castanets=85, taiko_big=36)

# preview solo instruments used by tools (play only these in ranges lo..hi)
LAYERS = ("both", "calm", "int")
