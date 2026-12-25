import re, glob, json, collections, itertools
P='/tmp/researcher/parts/'
OUT='/Users/yinyi/changban-musou/docs/'
idx=json.load(open('/Users/yinyi/changban-musou/next/game/data/index.json'))

def split_sources(txt):
    a=txt.find('\n## Sources')
    if a<0: return txt,''
    return txt[:a], txt[a+len('\n## Sources'):]

def strip_part_head(txt):
    return re.sub(r'(?m)^# PART \w+\s*\n','',txt,count=1)

# ---------------- heroes ----------------
hero_parts=[('shu','heroes_shu1'),('shu','heroes_shu2'),('wei','heroes_wei1'),('wei','heroes_wei2'),('wu','heroes_wu1'),('wu','heroes_wu2'),('other','heroes_other')]
heroes={}   # id -> dict
order=[]
bodies=collections.OrderedDict()
sources=[]; seen=set()
for kg,name in hero_parts:
    txt=open(P+name+'.md').read()
    body,src=split_sources(txt)
    body=strip_part_head(body)
    pre=body.split('<!--HERO',1)[0].strip()
    bodies[name]=(kg,pre,body[len(body.split('<!--HERO',1)[0]):])
    for blk in re.split(r'(?m)^(?=<!--HERO )',body)[1:]:
        m=re.match(r'<!--HERO (.*?)-->',blk)
        kv=dict(p.split('=',1) for p in m.group(1).split('|'))
        h=re.search(r'(?m)^## (.+)$',blk).group(1)
        bl=re.search(r'\*\*Body:\*\*\s*(.+)',blk)
        ro=re.search(r'\*\*Role and combat personality:\*\*\s*(.+)',blk)
        kv['heading']=h
        kv['body']=bl.group(1).strip() if bl else ''
        kv['role']=ro.group(1).strip() if ro else ''
        heroes[kv['id']]=kv
    for line in src.strip().split('\n'):
        line=line.strip()
        if not line: continue
        u=re.search(r'https?://\S+',line)
        key=u.group(0).rstrip('.,);') if u else line
        if key in seen: continue
        seen.add(key); sources.append(line)
hero_sources=sources

ids_in_order=[h for k in ('shu','wei','wu','other') for h in idx['heroes'][k]]
assert set(ids_in_order)==set(heroes), set(ids_in_order)^set(heroes)

def short(s,n):
    s=re.sub(r'\s+',' ',s)
    return s if len(s)<=n else s[:n-1].rstrip()+'…'
def esc(s): return s.replace('|','/')
def nm(h):
    m=re.match(r'(.+?) - "(.*?)" \[',heroes[h]['heading'])
    return m.group(1) if m else heroes[h]['heading']
def title(h):
    m=re.search(r'"(.*?)"',heroes[h]['heading']); return m.group(1) if m else ''

# proof
W=[heroes[h]['weapon'] for h in ids_in_order]
R=[heroes[h]['rhythm'] for h in ids_in_order]
E=[heroes[h]['effect'] for h in ids_in_order]
def fam(s):  # weapon family string up to first comma/paren
    return re.split(r'[,(]',s)[0].strip().lower()
assert len({fam(w) for w in W})==36, 'weapon dup'
assert len(set(R))==36 and len(set(E))==36
triples={(fam(heroes[h]['weapon']),heroes[h]['rhythm'],heroes[h]['effect']) for h in ids_in_order}
assert len(triples)==36
# pairwise check: no pair shares weapon AND rhythm AND effect (also report pairs that share element+stance)
share=[(a,b) for a,b in itertools.combinations(ids_in_order[:30],2) if heroes[a]['element']==heroes[b]['element'] and heroes[a]['stance']==heroes[b]['stance']]
elem=collections.Counter(heroes[h]['element'] for h in ids_in_order[:30])
stance=collections.Counter(heroes[h]['stance'] for h in ids_in_order[:30])
women=[h for h in ids_in_order[:30] if heroes[h]['gender']=='f']
moves_total=0
_names=collections.defaultdict(set)
for kg,(k,pre,b) in bodies.items():
    moves_total+=len(re.findall(r'(?m)^\s*[-*] \*\*(L[1-5]|H[1-5]|JL|JH|DA|MU|MF)\b',b))
    for blk in re.split(r'(?m)^(?=<!--HERO )',b)[1:]:
        hid=re.match(r'<!--HERO id=(\w+)',blk).group(1)
        for m in re.finditer(r'(?m)^\s*[-*] \*\*(?:L[1-5]|H[1-5]|JL|JH|DA|MU|MF)\s+([^*]+?)\*\*',blk):
            _names[m.group(1).strip().lower().strip('"')].add(hid)
