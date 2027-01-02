import assert from 'node:assert/strict'
import { test } from 'node:test'
import {
  FACTION_IDS,
  FACTIONS,
  UPGRADE_DEFS,
  getFaction,
  getKindCopy,
  getUpgradeDescCopy,
  getUpgradeNameCopy,
} from '../src/factions/index.ts'
import { stats } from '../src/factions/shared.ts'

test('FACTIONS registry provides complete localized metadata for all four factions', () => {
  assert.deepEqual([...FACTION_IDS], ['human', 'undead', 'orc', 'nightelf'])
  const allKinds = Object.keys(stats)
  const allUpgrades = Object.keys(UPGRADE_DEFS)

  for (const id of FACTION_IDS) {
    const f = getFaction(id)
    assert.equal(FACTIONS[id], f)
    assert.equal(f.id, id)
    assert.equal(f.halls.length, 3)
    assert.equal(f.heroes.length, 4)
    assert.equal(f.overview.traits.length, 4)
    assert.equal(f.overview.tiers.length, 3)
    assert.ok(f.name[0] && f.name[1], `${id} name`)
    assert.ok(f.shortName[0] && f.shortName[1], `${id} shortName`)
    assert.ok(f.guide.title[0] && f.guide.body[0] && f.guide.body[1], `${id} guide`)
    assert.ok(f.openingNotice[0] && f.openingNotice[1], `${id} openingNotice`)
    assert.ok(f.errorMessages.research[0] && f.errorMessages.supply[0] && f.errorMessages.tech[0])
    assert.ok(f.loopMessages.raid[0] && f.loopMessages.heroDead(f.names.altar)[0])

    for (const k of allKinds) {
      const [zh, en] = getKindCopy(id, k)
      assert.ok(zh && en, `${id} kind ${k}`)
    }
    const steps = f.tutorialSteps((k) => getKindCopy(id, k))
    assert.equal(steps.length, 5, `${id} tutorialSteps`)

    for (const up of allUpgrades) {
      const [nZh, nEn] = getUpgradeNameCopy(id, up)
      assert.ok(nZh && nEn, `${id} tech name ${up}`)
      const [dZh, dEn] = getUpgradeDescCopy(id, up, (k) => getKindCopy(id, k))
      assert.ok(dZh && dEn, `${id} tech desc ${up}`)
    }
  }
})
