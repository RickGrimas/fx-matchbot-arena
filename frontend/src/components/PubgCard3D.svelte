<script context="module">
  export const loadedImagesCache = new Set();
  export function markImageLoaded(src) {
    if (src) {
      loadedImagesCache.add(src);
      if (typeof window !== 'undefined') {
        window.__fxCardLoadedCache = window.__fxCardLoadedCache || new Set();
        window.__fxCardLoadedCache.add(src);
      }
    }
  }
</script>

<script>
  import { triggerHaptic } from '../stores/audioStore';
  import { onMount, onDestroy, createEventDispatcher } from 'svelte';

  export let card = {
    id: 1,
    code: 'FX-01',
    rarity: 'standard',
    name_uz: 'PUBG LEGEND',
    title_uz: 'TACTICAL OPERATIVE',
    image: ''
  };
  export let isFlipped = false; // false = Gold FX Back, true = PUBG Front
  export let isGrayscale = false; // true = Kulrang (locked/charging) state
  export let unlockProgress = 0; // 0..1 float
  export let level = 1; // 1..25
  export let stars = 1; // Rating stars (1 to 5+ based on duplicate counts)
  export let showStars = true; // Show rating star badge on card HUD
  export let size = 'md'; // 'xs' | 'sm' | 'md' | 'lg'
  export let interactive = true; // enables 3D pointer/touch tilt parallax
  export let showFlipButton = false; // optional button to flip between front & golden FX back
  export let onClick = null;

  const dispatch = createEventDispatcher();

  let cardEl;
  let emberCanvas;
  let rafId = null;
  let emberRafId = null;
  let imageLoaded = false;
  let imageError = false;
  let isHovering = false;

  // Sync internal flip state with `isFlipped` prop while allowing manual flip toggle when showFlipButton is enabled
  let prevPropFlipped = isFlipped;
  let localFlipped = isFlipped;
  $: if (isFlipped !== prevPropFlipped) {
    prevPropFlipped = isFlipped;
    localFlipped = isFlipped;
  }

  // Track image source changes to reset load/error states cleanly
  $: effectiveImageSrc = card?.hasCustomImage === false ? '' : (card?.image || '');
  $: displayCardName =
    card?.name_uz ||
    (typeof card?.name === 'object' && card?.name !== null ? card.name.uz || card.name.en : card?.name) ||
    'PUBG LEGEND';
  $: displayCardTitle =
    card?.title_uz ||
    card?.weaponTag ||
    (typeof card?.subtitle === 'object' && card?.subtitle !== null ? card.subtitle.uz || card.subtitle.en : card?.subtitle) ||
    'TACTICAL OPERATIVE';

  let prevImageSrc = '';
  $: {
    const currentSrc = effectiveImageSrc;
    if (currentSrc !== prevImageSrc) {
      prevImageSrc = currentSrc;
      const isCached = Boolean(
        currentSrc && (
          loadedImagesCache.has(currentSrc) ||
          (typeof window !== 'undefined' && window.__fxCardLoadedCache && window.__fxCardLoadedCache.has(currentSrc))
        )
      );
      imageLoaded = isCached;
      imageError = !currentSrc;
    }
  }

  // Normalize rarity tier: 'standard' (och yashil), 'mythic' (siyohrang neon), 'gold' (quyosh oltini), 'epic' (to'q anorrang qizil neon)
  $: rarityKey = (() => {
    const r = (card?.rarity || 'standard').toLowerCase();
    if (r === 'gold' || r === 'golden' || r === 'oltin') return 'gold';
    if (r === 'mythic' || r === 'mifik') return 'mythic';
    if (r === 'epic' || r === 'epik') return 'epic';
    return 'standard';
  })();

  $: rarityMeta = {
    standard: {
      label: 'STANDART',
      sub: 'TACTICAL CLASS',
      primary: '#4ADE80',
      secondary: '#22C55E',
      bright: '#86EFAC',
      dark: '#052E16',
      embers: ['#4ADE80', '#86EFAC', '#22C55E']
    },
    mythic: {
      label: 'MIFIK',
      sub: 'VOID PLASMA',
      primary: '#A855F7',
      secondary: '#D946EF',
      bright: '#E9D5FF',
      dark: '#2E1065',
      embers: ['#A855F7', '#D946EF', '#C084FC', '#FFFFFF']
    },
    gold: {
      label: 'GOLD',
      sub: 'SOLAR SOVEREIGN',
      primary: '#FACC15',
      secondary: '#EAB308',
      bright: '#FEF08A',
      dark: '#1C1404',
      embers: ['#FACC15', '#EAB308', '#FEF08A', '#FFFBEB']
    },
    epic: {
      label: 'EPIK',
      sub: 'CRIMSON OVERLORD',
      primary: '#E11D48',
      secondary: '#BE123C',
      bright: '#FDA4AF',
      dark: '#4C0519',
      embers: ['#FF1E56', '#E11D48', '#BE123C', '#FDE047']
    }
  }[rarityKey];

  // Archetype selector (0..4) for bespoke PUBG vector character fallback
  $: archetypeIndex = Math.abs(((Number(card?.id) || 1) - 1) % 5);
  $: ornamentType = (() => {
    if (card?.ornament) return card.ornament;
    const cid = Number(card?.id) || 0;
    if (cid === 1) return 'raven_feathers';
    if (cid === 2) return 'spiked_helmet';
    if (cid === 3) return 'crimson_shinobi';
    if (cid === 4) return 'platinum_phantom';
    if (cid === 5) return 'silver_assassin';
    if (cid === 6) return 'syndicate_crest';
    if (cid === 7) return 'golden_horns_camo';
    if (cid === 8) return 'supercar_drift';
    if (cid === 9) return 'blizzard_snow';
    if (cid === 10) return 'solar_falcon';
    if (cid === 11) return 'noir_twintail';
    if (cid === 12) return 'glacier_ice';
    if (cid === 13) return 'shark_camo';
    if (cid === 14) return 'rain_umbrella';
    if (cid === 15) return 'crimson_dragon';
    if (cid === 16) return 'tuxedo_devil';
    return 'tactical_hud';
  })();
  $: secondaryAccent = card?.secondaryAccentHex || rarityMeta.secondary;
  $: clampedProgress = Math.max(0, Math.min(1, Number(unlockProgress) || 0));
  $: enableCanvasEmbers =
    (size === 'md' || size === 'lg') &&
    (rarityKey === 'mythic' || rarityKey === 'epic' || rarityKey === 'gold') &&
    localFlipped &&
    !isGrayscale;

  // Max tilt angle by card size
  $: maxTilt = size === 'lg' ? 18 : size === 'md' ? 15 : size === 'sm' ? 10 : 6;

  let cachedRect = null;
  let cachedRectTime = 0;

  function handlePointerDown() {
    if (!interactive || !cardEl) return;
    cachedRect = cardEl.getBoundingClientRect();
    cachedRectTime = performance.now();
  }

  function handlePointerMove(e) {
    if (!interactive || !cardEl) return;
    const now = performance.now();
    if (!cachedRect || now - cachedRectTime > 400) {
      cachedRect = cardEl.getBoundingClientRect();
      cachedRectTime = now;
    }
    const rect = cachedRect;
    if (!rect.width || !rect.height) return;

    const clientX = e.touches ? e.touches[0].clientX : e.clientX;
    const clientY = e.touches ? e.touches[0].clientY : e.clientY;

    const x = Math.max(0, Math.min(1, (clientX - rect.left) / rect.width));
    const y = Math.max(0, Math.min(1, (clientY - rect.top) / rect.height));

    const percentX = Math.round(x * 100);
    const percentY = Math.round(y * 100);
    const centerX = x - 0.5;
    const centerY = y - 0.5;
    const hyp = Math.min(1, Math.hypot(centerX, centerY) / 0.7071);

    const rotateX = (centerX * maxTilt * 2).toFixed(2);
    const rotateY = (-centerY * maxTilt * 2).toFixed(2);
    const bgX = (32 + x * 36).toFixed(1);
    const bgY = (32 + y * 36).toFixed(1);

    isHovering = true;

    if (rafId) cancelAnimationFrame(rafId);
    rafId = requestAnimationFrame(() => {
      if (!cardEl) return;
      cardEl.style.setProperty('--pointer-x', `${percentX}%`);
      cardEl.style.setProperty('--pointer-y', `${percentY}%`);
      cardEl.style.setProperty('--pointer-from-center', hyp.toFixed(3));
      cardEl.style.setProperty('--rotate-x', `${rotateX}deg`);
      cardEl.style.setProperty('--rotate-y', `${rotateY}deg`);
      cardEl.style.setProperty('--background-x', `${bgX}%`);
      cardEl.style.setProperty('--background-y', `${bgY}%`);
      cardEl.style.setProperty('--card-opacity', '1');
    });
  }

  function resetTilt() {
    isHovering = false;
    cachedRect = null;
    if (rafId) cancelAnimationFrame(rafId);
    if (!cardEl) return;
    cardEl.style.setProperty('--rotate-x', '0deg');
    cardEl.style.setProperty('--rotate-y', '0deg');
    cardEl.style.setProperty('--pointer-x', '50%');
    cardEl.style.setProperty('--pointer-y', '50%');
    cardEl.style.setProperty('--pointer-from-center', '0');
    cardEl.style.setProperty('--background-x', '50%');
    cardEl.style.setProperty('--background-y', '50%');
    cardEl.style.setProperty('--card-opacity', '0');
  }

  function handleCardClick(event) {
    if (onClick) onClick(card, event);
    dispatch('click', { card, isFlipped: localFlipped, isGrayscale });
  }

  function toggleManualFlip(event) {
    event.stopPropagation();
    localFlipped = !localFlipped;
    triggerHaptic('light');
    dispatch('flip', { isFlipped: localFlipped, card });
  }

  // Zero-GC Object-Pooled Canvas 2D Blazing Neon Ember Emitter
  function initEmberLoop() {
    stopEmberLoop();
    if (!emberCanvas || !enableCanvasEmbers) return;

    const ctx = emberCanvas.getContext('2d', { alpha: true });
    if (!ctx) return;

    const dpr = Math.min(typeof window !== 'undefined' ? window.devicePixelRatio || 1 : 1, 2);
    const width = size === 'lg' ? 260 : 190;
    const height = size === 'lg' ? 370 : 270;
    emberCanvas.width = width * dpr;
    emberCanvas.height = height * dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

    const MAX_PARTICLES = size === 'lg' ? 55 : 38;
    const pool = Array.from({ length: MAX_PARTICLES }, () => ({
      active: false,
      x: 0,
      y: 0,
      vx: 0,
      vy: 0,
      size: 2,
      alpha: 1,
      decay: 0.015,
      color: '#A855F7',
      phase: 0
    }));

    let frame = 0;
    const tick = () => {
      if (!emberCanvas || !enableCanvasEmbers) return;
      frame++;
      ctx.clearRect(0, 0, width, height);
      ctx.globalCompositeOperation = 'lighter';

      const palette = rarityMeta.embers;

      // Spawn rising neon flame embers from card edges & bottom
      if (frame % 2 === 0) {
        const p = pool.find((item) => !item.active);
        if (p) {
          p.active = true;
          const edgeSpawn = Math.random() < 0.35;
          p.x = edgeSpawn
            ? (Math.random() < 0.5 ? Math.random() * 18 : width - Math.random() * 18)
            : width * (0.08 + Math.random() * 0.84);
          p.y = edgeSpawn ? height * (0.3 + Math.random() * 0.65) : height * (0.82 + Math.random() * 0.16);
          p.vx = (Math.random() - 0.5) * 0.55;
          p.vy = -(0.85 + Math.random() * 1.65);
          p.size = 1.3 + Math.random() * 2.4;
          p.alpha = 0.85 + Math.random() * 0.15;
          p.decay = 0.011 + Math.random() * 0.009;
          p.color = palette[Math.floor(Math.random() * palette.length)];
          p.phase = Math.random() * Math.PI * 2;
        }
      }

      for (let i = 0; i < MAX_PARTICLES; i++) {
        const p = pool[i];
        if (!p.active) continue;

        p.phase += 0.09;
        p.x += p.vx + Math.sin(p.phase) * 0.45;
        p.y += p.vy;
        p.alpha -= p.decay;

        if (p.alpha <= 0.02 || p.y < -10) {
          p.active = false;
          continue;
        }

        // Outer neon halo (Zero shadowBlur for 60 FPS mobile performance)
        ctx.globalAlpha = p.alpha * 0.38;
        ctx.fillStyle = p.color;
        ctx.beginPath();
        ctx.arc(p.x, p.y, p.size * 2.4, 0, Math.PI * 2);
        ctx.fill();

        // Hot core spark
        ctx.globalAlpha = p.alpha;
        ctx.fillStyle = '#FFFFFF';
        ctx.beginPath();
        ctx.arc(p.x, p.y, p.size * 0.7, 0, Math.PI * 2);
        ctx.fill();
      }

      emberRafId = requestAnimationFrame(tick);
    };

    emberRafId = requestAnimationFrame(tick);
  }

  function stopEmberLoop() {
    if (emberRafId) {
      cancelAnimationFrame(emberRafId);
      emberRafId = null;
    }
  }

  $: if (typeof window !== 'undefined' && emberCanvas) {
    if (enableCanvasEmbers) {
      initEmberLoop();
    } else {
      stopEmberLoop();
    }
  }

  onMount(() => {
    if (enableCanvasEmbers) initEmberLoop();
  });

  onDestroy(() => {
    if (rafId) cancelAnimationFrame(rafId);
    stopEmberLoop();
  });
</script>