dups={k:v for k,v in _names.items() if len(v)>1}
assert not dups, dups
assert moves_total==540, moves_total
kingdom_name={'shu':'Shu 蜀','wei':'Wei 魏','wu':'Wu 吳','other':'Enemy-only officers (other)'}

H=[]
H.append('''# HEROES: 30 playable heroes and 6 enemy-only officers (design briefs)

Owner: researcher. Status: complete first version, 2026-12-22. Ids, order, and kingdoms are final and match `next/game/data/index.json`.
Every hero block is a design brief that an author turns into `data/heroes/<id>.json` and `data/weapons/<id>.json` (see ARCHITECTURE sections 4 and 5). Appearance fields feed `tools/blend/hero_factory.py`. Each block has the same fields, so search for `<!--HERO id=<id>` to jump to it.
Facts are labelled [history], [novel] (Romance of the Three Kingdoms, public domain), [opera/folk], or [invented]. All names of moves are original. Game titles were used for principles only (anticipation, hit-stop, coverage, launch and juggle, crowd reaction, rhythm, readable silhouettes), never for names, designs, or weapon concepts.
Zhao Yun is the existing hero: his block records the real numbers of `combo.gd` and the look in `hero.gd`, and adds only L5, DA, MF, and the tier names.
''')
H.append('## 1. Comparison table (no two heroes share weapon, rhythm, and effect)\n')
H.append('| # | id | Name | Sex | Weapon | Stance | Element | Rhythm identity (TIME) | Effect identity (EFFECT) |')
H.append('|---|---|---|---|---|---|---|---|---|')
for i,h in enumerate(ids_in_order,1):
    k=heroes[h]
    H.append(f"| {i} | `{h}` | {esc(nm(h))} ({k['kingdom']}) | {k['gender']} | {esc(k['weapon'])} | {k['stance']} | {k['element']} | {esc(k['rhythm'])} | {esc(k['effect'])} |")
