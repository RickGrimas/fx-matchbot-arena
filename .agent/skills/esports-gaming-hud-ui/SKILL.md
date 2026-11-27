---
name: esports-gaming-hud-ui
description: >-
  Use this skill when designing tactical Esports, PUBG/FPS, RPG, or Sci-Fi gaming UI/UX design systems, including chamfered clip-path HUD frames, 5-tier rarity visual hierarchies, neon border shaders, tactical telemetry typography, and mobile Telegram WebApp gaming interfaces.
---

# Esports, RPG & Tactical Gaming UI/UX Design System (`esports-gaming-hud-ui`)

> **GitHub Inspirations & Benchmarks:**
> - [`arwes/arwes`](https://github.com/arwes/arwes) (**~7,600+ ⭐ Stars | ~340+ 🍴 Forks**) — Futuristic Sci-Fi & Cyberprep UI framework pioneering SVG/CSS animated frames, HUD telemetry typography, and bleeps audio feedback.
> - [`nostalgic-css/NES.css`](https://github.com/nostalgic-css/NES.css) (**~21,800+ ⭐ Stars | ~1,700+ 🍴 Forks**) — The most-starred & most-forked gaming CSS framework on GitHub, demonstrating tokenized game UI components, badges, and status bars.
> - [`propjockey/augmented-ui`](https://github.com/propjockey/augmented-ui) (**~3,100+ ⭐ Stars | ~140+ 🍴 Forks**) — Pure CSS cyberpunk/tactical HUD mixins for angled `clip-path` cutouts and glowing inlays.

Use this skill to build authentic PUBG Mobile / Esports / Tactical RPG user interfaces with chamfered military-sci-fi geometry, unmistakable rarity tier visual language, high-contrast telemetry readouts, and tactile mobile ergonomics.

---

## 1. The 5-Tier Gaming Rarity Design Token System

Every collectible item, player card, weapon skin, or badge must strictly bind to a 5-tier visual hierarchy so players recognize value within 100ms:

| Tier | Rarity Name | Primary Accent | Secondary Glow | Border / Frame Treatment |
| :--- | :--- | :--- | :--- | :--- |
| **Tier 1** | **Common** (`common`) | `#94A3B8` (Steel Slate) | `rgba(148, 163, 184, 0.18)` | 1px matte gunmetal border, subtle brushed noise |
| **Tier 2** | **Rare** (`rare`) | `#00E5FF` (Tactical Cyan) | `rgba(0, 229, 255, 0.35)` | Chamfered corners + diagonal metallic sweep |
| **Tier 3** | **Epic** (`epic`) | `#C084FC` (Void Purple) | `rgba(192, 132, 252, 0.45)` | Dual-tone purple/magenta neon rim + cosmos sheen |
| **Tier 4** | **Legendary** (`legendary`) | `#FBBF24` (Solar Gold) | `rgba(251, 191, 36, 0.55)` | Animated rotating conic gold border + rising gold embers |
| **Tier 5** | **Mythic / Ultimate** (`mythic`) | `#FF2A5F` (Crimson Plasma) | `rgba(255, 42, 95, 0.65)` | Crimson-to-gold prismatic holo shader + corner brackets + electric pulse |

```css
:root {
  /* Base Tactical Dark Surfaces */
  --hud-bg-deep: #07090e;
  --hud-bg-panel: rgba(14, 19, 30, 0.88);
  --hud-bg-elevated: rgba(22, 30, 46, 0.92);

  /* Rarity Tokens */
  --rarity-common: #94a3b8;
  --rarity-rare: #00e5ff;
  --rarity-epic: #c084fc;
  --rarity-legendary: #fbbf24;
  --rarity-mythic: #ff2a5f;
}

[data-rarity="common"]    { --tier-color: var(--rarity-common); --tier-glow: rgba(148, 163, 184, 0.2); }
[data-rarity="rare"]      { --tier-color: var(--rarity-rare); --tier-glow: rgba(0, 229, 255, 0.35); }
[data-rarity="epic"]      { --tier-color: var(--rarity-epic); --tier-glow: rgba(192, 132, 252, 0.45); }
[data-rarity="legendary"] { --tier-color: var(--rarity-legendary); --tier-glow: rgba(251, 191, 36, 0.55); }
[data-rarity="mythic"]    { --tier-color: var(--rarity-mythic); --tier-glow: rgba(255, 42, 95, 0.68); }
```

---

## 2. Chamfered HUD Geometry (`clip-path` Tactical Frames)

Standard `border-radius: 12px` feels like a generic SaaS app. Authentic Esports / PUBG / Sci-Fi HUDs use asymmetric 45° chamfered corners (`clip-path: polygon(...)`) paired with SVG or pseudo-element glowing borders:

```css
/* Asymmetric Tactical Panel: Top-Left & Bottom-Right 16px Chamfers */
.hud-panel {
  --cut: 16px;
  position: relative;
  background: var(--hud-bg-panel);
  clip-path: polygon(
    var(--cut) 0,
    100% 0,
    100% calc(100% - var(--cut)),
    calc(100% - var(--cut)) 100%,
    0 100%,
    0 var(--cut)
  );
  padding: 16px 20px;
  color: #f8fafc;
}

/* Glowing Chamfer Border via Double-Layer Wrapper or Conic Gradient */
.hud-frame-outer {
  --cut: 16px;
  padding: 1.5px; /* Border thickness */
  background: linear-gradient(135deg, var(--tier-color, #00e5ff) 0%, transparent 50%, var(--tier-color, #00e5ff) 100%);
  clip-path: polygon(
    var(--cut) 0,
    100% 0,
    100% calc(100% - var(--cut)),
    calc(100% - var(--cut)) 100%,
    0 100%,
    0 var(--cut)
  );
  filter: drop-shadow(0 0 12px var(--tier-glow, rgba(0, 229, 255, 0.3)));
}

/* Skewed Esports Action Button (PUBG / Valorant Style) */
.hud-btn-primary {
  position: relative;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 12px 28px;
  font-family: 'Rajdhani', 'Orbitron', sans-serif;
  font-weight: 800;
  font-size: 1rem;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: #07090e;
  background: linear-gradient(90deg, #f59e0b 0%, #fde047 50%, #f59e0b 100%);
  clip-path: polygon(12px 0, 100% 0, calc(100% - 12px) 100%, 0 100%);
  transition: transform 0.15s ease, filter 0.15s ease;
  cursor: pointer;
}

.hud-btn-primary:active {
  transform: scale(0.96);
  filter: brightness(1.15);
}
```

---

## 3. Animated Conic Neon Border for Legendary / Mythic Cards

Create a continuous high-energy traveling laser border around Mythic/Legendary cards without heavy WebGL shaders:

```css
@property --border-angle {
  syntax: '<angle>';
  inherits: false;
  initial-value: 0deg;
}

@keyframes hudBorderSpin {
  to {
    --border-angle: 360deg;
  }
}

.hud-mythic-border {
  background: conic-gradient(
    from var(--border-angle),
    transparent 20%,
    #ff2a5f 45%,
    #fbbf24 50%,
    #ff2a5f 55%,
    transparent 80%
  );
  animation: hudBorderSpin 3.5s linear infinite;
}
```

---

## 4. Telemetry Typography & Stat Bar Hierarchy

Esports and RPG card UIs require instant scannability of player stats (K/D, Winrate, OVR Rating, Headshot %):
1. **Display / OVR Rating Numbers**: Use condensed geometric display fonts (`Rajdhani`, `Teko`, `Orbitron`, or `Chakra Petch`) with `font-variant-numeric: tabular-nums` so animated counters never jitter horizontally.
2. **Segmented Tactical Progress Bars**: Instead of smooth rounded progress pills, use skewed segmented bars (`background: repeating-linear-gradient(90deg, var(--tier-color) 0 8px, transparent 8px 11px)`).
3. **Micro-Telemetry Decorations**: Add subtle technical corner markers (`+`, `// SYS.04`, `OVR // 99`) at `0.65rem` opacity `0.45` to anchor the military-esports aesthetic without cluttering primary stats.

---

## 5. Mobile & Telegram Mini-App Gaming UX Guidelines

- **Thumb-Zone Ergonomics**: Place primary pack-opening, card-equip, and match-queue CTAs in the bottom 25% of the viewport (`padding-bottom: calc(16px + env(safe-area-inset-bottom))`).
- **Haptic Feedback Integration**: Pair HUD button presses and rarity reveals with Telegram WebApp `HapticFeedback`:
  - Button tap: `window.Telegram?.WebApp?.HapticFeedback?.impactOccurred('light')`
  - Epic/Legendary reveal: `impactOccurred('heavy')`
  - Mythic reveal: `notificationOccurred('success')`
