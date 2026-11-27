---
name: gacha-loot-reveal-audio
description: >-
  Use this skill when implementing audio systems for Gacha pack opening, interactive foil tearing friction, suspenseful rarity anticipation sweeps, Mythic/Legendary card reveal stingers, card flip snaps, and duplicate shard shatter sounds.
---

# Gacha Pack Opening & Loot Reveal Audio System (`gacha-loot-reveal-audio`)

> **GitHub Inspirations & Benchmarks:**
> - [`WishSimulator/Genshin-Impact-Wish-Simulator`](https://github.com/WishSimulator/Genshin-Impact-Wish-Simulator) (**~1,100+ ⭐ Stars | ~320+ 🍴 Forks**) — Industry benchmark for gacha anticipation audio, rarity visual/audio pairing, and shooting star audio choreography.
> - [`shadorki/genshin-impact-wish-simulator`](https://github.com/shadorki/genshin-impact-wish-simulator) (**~735+ ⭐ Stars | ~160+ 🍴 Forks**) — Multi-pull audio state sequencing and card reveal queuing.
> - Hearthstone Card Pack Audio Engineering (Blizzard) — World-class physical pack tearing acoustics, card flip snaps, and legendary fanfare design.

Use this skill to transform gacha booster pack openings and card reveals into emotionally thrilling, dopamine-rich audiovisual experiences.

---

## 1. The Dopamine Audio Sequence

Every tier of reward requires distinct acoustic cues to build anticipation and payoff:

```mermaid
sequenceDiagram
    autonumber
    actor Player
    participant UI as Gacha UI
    participant Audio as GachaAudioEngine

    Player->>UI: Drag across Foil Seam
    UI->>Audio: playTearFriction(dragProgress)
    Note over Audio: Dynamic noise pitch increases with progress

    Player->>UI: Tear reaches 100% (Commit)
    UI->>Audio: playPackBurst()
    Note over Audio: Air release pop + sparkling glissando

    UI->>Audio: playAnticipationSweep(highestRarity)
    Note over Audio: Rising pitch sweep + bass hum

    UI->>Audio: playCardReveal(tier)
    Note over Audio: Common: Click / Rare: Chime / Mythic: Golden Choir Stinger!
```

---

## 2. Interactive Gacha Audio Engine

```typescript
// frontend/src/lib/audio/gachaAudio.ts

export type CardRarityTier = 'common' | 'rare' | 'epic' | 'legendary' | 'mythic';

export class GachaAudioEngine {
  private ctx: AudioContext | null = null;
  private frictionNoiseSource: AudioBufferSourceNode | null = null;
  private frictionFilter: BiquadFilterNode | null = null;
  private frictionGain: GainNode | null = null;

  private getCtx(): AudioContext {
    if (!this.ctx) {
      const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
      this.ctx = new AudioCtx();
    }
    if (this.ctx.state === 'suspended') this.ctx.resume();
    return this.ctx;
  }

  /**
   * 1. Foil Tear Friction (Progressive tactile crinkle)
   * Connects to pointer swipe drag (progress: 0.0 -> 1.0)
   */
  public updateTearFriction(progress: number) {
    const ctx = this.getCtx();

    if (!this.frictionNoiseSource) {
      // Create continuous noise loop for dragging
      const buffer = ctx.createBuffer(1, ctx.sampleRate, ctx.sampleRate);
      const data = buffer.getChannelData(0);
      for (let i = 0; i < buffer.length; i++) {
        data[i] = (Math.random() * 2 - 1) * 0.4;
      }

      this.frictionNoiseSource = ctx.createBufferSource();
      this.frictionNoiseSource.buffer = buffer;
      this.frictionNoiseSource.loop = true;

      this.frictionFilter = ctx.createBiquadFilter();
      this.frictionFilter.type = 'bandpass';
      this.frictionFilter.Q.setValueAtTime(3.0, ctx.currentTime);

      this.frictionGain = ctx.createGain();
      this.frictionGain.gain.setValueAtTime(0, ctx.currentTime);

      this.frictionNoiseSource.connect(this.frictionFilter);
      this.frictionFilter.connect(this.frictionGain);
      this.frictionGain.connect(ctx.destination);

      this.frictionNoiseSource.start();
    }

    if (this.frictionFilter && this.frictionGain) {
      const targetFreq = 400 + (progress * 2200); // 400Hz up to 2600Hz as tension builds
      const targetGain = Math.min(0.25, progress * 0.35);

      this.frictionFilter.frequency.setTargetAtTime(targetFreq, ctx.currentTime, 0.05);
      this.frictionGain.gain.setTargetAtTime(targetGain, ctx.currentTime, 0.05);
    }
  }

  public stopTearFriction() {
    if (this.frictionGain && this.ctx) {
      this.frictionGain.gain.setTargetAtTime(0, this.ctx.currentTime, 0.05);
    }
    setTimeout(() => {
      this.frictionNoiseSource?.stop();
      this.frictionNoiseSource?.disconnect();
      this.frictionNoiseSource = null;
    }, 100);
  }

  /**
   * 2. Pack Rip / Burst Pop
   */
  public playPackBurst() {
    this.stopTearFriction();
    const ctx = this.getCtx();
    const now = ctx.currentTime;

    // Pop Transient
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = 'sine';
    osc.frequency.setValueAtTime(380, now);
    osc.frequency.exponentialRampToValueAtTime(50, now + 0.12);

    gain.gain.setValueAtTime(0.5, now);
    gain.gain.exponentialRampToValueAtTime(0.001, now + 0.12);

    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start(now);
    osc.stop(now + 0.12);
  }

  /**
   * 3. Rarity Anticipation Beam (Rising Shepard-like sweep)
   */
  public playAnticipationBeam(highestTier: CardRarityTier) {
    const ctx = this.getCtx();
    const now = ctx.currentTime;
    const dur = highestTier === 'mythic' || highestTier === 'legendary' ? 1.8 : 1.0;

    const osc = ctx.createOscillator();
    const filter = ctx.createBiquadFilter();
    const gain = ctx.createGain();

    osc.type = 'sawtooth';
    filter.type = 'lowpass';

    osc.frequency.setValueAtTime(120, now);
    osc.frequency.exponentialRampToValueAtTime(highestTier === 'mythic' ? 950 : 580, now + dur);

    filter.frequency.setValueAtTime(200, now);
    filter.frequency.exponentialRampToValueAtTime(3500, now + dur);

    gain.gain.setValueAtTime(0.05, now);
    gain.gain.linearRampToValueAtTime(0.3, now + dur * 0.85);
    gain.gain.exponentialRampToValueAtTime(0.001, now + dur);

    osc.connect(filter);
    filter.connect(gain);
    gain.connect(ctx.destination);

    osc.start(now);
    osc.stop(now + dur);
  }

  /**
   * 4. Card Reveal Stinger by Rarity Tier
   */
  public playCardReveal(tier: CardRarityTier) {
    const ctx = this.getCtx();
    const now = ctx.currentTime;

    if (tier === 'common') {
      // Crisp subtle snap
      this.playCardSnap();
      return;
    }

    if (tier === 'rare') {
      // Two-note bright sparkle
      this.playToneChord([659.25, 987.77], 0.3); // E5, B5
      return;
    }

    if (tier === 'epic') {
      // Deep resonant triad with sparkle
      this.playToneChord([440, 554.37, 659.25, 880], 0.55); // A Major
      return;
    }

    if (tier === 'legendary' || tier === 'mythic') {
      // Golden Orchestral Stinger (Massive shimmer + bass drop)
      this.playMythicReveal();
    }
  }

  /**
   * Crisp physical card flip snap
   */
  public playCardSnap() {
    const ctx = this.getCtx();
    const now = ctx.currentTime;
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();

    osc.type = 'triangle';
    osc.frequency.setValueAtTime(800, now);
    osc.frequency.exponentialRampToValueAtTime(140, now + 0.06);

    gain.gain.setValueAtTime(0.28, now);
    gain.gain.exponentialRampToValueAtTime(0.001, now + 0.06);

    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start(now);
    osc.stop(now + 0.06);
  }

  private playToneChord(freqs: number[], duration: number) {
    const ctx = this.getCtx();
    const now = ctx.currentTime;

    freqs.forEach((freq, idx) => {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();

      osc.type = 'sine';
      osc.frequency.setValueAtTime(freq, now + idx * 0.04);

      gain.gain.setValueAtTime(0.18, now + idx * 0.04);
      gain.gain.exponentialRampToValueAtTime(0.001, now + idx * 0.04 + duration);

      osc.connect(gain);
      gain.connect(ctx.destination);

      osc.start(now + idx * 0.04);
      osc.stop(now + idx * 0.04 + duration);
    });
  }

  private playMythicReveal() {
    const ctx = this.getCtx();
    const now = ctx.currentTime;

    // Sub rumble
    const sub = ctx.createOscillator();
    const subGain = ctx.createGain();
    sub.type = 'sine';
    sub.frequency.setValueAtTime(100, now);
    sub.frequency.exponentialRampToValueAtTime(30, now + 0.8);
    subGain.gain.setValueAtTime(0.6, now);
    subGain.gain.exponentialRampToValueAtTime(0.001, now + 0.8);
    sub.connect(subGain);
    subGain.connect(ctx.destination);
    sub.start(now);
    sub.stop(now + 0.8);

    // Radiant Golden Arpeggio
    const mythicNotes = [523.25, 659.25, 783.99, 1046.50, 1318.51, 1567.98];
    mythicNotes.forEach((f, i) => {
      const osc = ctx.createOscillator();
      const g = ctx.createGain();
      osc.type = 'triangle';
      osc.frequency.setValueAtTime(f, now + i * 0.06);

      g.gain.setValueAtTime(0.22, now + i * 0.06);
      g.gain.exponentialRampToValueAtTime(0.001, now + i * 0.06 + 0.9);

      osc.connect(g);
      g.connect(ctx.destination);
      osc.start(now + i * 0.06);
      osc.stop(now + i * 0.06 + 0.9);
    });
  }

  /**
   * 5. Duplicate Shard Shatter Sound
   */
  public playShardShatter() {
    const ctx = this.getCtx();
    const now = ctx.currentTime;

    // Glass / Crystal high-frequency clinks
    for (let i = 0; i < 4; i++) {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      const delay = i * 0.035;

      osc.type = 'sine';
      osc.frequency.setValueAtTime(1800 + Math.random() * 800, now + delay);

      gain.gain.setValueAtTime(0.18, now + delay);
      gain.gain.exponentialRampToValueAtTime(0.001, now + delay + 0.14);

      osc.connect(gain);
      gain.connect(ctx.destination);

      osc.start(now + delay);
      osc.stop(now + delay + 0.14);
    }
  }
}

export const gachaAudio = new GachaAudioEngine();
```

---

## 3. Best Practices
- **Anticipation Gap**: Leave a 50-100ms silent "hit-stop" gap right before revealing a Mythic or Legendary card. The brief silence dramatically amplifies the perceived impact of the reveal fanfare.
- **Dynamic Panning**: If user swipes cards left or right, pan the audio to match the swipe exit trajectory (`StereoPannerNode.pan`).
