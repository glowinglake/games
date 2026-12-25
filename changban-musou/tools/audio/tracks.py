"""Registry of music track ids. Metadata (key, bpm, length) is read from assets/audio/music/manifest.json after a render."""
import json, os
from collections import OrderedDict

HERE = os.path.dirname(os.path.abspath(__file__))
MANIFEST = os.path.join(HERE, "..", "..", "next", "game", "assets", "audio", "music", "manifest.json")

# id: (use, layers, loops)   layers = 2 -> <id>_calm.ogg + <id>_int.ogg, 1 -> <id>.ogg
TRACKS = OrderedDict([
    ("title", ("Title screen", 2, True)),
    ("menu", ("Main menu, campaign map, settings", 1, True)),
    ("hero_select", ("Hero select, weapon select", 1, True)),
    ("briefing", ("Briefing and loading screen", 1, True)),
    ("battle_01", ("Campaign 1 battle: yellow_turban", 2, True)), ("battle_02", ("Campaign 2 battle: hulao_gate", 2, True)),
    ("battle_03", ("Campaign 3 battle: guandu", 2, True)), ("battle_04", ("Campaign 4 battle: changban", 2, True)),
    ("battle_05", ("Campaign 5 battle: red_cliffs", 2, True)), ("battle_06", ("Campaign 6 battle: tong_gate", 2, True)),
    ("battle_07", ("Campaign 7 battle: hefei", 2, True)), ("battle_08", ("Campaign 8 battle: dingjun", 2, True)),
    ("battle_09", ("Campaign 9 battle: yiling", 2, True)), ("battle_10", ("Campaign 10 battle: wuzhang", 2, True)),
    ("boss", ("Boss and duel (switch to it with a campaign event or when a boss officer is near)", 2, True)),
    ("victory", ("Victory (plays once, then results use `results`)", 1, False)),
    ("results", ("Results screen after victory or defeat", 1, True)),
    ("defeat", ("Defeat (plays once)", 1, False)),
    ("motif_wei", ("Wei theme, 20 s. Quoted by Wei battle tracks. Also for Wei hero select and Wei stingers", 1, False)),
    ("motif_shu", ("Shu theme, 20 s. Quoted by Shu battle tracks", 1, False)),
    ("motif_wu", ("Wu theme, 20 s. Quoted by Wu battle tracks", 1, False)),
    ("stinger_musou", ("Musou stinger, 3 s, key neutral", 1, False)),
    ("stinger_officer", ("Officer appears stinger, 4 s, key neutral", 1, False)),
    ("stinger_base", ("Base captured stinger, 5 s", 1, False)),
])


def load_manifest():
    try:
        return json.load(open(MANIFEST))
    except Exception:
        return {}


def doc_table():
    m = load_manifest()
    s = "| id | use | layers | loop | key | bpm | length |\n|---|---|---|---|---|---|---|\n"
    for k, (use, layers, loop) in TRACKS.items():
        e = m.get(k, {})
        s += (f"| `{k}` | {use} | {'calm+intense' if layers == 2 else 'single'} | {'yes' if loop else 'no'} | "
              f"{e.get('key', '-')} | {e.get('bpm', '-')} | {('%d:%02d' % divmod(int(e['dur']), 60)) if 'dur' in e else '-'} |\n")
    return s + "\n"