H.append('')
H.append('Rows 1-10 Shu, 11-20 Wei, 21-30 Wu (playable); 31-36 enemy-only officers.\n')
H.append('## 2. Proof of difference (checked by script `/tmp/researcher/build/assemble.py` on the table above)\n')
H.append(f'- 36 distinct weapon families (a weapon string is the text before its first comma or bracket); 36 distinct rhythm tags; 36 distinct effect tags; therefore 36 distinct (weapon, rhythm, effect) triples. A pairwise check of all {36*35//2} pairs finds no pair that shares all three, and no pair that shares even two of them.')
H.append(f'- Elements of the 30 playable heroes: ' + ', '.join(f'{k} {v}' for k,v in sorted(elem.items(), key=lambda x:-x[1]))+'. Stances: '+', '.join(f'{k} {v}' for k,v in sorted(stance.items(), key=lambda x:-x[1]))+'.')
H.append(f'- Pairs of heroes that share element AND stance (allowed, because weapon, rhythm, and effect differ): {len(share)} of 435. They are: '+', '.join(f'{a}/{b}' for a,b in share)+'.')
H.append(f'- Women among the 30 playable heroes: {len(women)} ({", ".join(women)}). Kingdom split: Shu {len(idx["heroes"]["shu"])}, Wei {len(idx["heroes"]["wei"])}, Wu {len(idx["heroes"]["wu"])}. Ages run from about 22 (xiao_qiao, sun_shangxiang) to the 60s (huang_zhong, huang_gai); bodies from small and quick (xiao_qiao, h0.93) to giants (meng_huo h1.20, xu_chu h1.18).')
H.append(f'- Every hero has the 15 required moves (L1-L5, H1-H5, JL, JH, DA, MU, MF): {moves_total} move lines in total (36 x 15 = 540). Move names are unique across all 36 heroes (script check).')
H.append('')
H.append('### 2.1 Coverage of rhythms and styles\n')
H.append('| Style | Heroes (what makes it distinct) |')
H.append('|---|---|')
cov=[
('Slow and heavy','guan_yu (3-count waltz, long arcs), xu_huang (long-short-long vertical chops), meng_huo (slam and aftershock), dong_zhuo (enemy)'),
('Flurry','sun_ce (8-hit accelerando), zhen_ji (6-step 0.2 s dance), liu_bei (left-right pairs), zhao_yun (H3 four-hit flurry)'),
('Single-hit precision','huang_zhong (hold-draw 0.9 s, one piercing shot)'),
('Charge-up','zhang_fei (hold H, 3 roar stages, thunder thrust)'),
('Spinning','xiahou_dun (orbiting chain hammer), zhen_ji (pirouette), zhao_yun (MU spin), da_qiao (parasol twirl)'),
('Mounted-style charges on foot','ma_chao (straight piercing lines, pole-vault), zhang_liao (assault wedge: hook, smash, ring-burst), yan_liang (enemy charger)'),
('Kicks and grapples','xu_chu (grab, throw, belly bump, kicks), gan_ning (kick lights 2 and 4, claw pull then kick)'),
('Projectiles','huang_zhong (arrows), huang_yueying (bolt volleys), zhurong (knives out and back), dian_wei (returning halberds), cai_wenji (sound waves), zhang_jiao (talismans, enemy)'),
('Traps and marks','huang_yueying (physical traps, decoy), sima_yi (marks that detonate in a chain)'),
('Summoned wind or fire','zhuge_liang (wind and fire events), zhou_yu (flame lines), huang_gai (keg blasts), lu_xun (ink strokes that burst into flame)'),
('Dancing and fluid movement','zhen_ji (water sleeves), da_qiao (parasol open-close), xiao_qiao (blink triplets, skating slide), sun_shangxiang (whip-roll acrobatics)'),
('Pull and hook','taishi_ci (odd hits pull in), gan_ning (claw), zhang_liao (hook-pull stage)'),
('Guard, brace, counter','cao_ren (brace and auto-counter, shield wall), dian_wei (super armor gate-holder), liu_bei (counter stance), da_qiao (deflect)'),
('Delayed and echo hits','cao_cao (afterimage re-cut 0.25 s later), zhou_yu (ignition 0.6 s later), sima_yi (1.2 s mark), huang_gai (0.5 s blast)'),
]
for a,b in cov: H.append(f'| {a} | {b} |')
H.append('')
H.append('### 2.2 Roles and bodies at a glance\n')
H.append('| id | Title | Body (from the brief) |')
H.append('|---|---|---|')
for h in ids_in_order:
    H.append(f"| `{h}` | {esc(title(h))} | {esc(short(heroes[h]['body'],170))} |")
