import assert from 'node:assert/strict'
import { statSync, readFileSync } from 'node:fs'
import { test } from 'node:test'
import { Game, HERO_CLASSES, HERO_DEFS, stats } from '../src/game.ts'
import { humanSpellIcons, ids, portraitKind, shades, sheet } from '../src/scene/portraitArt.ts'
import { court, riteIcons } from '../src/factions/undead/index.ts'

test('all mobile units and hero classes have distinct portraits and mesh data', () => {
  const game = new Game()
  const roster = Object.keys(stats)
    .filter((kind) => kind !== 'hero' && game.spawn(kind, 0, 355, 415).mobile)
    .concat(HERO_CLASSES)
  assert.deepEqual(Object.keys(ids).sort(), roster.sort())
  const scans = readFileSync(new URL('../public/art/portrait-depth.bin', import.meta.url))
  const stride = 144 * 144
  assert.equal(scans.length, stride * roster.length)
  const cells = new Set()
  const fields = []
  for (const kind of roster) {
    const { file, col, row, cols, rows } = sheet(kind)
    assert.ok(col >= 0 && col < cols && row >= 0 && row < rows)
    cells.add([file, col, row].join('/'))
    const field = scans.subarray(ids[kind] * stride, (ids[kind] + 1) * stride)
    assert.ok(field.some((depth) => depth > 128), kind)
    assert.ok(!fields.some((other) => field.equals(other)), kind)
    fields.push(field)
  }
  assert.equal(cells.size, roster.length)
  for (const heroClass of HERO_CLASSES) {
    assert.equal(portraitKind({ kind: 'hero', heroClass }, 0), heroClass)
  }
})

test('undead portrait and rite atlases cover all lords, mobile units, spells and buildings', () => {
  for (const file of ['undead.webp', 'rites.webp']) {
    const st = statSync(new URL('../public/art/' + file, import.meta.url))
    assert.ok(st.size > 0, file)
  }
  const game = new Game()
  const mobileKinds = Object.keys(stats).filter((k) => k !== 'hero' && game.spawn(k, 0, 355, 415).mobile)
  assert.equal(shades.length, 20)
  assert.equal(new Set(shades).size, 20)
  assert.deepEqual([...shades].sort(), [...court, ...mobileKinds].sort())
  for (const [key, idx] of Object.entries(riteIcons)) {
    assert.ok(Number.isInteger(idx) && idx >= 0 && idx < 32, `${key}: ${idx}`)
  }
  for (const id of court) {
    for (const sp of HERO_DEFS[id].spells) {
      assert.ok(Number.isInteger(riteIcons[sp.id]), `missing riteIcon for ${sp.id}`)
    }
  }
  const buildKinds = [
    'keep',
    'farm',
    'barracks',
    'mill',
    'blacksmith',
    'scout_tower',
    'altar',
    'vault',
    'sanctum',
    'workshop',
    'aviary',
  ]
  const buildIcons = buildKinds.map((k) => riteIcons[k])
  assert.ok(buildIcons.every((idx) => Number.isInteger(idx) && idx >= 0 && idx < 32))
  assert.equal(new Set(buildIcons).size, buildKinds.length)
})

test('human hero spell atlas covers all 16 spells with unique cells', () => {
  const st = statSync(new URL('../public/art/human-spells.webp', import.meta.url))
  assert.ok(st.size > 0, 'human-spells.webp')
  const cells = new Set()
  for (const hc of HERO_CLASSES) {
    for (const sp of HERO_DEFS[hc].spells) {
      const key = sp.id === 'phoenix' ? 'phoenix_spell' : sp.id
      const idx = humanSpellIcons[key]
      assert.ok(Number.isInteger(idx) && idx >= 0 && idx < 16, `${key}: ${idx}`)
      cells.add(idx)
    }
  }
  assert.equal(cells.size, 16)
})
