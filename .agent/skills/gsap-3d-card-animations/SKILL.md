---
name: gsap-3d-card-animations
description: >-
  Use this skill when implementing 3D card shuffle animations, deck dealing, fanned hand layouts, FLIP transitions from deck/grid to full-screen modal inspection, spring-physics card flips, and 60 FPS pointer parallax using GSAP or Anime.js.
---

# 3D Card Shuffle, Dealing & Interactive Motion (`gsap-3d-card-animations`)

> **GitHub Inspirations & Benchmarks:**
> - [`greensock/GSAP`](https://github.com/greensock/GSAP) (**~28,600+ ⭐ Stars | ~2,200+ 🍴 Forks**) — Industry-standard high-speed animation library used in AAA web games, interactive card games, and WebGL/DOM choreographies (`Timeline`, `quickTo`, `Flip`, `CustomEase`).
> - [`juliangarnier/anime`](https://github.com/juliangarnier/anime) (**~49,800+ ⭐ Stars | ~3,600+ 🍴 Forks**) — The most-starred & most-forked lightweight JavaScript animation engine for staggered DOM/SVG/CSS 3D card transitions and spring physics.

Use this skill to choreograph fluid 60 FPS card shuffles, deck-to-hand dealing, arc/fan card layouts, dramatic 3D card flip reveals, and seamless FLIP inspection modals.

---

## 1. Buttery-Smooth 60 FPS Pointer Parallax with `gsap.quickTo`

Never create a new `gsap.to()` tween on every `pointermove` event. Use `gsap.quickTo()` (or damped spring lerping) to pipe pointer coordinates directly into GPU-accelerated properties without garbage collection overhead:

```javascript
import gsap from 'gsap';

export function setupQuickTilt(cardEl, characterEl, glareEl) {
  gsap.set(cardEl, { transformPerspective: 1000, transformStyle: 'preserve-3d' });

  const rotX = gsap.quickTo(cardEl, 'rotationX', { duration: 0.35, ease: 'power3.out' });
  const rotY = gsap.quickTo(cardEl, 'rotationY', { duration: 0.35, ease: 'power3.out' });
  const charX = gsap.quickTo(characterEl, 'x', { duration: 0.4, ease: 'power3.out' });
  const charY = gsap.quickTo(characterEl, 'y', { duration: 0.4, ease: 'power3.out' });
  const glareX = gsap.quickTo(glareEl, 'xPercent', { duration: 0.25, ease: 'power2.out' });
  const glareY = gsap.quickTo(glareEl, 'yPercent', { duration: 0.25, ease: 'power2.out' });

  cardEl.addEventListener('pointermove', (e) => {
    const rect = cardEl.getBoundingClientRect();
    const nx = (e.clientX - rect.left) / rect.width - 0.5; // -0.5 to 0.5
    const ny = (e.clientY - rect.top) / rect.height - 0.5; // -0.5 to 0.5

    rotY(nx * 28);
    rotX(-ny * 28);
    charX(nx * 18);
    charY(ny * 14);
    glareX(nx * 60);
    glareY(ny * 60);
  });

  cardEl.addEventListener('pointerleave', () => {
    rotX(0);
    rotY(0);
    charX(0);
    charY(0);
  });
}
```

---

## 2. 3D Riffle / Orbit Card Shuffle Choreography

Simulate a tactile 3D deck shuffle where cards split into two packets, orbit in Z-space, and cascade back into a unified stack:

```javascript
import gsap from 'gsap';

export function play3DDeckShuffle(cardEls, { cycles = 2, onComplete } = {}) {
  const tl = gsap.timeline({ onComplete });
  const half = Math.ceil(cardEls.length / 2);

  for (let c = 0; c < cycles; c++) {
    // Phase 1: Split deck left & right with Z-lift and yaw tilt
    tl.to(cardEls, {
      x: (i) => (i < half ? -115 : 115),
      y: (i) => (i % 2 === 0 ? -12 : 8),
      z: (i) => i * 6,
      rotationY: (i) => (i < half ? 24 : -24),
      rotationZ: (i) => (i < half ? -8 : 8),
      duration: 0.28,
      ease: 'power2.out',
      stagger: 0.015
    })
    // Phase 2: Interleave Z-indices and snap back into center stack
    .to(cardEls, {
      x: 0,
      y: (i) => -i * 1.5,
      z: (i) => i * 2,
      rotationY: 0,
      rotationZ: () => gsap.utils.random(-2.5, 2.5),
      duration: 0.34,
      ease: 'back.out(1.6)',
      stagger: {
        each: 0.02,
        from: 'edges'
      }
    });
  }

  // Final settle into crisp alignment
  tl.to(cardEls, {
    rotationZ: 0,
    y: (i) => -i * 1.5,
    duration: 0.2,
    ease: 'power3.out'
  });

  return tl;
}
```

---

## 3. Fanned Arc Hand Layout & Dealing Sequence

Deal cards from a deck origin into a curved player hand (`arcRadius` math) with natural stagger:

```javascript
import gsap from 'gsap';

export function dealCardsToFannedHand(cardEls, { spreadAngle = 36, arcDrop = 32 } = {}) {
  const count = cardEls.length;
  const tl = gsap.timeline();

  tl.fromTo(
    cardEls,
    {
      x: 0,
      y: 260,
      z: -200,
      scale: 0.45,
      rotationY: 180,
      rotationZ: 0,
      opacity: 0
    },
    {
      x: (i) => {
        const norm = count > 1 ? i / (count - 1) - 0.5 : 0; // -0.5 to +0.5
        return norm * (count * 62);
      },
      y: (i) => {
        const norm = count > 1 ? i / (count - 1) - 0.5 : 0;
        return Math.pow(norm * 2, 2) * arcDrop; // Parabolic arc drop at edges
      },
      z: (i) => i * 4,
      scale: 1,
      rotationY: 0,
      rotationZ: (i) => {
        const norm = count > 1 ? i / (count - 1) - 0.5 : 0;
        return norm * spreadAngle;
      },
      opacity: 1,
      duration: 0.65,
      ease: 'back.out(1.35)',
      stagger: 0.08
    }
  );

  return tl;
}
```

---

## 4. Dramatic 3D Card Flip Reveal (Anticipation + Levitation + Slam)

For high-rarity (Legendary / Mythic) card reveals, never do a flat 180° CSS transition. Use a 3-stage cinematic timeline:
1. **Anticipation Levitation**: Card rises in `Z`, tilts back slightly, and pulses with rarity aura.
2. **High-Velocity Spin + Mid-Flip Flash**: Card spins `540deg` (`1.5` turns) or `180deg` while scaling up to `1.18`, triggering a flash at `90deg` when edge-on to camera.
3. **Hero Landing Slam**: Card settles to `scale: 1.0` with `elastic.out(1, 0.5)` or `back.out(1.8)` + subtle screen shake.

```javascript
export function revealCard3D(cardWrapperEl, cardInnerEl, onApexFlash) {
  const tl = gsap.timeline();

  // 1. Levitate & charge
  tl.to(cardWrapperEl, {
    y: -28,
    scale: 1.12,
    duration: 0.35,
    ease: 'power2.out'
  })
  // 2. First half of flip (0 -> 90deg edge-on)
  .to(cardInnerEl, {
    rotationY: 90,
    duration: 0.22,
    ease: 'power2.in',
    onComplete: () => {
      if (onApexFlash) onApexFlash(); // Trigger particle burst / sheen flash
    }
  })
  // 3. Second half of flip (90 -> 180deg face-up) + Hero settle
  .to(cardInnerEl, {
    rotationY: 180,
    duration: 0.45,
    ease: 'back.out(1.7)'
  })
  .to(
    cardWrapperEl,
    {
      y: 0,
      scale: 1,
      duration: 0.4,
      ease: 'bounce.out'
    },
    '-=0.3'
  );

  return tl;
}
```

---

## 5. FLIP Layout Transition (Grid Card to Fullscreen Inspection Modal)

When a user taps a card in their squad/inventory grid to inspect it in 3D center-stage:
1. Record the card's initial bounding box (`first = card.getBoundingClientRect()`).
2. Reparent or toggle the modal state (`last = card.getBoundingClientRect()`).
3. Invert `deltaX = first.left - last.left`, `deltaY = first.top - last.top`, `scaleX = first.width / last.width`.
4. Play `gsap.fromTo(card, { x: deltaX, y: deltaY, scale: scaleX }, { x: 0, y: 0, scale: 1, rotationY: 360, duration: 0.55, ease: 'expo.out' })`.
