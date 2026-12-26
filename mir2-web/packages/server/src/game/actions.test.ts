import { describe, expect, it } from 'vitest';
import { nakedHumanFeature } from '@mir2/shared/game/feature';
import { parseMapInfo } from '@mir2/shared/game/mapInfo';
import { walkGridFromMap } from '@mir2/shared/game/movement';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import type { GameMessage } from '@mir2/shared/protocol/codec';
import {
  CM_BIGHIT, CM_HIT, CM_RUN, CM_TURN, CM_WALK, SM_ACTION_FAIL, SM_ACTION_GOOD, SM_BIGHIT, SM_HIT, SM_RUN, SM_STRUCK, SM_TURN, SM_WALK,
} from '@mir2/shared/protocol/idents';
import { decodeStruck } from '@mir2/shared/protocol/bodies';
import { decodeCharDesc, decodeTurn } from '@mir2/shared/protocol/messages';
import { createRng } from '@mir2/shared/util/rng';
import { scriptedRng } from '@mir2/shared/util/scriptedRng';
import { makeGameData } from '../data/gameData';
import { fakeContext, TEST_EXP } from '../testing/fakeContext';
import {
  actorMessage, BOT_STEP_MS, checkActionStatus, checkMapGate, clientChangeDir, clientHitXY, clientRunXY, clientWalkXY, dispatchAction,
  type ActionContext,
} from './actions';
import { Creature } from './creature';
import { Envir } from './envir';
import { Player, type QueuedAction } from './player';

/** A non-player target with fixed stats (monster AI comes with monster.ts). */
class Dummy extends Creature {
  struckBy: Creature[] = [];
  get name(): string {
    return 'dummy';
  }
  get isPlayer(): boolean {
    return false;
  }
  get undead(): boolean {
    return false;
  }
  feature(): number {
    return 0x00a00013;
  }
  override onStruck(_ctx: ActionContext, attacker: Creature): void {
    this.struckBy.push(attacker);
  }
}

function setup(rng = createRng(1)) {
  const envir = new Envir<Creature>('0', walkGridFromMap(parseMap(buildMapBytes(20, 20, { '7,5': { bkImg: 0x8000 } }))));
  const refs: GameMessage[] = [];
  const ctx: ActionContext = { ...fakeContext(rng), sendRef: (_c, m) => refs.push(m) };
  const sent: GameMessage[] = [];
  const p = new Player(9, { name: 'Ann', account: 'a', job: 0, sex: 1, hair: 3, level: 1 }, envir, 5, 5, 4, (m) => sent.push(m));
  envir.add(p);
  return { envir, ctx, refs, sent, p };
}

const act = (ident: number, x: number, y: number, dir = 0, late = false): QueuedAction => ({ ident, x, y, dir, deliverAt: 0, late });

