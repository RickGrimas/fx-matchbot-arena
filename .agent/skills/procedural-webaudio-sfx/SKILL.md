---
name: procedural-webaudio-sfx
description: >-
  Use this skill when generating zero-asset procedural sound effects (clicks, sci-fi sweeps, laser pops, coin chimes, explosions, alarms) directly using the native Web Audio API oscillators, noise generators, and ADSR envelopes without downloading external MP3/WAV files.
---

# Procedural Web Audio SFX Synthesizer (`procedural-webaudio-sfx`)

> **GitHub Inspirations & Benchmarks:**
> - [`increments/jsfxr`](https://github.com/increments/jsfxr) (**~1,500+ ⭐ Stars | ~600+ 🍴 Forks**) — JavaScript port of the legendary *sfxr* 8-bit procedural sound synthesizer used across thousands of indie web games.
> - [`Tonejs/Tone.js`](https://github.com/Tonejs/Tone.js) (**~14,500+ ⭐ Stars | ~1,550+ 🍴 Forks**) — Premier Web Audio synthesis framework for oscillators, envelopes, multi-effects, and algorithmic sound design.
> - [`KilledByAPixel/ZzFX`](https://github.com/KilledByAPixel/ZzFX) (**~2,400+ ⭐ Stars | ~190+ 🍴 Forks**) — Ultra-micro procedural sound effect generator designed for JavaScript code golf and lightweight web apps.

Use this skill when you need instant, zero-latency, zero-asset-download sound effects for UI micro-interactions, futuristic esports HUD elements, and game feedback without increasing bundle size.

---

## 1. Why Procedural Audio for Telegram Mini Apps?
1. **0 KB Network Payload**: No `.mp3` or `.wav` files to download over mobile 4G/5G.
2. **Instant Playback**: Zero buffering delay; synthesized on-demand on the audio hardware.
3. **Infinite Dynamic Variation**: Tweak frequency, attack, decay, and timbre in real time to match animation state.
4. **Zero Cache Invalidation Issues**: Works offline in airplane mode.

---

## 2. Procedural Sound Synthesizer Engine

A fully self-contained Web Audio synthesizer capable of generating tactical esports UI sounds:

```typescript
// frontend/src/lib/audio/proceduralSynth.ts

export class ProceduralSfx {
  private ctx: AudioContext | null = null;

  private getContext(): AudioContext {
    if (!this.ctx) {
      const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
      this.ctx = new AudioCtx();
    }
    if (this.ctx.state === 'suspended') {
      this.ctx.resume();
    }
    return this.ctx;
  }

  /**
   * Crisp tactical UI click (Mechanical / Cybernetic)
   */
  public playClick(frequency = 1200, duration = 0.04) {
    const ctx = this.getContext();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();

    osc.type = 'triangle';
    osc.frequency.setValueAtTime(frequency, ctx.currentTime);
    osc.frequency.exponentialRampToValueAtTime(180, ctx.currentTime + duration);

    gain.gain.setValueAtTime(0.3, ctx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + duration);

    osc.connect(gain);
    gain.connect(ctx.destination);

    osc.start();
    osc.stop(ctx.currentTime + duration);
  }

  /**
   * Gold Coin / Reward Chime (Two-tone crystal chime)
   */
  public playCoin() {
    const ctx = this.getContext();
    const now = ctx.currentTime;

    const playTone = (freq: number, start: number, dur: number) => {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();

      osc.type = 'sine';
      osc.frequency.setValueAtTime(freq, start);

      gain.gain.setValueAtTime(0.25, start);
      gain.gain.exponentialRampToValueAtTime(0.0001, start + dur);

      osc.connect(gain);
      gain.connect(ctx.destination);

      osc.start(start);
      osc.stop(start + dur);
    };

    // B5 (987.77 Hz) -> E6 (1318.51 Hz) sparkle
    playTone(987.77, now, 0.18);
    playTone(1318.51, now + 0.08, 0.35);
  }

  /**
   * Futuristic Sci-Fi Swoosh / Modal Open
   */
  public playSwoosh(direction: 'in' | 'out' = 'in') {
    const ctx = this.getContext();
    const now = ctx.currentTime;
    const dur = 0.16;

    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    const filter = ctx.createBiquadFilter();

    osc.type = 'sawtooth';
    filter.type = 'lowpass';

    if (direction === 'in') {
      osc.frequency.setValueAtTime(150, now);
      osc.frequency.exponentialRampToValueAtTime(650, now + dur);
      filter.frequency.setValueAtTime(400, now);
      filter.frequency.exponentialRampToValueAtTime(2500, now + dur);
    } else {
      osc.frequency.setValueAtTime(650, now);
      osc.frequency.exponentialRampToValueAtTime(120, now + dur);
      filter.frequency.setValueAtTime(2500, now);
      filter.frequency.exponentialRampToValueAtTime(300, now + dur);
    }

    gain.gain.setValueAtTime(0.15, now);
    gain.gain.exponentialRampToValueAtTime(0.001, now + dur);

    osc.connect(filter);
    filter.connect(gain);
    gain.connect(ctx.destination);

    osc.start(now);
    osc.stop(now + dur);
  }

  /**
   * Tactical Countdown Beep (3, 2, 1) and Go (Final High Beep)
   */
  public playCountdown(isFinal = false) {
    const ctx = this.getContext();
    const now = ctx.currentTime;
    const dur = isFinal ? 0.4 : 0.15;
    const freq = isFinal ? 880 : 440; // A5 for GO, A4 for ticks

    const osc = ctx.createOscillator();
    const gain = ctx.createGain();

    osc.type = 'sine';
    osc.frequency.setValueAtTime(freq, now);

    gain.gain.setValueAtTime(0.35, now);
    gain.gain.exponentialRampToValueAtTime(0.001, now + dur);

    osc.connect(gain);
    gain.connect(ctx.destination);

    osc.start(now);
    osc.stop(now + dur);
  }

  /**
   * Error / Buzz Vibration Sound
   */
  public playErrorBuzz() {
    const ctx = this.getContext();
    const now = ctx.currentTime;
    const dur = 0.22;

    const osc = ctx.createOscillator();
    const gain = ctx.createGain();

    osc.type = 'sawtooth';
    osc.frequency.setValueAtTime(110, now); // Low A2
    osc.frequency.linearRampToValueAtTime(80, now + dur);

    gain.gain.setValueAtTime(0.2, now);
    gain.gain.exponentialRampToValueAtTime(0.001, now + dur);

    osc.connect(gain);
    gain.connect(ctx.destination);

    osc.start(now);
    osc.stop(now + dur);
  }

  /**
   * Synthesized White Noise Impact (Chest thud / Hit punch)
   */
  public playImpactThud() {
    const ctx = this.getContext();
    const now = ctx.currentTime;
    const dur = 0.25;

    // Sub Bass Oscillator
    const osc = ctx.createOscillator();
    const oscGain = ctx.createGain();
    osc.type = 'sine';
    osc.frequency.setValueAtTime(120, now);
    osc.frequency.exponentialRampToValueAtTime(35, now + dur);

    oscGain.gain.setValueAtTime(0.6, now);
    oscGain.gain.exponentialRampToValueAtTime(0.001, now + dur);

    osc.connect(oscGain);
    oscGain.connect(ctx.destination);
    osc.start(now);
    osc.stop(now + dur);

    // Noise Transient Burst
    const bufferSize = ctx.sampleRate * 0.05;
    const noiseBuffer = ctx.createBuffer(1, bufferSize, ctx.sampleRate);
    const output = noiseBuffer.getChannelData(0);
    for (let i = 0; i < bufferSize; i++) {
      output[i] = Math.random() * 2 - 1;
    }

    const whiteNoise = ctx.createBufferSource();
    whiteNoise.buffer = noiseBuffer;

    const filter = ctx.createBiquadFilter();
    filter.type = 'lowpass';
    filter.frequency.setValueAtTime(800, now);
    filter.frequency.exponentialRampToValueAtTime(100, now + 0.05);

    const noiseGain = ctx.createGain();
    noiseGain.gain.setValueAtTime(0.3, now);
    noiseGain.gain.exponentialRampToValueAtTime(0.001, now + 0.05);

    whiteNoise.connect(filter);
    filter.connect(noiseGain);
    noiseGain.connect(ctx.destination);

    whiteNoise.start(now);
    whiteNoise.stop(now + 0.05);
  }
}

export const proceduralSfx = new ProceduralSfx();
```

---

## 3. Best Practices & Guidelines
- **Automatic Garbage Collection**: Always call `osc.stop(time)` and let Web Audio disconnect automatically after time elapses.
- **Ramp Smoothing**: Always use `exponentialRampToValueAtTime` or `linearRampToValueAtTime` when reducing gain to zero to avoid audible click/pop artifacts.
- **Never Hardcode Master Volume to 1.0**: Browser DAC clips and distorts above 0.8 gain when multiple sounds play simultaneously. Keep individual procedural nodes between 0.15 and 0.4 gain.
