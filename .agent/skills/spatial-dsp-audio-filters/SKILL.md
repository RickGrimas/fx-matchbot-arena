---
name: spatial-dsp-audio-filters
description: >-
  Use this skill when implementing dynamic Web Audio DSP filters, low-pass acoustic muffling for modal dialogs (AAA pause menu effect), stereo spatial panning based on screen touch coordinates, dynamic audio ducking, and anti-fatigue pitch humanization.
---

# Spatial Web Audio DSP, Acoustic Filters & Dynamic Ducking (`spatial-dsp-audio-filters`)

> **GitHub Inspirations & Benchmarks:**
> - [`Tonejs/Tone.js`](https://github.com/Tonejs/Tone.js) (**~14,500+ ⭐ Stars | ~1,550+ 🍴 Forks**) — The industry standard for Web Audio signal graphs, DSP filter chains, envelopes, and dynamic ducking.
> - [`alemangui/pizzicato`](https://github.com/alemangui/pizzicato) (**~1,500+ ⭐ Stars | ~130+ 🍴 Forks**) — Lightweight Web Audio DSP effects framework (reverbs, lowpass, highpass, tremolo, spatial delays).
> - W3C Web Audio API Spatial & Biquad Filter Specifications (**~450+ 🍴 Forks**) — Hardware-accelerated native browser audio DSP routing.

Use this skill to elevate simple audio into a cinematic, spatially responsive, living acoustic environment inside web and Telegram Mini Apps.

---

## 1. Architectural Audio Graph & Filter Routing

All sounds route through a master acoustic bus featuring dynamic low-pass filtering and sidechain ducking:

```mermaid
flowchart LR
    Source1[UI Sound Node] --> PanNode[StereoPannerNode: X Screen Coord]
    Source2[Procedural Synth] --> PanNode
    BGM[Background Ambient] --> DuckGain[Ducking GainNode]
    
    PanNode --> ModalFilter[BiquadFilter: LowPass 20kHz -> 350Hz]
    DuckGain --> ModalFilter
    
    ModalFilter --> MasterGain[Master Volume Gain]
    MasterGain --> Destination([Device Speaker / Headphones])
```

---

## 2. Production Spatial DSP & Acoustic Controller

```typescript
// frontend/src/lib/audio/spatialDspEngine.ts

export class SpatialDspEngine {
  private ctx: AudioContext | null = null;
  private modalFilter: BiquadFilterNode | null = null;
  private masterGain: GainNode | null = null;
  private bgmGain: GainNode | null = null;
  private isModalMuffled: boolean = false;

  private initGraph() {
    if (this.ctx) return;

    const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
    this.ctx = new AudioCtx();

    // 1. Master Acoustic Low-Pass Filter (For AAA Pause / Modal Muffle)
    this.modalFilter = this.ctx.createBiquadFilter();
    this.modalFilter.type = 'lowpass';
    this.modalFilter.frequency.setValueAtTime(20000, this.ctx.currentTime); // Fully open

    // 2. Master Gain
    this.masterGain = this.ctx.createGain();
    this.masterGain.gain.setValueAtTime(0.85, this.ctx.currentTime);

    // 3. Ambient / BGM Ducking Bus
    this.bgmGain = this.ctx.createGain();
    this.bgmGain.gain.setValueAtTime(0.5, this.ctx.currentTime);

    // Routing
    this.bgmGain.connect(this.modalFilter);
    this.modalFilter.connect(this.masterGain);
    this.masterGain.connect(this.ctx.destination);
  }

  public getContext(): AudioContext {
    if (!this.ctx) this.initGraph();
    if (this.ctx!.state === 'suspended') this.ctx!.resume();
    return this.ctx!;
  }

  /**
   * Connect an audio node with spatial stereo panning based on screen touch coordinates
   * @param sourceNode The AudioNode generating sound
   * @param clientX Screen X coordinate (0 to window.innerWidth)
   */
  public attachSpatialPan(sourceNode: AudioNode, clientX?: number): AudioNode {
    const ctx = this.getContext();

    if (clientX !== undefined && ctx.createStereoPanner) {
      const panner = ctx.createStereoPanner();
      // Map 0 -> innerWidth to -0.85 -> +0.85 (softened stereo width for headphones)
      const panVal = Math.max(-0.85, Math.min(0.85, ((clientX / window.innerWidth) * 2 - 1) * 0.85));
      panner.pan.setValueAtTime(panVal, ctx.currentTime);

      sourceNode.connect(panner);
      panner.connect(this.modalFilter!);
      return panner;
    }

    sourceNode.connect(this.modalFilter!);
    return sourceNode;
  }

  /**
   * AAA Game Pause Menu Effect:
   * Smoothly muffles high frequencies when opening modals or drawers
   */
  public setModalMuffle(isMuffled: boolean, transitionSec = 0.25) {
    const ctx = this.getContext();
    this.isModalMuffled = isMuffled;

    if (!this.modalFilter) return;

    const targetFreq = isMuffled ? 420 : 20000; // 420Hz muffles highs, keeping low hum
    this.modalFilter.frequency.cancelScheduledValues(ctx.currentTime);
    this.modalFilter.frequency.exponentialRampToValueAtTime(targetFreq, ctx.currentTime + transitionSec);
  }

  /**
   * Dynamic Ducking:
   * Temporarily reduces background music/ambient volume during important alerts (Match Found, Siren)
   */
  public duckBgm(durationSec = 1.2, duckRatio = 0.15) {
    const ctx = this.getContext();
    if (!this.bgmGain) return;

    const now = ctx.currentTime;
    const originalVol = 0.5;

    this.bgmGain.gain.cancelScheduledValues(now);
    this.bgmGain.gain.setValueAtTime(this.bgmGain.gain.value, now);
    this.bgmGain.gain.linearRampToValueAtTime(originalVol * duckRatio, now + 0.08); // Duck down in 80ms
    this.bgmGain.gain.setValueAtTime(originalVol * duckRatio, now + durationSec - 0.2);
    this.bgmGain.gain.linearRampToValueAtTime(originalVol, now + durationSec); // Restore smoothly
  }

  /**
   * Anti-Fatigue Pitch Humanizer
   * Returns a detune value in cents (±60 cents ≈ ±3.5%) to make repetitive taps feel tactile and alive
   */
  public getOrganicDetune(): number {
    return (Math.random() - 0.5) * 70;
  }
}

export const spatialDsp = new SpatialDspEngine();
```

---

## 3. Integrating with SvelteKit Modals

When opening any modal dialog, sheet drawer, or inspection overlay, call `setModalMuffle(true)` to acoustically focus the player on the modal:

```svelte
<!-- Example Svelte 5 Modal -->
<script lang="ts">
  import { onMount, onDestroy } from 'svelte';
  import { spatialDsp } from '$lib/audio/spatialDspEngine';

  let { isOpen, close } = $props();

  $effect(() => {
    spatialDsp.setModalMuffle(isOpen);
  });

  onDestroy(() => {
    spatialDsp.setModalMuffle(false);
  });
</script>
```

---

## 4. Psychoacoustic Guidelines
- **Avoid Hard Stereo Extremes**: Never pan UI sounds 100% (-1.0 or +1.0) on headphones. An extreme pan causes cognitive dissonance. Limit stereo panning to `[-0.7, +0.7]`.
- **Low-pass Cutoff Frequency**: 350Hz – 450Hz is the sweet spot for the "behind glass / pause menu" acoustic dampening effect.
- **Ramp Times**: Never change filter frequencies instantaneously; always use exponential ramps over 150ms–250ms to prevent digital clicks.
