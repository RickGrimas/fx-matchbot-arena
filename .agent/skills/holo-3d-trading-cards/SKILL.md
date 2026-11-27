---
name: holo-3d-trading-cards
description: >-
  Use this skill when building interactive 3D trading cards, holographic foil effects, rainbow/cosmos/radiant shaders, 3D tilt parallax, glare overlays, and touch/gyroscope card inspection UIs inspired by simeydotme/pokemon-cards-css and vanilla-tilt.js.
---

# Holographic & 3D Trading Card Effects (`holo-3d-trading-cards`)

> **GitHub Inspirations & Benchmarks:**
> - [`simeydotme/pokemon-cards-css`](https://github.com/simeydotme/pokemon-cards-css) (**~8,200+ ⭐ Stars | ~950+ 🍴 Forks**) — The gold-standard open-source reference for CSS 3D transforms, `color-dodge` holographic foils, radial glare, and multi-layered trading card shaders.
> - [`micku7zu/vanilla-tilt.js`](https://github.com/micku7zu/vanilla-tilt.js) (**~4,000+ ⭐ Stars | ~180+ 🍴 Forks**) — High-performance, dependency-free 3D tilt, glare, and mobile gyroscope parallax engine.

Use this skill to create tactile, collector-grade 3D trading cards (PUBG Esports pro player cards, TDM weapon skins, RPG hero cards) with real-time pointer/touch tracking, multi-layered depth parallax, and authentic holographic foil finishes.

---

## 1. Core Architecture: Reactive CSS Custom Properties

Drive all 3D rotations, glare coordinates, and holographic gradient shifts from a unified set of CSS custom properties updated at 60 FPS via `pointermove`:

| CSS Variable | Range | Purpose |
| :--- | :--- | :--- |
| `--pointer-x` | `0%` to `100%` | Horizontal pointer position across the card face |
| `--pointer-y` | `0%` to `100%` | Vertical pointer position across the card face |
| `--pointer-from-center` | `0.0` to `1.0` | Normalized Euclidean distance from card center (`hypot`) |
| `--pointer-from-top` | `0.0` to `1.0` | Normalized vertical ratio (`0` = top, `1` = bottom) |
| `--pointer-from-left` | `0.0` to `1.0` | Normalized horizontal ratio (`0` = left, `1` = right) |
| `--rotate-x` | `-20deg` to `20deg` | Pitch rotation around X-axis |
| `--rotate-y` | `-20deg` to `20deg` | Yaw rotation around Y-axis |
| `--background-x` | `30%` to `70%` | Parallax-shifted X coordinate for holo foil layers |
| `--background-y` | `30%` to `70%` | Parallax-shifted Y coordinate for holo foil layers |
| `--card-opacity` | `0.0` to `1.0` | Intensity of foil & glare overlays when active/hovered |

---

## 2. DOM Layer Stack for Collector Cards

Always structure a 3D holographic card into 5 distinct composited layers inside a `preserve-3d` rotator:

```html
<div class="tcg-card" data-rarity="mythic">
  <div class="tcg-card__translater">
    <div class="tcg-card__rotator">
      <!-- Layer 1: Base Card Artwork & Frame -->
      <div class="tcg-card__base">
        <img class="tcg-card__bg" src="/assets/bg-arena.webp" alt="" />
        <!-- Layer 2: Character Cutout (Pop-out 3D Parallax) -->
        <img class="tcg-card__character" src="/assets/player-cutout.webp" alt="Player" />
        <!-- Layer 3: Tactical HUD Stats & Rarity Badge (Deepest Z-plane) -->
        <div class="tcg-card__hud">
          <span class="tcg-card__tier-badge">MYTHIC</span>
          <h3 class="tcg-card__title">TDM CONQUEROR</h3>
        </div>
      </div>
      <!-- Layer 4: Holographic Foil Shader Overlay -->
      <div class="tcg-card__shine"></div>
      <!-- Layer 5: Specular Glare Spotlight -->
      <div class="tcg-card__glare"></div>
    </div>
  </div>
</div>
```

---

## 3. Production CSS: 3D Tilt, Multi-Layer Depth & Holographic Foils

```css
:root {
  --sunpillar-1: hsl(2, 100%, 73%);
  --sunpillar-2: hsl(53, 100%, 69%);
  --sunpillar-3: hsl(93, 100%, 69%);
  --sunpillar-4: hsl(176, 100%, 76%);
  --sunpillar-5: hsl(228, 100%, 74%);
  --sunpillar-6: hsl(283, 100%, 73%);
}

.tcg-card {
  --pointer-x: 50%;
  --pointer-y: 50%;
  --pointer-from-center: 0;
  --rotate-x: 0deg;
  --rotate-y: 0deg;
  --background-x: 50%;
  --background-y: 50%;
  --card-opacity: 0;

  width: 280px;
  aspect-ratio: 0.718; /* Standard trading card ratio */
  perspective: 900px;
  transform: translate3d(0, 0, 0.1px);
  touch-action: none;
  user-select: none;
}

.tcg-card__rotator {
  position: relative;
  width: 100%;
  height: 100%;
  border-radius: 16px;
  transform-style: preserve-3d;
  transform: rotateY(var(--rotate-x)) rotateX(var(--rotate-y));
  transition: transform 0.12s cubic-bezier(0.22, 1, 0.36, 1), box-shadow 0.3s ease;
  will-change: transform;
  box-shadow:
    0 20px 40px -15px rgba(0, 0, 0, 0.75),
    0 0 24px -4px rgba(255, 190, 60, calc(0.2 + var(--pointer-from-center) * 0.4));
}

/* Z-Depth Separation for Character & HUD (3D Pop-Out Effect) */
.tcg-card__character {
  transform: translateZ(28px) scale(0.96);
  transition: transform 0.25s ease-out;
  pointer-events: none;
}

.tcg-card__hud {
  transform: translateZ(45px);
  pointer-events: none;
}

/* Layer 4: Secret Rare / Mythic Rainbow Foil (.tcg-card__shine) */
.tcg-card__shine {
  position: absolute;
  inset: 0;
  border-radius: inherit;
  overflow: hidden;
  pointer-events: none;
  opacity: var(--card-opacity);
  mix-blend-mode: color-dodge;
  background-image:
    repeating-linear-gradient(
      110deg,
      var(--sunpillar-1) 5%,
      var(--sunpillar-2) 10%,
      var(--sunpillar-3) 15%,
      var(--sunpillar-4) 20%,
      var(--sunpillar-5) 25%,
      var(--sunpillar-6) 30%,
      var(--sunpillar-1) 35%
    ),
    repeating-linear-gradient(
      -45deg,
      rgba(0, 0, 0, 0.85) 0%,
      rgba(0, 0, 0, 0.85) 4%,
      rgba(255, 255, 255, 0.75) 5%,
      rgba(0, 0, 0, 0.85) 6%,
      rgba(0, 0, 0, 0.85) 10%
    ),
    radial-gradient(
      farthest-corner circle at var(--pointer-x) var(--pointer-y),
      rgba(255, 255, 255, 0.85) 10%,
      rgba(255, 255, 255, 0.15) 45%,
      rgba(0, 0, 0, 0.9) 90%
    );
  background-size: 300% 300%, 200% 200%, 150% 150%;
  background-position:
    calc(50% + (var(--background-x) - 50%) * 1.8) calc(50% + (var(--background-y) - 50%) * 1.8),
    var(--background-x) var(--background-y),
    var(--pointer-x) var(--pointer-y);
  background-blend-mode: overlay, hard-light, normal;
  filter: brightness(calc(0.65 + var(--pointer-from-center) * 0.45)) contrast(2.2) saturate(1.4);
}

/* Layer 5: Specular Glare Overlay (.tcg-card__glare) */
.tcg-card__glare {
  position: absolute;
  inset: 0;
  border-radius: inherit;
  pointer-events: none;
  opacity: calc(var(--card-opacity) * 0.75);
  mix-blend-mode: overlay;
  background-image: radial-gradient(
    farthest-corner circle at var(--pointer-x) var(--pointer-y),
    hsla(0, 0%, 100%, 0.85) 10%,
    hsla(0, 0%, 100%, 0.45) 25%,
    hsla(0, 0%, 0%, 0.65) 85%
  );
}
```

---

## 4. Rarity-Specific Foil Recipes

Customize `.tcg-card__shine` based on `data-rarity`:

1. **Rare (`data-rarity="rare"`) — Reverse Holo Metallic**:
   - Single diagonal metallic sheen using `linear-gradient(125deg, transparent 35%, rgba(0, 229, 255, 0.5) 48%, rgba(255, 255, 255, 0.8) 50%, transparent 65%)`.
   - `mix-blend-mode: plus-lighter` or `screen`.
2. **Epic (`data-rarity="epic"`) — Cosmos / Galaxy Holo**:
   - Combine a tiled starfield/nebula mask with `repeating-linear-gradient` purple/magenta/cyan spectrum (`#c084fc`, `#ec4899`, `#38bdf8`).
3. **Legendary (`data-rarity="legendary"`) — Gold Anisotropic Etched Foil**:
   - Cross-hatched micro-ridge gradients (`45deg` and `-45deg`) tinted with warm solar gold (`#fde047`, `#f59e0b`, `#fffbeb`) and high `contrast(2.8)`.
4. **Mythic (`data-rarity="mythic"`) — Secret Rare Radiant Prismatic**:
   - Full 6-pillar sunpillar spectrum + diagonal diffraction grating + masked character cutout so the background and border shimmer while the character remains crisp.

---

## 5. Interactive Controller (Pointer, Touch & Gyroscope Spring Reset)

```javascript
export function bindHoloCardController(cardEl, { maxTilt = 18 } = {}) {
  let rafId = null;

  const updateVars = (clientX, clientY) => {
    const rect = cardEl.getBoundingClientRect();
    const x = Math.max(0, Math.min(1, (clientX - rect.left) / rect.width));
    const y = Math.max(0, Math.min(1, (clientY - rect.top) / rect.height));

    const percentX = Math.round(x * 100);
    const percentY = Math.round(y * 100);
    const centerX = x - 0.5;
    const centerY = y - 0.5;
    const hyp = Math.min(1, Math.hypot(centerX, centerY) / 0.7071);

    const rotateX = (centerX * maxTilt * 2).toFixed(2);
    const rotateY = (-centerY * maxTilt * 2).toFixed(2);
    const bgX = (35 + x * 30).toFixed(1);
    const bgY = (35 + y * 30).toFixed(1);

    if (rafId) cancelAnimationFrame(rafId);
    rafId = requestAnimationFrame(() => {
      cardEl.style.setProperty('--pointer-x', `${percentX}%`);
      cardEl.style.setProperty('--pointer-y', `${percentY}%`);
      cardEl.style.setProperty('--pointer-from-center', hyp.toFixed(3));
      cardEl.style.setProperty('--rotate-x', `${rotateX}deg`);
      cardEl.style.setProperty('--rotate-y', `${rotateY}deg`);
      cardEl.style.setProperty('--background-x', `${bgX}%`);
      cardEl.style.setProperty('--background-y', `${bgY}%`);
      cardEl.style.setProperty('--card-opacity', '1');
    });
  };

  const resetCard = () => {
    if (rafId) cancelAnimationFrame(rafId);
    cardEl.style.setProperty('--rotate-x', '0deg');
    cardEl.style.setProperty('--rotate-y', '0deg');
    cardEl.style.setProperty('--pointer-x', '50%');
    cardEl.style.setProperty('--pointer-y', '50%');
    cardEl.style.setProperty('--pointer-from-center', '0');
    cardEl.style.setProperty('--card-opacity', '0');
  };

  cardEl.addEventListener('pointermove', (e) => updateVars(e.clientX, e.clientY));
  cardEl.addEventListener('pointerleave', resetCard);
  cardEl.addEventListener('pointercancel', resetCard);

  return { destroy: resetCard };
}
```

---

## 6. Mobile & Telegram WebApp Performance Rules

1. **Avoid `backdrop-filter: blur()` inside `preserve-3d`**: Combining `backdrop-filter` with `transform-style: preserve-3d` breaks 3D depth sorting in Chromium/WebKit and halves mobile frame rates.
2. **Batch DOM Writes in `requestAnimationFrame`**: Update only CSS variables on the root `.tcg-card` element so child layers inherit values on the GPU compositor thread.
3. **Idle Shimmer Fallback**: On touch screens when the user isn't actively dragging a card, run a subtle CSS `@keyframes holoIdle` that slowly oscillates `--background-x` and `--rotate-x` for Legendary/Mythic cards so they visibly gleam in the inventory grid.
