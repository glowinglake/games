# DATA & ASSET CONTRACT — caocao-legend

This document is the single source of truth for the two content packs (data + art).
Engine code is written by the Lead; content specialists must not edit outside their scope.

Repo: `/Users/yinyiwang/code/caocao-legend`
Reference research (read these first): `../sosoden-research/01-gameplay.md`, `../sosoden-research/02-story.md`.

Schema types: `src/core/types.ts` (import with `import type { ... } from '../core/types'`).

---

## 1. DATA PACK — `src/data/`

Owner writes ONLY these files:

| File | Export | Content |
|---|---|---|
| `src/data/classes.ts` | `export const CLASSES: ClassDef[]` | All class lines and promotion tiers |
| `src/data/units.ts` | `export const UNITS: UnitDef[]` | Playable roster + demo enemies + key NPCs |
| `src/data/tactics.ts` | `export const TACTICS: TacticDef[]` | Tactic catalogue |
| `src/data/items.ts` | `export const ITEMS: ItemDef[]` | Treasures + shop gear + consumables |
| `src/data/terrain.ts` | `export const TERRAINS: TerrainDef[]` | Terrain table |
| `src/data/index.ts` | lookup helpers | see below |

`src/data/index.ts` must export exactly:

```ts
export * from './classes';
export * from './units';
export * from './tactics';
export * from './items';
export * from './terrain';
export const CLASSES_BY_ID: Record<string, ClassDef>;
export const UNITS_BY_ID: Record<string, UnitDef>;
export const TACTICS_BY_ID: Record<string, TacticDef>;
export const ITEMS_BY_ID: Record<string, ItemDef>;
export const TERRAINS_BY_ID: Record<string, TerrainDef>;
export const TERRAIN_BY_CHAR: Record<string, TerrainDef>;
```

Import types as `import type`. No React, no DOM, no side effects.

### 1.1 classes.ts

Include every class line as separate `ClassDef` entries (one per tier), linked by `lineId`,
e.g. `lineId: 'cavalry'`, tiers 1/2/3 = 轻骑兵 / 重骑兵 / 亲卫队.

Family → tier names (use these ids):

| lineId | family | tier 1 | tier 2 | tier 3 |
|---|---|---|---|---|
| lord | lord | 群雄 | 英雄 | 霸王 |
| infantry | infantry | 轻步兵 | 重步兵 | 近卫兵 |
| cavalry | cavalry | 轻骑兵 | 重骑兵 | 亲卫队 |
| archer | archer | 弓兵 | 弩兵 | 连弩兵 |
| horseArcher | horseArcher | 弓骑兵 | 弩骑兵 | 连弩骑兵 |
| siege | siege | 轻炮车 | 重炮车 | 霹雳车 |
| martial | martial | 武道家 | 拳士 | 拳圣 |
| bandit | bandit | 山贼 | 义贼 | 豪杰 |
| strategist | strategist | 策士 | 参谋 | 军师 |
| taoist | taoist | 道士 | 妖术士 | 幻术士 |
| fengshui | fengshui | 风水士 | 方术士 | 仙术士 |
| horseStrategist | horseStrategist | 骑马策士 | 骑马参谋 | 骑马军师 |
| dancer | dancer | 舞娘 | 舞伎 | 巫女 |
| single-form | xiliang | 西凉骑兵 | | |
| single-form | navy | 海盗 | | |
| single-form | beast | 驯熊师 / 驯虎师 | | |
| single-form | puppet | 木人 / 土偶 | | |
| single-form | supply | 辎重队 / 粮秣队 | | |
| single-form | civilian | 百姓 | | |
| single-form | emperor | 皇帝 | | |
| single-form | wizard | 咒术士 / 仙人 | | |

Numbers (S=4/A=3/B=2/C=1 per level) come from the class table in research §3.1
(52pk `部队属性一览`). Also encode: move, weapon, range (archer min 2, melee 1),
directions (8 for infantry/lord 3rd tier/xiliang, else 4), HP/MP base & growth (research §3.5),
and `tactics` learn lists (level → tacticId) following research §4.

Tag uncertain values in `description` with `（近似）`; do not invent "original" claims.

### 1.2 units.ts

Required for the demo (`source: 'approx'|'demo'` where exact stats unknown):

