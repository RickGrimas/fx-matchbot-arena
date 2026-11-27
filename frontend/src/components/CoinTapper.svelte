<script>
  import { onMount, onDestroy, createEventDispatcher } from 'svelte';
  import { 
    coinsBalance, 
    currentEnergy, 
    maxEnergyStore, 
    dailyTapsCount, 
    dailyCapStore, 
    refillsLeft, 
    tapCoin, 
    refillEnergy,
    flushPendingTaps,
    flushCoinStorage,
    initCoinStore
  } from '../stores/coinStore';
  import {
    activeCardData,
    activeCardProgressRatio,
    activeCardProgressPercent,
    currentCardLevel,
    justUnlockedCard,
    clearJustUnlockedCard,
    initCardStore,
    RARITY_CONFIG,
    getCardLocalizedName,
    getCardLocalizedSubtitle,
    unlockedCardIds,
    TOTAL_CARDS,
    flushCardStateToServer,
    flushCardStorage,
    cardTapCountdown,
    cardPicksAvailable,
    countdownProgressPercent,
    goldCardWon
  } from '../stores/cardStore.js';
  import { activeSpinSubView } from '../stores/spinStore';
  import { t, currentLang } from '../stores/i18nStore';
  import { playSfx, triggerHaptic as centralTriggerHaptic } from '../stores/audioStore';
  import ThreeCoin from './ThreeCoin.svelte';
  import PubgCard3D from './PubgCard3D.svelte';
  import MysteryCardGridModal from './MysteryCardGridModal.svelte';

  const dispatch = createEventDispatcher();

  let isMysteryModalOpen = false;
  function openMysteryModal() {
    playSfx('modal_open');
    isMysteryModalOpen = true;
  }
  function closeMysteryModal() {
    playSfx('modal_close');
    isMysteryModalOpen = false;
  }

  let threeCoinRef = null;
  let canvasElement;
  let basketElement;
  let cardTargetElement;
  let ctx;
  let animFrameId = null;
  let isCanvasAnimating = false;

  // 3D Coin transformation state
  let isPressed = false;

  // Multi-touch / Anti-cheat warning
  let multiTouchWarning = '';
  let warningTimeout = null;

  // Basket pulse animation trigger
  let isBasketPulsing = false;
  let basketPulseTimeout = null;

  // Special Card Progress Line pulse animation trigger
  let isCardLinePulsing = false;
  let cardLinePulseTimeout = null;

  // Floating "+1" numbers pool (capped to max 4 items to prevent memory / GC spikes)
  const MAX_FLOATING_TEXTS = 4;
  let floatingTexts = [];
  let nextFloatingId = 1;
  const floatingTimeouts = new Map();

  // Zero-GC Pre-rendered Offscreen Sprite for 60 FPS mobile flying coins
  let coinSpriteCanvas = null;

  function initCoinSprite() {
    if (typeof document === 'undefined') return;
    try {
      coinSpriteCanvas = document.createElement('canvas');
      const size = 44;
      coinSpriteCanvas.width = size;
      coinSpriteCanvas.height = size;
      const sCtx = coinSpriteCanvas.getContext('2d');
      if (!sCtx) return;

      const center = size / 2;
      const r = 18;

      const grad = sCtx.createRadialGradient(center - r * 0.3, center - r * 0.3, r * 0.1, center, center, r);
      grad.addColorStop(0, '#fef08a');
      grad.addColorStop(0.4, '#eab308');
      grad.addColorStop(1, '#a16207');

      sCtx.beginPath();
      sCtx.arc(center, center, r, 0, Math.PI * 2);
      sCtx.fillStyle = grad;
      sCtx.fill();

      sCtx.lineWidth = 1.5;
      sCtx.strokeStyle = '#fef9c3';
      sCtx.stroke();

      sCtx.fillStyle = '#713f12';
      sCtx.font = 'bold 9px monospace';
      sCtx.textAlign = 'center';
      sCtx.textBaseline = 'middle';
      sCtx.fillText('FX', center, center);
    } catch (_) {}
  }

  // Active card rarity theme helper
  $: activeRarityConf = $activeCardData
    ? (RARITY_CONFIG[$activeCardData.rarity] || RARITY_CONFIG.standard)
    : RARITY_CONFIG.standard;

  $: unlockedModalRarityConf = $justUnlockedCard
    ? (RARITY_CONFIG[$justUnlockedCard.rarity] || RARITY_CONFIG.standard)
    : RARITY_CONFIG.standard;

  // Trigger celebratory haptic when a card finishes unlocking
  let lastCelebratedCardId = null;
  $: if ($justUnlockedCard && $justUnlockedCard.id !== lastCelebratedCardId) {
    lastCelebratedCardId = $justUnlockedCard.id;
    centralTriggerHaptic('success');
  } else if (!$justUnlockedCard) {
    lastCelebratedCardId = null;
  }

  // Canvas particle pool (max 25 active flying coins)
  const MAX_PARTICLES = 25;
  const particlePool = [];

  for (let i = 0; i < MAX_PARTICLES; i++) {
    particlePool.push({
      active: false,
      startX: 0,
      startY: 0,
      cpX: 0,
      cpY: 0,
      targetX: 0,
      targetY: 0,
      t: 0,
      speed: 0.035,
      rotation: 0,
      scale: 1,
      size: 16
    });
  }

  // Secondary Canvas particle pool for Rarity Energy Sparks flying into the Card Progress Line
  const MAX_CARD_SPARKS = 20;
  const cardSparkPool = [];

  for (let i = 0; i < MAX_CARD_SPARKS; i++) {
    cardSparkPool.push({
      active: false,
      startX: 0,
      startY: 0,
      cpX: 0,
      cpY: 0,
      targetX: 0,
      targetY: 0,
      t: 0,
      speed: 0.048,
      color: '#4ADE80',
      secondaryColor: '#22C55E',
      size: 6
    });
  }

  function triggerHaptic(type = 'light') {
    centralTriggerHaptic(type === 'impact' ? 'medium' : type);
  }

  function triggerBasketPulse() {
    isBasketPulsing = true;
    if (basketPulseTimeout) clearTimeout(basketPulseTimeout);
    basketPulseTimeout = setTimeout(() => {
      isBasketPulsing = false;
    }, 120);
  }

  function triggerCardLinePulse() {
    isCardLinePulsing = true;
    if (cardLinePulseTimeout) clearTimeout(cardLinePulseTimeout);
    cardLinePulseTimeout = setTimeout(() => {
      isCardLinePulsing = false;
    }, 150);
  }

  function wakeCanvasLoop() {
    if (isCanvasAnimating || !ctx || !canvasElement) return;
    isCanvasAnimating = true;
    animFrameId = requestAnimationFrame(animateCanvas);
  }

  function spawnFloatingText(startX, startY) {
    const floatId = nextFloatingId++;
    if (nextFloatingId > 1000000) nextFloatingId = 1;

    const timeoutId = setTimeout(() => {
      floatingTimeouts.delete(floatId);
      floatingTexts = floatingTexts.filter(f => f.id !== floatId);
    }, 650);

    floatingTimeouts.set(floatId, timeoutId);

    const newFloat = {
      id: floatId,
      x: startX + (Math.random() - 0.5) * 30,
      y: startY - 20,
      text: '+1'
    };

    if (floatingTexts.length >= MAX_FLOATING_TEXTS) {
      const evicted = floatingTexts[0];
      if (evicted) {
        const oldTimer = floatingTimeouts.get(evicted.id);
        if (oldTimer) {
          clearTimeout(oldTimer);
          floatingTimeouts.delete(evicted.id);
        }
      }
      floatingTexts = [...floatingTexts.slice(1), newFloat];
    } else {
      floatingTexts = [...floatingTexts, newFloat];
    }
  }

  function spawnFlyingCoin(startX, startY) {
    if (!basketElement || !canvasElement) return;

    const basketRect = basketElement.getBoundingClientRect();
    const targetX = basketRect.left + basketRect.width / 2;
    const targetY = basketRect.top + basketRect.height / 2;

    // Find inactive particle
    const p = particlePool.find(item => !item.active);
    if (!p) return;

    p.active = true;
    p.startX = startX;
    p.startY = startY;
    p.targetX = targetX;
    p.targetY = targetY;
    p.t = 0;
    p.speed = 0.038 + Math.random() * 0.015;
    p.rotation = Math.random() * Math.PI * 2;
    p.scale = 0.9 + Math.random() * 0.3;

    // Quadratic Bezier control point with slight arc to the side
    const midX = (startX + targetX) / 2;
    const midY = (startY + targetY) / 2;
    const arcSpread = (Math.random() - 0.5) * 120;
    p.cpX = midX + arcSpread;
    p.cpY = Math.min(startY, targetY) - (60 + Math.random() * 60);

    // Bounded floating "+1" element
    spawnFloatingText(startX, startY);

    // Wake up canvas animation loop if sleeping
    wakeCanvasLoop();
  }

  function spawnCardEnergySpark(startX, startY) {
    if (!cardTargetElement || !canvasElement || !$activeCardData) return;

    const cardRect = cardTargetElement.getBoundingClientRect();
    const targetX = cardRect.left + cardRect.width / 2;
    const targetY = cardRect.top + cardRect.height / 2;

    const s = cardSparkPool.find(item => !item.active);
    if (!s) return;

    s.active = true;
    s.startX = startX;
    s.startY = startY;
    s.targetX = targetX;
    s.targetY = targetY;
    s.t = 0;
    s.speed = 0.046 + Math.random() * 0.018;
    s.color = activeRarityConf.accentHex || '#4ADE80';
    s.secondaryColor = activeRarityConf.secondaryHex || '#22C55E';
    s.size = 5 + Math.random() * 2.5;

    const midX = (startX + targetX) / 2;
    const midY = (startY + targetY) / 2;
    const arcOffset = (Math.random() - 0.3) * 90;
    s.cpX = midX + arcOffset;
    s.cpY = midY - (35 + Math.random() * 45);

    // Wake up canvas animation loop if sleeping
    wakeCanvasLoop();
  }

  function animateCanvas() {
    if (!ctx || !canvasElement) {
      isCanvasAnimating = false;
      animFrameId = null;
      return;
    }

    ctx.clearRect(0, 0, canvasElement.width, canvasElement.height);

    let hasActiveParticles = false;

    // 1. Render Flying Gold Coins into Top Basket HUD
    for (let i = 0; i < particlePool.length; i++) {
      const p = particlePool[i];
      if (!p.active) continue;

      p.t += p.speed;
      p.rotation += 0.15;

      if (p.t >= 1) {
        p.active = false;
        triggerBasketPulse();
        continue;
      }

      hasActiveParticles = true;

      // Quadratic Bezier Formula: B(t) = (1-t)^2 * P0 + 2(1-t)t * P1 + t^2 * P2
      const t = p.t;
      const invT = 1 - t;
      const curX = invT * invT * p.startX + 2 * invT * t * p.cpX + t * t * p.targetX;
      const curY = invT * invT * p.startY + 2 * invT * t * p.cpY + t * t * p.targetY;
      const currentScale = p.scale * (1 - t * 0.45); // Shrink slightly into basket

      ctx.save();
      ctx.translate(curX, curY);
      ctx.rotate(p.rotation);
      ctx.scale(currentScale, currentScale);

      // Fast GPU Blit from Pre-rendered Offscreen Sprite (Zero Allocations)
      if (coinSpriteCanvas) {
        ctx.drawImage(coinSpriteCanvas, -p.size, -p.size, p.size * 2, p.size * 2);
      } else {
        ctx.beginPath();
        ctx.arc(0, 0, p.size, 0, Math.PI * 2);
        ctx.fillStyle = '#eab308';
        ctx.fill();
      }

      ctx.restore();
    }

    // 2. Render Rarity Energy Sparks flying into Selected Card & Unlock Line
    for (let i = 0; i < cardSparkPool.length; i++) {
      const s = cardSparkPool[i];
      if (!s.active) continue;

      s.t += s.speed;
      if (s.t >= 1) {
        s.active = false;
        triggerCardLinePulse();
        continue;
      }

      hasActiveParticles = true;

      const t = s.t;
      const invT = 1 - t;
      const curX = invT * invT * s.startX + 2 * invT * t * s.cpX + t * t * s.targetX;
      const curY = invT * invT * s.startY + 2 * invT * t * s.cpY + t * t * s.targetY;

      ctx.save();
      ctx.translate(curX, curY);

      // Streamlined 2-pass Neon Spark (High-Performance Mobile)
      ctx.globalAlpha = 0.5 * (1 - t * 0.3);
      ctx.fillStyle = s.color;
      ctx.beginPath();
      ctx.arc(0, 0, s.size * 1.6, 0, Math.PI * 2);
      ctx.fill();

      ctx.globalAlpha = 1;
      ctx.fillStyle = '#ffffff';
      ctx.beginPath();
      ctx.arc(0, 0, s.size * 0.6, 0, Math.PI * 2);
      ctx.fill();

      ctx.restore();
    }

    if (hasActiveParticles) {
      animFrameId = requestAnimationFrame(animateCanvas);
    } else {
      // Clear final frame and sleep loop
      ctx.clearRect(0, 0, canvasElement.width, canvasElement.height);
      isCanvasAnimating = false;
      animFrameId = null;
    }
  }

  function handleTouchStart(e) {
    // 1. STRICT SINGLE TOUCH ENFORCEMENT
    if (e.touches && e.touches.length > 1) {
      e.preventDefault();
      triggerHaptic('warning');
      multiTouchWarning = $t('single_finger_warn');
      if (warningTimeout) clearTimeout(warningTimeout);
      warningTimeout = setTimeout(() => { multiTouchWarning = ''; }, 1800);
      return;
    }

    const touch = e.touches ? e.touches[0] : e;
    processTap(touch.clientX, touch.clientY);
  }

  function processTap(clientX, clientY) {
    const res = tapCoin();
    if (!res.success) {
      playSfx('error');
      if (res.reason === 'no_energy') {
        triggerHaptic('warning');
        multiTouchWarning = 'Energiya tugagan! Qayta tiklanishini kuting.';
        if (warningTimeout) clearTimeout(warningTimeout);
        warningTimeout = setTimeout(() => { multiTouchWarning = ''; }, 2000);
      } else if (res.reason === 'daily_cap') {
        triggerHaptic('warning');
        multiTouchWarning = 'Bugungi 4,000 FX Coin limiti to\'lgan!';
        if (warningTimeout) clearTimeout(warningTimeout);
        warningTimeout = setTimeout(() => { multiTouchWarning = ''; }, 2000);
      }
      return;
    }

    playSfx('coin_tap');
    triggerHaptic('light');

    // Spawn coin animation into the top Basket HUD
    spawnFlyingCoin(clientX, clientY);

    // Pulse Special Card Progress Line & spawn rarity spark toward selected card
    if ($activeCardData) {
      triggerCardLinePulse();
      spawnCardEnergySpark(clientX, clientY);
    }
  }

  async function handleRefill() {
    const res = await refillEnergy();
    if (res.success) {
      playSfx('success');
      triggerHaptic('impact');
      multiTouchWarning = res.message;
      if (warningTimeout) clearTimeout(warningTimeout);
      warningTimeout = setTimeout(() => { multiTouchWarning = ''; }, 2500);
    } else {
      playSfx('error');
      triggerHaptic('warning');
      multiTouchWarning = res.message;
      if (warningTimeout) clearTimeout(warningTimeout);
      warningTimeout = setTimeout(() => { multiTouchWarning = ''; }, 2500);
    }
  }

  function handleUseCoins() {
    triggerHaptic('light');
    activeSpinSubView.set('cards');
    dispatch('goToCards');
  }

  function handleGoToCards() {
    triggerHaptic('light');
    activeSpinSubView.set('cards');
    dispatch('goToCards');
  }

  function handlePickNextUnlockedCard() {
    triggerHaptic('impact');
    clearJustUnlockedCard();
    activeSpinSubView.set('cards');
    dispatch('goToCards');
  }

  function handleContinueAfterUnlock() {
    triggerHaptic('light');
    clearJustUnlockedCard();
  }

  function resizeCanvas() {
    if (canvasElement) {
      canvasElement.width = window.innerWidth;
      canvasElement.height = window.innerHeight;
      if (!isCanvasAnimating && ctx) {
        ctx.clearRect(0, 0, canvasElement.width, canvasElement.height);
      }
    }
  }

  onMount(() => {
    initCoinStore();
    initCardStore();
    initCoinSprite();
    if (canvasElement) {
      ctx = canvasElement.getContext('2d');
      resizeCanvas();
      window.addEventListener('resize', resizeCanvas);
      // Particle loop starts sleeping; wakes up only when particles are spawned
    }
  });

  onDestroy(() => {
    if (animFrameId) cancelAnimationFrame(animFrameId);
    isCanvasAnimating = false;
    animFrameId = null;

    if (warningTimeout) clearTimeout(warningTimeout);
    if (cardLinePulseTimeout) clearTimeout(cardLinePulseTimeout);
    if (basketPulseTimeout) clearTimeout(basketPulseTimeout);

    floatingTimeouts.forEach(tId => clearTimeout(tId));
    floatingTimeouts.clear();
    floatingTexts = [];

    if (typeof window !== 'undefined') {
      window.removeEventListener('resize', resizeCanvas);
      flushPendingTaps();
      flushCoinStorage();
      flushCardStateToServer(true);
      flushCardStorage();
    }
  });
