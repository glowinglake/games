import { expect, type Page } from '@playwright/test';

export const clickTile = async (page: Page, x: number, y: number) => {
  await page.getByRole('button', { name: `Tile ${x}, ${y}` }).click();
};

export const startGrid = async (page: Page) => {
  await page.goto('/');
  await page.getByRole('button', { name: 'New Game' }).click();
  await page.getByRole('button', { name: 'Enter Grid' }).click();
  await expect(page.getByRole('button', { name: 'Tile 7, 7' })).toBeVisible();
};

export const loadImmediateDefeatGrid = async (page: Page) => {
  await page.goto('/');
  await page.evaluate(() => {
    const unit = (overrides: Record<string, unknown>) => ({
      id: 'unit',
      name: 'Unit',
      classType: 'Infantry',
      stats: { hp: 5, maxHp: 5, mp: 0, maxMp: 0, attack: 1, defense: 1, move: 1, spirit: 1 },
      level: 1,
      exp: 0,
      equipment: [],
      position: [0, 0],
      owner: 'player',
      actionState: 'not_yet',
      ...overrides,
    });
    localStorage.setItem('ccz-save:defeat-fixture', JSON.stringify({
      savedAt: '2026-01-01T00:00:00.000Z',
      state: {
        currentChapterId: 'demo-1',
        visitedChapters: [],
        unlockedChapters: ['demo-1'],
        coins: 0,
        playerUnits: [unit({ id: 'hero1', name: 'Cao Cao', position: [0, 0] })],
        enemyUnits: [unit({
          id: 'enemy1',
          name: 'Rebel',
          owner: 'enemy',
          stats: { hp: 15, maxHp: 15, mp: 0, maxMp: 0, attack: 5, defense: 1, move: 1, spirit: 1 },
          position: [0, 1],
        })],
        turnPhase: 'player',
        gridCurrentTurn: 1,
        message: 'Loaded defeat fixture.',
      },
    }));
  });
  await page.reload();
  await page.getByRole('button', { name: /defeat-fixture/ }).click();
  await page.getByRole('button', { name: 'Enter Grid' }).click();
  await expect(page.getByRole('button', { name: 'Tile 7, 7' })).toBeVisible();
};

export const loadCounterFixtureGrid = async (page: Page) => {
  await page.goto('/');
  await page.evaluate(() => {
    const unit = (overrides: Record<string, unknown>) => ({
      id: 'unit',
      name: 'Unit',
      classType: 'Infantry',
      stats: { hp: 30, maxHp: 30, mp: 0, maxMp: 0, attack: 10, defense: 1, move: 5, spirit: 1 },
      level: 1,
      exp: 0,
      equipment: [],
      position: [3, 2],
      owner: 'player',
      actionState: 'not_yet',
      ...overrides,
    });
    localStorage.setItem('ccz-save:counter-fixture', JSON.stringify({
      savedAt: '2026-01-01T00:00:00.000Z',
      state: {
        currentChapterId: 'demo-1',
        visitedChapters: [],
        unlockedChapters: ['demo-1'],
        coins: 0,
        playerUnits: [unit({ id: 'hero1', name: 'Cao Cao' })],
        enemyUnits: [unit({
          id: 'enemy1',
          name: 'Rebel',
          owner: 'enemy',
          stats: { hp: 15, maxHp: 15, mp: 0, maxMp: 0, attack: 5, defense: 1, move: 2, spirit: 1 },
          position: [4, 2],
        })],
        turnPhase: 'player',
        gridCurrentTurn: 1,
        message: 'Loaded counter fixture.',
      },
    }));
  });
  await page.reload();
  await page.getByRole('button', { name: /counter-fixture/ }).click();
  await page.getByRole('button', { name: 'Enter Grid' }).click();
  await expect(page.getByRole('button', { name: 'Tile 7, 7' })).toBeVisible();
};

export const winDemoChapter = async (page: Page) => {
  await clickTile(page, 2, 2);
  await clickTile(page, 6, 3);
  await page.getByRole('button', { name: 'Stay' }).click();

  await clickTile(page, 3, 2);
  await clickTile(page, 5, 3);
  await page.getByRole('button', { name: 'Stay' }).click();

  await page.getByRole('button', { name: 'End Turn' }).click();
  await expect(page.getByLabel('Cao Cao HP 25 of 30')).toBeVisible();
  await expect(page.getByLabel('Rebel HP 8 of 15')).toBeVisible();

  await clickTile(page, 6, 3);
  await clickTile(page, 6, 3);
  await page.getByRole('button', { name: 'Attack' }).click();
  await clickTile(page, 6, 4);

  await expect(page.getByRole('dialog', { name: 'Victory' })).toBeVisible();
};

export class BattleDriver {
  readonly page: Page;

  inputCount = 0;

  constructor(page: Page) {
    this.page = page;
  }

  tile(x: number, y: number) {
    return this.page.getByRole('button', { name: `Tile ${x}, ${y}` });
  }

  unit(id: string) {
    return this.page.getByTestId(`unit-${id}`);
  }

  private positionCss(x: number, y: number) {
    return {
      left: `${x * 50 + 5}px`,
      top: `${y * 50 + 5}px`,
    };
  }

  async clickTile(x: number, y: number) {
    this.inputCount += 1;
    await this.tile(x, y).click();
  }