describe('clientWalkXY (ObjBase.pas:9586-9693)', () => {
  it('an AI bot steps once per client step animation (BOT_STEP_MS), not every WALK_INTERVAL_MS', () => {
    const { ctx, p } = setup();
    p.bot = true;
    expect(clientWalkXY(ctx, p, act(CM_WALK, 5, 6), 1000)).toEqual({ ok: true, delay: 0 });
    expect(clientWalkXY(ctx, p, act(CM_WALK, 5, 7), 1450)).toEqual({ ok: false, delay: BOT_STEP_MS - 450 });
    expect(clientWalkXY(ctx, p, act(CM_WALK, 5, 7), 1000 + BOT_STEP_MS)).toEqual({ ok: true, delay: 0 });
  });

  it('moves one cell and sends SM_WALK to the others', () => {
    const { ctx, refs, p } = setup();
    expect(clientWalkXY(ctx, p, act(CM_WALK, 6, 5), 1000)).toEqual({ ok: true, delay: 0 });
    expect([p.x, p.y, p.dir]).toEqual([6, 5, 2]);
    expect(refs.map((m) => [m.ident, m.recog, m.param, m.tag, m.series])).toEqual([[SM_WALK, 9, 6, 5, 2]]);
    expect(decodeCharDesc(refs[0].body)).toEqual({ feature: nakedHumanFeature(1, 3), status: 0 });
  });

  it('fails without delay on a blocked cell, but turns', () => {
    const { ctx, refs, p } = setup();
    p.x = 6;
    expect(clientWalkXY(ctx, p, act(CM_WALK, 7, 5), 1000)).toEqual({ ok: false, delay: 0 });
    expect([p.x, p.y, p.dir]).toEqual([6, 5, 2]);
    expect(refs).toEqual([]);
  });

  it('succeeds only on the requested cell', () => {
    const { ctx, refs, p } = setup();
    expect(clientWalkXY(ctx, p, act(CM_WALK, 7, 7), 1000)).toEqual({ ok: false, delay: 0 });
    expect([p.x, p.y]).toEqual([6, 6]);
    expect(refs).toHaveLength(1);
  });

  it('delays a second walk inside the 400 ms interval; a late delivery skips the check', () => {
    const { ctx, p } = setup();
    expect(clientWalkXY(ctx, p, act(CM_WALK, 5, 6), 1000).ok).toBe(true);
    expect(clientWalkXY(ctx, p, act(CM_WALK, 5, 7), 1100)).toEqual({ ok: false, delay: 300 });
    expect(p.moveCount).toBe(0);
    expect(clientWalkXY(ctx, p, act(CM_WALK, 5, 7), 1300)).toEqual({ ok: false, delay: 100 });
    expect(p.moveCount).toBe(1);
    expect(clientWalkXY(ctx, p, act(CM_WALK, 5, 7, 0, true), 1300)).toEqual({ ok: true, delay: 0 });
    expect([p.x, p.y]).toEqual([5, 7]);
  });
});

describe('player speed (MIR2_PLAYER_SPEED, not Delphi)', () => {
  it('divides the run interval: 400 ms at speed 1, 267 ms at speed 1.5', () => {
    const slow = setup();
    expect(clientRunXY(slow.ctx, slow.p, act(CM_RUN, 5, 7), 1000).ok).toBe(true);
    expect(clientRunXY(slow.ctx, slow.p, act(CM_RUN, 5, 9), 1270).delay).toBeGreaterThan(0);
    const fast = setup();
    fast.p.speed = 1.5;
    expect(clientRunXY(fast.ctx, fast.p, act(CM_RUN, 5, 7), 1000).ok).toBe(true);
    expect(clientRunXY(fast.ctx, fast.p, act(CM_RUN, 5, 9), 1270)).toEqual({ ok: true, delay: 0 });
  });

  it('divides the hit interval (520 ms -> 347 ms)', () => {
    const fast = setup();
    fast.p.speed = 1.5;
    expect(clientHitXY(fast.ctx, fast.p, act(CM_HIT, 5, 5, 4), 1000).ok).toBe(true);
    expect(clientHitXY(fast.ctx, fast.p, act(CM_HIT, 5, 5, 4), 1350).ok).toBe(true);
    const slow = setup();
    expect(clientHitXY(slow.ctx, slow.p, act(CM_HIT, 5, 5, 4), 1000).ok).toBe(true);
    expect(clientHitXY(slow.ctx, slow.p, act(CM_HIT, 5, 5, 4), 1350).ok).toBe(false);
  });
});

