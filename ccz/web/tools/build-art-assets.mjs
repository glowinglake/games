#!/usr/bin/env node
/**
 * Build processed game-ready art assets from high-resolution painted masters
 * using sharp:
 *   - Title & Prologue key art (1600x900 JPG)
 *   - 27 historical character portraits (256x256 JPG)
 *   - 6 mathematically seamless world-space ground textures (384x384 JPG)
 *   - 10 chroma-keyed, spill-defringed 2.5D terrain & architecture props (160x160 RGBA PNG)
 *   - 18 bespoke chroma-keyed, spill-defringed realistic unit miniatures (160x184 RGBA PNG)
 */
import fs from 'node:fs';
import path from 'node:path';
import sharp from 'sharp';

const BRAIN_DIR =
  process.env.ART_SRC_DIR ||
  '/Users/yinyiwang/.gemini/antigravity/brain/b452eafa-1dd7-4143-a9cb-fb821208b4c5';
const OUT_DIR = path.resolve(import.meta.dirname, '..', 'public', 'assets');

const SOURCES = {
  titleKeyart: 'title_keyart_1797400878849.jpg',
  prologueBg: 'prologue_bg_1797400872728.jpg',
  portraitsWei: 'portraits_wei_1797400876158.jpg',
  portraitsAllies: 'portraits_allies_1797400879896.jpg',
  portraitsEnemies: 'portraits_enemies_1797400881995.jpg',
  groundPlain: 'terrain_plain_1797400955259.jpg',
  groundGrass: 'grass_steppe_meadow_tile_1797400969911.jpg',
  groundWasteland: 'wasteland_terrain_tile_v2_1797400998915.jpg',
  groundCity: 'fortress_courtyard_flagstones_tile_v2_1797400997142.jpg',
  groundRiver: 'deep_river_water_tile_1797400959515.jpg',
  groundShallow: 'shallow_river_ford_tile_v3_1797401014532.jpg',
  propsNature: 'three_kingdoms_terrain_props_2x2_v2_1797400982224.jpg',
  propsArch: 'three_kingdoms_architectural_prop_sheet_v2_1797401002912.jpg',
  unitsWei: 'wei_faction_sprite_sheet_1797401100012.jpg',
  unitsWeiUp: 'wei_faction_sprite_sheet_back_view_v3_1797406083035.jpg',
  unitsWeiDown: 'wei_faction_front_sprite_sheet_1797406012482.jpg',
  unitsEnemy: 'three_kingdoms_enemy_sprites_1797401099019.jpg',
  unitsEnemyUp: 'three_kingdoms_enemy_sprites_back_view_1797406009480.jpg',
  unitsEnemyDown: 'three_kingdoms_enemy_sprites_front_v2_1797406036370.jpg',
  unitsAllyExtra: 'three_kingdoms_allied_sprites_sheet_1797401098840.jpg',
  unitsAllyExtraUp: 'three_kingdoms_allied_sprites_back_sheet_v3_1797406077364.jpg',
  unitsAllyExtraDown: 'three_kingdoms_allied_sprites_front_sheet_v3_1797406084426.jpg',
  warTentBg: 'three_kingdoms_command_tent_backdrop_v2_1797404036926.jpg',
  victoryHallBg: 'three_kingdoms_victory_hall_bg_v2_1797404033244.jpg',
  iconSheet: 'three_kingdoms_icon_sheet_1797403996007.jpg',
  mapYingchuan: 'yingchuan_battlefield_v3_1797404052655.jpg',
  mapSishui: 'sishui_pass_battlefield_v2_1797403975977.jpg',
  mapHulao: 'hulao_pass_battlefield_final_1797404001469.jpg',
  mapDongzhuo: 'dongzhuo_chase_battlefield_final_1797404019088.jpg',
  mapQingzhou: 'qingzhou_battlefield_map_final_1797404012003.jpg',
  mapXuzhou: 'xuzhou_battlefield_v2_1797403988429.jpg',
};

function srcPath(key) {
  return path.join(BRAIN_DIR, SOURCES[key]);
}

