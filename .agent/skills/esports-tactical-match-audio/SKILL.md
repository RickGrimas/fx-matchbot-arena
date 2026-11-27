---
name: esports-tactical-match-audio
description: >-
  Use this skill when designing tactical competitive Esports audio systems, PUBG/FPS matchmaking soundscapes, Match Found brass stingers, tension-building queue heartbeats, countdown timers, victory fanfares, and defeat drone acoustics.
---

# Tactical Esports Matchmaking & Combat Audio Engine (`esports-tactical-match-audio`)

> **GitHub Inspirations & Benchmarks:**
> - [`MengTo/Skills`](https://github.com/MengTo/Skills) (`game-audio`) (**~1,200+ 🍴 Forks**) — Game audio design system hierarchy, audio state machines, dynamic tension curves, and priority ducking.
> - [`colyseus/arena`](https://github.com/colyseus/arena) (**~350+ 🍴 Forks**) — Real-time competitive multiplayer game audio synchronization and matchmaking alert triggers.
> - Valve CS / Riot Valorant UI Sound Architectures — The industry-leading benchmark for competitive tactical shooter telemetry audio (Match Ready horn, round start countdown, bomb/point capture ticks, clutch victory fanfares).

Use this skill to give PUBG Mobile 1v1 players adrenaline-pumping, tournament-grade acoustic feedback throughout the competitive matchmaking lifecycle.

---

## 1. Tactical Match Lifecycle State Machine

A competitive 1v1 match follows distinct emotional audio phases:

```mermaid
stateDiagram-v2
    [*] --> QUEUE_IDLE
    QUEUE_IDLE --> SEARCHING: Tap "Find Match" (Tactical Radio Click)
    SEARCHING --> SEARCHING: Sub-bass Heartbeat Pulse (Every 1.2s)
    SEARCHING --> MATCH_FOUND: Opponent Located (Brass Horn + Sub Drop)
    MATCH_FOUND --> READY_COUNTDOWN: Both Accepted (3... 2... 1... Ticks)
    READY_COUNTDOWN --> IN_MATCH: Room Credentials Generated (Radio Static)
    IN_MATCH --> VICTORY: Win Verified (Golden Fanfare + Cheering Impact)
    IN_MATCH --> DEFEAT: Loss Verified (Heavy Sub Drone + Low Reverberation)
    IN_MATCH --> DISPUTE_ALERT: Dispute Raised (Tactical Klaxon Warning)
```

---

## 2. Competitive Match Audio Controller

A specialized audio controller for PUBG 1v1 matchmaking events:

```typescript
// frontend/src/lib/audio/tacticalMatchAudio.ts
import { proceduralSfx } from './proceduralSynth';

export class TacticalMatchAudio {
  private heartbeatInterval: number | null = null;
  private ctx: AudioContext | null = null;

  private getCtx(): AudioContext {
    if (!this.ctx) {
      const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
      this.ctx = new AudioCtx();
    }
    return this.ctx;
  }

  /**
   * 1. Searching Queue: Sub-bass Heartbeat
   * Builds subtle tension while player waits in matchmaking
   */
  public startQueueHeartbeat() {
    this.stopQueueHeartbeat();
    
    const beat = () => {
      const ctx = this.getCtx();
      if (ctx.state === 'suspended') ctx.resume();
      const now = ctx.currentTime;

      // Lub-Dub (Two quick low frequency sine pulses)
      const playPulse = (time: number, freq: number, gainVal: number) => {
        const osc = ctx.createOscillator();
        const gain = ctx.createGain();
        osc.type = 'sine';
        osc.frequency.setValueAtTime(freq, time);
        osc.frequency.exponentialRampToValueAtTime(30, time + 0.12);

        gain.gain.setValueAtTime(gainVal, time);
        gain.gain.exponentialRampToValueAtTime(0.001, time + 0.12);

        osc.connect(gain);
        gain.connect(ctx.destination);
        osc.start(time);
        osc.stop(time + 0.12);
      };

      playPulse(now, 68, 0.28);
      playPulse(now + 0.16, 55, 0.22);
    };

    beat();
    this.heartbeatInterval = window.setInterval(beat, 1400);
  }

  public stopQueueHeartbeat() {
    if (this.heartbeatInterval !== null) {
      clearInterval(this.heartbeatInterval);
      this.heartbeatInterval = null;
    }
  }

  /**
   * 2. MATCH FOUND: Massive Brass Horn + Sub-Bass Drop
   * The signature adrenaline spike when an opponent is matched
   */
  public playMatchFound() {
    this.stopQueueHeartbeat();
    const ctx = this.getCtx();
    const now = ctx.currentTime;

    // Heavy Sub Drop (Sub-bass impact)
    const subOsc = ctx.createOscillator();
    const subGain = ctx.createGain();
    subOsc.type = 'sine';
    subOsc.frequency.setValueAtTime(140, now);
    subOsc.frequency.exponentialRampToValueAtTime(32, now + 0.6);

    subGain.gain.setValueAtTime(0.7, now);
    subGain.gain.exponentialRampToValueAtTime(0.001, now + 0.6);

    subOsc.connect(subGain);
    subGain.connect(ctx.destination);
    subOsc.start(now);
    subOsc.stop(now + 0.6);

    // Layered Tactical Brass Chords (Sawtooth filtered)
    const chordFreqs = [220, 277.18, 329.63]; // A Minor / A Major power chord
    chordFreqs.forEach((freq) => {
      const osc = ctx.createOscillator();
      const filter = ctx.createBiquadFilter();
      const gain = ctx.createGain();

      osc.type = 'sawtooth';
      osc.frequency.setValueAtTime(freq, now);

      filter.type = 'lowpass';
      filter.frequency.setValueAtTime(300, now);
      filter.frequency.exponentialRampToValueAtTime(2200, now + 0.08);
      filter.frequency.exponentialRampToValueAtTime(400, now + 0.7);

      gain.gain.setValueAtTime(0.18, now);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.7);

      osc.connect(filter);
      filter.connect(gain);
      gain.connect(ctx.destination);

      osc.start(now);
      osc.stop(now + 0.7);
    });

    // Telegram Haptic Heavy Impact
    const tg = (window as unknown as { Telegram?: { WebApp?: { HapticFeedback?: { impactOccurred: (s: string) => void } } } }).Telegram?.WebApp?.HapticFeedback;
    tg?.impactOccurred('heavy');
  }

  /**
   * 3. Victory Fanfare (Triumphant brass stinger)
   */
  public playVictory() {
    const ctx = this.getCtx();
    const now = ctx.currentTime;

    const notes = [
      { f: 523.25, t: 0, d: 0.15 },    // C5
      { f: 659.25, t: 0.14, d: 0.15 }, // E5
      { f: 783.99, t: 0.28, d: 0.2 },  // G5
      { f: 1046.50, t: 0.45, d: 0.65 } // C6 (Sustained)
    ];

    notes.forEach(({ f, t, d }) => {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();

      osc.type = 'triangle';
      osc.frequency.setValueAtTime(f, now + t);

      gain.gain.setValueAtTime(0.3, now + t);
      gain.gain.exponentialRampToValueAtTime(0.001, now + t + d);

      osc.connect(gain);
      gain.connect(ctx.destination);

      osc.start(now + t);
      osc.stop(now + t + d);
    });
  }

  /**
   * 4. Defeat Somber Sub Drone
   */
  public playDefeat() {
    const ctx = this.getCtx();
    const now = ctx.currentTime;
    const dur = 1.1;

    const osc = ctx.createOscillator();
    const gain = ctx.createGain();

    osc.type = 'sawtooth';
    osc.frequency.setValueAtTime(98, now); // Low G2
    osc.frequency.exponentialRampToValueAtTime(45, now + dur);

    gain.gain.setValueAtTime(0.25, now);
    gain.gain.exponentialRampToValueAtTime(0.001, now + dur);

    const filter = ctx.createBiquadFilter();
    filter.type = 'lowpass';
    filter.frequency.setValueAtTime(400, now);
    filter.frequency.exponentialRampToValueAtTime(80, now + dur);

    osc.connect(filter);
    filter.connect(gain);
    gain.connect(ctx.destination);

    osc.start(now);
    osc.stop(now + dur);
  }

  /**
   * 5. Dispute Klaxon Siren
   */
  public playDisputeAlert() {
    const ctx = this.getCtx();
    const now = ctx.currentTime;

    for (let i = 0; i < 2; i++) {
      const start = now + (i * 0.24);
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();

      osc.type = 'square';
      osc.frequency.setValueAtTime(740, start);
      osc.frequency.linearRampToValueAtTime(520, start + 0.18);

      gain.gain.setValueAtTime(0.2, start);
      gain.gain.exponentialRampToValueAtTime(0.001, start + 0.18);

      osc.connect(gain);
      gain.connect(ctx.destination);

      osc.start(start);
      osc.stop(start + 0.18);
    }
  }
}

export const matchAudio = new TacticalMatchAudio();
```

---

## 3. Best Practices
- **Audio Ducking**: When `playMatchFound()` triggers, duck any ambient or queue audio by -12dB so the horn cuts through cleanly.
- **Auto Cleanup**: Always clear heartbeat timers when navigating away or when match ends to prevent audio leaks.
- **Haptic Pairing**: Pair every major tactical milestone (horn, countdown tick, victory) with Telegram WebApp haptic vibrations for physical impact.