H.append('')
H.append('## 3. Research notes\n')
H.append('''**Which figures players love.** No large, formal fan poll for Three Kingdoms characters exists online. Informal lists, forum threads, and small polls name the same core: Guan Yu, Zhao Yun, Zhuge Liang, Zhang Fei, Lu Bu, Cao Cao, with Zhou Yu, Sima Yi, Ma Chao, and Sun Shangxiang close behind. A Chinese-forum poll gave Cao Cao the most votes; one list ranks Guan Yu first; a Koei fan survey reportedly ranked Zhao Yun first. Treat all of it as soft evidence. The roster therefore holds all of these figures, gives every kingdom a strong cast, and adds figures that fans love for one scene (Huang Zhong and Mount Dingjun, Xu Chu stripped for the duel with Ma Chao, Dian Wei at the Wancheng gate, Zhang Liao with 800 men, Huang Gai and the Bitter Ruse, Lu Xun and the Yiling fire, Cai Wenji and the Jiaowei zither). Lu Bu is enemy-only by the lead's order; he is the hardest boss.

**Weapons: history, novel, tradition.** Many famous weapons are not Han history. The guandao is a later type and the Green Dragon Crescent Blade comes from the novel and the stage. The Serpent Spear and the Qinggang Sword are from the novel. Liu Bei's `shuang gu jian` is a novel term that can mean two swords or one forked sword; the twin reading is an invented choice. Dian Wei's pair of short halberds and his throwing at Puyang are in the Sanguozhi; Huang Gai's iron whip is in the novel (chapter 5); the Jiaowei zither belongs to Cai Yong (her father) in the history and folk tale, and giving it to her as a weapon is invented. Where a weapon is only plausible (flying hammer, three-section staff, parasol, belt sword), the brief says [invented] or [opera/folk] and ties it to a trait of the person. Read the label inside each brief; it is the authority.

**What makes strikes in one-against-many action feel good (principles only).** (1) Anticipation: a readable wind-up of 0.08-0.18 s for lights and 0.2-0.4 s for heavies. (2) Hit-stop: short freezes on contact. Sources suggest about 35 ms for a light hit, 70 ms for a heavy hit, and 90 ms for a critical or finisher; above about 120 ms it reads as a dropped frame and makes fast combat feel gluey; local freeze (attacker and target only) is safer than a global one. The briefs use 0.03-0.05 s for lights, 0.07-0.12 s for heavies, up to 0.15 s for finishers (the present game uses 0.035-0.12). (3) Coverage: lights cover a frontal arc, spins a circle, finishers a big ring, so the player always clears the space around the hero. (4) Launch and juggle: some heavies launch so that air moves can follow and ground slams end the juggle. (5) Crowd reaction: soldiers are weak space-holders and officers are the real threat; knock-back direction must be clear so crowds read as bowling lines. (6) Rhythm: a combo has an arc (opener, builder, spacer, accent, finisher) and each hero has one recognisable beat. (7) Readable silhouettes and trail colours so that moves and heroes can be told apart in a crowd. (8) Telegraphs for big enemy attacks (rings, red afterimages) so that the player can step away. The genre analyses found are critic and fan pieces, not developer post-mortems, so these are design principles, not measured rules.
''')
H.append('## 4. Notation\n')
H.append('''Each part below starts with its own notation block (written by the author of that part); read it first. Common meaning: `dur` = length of the move (s); first hit and `cancel` = times from the button press (s); `arc R/H` = arc of range R m and half-angle H degrees (180 = full circle); `stop` = hit-stop (s); `knock` and `launch` use the unit scale of the ARCHITECTURE example (knock 3.0 = a light shove).
**Lunge units differ by part.** In the Shu part 1 block (zhao_yun, guan_yu, zhang_fei, zhuge_liang, ma_chao) `lunge` is a forward SPEED in m/s as in `combo.gd`. In all other parts `lunge` is the TOTAL forward travel in METRES; the author converts it with speed = metres / (time of the last hit), or uses the optional `lunge_t` window that the Ma Chao brief proposes.
Fallbacks: a delayed hit ("event", "mark", "ignition") can be built as an `orb` projectile with speed 0, a given life, radius, and dmg when the engine has no ground-anchored delayed hit.
Boss stats of the enemy-only officers are multipliers of the base 100 HP and are stated in their blocks.
''')
for kg in ('shu','wei','wu','other'):
    H.append(f'\n---\n\n# {kingdom_name[kg]}\n')
    for name,(k,pre,body) in bodies.items():
        if k!=kg: continue
        if pre.strip():
            H.append(f'> Notation for the heroes below ({name}):\n')
            H.append('\n'.join('> '+l if l.strip() else '>' for l in pre.split('\n')))
            H.append('')
        H.append(body.strip())
        H.append('')