function ensureDir(dir) {
  fs.mkdirSync(dir, { recursive: true });
}

function chromaKeyMagenta(rgba, width, height) {
  const total = width * height;
  const bg = new Uint8Array(total);
  const queue = new Int32Array(total);
  let head = 0;
  let tail = 0;

  const isMagentaCore = (idx) => {
    const p = idx * 4;
    const r = rgba[p];
    const g = rgba[p + 1];
    const b = rgba[p + 2];
    const m = Math.min(r, b) - g;
    return m > 50 && r > 118 && b > 118;
  };

  const enqueue = (idx) => {
    if (bg[idx]) return;
    if (isMagentaCore(idx)) {
      bg[idx] = 1;
      queue[tail++] = idx;
    }
  };

  for (let x = 0; x < width; x++) {
    enqueue(x);
    enqueue((height - 1) * width + x);
  }
  for (let y = 0; y < height; y++) {
    enqueue(y * width);
    enqueue(y * width + (width - 1));
  }

  while (head < tail) {
    const cur = queue[head++];
    const x = cur % width;
    const y = (cur - x) / width;
    if (x > 0) enqueue(cur - 1);
    if (x + 1 < width) enqueue(cur + 1);
    if (y > 0) enqueue(cur - width);
    if (y + 1 < height) enqueue(cur + width);
  }

  // Catch enclosed magenta holes (between horse legs, bowstring, palisade stakes, bridge railings)
  for (let i = 0; i < total; i++) {
    if (bg[i]) continue;
    const p = i * 4;
    const r = rgba[p];
    const g = rgba[p + 1];
    const b = rgba[p + 2];
    const m = Math.min(r, b) - g;
    if (m > 56 && r > 130 && b > 130 && Math.abs(r - b) < 55) {
      bg[i] = 1;
    }
  }

  const dist = new Uint8Array(total);
  dist.fill(255);
  for (let i = 0; i < total; i++) {
    if (bg[i]) dist[i] = 0;
  }
  for (let pass = 1; pass <= 3; pass++) {
    for (let y = 0; y < height; y++) {
      for (let x = 0; x < width; x++) {
        const i = y * width + x;
        if (dist[i] !== 255) continue;
        let near = false;
        if (x > 0 && dist[i - 1] === pass - 1) near = true;
        else if (x + 1 < width && dist[i + 1] === pass - 1) near = true;
        else if (y > 0 && dist[i - width] === pass - 1) near = true;
        else if (y + 1 < height && dist[i + width] === pass - 1) near = true;
        if (near) dist[i] = pass;
      }
    }
  }

  for (let i = 0; i < total; i++) {
    const p = i * 4;
    if (bg[i]) {
      rgba[p] = rgba[p + 1] = rgba[p + 2] = rgba[p + 3] = 0;
      continue;
    }
    const d = dist[i];
    if (d <= 3) {
      const r = rgba[p];
      const g = rgba[p + 1];
      const b = rgba[p + 2];
      const m = Math.min(r, b) - g;
      if (d === 1 && m > 20) {
        const alpha = Math.max(0, Math.min(1, 1 - (m - 12) / 68));
        if (alpha < 0.1) {
          rgba[p] = rgba[p + 1] = rgba[p + 2] = rgba[p + 3] = 0;
        } else {
          const spill = Math.max(0, m - 4);
          rgba[p] = Math.max(0, Math.min(255, Math.round(r - spill * 0.9)));
          rgba[p + 2] = Math.max(0, Math.min(255, Math.round(b - spill * 0.9)));
          rgba[p + 3] = Math.round(alpha * 255);
        }
      } else if (m > 8) {
        const strength = d === 1 ? 0.95 : d === 2 ? 0.7 : 0.4;
        const spill = (m - 4) * strength;
        rgba[p] = Math.max(0, Math.min(255, Math.round(r - spill)));
        rgba[p + 2] = Math.max(0, Math.min(255, Math.round(b - spill)));
      }
    }
  }

  let minX = width;
  let minY = height;
  let maxX = -1;
  let maxY = -1;
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      if (rgba[(y * width + x) * 4 + 3] > 20) {
        if (x < minX) minX = x;
        if (x > maxX) maxX = x;
        if (y < minY) minY = y;
        if (y > maxY) maxY = y;
      }
    }
  }
  return { minX, minY, maxX, maxY };
}

