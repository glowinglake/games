import type { ArmorType, AttackType } from './types.ts'
// Authentic Warcraft III attack-type vs armor-type damage multipliers.
const ARMOR_TABLE: Record<Exclude<AttackType, ''>, Record<ArmorType, number>> = {
  Normal: { Unarmored: 1.0, Light: 1.0, Medium: 1.5, Heavy: 1.0, Fortified: 0.7, Hero: 1.0, Divine: 0.05 },
  Piercing: {
    Unarmored: 1.5,
    Light: 2.0,
    Medium: 0.75,
    Heavy: 1.0,
    Fortified: 0.35,
    Hero: 0.5,
    Divine: 0.05,
  },
  Siege: { Unarmored: 1.5, Light: 1.0, Medium: 0.5, Heavy: 1.0, Fortified: 1.5, Hero: 0.5, Divine: 0.05 },
  Magic: { Unarmored: 1.0, Light: 1.25, Medium: 0.75, Heavy: 2.0, Fortified: 0.35, Hero: 0.5, Divine: 0.05 },
  Hero: { Unarmored: 1.0, Light: 1.0, Medium: 1.0, Heavy: 1.0, Fortified: 0.5, Hero: 1.0, Divine: 0.05 },
}

export function damageMultiplier(attack: AttackType, armor: ArmorType): number {
  if (!attack) return 1
  return ARMOR_TABLE[attack]?.[armor] ?? 1
}

export function armorFactor(armor: number): number {
  if (armor >= 0) return 1 - (armor * 0.06) / (1 + armor * 0.06)
  return 2 - Math.pow(0.94, -armor)
}