- 曹操 `cao-cao` — lord line tier per level, Lv3, commander, equip 倚天剑? (use only items that exist)
- 皇甫嵩 `huangfu-song`, 朱儁 `zhu-jun` — ally units for demo (infantry/cavalry, Lv4)
- 张梁 `zhang-liang`, 张宝 `zhang-liang`/`zhang-bao` — enemy bosses (张角? no), 黄巾贼 line
- `huangjin-soldier` — generic 黄巾贼 enemies (Lv3)
- 26 roster entries (research §4.1): 夏侯惇, 曹仁, 夏侯渊, 乐进, 李典, 曹洪, 典韦, 荀彧, 荀攸, 郭嘉, 程昱, 于禁, 刘晔, 许褚, 满宠, 徐晃, 张辽, 貂蝉, 贾诩, 张郃, 曹丕, 司马懿, 庞德, 曹彰, 关羽 (blue-line only), 曹操
  — class from research, join defaults Lv3-6 (`source: 'approx'` where stats unknown).
- Enemy-only key units for later: 吕布, 陈宫, 高顺, 貂蝉(enemy), 董卓, 华雄, 颜良, 文丑, 袁绍, 袁术, 张绣, 胡车儿, 赵云, 刘备, 关羽(enemy), 张飞, 诸葛亮, 周瑜, 黄盖, 韩当, 太史慈, 甘宁, 吕蒙, 陆逊, 孙权, 黄忠, 马超, 魏延, 孟获, 祝融, 张鲁, 马腾, 献帝. Mark `source:'approx'`.

Stats: only use documented values (e.g. 夏侯惇 武力 98, 曹仁 88, 典韦 100) and mark the
rest `approx`. Do not claim 1:1 when guessing.

### 1.3 tactics.ts

Catalogue all 55 tactics from research §4 (MP, range, area, target, accuracy alpha,
damage coefficient C, terrain restrictions, weather restrictions, learn levels are stored
on the class, not here). For four-god tactics set `requiresJade` and `effect.summon`.
For buff/debuff use `effect.stat/amount/turns` (+20% / −30%, 3 turns).

### 1.4 items.ts

- 50 treasures from research §5.5 with effect flags mapped onto `ItemEffect`
  (e.g. 玉玺 → critAlways, 青釭剑 → damageVsCavalry 1.5, 镜铠 → preventRanged,
  赤兔马 → ignoreBlocking, 的卢 → ignoreTerrain, 爪黄飞电 → moveBonus 2, 太平清领道 → cleansePerTurn,
  太平要术 → healMpPerTurn 10, 凤凰羽衣/青囊书 → healHpPerTurn 0.2, 遁甲天书 → copyAdjacentTactic,
  七星剑 → tacticHitBonus 0.15, 白羽扇 → tacticCostMultiplier 0.5, 芭蕉扇 → tacticDamageBonus wind 1.5,
  五火神焰扇 → fire 1.5, 圣者宝剑 → bonus.mp 20, 铁盔 → bonus.hp 45, 诸葛巾 → bonus.mp 45,
  孙子兵法 → expPerTurn 4, 孟德新书 → expMultiplier 1.5, 六韬/三略 → weaponExpPerTurn/armorExpPerTurn 3,
  豆袋 → autoPotion, 雌雄双剑/双鞭 → counterAfterCounter, 青龙偃月刀 → denyCounter,
  蛇矛 → rangeBonus 1 + pierce? (store rangeBonus 1), 方天画戟 → special via effect? use `desc`)
- Common shop gear: 短剑/大剑/钢剑, 短枪/长枪/钢枪, 短弓/大弓/铁弓, 木棍/铜棍/铁棍,
  竹扇/军扇/铁扇, 石制/铜制/铁制宝剑, 木/铜/铁投石车, 皮铠/铜铠/铁铠, 布衣/皮衣/战斗服,
  皮盾/铜盾, 皮盔/铜盔, 皮制马铠/铜制马铠, 布手套/皮手套, 方巾/纶巾. `maxLevel: 3`, bonuses per research §5.2
  (level 1 bonus = listed first value).
- Consumables: 恢复用豆/米/桃, 神秘水/酒, 解毒药/兴奋剂/膏药/止咳药/万能药, 印绶 (kind 'promotion').
- 果子: 武力果/智力果/统率果/敏捷果/好运果/经验果 (`kind:'consumable'`, desc explains +2 stat).