H.append('\n---\n\n## Sources\n')
H.append('Research for the notes in section 3 (popularity and game feel). The popularity sources are informal; the game-feel pages are general guides.\n')
H.append('''- https://www.webnovel.com/ask/q334480966327341 - Q&A ranking of the top Three Kingdoms generals (informal; two lists disagree on the order of Guan Yu, Zhang Fei, Lu Bu, Zhao Yun).
- https://mytour.vn/en/blog/bai-viet/top-10-most-popular-characters-in-romance-of-the-three-kingdoms-mytour.html - listicle of beloved characters (Zhuge Liang first; informal).
- https://www.chinese-forums.com/forums/topic/19142-historical-figures-from-the-three-kingdoms-period/ - small forum poll (Cao Cao most votes; tiny sample).
- https://koei.fandom.com/wiki/Zhao_Yun - fan wiki note that Zhao Yun placed first in Koei popularity polls (fan polls of one game series, not a general survey).
- https://sharik.fr/game-feel/blog/en/hit-stop-game-feel/ - hit-stop guide (light, heavy, critical durations; local versus global freeze).
- https://gamedesign.gg/glossary/hit-stop/ - hit-stop glossary (frame counts: a few frames for light hits, many for greatsword hits).
- https://critpoints.net/2017/05/17/hitstophitfreezehitlaghitpausehitshit/ - essay on hit-stop, hit-freeze, hit-lag (purpose: signal that a hit landed and add weight).
- https://amostagreeablepastime.com/2011/08/02/crowd-combat-the-exploration-of-an-epic-genre/ - critic essay on crowd-combat structure (the musou loop, peons versus officers).
- https://www.rollingstone.com/culture/rs-gaming/musou-dynasty-warriors-explained-1235238935/ - overview of the musou genre.
- https://techraptor.net/gaming/features/omega-force-refining-musou-genre - feature on how the genre is being refined.
''')
H.append('Research for the heroes and enemy officers (merged and de-duplicated from the seven hero authors; each line says what the page supported):\n')
H.append('\n'.join(hero_sources))
H.append('')
open(OUT+'HEROES.md','w').write('\n'.join(H))
print('HEROES.md lines',len('\n'.join(H).split('\n')),'chars',len('\n'.join(H)),'moves',moves_total,'sources',len(hero_sources))
print('share pairs',share)

# ---------------- campaigns ----------------
cparts=['campaigns_1_2','campaigns_3_4','campaigns_5_6','campaigns_7_8','campaigns_9_10']
cbodies=[];csrc=[];cseen=set();cpre=[];titles={}
for name in cparts:
    txt=open(P+name+'.md').read()
    body,src=split_sources(txt)
    body=strip_part_head(body)
    first=re.search(r'(?m)^## \d+\. ',body).start()
    pre=body[:first].strip(); cpre.append((name,pre))
    cbodies.append(body[first:].strip())
    for m in re.finditer(r'(?m)^## (\d+)\. (.*?) \[(\w+)\]\s*$',body): titles[m.group(3)]=(int(m.group(1)),m.group(2))
    for line in src.strip().split('\n'):
        line=line.strip()
        if not line: continue
        u=re.search(r'https?://\S+',line); key=u.group(0).rstrip('.,);') if u else line
        if key in cseen: continue
        cseen.add(key); csrc.append(line)
