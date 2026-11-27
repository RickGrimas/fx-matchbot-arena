---
name: ui-sound-effects-system
description: >-
  Use this skill when building a production-grade Web Audio UI sound design system, audio sprite manager, Telegram Mini App haptic-audio synchronizer, mobile AudioContext unlocker, and volume/mute state controller for web applications.
---

# UI Sound Effects Architecture & Audio Sprite Engine (`ui-sound-effects-system`)

> **GitHub Inspirations & Benchmarks:**
> - [`goldfire/howler.js`](https://github.com/goldfire/howler.js) (**~24,500+ ⭐ Stars | ~2,800+ 🍴 Forks**) — The gold standard for modern web audio, audio sprites, sound pooling, fallbacks, and mobile autoplay unlocking.
> - [`joshwcomeau/use-sound`](https://github.com/joshwcomeau/use-sound) (**~2,800+ ⭐ Stars | ~160+ 🍴 Forks**) — The premier UI sound design library for web micro-interactions, dynamic pitch shifting, and low-latency feedback.
> - [`pixijs/sound`](https://github.com/pixijs/sound) (**~1,400+ ⭐ Stars | ~210+ 🍴 Forks**) — High-performance game UI sound manager with Web Audio API filters, ducking, and channel groups.

Use this skill to orchestrate instant, tactile, satisfying acoustic feedback for every button click, tab transition, toggle, modal open, and swipe action in web and Telegram Mini Apps.

---

## 1. Core Architecture: Global UI Sound Manager

In mobile browsers and Telegram WebApp (especially iOS WebKit), an `AudioContext` starts in a `suspended` state and will fail silently unless unlocked on the **first user gesture** (tap/click).

```mermaid
flowchart TD
    UserTouch([First Touch / Click]) --> Unlock[Resume AudioContext]
    Unlock --> Ready[Audio Engine Ready]
    
    Action[UI Action: Click / Hover / Toggle] --> MuteCheck{Is SFX Muted?}
    MuteCheck -- Yes --> Skip[Do Nothing]
    MuteCheck -- No --> PitchVar[Apply Micro Pitch Detune ±5%]
    PitchVar --> Haptic[Trigger Telegram Haptic Feedback]
    Haptic --> PlayNode[Play WebAudio Buffer / Sprite]
    PlayNode --> Out([Speakers / Headphones])
```

---

## 2. Production Audio Sprite & UI Sound Controller

Save bandwidth and latency by bundling dozens of small UI clicks into a single audio sprite:

```typescript
// frontend/src/lib/audio/soundManager.ts
export type SoundEffectId = 
  | 'tap' 
  | 'click_heavy' 
  | 'tab_switch' 
  | 'modal_open' 
  | 'modal_close' 
  | 'toggle_on' 
  | 'toggle_off' 
  | 'success_chime' 
  | 'error_buzz' 
  | 'coin_pickup';

interface SpriteMap {
  [key: string]: [number, number]; // [startTimeMs, durationMs]
}

const UI_SPRITES: SpriteMap = {
  tap: [0, 80],
  click_heavy: [120, 140],
  tab_switch: [300, 100],
  modal_open: [450, 180],
  modal_close: [680, 160],
  toggle_on: [880, 90],
  toggle_off: [1020, 90],
  success_chime: [1150, 420],
  error_buzz: [1620, 280],
  coin_pickup: [1950, 320]
};

export class UiSoundEngine {
  private ctx: AudioContext | null = null;
  private spriteBuffer: AudioBuffer | null = null;
  private isMuted: boolean = false;
  private volume: number = 0.8;
  private isUnlocked: boolean = false;

  constructor() {
    this.isMuted = localStorage.getItem('fx_sfx_muted') === 'true';
    const savedVol = localStorage.getItem('fx_sfx_volume');
    if (savedVol !== null) this.volume = parseFloat(savedVol);
  }

  /**
   * Must be called during first interaction: pointerdown/touchstart/click
   */
  public async unlock(): Promise<void> {
    if (this.isUnlocked && this.ctx?.state === 'running') return;
    
    if (!this.ctx) {
      const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
      this.ctx = new AudioCtx();
    }

    if (this.ctx.state === 'suspended') {
      await this.ctx.resume();
    }

    // Play a silent 1-sample buffer to satisfy iOS WebKit
    const buffer = this.ctx.createBuffer(1, 1, 22050);
    const source = this.ctx.createBufferSource();
    source.buffer = buffer;
    source.connect(this.ctx.destination);
    source.start(0);

    this.isUnlocked = true;
  }

  public async loadSprite(url: string): Promise<void> {
    if (!this.ctx) await this.unlock();
    try {
      const res = await fetch(url);
      const arrayBuf = await res.arrayBuffer();
      this.spriteBuffer = await this.ctx!.decodeAudioData(arrayBuf);
    } catch (err) {
      console.warn('[SoundEngine] Failed to load audio sprite:', err);
    }
  }

  public play(id: SoundEffectId, options: { pitchShift?: boolean; volumeMult?: number } = {}) {
    if (this.isMuted || !this.ctx || !this.spriteBuffer) return;
    if (this.ctx.state === 'suspended') {
      this.ctx.resume();
    }

    const sprite = UI_SPRITES[id];
    if (!sprite) return;

    const [startMs, durationMs] = sprite;
    const startSec = startMs / 1000;
    const durationSec = durationMs / 1000;

    const source = this.ctx.createBufferSource();
    source.buffer = this.spriteBuffer;

    // Pitch detune (prevents repetitive "machine gun" listener fatigue)
    if (options.pitchShift !== false) {
      // ±4% random detuning creates an organic tactile response
      const randomDetune = (Math.random() - 0.5) * 80; // in cents
      source.detune.setValueAtTime(randomDetune, this.ctx.currentTime);
    }

    const gainNode = this.ctx.createGain();
    const finalVolume = this.volume * (options.volumeMult ?? 1);
    gainNode.gain.setValueAtTime(finalVolume, this.ctx.currentTime);

    source.connect(gainNode);
    gainNode.connect(this.ctx.destination);

    source.start(this.ctx.currentTime, startSec, durationSec);

    // Sync with Telegram Mini App Haptics if available
    this.triggerHaptic(id);
  }

  private triggerHaptic(id: SoundEffectId) {
    const tg = (window as unknown as { Telegram?: { WebApp?: { HapticFeedback?: { impactOccurred: (style: string) => void; notificationOccurred: (type: string) => void } } } }).Telegram?.WebApp?.HapticFeedback;
    if (!tg) return;

    switch (id) {
      case 'tap':
      case 'tab_switch':
        tg.impactOccurred('light');
        break;
      case 'click_heavy':
      case 'toggle_on':
        tg.impactOccurred('medium');
        break;
      case 'success_chime':
      case 'coin_pickup':
        tg.notificationOccurred('success');
        break;
      case 'error_buzz':
        tg.notificationOccurred('error');
        break;
    }
  }

  public toggleMute(): boolean {
    this.isMuted = !this.isMuted;
    localStorage.setItem('fx_sfx_muted', String(this.isMuted));
    return this.isMuted;
  }

  public setVolume(val: number) {
    this.volume = Math.max(0, Math.min(1, val));
    localStorage.setItem('fx_sfx_volume', String(this.volume));
  }
}

export const soundManager = new UiSoundEngine();
```

---

## 3. Svelte 5 Declarative Directive (`use:sound`)

Create a lightweight Svelte action to wire any button or interactive element to sound effects without boilerplate:

```svelte
<!-- Example Svelte 5 Usage -->
<script lang="ts">
  import { sound } from '$lib/audio/soundAction';
</script>

<button use:sound={{ event: 'tap', haptic: true }} class="hud-btn">
  Select Weapon
</button>

<button use:sound={{ event: 'click_heavy', volume: 1.2 }} class="hud-btn-primary">
  Search 1v1 Match
</button>
```

```typescript
// frontend/src/lib/audio/soundAction.ts
import { soundManager, type SoundEffectId } from './soundManager';

interface SoundActionParams {
  event?: SoundEffectId;
  trigger?: 'click' | 'pointerdown' | 'mouseenter';
  volume?: number;
}

export function sound(node: HTMLElement, params: SoundActionParams = {}) {
  const soundId = params.event || 'tap';
  const trigger = params.trigger || 'click';

  const handler = () => {
    soundManager.unlock();
    soundManager.play(soundId, { volumeMult: params.volume });
  };

  node.addEventListener(trigger, handler);

  return {
    update(newParams: SoundActionParams) {
      // Update config if reactive props change
    },
    destroy() {
      node.removeEventListener(trigger, handler);
    }
  };
}
```

---

## 4. Key Performance Guidelines
- **Combine Assets**: Never load 30 individual `.mp3` files; pack them into a single 96kbps AAC/MP3 sprite.
- **Micro Detuning**: Always randomize pitch between 0.96x and 1.04x for rapid taps.
- **Telegram Battery Saving**: Stop all sound buffers immediately when user switches tabs (`document.visibilityState === 'hidden'`).
