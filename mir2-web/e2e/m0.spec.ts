import { mkdirSync, writeFileSync } from 'node:fs';
import { expect, test } from '@playwright/test';
import { PNG } from 'pngjs';

const SHOTS = '/tmp/mir2-m0-shots';

const PAGES: [name: string, url: string][] = [
  ['map-bichon', '/?view=map'],
  ['map-objects4', '/?view=map&x=327&y=272'],
  ['actors', '/?view=actor'],
  ['ui-login-bg-chrsel-22', '/?view=lib&lib=chrsel&frame=22&anchor=tl'],
  ['ui-select-bg-prguse-65', '/?view=lib&lib=prguse&frame=65&anchor=tl'],
  ['ui-bottom-bar-prguse-1', '/?view=lib&lib=prguse&frame=1&anchor=tl'],
];

for (const [name, url] of PAGES) {
  test(name, async ({ page }) => {
    const errors: string[] = [];
    page.on('pageerror', (e) => errors.push(e.message));
    page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });

    await page.goto(url);
    await page.waitForFunction(() => (window as unknown as { __m0Ready?: boolean }).__m0Ready === true);
    await page.waitForTimeout(500); // let the animation run a few ticks

    const shot = await page.locator('#stage canvas').screenshot();
    mkdirSync(SHOTS, { recursive: true });
    writeFileSync(`${SHOTS}/${name}.png`, shot);

    const png = PNG.sync.read(shot);
    const colours = new Set<number>();
    for (let i = 0; i < png.data.length; i += 4) colours.add(png.data.readUInt32BE(i));
    expect(colours.size, 'canvas should show real art, not a flat colour').toBeGreaterThan(50);
    expect(errors).toEqual([]);
  });
}