describe('clientRunXY (ObjBase.pas:9502-9584, RunTo 9244-9340)', () => {
  it('moves two cells when both are free', () => {
    const { ctx, refs, p } = setup();
    expect(clientRunXY(ctx, p, act(CM_RUN, 5, 7), 1000)).toEqual({ ok: true, delay: 0 });
    expect([p.x, p.y, p.dir]).toEqual([5, 7, 4]);
    expect(refs.map((m) => [m.ident, m.param, m.tag])).toEqual([[SM_RUN, 5, 7]]);
  });

  it('fails when the landing cell is blocked or the middle cell has a person', () => {
    const { envir, ctx, p } = setup();
    expect(clientRunXY(ctx, p, act(CM_RUN, 7, 5), 1000)).toEqual({ ok: false, delay: 0 });
    expect([p.x, p.y]).toEqual([5, 5]);
    const other = new Player(10, { name: 'Bob', account: 'b', job: 0, sex: 0, hair: 3, level: 1 }, envir, 5, 6, 0, () => {});
    envir.add(other);
    expect(clientRunXY(ctx, p, act(CM_RUN, 5, 7), 2000)).toEqual({ ok: false, delay: 0 });
    expect([p.x, p.y]).toEqual([5, 5]);
  });
});

describe('clientChangeDir (ObjBase.pas:16987-17021)', () => {
  it('turns on the own cell, sends SM_TURN, and keeps the 100 ms turn interval', () => {
    const { ctx, refs, p } = setup();
    expect(clientChangeDir(ctx, p, act(CM_TURN, 5, 5, 3), 1000)).toEqual({ ok: true, delay: 0 });
    expect(p.dir).toBe(3);
    expect(refs[0].ident).toBe(SM_TURN);
    expect(decodeTurn(refs[0].body).name).toBe('');
    expect(clientChangeDir(ctx, p, act(CM_TURN, 5, 5, 4), 1040)).toEqual({ ok: false, delay: 60 });
    expect(clientChangeDir(ctx, p, act(CM_TURN, 6, 5, 4), 2000)).toEqual({ ok: false, delay: 0 });
  });
});

describe('dispatchAction (ObjBase.pas:4912-5120)', () => {
  it('sends GOOD or FAIL and re-queues one delayed move', () => {
    const { ctx, sent, p } = setup();
    dispatchAction(ctx, p, act(CM_WALK, 5, 6), 1000);
    expect(sent.map((m) => m.ident)).toEqual([SM_ACTION_GOOD]);
    dispatchAction(ctx, p, act(CM_WALK, 5, 7), 1100);
    expect(sent).toHaveLength(1);
    expect(p.queue).toEqual([{ ident: CM_WALK, x: 5, y: 7, dir: 0, deliverAt: 1400, late: true }]);
    dispatchAction(ctx, p, act(CM_WALK, 5, 8), 1150);
    expect(sent.map((m) => m.ident)).toEqual([SM_ACTION_GOOD, SM_ACTION_FAIL]);
    expect(p.overSpeedCount).toBe(1);
  });

  it('answers GOOD without turning when a turn is less than DropOverSpeed early', () => {
    const { ctx, sent, p } = setup();
    dispatchAction(ctx, p, act(CM_TURN, 5, 5, 2), 1000);
    dispatchAction(ctx, p, act(CM_TURN, 5, 5, 6), 1095);
    expect(sent.map((m) => m.ident)).toEqual([SM_ACTION_GOOD, SM_ACTION_GOOD]);
    expect(p.dir).toBe(2);
    dispatchAction(ctx, p, act(CM_TURN, 5, 5, 0), 1150);
    expect(p.dir).toBe(0);
    dispatchAction(ctx, p, act(CM_TURN, 5, 5, 6), 1170);
    expect(p.queue).toEqual([{ ident: CM_TURN, x: 5, y: 5, dir: 6, deliverAt: 1250, late: true }]);
  });
});

describe('actorMessage', () => {
  it('adds the name and colour 255 for new viewers', () => {
    const { p } = setup();
    const m = actorMessage(SM_TURN, p, true);
    expect([m.recog, m.param, m.tag, m.series]).toEqual([9, 5, 5, 4]);
    expect(decodeTurn(m.body)).toEqual({ feature: nakedHumanFeature(1, 3), status: 0, name: 'Ann', nameColor: 255, slow: false, level: 0, job: 0, botState: 0 });
    p.bot = true; // an AI bot moves at the Delphi rate: the client plays it off the fast player tick
    p.botState = 1;
    expect(decodeTurn(actorMessage(SM_TURN, p, true).body)).toMatchObject({ slow: true, level: 1, job: 0, botState: 1 });
  });
});