async function extractCutout(
  sheetFile,
  cols,
  rows,
  col,
  row,
  { outW, outH, maxW, maxH, bottomPad = 10 },
) {
  const meta = await sharp(sheetFile).metadata();
  const cellW = Math.floor(meta.width / cols);
  const cellH = Math.floor(meta.height / rows);
  const inset = 4;
  const left = col * cellW + inset;
  const top = row * cellH + inset;
  const width = cellW - inset * 2;
  const height = cellH - inset * 2;

  const { data, info } = await sharp(sheetFile)
    .extract({ left, top, width, height })
    .ensureAlpha()
    .raw()
    .toBuffer({ resolveWithObject: true });

  const rgba = new Uint8Array(data);
  const box = chromaKeyMagenta(rgba, info.width, info.height);
  if (box.maxX < box.minX || box.maxY < box.minY) {
    throw new Error(`Empty cutout at (${col},${row}) in ${sheetFile}`);
  }

  const cropW = box.maxX - box.minX + 1;
  const cropH = box.maxY - box.minY + 1;

  const trimmed = sharp(Buffer.from(rgba), {
    raw: { width: info.width, height: info.height, channels: 4 },
  }).extract({ left: box.minX, top: box.minY, width: cropW, height: cropH });

  const scale = Math.min(maxW / cropW, maxH / cropH);
  const targetW = Math.max(1, Math.round(cropW * scale));
  const targetH = Math.max(1, Math.round(cropH * scale));
  const resizedBuf = await trimmed
    .resize(targetW, targetH, { kernel: 'lanczos3' })
    .png()
    .toBuffer();

  const posX = Math.round((outW - targetW) / 2);
  const posY = Math.max(0, Math.min(outH - targetH, outH - bottomPad - targetH));

  return sharp({
    create: { width: outW, height: outH, channels: 4, background: { r: 0, g: 0, b: 0, alpha: 0 } },
  })
    .composite([{ input: resizedBuf, left: posX, top: posY }])
    .png({ compressionLevel: 9 })
    .toBuffer();
}

async function buildSeamlessGround(inputFile, outputFile, size = 384, cropHalf = false) {
  const meta = await sharp(inputFile).metadata();
  let pipe = sharp(inputFile);
  if (cropHalf) {
    const half = Math.floor(Math.min(meta.width, meta.height) / 2);
    pipe = pipe.extract({ left: 0, top: 0, width: half, height: half });
  }
  const { data } = await pipe
    .resize(size, size, { kernel: 'lanczos3' })
    .removeAlpha()
    .raw()
    .toBuffer({ resolveWithObject: true });

  const out = Buffer.alloc(size * size * 3);
  const half = size >> 1;

  for (let y = 0; y < size; y++) {
    const wy = 0.5 - 0.5 * Math.cos((2 * Math.PI * y) / size);
    const sy = (y + half) % size;
    for (let x = 0; x < size; x++) {
      const wx = 0.5 - 0.5 * Math.cos((2 * Math.PI * x) / size);
      const sx = (x + half) % size;
      const wOrig = wx * wy;
      const wShift = 1 - wOrig;
      const iOrig = (y * size + x) * 3;
      const iShift = (sy * size + sx) * 3;
      out[iOrig] = Math.round(data[iOrig] * wOrig + data[iShift] * wShift);
      out[iOrig + 1] = Math.round(data[iOrig + 1] * wOrig + data[iShift + 1] * wShift);
      out[iOrig + 2] = Math.round(data[iOrig + 2] * wOrig + data[iShift + 2] * wShift);
    }
  }

  await sharp(out, { raw: { width: size, height: size, channels: 3 } })
    .jpeg({ quality: 90, mozjpeg: true })
    .toFile(outputFile);
}

