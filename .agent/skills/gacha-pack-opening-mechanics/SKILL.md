---
name: gacha-pack-opening-mechanics
description: >-
  Use this skill when implementing interactive Gacha wish simulators, TCG booster pack tear/swipe opening mechanics, rarity anticipation sequences (light beams, hit-stop, screen shake), weighted RNG with soft/hard pity systems, and collection/duplicate shard conversion UIs.
---

# Interactive Gacha, Pack Opening & Collection Mechanics (`gacha-pack-opening-mechanics`)

> **GitHub Inspirations & Benchmarks:**
> - [`WishSimulator/Genshin-Impact-Wish-Simulator`](https://github.com/WishSimulator/Genshin-Impact-Wish-Simulator) (**~1,100+ ⭐ Stars | ~320+ 🍴 Forks**) — Full-featured interactive Gacha simulator with authentic probability curves, pity tracking, meteor/beam anticipation cues, and collection inventory.
> - [`shadorki/genshin-impact-wish-simulator`](https://github.com/shadorki/genshin-impact-wish-simulator) (**~735+ ⭐ Stars | ~160+ 🍴 Forks**) — React/Web gacha state machine reference for multi-pull (1x / 10x) reveal sequences and inventory persistence.

Use this skill to engineer high-dopamine booster pack opening flows, interactive swipe-to-rip foil mechanics, suspenseful rarity telegraphing, fair pity-backed RNG engines, and rewarding collection albums.

---

## 1. The 5-Stage Pack Opening Dopamine Loop

Every memorable Gacha / TCG pack opening follows a strict 5-stage interactive state machine (`IDLE_PACK` -> `CHARGING_TEAR` -> `ANTICIPATION_BURST` -> `CARD_STACK_REVEAL` -> `SUMMARY_GRID`):

```mermaid
stateDiagram-v2
    [*] --> IDLE_PACK: Select 1x or 5x Booster Pack
    IDLE_PACK --> CHARGING_TEAR: Pointer Drag / Swipe Across Seam
    CHARGING_TEAR --> IDLE_PACK: Drag < 45% Threshold (Spring Snap Back)
    CHARGING_TEAR --> ANTICIPATION_BURST: Drag >= 45% Threshold (Commit Tear)
    ANTICIPATION_BURST --> CARD_STACK_REVEAL: Rarity Beam + Foil Rip + Screen Shake
    CARD_STACK_REVEAL --> CARD_STACK_REVEAL: Tap / Swipe Next Card (Flip High Rarity)
    CARD_STACK_REVEAL --> SUMMARY_GRID: All Cards Revealed (or "Skip / Reveal All")
    SUMMARY_GRID --> [*]: Equip Card / Convert Duplicates to Shards
```

---

## 2. Interactive Swipe-to-Tear Booster Pack Controller

Let the player physically slice across the top foil seam of the booster pack with real-time progress feedback, glowing cut-line, and vibration:

```javascript
export function createPackTearController(packEl, seamLineEl, onTearComplete) {
  let isDragging = false;
  let startX = 0;
  let progress = 0;

  const setProgress = (val) => {
    progress = Math.max(0, Math.min(1, val));
    packEl.style.setProperty('--tear-progress', progress.toFixed(3));
    seamLineEl.style.transform = `scaleX(${progress})`;
    // Add pack tension shake as progress approaches threshold
    if (progress > 0.25 && progress < 0.95) {
      const jitter = (Math.random() - 0.5) * progress * 6;
      packEl.style.transform = `translate3d(${jitter}px, 0, 0) scale(${1 + progress * 0.06})`;
    }
  };

  packEl.addEventListener('pointerdown', (e) => {
    isDragging = true;
    startX = e.clientX;
    packEl.setPointerCapture(e.pointerId);
  });

  packEl.addEventListener('pointermove', (e) => {
    if (!isDragging) return;
    const rect = packEl.getBoundingClientRect();
    const deltaX = Math.abs(e.clientX - startX);
    setProgress(deltaX / (rect.width * 0.65));

    if (progress >= 1) {
      isDragging = false;
      triggerTearBurst();
    }
  });

  const endDrag = () => {
    if (!isDragging) return;
    isDragging = false;
    if (progress >= 0.55) {
      triggerTearBurst();
    } else {
      // Snap back if swipe was too short
      setProgress(0);
      packEl.style.transform = '';
    }
  };

  const triggerTearBurst = () => {
    setProgress(1);
    packEl.classList.add('is-ripping');
    window.Telegram?.WebApp?.HapticFeedback?.impactOccurred('heavy');
    setTimeout(() => {
      if (onTearComplete) onTearComplete();
    }, 380);
  };

  packEl.addEventListener('pointerup', endDrag);
  packEl.addEventListener('pointercancel', endDrag);
}
```

---

## 3. Rarity Telegraphing & Anticipation Psychology ("The Fake-Out & Beam")

Players love knowing *just before* the cards appear that they hit something special—or experiencing a dramatic **upgrade fake-out**:
1. **Seam Glow Telegraph**: As the user drags across the pack seam (`--tear-progress`), tint the escaping light cracks with the **highest rarity** inside the pack (or start one tier lower and flash-upgrade to Gold/Crimson at `100%` tear!).
2. **Hit-Stop (60ms Freeze)**: At the exact frame the pack rips open on a **Legendary** or **Mythic** pull, pause motion for `60ms` while flashing a radial flare (`mix-blend-mode: screen`), then unleash the shockwave and camera shake.
3. **Sequential Stack Ordering**:
   - Sort pulled cards in ascending or dramatic climax order so the **highest rarity card is always the final card** in the stack.
   - Common/Rare cards flip immediately on tap; **Epic, Legendary, and Mythic** cards pause edge-on with a pulsing aura before completing their 3D flip.

---

## 4. Weighted RNG with Soft & Hard Pity Engine

Never use naive uniform `Math.random()` without pity protection in collection games. Implement a transparent soft/hard pity state machine:

```javascript
export const DEFAULT_RARITY_RATES = {
  mythic: 0.008,    // 0.8% base
  legendary: 0.042, // 4.2% base
  epic: 0.15,       // 15.0% base
  rare: 0.35,       // 35.0% base
  common: 0.45      // 45.0% base
};

/**
 * Rolls a card rarity with Soft Pity (starts at pull 40) and Hard Pity (guaranteed at pull 60)
 */
export function rollRarityWithPity(pityState = { pullsSinceLegendary: 0, pullsSinceMythic: 0 }) {
  pityState.pullsSinceLegendary += 1;
  pityState.pullsSinceMythic += 1;

  // Hard Pity guarantees
  if (pityState.pullsSinceMythic >= 80) {
    pityState.pullsSinceMythic = 0;
    pityState.pullsSinceLegendary = 0;
    return { rarity: 'mythic', isPity: true, pityState };
  }
  if (pityState.pullsSinceLegendary >= 30) {
    pityState.pullsSinceLegendary = 0;
    return { rarity: 'legendary', isPity: true, pityState };
  }

  // Soft Pity boost after 50 pulls for Mythic, 20 pulls for Legendary
  const mythicBoost = Math.max(0, (pityState.pullsSinceMythic - 50) * 0.025);
  const legendaryBoost = Math.max(0, (pityState.pullsSinceLegendary - 20) * 0.06);

  const roll = Math.random();
  const mythicThreshold = DEFAULT_RARITY_RATES.mythic + mythicBoost;
  const legendaryThreshold = mythicThreshold + DEFAULT_RARITY_RATES.legendary + legendaryBoost;
  const epicThreshold = legendaryThreshold + DEFAULT_RARITY_RATES.epic;
  const rareThreshold = epicThreshold + DEFAULT_RARITY_RATES.rare;

  if (roll < mythicThreshold) {
    pityState.pullsSinceMythic = 0;
    pityState.pullsSinceLegendary = 0;
    return { rarity: 'mythic', isPity: false, pityState };
  }
  if (roll < legendaryThreshold) {
    pityState.pullsSinceLegendary = 0;
    return { rarity: 'legendary', isPity: false, pityState };
  }
  if (roll < epicThreshold) return { rarity: 'epic', isPity: false, pityState };
  if (roll < rareThreshold) return { rarity: 'rare', isPity: false, pityState };
  return { rarity: 'common', isPity: false, pityState };
}
```

---

## 5. Collection Album, Duplicate Star-Up & Shard Conversion UX

- **"NEW!" Ribbon vs. Duplicate Conversion**:
  - First-time pulls display a glowing neon `NEW!` badge with a celebratory chime.
  - Duplicate pulls automatically animate into **Upgrade Shards / Star Tokens** (e.g., `+50 Mythic Shards` or `2/5 Copies to ★2 Upgrade`) so every pull feels like forward progression.
- **"Reveal All / Skip" Accessibility**: Always provide a top-right `SKIP >>` or bottom `REVEAL ALL` button during multi-card openings that immediately transitions to the final summary grid while still pausing on brand-new Mythic/Legendary discoveries.