rows=[
('yellow_turban','184, summer','marsh','night, west gale, clear then storm','wei, cao_cao','Windward fire attack on the reed camps (fire spreads with the wind, creeks stop it), then capture storm altars','1'),
('hulao_gate','190, early spring','fortress','misty dawn, fog','shu, guan_yu','Gate ram and siege ladders, Hua Xiong duel, then the Three-Hero Duel with Lu Bu (allies tag in)','2'),
('guandu','200, autumn (10th month)','autumn_plateau','pre-dawn to sunrise, cold fog','wei, cao_cao','Night raid in disguise: alert meter, burn five granaries at Wuchao','3'),
('changban','208, autumn','plains','dusk, embers, smoke','shu, zhao_yun','Search and rescue of Lady Mi and A-Dou (carry mechanic), break out, hold the bridge with Zhang Fei','4'),
('red_cliffs','208, winter solstice','river_night','night, south-east wind arrives','wu, huang_gai','Chained fleet of walkable decks: fire ships and winches, fire spreads along the chains','5'),
('tong_gate','211, late autumn','snow','overcast noon, first snow, grey','wei, xu_chu','Build and hold the frozen sand fort, bare-hand duel, escape by boat under cavalry charges','6'),
('hefei','215, late summer','castle_town','dawn, heavy rain','wei, zhang_liao','800 chargers: break through to the banner in a time limit with a reserve counter, then hold the ford and the broken bridge','7'),
('dingjun','219, spring (1st month)','mountain','clear bright afternoon, wind','shu, huang_zhong','Ambush on signal: hold the plateau until the red flag drops, then a downhill charge with speed and damage bonus','8'),
('yiling','222, summer','forest_fire','hazy noon to red dusk, embers, ash','wu, lu_xun','Linked wooden camps burn: escort torch teams, wind-driven fire chain, Shu morale bar','9'),
('wuzhang','234, autumn','canyon','dusk to stormy night, then rain','shu, zhuge_liang','Valley fire trap on Sima Yi, then rain ruins it and the player must survive; epilogue with the wooden statue','10'),
]
C=[]
C.append('''# CAMPAIGNS: 10 campaigns on 10 different maps (design briefs)

Owner: researcher. Status: complete first version, 2026-12-22. Campaign ids and order are final and match `next/game/data/index.json`. Difficulty rises from 1 to 10 in the order given.
Each block is a brief that a campaign author turns into `data/campaigns/<id>.json` (ARCHITECTURE section 6). Coordinates are `[x, z]` in metres with the origin at the map centre, x east, z south; yaw 0 faces +Z (south). Facts are labelled [history] or [novel]; the "Game changes" list in each block says what the game dramatizes and why.
Every campaign has its own map theme, time of day, weather, and unique mechanic. The mechanics need engine and AI support; the section "Engine requests" lists every "Engine request" and each block states a fallback that uses only the closed event lists of ARCHITECTURE section 6.
''')
C.append('## Overview\n')
C.append('| # | id | Title | Year, season | Map theme | Time and weather | Kingdom, default hero | Unique mechanic | Difficulty |')
C.append('|---|---|---|---|---|---|---|---|---|')
for i,(cid,y,th,tw,kd,mech,d) in enumerate(rows,1):
    t=titles[cid][1]
    C.append(f'| {i} | `{cid}` | {esc(t)} | {y} | {th} | {tw} | {kd} | {mech} | {d} |')