describe('checkActionStatus (ObjBase.pas:25225-25360)', () => {
  it('waits out the 100 ms struck pause, then 200 ms between different actions', () => {
    const { p } = setup();
    p.struckTick = 1000;
    expect(checkActionStatus(p, CM_HIT, 1040)).toBe(60);
    expect(checkActionStatus(p, CM_WALK, 1200)).toBe(0);
    expect(p.actionTick).toBe(1200);
    expect(checkActionStatus(p, CM_WALK, 1210)).toBe(0);
    expect(checkActionStatus(p, CM_BIGHIT, 1300)).toBe(100);
    expect(p.oldIdent).toBe(CM_HIT);
    expect(checkActionStatus(p, CM_HIT, 1350)).toBe(0);
  });
});

describe('clientHitXY (ObjBase.pas:8751-8884)', () => {
  it('hits the object in front: power, hit roll, armour; SM_HIT to others; SM_STRUCK 200 ms later', () => {
    // power Random(1) = 0 -> 1; hit roll Random(10) = 5 (5 < 5 is false: hit); armour Random(1) = 0.
    const { envir, ctx, refs, p } = setup(scriptedRng([0, 5, 0]));
    const d = new Dummy(50, envir, 6, 5, 6, 0);
    d.hp = d.maxHp = 5;
    d.speedPoint = 10;
    d.hitPoint = 3;
    envir.add(d);
    const fc = ctx as unknown as ReturnType<typeof fakeContext>;
    expect(clientHitXY(ctx, p, act(CM_HIT, 5, 5, 2), 1000)).toEqual({ ok: true, delay: 0 });
    expect([p.dir, d.hp, p.target]).toEqual([2, 4, d]);
    expect(refs.map((m) => [m.ident, m.recog, m.param, m.tag, m.series])).toEqual([[SM_HIT, 9, 5, 5, 2]]);
    expect(d.struckBy).toEqual([p]);
    fc.runDue(1199);
    expect(refs).toHaveLength(1);
    fc.runDue(1200);
    const st = refs[1];
    expect([st.ident, st.recog, st.param, st.tag, st.series]).toEqual([SM_STRUCK, 50, 4, 5, 1]);
    expect(decodeStruck(st.body)).toEqual({ feature: 0x00a00013, status: 0, attackerId: 9, magic: false });
    expect(d.struckBy).toEqual([p, p]);
  });

  it('a miss still sends the swing and the immediate RM_STRUCK, but no SM_STRUCK', () => {
    const { envir, ctx, refs, p } = setup(scriptedRng([0, 6]));
    const d = new Dummy(50, envir, 6, 5, 6, 0);
    d.hp = d.maxHp = 5;
    d.speedPoint = 10;
    envir.add(d);
    expect(clientHitXY(ctx, p, act(CM_BIGHIT, 5, 5, 2), 1000).ok).toBe(true);
    expect(d.hp).toBe(5);
    expect(refs.map((m) => m.ident)).toEqual([SM_BIGHIT]);
    expect(d.struckBy).toEqual([p]);
    expect((ctx as unknown as ReturnType<typeof fakeContext>).pending).toEqual([]);
  });

  it('keeps the 520 ms hit interval and fails off the own cell or when dead', () => {
    const { ctx, p } = setup(scriptedRng([0, 0, 0]));
    expect(clientHitXY(ctx, p, act(CM_HIT, 5, 5, 2), 1000).ok).toBe(true);
    expect(clientHitXY(ctx, p, act(CM_HIT, 5, 5, 2), 1300)).toEqual({ ok: false, delay: 220 });
    expect(p.attackCount).toBe(0);
    expect(clientHitXY(ctx, p, act(CM_HIT, 5, 5, 2), 1515)).toEqual({ ok: false, delay: 5 });
    expect(p.attackCount).toBe(1);
    expect(clientHitXY(ctx, p, act(CM_HIT, 6, 5, 2), 2000)).toEqual({ ok: false, delay: 0 });
    p.death = true;
    expect(clientHitXY(ctx, p, act(CM_HIT, 5, 5, 2), 3000)).toEqual({ ok: false, delay: 0 });
  });

  it('item hit speed shortens or stretches the interval by 25 ms a point (ObjBase.pas:8774)', () => {
    const { ctx, p } = setup(scriptedRng([0, 0, 0, 0, 0, 0]));
    p.hitSpeed = 2;
    expect(clientHitXY(ctx, p, act(CM_HIT, 5, 5, 2), 1000).ok).toBe(true);
    expect(clientHitXY(ctx, p, act(CM_HIT, 5, 5, 2), 1300)).toEqual({ ok: false, delay: 170 });
    expect(clientHitXY(ctx, p, act(CM_HIT, 5, 5, 2), 1470).ok).toBe(true);
    p.hitSpeed = -3;
    expect(clientHitXY(ctx, p, act(CM_HIT, 5, 5, 2), 2000)).toEqual({ ok: false, delay: 65 });
  });

  it('dispatchAction answers GOOD for a hit and re-queues an early one', () => {
    const { ctx, sent, p } = setup(scriptedRng([0, 0, 0]));
    dispatchAction(ctx, p, act(CM_HIT, 5, 5, 2), 1000);
    dispatchAction(ctx, p, act(CM_HIT, 5, 5, 2), 1100);
    expect(sent.map((m) => m.ident)).toEqual([SM_ACTION_GOOD]);
    expect(p.queue).toEqual([{ ident: CM_HIT, x: 5, y: 5, dir: 2, deliverAt: 1520, late: true }]);
  });
});

