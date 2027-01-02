const THROTTLE: Record<string, number> = {
  hit: 0.14,
  bow: 0.11,
  siege: 0.18,
  alert: 1.2,
}

export function createAudio(options: { sound: boolean; music: number; fx: number }) {
  const track = new Audio('/emberfall.mp3')
  track.loop = true
  document.body.append(track)
  let audio: AudioContext | undefined
  let noiseBuffer: AudioBuffer | undefined
  const lastPlayed: Record<string, number> = {}

  function ensureNoise(ctx: AudioContext) {
    if (!noiseBuffer) {
      const length = Math.floor(ctx.sampleRate * 1.2)
      const buf = ctx.createBuffer(1, length, ctx.sampleRate)
      const data = buf.getChannelData(0)
      for (let i = 0; i < length; i++) data[i] = Math.random() * 2 - 1
      noiseBuffer = buf
    }
    return noiseBuffer
  }

  function syncAudio() {
    track.volume = options.music
    if (!options.sound) track.pause()
    else if (audio && track.paused) void track.play().catch(() => {})
  }
  function unlock() {
    if (!audio) {
      audio = new AudioContext()
      ensureNoise(audio)
    }
    if (audio.state === 'suspended') void audio.resume()
    syncAudio()
  }
  window.addEventListener('pointerdown', unlock)
  window.addEventListener('keydown', unlock)

  function tone(
    ctx: AudioContext,
    type: OscillatorType,
    freq: number,
    endFreq: number,
    start: number,
    dur: number,
    vol: number,
    attack = 0.008,
    filter?: { type: BiquadFilterType; freq: number; q?: number },
  ) {
    const osc = ctx.createOscillator()
    const gain = ctx.createGain()
    osc.type = type
    osc.frequency.setValueAtTime(Math.max(20, freq), start)
    osc.frequency.exponentialRampToValueAtTime(Math.max(20, endFreq), start + dur)
    const peak = Math.max(0.0002, vol * options.fx)
    gain.gain.setValueAtTime(0.0001, start)
    gain.gain.linearRampToValueAtTime(peak, start + Math.min(attack, dur * 0.35))
    gain.gain.exponentialRampToValueAtTime(0.0001, start + dur)
    let node: AudioNode = osc
    if (filter) {
      const bq = ctx.createBiquadFilter()
      bq.type = filter.type
      bq.frequency.setValueAtTime(filter.freq, start)
      if (filter.q) bq.Q.value = filter.q
      node.connect(bq)
      node = bq
    }
    node.connect(gain).connect(ctx.destination)
    osc.start(start)
    osc.stop(start + dur + 0.02)
  }

  function noise(
    ctx: AudioContext,
    filterType: BiquadFilterType,
    freq: number,
    q: number,
    start: number,
    dur: number,
    vol: number,
    endFreq?: number,
    attack = 0.005,
  ) {
    const src = ctx.createBufferSource()
    src.buffer = ensureNoise(ctx)
    const filter = ctx.createBiquadFilter()
    filter.type = filterType
    filter.frequency.setValueAtTime(freq, start)
    if (endFreq) filter.frequency.exponentialRampToValueAtTime(Math.max(40, endFreq), start + dur)
    filter.Q.value = q
    const gain = ctx.createGain()
    const peak = Math.max(0.0002, vol * options.fx)
    gain.gain.setValueAtTime(0.0001, start)
    gain.gain.linearRampToValueAtTime(peak, start + Math.min(attack, dur * 0.3))
    gain.gain.exponentialRampToValueAtTime(0.0001, start + dur)
    src.connect(filter).connect(gain).connect(ctx.destination)
    src.start(start)
    src.stop(start + dur + 0.02)
  }

  function sound(kind: string) {
    if (!audio || !options.sound || !options.fx) return
    const now = audio.currentTime
    const minGap = THROTTLE[kind]
    if (minGap !== undefined) {
      if (now - (lastPlayed[kind] ?? -Infinity) < minGap) return
      lastPlayed[kind] = now
    }
    const ctx = audio
    switch (kind) {
      case 'hit':
        tone(ctx, 'triangle', 260, 62, now, 0.11, 0.075, 0.003)
        tone(ctx, 'square', 690, 210, now, 0.06, 0.03, 0.002, {
          type: 'bandpass',
          freq: 1450,
          q: 2.8,
        })
        noise(ctx, 'bandpass', 1800, 1.8, now, 0.085, 0.06, 620, 0.002)
        break
      case 'bow':
        tone(ctx, 'triangle', 520, 165, now, 0.09, 0.05, 0.003)
        tone(ctx, 'sine', 240, 120, now, 0.11, 0.03, 0.004)
        noise(ctx, 'highpass', 2400, 1.2, now, 0.12, 0.048, 4200, 0.006)
        break
      case 'siege':
        tone(ctx, 'sine', 124, 28, now, 0.42, 0.13, 0.006)
        tone(ctx, 'triangle', 210, 48, now, 0.24, 0.07, 0.004)
        noise(ctx, 'lowpass', 680, 1.1, now, 0.46, 0.11, 140, 0.008)
        break
      case 'click':
        tone(ctx, 'sine', 960, 520, now, 0.055, 0.055, 0.002)
        noise(ctx, 'highpass', 3200, 1.0, now, 0.025, 0.025, undefined, 0.001)
        break
      case 'order':
        tone(ctx, 'triangle', 440, 520, now, 0.075, 0.055, 0.005)
        tone(ctx, 'sine', 660, 590, now + 0.028, 0.085, 0.045, 0.005)
        break
      case 'ready':
        tone(ctx, 'triangle', 523, 523, now, 0.22, 0.06, 0.008)
        tone(ctx, 'sine', 659, 659, now + 0.075, 0.26, 0.06, 0.008)
        tone(ctx, 'triangle', 784, 784, now + 0.15, 0.34, 0.055, 0.01)
        break
      case 'strike':
        tone(ctx, 'sawtooth', 420, 48, now, 0.45, 0.085, 0.005, {
          type: 'lowpass',
          freq: 1400,
          q: 1.5,
        })
        tone(ctx, 'triangle', 220, 38, now, 0.5, 0.095, 0.004)
        noise(ctx, 'bandpass', 2200, 0.9, now, 0.36, 0.09, 260, 0.004)
        break
      case 'heal':
        tone(ctx, 'sine', 392, 587, now, 0.45, 0.05, 0.04)
        tone(ctx, 'triangle', 587, 880, now + 0.06, 0.5, 0.05, 0.05)
        noise(ctx, 'highpass', 3000, 0.8, now, 0.42, 0.022, 5200, 0.06)
        break
      case 'haste':
        tone(ctx, 'triangle', 310, 620, now, 0.34, 0.055, 0.02)
        tone(ctx, 'sine', 465, 930, now + 0.04, 0.32, 0.04, 0.02)
        noise(ctx, 'bandpass', 900, 1.4, now, 0.36, 0.045, 2900, 0.03)
        break
      case 'soul':
        tone(ctx, 'sawtooth', 148, 296, now, 0.72, 0.045, 0.08, {
          type: 'lowpass',
          freq: 760,
          q: 2.2,
        })
        tone(ctx, 'triangle', 222, 512, now + 0.06, 0.76, 0.05, 0.09)
        noise(ctx, 'bandpass', 520, 2.0, now, 0.68, 0.04, 1480, 0.08)
        break
      case 'error':
        tone(ctx, 'sawtooth', 195, 165, now, 0.09, 0.05, 0.004, {
          type: 'lowpass',
          freq: 520,
          q: 1.5,
        })
        tone(ctx, 'sawtooth', 165, 132, now + 0.095, 0.12, 0.05, 0.004, {
          type: 'lowpass',
          freq: 460,
          q: 1.5,
        })
        break
      case 'alert':
        tone(ctx, 'triangle', 580, 740, now, 0.13, 0.075, 0.008)
        tone(ctx, 'sine', 870, 990, now, 0.13, 0.05, 0.008)
        tone(ctx, 'triangle', 580, 740, now + 0.18, 0.16, 0.075, 0.008)
        tone(ctx, 'sine', 870, 990, now + 0.18, 0.16, 0.05, 0.008)
        noise(ctx, 'bandpass', 1200, 2.4, now, 0.09, 0.025, 1800, 0.005)
        break
      default:
        tone(ctx, 'triangle', 550, 395, now, 0.13, 0.05, 0.006)
        break
    }
  }

  return { sound, syncAudio }
}