async function main() {
  console.log('Building original Three Kingdoms art assets...');
  ensureDir(OUT_DIR);
  ensureDir(path.join(OUT_DIR, 'portraits'));
  ensureDir(path.join(OUT_DIR, 'tiles'));
  ensureDir(path.join(OUT_DIR, 'units'));
  ensureDir(path.join(OUT_DIR, 'maps'));
  ensureDir(path.join(OUT_DIR, 'icons'));

  // Clean units & tiles before writing
  for (const dir of ['units', 'tiles']) {
    for (const entry of fs.readdirSync(path.join(OUT_DIR, dir))) {
      fs.rmSync(path.join(OUT_DIR, dir, entry), { recursive: true, force: true });
    }
  }

  // 1. Title & Prologue Key Art
  await sharp(srcPath('titleKeyart'))
    .resize(1600, 900, { fit: 'cover', kernel: 'lanczos3' })
    .jpeg({ quality: 90, mozjpeg: true })
    .toFile(path.join(OUT_DIR, 'title-keyart.jpg'));

  await sharp(srcPath('prologueBg'))
    .resize(1600, 900, { fit: 'cover', kernel: 'lanczos3' })
    .jpeg({ quality: 90, mozjpeg: true })
    .toFile(path.join(OUT_DIR, 'prologue-bg.jpg'));

  await sharp(srcPath('warTentBg'))
    .resize(1600, 900, { fit: 'cover', kernel: 'lanczos3' })
    .jpeg({ quality: 88, mozjpeg: true })
    .toFile(path.join(OUT_DIR, 'war-tent-bg.jpg'));

  await sharp(srcPath('victoryHallBg'))
    .resize(1600, 900, { fit: 'cover', kernel: 'lanczos3' })
    .jpeg({ quality: 88, mozjpeg: true })
    .toFile(path.join(OUT_DIR, 'victory-hall-bg.jpg'));

  // 1b. Whole-Stage Overhead Painted Battlefield Maps (HM-style, exact 1152x832 = 18x13 grid)
  const stageMaps = [
    ['mapYingchuan', 'yingchuan'],
    ['mapSishui', 'sishui'],
    ['mapHulao', 'hulao'],
    ['mapDongzhuo', 'dongzhuo-chase'],
    ['mapQingzhou', 'qingzhou'],
    ['mapXuzhou', 'xuzhou'],
  ];
  for (const [srcKey, stageId] of stageMaps) {
    await sharp(srcPath(srcKey))
      .resize(1152, 832, { fit: 'fill', kernel: 'lanczos3' })
      .jpeg({ quality: 90, mozjpeg: true })
      .toFile(path.join(OUT_DIR, 'maps', `${stageId}.jpg`));
  }

  // 1c. 16 Painted Equipment & Tactic Icons (4x4 -> 96x96)
  const iconIds = [
    'sword', 'spear', 'bow', 'fan',
    'armor', 'robe', 'accessory', 'seal',
    'consumable', 'fruit', 'treasure', 'scroll',
    'fire', 'water', 'wind', 'heal',
  ];
  const iconFile = srcPath('iconSheet');
  const iconMeta = await sharp(iconFile).metadata();
  const icw = Math.floor(iconMeta.width / 4);
  const ich = Math.floor(iconMeta.height / 4);
  for (let idx = 0; idx < iconIds.length; idx++) {
    const col = idx % 4;
    const row = Math.floor(idx / 4);
    await sharp(iconFile)
      .extract({
        left: col * icw + 4,
        top: row * ich + 4,
        width: icw - 8,
        height: ich - 8,
      })
      .resize(96, 96, { kernel: 'lanczos3' })
      .jpeg({ quality: 90, mozjpeg: true })
      .toFile(path.join(OUT_DIR, 'icons', `${iconIds[idx]}.jpg`));
  }

  // 2. 27 Character Portraits
  const portraitSheets = [
    {
      key: 'portraitsWei',
      ids: [
        'cao-cao', 'xiahou-dun', 'xiahou-yuan',
        'cao-ren', 'cao-hong', 'yue-jin',
        'li-dian', 'dian-wei', 'xun-yu',
      ],
    },
    {
      key: 'portraitsAllies',
      ids: [
        'xu-shao', 'huangfu-song', 'zhu-jun',
        'sun-jian', 'liu-bei', 'guan-yu',
        'zhang-fei', 'soldier-han', 'soldier-wei',
      ],
    },
    {
      key: 'portraitsEnemies',
      ids: [
        'zhang-liang', 'zhang-bao', 'hua-xiong',
        'lv-bu', 'dong-zhuo', 'li-ru',
        'xu-rong', 'guan-hai', 'tao-qian',
      ],
    },
  ];

  for (const sheet of portraitSheets) {
    const file = srcPath(sheet.key);
    const meta = await sharp(file).metadata();
    const cw = Math.floor(meta.width / 3);
    const ch = Math.floor(meta.height / 3);
    const inset = 4;
    for (let idx = 0; idx < 9; idx++) {
      const col = idx % 3;
      const row = Math.floor(idx / 3);
      await sharp(file)
        .extract({
          left: col * cw + inset,
          top: row * ch + inset,
          width: cw - inset * 2,
          height: ch - inset * 2,
        })
        .resize(256, 256, { kernel: 'lanczos3' })
        .jpeg({ quality: 90, mozjpeg: true })
        .toFile(path.join(OUT_DIR, 'portraits', `${sheet.ids[idx]}.jpg`));
    }
  }

  // 3. Seamless Ground Textures
  await buildSeamlessGround(srcPath('groundPlain'), path.join(OUT_DIR, 'tiles', 'ground-plain.jpg'), 384);
  await buildSeamlessGround(srcPath('groundGrass'), path.join(OUT_DIR, 'tiles', 'ground-grass.jpg'), 384);
  await buildSeamlessGround(srcPath('groundWasteland'), path.join(OUT_DIR, 'tiles', 'ground-wasteland.jpg'), 384);
  await buildSeamlessGround(srcPath('groundCity'), path.join(OUT_DIR, 'tiles', 'ground-city.jpg'), 384);
  await buildSeamlessGround(srcPath('groundRiver'), path.join(OUT_DIR, 'tiles', 'ground-river.jpg'), 384);
  await buildSeamlessGround(srcPath('groundShallow'), path.join(OUT_DIR, 'tiles', 'ground-shallow.jpg'), 384, false);

  // 4. 2.5D Painted Landscape & Architectural Props
  const propSpecs = [
    { file: srcPath('propsNature'), cols: 2, rows: 2, col: 0, row: 0, name: 'prop-forest', maxW: 154, maxH: 154, bottomPad: 6 },
    { file: srcPath('propsNature'), cols: 2, rows: 2, col: 1, row: 0, name: 'prop-forest-v1', maxW: 154, maxH: 154, bottomPad: 6 },
    { file: srcPath('propsNature'), cols: 2, rows: 2, col: 0, row: 1, name: 'prop-mountain', maxW: 156, maxH: 156, bottomPad: 4 },
    { file: srcPath('propsNature'), cols: 2, rows: 2, col: 1, row: 1, name: 'prop-mountain-v1', maxW: 156, maxH: 156, bottomPad: 4 },
    { file: srcPath('propsArch'), cols: 3, rows: 2, col: 0, row: 0, name: 'prop-wall', maxW: 154, maxH: 148, bottomPad: 6 },
    { file: srcPath('propsArch'), cols: 3, rows: 2, col: 1, row: 0, name: 'prop-house', maxW: 150, maxH: 148, bottomPad: 6 },
    { file: srcPath('propsArch'), cols: 3, rows: 2, col: 2, row: 0, name: 'prop-camp', maxW: 154, maxH: 150, bottomPad: 6 },
    { file: srcPath('propsArch'), cols: 3, rows: 2, col: 0, row: 1, name: 'prop-tower', maxW: 154, maxH: 158, bottomPad: 4 },
    { file: srcPath('propsArch'), cols: 3, rows: 2, col: 1, row: 1, name: 'prop-treasure', maxW: 152, maxH: 150, bottomPad: 6 },
    { file: srcPath('propsArch'), cols: 3, rows: 2, col: 2, row: 1, name: 'prop-bridge', maxW: 158, maxH: 124, bottomPad: 16 },
  ];

  for (const spec of propSpecs) {
    const buf = await extractCutout(spec.file, spec.cols, spec.rows, spec.col, spec.row, {
      outW: 160,
      outH: 160,
      maxW: spec.maxW,
      maxH: spec.maxH,
      bottomPad: spec.bottomPad,
    });
    fs.writeFileSync(path.join(OUT_DIR, 'tiles', `${spec.name}.png`), buf);
  }

  // 5. 18 Bespoke High-DPI Painted Unit Miniatures x 3 Views (Side, Back/Up, Front/Down = 54 PNGs)
  const MASTERS = {
    'cao-lord':         { sheet: 'unitsWei', col: 0, row: 0, mounted: true },
    'cao-cavalry':      { sheet: 'unitsWei', col: 1, row: 0, mounted: true },
    'cao-horseArcher':  { sheet: 'unitsWei', col: 2, row: 0, mounted: true },
    'cao-infantry':     { sheet: 'unitsWei', col: 0, row: 1, mounted: false },
    'cao-martial':      { sheet: 'unitsWei', col: 1, row: 1, mounted: false },
    'cao-strategist':   { sheet: 'unitsWei', col: 2, row: 1, mounted: false },

    'enemy-lord':       { sheet: 'unitsEnemy', col: 0, row: 0, mounted: true },
    'enemy-xiliang':    { sheet: 'unitsEnemy', col: 1, row: 0, mounted: true },
    'enemy-cavalry':    { sheet: 'unitsEnemy', col: 2, row: 0, mounted: true },
    'enemy-bandit':     { sheet: 'unitsEnemy', col: 0, row: 1, mounted: false },
    'enemy-infantry':   { sheet: 'unitsEnemy', col: 1, row: 1, mounted: false },
    'enemy-strategist': { sheet: 'unitsEnemy', col: 2, row: 1, mounted: false },

    'ally-cavalry':     { sheet: 'unitsAllyExtra', col: 0, row: 0, mounted: true },
    'ally-infantry':    { sheet: 'unitsAllyExtra', col: 1, row: 0, mounted: false },
    'archer':           { sheet: 'unitsAllyExtra', col: 2, row: 0, mounted: false },
    'siege':            { sheet: 'unitsAllyExtra', col: 0, row: 1, mounted: true },
    'taoist':           { sheet: 'unitsAllyExtra', col: 1, row: 1, mounted: false },
    'dancer':           { sheet: 'unitsAllyExtra', col: 2, row: 1, mounted: false },
  };

  for (const [key, m] of Object.entries(MASTERS)) {
    const dims = m.mounted
      ? { outW: 160, outH: 184, maxW: 152, maxH: 168, bottomPad: 8 }
      : { outW: 160, outH: 184, maxW: 132, maxH: 156, bottomPad: 10 };

    const sideBuf = await extractCutout(srcPath(m.sheet), 3, 2, m.col, m.row, dims);
    fs.writeFileSync(path.join(OUT_DIR, 'units', `${key}.png`), sideBuf);

    const upBuf = await extractCutout(srcPath(`${m.sheet}Up`), 3, 2, m.col, m.row, dims);
    fs.writeFileSync(path.join(OUT_DIR, 'units', `${key}-up.png`), upBuf);

    const downBuf = await extractCutout(srcPath(`${m.sheet}Down`), 3, 2, m.col, m.row, dims);
    fs.writeFileSync(path.join(OUT_DIR, 'units', `${key}-down.png`), downBuf);
  }

  console.log('✓ All original art assets built cleanly into public/assets/');
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
