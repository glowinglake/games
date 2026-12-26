// In-game graphics settings button and compact toggle panel (top-right of #stage; hotkey F12).
// Changes apply live with zero reload and persist to localStorage.
import type { UpscaleFilter, VisualSettings } from '../game/visualSettings';

/** Debug slow motion (慢动作): scene clock speeds. */
export const TIME_SCALES: readonly number[] = [1, 0.5, 0.25, 0.1];

const FILTER_LABELS: readonly { value: UpscaleFilter; label: string }[] = [
  { value: 'xbrz', label: 'xBRZ 平滑' },
  { value: 'cas', label: 'Linear+CAS' },
  { value: 'sharp', label: '锐利像素' },
  { value: 'nearest', label: '原版像素' },
];

export class VisualPanel {
  private readonly root: HTMLDivElement;
  private readonly toggleBtn: HTMLButtonElement;
  private readonly drawer: HTMLDivElement;
  private readonly filterButtons = new Map<UpscaleFilter, HTMLButtonElement>();
  private readonly spellBtn: HTMLButtonElement;
  private readonly combatBtn: HTMLButtonElement;
  private readonly smoothBtn: HTMLButtonElement;
  private readonly midBtn: HTMLButtonElement;
  private readonly midBodyBtn: HTMLButtonElement;
  private readonly autoShieldRow: HTMLDivElement | null = null;
  private readonly autoShieldBtn: HTMLButtonElement | null = null;
  private autoShieldOn = false;
  private readonly timeButtons = new Map<number, HTMLButtonElement>();
  private timeScale = 1;
  private open = false;
  private settings: VisualSettings;

  constructor(
    stage: HTMLElement,
    initial: VisualSettings,
    private readonly onChange: (next: VisualSettings) => void,
    private readonly onTimeScale?: (scale: number) => void,
    onToggleAutoShield?: () => void,
  ) {
    this.settings = { ...initial };

    this.root = document.createElement('div');
    this.root.className = 'mir-gfx';
    // Stop pointer events from reaching the Pixi canvas behind the panel.
    for (const ev of ['pointerdown', 'pointerup', 'mousedown', 'mouseup', 'click', 'dblclick', 'contextmenu']) {
      this.root.addEventListener(ev, (e) => e.stopPropagation());
    }

    this.toggleBtn = document.createElement('button');
    this.toggleBtn.type = 'button';
    this.toggleBtn.className = 'mir-gfx-btn';
    this.toggleBtn.title = '画质与平滑设置 (F12)';
    this.toggleBtn.textContent = '画质 F12';
    this.toggleBtn.addEventListener('click', () => this.toggle());
    this.root.appendChild(this.toggleBtn);

    this.drawer = document.createElement('div');
    this.drawer.className = 'mir-gfx-drawer';
    this.drawer.hidden = true;

    const filterTitle = document.createElement('div');
    filterTitle.className = 'mir-gfx-label';
    filterTitle.textContent = '画面滤波';
    this.drawer.appendChild(filterTitle);

    const filterRow = document.createElement('div');
    filterRow.className = 'mir-gfx-seg';
    for (const opt of FILTER_LABELS) {
      const b = document.createElement('button');
      b.type = 'button';
      b.textContent = opt.label;
      b.addEventListener('click', () => this.update({ filter: opt.value }));
      this.filterButtons.set(opt.value, b);
      filterRow.appendChild(b);
    }
    this.drawer.appendChild(filterRow);

    this.spellBtn = this.makeToggleRow('技能平滑与发光', () => this.update({ spellSmooth: !this.settings.spellSmooth }));
    this.combatBtn = this.makeToggleRow('战斗反馈 (缓降/飘字/闪白)', () => this.update({ combatFx: !this.settings.combatFx }));
    this.smoothBtn = this.makeToggleRow('平滑移动', () => this.update({ smoothMove: !this.settings.smoothMove }));
    this.midBtn = this.makeToggleRow('技能补帧', () => this.update({ midFrames: !this.settings.midFrames }));
    this.midBodyBtn = this.makeToggleRow('人物补帧', () => this.update({ midBody: !this.settings.midBody }));
    if (onToggleAutoShield) {
      const btn = this.makeToggleRow('自动魔法盾', () => onToggleAutoShield());
      this.autoShieldBtn = btn;
      this.autoShieldRow = btn.parentElement as HTMLDivElement;
      this.autoShieldRow.hidden = true;
    }

    if (this.onTimeScale) {
      const slowTitle = document.createElement('div');
      slowTitle.className = 'mir-gfx-label';
      slowTitle.textContent = '慢动作 (调试, 不保存)';
      this.drawer.appendChild(slowTitle);
      const slowRow = document.createElement('div');
      slowRow.className = 'mir-gfx-seg';
      for (const s of TIME_SCALES) {
        const b = document.createElement('button');
        b.type = 'button';
        b.textContent = `×${s}`;
        b.addEventListener('click', () => {
          this.timeScale = s;
          this.render();
          this.onTimeScale?.(s);
        });
        this.timeButtons.set(s, b);
        slowRow.appendChild(b);
      }
      this.drawer.appendChild(slowRow);
    }

    this.root.appendChild(this.drawer);
    stage.appendChild(this.root);
    this.render();
  }

  get isOpen(): boolean {
    return this.open;
  }

  toggle(): void {
    this.open = !this.open;
    this.drawer.hidden = !this.open;
    this.toggleBtn.classList.toggle('active', this.open);
  }

  close(): void {
    if (!this.open) return;
    this.open = false;
    this.drawer.hidden = true;
    this.toggleBtn.classList.remove('active');
  }

  dispose(): void {
    this.root.remove();
  }

  setAutoShield(enabled: boolean, available: boolean): void {
    this.autoShieldOn = enabled;
    if (this.autoShieldRow) this.autoShieldRow.hidden = !available;
    if (this.autoShieldBtn) this.setSwitch(this.autoShieldBtn, this.autoShieldOn);
  }

  private makeToggleRow(label: string, onClick: () => void): HTMLButtonElement {
    const row = document.createElement('div');
    row.className = 'mir-gfx-row';
    const span = document.createElement('span');
    span.textContent = label;
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'mir-gfx-switch';
    btn.addEventListener('click', onClick);
    row.append(span, btn);
    this.drawer.appendChild(row);
    return btn;
  }

  private update(patch: Partial<VisualSettings>): void {
    this.settings = { ...this.settings, ...patch };
    this.render();
    this.onChange({ ...this.settings });
  }

  private render(): void {
    for (const [val, btn] of this.filterButtons) {
      btn.classList.toggle('active', this.settings.filter === val);
    }
    this.setSwitch(this.spellBtn, this.settings.spellSmooth);
    this.setSwitch(this.combatBtn, this.settings.combatFx);
    this.setSwitch(this.smoothBtn, this.settings.smoothMove);
    this.setSwitch(this.midBtn, this.settings.midFrames);
    this.setSwitch(this.midBodyBtn, this.settings.midBody);
    for (const [s, btn] of this.timeButtons) btn.classList.toggle('active', this.timeScale === s);
  }

  private setSwitch(btn: HTMLButtonElement, on: boolean): void {
    btn.textContent = on ? '开' : '关';
    btn.classList.toggle('on', on);
  }
}
