// DOM controls over the 800x600 canvas: positioned <input> elements (text entry keeps Chinese input methods working),
// labels and the play-scene dialogs. The intro screens draw their buttons on the canvas (ui/introUi.ts).
// Coordinates are game pixels; the layer is scaled by the same factor as the canvas (setScale on window resize).
export class Overlay {
  readonly root: HTMLDivElement;

  constructor(host: HTMLElement, scale: number) {
    this.root = document.createElement('div');
    this.root.className = 'mir-ui';
    Object.assign(this.root.style, {
      position: 'absolute', left: '0', top: '0', width: '800px', height: '600px',
      transform: `scale(${scale})`, transformOrigin: '0 0', pointerEvents: 'none',
    });
    host.appendChild(this.root);
  }

  /** Follows the canvas scale (main.ts fit on load and on window resize). */
  setScale(scale: number): void {
    this.root.style.transform = `scale(${scale})`;
  }

  clear(): void {
    this.root.replaceChildren();
  }

  /** `mir: true` gives the Delphi edit look (black, white 12 px text, no border; facts 1.3), CSS `.mir-edit` in index.html. */
  input(id: string, x: number, y: number, w: number, opts: { password?: boolean; maxLength?: number; mir?: boolean } = {}): HTMLInputElement {
    const el = document.createElement('input');
    if (opts.mir) el.className = 'mir-edit';
    el.type = opts.password ? 'password' : 'text';
    if (opts.maxLength) el.maxLength = opts.maxLength;
    el.autocomplete = 'off';
    return this.place(el, id, x, y, w);
  }

  label(id: string, x: number, y: number, w: number, text = ''): HTMLDivElement {
    const el = document.createElement('div');
    el.className = 'mir-label';
    el.textContent = text;
    this.place(el, id, x, y, w);
    el.style.pointerEvents = 'none';
    return el;
  }

  /**
   * DMessageDlg (FState.pas): a modal box at the centre with a text, an optional input (DialogSize = 1) and OK / Cancel.
   * Resolves with the input text, or null for Cancel. Ids: dlg-text, dlg-input, dlg-ok, dlg-cancel.
   */
  dialog(text: string, withInput: boolean): Promise<string | null> {
    this.closeDialog();
    return new Promise((resolve) => {
      const box = document.createElement('div');
      box.id = 'dlg';
      Object.assign(box.style, {
        position: 'absolute', left: '250px', top: '220px', width: '300px', padding: '10px', background: 'rgba(0,0,0,0.85)',
        border: '1px solid #a08050', pointerEvents: 'auto',
      });
      const label = document.createElement('div');
      label.id = 'dlg-text';
      label.className = 'mir-label';
      label.textContent = text;
      box.appendChild(label);
      let input: HTMLInputElement | null = null;
      if (withInput) {
        input = document.createElement('input');
        input.id = 'dlg-input';
        input.autocomplete = 'off';
        Object.assign(input.style, { width: '100%', marginTop: '6px' });
        box.appendChild(input);
      }
      const done = (v: string | null): void => {
        box.remove();
        resolve(v);
      };
      const row = document.createElement('div');
      row.style.marginTop = '8px';
      for (const [id, caption, value] of [['dlg-ok', 'OK', true], ['dlg-cancel', 'Cancel', false]] as const) {
        const b = document.createElement('button');
        b.id = id;
        b.type = 'button';
        b.textContent = caption;
        Object.assign(b.style, { width: '80px', marginRight: '8px' });
        b.addEventListener('click', () => done(value ? (input?.value ?? '') : null));
        row.appendChild(b);
      }
      box.appendChild(row);
      this.root.appendChild(box);
      input?.focus();
    });
  }

  /** Closes any open dialog, builds a multi-line textarea modal (`#guild-memo`) for Guild notice / rank editing. */
  memoDialog(text: string, initialValue: string): Promise<string | null> {
    this.closeDialog();
    return new Promise((resolve) => {
      const box = document.createElement('div');
      box.id = 'dlg';
      Object.assign(box.style, {
        position: 'absolute', left: '140px', top: '120px', width: '520px', padding: '10px', background: 'rgba(0,0,0,0.9)',
        border: '1px solid #a08050', pointerEvents: 'auto',
      });
      const label = document.createElement('div');
      label.id = 'dlg-text';
      label.className = 'mir-label';
      label.textContent = text;
      box.appendChild(label);
      const area = document.createElement('textarea');
      area.id = 'guild-memo';
      area.rows = 12;
      area.value = initialValue;
      Object.assign(area.style, {
        width: '100%', marginTop: '6px', boxSizing: 'border-box', background: '#111', color: '#eee',
        border: '1px solid #665533', fontFamily: 'monospace', fontSize: '12px',
      });
      box.appendChild(area);
      const done = (v: string | null): void => {
        box.remove();
        resolve(v);
      };
      const row = document.createElement('div');
      row.style.marginTop = '8px';
      for (const [id, caption, value] of [['dlg-ok', 'OK', true], ['dlg-cancel', 'Cancel', false]] as const) {
        const b = document.createElement('button');
        b.id = id;
        b.type = 'button';
        b.textContent = caption;
        Object.assign(b.style, { width: '80px', marginRight: '8px' });
        b.addEventListener('click', () => done(value ? area.value : null));
        row.appendChild(b);
      }
      box.appendChild(row);
      this.root.appendChild(box);
      area.focus();
    });
  }

  /** Removes an open dialog (without an answer). */
  closeDialog(): void {
    this.root.querySelector('#dlg')?.remove();
  }

  /** True while a dialog is open. */
  hasDialog(): boolean {
    return this.root.querySelector('#dlg') !== null;
  }

  /** A red line at the top, for example after a disconnect. */
  notice(text: string): void {
    let el = this.root.querySelector<HTMLDivElement>('#notice');
    if (!el) {
      el = this.label('notice', 10, 10, 780);
      el.style.color = '#f66';
    }
    el.textContent = text;
  }

  private place<T extends HTMLElement>(el: T, id: string, x: number, y: number, w: number): T {
    el.id = id;
    Object.assign(el.style, { position: 'absolute', left: `${x}px`, top: `${y}px`, width: `${w}px`, pointerEvents: 'auto' });
    this.root.appendChild(el);
    return el;
  }
}