<!-- Root 3D Scene Container -->
<div
  bind:this={cardEl}
  class="pubg-card-scene size-{size} rarity-{rarityKey}"
  class:is-flipped={localFlipped}
  class:is-grayscale={isGrayscale}
  class:is-interactive={interactive}
  class:is-hovering={isHovering}
  data-rarity={rarityKey}
  role="button"
  tabindex="0"
  aria-label="{displayCardName} ({rarityMeta.label})"
  on:pointerdown={handlePointerDown}
  on:pointermove={handlePointerMove}
  on:pointerleave={resetTilt}
  on:pointercancel={resetTilt}
  on:click={handleCardClick}
  on:keydown={(e) => (e.key === 'Enter' || e.key === ' ') && handleCardClick(e)}
>
  <!-- Viewer-Space 3D Tilt Wrapper -->
  <div class="pubg-card-tilt">
    <!-- 3D Double-Sided Flipper (0deg = Gold FX Back, 180deg = PUBG Tactical Front) -->
    <div class="pubg-card-flipper">
      <!-- ============================================================ -->
      <!-- SIDE A: LUXURIOUS GOLDEN (TILLARANG) "FX" BACK SIDE          -->
      <!-- ============================================================ -->
      <div class="pubg-card-face pubg-card-back">
        <!-- Rotating Conic Gold Rim Border -->
        <div class="gold-back-conic-border"></div>

        <!-- Obsidian & Brushed Gold Inner Plate -->
        <div class="gold-back-inner">
          <!-- Sacred Hexagonal & Circuit Geometry SVG Pattern -->
          <svg class="gold-back-pattern" viewBox="0 0 200 280" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
            <defs>
              <linearGradient id="fxGoldGrad-{card?.id || 1}" x1="0%" y1="0%" x2="100%" y2="100%">
                <stop offset="0%" stop-color="#FFFBEB" />
                <stop offset="28%" stop-color="#FDE047" />
                <stop offset="55%" stop-color="#F59E0B" />
                <stop offset="80%" stop-color="#B45309" />
                <stop offset="100%" stop-color="#FDE047" />
              </linearGradient>
              <radialGradient id="fxCoreGlow-{card?.id || 1}" cx="50%" cy="50%" r="50%">
                <stop offset="0%" stop-color="#F59E0B" stop-opacity="0.42" />
                <stop offset="65%" stop-color="#B45309" stop-opacity="0.1" />
                <stop offset="100%" stop-color="#000000" stop-opacity="0" />
              </radialGradient>
            </defs>

            <!-- Ambient Golden Radial Halo -->
            <circle cx="100" cy="140" r="88" fill="url(#fxCoreGlow-{card?.id || 1})" />

            <!-- Outer Chamfered Tactical Frame Lines -->
            <polygon
              points="22,10 178,10 190,22 190,258 178,270 22,270 10,258 10,22"
              stroke="url(#fxGoldGrad-{card?.id || 1})"
              stroke-width="1.4"
              stroke-opacity="0.55"
              fill="none"
            />
            <polygon
              points="28,16 172,16 184,28 184,252 172,264 28,264 16,252 16,28"
              stroke="url(#fxGoldGrad-{card?.id || 1})"
              stroke-width="0.7"
              stroke-dasharray="6 4"
              stroke-opacity="0.38"
              fill="none"
            />

            <!-- Sacred Tactical Sunburst & Octagon Rings -->
            <circle cx="100" cy="140" r="64" stroke="url(#fxGoldGrad-{card?.id || 1})" stroke-width="1.2" stroke-opacity="0.45" />
            <circle cx="100" cy="140" r="54" stroke="url(#fxGoldGrad-{card?.id || 1})" stroke-width="0.8" stroke-dasharray="3 3" stroke-opacity="0.4" />
            <polygon
              points="100,66 152,88 174,140 152,192 100,214 48,192 26,140 48,88"
              stroke="url(#fxGoldGrad-{card?.id || 1})"
              stroke-width="1"
              stroke-opacity="0.35"
              fill="none"
            />

            <!-- Top & Bottom Tactical Wing Chevrons -->
            <path d="M65 44 L100 30 L135 44" stroke="url(#fxGoldGrad-{card?.id || 1})" stroke-width="1.5" stroke-opacity="0.55" fill="none" />
            <path d="M75 52 L100 40 L125 52" stroke="url(#fxGoldGrad-{card?.id || 1})" stroke-width="1" stroke-opacity="0.35" fill="none" />
            <path d="M65 236 L100 250 L135 236" stroke="url(#fxGoldGrad-{card?.id || 1})" stroke-width="1.5" stroke-opacity="0.55" fill="none" />
            <path d="M75 228 L100 240 L125 228" stroke="url(#fxGoldGrad-{card?.id || 1})" stroke-width="1" stroke-opacity="0.35" fill="none" />

            <!-- Circuit Telemetry Traces -->
            <path d="M18 75 H38 L48 85 M182 75 H162 L152 85" stroke="#FDE047" stroke-width="0.9" stroke-opacity="0.35" />
            <path d="M18 205 H38 L48 195 M182 205 H162 L152 195" stroke="#FDE047" stroke-width="0.9" stroke-opacity="0.35" />

            <!-- Corner Gold Rivet Diamonds -->
            <rect x="22" y="22" width="6" height="6" transform="rotate(45 25 25)" fill="#FDE047" fill-opacity="0.75" />
            <rect x="172" y="22" width="6" height="6" transform="rotate(45 175 25)" fill="#FDE047" fill-opacity="0.75" />
            <rect x="22" y="252" width="6" height="6" transform="rotate(45 25 255)" fill="#FDE047" fill-opacity="0.75" />
            <rect x="172" y="252" width="6" height="6" transform="rotate(45 175 255)" fill="#FDE047" fill-opacity="0.75" />
          </svg>

          <!-- Top Micro-Telemetry Header -->
          {#if size !== 'xs'}
            <div class="gold-back-telemetry-top">
              <span class="gold-dot"></span>
              <span class="gold-telemetry-text">PUBG MOBILE</span>
              <span class="gold-dot"></span>
            </div>
          {/if}

          <!-- Center 3D Embossed Metallic Gold "FX" Medallion Crest -->
          <div class="gold-fx-crest-wrap">
            <div class="gold-fx-shield">
              <div class="gold-fx-ring"></div>
              <span class="gold-fx-monogram" data-text="FX">FX</span>
              {#if size === 'md' || size === 'lg'}
                <span class="gold-fx-sub">ARENA TDM</span>
              {/if}
            </div>
          </div>

          <!-- Bottom Micro-Telemetry Footer -->
          {#if size !== 'xs'}
            <div class="gold-back-telemetry-bottom">
              <span class="gold-telemetry-code">
                {size === 'sm' ? 'FX • TDM' : 'TACTICAL COLLECTION'}
              </span>
            </div>
          {/if}

          <!-- Continuous Diagonal Golden Light Sheen Sweep -->
          <div class="gold-sheen-sweep"></div>
          <!-- Interactive Gold Glare Spotlight -->
          <div class="tcg-card__glare gold-glare"></div>
        </div>
      </div>

      <!-- ============================================================ -->
      <!-- SIDE B: PUBG ESPORTS HUD FRONT SIDE + BLAZING NEON SHADERS   -->
      <!-- ============================================================ -->
      <div class="pubg-card-face pubg-card-front">
        {#if localFlipped || (size !== 'xs' && size !== 'sm')}
        <!-- LAYER 0: Blazing Neon Outer Flame Aura & Conic Spinning Plasma Border -->
        <div class="neon-blazing-aura"></div>
        <div class="neon-conic-border"></div>

        <!-- Animated Plasma Flame Wisps for Mifik (Purple), Gold, & Epik (Crimson Red) -->
        {#if (rarityKey === 'mythic' || rarityKey === 'epic' || rarityKey === 'gold') && !isGrayscale}
          <div class="neon-flame-crown" aria-hidden="true">
            <span class="flame-tongue t1"></span>
            <span class="flame-tongue t2"></span>
            <span class="flame-tongue t3"></span>
            <span class="flame-tongue t4"></span>
          </div>
        {/if}

        <!-- Main Chamfered Tactical Card Body -->
        <div class="front-hud-inner">
          <!-- LAYER 1: Rarity-Themed Tactical Arena Backdrop -->
          <div class="front-arena-bg">
            <div class="arena-radial-core"></div>
            <div class="arena-cyber-grid"></div>
            <div class="arena-diagonal-stripes"></div>
          </div>

          <!-- LAYER 2: Character Artwork Viewport (Pop-Out 3D Parallax translateZ(20px)) -->
          <div class="front-character-layer" class:is-custom-art={card?.hasCustomImage}>
            {#if effectiveImageSrc && !imageError}
              <img
                src={effectiveImageSrc}
                alt={displayCardName}
                class="character-img"
                class:is-loaded={imageLoaded}
                loading="eager"
                fetchpriority="high"
                decoding="async"
                on:load={() => {
                  imageLoaded = true;
                  if (effectiveImageSrc) loadedImagesCache.add(effectiveImageSrc);
                }}
                on:error={() => (imageError = true)}
              />
            {/if}

            <!-- Bespoke High-Detail PUBG Tactical Character Silhouette / Vector Artwork Fallback -->
            {#if !effectiveImageSrc || imageError}
              <div class="character-svg-fallback" aria-hidden="true">
                <svg viewBox="0 0 220 290" fill="none" xmlns="http://www.w3.org/2000/svg" class="pubg-hero-svg">
                  <defs>
                    <linearGradient id="heroArmor-{card?.id || 1}" x1="0%" y1="0%" x2="100%" y2="100%">
                      <stop offset="0%" stop-color="#334155" />
                      <stop offset="50%" stop-color="#1E293B" />
                      <stop offset="100%" stop-color="#090D16" />
                    </linearGradient>
                    <linearGradient id="heroAccent-{card?.id || 1}" x1="0%" y1="0%" x2="100%" y2="100%">
                      <stop offset="0%" stop-color={rarityMeta.bright} />
                      <stop offset="50%" stop-color={rarityMeta.primary} />
                      <stop offset="100%" stop-color={rarityMeta.secondary} />
                    </linearGradient>
                    <radialGradient id="heroHalo-{card?.id || 1}" cx="50%" cy="42%" r="48%">
                      <stop offset="0%" stop-color={rarityMeta.primary} stop-opacity="0.55" />
                      <stop offset="60%" stop-color={rarityMeta.secondary} stop-opacity="0.16" />
                      <stop offset="100%" stop-color="#000000" stop-opacity="0" />
                    </radialGradient>
                  </defs>

                  <!-- Rarity Power Halo Behind Character -->
                  <circle cx="110" cy="122" r="86" fill="url(#heroHalo-{card?.id || 1})" />

                  <!-- Mythic / Gold / Epic Energy Wings / Tactical Fin Array -->
                  {#if rarityKey === 'mythic' || rarityKey === 'epic' || rarityKey === 'gold'}
                    <g opacity="0.85">
                      <!-- Left Plasma Wing -->
                      <path
                        d="M18 72 L72 108 L58 126 L12 96 Z M10 108 L68 132 L56 148 L8 130 Z M24 148 L72 156 L62 170 L28 166 Z"
                        fill="url(#heroAccent-{card?.id || 1})"
                        opacity="0.55"
                      />
                      <!-- Right Plasma Wing -->
                      <path
                        d="M202 72 L148 108 L162 126 L208 96 Z M210 108 L152 132 L164 148 L212 130 Z M196 148 L148 156 L158 170 L192 166 Z"
                        fill="url(#heroAccent-{card?.id || 1})"
                        opacity="0.55"
                      />
                    </g>
                  {/if}

                  <!-- Crossed Tactical Rifles Behind Shoulders -->
                  <g stroke="url(#heroAccent-{card?.id || 1})" stroke-width="1.3" opacity="0.75">
                    <!-- Left Barrel (AWM / M416 Silhouette) -->
                    <path d="M26 42 L88 124 L80 130 L18 48 Z" fill="#0F172A" />
                    <rect x="20" y="34" width="6" height="14" transform="rotate(-38 23 41)" fill={rarityMeta.primary} />
                    <!-- Right Barrel -->
                    <path d="M194 42 L132 124 L140 130 L202 48 Z" fill="#0F172A" />
                    <rect x="194" y="34" width="6" height="14" transform="rotate(38 197 41)" fill={rarityMeta.primary} />
                  </g>

                  <!-- Heavy Armored Tactical Torso & Shoulder Pauldrons -->
                  <path
                    d="M34 152 L68 126 L110 134 L152 126 L186 152 L198 248 L22 248 Z"
                    fill="url(#heroArmor-{card?.id || 1})"
                    stroke="url(#heroAccent-{card?.id || 1})"
                    stroke-width="1.8"
                  />

                  <!-- Shoulder Armor Plates -->
                  <polygon
                    points="26,154 68,128 74,162 34,178"
                    fill="#1E293B"
                    stroke="url(#heroAccent-{card?.id || 1})"
                    stroke-width="1.5"
                  />
                  <polygon
                    points="194,154 152,128 146,162 186,178"
                    fill="#1E293B"
                    stroke="url(#heroAccent-{card?.id || 1})"
                    stroke-width="1.5"
                  />

                  <!-- Tactical Rig / Level-3 Vest Plates & Glowing Core -->
                  <polygon
                    points="74,144 146,144 156,226 64,226"
                    fill="#0B1120"
                    stroke="url(#heroAccent-{card?.id || 1})"
                    stroke-width="1.2"
                  />
                  <polygon
                    points="92,158 128,158 122,192 98,192"
                    fill="url(#heroAccent-{card?.id || 1})"
                    opacity="0.88"
                  />
                  <path d="M78 202 H142 M82 214 H138" stroke={rarityMeta.bright} stroke-width="2" stroke-opacity="0.55" />

                  {#if archetypeIndex === 0 || archetypeIndex === 3}
                    <!-- ARCHETYPE: Iconic PUBG Level-3 Spetsnaz Welding Helmet -->
                    <path
                      d="M72 78 C72 50, 148 50, 148 78 L152 118 L134 134 L86 134 L68 118 Z"
                      fill="url(#heroArmor-{card?.id || 1})"
                      stroke="url(#heroAccent-{card?.id || 1})"
                      stroke-width="2"
                    />
                    <!-- Helmet Brow Shield Plate -->
                    <path d="M70 84 H150 L146 112 H74 Z" fill="#0F172A" stroke={rarityMeta.primary} stroke-width="1.4" />
                    <!-- Glowing Level-3 Visor Slit Lattice -->
                    <rect x="80" y="91" width="60" height="12" rx="2" fill="url(#heroAccent-{card?.id || 1})" />
                    <path d="M92 91 V103 M104 91 V103 M116 91 V103 M128 91 V103" stroke="#090D16" stroke-width="2.2" />
                    <!-- Helmet Rivets & Chin Guard -->
                    <circle cx="80" cy="74" r="2.2" fill={rarityMeta.bright} />
                    <circle cx="140" cy="74" r="2.2" fill={rarityMeta.bright} />
                    <path d="M88 118 H132 L126 130 H94 Z" fill="#1E293B" stroke={rarityMeta.primary} stroke-width="1" />
                  {:else if archetypeIndex === 1}
                    <!-- ARCHETYPE: AWM Sniper Hooded Ghost Operative -->
                    <path
                      d="M64 128 L74 62 L110 46 L146 62 L156 128 L132 138 L88 138 Z"
                      fill="#0F172A"
                      stroke="url(#heroAccent-{card?.id || 1})"
                      stroke-width="2"
                    />
                    <!-- Inner Shadow Hood & Glowing Cyber Optic Goggles -->
                    <polygon points="80,74 140,74 134,124 86,124" fill="#050811" />
                    <polygon points="84,92 106,96 104,104 82,100" fill={rarityMeta.bright} />
                    <circle cx="128" cy="97" r="9" stroke={rarityMeta.bright} stroke-width="2.2" fill={rarityMeta.primary} fill-opacity="0.4" />
                    <circle cx="128" cy="97" r="3" fill="#FFFFFF" />
                    <!-- Ballistic Respirator Mask -->
                    <polygon points="92,108 128,108 122,128 98,128" fill="#1E293B" stroke={rarityMeta.primary} stroke-width="1.2" />
                  {:else if archetypeIndex === 2}
                    <!-- ARCHETYPE: Pharaoh / Raven X-Suit Mythic Commander -->
                    <!-- Horned / Winged Crown Crest -->
                    <polygon points="56,52 84,74 78,92 48,68" fill="url(#heroAccent-{card?.id || 1})" />
                    <polygon points="164,52 136,74 142,92 172,68" fill="url(#heroAccent-{card?.id || 1})" />
                    <polygon points="110,36 122,66 110,76 98,66" fill={rarityMeta.bright} />
                    <!-- Armored X-Suit Helm -->
                    <polygon
                      points="74,68 146,68 152,114 130,136 90,136 68,114"
                      fill="url(#heroArmor-{card?.id || 1})"
                      stroke="url(#heroAccent-{card?.id || 1})"
                      stroke-width="2"
                    />
                    <!-- Glowing V-Visor Eyes -->
                    <polygon points="82,90 106,98 104,106 80,98" fill={rarityMeta.bright} />
                    <polygon points="138,90 114,98 116,106 140,98" fill={rarityMeta.bright} />
                    <path d="M110 74 V128" stroke={rarityMeta.primary} stroke-width="1.5" />
                  {:else}
                    <!-- ARCHETYPE: Conqueror Crowned Vanguard Champion -->
                    <polygon
                      points="72,60 92,72 110,48 128,72 148,60 144,82 76,82"
                      fill="url(#heroAccent-{card?.id || 1})"
                    />
                    <path
                      d="M74 76 H146 L150 116 L130 134 H90 L70 116 Z"
                      fill="url(#heroArmor-{card?.id || 1})"
                      stroke="url(#heroAccent-{card?.id || 1})"
                      stroke-width="2"
                    />
                    <!-- Full Tactical Visor Shield -->
                    <polygon
                      points="80,88 140,88 134,108 110,114 86,108"
                      fill="url(#heroAccent-{card?.id || 1})"
                    />
                    <path d="M86 94 H134" stroke="#FFFFFF" stroke-width="1.8" stroke-opacity="0.8" />
                  {/if}
                </svg>
              </div>
            {/if}

            <!-- Inner Gaming Vignette & Edge Rim Glow for Standard Avatars -->
            {#if !card?.hasCustomImage}
              <div class="character-vignette-frame" aria-hidden="true"></div>
            {/if}
          </div>

          <!-- LAYER 2.5: 3D Floating Gaming Ornaments Layer (Only on standard fallback avatar cards) -->
          {#if size !== 'xs' && !card?.hasCustomImage}
            <div
              class="front-ornament-layer ornament-{ornamentType}"
              style="--sec-accent: {secondaryAccent};"
              aria-hidden="true"
            >
              <!-- Animated Laser Scanline -->
              <div class="ornament-scanline"></div>

              {#if ornamentType === 'raven_feathers'}
                <!-- CARD 1: RAVEN VALKYRIE — Floating Raven Feathers, Bird-Skull Crest & V-Sign Reticle -->
                <svg class="ornament-svg" viewBox="0 0 220 310" fill="none" xmlns="http://www.w3.org/2000/svg">
                  <defs>
                    <linearGradient id="ravenEmerald-{card?.id || 1}" x1="0%" y1="0%" x2="100%" y2="100%">
                      <stop offset="0%" stop-color="#86EFAC" />
                      <stop offset="50%" stop-color="#4ADE80" />
                      <stop offset="100%" stop-color="#FF1E56" />
                    </linearGradient>
                  </defs>

                  <!-- Top Cyber Wing Frame -->
                  <path
                    d="M14 44 L44 28 H82 M206 44 L176 28 H138"
                    stroke="url(#ravenEmerald-{card?.id || 1})"
                    stroke-width="1.5"
                    stroke-opacity="0.85"
                  />

                  <!-- Left Floating Raven Feathers (Animated Group) -->
                  <g class="orn-float-slow">
                    <path
                      d="M12 92 C24 84, 34 94, 22 114 C16 106, 12 98, 12 92 Z"
                      fill="#4ADE80"
                      fill-opacity="0.35"
                      stroke="#86EFAC"
                      stroke-width="1.2"
                    />
                    <path d="M14 94 L21 111" stroke="#FFFFFF" stroke-width="0.9" stroke-opacity="0.8" />
                    <path
                      d="M16 154 C30 144, 38 158, 20 176 C15 168, 14 160, 16 154 Z"
                      fill="#FF1E56"
                      fill-opacity="0.42"
                      stroke="#FDA4AF"
                      stroke-width="1.1"
                    />
                  </g>

                  <!-- Right Floating Raven Feathers -->
                  <g class="orn-float-reverse">
                    <path
                      d="M206 84 C192 76, 184 88, 198 108 C204 99, 207 91, 206 84 Z"
                      fill="#FF1E56"
                      fill-opacity="0.38"
                      stroke="#FDA4AF"
                      stroke-width="1.2"
                    />
                    <path
                      d="M204 166 C190 156, 182 170, 198 188 C203 180, 205 172, 204 166 Z"
                      fill="#4ADE80"
                      fill-opacity="0.38"
                      stroke="#86EFAC"
                      stroke-width="1.2"
                    />
                  </g>

                  <!-- Bird-Skull Arm Crest Emblem (Left Mid-Frame) -->
                  <g class="orn-pulse" transform="translate(14, 190)">
                    <polygon
                      points="16,0 32,8 32,24 16,34 0,24 0,8"
                      fill="#06140E"
                      fill-opacity="0.82"
                      stroke="#4ADE80"
                      stroke-width="1.3"
                    />
                    <!-- Stylized Raven Skull Beak -->
                    <path
                      d="M16 6 L24 16 L16 28 L8 16 Z"
                      fill="#F8FAFC"
                      stroke="#FF1E56"
                      stroke-width="0.9"
                    />
                    <circle cx="13" cy="14" r="1.6" fill="#FF1E56" />
                    <circle cx="19" cy="14" r="1.6" fill="#FF1E56" />
                  </g>

                  <!-- Victory 2-Finger Peace Target Reticle (Right Mid-Frame) -->
                  <g class="orn-pulse" transform="translate(166, 118)">
                    <circle cx="20" cy="20" r="16" stroke="#4ADE80" stroke-width="1.2" stroke-dasharray="5 3" />
                    <circle cx="20" cy="20" r="11" stroke="#FF1E56" stroke-width="0.9" stroke-opacity="0.8" />
                    <!-- V-Sign Energy Lines -->
                    <path d="M14 27 L20 11 L26 27" stroke="#86EFAC" stroke-width="1.8" stroke-linecap="round" />
                  </g>

                  <!-- Tactical HUD Micro-Labels -->
                  <text x="16" y="184" fill="#86EFAC" font-size="6.5" font-family="Orbitron, monospace" font-weight="800" letter-spacing="1">RAVEN // SKULL</text>
                  <text x="150" y="112" fill="#FDA4AF" font-size="6.5" font-family="Orbitron, monospace" font-weight="800" letter-spacing="1">V-SIGN LOCK</text>
                </svg>

              {:else if ornamentType === 'spiked_helmet'}
                <!-- CARD 2: GOLDEN HORN VANGUARD — Dual Golden Horn Halo, Ballistic Radar & Sparks -->
                <svg class="ornament-svg" viewBox="0 0 220 310" fill="none" xmlns="http://www.w3.org/2000/svg">
                  <defs>
                    <linearGradient id="hornGold-{card?.id || 2}" x1="0%" y1="0%" x2="100%" y2="100%">
                      <stop offset="0%" stop-color="#FEF08A" />
                      <stop offset="50%" stop-color="#FACC15" />
                      <stop offset="100%" stop-color="#4ADE80" />
                    </linearGradient>
                  </defs>

                  <!-- Golden Dual-Horn Energy Crown (Top Halo Framing Spiked Helmet) -->
                  <g class="orn-pulse">
                    <!-- Left Golden Horn Energy Arc -->
                    <path
                      d="M68 58 C46 44, 36 24, 52 10 C54 26, 64 40, 82 50 Z"
                      fill="url(#hornGold-{card?.id || 2})"
                      fill-opacity="0.55"
                      stroke="#FEF08A"
                      stroke-width="1.4"
                    />
                    <!-- Right Golden Horn Energy Arc -->
                    <path
                      d="M152 58 C174 44, 184 24, 168 10 C166 26, 156 40, 138 50 Z"
                      fill="url(#hornGold-{card?.id || 2})"
                      fill-opacity="0.55"
                      stroke="#FEF08A"
                      stroke-width="1.4"
                    />
                    <!-- Crown Spikes & Halo Ring -->
                    <path
                      d="M58 46 Q110 26 162 46"
                      stroke="#FACC15"
                      stroke-width="1.3"
                      stroke-dasharray="4 3"
                    />
                  </g>

                  <!-- Left & Right Ballistic Armor Brackets -->
                  <path
                    d="M14 78 L26 68 V136 L14 146 M206 78 L194 68 V136 L206 146"
                    stroke="url(#hornGold-{card?.id || 2})"
                    stroke-width="1.6"
                    stroke-opacity="0.85"
                  />

                  <!-- Rotating Ballistic Radar Ring (Bottom-Left) -->
                  <g transform="translate(32, 192)">
                    <circle cx="0" cy="0" r="18" stroke="#FACC15" stroke-width="1.2" stroke-dasharray="6 4" class="orn-spin" />
                    <circle cx="0" cy="0" r="11" stroke="#4ADE80" stroke-width="1" />
                    <polygon points="0,-7 6,5 -6,5" fill="#FACC15" />
                  </g>

                  <!-- Golden-Emerald Energy Sparks -->
                  <g class="orn-float-slow">
                    <polygon points="192,164 197,172 192,180 187,172" fill="#FACC15" />
                    <polygon points="24,152 28,158 24,164 20,158" fill="#4ADE80" />
                    <polygon points="186,196 190,202 186,208 182,202" fill="#FEF08A" />
                  </g>

                  <text x="14" y="166" fill="#FEF08A" font-size="6.5" font-family="Orbitron, monospace" font-weight="800" letter-spacing="1">LV.3 // SPIKE HELM</text>
                  <text x="136" y="192" fill="#86EFAC" font-size="6.5" font-family="Orbitron, monospace" font-weight="800" letter-spacing="1">GOLD VANGUARD</text>
                </svg>

              {:else if ornamentType === 'crimson_shinobi'}
                <!-- CARD 3: CRIMSON SILENCE SHINOBI — Devil-Horn Neon Arcs, 0dB Stealth Waveform & Gold Filigree -->
                <svg class="ornament-svg" viewBox="0 0 220 310" fill="none" xmlns="http://www.w3.org/2000/svg">
                  <defs>
                    <linearGradient id="shinobiGoldRed-{card?.id || 3}" x1="0%" y1="0%" x2="100%" y2="100%">
                      <stop offset="0%" stop-color="#FF1E56" />
                      <stop offset="50%" stop-color="#F59E0B" />
                      <stop offset="100%" stop-color="#4ADE80" />
                    </linearGradient>
                  </defs>

                  <!-- Red Phone Booth Cyber Frame Corners & Golden Dragon Filigree -->
                  <path
                    d="M12 52 V32 H46 L54 40 M208 52 V32 H174 L166 40"
                    stroke="url(#shinobiGoldRed-{card?.id || 3})"
                    stroke-width="1.7"
                  />
                  <path
                    d="M12 204 V222 H44 M208 204 V222 H176"
                    stroke="#F59E0B"
                    stroke-width="1.5"
                  />

                  <!-- Glowing Crimson Devil-Horn Neon Arcs -->
                  <g class="orn-pulse">
                    <path
                      d="M64 46 C52 28, 56 14, 72 16 C64 24, 66 36, 76 44 Z"
                      fill="#FF1E56"
                      fill-opacity="0.7"
                      stroke="#FDA4AF"
                      stroke-width="1.2"
                    />
                    <path
                      d="M156 46 C168 28, 164 14, 148 16 C156 24, 154 36, 144 44 Z"
                      fill="#FF1E56"
                      fill-opacity="0.7"
                      stroke="#FDA4AF"
                      stroke-width="1.2"
                    />
                  </g>

                  <!-- Stealth Acoustic Wave HUD ("0dB // SHHH") on Left & Right Flanks -->
                  <g class="orn-pulse" transform="translate(14, 128)">
                    <rect x="0" y="0" width="44" height="22" rx="4" fill="#090D16" fill-opacity="0.82" stroke="#F59E0B" stroke-width="1.1" />
                    <!-- Soundwave Equalizer Bars -->
                    <line x1="8" y1="15" x2="8" y2="7" stroke="#FF1E56" stroke-width="2" stroke-linecap="round" />
                    <line x1="14" y1="18" x2="14" y2="4" stroke="#FDE047" stroke-width="2" stroke-linecap="round" />
                    <line x1="20" y1="14" x2="20" y2="8" stroke="#4ADE80" stroke-width="2" stroke-linecap="round" />
                    <line x1="26" y1="17" x2="26" y2="5" stroke="#FF1E56" stroke-width="2" stroke-linecap="round" />
                    <line x1="32" y1="13" x2="32" y2="9" stroke="#FDE047" stroke-width="2" stroke-linecap="round" />
                    <line x1="38" y1="15" x2="38" y2="7" stroke="#4ADE80" stroke-width="2" stroke-linecap="round" />
                  </g>

                  <!-- Golden Gauntlet Silence Badge (Right Flank) -->
                  <g class="orn-float-slow" transform="translate(162, 128)">
                    <polygon points="22,0 44,11 22,22 0,11" fill="#090D16" fill-opacity="0.85" stroke="#F59E0B" stroke-width="1.2" />
                    <circle cx="22" cy="11" r="4" fill="#FF1E56" />
                  </g>

                  <text x="14" y="122" fill="#FDE047" font-size="6.5" font-family="Orbitron, monospace" font-weight="800" letter-spacing="1">0dB // SHHH</text>
                  <text x="142" y="164" fill="#FDA4AF" font-size="6.5" font-family="Orbitron, monospace" font-weight="800" letter-spacing="1">SILENT KILL</text>
                </svg>

              {:else if ornamentType === 'platinum_phantom'}
                <!-- CARD 4: PLATINUM CYBER PHANTOM — Biometric Face-Lock Scanner & Cryo-Emerald Shards -->
                <svg class="ornament-svg" viewBox="0 0 220 310" fill="none" xmlns="http://www.w3.org/2000/svg">
                  <defs>
                    <linearGradient id="cryoGrad-{card?.id || 4}" x1="0%" y1="0%" x2="100%" y2="100%">
                      <stop offset="0%" stop-color="#E0F2FE" />
                      <stop offset="50%" stop-color="#38BDF8" />
                      <stop offset="100%" stop-color="#4ADE80" />
                    </linearGradient>
                  </defs>

                  <!-- Biometric Face-Lock Optic Scanner Corner Brackets (Framing Hands & Gaze) -->
                  <g class="orn-pulse" stroke="url(#cryoGrad-{card?.id || 4})" stroke-width="1.8">
                    <!-- Top-Left Bracket -->
                    <path d="M36 74 V52 H60" />
                    <!-- Top-Right Bracket -->
                    <path d="M184 74 V52 H160" />
                    <!-- Bottom-Left Bracket -->
                    <path d="M36 164 V186 H60" />
                    <!-- Bottom-Right Bracket -->
                    <path d="M184 164 V186 H160" />
                  </g>

                  <!-- Subtle Optic Crosshair Ticks Outside Face Center -->
                  <line x1="24" y1="118" x2="38" y2="118" stroke="#38BDF8" stroke-width="1.4" />
                  <line x1="182" y1="118" x2="196" y2="118" stroke="#38BDF8" stroke-width="1.4" />
                  <circle cx="36" cy="52" r="2.5" fill="#E0F2FE" />
                  <circle cx="184" cy="52" r="2.5" fill="#E0F2FE" />

                  <!-- Floating Cryo-Emerald Crystal Shards -->
                  <g class="orn-float-slow">
                    <polygon
                      points="18,82 26,96 18,110 10,96"
                      fill="#38BDF8"
                      fill-opacity="0.45"
                      stroke="#E0F2FE"
                      stroke-width="1.1"
                    />
                    <polygon
                      points="202,134 210,148 202,162 194,148"
                      fill="#4ADE80"
                      fill-opacity="0.45"
                      stroke="#86EFAC"
                      stroke-width="1.1"
                    />
                  </g>
                  <g class="orn-float-reverse">
                    <polygon
                      points="200,72 206,82 200,92 194,82"
                      fill="#E0F2FE"
                      fill-opacity="0.6"
                      stroke="#38BDF8"
                      stroke-width="1"
                    />
                    <polygon
                      points="20,174 27,186 20,198 13,186"
                      fill="#4ADE80"
                      fill-opacity="0.5"
                      stroke="#E0F2FE"
                      stroke-width="1"
                    />
                  </g>

                  <text x="38" y="46" fill="#E0F2FE" font-size="6.5" font-family="Orbitron, monospace" font-weight="800" letter-spacing="1.2">CRYO-OPTIC // LOCK</text>
                  <text x="122" y="198" fill="#86EFAC" font-size="6.5" font-family="Orbitron, monospace" font-weight="800" letter-spacing="1">NEURAL 99.8%</text>
                </svg>

              {:else if ornamentType === 'silver_assassin'}
                <!-- CARD 5: SILVER SHADOW QUEEN — Crossed Silver-Emerald Katana Slash Arcs & Shadow Octagon -->
                <svg class="ornament-svg" viewBox="0 0 220 310" fill="none" xmlns="http://www.w3.org/2000/svg">
                  <defs>
                    <linearGradient id="katanaSilver-{card?.id || 5}" x1="0%" y1="0%" x2="100%" y2="100%">
                      <stop offset="0%" stop-color="#FFFFFF" />
                      <stop offset="50%" stop-color="#CBD5E1" />
                      <stop offset="100%" stop-color="#4ADE80" />
                    </linearGradient>
                  </defs>

                  <!-- Sacred Shadow Octagon Perimeter Ring -->
                  <polygon
                    points="64,26 156,26 204,74 204,174 156,222 64,222 16,174 16,74"
                    stroke="url(#katanaSilver-{card?.id || 5})"
                    stroke-width="1.1"
                    stroke-dasharray="8 4"
                    stroke-opacity="0.55"
                    fill="none"
                  />

                  <!-- Crossed Silver-Emerald Katana Energy Slash Arcs -->
                  <g class="orn-pulse">
                    <!-- Upper Left-to-Right Katana Blade Arc -->
                    <path
                      d="M12 68 Q62 28 134 38 Q72 42 18 78 Z"
                      fill="url(#katanaSilver-{card?.id || 5})"
                      fill-opacity="0.78"
                    />
                    <!-- Lower Right-to-Left Katana Blade Arc -->
                    <path
                      d="M208 176 Q156 218 84 208 Q148 202 202 164 Z"
                      fill="url(#katanaSilver-{card?.id || 5})"
                      fill-opacity="0.78"
                    />
                  </g>

                  <!-- Floating Emerald & Silver Assassin Diamond Nodes -->
                  <g class="orn-float-slow">
                    <rect x="18" y="114" width="9" height="9" transform="rotate(45 22.5 118.5)" fill="#4ADE80" stroke="#FFFFFF" stroke-width="1" />
                    <rect x="192" y="96" width="9" height="9" transform="rotate(45 196.5 100.5)" fill="#E2E8F0" stroke="#4ADE80" stroke-width="1" />
                    <rect x="26" y="192" width="7" height="7" transform="rotate(45 29.5 195.5)" fill="#E2E8F0" stroke="#4ADE80" stroke-width="1" />
                  </g>

                  <text x="16" y="142" fill="#E2E8F0" font-size="6.5" font-family="Orbitron, monospace" font-weight="800" letter-spacing="1">SHADOW // BLADE</text>
                  <text x="136" y="218" fill="#86EFAC" font-size="6.5" font-family="Orbitron, monospace" font-weight="800" letter-spacing="1">SILVER VIPER</text>
                </svg>

              {:else if ornamentType === 'syndicate_crest'}
                <!-- CARD 6: SYNDICATE BARON — Golden Mafia Crest & Tommy Gun Drum Reticle -->
                <svg class="ornament-svg" viewBox="0 0 220 310" fill="none" xmlns="http://www.w3.org/2000/svg">
                  <path
                    d="M14 50 L36 32 H80 M206 50 L184 32 H140 M14 198 L36 216 H80 M206 198 L184 216 H140"
                    stroke="#F59E0B"
                    stroke-width="1.5"
                    stroke-opacity="0.82"
                  />
                  <g class="orn-pulse" transform="translate(164, 118)">
                    <circle cx="20" cy="20" r="16" stroke="#F59E0B" stroke-width="1.2" stroke-dasharray="4 3" />
                    <circle cx="20" cy="20" r="6" stroke="#4ADE80" stroke-width="1.2" />
                  </g>
                  <text x="16" y="190" fill="#FDE047" font-size="6.5" font-family="Orbitron, monospace" font-weight="800" letter-spacing="1">SYNDICATE // MOB</text>
                </svg>

              {:else if ornamentType === 'golden_horns_camo'}
                <!-- CARD 7: YELLOW CAMO STALKER — Golden Spike Crown & Stealth Camo Hexagons -->
                <svg class="ornament-svg" viewBox="0 0 220 310" fill="none" xmlns="http://www.w3.org/2000/svg">
                  <path
                    d="M64 46 L82 22 L96 42 M156 46 L138 22 L124 42"
                    stroke="#FACC15"
                    stroke-width="1.6"
                    stroke-opacity="0.85"
                  />
                  <g class="orn-float-slow">
                    <polygon points="22,110 32,116 32,128 22,134 12,128 12,116" stroke="#FACC15" stroke-width="1.1" fill="#4ADE80" fill-opacity="0.25" />
                    <polygon points="198,136 208,142 208,154 198,160 188,154 188,142" stroke="#4ADE80" stroke-width="1.1" fill="#FACC15" fill-opacity="0.25" />
                  </g>
                  <text x="16" y="196" fill="#FEF08A" font-size="6.5" font-family="Orbitron, monospace" font-weight="800" letter-spacing="1">CAMO // STALKER</text>
                </svg>

              {:else if ornamentType === 'supercar_drift'}
                <!-- CARD 8: MUMMY APEX RACER — Cyber Speedometer Arc & Drift Telemetry Lines -->
                <svg class="ornament-svg" viewBox="0 0 220 310" fill="none" xmlns="http://www.w3.org/2000/svg">
                  <path
                    d="M12 72 H42 L54 58 M208 72 H178 L166 58"
                    stroke="#38BDF8"
                    stroke-width="1.5"
                    stroke-opacity="0.85"
                  />
                  <circle cx="110" cy="124" r="74" stroke="#38BDF8" stroke-width="1.1" stroke-dasharray="10 6" stroke-opacity="0.45" class="orn-spin" />
                  <text x="16" y="196" fill="#E0F2FE" font-size="6.5" font-family="Orbitron, monospace" font-weight="800" letter-spacing="1">APEX // DRIFT</text>
                </svg>

              {:else if ornamentType === 'blizzard_snow'}
                <!-- CARD 9: BLIZZARD DUO OPERATIVES — Arctic Frost Crystals & Dual Lock Brackets -->
                <svg class="ornament-svg" viewBox="0 0 220 310" fill="none" xmlns="http://www.w3.org/2000/svg">
                  <path
                    d="M16 62 V38 H42 M204 62 V38 H178 M16 188 V212 H42 M204 188 V212 H178"
                    stroke="#E2E8F0"
                    stroke-width="1.5"
                    stroke-opacity="0.82"
                  />
                  <g class="orn-float-slow">
                    <polygon points="24,116 30,124 24,132 18,124" fill="#E2E8F0" fill-opacity="0.65" stroke="#4ADE80" stroke-width="0.9" />
                    <polygon points="196,116 202,124 196,132 190,124" fill="#4ADE80" fill-opacity="0.65" stroke="#E2E8F0" stroke-width="0.9" />
                  </g>
                  <text x="16" y="198" fill="#F8FAFC" font-size="6.5" font-family="Orbitron, monospace" font-weight="800" letter-spacing="1">FROST // DUO</text>
                </svg>

              {:else if ornamentType === 'solar_falcon'}
                <!-- CARD 10: SOLAR FALCON STRIKER — Flaming Falcon Wings & Solar Crest -->
                <svg class="ornament-svg" viewBox="0 0 220 310" fill="none" xmlns="http://www.w3.org/2000/svg">
                  <path
                    d="M14 78 L48 42 H82 M206 78 L172 42 H138"
                    stroke="#EF4444"
                    stroke-width="1.6"
                    stroke-opacity="0.85"
                  />
                  <g class="orn-pulse">
                    <polygon points="20,132 36,118 28,148" fill="#EF4444" fill-opacity="0.55" stroke="#FDE047" stroke-width="1" />
                    <polygon points="200,132 184,118 192,148" fill="#EF4444" fill-opacity="0.55" stroke="#FDE047" stroke-width="1" />
                  </g>
                  <text x="16" y="198" fill="#FCA5A5" font-size="6.5" font-family="Orbitron, monospace" font-weight="800" letter-spacing="1">SOLAR // FALCON</text>
                </svg>

              {:else if ornamentType === 'noir_twintail'}
                <!-- CARD 11: NOIR TWINTAIL — Monochromatic Tactical Optics & Minimalist Grid -->
                <svg class="ornament-svg" viewBox="0 0 220 310" fill="none" xmlns="http://www.w3.org/2000/svg">
                  <path d="M14 62 V38 H38 M206 62 V38 H182 M14 186 V210 H38 M206 186 V210 H182" stroke="#E2E8F0" stroke-width="1.5" stroke-opacity="0.75" />
                  <circle cx="110" cy="116" r="54" stroke="#4ADE80" stroke-width="0.8" stroke-dasharray="3 5" stroke-opacity="0.4" />
                  <text x="16" y="198" fill="#E2E8F0" font-size="6.5" font-family="Orbitron, monospace" font-weight="800" letter-spacing="1">NOIR // TWINTAIL</text>
                </svg>

              {:else if ornamentType === 'glacier_ice'}
                <!-- CARD 12: GLACIER GODZILLA — Crystalline Ice Shards & Godzilla Dorsal Glow -->
                <svg class="ornament-svg" viewBox="0 0 220 310" fill="none" xmlns="http://www.w3.org/2000/svg">
                  <path d="M14 68 L36 34 H68 M206 68 L184 34 H152" stroke="#38BDF8" stroke-width="1.8" stroke-opacity="0.85" />
                  <polygon points="104,26 110,14 116,26" fill="#38BDF8" fill-opacity="0.6" stroke="#BAE6FD" stroke-width="1" />
                  <text x="16" y="198" fill="#38BDF8" font-size="6.5" font-family="Orbitron, monospace" font-weight="800" letter-spacing="1">GLACIER // FROST</text>
                </svg>

              {:else if ornamentType === 'shark_camo'}
                <!-- CARD 13: CYBER SHARK — Bape Serrated Jaw Angles & Camo Geometry -->
                <svg class="ornament-svg" viewBox="0 0 220 310" fill="none" xmlns="http://www.w3.org/2000/svg">
                  <path d="M16 52 L34 36 H74 M204 52 L186 36 H146" stroke="#3B82F6" stroke-width="1.6" stroke-opacity="0.8" />
                  <path d="M86 42 L92 34 L98 42 L104 34 L110 42 L116 34 L122 42 L128 34 L134 42" stroke="#EF4444" stroke-width="1.4" />
                  <text x="16" y="198" fill="#60A5FA" font-size="6.5" font-family="Orbitron, monospace" font-weight="800" letter-spacing="1">CYBER // SHARK</text>
                </svg>

              {:else if ornamentType === 'rain_umbrella'}
                <!-- CARD 14: SILVER RAIN — Umbrella Apex Canopy & Concentric Rain Ripper -->
                <svg class="ornament-svg" viewBox="0 0 220 310" fill="none" xmlns="http://www.w3.org/2000/svg">
                  <path d="M48 40 Q110 18 172 40" stroke="#93C5FD" stroke-width="1.8" stroke-opacity="0.85" />
                  <circle cx="110" cy="116" r="62" stroke="#38BDF8" stroke-width="0.8" stroke-dasharray="2 4" stroke-opacity="0.45" />
                  <text x="16" y="198" fill="#BAE6FD" font-size="6.5" font-family="Orbitron, monospace" font-weight="800" letter-spacing="1">SILVER // RAIN</text>
                </svg>

              {:else if ornamentType === 'crimson_dragon'}
                <!-- CARD 15: CRIMSON DEMON — Demon Horn Arcs & Dragon Bone Filigree -->
                <svg class="ornament-svg" viewBox="0 0 220 310" fill="none" xmlns="http://www.w3.org/2000/svg">
                  <path d="M20 72 L42 36 H86 M200 72 L178 36 H134" stroke="#EF4444" stroke-width="1.8" stroke-opacity="0.85" />
                  <path d="M78 30 Q62 16 56 36 M142 30 Q158 16 164 36" stroke="#F87171" stroke-width="1.4" />
                  <text x="16" y="198" fill="#FCA5A5" font-size="6.5" font-family="Orbitron, monospace" font-weight="800" letter-spacing="1">CRIMSON // DEMON</text>
                </svg>

              {:else if ornamentType === 'tuxedo_devil'}
                <!-- CARD 16: TUXEDO DEVIL — Glowing Horn Arcs, Crosshair Reticle & Cyber Japanese Telemetry -->
                <svg class="ornament-svg" viewBox="0 0 220 310" fill="none" xmlns="http://www.w3.org/2000/svg">
                  <!-- Glowing Red Devil Horn Arcs -->
                  <path d="M72 26 Q60 12 52 30 M148 26 Q160 12 168 30" stroke="#EF4444" stroke-width="1.8" stroke-opacity="0.9" />
                  <!-- Emerald Tactical Suit Framing & Reticle -->
                  <path d="M18 64 L40 32 H80 M202 64 L180 32 H140" stroke="#4ADE80" stroke-width="1.6" stroke-opacity="0.85" />
                  <circle cx="110" cy="118" r="54" stroke="#4ADE80" stroke-width="0.8" stroke-dasharray="3 5" stroke-opacity="0.4" />
                  <text x="16" y="196" fill="#86EFAC" font-size="6.5" font-family="Orbitron, monospace" font-weight="800" letter-spacing="1">HITMAN // SUNRISE</text>
                </svg>

              {:else}
                <!-- DEFAULT TACTICAL HUD ORNAMENT OVERLAY FOR OTHER CARDS -->
                <svg class="ornament-svg" viewBox="0 0 220 310" fill="none" xmlns="http://www.w3.org/2000/svg">
                  <path
                    d="M14 54 V34 H36 M206 54 V34 H184 M14 196 V216 H36 M206 196 V216 H184"
                    stroke={rarityMeta.primary}
                    stroke-width="1.4"
                    stroke-opacity="0.65"
                  />
                  <circle cx="110" cy="124" r="68" stroke={rarityMeta.primary} stroke-width="0.8" stroke-dasharray="4 6" stroke-opacity="0.35" />
                </svg>
              {/if}
            </div>
          {/if}

          <!-- LAYER 3: Holographic Foil Shader & Specular Glare -->
          <div class="tcg-card__shine"></div>
          <div class="tcg-card__glare"></div>

          <!-- LAYER 4: Canvas 2D Blazing Embers (Mythic Purple & Epic Crimson Red on md/lg) -->
          {#if enableCanvasEmbers}
            <canvas bind:this={emberCanvas} class="ember-canvas-overlay" aria-hidden="true"></canvas>
          {/if}

          <!-- CSS Rising Neon Sparks (Always active on Mythic, Gold & Epic when unlocked) -->
          {#if (rarityKey === 'mythic' || rarityKey === 'epic' || rarityKey === 'gold') && !isGrayscale}
            <div class="css-neon-sparks" aria-hidden="true">
              <span class="spark s1"></span>
              <span class="spark s2"></span>
              <span class="spark s3"></span>
              <span class="spark s4"></span>
              <span class="spark s5"></span>
              <span class="spark s6"></span>
            </div>
          {/if}

          <!-- LAYER 5: PUBG Esports HUD Frame, Corner Reticles & Armored Nameplate (translateZ(35px)) -->
          <div class="front-hud-overlay">
            <!-- Tactical Rating Stars Badge -->
            {#if showStars && stars && stars > 0 && !isGrayscale}
              <div class="hud-stars-plate" class:is-gold={rarityKey === 'gold'}>
                <span class="stars-gold-row">
                  {#each Array(Math.min(5, Math.max(1, stars))) as _}
                    <span class="star-gold-glyph">★</span>
                  {/each}
                </span>
                {#if stars > 5}
                  <span class="stars-multiplier-pill">+{stars - 5}</span>
                {/if}
              </div>
            {/if}

            {#if !card?.hasCustomImage}
              <!-- Top HUD Telemetry Bar for fallback cards -->
              <div class="hud-top-bar">
                <div class="hud-lvl-badge" title="Stage I • Level {level}">
                  <span class="lvl-prefix">STAGE</span>
                  <span class="lvl-num">I</span>
                </div>

                {#if size !== 'xs'}
                  <div class="hud-rarity-pill">
                    <span class="rarity-dot"></span>
                    <span class="rarity-text">{rarityMeta.label}</span>
                  </div>
                {/if}
              </div>

              <!-- Tactical Corner Reticles -->
              {#if size === 'md' || size === 'lg'}
                <div class="hud-reticle tl">+</div>
                <div class="hud-reticle tr">+</div>
              {/if}
            {/if}

            <!-- Grayscale / Kulrang Locked HUD Emblem (No numeric coin requirement!) -->
            {#if isGrayscale}
              <div class="hud-locked-overlay">
                <div class="hud-lock-medallion">
                  <svg class="lock-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2">
                    <rect x="4" y="11" width="16" height="10" rx="2" />
                    <path d="M8 11V7a4 4 0 0 1 8 0v4" />
                  </svg>
                  {#if size === 'md' || size === 'lg'}
                    <span class="lock-status-label">KULRANG REJIM</span>
                  {/if}
                </div>
              </div>
            {/if}

            {#if !card?.hasCustomImage}
              <!-- Bottom Armored Nameplate for fallback cards -->
              <div class="hud-bottom-plate">
                <div class="hud-plate-header">
                  <span class="hud-card-code">{card?.code || `FX-${String(card?.id || 1).padStart(2, '0')}`}</span>
                  {#if size === 'md' || size === 'lg'}
                    <span class="hud-tier-sub">{rarityMeta.sub}</span>
                  {/if}
                </div>

                {#if size !== 'xs'}
                  <div class="hud-card-name">{displayCardName}</div>
                {/if}

                {#if size === 'md' || size === 'lg'}
                  <div class="hud-card-title">{displayCardTitle}</div>
                {/if}

                <!-- Segmented Tactical Charge / Energy Bar -->
                {#if size !== 'xs'}
                  <div class="hud-energy-bar">
                    <div
                      class="hud-energy-fill"
                      style="width: {isGrayscale ? Math.max(12, Math.round(clampedProgress * 100)) : 100}%"
                    ></div>
                  </div>
                {/if}
              </div>
            {/if}
          </div>
        </div>
        {/if}
      </div>
    </div>
  </div>

  <!-- Optional 3D Inspection Flip Button (Front <-> Golden FX Back: Compact Emoji Button at Bottom-Right Corner) -->
  {#if showFlipButton}
    <button
      type="button"
      class="hud-flip-toggle-btn"
      on:click={toggleManualFlip}
      title={localFlipped ? "Orqa tomon (FX)" : "Old tomon"}
      aria-label="Kartani aylantirish (FX Orqa / Old)"
    >
      <span class="flip-emoji">🔄</span>
    </button>
  {/if}
</div>

<style>
  /* Register custom CSS angle property for hardware-accelerated spinning plasma borders */
  @property --card-neon-angle {
    syntax: '<angle>';
    inherits: false;
    initial-value: 0deg;
  }

  /* ==========================================================================
     1. ROOT SCENE & SIZE DIMENSIONS
     ========================================================================== */
  .pubg-card-scene {
    --pointer-x: 50%;
    --pointer-y: 50%;
    --pointer-from-center: 0;
    --rotate-x: 0deg;
    --rotate-y: 0deg;
    --background-x: 50%;
    --background-y: 50%;
    --card-opacity: 0;

    --sunpillar-1: hsl(2, 100%, 73%);
    --sunpillar-2: hsl(53, 100%, 69%);
    --sunpillar-3: hsl(93, 100%, 69%);
    --sunpillar-4: hsl(176, 100%, 76%);
    --sunpillar-5: hsl(228, 100%, 74%);
    --sunpillar-6: hsl(283, 100%, 73%);

    position: relative;
    display: inline-flex;
    flex-direction: column;
    align-items: center;
    perspective: 1050px;
    -webkit-perspective: 1050px;
    user-select: none;
    -webkit-user-select: none;
    touch-action: pan-y;
    cursor: pointer;
    outline: none;
  }

  .pubg-card-scene.is-interactive {
    touch-action: none;
  }

  /* Size Presets */
  .pubg-card-scene.size-xs {
    width: 48px;
    height: 68px;
    --cut: 5px;
    --char-z: 8px;
    --hud-z: 14px;
  }

  .pubg-card-scene.size-sm {
    width: 82px;
    height: 116px;
    --cut: 8px;
    --char-z: 12px;
    --hud-z: 20px;
  }

  .pubg-card-scene.size-md {
    width: 190px;
    height: 270px;
    --cut: 14px;
    --char-z: 22px;
    --hud-z: 36px;
  }

  .pubg-card-scene.size-lg {
    width: 260px;
    height: 370px;
    --cut: 18px;
    --char-z: 28px;
    --hud-z: 44px;
  }

  /* ==========================================================================
     2. THREE RARITY TIERS & BLAZING NEON TOKENS
     ========================================================================== */
  /* 1. STANDART — Och Yashil (Light Tactical Emerald Green) */
  .pubg-card-scene.rarity-standard {
    --tier-primary: #4ade80;
    --tier-secondary: #22c55e;
    --tier-bright: #bbf7d0;
    --tier-deep: #052e16;
    --tier-glow: rgba(74, 222, 128, 0.45);
    --tier-glow-intense: rgba(34, 197, 94, 0.72);
  }

  /* 2. MIFIK — Siyohrang + Yonuvchan Neon (Blazing Purple/Violet Plasma) */
  .pubg-card-scene.rarity-mythic {
    --tier-primary: #a855f7;
    --tier-secondary: #d946ef;
    --tier-bright: #f3e8ff;
    --tier-deep: #2e1065;
    --tier-glow: rgba(168, 85, 247, 0.72);
    --tier-glow-intense: rgba(217, 70, 239, 0.95);
  }

  /* 3. EPIK — To'q Anorrang Qizil + Yonuvchan Neon (Deep Pomegranate Crimson Red) */
  .pubg-card-scene.rarity-epic {
    --tier-primary: #e11d48;
    --tier-secondary: #be123c;
    --tier-bright: #ffe4e6;
    --tier-deep: #4c0519;
    --tier-glow: rgba(225, 29, 72, 0.78);
    --tier-glow-intense: rgba(255, 30, 86, 0.98);
  }

  /* 4. GOLD — Yonuvchan Quyosh Oltini (Blazing Solar Gold Sovereign) */
  .pubg-card-scene.rarity-gold {
    --tier-primary: #facc15;
    --tier-secondary: #eab308;
    --tier-bright: #fef08a;
    --tier-deep: #1c1404;
    --tier-glow: rgba(250, 204, 21, 0.85);
    --tier-glow-intense: rgba(234, 179, 8, 0.98);
  }

  /* ==========================================================================
     3. 3D TILT & DOUBLE-SIDED FLIPPER PIPELINE (iOS & Android Universal)
     ========================================================================== */
  .pubg-card-tilt {
    width: 100%;
    height: 100%;
    -webkit-transform-style: preserve-3d;
    transform-style: preserve-3d;
    transform: rotateY(var(--rotate-x, 0deg)) rotateX(var(--rotate-y, 0deg));
    transition: transform 0.36s cubic-bezier(0.22, 1, 0.36, 1);
    will-change: transform;
  }

  .pubg-card-scene.is-hovering .pubg-card-tilt {
    transition: none;
  }

  .pubg-card-flipper {
    position: relative;
    width: 100%;
    height: 100%;
    -webkit-transform-style: preserve-3d;
    transform-style: preserve-3d;
    transition: transform 0.52s cubic-bezier(0.5, 0.05, 0.3, 1);
    transform: rotateY(0deg);
    will-change: transform;
  }

  .pubg-card-scene.is-flipped .pubg-card-flipper {
    transform: rotateY(180deg);
  }

  .pubg-card-face {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    backface-visibility: hidden;
    -webkit-backface-visibility: hidden;
    -webkit-transform-style: preserve-3d;
    transform-style: preserve-3d;
    transition: opacity 0.01s linear 0.22s, visibility 0s linear 0.22s;
  }

  .pubg-card-back {
    -webkit-transform: rotateY(0deg) translateZ(1px);
    transform: rotateY(0deg) translateZ(1px);
    z-index: 2;
  }

  .pubg-card-front {
    -webkit-transform: rotateY(180deg) translateZ(1px);
    transform: rotateY(180deg) translateZ(1px);
    z-index: 1;
  }

  /* 
   * iOS WebKit / Safari Bulletproof Visibility Guard
   * Prevents backface bleed-through where unrevealed cards show mirrored/upside-down front graphics
   */
  .pubg-card-scene:not(.is-flipped) .pubg-card-front {
    visibility: hidden !important;
    opacity: 0 !important;
    pointer-events: none !important;
    z-index: 0 !important;
  }

  .pubg-card-scene:not(.is-flipped) .pubg-card-back {
    visibility: visible !important;
    opacity: 1 !important;
    z-index: 2 !important;
  }

  .pubg-card-scene.is-flipped .pubg-card-front {
    visibility: visible !important;
    opacity: 1 !important;
    z-index: 2 !important;
  }

  .pubg-card-scene.is-flipped .pubg-card-back {
    visibility: hidden !important;
    opacity: 0 !important;
    pointer-events: none !important;
    z-index: 0 !important;
  }

  /* ==========================================================================
     4. SIDE A: GOLDEN (TILLARANG) "FX" BACK DESIGN
     ========================================================================== */
  .gold-back-conic-border {
    position: absolute;
    inset: 0;
    clip-path: polygon(
      var(--cut) 0,
      calc(100% - var(--cut)) 0,
      100% var(--cut),
      100% calc(100% - var(--cut)),
      calc(100% - var(--cut)) 100%,
      var(--cut) 100%,
      0 calc(100% - var(--cut)),
      0 var(--cut)
    );
    background: conic-gradient(
      from var(--card-neon-angle),
      #78350f 0%,
      #f59e0b 18%,
      #fef08a 25%,
      #b45309 40%,
      #78350f 55%,
      #fde047 75%,
      #b45309 90%,
      #78350f 100%
    );
  }

  .gold-back-inner {
    position: absolute;
    inset: 2px;
    overflow: hidden;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: space-between;
    padding: 8% 6%;
    clip-path: polygon(
      var(--cut) 0,
      calc(100% - var(--cut)) 0,
      100% var(--cut),
      100% calc(100% - var(--cut)),
      calc(100% - var(--cut)) 100%,
      var(--cut) 100%,
      0 calc(100% - var(--cut)),
      0 var(--cut)
    );
    background:
      radial-gradient(circle at 50% 50%, rgba(245, 158, 11, 0.22) 0%, rgba(20, 14, 5, 0.94) 68%, #090602 100%),
      repeating-linear-gradient(
        135deg,
        rgba(253, 224, 71, 0.04) 0px,
        rgba(253, 224, 71, 0.04) 2px,
        transparent 2px,
        transparent 6px
      );
    box-shadow: inset 0 0 22px rgba(245, 158, 11, 0.35);
  }

  .gold-back-pattern {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    pointer-events: none;
  }

  .gold-back-telemetry-top,
  .gold-back-telemetry-bottom {
    position: relative;
    z-index: 2;
    display: flex;
    align-items: center;
    gap: 5px;
    font-family: 'Orbitron', 'Rajdhani', monospace, sans-serif;
    font-weight: 800;
    letter-spacing: 0.14em;
    color: #fde047;
    text-shadow: 0 0 8px rgba(245, 158, 11, 0.65);
  }

  .size-sm .gold-telemetry-text,
  .size-sm .gold-telemetry-code {
    font-size: 6px;
    letter-spacing: 0.08em;
  }

  .size-md .gold-telemetry-text,
  .size-md .gold-telemetry-code {
    font-size: 8px;
  }

  .size-lg .gold-telemetry-text,
  .size-lg .gold-telemetry-code {
    font-size: 10px;
  }

  .gold-dot {
    width: 4px;
    height: 4px;
    border-radius: 50%;
    background: #fde047;
    box-shadow: 0 0 6px #f59e0b;
  }

  .gold-fx-crest-wrap {
    position: relative;
    z-index: 3;
    margin: auto 0;
    display: flex;
    align-items: center;
    justify-content: center;
    transform: translateZ(16px);
  }

  .gold-fx-shield {
    position: relative;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    border-radius: 50%;
    background: radial-gradient(circle at 35% 30%, #451a03 0%, #1c0a00 72%, #090400 100%);
    border: 1.5px solid rgba(253, 224, 71, 0.78);
    box-shadow:
      0 0 20px rgba(245, 158, 11, 0.5),
      inset 0 0 14px rgba(253, 224, 71, 0.35);
  }

  .size-xs .gold-fx-shield {
    width: 28px;
    height: 28px;
  }
  .size-sm .gold-fx-shield {
    width: 44px;
    height: 44px;
  }
  .size-md .gold-fx-shield {
    width: 92px;
    height: 92px;
    border-width: 2px;
  }
  .size-lg .gold-fx-shield {
    width: 126px;
    height: 126px;
    border-width: 2.5px;
  }

  .gold-fx-ring {
    position: absolute;
    inset: 4px;
    border-radius: 50%;
    border: 1px dashed rgba(253, 224, 71, 0.5);
    animation: spinSlow 14s linear infinite;
  }

  .gold-fx-monogram {
    font-family: 'Orbitron', 'Rajdhani', sans-serif;
    font-weight: 900;
    font-style: italic;
    line-height: 1;
    letter-spacing: -0.03em;
    background: linear-gradient(180deg, #ffffff 0%, #fef08a 26%, #f59e0b 58%, #92400e 82%, #fde047 100%);
    -webkit-background-clip: text;
    background-clip: text;
    color: transparent;
    filter: drop-shadow(0 2px 1px rgba(0, 0, 0, 0.95)) drop-shadow(0 0 12px rgba(245, 158, 11, 0.75));
  }

  .size-xs .gold-fx-monogram {
    font-size: 13px;
  }
  .size-sm .gold-fx-monogram {
    font-size: 20px;
  }
  .size-md .gold-fx-monogram {
    font-size: 40px;
  }
  .size-lg .gold-fx-monogram {
    font-size: 54px;
  }

  .gold-fx-sub {
    margin-top: 2px;
    font-family: 'Rajdhani', monospace, sans-serif;
    font-weight: 800;
    font-size: 7px;
    letter-spacing: 0.22em;
    color: #fde047;
    opacity: 0.9;
  }

  .size-lg .gold-fx-sub {
    font-size: 9px;
    margin-top: 4px;
  }

  .gold-sheen-sweep {
    position: absolute;
    inset: -40%;
    pointer-events: none;
    background: linear-gradient(
      115deg,
      transparent 38%,
      rgba(253, 224, 71, 0.12) 45%,
      rgba(255, 251, 235, 0.55) 50%,
      rgba(245, 158, 11, 0.12) 55%,
      transparent 62%
    );
    transform: translateX(-120%) rotate(12deg);
    animation: goldSweep 4.2s cubic-bezier(0.4, 0, 0.2, 1) infinite;
    mix-blend-mode: screen;
  }

  /* ==========================================================================
     5. SIDE B: PUBG TACTICAL FRONT & BLAZING NEON SHADERS
     ========================================================================== */
  .neon-blazing-aura {
    position: absolute;
    inset: -3px;
    border-radius: 12px;
    pointer-events: none;
    opacity: 0.55;
    transition: opacity 0.35s ease, filter 0.35s ease;
  }

  /* Standart: Clean Tactical Emerald Glow */
  .rarity-standard .neon-blazing-aura {
    box-shadow:
      0 0 14px rgba(74, 222, 128, 0.38),
      0 0 28px rgba(34, 197, 94, 0.18);
  }

  /* Mifik: Siyohrang Yonuvchan Neon (Blazing Purple Plasma Aura) */
  .rarity-mythic .neon-blazing-aura {
    opacity: 0.95;
    background: radial-gradient(circle at 50% 50%, rgba(168, 85, 247, 0.45), rgba(217, 70, 239, 0.25) 60%, transparent 78%);
    box-shadow:
      0 0 16px #a855f7,
      0 0 34px rgba(217, 70, 239, 0.78),
      0 -8px 28px rgba(168, 85, 247, 0.65);
    animation: blazingNeonPulse 2.1s ease-in-out infinite alternate;
  }

  /* Epik: To'q Anorrang Qizil Yonuvchan Neon (Blazing Pomegranate Crimson Red) */
  .rarity-epic .neon-blazing-aura {
    opacity: 0.98;
    background: radial-gradient(circle at 50% 50%, rgba(225, 29, 72, 0.5), rgba(190, 18, 60, 0.3) 60%, transparent 78%);
    box-shadow:
      0 0 18px #e11d48,
      0 0 38px rgba(255, 30, 86, 0.85),
      0 -10px 32px rgba(190, 18, 60, 0.75);
    animation: blazingNeonPulse 1.75s ease-in-out infinite alternate;
  }

  /* Gold: Quyosh Oltini Yonuvchan Neon (Blazing Solar Gold Plasma Aura) */
  .rarity-gold .neon-blazing-aura {
    opacity: 0.98;
    background: radial-gradient(circle at 50% 50%, rgba(250, 204, 21, 0.52), rgba(234, 179, 8, 0.32) 60%, transparent 78%);
    box-shadow:
      0 0 18px #facc15,
      0 0 38px rgba(234, 179, 8, 0.88),
      0 -8px 30px rgba(250, 204, 21, 0.75);
    animation: blazingNeonPulse 1.9s ease-in-out infinite alternate;
  }

  /* Conic Spinning Neon Frame Border */
  .neon-conic-border {
    position: absolute;
    inset: 0;
    clip-path: polygon(
      var(--cut) 0,
      calc(100% - var(--cut)) 0,
      100% var(--cut),
      100% calc(100% - var(--cut)),
      calc(100% - var(--cut)) 100%,
      var(--cut) 100%,
      0 calc(100% - var(--cut)),
      0 var(--cut)
    );
  }

  .rarity-standard .neon-conic-border {
    background: linear-gradient(135deg, #86efac 0%, #22c55e 35%, #064e3b 65%, #4ade80 100%);
  }

  .rarity-mythic .neon-conic-border {
    background: conic-gradient(
      from var(--card-neon-angle),
      #3b0764 0%,
      #a855f7 20%,
      #f0abfc 32%,
      #d946ef 45%,
      #3b0764 58%,
      #c084fc 78%,
      #f5d0fe 88%,
      #3b0764 100%
    );
  }

  .rarity-epic .neon-conic-border {
    background: conic-gradient(
      from var(--card-neon-angle),
      #4c0519 0%,
      #be123c 18%,
      #ff1e56 32%,
      #fda4af 42%,
      #881337 55%,
      #e11d48 76%,
      #fecdd3 88%,
      #4c0519 100%
    );
  }

  .rarity-gold .neon-conic-border {
    background: conic-gradient(
      from var(--card-neon-angle),
      #2e2008 0%,
      #ca8a04 18%,
      #facc15 32%,
      #fef08a 42%,
      #854d0e 55%,
      #eab308 76%,
      #fffbeb 88%,
      #2e2008 100%
    );
  }

  /* Animated Blazing Neon Flame Tongues along Card Perimeter */
  .neon-flame-crown {
    position: absolute;
    inset: -6px;
    pointer-events: none;
    z-index: 0;
    filter: blur(4px);
    mix-blend-mode: screen;
  }

  .flame-tongue {
    position: absolute;
    border-radius: 50% 50% 35% 35%;
    opacity: 0.78;
    background: radial-gradient(circle, var(--tier-bright) 0%, var(--tier-primary) 55%, transparent 100%);
    animation: flameRise 1.4s ease-in-out infinite alternate;
  }

  .flame-tongue.t1 {
    top: -6px;
    left: 14%;
    width: 28%;
    height: 16px;
    animation-delay: 0s;
  }
  .flame-tongue.t2 {
    top: -8px;
    right: 14%;
    width: 32%;
    height: 18px;
    animation-delay: 0.35s;
  }
  .flame-tongue.t3 {
    bottom: 18%;
    left: -6px;
    width: 12px;
    height: 36%;
    animation-delay: 0.6s;
  }
  .flame-tongue.t4 {
    bottom: 18%;
    right: -6px;
    width: 12px;
    height: 36%;
    animation-delay: 0.9s;
  }

  /* Front HUD Inner Plate */
  .front-hud-inner {
    position: absolute;
    inset: 2px;
    overflow: hidden;
    transform-style: preserve-3d;
    clip-path: polygon(
      var(--cut) 0,
      calc(100% - var(--cut)) 0,
      100% var(--cut),
      100% calc(100% - var(--cut)),
      calc(100% - var(--cut)) 100%,
      var(--cut) 100%,
      0 calc(100% - var(--cut)),
      0 var(--cut)
    );
    background: #080c14;
    box-shadow: inset 0 0 18px var(--tier-glow);
  }

  .size-md .front-hud-inner,
  .size-lg .front-hud-inner {
    inset: 2.5px;
  }

  /* Layer 1: Rarity Arena Background */
  .front-arena-bg {
    position: absolute;
    inset: 0;
    pointer-events: none;
    background: radial-gradient(circle at 50% 38%, var(--tier-deep) 0%, #090d16 70%, #05070c 100%);
  }

  .arena-radial-core {
    position: absolute;
    inset: 0;
    background: radial-gradient(circle at 50% 42%, var(--tier-glow) 0%, transparent 65%);
    opacity: 0.75;
  }

  .arena-cyber-grid {
    position: absolute;
    inset: 0;
    background-image:
      linear-gradient(to right, rgba(255, 255, 255, 0.04) 1px, transparent 1px),
      linear-gradient(to bottom, rgba(255, 255, 255, 0.04) 1px, transparent 1px);
    background-size: 16px 16px;
    mask-image: radial-gradient(circle at 50% 45%, black 30%, transparent 85%);
  }

  .arena-diagonal-stripes {
    position: absolute;
    inset: 0;
    opacity: 0.16;
    background: repeating-linear-gradient(
      -45deg,
      var(--tier-primary) 0px,
      var(--tier-primary) 1px,
      transparent 1px,
      transparent 10px
    );
  }

  /* Layer 2: Character Artwork Layer (3D Parallax Pop-Out) */
  .front-character-layer {
    position: absolute;
    inset: 0;
    display: flex;
    align-items: center;
    justify-content: center;
    transform: translateZ(var(--char-z, 20px));
    pointer-events: none;
  }

  .front-character-layer.is-custom-art {
    transform: translateZ(0px);
  }

  .character-img {
    width: 100%;
    height: 100%;
    object-fit: cover;
    object-position: center center;
    opacity: 0;
    border-radius: inherit;
    transition: opacity 0.3s ease, transform 0.32s cubic-bezier(0.22, 1, 0.36, 1);
  }

  .character-img.is-loaded {
    opacity: 1;
  }

  .pubg-card-scene.is-hovering .character-img.is-loaded {
    transform: scale(1.015);
  }

  .pubg-card-scene.is-hovering .character-svg-fallback {
    transform: scale(1.055) translateY(-2px);
    filter: contrast(1.1) saturate(1.18);
  }

  .character-vignette-frame {
    position: absolute;
    inset: 0;
    pointer-events: none;
    background:
      radial-gradient(circle at 50% 38%, transparent 52%, rgba(5, 10, 18, 0.62) 100%),
      linear-gradient(180deg, rgba(6, 12, 20, 0.32) 0%, transparent 18%, transparent 62%, rgba(6, 9, 16, 0.92) 96%);
    box-shadow:
      inset 0 0 16px var(--tier-glow),
      inset 0 0 2px rgba(255, 255, 255, 0.28);
  }

  .character-svg-fallback {
    width: 100%;
    height: 100%;
    display: flex;
    align-items: center;
    justify-content: center;
    transition: transform 0.25s ease;
  }

  .pubg-hero-svg {
    width: 92%;
    height: 92%;
    filter: drop-shadow(0 6px 14px rgba(0, 0, 0, 0.85)) drop-shadow(0 0 10px var(--tier-glow));
  }

  /* Layer 2.5: 3D Floating Gaming Ornaments Layer (translateZ(calc(var(--char-z) + 7px))) */
  .front-ornament-layer {
    position: absolute;
    inset: 0;
    z-index: 2;
    pointer-events: none;
    transform: translateZ(calc(var(--char-z, 20px) + 7px));
    overflow: hidden;
  }

  .ornament-svg {
    width: 100%;
    height: 100%;
    filter: drop-shadow(0 2px 6px rgba(0, 0, 0, 0.85)) drop-shadow(0 0 8px var(--tier-glow));
  }

  .size-sm .ornament-svg text {
    display: none;
  }

  .ornament-scanline {
    position: absolute;
    top: 16%;
    left: 6%;
    right: 6%;
    height: 1.5px;
    background: linear-gradient(
      90deg,
      transparent 0%,
      var(--tier-primary) 25%,
      var(--sec-accent, #ffffff) 50%,
      var(--tier-primary) 75%,
      transparent 100%
    );
    box-shadow: 0 0 8px var(--tier-primary);
    opacity: 0.58;
    will-change: transform, opacity;
    animation: ornScanline 3.8s ease-in-out infinite;
  }

  .orn-float-slow {
    animation: ornFloatSlow 3.2s ease-in-out infinite alternate;
  }

  .orn-float-reverse {
    animation: ornFloatReverse 3.6s ease-in-out infinite alternate;
  }

  .orn-pulse {
    animation: ornPulse 2.4s ease-in-out infinite alternate;
  }

  .orn-spin {
    transform-origin: center;
    animation: spinSlow 9s linear infinite;
  }

  /* ==========================================================================
     6. LAYER 3: HOLOGRAPHIC FOIL SHADER & SPECULAR GLARE
     ========================================================================== */
  .tcg-card__shine {
    position: absolute;
    inset: 0;
    pointer-events: none;
    opacity: calc(0.22 + var(--card-opacity, 0) * 0.65);
    mix-blend-mode: color-dodge;
    transition: opacity 0.25s ease;
  }

  /* Standart: Emerald Reverse-Holo Scanline Sheen */
  .rarity-standard .tcg-card__shine {
    background-image:
      linear-gradient(
        125deg,
        transparent 30%,
        rgba(74, 222, 128, 0.38) 46%,
        rgba(220, 252, 231, 0.65) 50%,
        rgba(34, 197, 94, 0.38) 54%,
        transparent 70%
      ),
      repeating-linear-gradient(
        0deg,
        rgba(74, 222, 128, 0.08) 0px,
        rgba(74, 222, 128, 0.08) 1px,
        transparent 1px,
        transparent 4px
      );
    background-size: 240% 240%, 100% 100%;
    background-position: var(--background-x) var(--background-y), 0 0;
  }

  /* Mifik: Rainbow Cosmos Holographic Foil */
  .rarity-mythic .tcg-card__shine {
    background-image:
      repeating-linear-gradient(
        112deg,
        var(--sunpillar-1) 5%,
        var(--sunpillar-2) 10%,
        var(--sunpillar-3) 15%,
        var(--sunpillar-4) 20%,
        var(--sunpillar-5) 25%,
        var(--sunpillar-6) 30%,
        var(--sunpillar-1) 35%
      ),
      radial-gradient(
        farthest-corner circle at var(--pointer-x) var(--pointer-y),
        rgba(243, 232, 255, 0.85) 10%,
        rgba(168, 85, 247, 0.28) 45%,
        rgba(0, 0, 0, 0.85) 90%
      );
    background-size: 300% 300%, 160% 160%;
    background-position:
      calc(50% + (var(--background-x) - 50%) * 1.6) calc(50% + (var(--background-y) - 50%) * 1.6),
      var(--pointer-x) var(--pointer-y);
    background-blend-mode: overlay, normal;
  }

  /* Epik: Deep Pomegranate Crimson-Gold Radiant Foil */
  .rarity-epic .tcg-card__shine {
    background-image:
      repeating-linear-gradient(
        118deg,
        #be123c 6%,
        #ff1e56 14%,
        #fde047 22%,
        #fb7185 30%,
        #881337 38%,
        #be123c 46%
      ),
      repeating-linear-gradient(
        -45deg,
        rgba(0, 0, 0, 0.82) 0%,
        rgba(0, 0, 0, 0.82) 4%,
        rgba(255, 228, 230, 0.75) 5%,
        rgba(0, 0, 0, 0.82) 6%,
        rgba(0, 0, 0, 0.82) 10%
      );
    background-size: 280% 280%, 200% 200%;
    background-position: var(--background-x) var(--background-y), var(--pointer-x) var(--pointer-y);
    background-blend-mode: overlay, hard-light;
  }

  /* Gold: Radiant Solar Gold Bullion & Amber-Obsidian Foil */
  .rarity-gold .tcg-card__shine {
    background-image:
      repeating-linear-gradient(
        118deg,
        #ca8a04 6%,
        #facc15 14%,
        #fffbeb 22%,
        #fef08a 30%,
        #854d0e 38%,
        #ca8a04 46%
      ),
      radial-gradient(
        farthest-corner circle at var(--pointer-x) var(--pointer-y),
        rgba(255, 251, 235, 0.90) 10%,
        rgba(250, 204, 21, 0.35) 45%,
        rgba(8, 6, 2, 0.88) 90%
      );
    background-size: 300% 300%, 160% 160%;
    background-position:
      calc(50% + (var(--background-x) - 50%) * 1.6) calc(50% + (var(--background-y) - 50%) * 1.6),
      var(--pointer-x) var(--pointer-y);
    background-blend-mode: overlay, normal;
  }

  .tcg-card__glare {
    position: absolute;
    inset: 0;
    pointer-events: none;
    opacity: calc(var(--card-opacity, 0) * 0.72);
    mix-blend-mode: overlay;
    background-image: radial-gradient(
      farthest-corner circle at var(--pointer-x) var(--pointer-y),
      hsla(0, 0%, 100%, 0.85) 8%,
      hsla(0, 0%, 100%, 0.35) 28%,
      hsla(0, 0%, 0%, 0.65) 88%
    );
  }

  .ember-canvas-overlay {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    pointer-events: none;
    z-index: 3;
  }

  /* CSS Rising Neon Sparks */
  .css-neon-sparks {
    position: absolute;
    inset: 0;
    pointer-events: none;
    z-index: 3;
    overflow: hidden;
  }

  .spark {
    position: absolute;
    bottom: 12%;
    width: 3px;
    height: 8px;
    border-radius: 999px;
    background: linear-gradient(to top, transparent, var(--tier-primary), #ffffff);
    box-shadow: 0 0 8px var(--tier-primary);
    opacity: 0;
    animation: sparkFloat 2.2s ease-in infinite;
  }

  .spark.s1 { left: 14%; animation-delay: 0.1s; }
  .spark.s2 { left: 28%; animation-delay: 0.65s; }
  .spark.s3 { left: 48%; animation-delay: 1.2s; }
  .spark.s4 { left: 66%; animation-delay: 0.4s; }
  .spark.s5 { left: 82%; animation-delay: 0.95s; }
  .spark.s6 { left: 36%; animation-delay: 1.6s; }

  /* ==========================================================================
     7. LAYER 5: PUBG ESPORTS HUD OVERLAY & ARMORED NAMEPLATE
     ========================================================================== */
  .front-hud-overlay {
    position: absolute;
    inset: 0;
    z-index: 4;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    pointer-events: none;
    transform: translateZ(var(--hud-z, 35px));
  }

  .hud-top-bar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 6% 6% 0;
  }

  .hud-lvl-badge {
    display: inline-flex;
    align-items: center;
    gap: 2px;
    background: rgba(7, 10, 18, 0.88);
    border: 1px solid var(--tier-primary);
    box-shadow: 0 0 8px var(--tier-glow);
    clip-path: polygon(4px 0, 100% 0, calc(100% - 4px) 100%, 0 100%);
    font-family: 'Orbitron', 'Rajdhani', monospace, sans-serif;
    font-weight: 900;
    color: #ffffff;
  }

  .size-xs .hud-lvl-badge {
    padding: 1px 4px;
    font-size: 7px;
  }
  .size-sm .hud-lvl-badge {
    padding: 1.5px 5px;
    font-size: 8px;
  }
  .size-md .hud-lvl-badge {
    padding: 2.5px 8px;
    font-size: 10px;
  }
  .size-lg .hud-lvl-badge {
    padding: 4px 10px;
    font-size: 12px;
  }

  .lvl-prefix {
    color: var(--tier-primary);
    font-size: 0.82em;
  }

  .hud-rarity-pill {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    background: rgba(7, 10, 18, 0.9);
    border: 1px solid var(--tier-primary);
    box-shadow: 0 0 10px var(--tier-glow);
    clip-path: polygon(5px 0, 100% 0, calc(100% - 5px) 100%, 0 100%);
    font-family: 'Orbitron', 'Rajdhani', sans-serif;
    font-weight: 800;
    letter-spacing: 0.08em;
    color: var(--tier-bright);
  }

  .size-sm .hud-rarity-pill {
    padding: 1px 5px;
    font-size: 6.5px;
    gap: 2.5px;
  }
  .size-md .hud-rarity-pill {
    padding: 2.5px 8px;
    font-size: 9px;
  }
  .size-lg .hud-rarity-pill {
    padding: 4px 11px;
    font-size: 11px;
  }

  .rarity-dot {
    width: 5px;
    height: 5px;
    border-radius: 50%;
    background: var(--tier-primary);
    box-shadow: 0 0 6px var(--tier-bright);
  }

  .size-sm .rarity-dot {
    width: 3.5px;
    height: 3.5px;
  }

  .hud-reticle {
    position: absolute;
    top: 22%;
    font-family: monospace;
    font-size: 10px;
    font-weight: 700;
    color: var(--tier-primary);
    opacity: 0.55;
  }
  .hud-reticle.tl { left: 7%; }
  .hud-reticle.tr { right: 7%; }

  /* Tactical Rating Stars Badge */
  .hud-stars-plate {
    position: absolute;
    top: 6px;
    right: 6px;
    z-index: 45;
    display: inline-flex;
    align-items: center;
    gap: 2px;
    padding: 2.5px 6px;
    background: rgba(7, 11, 20, 0.88);
    border: 1px solid rgba(250, 204, 21, 0.65);
    border-radius: 4px;
    box-shadow: 0 0 10px rgba(250, 204, 21, 0.4), inset 0 0 4px rgba(250, 204, 21, 0.25);
    pointer-events: none;
    transform: translateZ(30px);
    backdrop-filter: blur(4px);
  }

  .hud-stars-plate.is-gold {
    border-color: #fde047;
    background: rgba(28, 20, 4, 0.92);
    box-shadow: 0 0 14px rgba(253, 224, 71, 0.8), inset 0 0 6px rgba(253, 224, 71, 0.45);
  }

  .stars-gold-row {
    display: inline-flex;
    align-items: center;
    gap: 1.5px;
  }

  .star-gold-glyph {
    color: #facc15;
    font-size: 11px;
    line-height: 1;
    filter: drop-shadow(0 0 4px #eab308);
  }

  .stars-multiplier-pill {
    font-family: monospace;
    font-size: 8.5px;
    font-weight: 900;
    color: #fef08a;
    background: rgba(234, 179, 8, 0.4);
    padding: 0 3px;
    border-radius: 2px;
    margin-left: 1px;
  }

  .size-sm .hud-stars-plate {
    top: 4px;
    right: 4px;
    padding: 1.5px 4px;
    gap: 1px;
  }
  .size-sm .star-gold-glyph {
    font-size: 9px;
  }

  .size-xs .hud-stars-plate {
    top: 2px;
    right: 2px;
    padding: 1px 3px;
    gap: 0.5px;
  }
  .size-xs .star-gold-glyph {
    font-size: 7.5px;
  }
  .size-xs .stars-multiplier-pill {
    font-size: 6.5px;
    padding: 0 1.5px;
  }


  /* Bottom Armored Nameplate */
  .hud-bottom-plate {
    position: relative;
    margin-top: auto;
    background: linear-gradient(
      180deg,
      rgba(7, 10, 18, 0) 0%,
      rgba(7, 10, 18, 0.86) 24%,
      rgba(6, 9, 16, 0.98) 100%
    );
    border-top: 1px solid rgba(255, 255, 255, 0.14);
    padding: 8% 7% 6%;
    display: flex;
    flex-direction: column;
    gap: 2px;
  }

  .size-xs .hud-bottom-plate {
    padding: 4px 3px 3px;
  }

  .hud-plate-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
  }

  .hud-card-code {
    font-family: 'Orbitron', monospace, sans-serif;
    font-weight: 900;
    color: var(--tier-primary);
    letter-spacing: 0.08em;
    text-shadow: 0 0 8px var(--tier-glow);
  }

  .size-xs .hud-card-code { font-size: 7px; }
  .size-sm .hud-card-code { font-size: 7.5px; }
  .size-md .hud-card-code { font-size: 10px; }
  .size-lg .hud-card-code { font-size: 12px; }

  .hud-tier-sub {
    font-family: 'Rajdhani', monospace, sans-serif;
    font-weight: 700;
    font-size: 8px;
    letter-spacing: 0.12em;
    color: rgba(248, 250, 252, 0.65);
  }

  .size-lg .hud-tier-sub {
    font-size: 10px;
  }

  .hud-card-name {
    font-family: 'Rajdhani', 'Orbitron', sans-serif;
    font-weight: 900;
    text-transform: uppercase;
    color: #ffffff;
    line-height: 1.05;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    text-shadow: 0 2px 6px rgba(0, 0, 0, 0.95);
  }

  .size-sm .hud-card-name {
    font-size: 9px;
    letter-spacing: 0.03em;
  }
  .size-md .hud-card-name {
    font-size: 15px;
    letter-spacing: 0.05em;
  }
  .size-lg .hud-card-name {
    font-size: 20px;
    letter-spacing: 0.06em;
  }

  .hud-card-title {
    font-family: 'Rajdhani', sans-serif;
    font-weight: 700;
    font-size: 9.5px;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: var(--tier-bright);
    opacity: 0.85;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .size-lg .hud-card-title {
    font-size: 11.5px;
  }

  .hud-energy-bar {
    margin-top: 3px;
    width: 100%;
    height: 3px;
    background: rgba(255, 255, 255, 0.12);
    overflow: hidden;
    border-radius: 2px;
  }

  .size-lg .hud-energy-bar {
    height: 4px;
    margin-top: 5px;
  }

  .hud-energy-fill {
    height: 100%;
    background: linear-gradient(90deg, var(--tier-secondary), var(--tier-primary), var(--tier-bright));
    box-shadow: 0 0 8px var(--tier-primary);
    transition: width 0.3s ease;
  }

  /* ==========================================================================
     8. GRAYSCALE / KULRANG LOCKED MODE (`isGrayscale === true`)
     ========================================================================== */
  .pubg-card-scene.is-grayscale .pubg-card-front {
    filter: grayscale(100%) contrast(1.15) brightness(0.78);
  }

  .pubg-card-scene.is-grayscale .neon-blazing-aura {
    opacity: 0.25 !important;
    box-shadow: 0 0 12px rgba(148, 163, 184, 0.35) !important;
    animation: none !important;
  }

  .pubg-card-scene.is-grayscale .neon-conic-border {
    background: linear-gradient(135deg, #64748b 0%, #334155 50%, #94a3b8 100%) !important;
    animation: none !important;
  }

  .hud-locked-overlay {
    position: absolute;
    inset: 0;
    display: flex;
    align-items: center;
    justify-content: center;
    background: radial-gradient(circle, rgba(9, 13, 22, 0.58) 0%, rgba(9, 13, 22, 0.22) 70%);
  }

  .hud-lock-medallion {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 4px;
    padding: 8px 12px;
    border-radius: 10px;
    background: rgba(15, 23, 42, 0.88);
    border: 1px solid rgba(203, 213, 225, 0.45);
    box-shadow: 0 4px 16px rgba(0, 0, 0, 0.85);
    color: #e2e8f0;
  }

  .size-xs .hud-lock-medallion {
    padding: 3px;
    border-radius: 6px;
  }
  .size-sm .hud-lock-medallion {
    padding: 5px;
    border-radius: 7px;
  }

  .lock-icon {
    width: 20px;
    height: 20px;
  }
  .size-xs .lock-icon {
    width: 11px;
    height: 11px;
  }
  .size-sm .lock-icon {
    width: 14px;
    height: 14px;
  }
  .size-lg .lock-icon {
    width: 26px;
    height: 26px;
  }

  .lock-status-label {
    font-family: 'Orbitron', monospace, sans-serif;
    font-size: 8px;
    font-weight: 800;
    letter-spacing: 0.14em;
    color: #cbd5e1;
  }

  /* ==========================================================================
     8B. ZERO-JANK 60 FPS MOBILE ENGINE FOR GRID CARDS (size-xs, size-sm)
     Prevents GPU overload and stutter by eliminating infinite conic/blur animations
     across multi-card grids (25-card matrices) on iOS Safari & Android Chrome.
     ========================================================================== */
  .pubg-card-scene.size-xs,
  .pubg-card-scene.size-sm {
    will-change: transform;
  }

  .pubg-card-scene.size-xs .pubg-card-flipper,
  .pubg-card-scene.size-sm .pubg-card-flipper {
    will-change: transform;
    transition: transform 0.42s cubic-bezier(0.5, 0.05, 0.3, 1);
  }

  /* Static hardware-accelerated metallic border for small cards */
  .pubg-card-scene.size-xs .gold-back-conic-border,
  .pubg-card-scene.size-sm .gold-back-conic-border {
    background: linear-gradient(135deg, #78350f 0%, #f59e0b 28%, #fef08a 50%, #b45309 72%, #78350f 100%) !important;
    animation: none !important;
    filter: none !important;
  }

  .pubg-card-scene.size-xs .neon-conic-border,
  .pubg-card-scene.size-sm .neon-conic-border {
    animation: none !important;
    filter: none !important;
  }

  .pubg-card-scene.size-xs .neon-blazing-aura,
  .pubg-card-scene.size-sm .neon-blazing-aura {
    animation: none !important;
    opacity: 0.25 !important;
    filter: none !important;
  }

  .pubg-card-scene.size-xs .neon-flame-crown,
  .pubg-card-scene.size-sm .neon-flame-crown {
    display: none !important;
  }

  .pubg-card-scene.size-xs .gold-fx-ring,
  .pubg-card-scene.size-sm .gold-fx-ring {
    animation: none !important;
  }

  .pubg-card-scene.size-xs .gold-sheen-sweep,
  .pubg-card-scene.size-sm .gold-sheen-sweep {
    display: none !important;
  }

  .pubg-card-scene.size-xs .front-ornament-layer,
  .pubg-card-scene.size-sm .front-ornament-layer,
  .pubg-card-scene.size-xs .css-neon-sparks,
  .pubg-card-scene.size-sm .css-neon-sparks,
  .pubg-card-scene.size-xs .ornament-scanline,
  .pubg-card-scene.size-sm .ornament-scanline {
    animation: none !important;
  }

  .pubg-card-scene.size-xs .gold-fx-shield,
  .pubg-card-scene.size-sm .gold-fx-shield {
    box-shadow: 0 0 6px rgba(245, 158, 11, 0.4) !important;
  }

  /* ==========================================================================
     9. OPTIONAL FLIP BUTTON & KEYFRAME ANIMATIONS (Compact Emoji Beside Card, No Yellow Ring)
     ========================================================================== */
  .hud-flip-toggle-btn {
    position: absolute;
    bottom: 8px;
    right: -38px;
    z-index: 35;
    width: 32px;
    height: 32px;
    border-radius: 50%;
    background: rgba(15, 23, 42, 0.88);
    border: 1px solid rgba(148, 163, 184, 0.25);
    backdrop-filter: blur(8px);
    display: inline-flex;
    align-items: center;
    justify-content: center;
    cursor: pointer;
    box-shadow: 0 4px 12px rgba(0, 0, 0, 0.5);
    transition: transform 0.25s cubic-bezier(0.34, 1.56, 0.64, 1), background-color 0.2s ease, border-color 0.2s ease;
  }

  .size-lg .hud-flip-toggle-btn {
    bottom: 12px;
    right: -42px;
    width: 36px;
    height: 36px;
  }

  .hud-flip-toggle-btn .flip-emoji {
    font-size: 15px;
    line-height: 1;
    display: inline-block;
    transition: transform 0.4s ease;
  }

  .size-lg .hud-flip-toggle-btn .flip-emoji {
    font-size: 17px;
  }

  .hud-flip-toggle-btn:hover {
    transform: scale(1.12);
    background: rgba(30, 41, 59, 0.95);
    border-color: rgba(203, 213, 225, 0.45);
    box-shadow: 0 4px 16px rgba(0, 0, 0, 0.6);
  }

  .hud-flip-toggle-btn:hover .flip-emoji {
    transform: rotate(180deg);
  }

  .hud-flip-toggle-btn:active {
    transform: scale(0.92);
  }

  @keyframes neonSpin {
    to {
      --card-neon-angle: 360deg;
    }
  }

  @keyframes spinSlow {
    to {
      transform: rotate(360deg);
    }
  }

  @keyframes goldSweep {
    0%, 25% {
      transform: translateX(-120%) rotate(12deg);
    }
    65%, 100% {
      transform: translateX(120%) rotate(12deg);
    }
  }

  @keyframes blazingNeonPulse {
    0% {
      transform: scale(0.99);
      opacity: 0.72;
    }
    100% {
      transform: scale(1.03);
      opacity: 1;
    }
  }

  @keyframes flameRise {
    0% {
      transform: translateY(2px) scaleY(0.85);
      opacity: 0.55;
    }
    100% {
      transform: translateY(-5px) scaleY(1.25);
      opacity: 0.95;
    }
  }

  @keyframes sparkFloat {
    0% {
      transform: translateY(0) scale(0.7);
      opacity: 0;
    }
    25% {
      opacity: 0.95;
    }
    100% {
      transform: translateY(-110px) scale(0.2);
      opacity: 0;
    }
  }

  @keyframes ornFloatSlow {
    0% {
      transform: translateY(0px) rotate(0deg);
    }
    100% {
      transform: translateY(-5px) rotate(1.5deg);
    }
  }

  @keyframes ornFloatReverse {
    0% {
      transform: translateY(0px) rotate(0deg);
    }
    100% {
      transform: translateY(5px) rotate(-1.5deg);
    }
  }

  @keyframes ornPulse {
    0% {
      opacity: 0.72;
    }
    100% {
      opacity: 1;
    }
  }

  @keyframes ornScanline {
    0% {
      transform: translateY(0);
      opacity: 0;
    }
    15% {
      opacity: 0.65;
    }
    85% {
      opacity: 0.65;
    }
    100% {
      transform: translateY(140px);
      opacity: 0;
    }
  }
</style>
