import { afterEach, describe, expect, it } from 'vitest';
import { hpDisplay, OverheadHpBar } from './actorSprite';

const alive = { openHealth: false, status: 0, death: false, hp: 35, maxHp: 50 };

describe('overhead HP bar and HP number (DrawScrn.pas:299-320, ClientConf from SM_SERVERCONFIG)', () => {
  afterEach(() => {
    hpDisplay.allBars = false;
    hpDisplay.numbers = false;
  });

  it('by default shows nothing without 心灵启示 (boShowRedHPLable and boShowHPNumber are off)', () => {
    const bar = new OverheadHpBar();
    bar.update(alive, 100, 200);
    expect(bar.graphics.visible).toBe(false);
    expect(bar.numberText.visible).toBe(false);
  });

  it('boShowRedHPLable: a bar over every living actor; full when its HP is not known yet', () => {
    hpDisplay.allBars = true;
    const bar = new OverheadHpBar();
    bar.update(alive, 100, 200);
    expect(bar.graphics.visible).toBe(true);
    expect(bar.fill).toBe(Math.round((35 / 50) * 32));
    bar.update({ ...alive, hp: -1, maxHp: 0 }, 100, 200);
    expect([bar.graphics.visible, bar.fill]).toEqual([true, 32]);
    bar.update({ ...alive, death: true }, 100, 200);
    expect(bar.graphics.visible).toBe(false);
  });

  it('boShowHPNumber: "HP/MaxHP" at (SayX - 15, SayY - 5) when MaxHP > 1 and alive', () => {
    hpDisplay.numbers = true;
    const bar = new OverheadHpBar();
    bar.update(alive, 100, 200);
    expect([bar.numberText.visible, bar.numberText.text]).toEqual([true, '35/50']);
    expect([bar.numberText.x, bar.numberText.y]).toEqual([100 + 24 - 15, 200 - 47 - 5]);
    bar.update({ ...alive, maxHp: 1 }, 100, 200);
    expect(bar.numberText.visible).toBe(false);
    bar.update({ ...alive, death: true }, 100, 200);
    expect(bar.numberText.visible).toBe(false);
  });
});
