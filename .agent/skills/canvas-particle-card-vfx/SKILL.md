---
name: canvas-particle-card-vfx
description: >-
  Use this skill when building high-performance HTML5 Canvas and WebGL 2D particle effects for gaming cards, including floating Mythic/Legendary embers, pack-opening shockwave bursts, celebratory confetti/sparks, and zero-allocation object-pooled 60 FPS mobile VFX.
---

# Canvas & WebGL Particle VFX for Gaming Cards (`canvas-particle-card-vfx`)

> **GitHub Inspirations & Benchmarks:**
> - [`pixijs/pixijs`](https://github.com/pixijs/pixijs) (**~44,000+ ⭐ Stars | ~4,800+ 🍴 Forks**) — The fastest and most-forked 2D WebGL/Canvas rendering engine for browser games, particle emitters, and sprite VFX overlays.
> - [`catdad/canvas-confetti`](https://github.com/catdad/canvas-confetti) (**~12,800+ ⭐ Stars | ~465+ 🍴 Forks**) — Ultra-lightweight physics-driven Canvas particle burst engine for celebratory reward reveals.
> - [`tsparticles/tsparticles`](https://github.com/tsparticles/tsparticles) (**~9,000+ ⭐ Stars | ~950+ 🍴 Forks**) — Modular particle emitter framework used across gaming portals for ambient embers, starfields, and interactive cursor trails.

Use this skill to surround high-tier gaming cards and pack openings with dynamic 60 FPS particle VFX: rising golden embers, crimson plasma sparks, radial shockwaves, and celebratory loot bursts—without causing garbage-collection frame drops on mobile.

---

## 1. Architecture: Zero-GC Object-Pooled Canvas Emitter

Never instantiate `new Particle()` objects inside a `requestAnimationFrame` loop. Pre-allocate a fixed-size pool (e.g. `MAX_PARTICLES = 120`) and recycle inactive particles in-place:

```javascript
export class CardVfxEngine {
  constructor(canvas, { maxParticles = 120 } = {}) {
    this.canvas = canvas;
    this.ctx = canvas.getContext('2d', { alpha: true });
    this.maxParticles = maxParticles;
    this.pool = Array.from({ length: maxParticles }, () => ({
      active: false,
      x: 0,
      y: 0,
      vx: 0,
      vy: 0,
      size: 2,
      alpha: 1,
      decay: 0.015,
      color: '#fbbf24',
      turbulence: 0,
      phase: 0
    }));
    this.rafId = null;
    this.resize();
  }

  resize() {
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const rect = this.canvas.getBoundingClientRect();
    this.width = rect.width;
    this.height = rect.height;
    this.canvas.width = rect.width * dpr;
    this.canvas.height = rect.height * dpr;
    this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }

  spawn(config) {
    const p = this.pool.find((item) => !item.active);
    if (!p) return;
    p.active = true;
    p.x = config.x ?? this.width * 0.5;
    p.y = config.y ?? this.height * 0.5;
    p.vx = config.vx ?? (Math.random() - 0.5) * 2;
    p.vy = config.vy ?? -Math.random() * 2.5 - 0.8;
    p.size = config.size ?? Math.random() * 3 + 1.5;
    p.alpha = config.alpha ?? 1;
    p.decay = config.decay ?? 0.012 + Math.random() * 0.01;
    p.color = config.color ?? '#fbbf24';
    p.turbulence = config.turbulence ?? 0.04;
    p.phase = Math.random() * Math.PI * 2;
  }

  /**
   * Radial explosion burst for Pack Tear or Mythic Card Flip Apex
   */
  burst(x, y, { count = 45, colors = ['#fbbf24', '#ff2a5f', '#ffffff'], speed = 9 } = {}) {
    for (let i = 0; i < count; i++) {
      const angle = (Math.PI * 2 * i) / count + (Math.random() - 0.5) * 0.3;
      const vel = (0.35 + Math.random() * 0.65) * speed;
      this.spawn({
        x,
        y,
        vx: Math.cos(angle) * vel,
        vy: Math.sin(angle) * vel,
        size: Math.random() * 4 + 2,
        decay: 0.018 + Math.random() * 0.015,
        color: colors[i % colors.length],
        turbulence: 0.01
      });
    }
  }

  startAmbientEmbers(palette = ['#fbbf24', '#fde047', '#f59e0b']) {
    let frame = 0;
    const tick = () => {
      frame++;
      this.ctx.clearRect(0, 0, this.width, this.height);
      this.ctx.globalCompositeOperation = 'lighter'; // Additive glow blending!

      // Spawn rising ember along bottom/edges of card every 3 frames
      if (frame % 3 === 0) {
        this.spawn({
          x: this.width * (0.1 + Math.random() * 0.8),
          y: this.height * (0.85 + Math.random() * 0.15),
          vx: (Math.random() - 0.5) * 0.6,
          vy: -(1.0 + Math.random() * 1.8),
          size: 1.5 + Math.random() * 2.8,
          decay: 0.01 + Math.random() * 0.008,
          color: palette[Math.floor(Math.random() * palette.length)],
          turbulence: 0.05
        });
      }

      for (let i = 0; i < this.maxParticles; i++) {
        const p = this.pool[i];
        if (!p.active) continue;

        p.phase += 0.08;
        p.x += p.vx + Math.sin(p.phase) * p.turbulence * 12;
        p.y += p.vy;
        p.vx *= 0.97; // Air drag
        p.alpha -= p.decay;

        if (p.alpha <= 0) {
          p.active = false;
          continue;
        }

        // Draw glowing core + soft halo without expensive ctx.shadowBlur
        this.ctx.globalAlpha = p.alpha * 0.35;
        this.ctx.fillStyle = p.color;
        this.ctx.beginPath();
        this.ctx.arc(p.x, p.y, p.size * 2.4, 0, Math.PI * 2);
        this.ctx.fill();

        this.ctx.globalAlpha = p.alpha;
        this.ctx.fillStyle = '#ffffff';
        this.ctx.beginPath();
        this.ctx.arc(p.x, p.y, p.size * 0.75, 0, Math.PI * 2);
        this.ctx.fill();
      }

      this.rafId = requestAnimationFrame(tick);
    };
    this.rafId = requestAnimationFrame(tick);
  }

  destroy() {
    if (this.rafId) cancelAnimationFrame(this.rafId);
  }
}
```

---

## 2. Rarity-Matched Particle Presets

Configure the emitter based on the card's rarity tier:

| Rarity Tier | Particle Behavior | Color Palette | Max Active Particles |
| :--- | :--- | :--- | :--- |
| **Common / Rare** | None (or subtle 8-particle burst on first reveal only) | `['#00e5ff', '#bae6fd']` | `0 - 15` |
| **Epic** | Slow-drifting anti-gravity void motes with sinusoidal sway | `['#c084fc', '#e879f9', '#38bdf8']` | `35` |
| **Legendary** | Rising golden solar embers accelerating upward + warm halo | `['#fbbf24', '#fde047', '#fffbeb']` | `60` |
| **Mythic / Ultimate** | High-velocity crimson-gold plasma sparks + lightning arcs | `['#ff2a5f', '#fbbf24', '#ffffff']` | `90 - 120` |

---

## 3. Expanding Shockwave Ring & Light Pillar VFX

Pair canvas particles with an expanding shockwave ring when a Mythic/Legendary card lands:

```css
.vfx-shockwave {
  position: absolute;
  top: 50%;
  left: 50%;
  width: 24px;
  height: 24px;
  border-radius: 50%;
  border: 3px solid var(--tier-color, #fbbf24);
  transform: translate(-50%, -50%) scale(0.2);
  opacity: 1;
  pointer-events: none;
  mix-blend-mode: screen;
  animation: shockwaveExpand 0.65s cubic-bezier(0.16, 1, 0.3, 1) forwards;
}

@keyframes shockwaveExpand {
  0% {
    transform: translate(-50%, -50%) scale(0.2);
    opacity: 1;
    border-width: 6px;
  }
  100% {
    transform: translate(-50%, -50%) scale(22);
    opacity: 0;
    border-width: 0.5px;
  }
}
```

---

## 4. Critical Mobile Canvas Optimization Rules

1. **NEVER use `ctx.shadowBlur` on Mobile**: `ctx.shadowBlur` forces software Gaussian blur per particle and drops mobile FPS from 60 to 12 FPS. Always fake glow using `ctx.globalCompositeOperation = 'lighter'` and drawing two concentric circles (one larger at `0.35` alpha, one core at `1.0` alpha) or a pre-rendered offscreen sprite stamp.
2. **DPR Cap at `2.0`**: Always clamp `Math.min(window.devicePixelRatio, 2)` when sizing the backing store of `<canvas>`.
3. **Pause Offscreen Canvases**: Attach an `IntersectionObserver` and `document.visibilitychange` listener so particle loops immediately pause when scrolled out of view or when a modal closes.