describe('checkMapGate (ObjBase.pas:20190-20245)', () => {
  it('triggers spaceMove on walk or run onto a gate while still returning +GOOD', () => {
    const mapInfo = parseMapInfo('0 6,5 -> 0140 2,10\n0 7,7 -> 0132 13,14\n');
    const data = Object.assign(makeGameData({ monsters: [], stdItems: [], exp: TEST_EXP }), { mapInfo });
    const envir = new Envir<Creature>('0', walkGridFromMap(parseMap(buildMapBytes(20, 20))));
    const fc = fakeContext(createRng(1), data);
    const sent: GameMessage[] = [];
    const p = new Player(9, { name: 'Ann', account: 'a', job: 0, sex: 1, hair: 3, level: 1 }, envir, 5, 5, 2, (m) => sent.push(m));
    envir.add(p);

    expect(checkMapGate(fc, p, 500)).toBe(false);

    // Walk onto (6, 5) gate -> spaceMove to 0140:(2, 10) AND SM_ACTION_GOOD
    dispatchAction(fc, p, act(CM_WALK, 6, 5), 1000);
    expect(sent.map((m) => m.ident)).toEqual([SM_ACTION_GOOD]);
    expect(fc.moves.map((m) => [m.map, m.x, m.y])).toEqual([['0140', 2, 10]]);

    // Reset position to (5, 7) and run onto (7, 7) gate -> spaceMove to 0132:(13, 14) AND SM_ACTION_GOOD
    envir.relocate(p, 5, 7);
    sent.length = 0;
    dispatchAction(fc, p, act(CM_RUN, 7, 7), 2000);
    expect(sent.map((m) => m.ident)).toEqual([SM_ACTION_GOOD]);
    expect(fc.moves.at(-1)).toMatchObject({ map: '0132', x: 13, y: 14 });
  });
});