</script>

<!-- Full-Screen Canvas Overlay for 60 FPS Particle Pool -->
<canvas 
  bind:this={canvasElement} 
  class="fixed inset-0 pointer-events-none z-50"
  style="transform: translateZ(0); will-change: transform;"
></canvas>

<div class="flex flex-col w-full h-full select-none animate-fade-in relative flex-1 justify-between overflow-hidden">
  <!-- 1. Unified Tactical Telemetry Cockpit (Compact, Zero-Overflow) -->
  <div class="relative overflow-hidden bg-cyber-void/95 border border-amber-500/40 p-2 sm:p-2.5 rounded-lg shadow-md flex flex-col gap-1.5 flex-shrink-0">
    <!-- Background Amber Atmospheric Glow -->
    <div class="absolute -right-6 -top-6 w-24 h-24 bg-amber-500/10 rounded-full blur-xl pointer-events-none"></div>

    <!-- Row 1: FX Coin Balance -->
    <div 
      bind:this={basketElement}
      class="flex items-center justify-between transition-transform duration-100 {isBasketPulsing ? 'scale-[1.02]' : ''}"
    >
      <!-- Left: Mini Coin Emblem & Balance -->
      <div class="flex items-center gap-2.5">
        <div class="w-8 h-8 rounded-lg bg-gradient-to-br from-amber-500/30 to-yellow-500/10 border border-amber-400 flex items-center justify-center shadow-[0_0_10px_rgba(251,191,36,0.35)] {isBasketPulsing ? 'scale-110' : ''} transition-transform">
          <span class="material-symbols-outlined text-amber-400 text-xl animate-pulse">monetization_on</span>
        </div>
        <div>
          <span class="font-mono text-[8px] uppercase tracking-wider text-slate-400 block font-bold leading-tight">
            {$t('coin_balance_basket')}
          </span>
          <div class="flex items-baseline gap-1.5 leading-tight">
            <span class="font-headline text-lg sm:text-xl font-black text-amber-300 tracking-wider text-glow-gold">
              {$coinsBalance.toLocaleString()}
            </span>
            <span class="font-mono text-[10px] text-amber-400 font-bold">FXC</span>
          </div>
        </div>
      </div>
    </div>

    <!-- Row 2: Energy Gauge & Dual Action Buttons -->
    <div class="flex flex-col gap-1 pt-1 border-t border-slate-800/80">
      <div class="flex items-center justify-between text-[9px] font-mono leading-tight">
        <span class="flex items-center gap-1 text-slate-300 font-bold">
          <span class="material-symbols-outlined text-cyber-cyan text-[12px]">bolt</span>
          <span>{$t('energy_label')}: {$currentEnergy} / {$maxEnergyStore}</span>
        </span>
        <span class="text-cyber-emerald font-bold">
          {$t('energy_per_sec')}
        </span>
      </div>

      <!-- Cyber Energy Gauge Progress -->
      <div class="w-full h-1.5 bg-slate-900 border border-slate-800 rounded-none overflow-hidden relative p-[0.5px]">
        <div 
          class="h-full bg-gradient-to-r from-cyan-500 via-emerald-400 to-amber-400 transition-all duration-150 shadow-[0_0_6px_#00f0ff]"
          style="width: {($currentEnergy / $maxEnergyStore) * 100}%;"
        ></div>
      </div>

      <!-- Compact Quick Actions -->
      <div class="grid grid-cols-2 gap-1.5 mt-0.5">
        <!-- 1. To'liq Quvvat Booster -->
        <button 
          type="button"
          on:click={handleRefill}
          disabled={$refillsLeft <= 0 || $currentEnergy >= $maxEnergyStore}
          class="py-1 px-1.5 bg-slate-900/90 hover:bg-slate-800/90 border {$refillsLeft > 0 ? 'border-cyber-cyan/50 hover:border-cyber-cyan text-cyber-cyan' : 'border-slate-800 text-slate-600 cursor-not-allowed'} chamfer-cut-sm flex items-center justify-between transition-all active:scale-[0.98] shadow-sm cursor-pointer"
          title="{$t('full_energy_btn')}"
        >
          <div class="flex items-center gap-1 min-w-0">
            <span class="material-symbols-outlined text-[13px] text-cyber-cyan">bolt</span>
            <div class="text-left leading-tight truncate">
              <span class="font-headline text-[9px] uppercase font-bold block text-white truncate">{$t('full_energy_btn')}</span>
              <span class="font-mono text-[7.5px] text-slate-400 block truncate">{$t('refills_left')} {$refillsLeft} / 2</span>
            </div>
          </div>
          <span class="material-symbols-outlined text-[11px] text-slate-400 flex-shrink-0">replay</span>
        </button>

        <!-- 2. FX Kartalar Button -->
        <button 
          type="button"
          on:click={handleUseCoins}
          class="py-1 px-1.5 bg-slate-900/90 hover:bg-slate-800/90 border border-purple-500/45 hover:border-purple-400 text-purple-300 chamfer-cut-sm flex items-center justify-between transition-all active:scale-[0.98] shadow-sm cursor-pointer"
          title="{$t('tab_pubg_cards')}"
        >
          <div class="flex items-center gap-1 min-w-0">
            <span class="material-symbols-outlined text-[13px] text-purple-400">style</span>
            <div class="text-left leading-tight truncate">
              <span class="font-headline text-[9px] uppercase font-bold block text-white truncate">{$t('tab_pubg_cards')}</span>
              <span class="font-mono text-[7.5px] text-purple-300/80 block truncate">{$unlockedCardIds.length} / {TOTAL_CARDS} {$t('unlocked') || 'OCHILGAN'}</span>
            </div>
          </div>
          <span class="material-symbols-outlined text-[11px] text-purple-300 flex-shrink-0">chevron_right</span>
        </button>
      </div>
    </div>

    <!-- Row 3: Mystery Card 1000 Tap Countdown Strip -->
    <div class="pt-1 border-t border-slate-800/80 flex items-center gap-2">
      <!-- Left Card Tap Emblem -->
      <button
        type="button"
        on:click={handleGoToCards}
        class="relative flex-shrink-0 w-8 h-8 rounded bg-gradient-to-br from-amber-500/30 via-yellow-500/15 to-slate-950 border border-amber-400/80 flex flex-col items-center justify-center shadow-[0_0_10px_rgba(251,191,36,0.3)] transition-transform duration-100 cursor-pointer {isCardLinePulsing ? 'scale-110 border-amber-300 shadow-[0_0_16px_rgba(251,191,36,0.7)]' : ''}"
        title="{$t('cards_collection_25_tooltip') || '25 Kartalar Kolleksiyasi'}"
      >
        <span class="text-xs leading-none select-none drop-shadow-[0_0_4px_rgba(251,191,36,0.9)]">🃏</span>
        <span class="font-mono text-[6px] font-black text-amber-300 tracking-tighter uppercase">FX-25</span>
      </button>

      <!-- Center Progress Bar -->
      <div class="flex-1 min-w-0 flex flex-col justify-center">
        <div class="flex items-center justify-between gap-1 mb-0.5">
          <span class="font-headline text-[9.5px] font-black text-white uppercase tracking-wide truncate">
            {#if $cardPicksAvailable > 0}
              {$t('pick_ready') || '✨ IMKONIYAT TAYYOR!'}
            {:else}
              {$t('cards_25_title') || '25 TA KARTA'}
            {/if}
          </span>
          <div class="flex items-center gap-1 flex-shrink-0">
            <span class="font-mono text-[8.5px] font-bold text-amber-300 tabular-nums">
              {$cardTapCountdown} {$t('remaining_count') || 'qoldi'}
            </span>
            <span class="font-mono text-[8px] font-black text-emerald-400 tabular-nums">
              ({$countdownProgressPercent}%)
            </span>
          </div>
        </div>

        <!-- The Long Filling Neon Line -->
        <div class="relative w-full h-2.5 bg-slate-950/95 border rounded-sm overflow-hidden p-[1px] transition-all duration-150 border-amber-500/60 shadow-[inset_0_1px_3px_rgba(0,0,0,0.85)]">
          <div 
            class="relative h-full rounded-[1px] transition-all duration-150 overflow-hidden card-line-plasma-fill"
            style="width: {Math.max(3, $countdownProgressPercent)}%; background: linear-gradient(135deg, #fef08a 0%, #facc15 50%, #ca8a04 100%); box-shadow: 0 0 10px rgba(250, 204, 21, 0.7);"
          >
            <div class="absolute inset-0 card-line-stripes"></div>
            <div class="absolute right-0 top-0 bottom-0 w-1 bg-white shadow-[0_0_6px_#ffffff] opacity-95"></div>
          </div>
        </div>
      </div>

      <!-- Right Plus (+) Button -->
      <div 
        bind:this={cardTargetElement}
        role="button"
        tabindex="0"
        on:click={$cardPicksAvailable > 0 || $coinsBalance >= 1000 ? openMysteryModal : handleGoToCards}
        on:keydown={(e) => (e.key === 'Enter' || e.key === ' ') && ($cardPicksAvailable > 0 || $coinsBalance >= 1000 ? openMysteryModal() : handleGoToCards())}
        class="relative flex-shrink-0 flex items-center justify-center p-0.5 rounded transition-transform duration-150 cursor-pointer {$cardPicksAvailable > 0 || $coinsBalance >= 1000 ? 'scale-105 animate-bounce drop-shadow-[0_0_12px_rgba(251,191,36,0.9)]' : 'hover:scale-105'}"
        title="{$cardPicksAvailable > 0 ? 'Karta ochishga bosing!' : $coinsBalance >= 1000 ? '1,000 coin bilan karta ochish' : 'Kolleksiya'}"
      >
        <div class="w-8 h-8 rounded bg-gradient-to-br from-amber-500/30 via-yellow-500/20 to-slate-950 border {$cardPicksAvailable > 0 || $coinsBalance >= 1000 ? 'border-amber-300 shadow-[0_0_14px_rgba(251,191,36,0.9)]' : 'border-amber-400/60 shadow-[0_0_6px_rgba(251,191,36,0.3)]'} flex flex-col items-center justify-center text-center">
          <span class="text-lg font-black text-amber-300 leading-none select-none drop-shadow-[0_0_6px_rgba(251,191,36,0.9)]">+</span>
          {#if $cardPicksAvailable > 0}
            <span class="absolute -top-1 -right-1 w-3.5 h-3.5 rounded-full bg-emerald-500 text-slate-950 font-mono text-[7.5px] font-black flex items-center justify-center shadow-md animate-pulse">
              {$cardPicksAvailable}
            </span>
          {:else if $coinsBalance >= 1000}
            <span class="absolute -top-1 -right-1 px-1 py-0 rounded-full bg-amber-400 text-slate-950 font-mono text-[6.5px] font-black flex items-center justify-center shadow-md">
              1K
            </span>
          {/if}
        </div>
      </div>
    </div>

    <!-- Row 4: Active CTA Banner (Only when pick or coins available) -->
    {#if $cardPicksAvailable > 0}
      <button
        type="button"
        on:click={openMysteryModal}
        class="w-full py-1 px-2.5 rounded bg-gradient-to-r from-amber-500 via-yellow-400 to-amber-500 hover:from-amber-400 hover:to-yellow-300 text-slate-950 font-headline text-[10px] font-black uppercase tracking-wider shadow-[0_0_12px_rgba(251,191,36,0.7)] flex items-center justify-center gap-1.5 animate-pulse cursor-pointer transition-all active:scale-[0.98]"
      >
        <span class="text-xs">🃏</span>
        <span>KARTANI TANLASH! ({$cardPicksAvailable} TA IMKONIYAT TAYYOR)</span>
        <span class="material-symbols-outlined text-xs font-black">arrow_forward</span>
      </button>
    {:else if $coinsBalance >= 1000}
      <button
        type="button"
        on:click={openMysteryModal}
        class="w-full py-1 px-2.5 rounded bg-gradient-to-r from-cyan-950/80 via-amber-950/60 to-cyan-950/80 border border-amber-400/80 hover:border-amber-300 text-amber-300 font-headline text-[10px] font-black uppercase tracking-wider shadow-[0_0_12px_rgba(251,191,36,0.4)] flex items-center justify-center gap-1.5 cursor-pointer transition-all active:scale-[0.98]"
      >
        <span class="text-xs">🪙</span>
        <span>COIN BILAN KARTA OCHISH ({Math.floor($coinsBalance / 1000)} TA TAYYOR)</span>
        <span class="material-symbols-outlined text-xs font-black">arrow_forward</span>
      </button>
    {/if}
  </div>

  <!-- 2. Lower Zone: Centered 3D Coin & 180° Flip Button (Equidistant, Zero Scroll Needed) -->
  <div class="relative flex-1 min-h-0 w-full flex flex-col items-center justify-center p-1 overflow-visible">
    <!-- Left & Right Guide Rails -->
    <div class="absolute left-0 top-0 bottom-0 w-[1.5px] bg-gradient-to-b from-amber-400/70 via-cyber-cyan/60 to-cyber-cyan pointer-events-none z-10 shadow-[0_0_8px_rgba(0,240,255,0.5)]">
      <span class="absolute top-[20%] left-0 w-2 h-[1px] bg-cyber-cyan/80"></span>
      <span class="absolute top-[50%] left-0 w-2.5 h-[1.5px] bg-cyber-cyan shadow-[0_0_6px_rgba(0,240,255,0.8)]"></span>
      <span class="absolute top-[80%] left-0 w-2 h-[1px] bg-cyber-cyan/80"></span>
      <span class="absolute bottom-0 left-0 w-3 h-[2px] bg-cyber-cyan shadow-[0_0_8px_rgba(0,240,255,1)]"></span>
    </div>

    <div class="absolute right-0 top-0 bottom-0 w-[1.5px] bg-gradient-to-b from-amber-400/70 via-cyber-cyan/60 to-cyber-cyan pointer-events-none z-10 shadow-[0_0_8px_rgba(0,240,255,0.5)]">
      <span class="absolute top-[20%] right-0 w-2 h-[1px] bg-cyber-cyan/80"></span>
      <span class="absolute top-[50%] right-0 w-2.5 h-[1.5px] bg-cyber-cyan shadow-[0_0_6px_rgba(0,240,255,0.8)]"></span>
      <span class="absolute top-[80%] right-0 w-2 h-[1px] bg-cyber-cyan/80"></span>
      <span class="absolute bottom-0 right-0 w-3 h-[2px] bg-cyber-cyan shadow-[0_0_8px_rgba(0,240,255,1)]"></span>
    </div>

    <!-- Multi-touch Warning Toast -->
    {#if multiTouchWarning}
      <div class="absolute top-1 inset-x-3 z-30 p-1.5 bg-amber-500/20 border border-amber-400/80 text-amber-300 text-[11px] font-mono text-center chamfer-cut-sm shadow-[0_0_20px_rgba(251,191,36,0.3)] animate-bounce flex items-center justify-center gap-1.5">
        <span class="material-symbols-outlined text-[14px]">touch_app</span>
        <span>{multiTouchWarning}</span>
      </div>
    {/if}

    <!-- Ambient Subtle Warm Light Backdrop -->
    <div class="absolute inset-0 bg-[radial-gradient(circle_at_center,rgba(251,191,36,0.08)_0%,transparent_70%)] pointer-events-none"></div>

    <!-- Floating "+1" Number Overlays -->
    {#each floatingTexts as f (f.id)}
      <div 
        class="fixed font-headline font-black text-xl sm:text-2xl text-amber-300 pointer-events-none z-40 animate-float-fade"
        style="left: {f.x}px; top: {f.y}px;"
      >
        {f.text}
      </div>
    {/each}

    <!-- THE REAL 3D INTERACTIVE THREE.JS TAPPING COIN -->
    <div 
      role="presentation"
      class="relative w-full flex flex-col items-center justify-center select-none touch-none mx-auto my-auto {isMysteryModalOpen ? 'invisible pointer-events-none' : ''}"
      on:touchstart={(e) => {
        if (e.touches && e.touches.length > 1) {
          triggerHaptic('warning');
          multiTouchWarning = $t('single_finger_warn');
          if (warningTimeout) clearTimeout(warningTimeout);
          warningTimeout = setTimeout(() => { multiTouchWarning = ''; }, 1800);
        }
      }}
    >
      <ThreeCoin 
        bind:this={threeCoinRef} 
        on:tap={(e) => processTap(e.detail.clientX, e.detail.clientY)} 
      />

      <!-- Compact 180° Flip Button (Cleanly positioned beside the coin, 100% visible) -->
      <button 
        type="button"
        on:click={() => { playSfx('card_flip'); threeCoinRef?.flipCoin(); }}
        class="absolute -bottom-1.5 right-2 xs:right-4 sm:right-8 z-20 px-2.5 py-0.5 rounded-full bg-slate-950/90 hover:bg-slate-900 border border-amber-400/70 hover:border-amber-300 text-amber-300 flex items-center gap-1 shadow-[0_0_12px_rgba(251,191,36,0.25)] transition-all active:scale-90 cursor-pointer"
        title="{$t('flip_coin_title') || 'Tangani 180° aylantirish'}"
      >
        <span class="text-xs select-none">🔄</span>
        <span class="font-mono text-[9px] font-black uppercase tracking-wider">180°</span>
      </button>
    </div>
  </div>
</div>

<!-- FULL CARD UNLOCK CELEBRATION MODAL (100% Line To'lganda Ochiladigan Tantana Modali) -->
{#if $justUnlockedCard}
  <div 
    class="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/88 backdrop-blur-md animate-fade-in"
    role="dialog"
    aria-modal="true"
  >
    <!-- Ambient Rarity Radial Beams -->
    <div 
      class="absolute inset-0 pointer-events-none opacity-35"
      style="background: radial-gradient(circle at 50% 42%, {unlockedModalRarityConf.accentHex}, transparent 68%);"
    ></div>

    <div 
      class="relative w-full max-w-sm bg-[#060a13] border-2 p-5 chamfer-cut flex flex-col items-center text-center animate-card-unlock-pop"
      style="border-color: {unlockedModalRarityConf.accentHex}; box-shadow: 0 0 45px {unlockedModalRarityConf.glowRgba};"
    >
      <!-- Top Rarity & Level Pill -->
      <div class="flex items-center gap-2 mb-2">
        <span 
          class="px-2.5 py-0.5 rounded text-[9px] font-mono font-black uppercase tracking-widest"
          style="background: {unlockedModalRarityConf.accentHex}25; color: {unlockedModalRarityConf.accentHex}; border: 1px solid {unlockedModalRarityConf.accentHex};"
        >
          LVL {$justUnlockedCard.level} • {unlockedModalRarityConf.label[$currentLang] || unlockedModalRarityConf.label.uz}
        </span>
        <span class="px-2 py-0.5 rounded bg-amber-500/20 border border-amber-400/60 text-amber-300 font-mono text-[9px] font-black uppercase">
          {$justUnlockedCard.code}
        </span>
      </div>

      <!-- Celebration Header -->
      <span class="font-headline text-xs font-black text-amber-300 tracking-widest uppercase">
        🎉 {$t('card_unlocked_congrats_badge')}
      </span>
      <h3 class="font-headline text-lg font-black text-white mt-0.5 uppercase tracking-wider">
        {getCardLocalizedName($justUnlockedCard, $currentLang)}
      </h3>
      <p class="font-mono text-[10px] text-slate-400 mb-3">
        {getCardLocalizedSubtitle($justUnlockedCard, $currentLang)}
      </p>

      <!-- Large Interactive 3D Unlocked Card (Full Color + Blazing Neon Effects + Flip Button) -->
      <div class="my-1 flex items-center justify-center">
        <PubgCard3D 
          card={$justUnlockedCard}
          isFlipped={true}
          isGrayscale={false}
          unlockProgress={1}
          level={$justUnlockedCard.level}
          size="lg"
          interactive={true}
          showFlipButton={true}
        />
      </div>

      <!-- Description -->
      <p class="font-mono text-[11px] text-slate-300 mt-3 px-2 leading-relaxed">
        {$t('card_unlocked_congrats_desc')}
      </p>

      <!-- Action Buttons -->
      <div class="w-full grid grid-cols-1 gap-2 mt-4">
        <button 
          type="button"
          on:click={handlePickNextUnlockedCard}
          class="w-full py-2.5 px-4 font-headline font-black text-xs uppercase tracking-widest text-white chamfer-cut transition-all active:scale-95 cursor-pointer"
          style="background: {unlockedModalRarityConf.borderLinear}; box-shadow: 0 0 20px {unlockedModalRarityConf.glowRgba}; color: #050811;"
        >
          {$t('pick_next_card_btn')}
        </button>

        <button 
          type="button"
          on:click={handleContinueAfterUnlock}
          class="w-full py-2 px-4 bg-slate-900/90 hover:bg-slate-800 border border-slate-700 text-slate-300 font-headline font-bold text-[11px] uppercase tracking-wider chamfer-cut-sm transition-all active:scale-95 cursor-pointer"
        >
          {$t('continue_tapping_btn')}
        </button>
      </div>
    </div>
  </div>
{/if}

<!-- 25-Card Mystery Grid Modal -->
<MysteryCardGridModal
  isOpen={isMysteryModalOpen}
  on:close={closeMysteryModal}
/>


<style>
  @keyframes floatFade {
    0% {
      opacity: 1;
      transform: translateY(0) scale(1);
    }
    100% {
      opacity: 0;
      transform: translateY(-70px) scale(1.3);
    }
  }

  @keyframes plasmaStripesMove {
    0% {
      background-position: 0 0;
    }
    100% {
      background-position: 28px 0;
    }
  }

  @keyframes cardUnlockPop {
    0% {
      opacity: 0;
      transform: scale(0.82) translateY(16px);
    }
    100% {
      opacity: 1;
      transform: scale(1) translateY(0);
    }
  }

  .animate-float-fade {
    animation: floatFade 0.65s cubic-bezier(0.16, 1, 0.3, 1) forwards;
    will-change: transform, opacity;
    transform: translateZ(0);
    pointer-events: none;
  }

  .animate-card-unlock-pop {
    animation: cardUnlockPop 0.35s cubic-bezier(0.16, 1, 0.3, 1) forwards;
  }

  .card-line-stripes {
    background-image: repeating-linear-gradient(
      -45deg,
      rgba(255, 255, 255, 0.28) 0px,
      rgba(255, 255, 255, 0.28) 6px,
      transparent 6px,
      transparent 14px
    );
    background-size: 28px 28px;
    animation: plasmaStripesMove 0.85s linear infinite;
  }

  .text-glow-gold {
    text-shadow: 0 0 15px rgba(251, 191, 36, 0.6);
  }
</style>