### 1.5 terrain.ts

14 terrains: plain 平原, grass 草原, forest 树林, mountain 山地, wasteland 荒地,
shallow 浅滩, river 大河, bridge 桥梁, city 城内, house 民居, camp 兵营, tower 关隘,
treasure 宝物库, wall 城墙. Use chars: `. , f m w s r b c h p t v #` mapping:
plain `.`, grass `,`, forest `f`, mountain `m`, wasteland `w`, shallow `s`, river `r`,
bridge `b`, city `c`, house `h`, camp `p`, tower `t`, treasure `v`, wall `#`.

Move costs / multipliers from research §2.2. Camp/tower/treasure heal HP+MP per turn.
Wall blocked. `water: true` for shallow/river.

### 1.6 Deliverable checks

- Names must match research docs; Chinese display strings are required.
- Referential integrity: every `classId`, `tacticId`, item id used in units/classes exists.
- When done: run `npx tsc --noEmit` (deps installed by Lead) and fix errors in `src/data/**` only.
- Report counts (classes/units/tactics/items/terrains) and which numbers are approx.

---

## 2. ART PACK — `public/assets/` + `tools/gen-assets.mjs`

All art is **generated procedurally by a Node script** (no external deps, Node built-ins only;
write a minimal PNG encoder with `zlib` + CRC32). Re-run with `npm run assets`.

### 2.1 Tiles — `public/assets/tiles/<terrainId>.png` (32×32, RGBA, transparent allowed)

terrainIds: `plain, grass, forest, mountain, wasteland, shallow, river, bridge, city, house, camp, tower, treasure, wall`

Style: top-down pixel art, 16–24 colour palette, readable at 2× zoom.
- plain: soil/grass tufts; grass: denser green; forest: dark green canopy; mountain: grey rocks;
  wasteland: cracked earth; shallow: pale blue with stones; river: dark blue waves;
  bridge: wood planks; city: grey stone paving; house: tiled roof + wall; camp: tents + banner;
  tower: stone gatehouse; treasure: treasure chest/pile; wall: crenellated stone.
- Deterministic (seeded pseudo-random) so re-running produces identical files.

### 2.2 Units — `public/assets/units/<faction>-<family>/<down|up|left|right>.png` (32×48, RGBA)

factions: `cao`, `enemy`, `ally`.
families: `lord, infantry, cavalry, archer, horseArcher, siege, martial, bandit, strategist, taoist, fengshui, horseStrategist, dancer, xiliang, navy, beast, puppet, supply, civilian, emperor, wizard`.

That is 3 × 21 × 4 = 252 PNGs; generate them programmatically, do not hand-draw.
Each sprite: chibi soldier, feet at bottom centre, 32×48 canvas, 1px dark outline,
team colour armour: cao = steel blue (#4a6fa5), enemy = yellow/ochre (#c8a13a for Yellow Turbans;
use the same enemy palette for all enemies), ally = green (#4f7a4f).
Weapon silhouettes per family: lord sword, infantry sword+shield, cavalry spear, archer bow,
horseArcher bow, siege wooden cart, martial staff, bandit blade, strategist fan, taoist sword,
fengshui sword, horseStrategist fan, dancer ribbons, xiliang spear, navy trident, beast beast-head,
puppet clay figure, supply cart, civilian plain, emperor robe, wizard robe.
4 directions: down = face, up = back/cape, left/right = profile (mirror left).
Optional 2-frame idle is not required.

### 2.3 Extras

- `public/assets/units/contact-sheet.png` — grid of all keys at 2× with labels (for review).
- `public/assets/ASSETS.md` — list of generated keys + how to regenerate.
- `tools/README.md` — script usage.

### 2.4 Checks

- `node tools/gen-assets.mjs` exits 0 and writes all files (verify counts).
- PNGs valid (script prints byte sizes); no external dependencies in `package.json`.

---

## 3. Coordination

- Do not touch files outside your scope (`src/data/**` for data; `public/assets/**`, `tools/**` for art).
- Do not run `pnpm install` (Lead owns it). `node_modules/` should exist before you typecheck.
- Do not start dev servers. Report completion with a short summary + counts.
