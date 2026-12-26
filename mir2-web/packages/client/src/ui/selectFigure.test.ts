import { describe, expect, it } from 'vitest';
import { FIGURE_POS, SelectFigure } from './selectFigure';

describe('SelectFigure', () => {
  it('frozen shows melt frame 0 of the class at the frozen position', () => {
    const d = new SelectFigure(0, 1, 0).draw(0); // wizard male
    expect(d.frame).toBe(60 + 40);
    expect([d.x, d.y]).toEqual([77, 46]);
    expect(d.effect).toBeNull();
  });
  it('positions per class and sex (facts 2.4)', () => {
    expect(FIGURE_POS[0][0]).toEqual({ bx: 71, by: 52, fx: 71, fy: 52 });
    expect(FIGURE_POS[0][1]).toEqual({ bx: 65, by: 55, fx: 65, fy: 55 });
    expect(FIGURE_POS[1][0]).toEqual({ bx: 77, by: 46, fx: 77, fy: 46 });
    expect(FIGURE_POS[1][1]).toEqual({ bx: 171, by: 97, fx: 141, fy: 83 });
    expect(FIGURE_POS[2][0]).toEqual({ bx: 85, by: 63, fx: 85, fy: 63 });
    expect(FIGURE_POS[2][1]).toEqual({ bx: 164, by: 103, fx: 141, fy: 83 });
  });
  it('unfreeze runs 13 frames at 50 ms, then stands on frame 40+job*40+sex*120 at fx,fy', () => {
    const f = new SelectFigure(0, 2, 1); f.select(1000);
    const m = f.draw(1000 + 50 * 5);
    expect(m.frame).toBe(60 + 80 + 120 + 5);
    expect([m.x, m.y]).toEqual([164, 103]);
    expect(m.effect).toEqual({ frame: 4 + 5, x: 90, y: 58 });
    const d = f.draw(1000 + 50 * 13);
    expect(f.phase).toBe('stand');
    expect(d.frame).toBe(40 + 80 + 120);
    expect([d.x, d.y]).toEqual([141, 83]);
    expect(d.effect).toBeNull();
    expect(d.dark).toBe(0);
  });
  it('stand loops 16 frames at 300 ms', () => {
    const f = new SelectFigure(1, 2, 0); f.select(0); f.draw(650);
    expect(f.draw(650 + 300 * 17).frame).toBe(40 + 80 + 1);
    expect(f.draw(650 + 300 * 15).frame).toBe(40 + 80 + 15);
    expect(f.draw(650 + 300 * 16).frame).toBe(40 + 80);
  });
  it('freeze plays the melt frames backwards and ends frozen', () => {
    const f = new SelectFigure(0, 0, 0); f.select(0); f.draw(700); f.deselect(1000);
    expect(f.draw(1000).frame).toBe(60 + 12);
    expect(f.draw(1000 + 50 * 12).frame).toBe(60);
    expect(f.phase).toBe('freeze');
    f.draw(1000 + 50 * 13); expect(f.phase).toBe('frozen');
    expect(f.draw(1000 + 50 * 14).frame).toBe(60);
  });
  it('deselect during unfreeze waits for the unfreeze to finish (Delphi branch order)', () => {
    const f = new SelectFigure(0, 0, 0); f.select(0); f.deselect(100);
    expect(f.draw(200).frame).toBe(60 + 4);
    f.draw(650); expect(f.phase).toBe('freeze');
    expect(f.draw(650).frame).toBe(60 + 12);
  });
  it('select while freezing starts unfreeze again; select when standing does nothing', () => {
    const f = new SelectFigure(0, 0, 0, 'stand');
    f.select(10); expect(f.phase).toBe('stand');
    f.deselect(100); f.select(150);
    expect(f.phase).toBe('unfreeze');
  });
  it('can start standing (slot 0 initial state, facts 2.3)', () => {
    const f = new SelectFigure(0, 0, 0, 'stand', 0);
    expect(f.draw(0).frame).toBe(40);
  });
  it('restartFade sets dark 30 and drops one per 25 ms (create dialog, facts 3.2)', () => {
    const f = new SelectFigure(0, 0, 0, 'stand', 0);
    f.restartFade(1000);
    expect(f.draw(1000).dark).toBe(30);
    expect(f.draw(1000 + 25 * 10).dark).toBe(20);
    expect(f.draw(1000 + 25 * 40).dark).toBe(0);
  });
  it('slot 1 draws 340 px right and 2 px lower than slot 0', () => {
    const a = new SelectFigure(0, 0, 0).draw(0); const b = new SelectFigure(1, 0, 0).draw(0);
    expect([b.x - a.x, b.y - a.y]).toEqual([340, 2]);
    const s = new SelectFigure(1, 0, 0); s.select(0);
    expect(s.draw(50).effect).toEqual({ frame: 5, x: 430, y: 60 });
  });
  it('changing job or sex swaps frames at once', () => {
    const f = new SelectFigure(0, 0, 0, 'stand', 0);
    f.job = 1; f.sex = 1;
    expect(f.draw(0).frame).toBe(40 + 40 + 120);
  });
  it('restartFade keeps the stand frame and only acts while standing', () => {
    const f = new SelectFigure(0, 0, 0, 'stand', 0);
    f.restartFade(300 * 5);
    const d = f.draw(300 * 5 + 10);
    expect(d.frame).toBe(40 + 5);
    expect(d.dark).toBe(30);
    const g = new SelectFigure(0, 0, 0); g.select(0); g.restartFade(100);
    expect(g.draw(650).frame).toBe(40);
    expect(g.draw(650).dark).toBe(0);
  });
  it('time going backwards never leaves the frame ranges', () => {
    const f = new SelectFigure(0, 1, 0); f.select(1000);
    const d = f.draw(500);
    expect(d.frame).toBe(60 + 40);
    expect(d.effect?.frame).toBe(4);
    f.draw(1650);
    expect(f.draw(0).frame).toBeGreaterThanOrEqual(40 + 40);
    expect(f.draw(0).frame).toBeLessThanOrEqual(40 + 40 + 15);
    f.deselect(2000);
    expect(f.draw(1500).frame).toBe(60 + 40 + 12);
  });
  it('select during unfreeze with a pending freeze restarts the unfreeze', () => {
    const f = new SelectFigure(0, 0, 0); f.select(0); f.deselect(100); f.select(300);
    expect(f.draw(300).frame).toBe(60);
    expect(f.draw(300 + 50 * 13).frame).toBe(40);
    expect(f.phase).toBe('stand');
  });
  it('select twice during unfreeze does not restart it', () => {
    const f = new SelectFigure(0, 0, 0); f.select(0); f.select(200);
    expect(f.draw(250).frame).toBe(60 + 5);
  });
  it('restartFade then deselect and select brings dark back to 0', () => {
    const f = new SelectFigure(0, 0, 0, 'stand', 0);
    f.restartFade(0); f.deselect(10); f.draw(10 + 50 * 13); f.select(1000);
    f.draw(1000 + 50 * 13);
    expect(f.draw(1000 + 50 * 13 + 10).dark).toBe(0);
  });
  it('invalid job and sex are clamped for frames and position alike', () => {
    const f = new SelectFigure(0, 9, 5);
    const g = new SelectFigure(0, 2, 1);
    expect(f.draw(0)).toEqual(g.draw(0));
    f.job = -3; f.sex = -1;
    expect(f.draw(0)).toEqual(new SelectFigure(0, 0, 0).draw(0));
  });
});
