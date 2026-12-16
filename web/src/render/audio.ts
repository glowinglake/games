/**
 * Lightweight Web Audio API synthesizer for tactile Three Kingdoms SRPG SFX.
 * Zero external audio dependencies; respects user mute preference in localStorage.
 */

const MUTE_KEY = 'caocao-legend-muted-v1';

class SoundEngine {
  private ctx: AudioContext | null = null;
  private muted = false;

  constructor() {
    try {
      if (typeof window !== 'undefined') {
        this.muted = window.localStorage.getItem(MUTE_KEY) === '1';
      }
    } catch {
      this.muted = false;
    }
  }

  get isMuted(): boolean {
    return this.muted;
  }

  setMuted(value: boolean): void {
    this.muted = value;
    try {
      if (typeof window !== 'undefined') {
        window.localStorage.setItem(MUTE_KEY, value ? '1' : '0');
      }
    } catch {
      // ignore storage errors
    }
  }

  toggleMute(): boolean {
    this.setMuted(!this.muted);
    if (!this.muted) this.click();
    return this.muted;
  }

  private ensureContext(): AudioContext | null {
    if (this.muted || typeof window === 'undefined') return null;
    if (!this.ctx) {
      const Ctor =
        window.AudioContext ||
        (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
      if (!Ctor) return null;
      this.ctx = new Ctor();
    }
    if (this.ctx.state === 'suspended') {
      void this.ctx.resume();
    }
    return this.ctx;
  }

  private tone(
    freq: number,
    duration: number,
    {
      type = 'triangle' as OscillatorType,
      gain = 0.08,
      endFreq = freq,
      delay = 0,
    } = {},
  ): void {
    const ctx = this.ensureContext();
    if (!ctx) return;
    const now = ctx.currentTime + delay;
    const osc = ctx.createOscillator();
    const env = ctx.createGain();
    osc.type = type;
    osc.frequency.setValueAtTime(freq, now);
    if (endFreq !== freq) {
      osc.frequency.exponentialRampToValueAtTime(Math.max(20, endFreq), now + duration);
    }
    env.gain.setValueAtTime(0.0001, now);
    env.gain.linearRampToValueAtTime(gain, now + 0.008);
    env.gain.exponentialRampToValueAtTime(0.0001, now + duration);
    osc.connect(env);
    env.connect(ctx.destination);
    osc.start(now);
    osc.stop(now + duration + 0.02);
  }

  private noise(duration: number, { gain = 0.06, cutoff = 1800, delay = 0 } = {}): void {
    const ctx = this.ensureContext();
    if (!ctx) return;
    const now = ctx.currentTime + delay;
    const length = Math.max(1, Math.floor(ctx.sampleRate * duration));
    const buffer = ctx.createBuffer(1, length, ctx.sampleRate);
    const data = buffer.getChannelData(0);
    for (let i = 0; i < length; i++) {
      data[i] = (Math.random() * 2 - 1) * Math.exp(-i / (length * 0.45));
    }
    const src = ctx.createBufferSource();
    src.buffer = buffer;
    const filter = ctx.createBiquadFilter();
    filter.type = 'bandpass';
    filter.frequency.setValueAtTime(cutoff, now);
    const env = ctx.createGain();
    env.gain.setValueAtTime(gain, now);
    env.gain.exponentialRampToValueAtTime(0.0001, now + duration);
    src.connect(filter);
    filter.connect(env);
    env.connect(ctx.destination);
    src.start(now);
  }

  click(): void {
    this.tone(520, 0.05, { type: 'triangle', gain: 0.05, endFreq: 340 });
  }

  select(): void {
    this.tone(440, 0.07, { type: 'triangle', gain: 0.06, endFreq: 587 });
  }

  cancel(): void {
    this.tone(360, 0.07, { type: 'triangle', gain: 0.05, endFreq: 240 });
  }

  move(mounted = false): void {
    const steps = mounted ? 4 : 3;
    const interval = mounted ? 0.075 : 0.095;
    for (let i = 0; i < steps; i++) {
      this.noise(0.045, {
        gain: mounted ? 0.055 : 0.035,
        cutoff: mounted ? 520 + (i % 2) * 140 : 340 + (i % 2) * 90,
        delay: i * interval,
      });
      this.tone(mounted ? 125 : 95, 0.04, {
        type: 'sine',
        gain: 0.045,
        endFreq: 55,
        delay: i * interval,
      });
    }
  }

  attack(crit = false, ranged = false): void {
    if (ranged) {
      this.tone(760, 0.09, { type: 'sine', gain: 0.05, endFreq: 290 });
      this.noise(0.11, { gain: 0.07, cutoff: 2200, delay: 0.09 });
    } else {
      this.noise(0.12, { gain: 0.09, cutoff: 2600 });
      this.tone(220, 0.14, { type: 'sawtooth', gain: 0.06, endFreq: 75 });
    }
    if (crit) {
      // Resonant bronze gong accent on critical hit
      this.tone(196, 0.42, { type: 'triangle', gain: 0.11, endFreq: 185, delay: 0.04 });
      this.tone(587, 0.3, { type: 'sine', gain: 0.07, endFreq: 554, delay: 0.04 });
    }
  }

  miss(): void {
    this.noise(0.08, { gain: 0.04, cutoff: 1400 });
    this.tone(290, 0.11, { type: 'sine', gain: 0.04, endFreq: 190 });
  }

  tactic(kind: 'fire' | 'water' | 'wind' | 'heal' | 'debuff' = 'fire'): void {
    if (kind === 'heal') {
      // Pentatonic rising chime (D5 - F#5 - A5 - D6)
      [587, 740, 880, 1175].forEach((f, idx) => {
        this.tone(f, 0.24, { type: 'sine', gain: 0.055, delay: idx * 0.06 });
      });
      return;
    }
    if (kind === 'fire') {
      this.noise(0.32, { gain: 0.1, cutoff: 750 });
      this.tone(180, 0.3, { type: 'sawtooth', gain: 0.06, endFreq: 90 });
      return;
    }
    if (kind === 'water') {
      this.noise(0.28, { gain: 0.08, cutoff: 1900 });
      this.tone(420, 0.26, { type: 'sine', gain: 0.055, endFreq: 220 });
      return;
    }
    if (kind === 'wind') {
      this.noise(0.3, { gain: 0.075, cutoff: 2800 });
      this.tone(640, 0.25, { type: 'triangle', gain: 0.05, endFreq: 310 });
      return;
    }
    // debuff
    [330, 294, 247].forEach((f, idx) => {
      this.tone(f, 0.18, { type: 'sawtooth', gain: 0.045, delay: idx * 0.06 });
    });
  }

  turnStart(): void {
    // Low classical war-horn fifth
    this.tone(147, 0.36, { type: 'triangle', gain: 0.075, endFreq: 146 });
    this.tone(220, 0.38, { type: 'triangle', gain: 0.06, endFreq: 218, delay: 0.08 });
  }

  victory(): void {
    [294, 370, 440, 587].forEach((f, idx) => {
      this.tone(f, 0.42, { type: 'triangle', gain: 0.08, delay: idx * 0.1 });
    });
  }

  defeat(): void {
    [294, 262, 220, 175].forEach((f, idx) => {
      this.tone(f, 0.4, { type: 'triangle', gain: 0.07, delay: idx * 0.14 });
    });
  }
}

export const sfx = new SoundEngine();