  async rightClickTile(x: number, y: number) {
    this.inputCount += 1;
    await this.tile(x, y).click({ button: 'right' });
  }

  async hoverTile(x: number, y: number) {
    this.inputCount += 1;
    await this.tile(x, y).hover();
  }

  async clickButton(name: string | RegExp) {
    this.inputCount += 1;
    await this.page.getByRole('button', { name }).click();
  }

  async startGrid() {
    await this.page.goto('/');
    await this.clickButton('New Game');
    await this.clickButton('Enter Grid');
    await expect(this.tile(7, 7)).toBeVisible();
    await expect(this.page.locator('#phaser-container canvas')).toHaveCount(1);
  }

  async warmUpToMinimumInputs(target = 50) {
    while (this.inputCount < target) {
      await this.clickTile(3, 2);
      await this.clickTile(5, 3);
      await this.rightClickTile(5, 3);
      await this.expectUnitPosition('hero2', 3, 2);
      await expect(this.page.getByRole('button', { name: 'Stay' })).toBeHidden();
    }
  }

  async startLongGrid() {
    await this.startGrid();
    await this.warmUpToMinimumInputs();
  }

  async expectMinimumInputs(target = 50) {
    expect(this.inputCount).toBeGreaterThanOrEqual(target);
  }

  async expectUnitPosition(unitId: string, x: number, y: number) {
    const { left, top } = this.positionCss(x, y);
    await expect(this.unit(unitId)).toHaveCSS('left', left, { timeout: 15_000 });
    await expect(this.unit(unitId)).toHaveCSS('top', top, { timeout: 15_000 });
  }

  async expectTileClass(x: number, y: number, className: string) {
    await expect(this.tile(x, y)).toHaveClass(new RegExp(className));
  }

  async expectTileNotClass(x: number, y: number, className: string) {
    await expect(this.tile(x, y)).not.toHaveClass(new RegExp(className));
  }

  async expectHudMessage(text: string | RegExp) {
    await expect(this.page.locator('.hud-message')).toContainText(text);
  }

  async expectHudPanel(text: string | RegExp) {
    await expect(this.page.locator('.hud-panel')).toContainText(text);
  }

  async cancelXiahouMoveWithRightClick() {
    await this.clickTile(3, 2);
    await this.clickTile(5, 3);
    await this.expectUnitPosition('hero2', 5, 3);
    await this.rightClickTile(5, 3);
    await this.expectUnitPosition('hero2', 3, 2);
  }

  async cancelXiahouMoveWithButton() {
    await this.clickTile(3, 2);
    await this.clickTile(5, 3);
    await this.expectUnitPosition('hero2', 5, 3);
    await this.clickButton('Cancel');
    await this.expectUnitPosition('hero2', 3, 2);
  }

  async openMenuAt(x: number, y: number) {
    await this.clickTile(x, y);
    await this.clickTile(x, y);
    await expect(this.page.getByRole('button', { name: 'Stay' })).toBeVisible();
  }

  async moveUnitAndStay(from: [number, number], to: [number, number], unitId: string) {
    await this.clickTile(from[0], from[1]);
    await this.clickTile(to[0], to[1]);
    await this.expectUnitPosition(unitId, to[0], to[1]);
    await this.clickButton('Stay');
  }

  async lureEnemyToCao() {
    await this.moveUnitAndStay([2, 2], [6, 3], 'hero1');
    await this.moveUnitAndStay([3, 2], [5, 3], 'hero2');
    await this.clickButton('End Turn');
    await expect(this.page.getByLabel('Cao Cao HP 25 of 30')).toBeVisible({ timeout: 15_000 });
    await expect(this.page.getByLabel('Rebel HP 8 of 15')).toBeVisible({ timeout: 15_000 });
    await this.expectUnitPosition('enemy1', 6, 4);
    await this.expectHudPanel('Turn 2/10');
  }

  async caoAttacksRebelAfterLure() {
    await this.clickTile(6, 3);
    await this.clickTile(6, 3);
    await this.clickButton('Attack');
    await this.clickTile(6, 4);
    await expect(this.page.getByRole('dialog', { name: 'Victory' })).toBeVisible();
  }

  async xiahouFinishesRebelAfterCaoAttack(options: { waitForVictory?: boolean } = {}) {
    const { waitForVictory = true } = options;

    await this.clickTile(5, 3);
    await this.clickTile(5, 4);
    await this.clickButton('Attack');
    await this.clickTile(6, 4);
    if (!waitForVictory) return;

    await expect(this.page.getByRole('dialog', { name: 'Victory' })).toBeVisible();
  }

  async winChapterOne() {
    await this.lureEnemyToCao();
    await this.caoAttacksRebelAfterLure();
  }

  async continueToChapterTwoStatus() {
    await this.clickButton('Continue to Chapter 2');
    await expect(this.page.getByRole('heading', { name: 'Chapter 2' })).toBeVisible();
  }

  async enterChapterTwoGrid() {
    await this.continueToChapterTwoStatus();
    await this.clickButton('Enter Grid');
    await expect(this.tile(7, 7)).toBeVisible();
    await expect(this.page.getByLabel('Gate Guard HP 20 of 20')).toBeVisible();
  }

  async loseByPassingTurns() {
    await loadImmediateDefeatGrid(this.page);
    await this.clickButton('End Turn');
    await expect(this.page.getByRole('dialog', { name: 'Defeat' })).toBeVisible();
  }
}