C.append('')
C.append('''### Progression and unlock plan

- Starting heroes: zhao_yun (Shu), cao_cao (Wei), sun_ce (Wu). A campaign's `default_heroes` are always selectable in that campaign, even if still locked.
- Each campaign unlocks 3 heroes (`rewards.unlock_heroes`) and the next campaign (`rewards.unlock_campaigns`). 27 unlocks plus 3 starters cover all 30 heroes.

| Campaign | Unlocks heroes | Unlocks campaign |
|---|---|---|
| yellow_turban | guan_yu, zhang_fei, liu_bei | hulao_gate |
| hulao_gate | xiahou_dun, zhang_liao, huang_gai | guandu |
| guandu | xu_chu, xu_huang, dian_wei | changban |
| changban | zhuge_liang, huang_zhong, cai_wenji | red_cliffs |
| red_cliffs | zhou_yu, gan_ning, xiao_qiao | tong_gate |
| tong_gate | ma_chao, sima_yi, zhen_ji | hefei |
| hefei | sun_quan, sun_shangxiang, cao_ren | dingjun |
| dingjun | huang_yueying, taishi_ci, da_qiao | yiling |
| yiling | lu_xun, zhurong, meng_huo | wuzhang |
| wuzhang | none (ending, all free-battle options) | none |

### Difficulty curve

Enemy soldiers on the map and officer level both rise, and each campaign adds one new threat that the earlier one taught: fire (1), duels and gates (2), stealth and timers (3), escort and protection (4), fire on a network (5), cavalry charges and building (6), time limit and reserve (7), signal timing and terrain bonus (8), fire chain with morale (9), a trap that fails and a boss who cannot be killed (10). Officer levels run from about 1.0 (campaign 1) to about 2.2 (campaign 10); see the Difficulty notes of each block.

### Enemy-only officers in campaigns

lu_bu, hua_xiong, dong_zhuo in hulao_gate; zhang_jiao in yellow_turban; yan_liang and yuan_shao in guandu. All other opponents are generic officers or playable heroes on the enemy side (ma_chao in tong_gate, cao_cao in red_cliffs, sun_quan and gan_ning in hefei, liu_bei in yiling, sima_yi in wuzhang).
''')
C.append('## Conventions of the authors\n')
for name,pre in cpre:
    C.append(f'> Conventions in {name}:\n')
    C.append('\n'.join('> '+l if l.strip() else '>' for l in pre.split('\n')))
    C.append('')
C.append('## Engine requests (summary; details and fallbacks are in each block)\n')
C.append('''| Campaign | Request |
|---|---|
| yellow_turban | `fire_attack` simulation on named `dry_reed` fields (wind vector, spread per direction, burn time, damage, panic AI, credit to player); officer `shield {until: objective}`; `spawn_officer.skip_if_player`; `when.cond` and `id_prefix`; ally retreat and return rule |
| hulao_gate | `open_gate` styles (door, ram, ladder) with wall ids and named soldier groups; tag rotation (`retreat` with protect and return, `morale` heal and gauge and waver); officer `defeat_style: withdraw` and cosmetic `elevation` |
| guandu | `stealth` and `alert` system (disguise, alert meter, checkpoints, HUD bar); `light` event (sun and fog blend); `timer` with HUD countdown; objective `progress` |
| changban | `carry` (A-Dou as a pseudo ally on the player's chest with shared damage); `buff`; `light`; `reach` objective `hint_radius` and `reveal` |
| red_cliffs | `map.decks` and `map.links` (walkable deck network over water), `fire_attack` with `network: true`, objective type `burn`, `delay` on every do-action |
| tong_gate | `build_site` bases and `raise_wall`; soldier kind `rider` (charge lines, trample, dismount); do-action `duel`; `delay` |
| hefei | `ally_reserve` counter and `reserve_empty` lose type; `retreat` with `leap` and `counts_as_defeated`; officer `min_hp_pct` |
| dingjun | `map.zones` (plateau and slope with downhill speed and damage modifiers); `buff` (signal); soldier `squad` ids; `enter` on named zones |
| yiling | base-linked `fire_attack` with wind-driven chain and morale bar; `escort` route and torch soldiers; `grant` (hp and gauge); `weather` params and `survive.area` |
| wuzhang | officer `goal` and `hp_floor`; `reach.who` and `enter.who` for officers; lose entries with `from` and `until`; `fire_attack` ignition and blasts; `weather` slick; camera `cinematic` and `fade`; result screen waits for running do-entries |

The engine owner and the ai owner decide which requests to build. Where a request is refused the block's fallback applies (most blocks state one; read the block).
''')
C.append('---\n')
C.append('\n\n---\n\n'.join(cbodies))
C.append('\n\n---\n\n## Sources\n')
C.append('Merged and de-duplicated from the five campaign authors. Each line says what the page supported.\n')
C.append('\n'.join(csrc))
C.append('')
open(OUT+'CAMPAIGNS.md','w').write('\n'.join(C))
print('CAMPAIGNS.md chars',len('\n'.join(C)),'sources',len(csrc))
