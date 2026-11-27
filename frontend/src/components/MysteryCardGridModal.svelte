<script>
  import { onMount, onDestroy, createEventDispatcher } from 'svelte';
  import {
    TOTAL_CARDS,
    executeCardPick,
    cardPicksAvailable,
    cardTapCountdown,
    getCardLocalizedName,
    getCardLocalizedSubtitle,
    RARITY_CONFIG,
    preloadCardImages,
    goldRewardConfig
  } from '../stores/cardStore.js';
  import { coinsBalance } from '../stores/coinStore.js';
  import { activeTab, isGenericModalOpen } from '../stores/navStore.js';
  import PubgCard3D from './PubgCard3D.svelte';
  import { t, currentLang } from '../stores/i18nStore.js';
  import { playSfx, triggerHaptic as centralTriggerHaptic } from '../stores/audioStore';

  export let isOpen = false;

  $: isGenericModalOpen.set(Boolean(isOpen || showResultModal));

  const dispatch = createEventDispatcher();

  // 25 Slots state
  // Each slot: { slotIndex, id, code, rarity, name, image, stats, isFlipped, isChosen, isOpening, isGold, stars }
  let slots = [];
  let isPicking = false;
  let isRevealed = false;
  let chosenSlotIndex = null;
  let pickResult = null;
  let showResultModal = false;
  let canvasConfettiEl;
  let animRaf = null;
  let pickErrorMessage = '';

  function initEmptyDeck() {
    slots = Array.from({ length: TOTAL_CARDS }, (_, idx) => ({
      slotIndex: idx,
      id: idx + 1,
      code: `FX-${String(idx + 1).padStart(2, '0')}`,
      rarity: 'standard',
      name: 'FX TACTICAL',
      image: `/images/cards/card_${String(idx + 1).padStart(2, '0')}.png`,
      isFlipped: false,
      isChosen: false,
      isOpening: false,
      isGold: false,
      stars: 1
    }));
    isPicking = false;
    isRevealed = false;
    chosenSlotIndex = null;
    pickResult = null;
    showResultModal = false;
    pickErrorMessage = '';
  }

  // When opening fresh, initialize 25 face-down cards and preload artwork
  $: if (isOpen && !isRevealed && !isPicking && slots.length === 0) {
    initEmptyDeck();
    preloadCardImages();
  }

  // If user switches pages/tabs while modal is open, auto-close and reset cards
  let prevTab = null;
  $: if ($activeTab) {
    if (prevTab !== null && $activeTab !== prevTab && isOpen) {
      handleClose();
    }
    prevTab = $activeTab;
  }

  function triggerHaptic(type = 'light') {
    centralTriggerHaptic(type);
  }

  async function handleSlotClick(slotIndex) {
    if (isPicking || isRevealed || chosenSlotIndex !== null) return;

    // Check if player has picks ready (from milestone or available picks or 1,000+ coins)
    const hasPicks = ($cardPicksAvailable || 0) > 0 || ($coinsBalance || 0) >= 1000;

    if (!hasPicks) {
      playSfx('error');
      triggerHaptic('warning');
      const left = $cardTapCountdown || (($coinsBalance || 0) > 0 ? (1000 - (($coinsBalance || 0) % 1000)) : 1000);
      pickErrorMessage = $currentLang === 'ru'
        ? `🔒 Нет доступных попыток! Соберите еще ${left} монет для следующей попытки.`
        : $currentLang === 'en'
        ? `🔒 No picks available! Collect ${left} more coins to unlock a card pick.`
        : `🔒 Tayyor imkoniyat yo'q! Yangi imkoniyat uchun yana ${left} coin to'plang (har 1,000 coin uchun 1 ta imkoniyat).`;
      return;
    }

    pickErrorMessage = '';
    playSfx('card_flip');
    isPicking = true;
    chosenSlotIndex = slotIndex;
    triggerHaptic('heavy');

    // 1. Instant optimistic feedback: Mark slot as chosen and opening immediately
    slots = slots.map((s, idx) => ({
      ...s,
      isChosen: idx === slotIndex,
      isOpening: idx === slotIndex
    }));

    // 2. Execute pick on server or local fallback
    const res = await executeCardPick(slotIndex);
    pickResult = res;

    if (!res || !res.success) {
      isPicking = false;
      chosenSlotIndex = null;
      slots = slots.map(s => ({ ...s, isChosen: false, isOpening: false }));
      playSfx('error');
      triggerHaptic('warning');
      pickErrorMessage = res?.message || "Xatolik yuz berdi. Qaytadan urinib ko'ring.";
      return;
    }

    // 3. Stage 1: Flip the chosen card smoothly with instant sound
    const picked = res.picked_card;
    const isJackpot = Boolean(res.is_gold_jackpot || picked?.id === 20 || picked?.rarity === 'gold' || picked?.rarity === 'mythic' || picked?.rarity === 'legendary');

    if (isJackpot) {
      playSfx('victory');
    } else {
      playSfx('coin');
    }

    slots = slots.map((s, idx) => {
      if (idx === slotIndex) {
        return {
          ...s,
          ...picked,
          isFlipped: true,
          isChosen: true,
          isOpening: false,
          isGold: isJackpot
        };
      }
      return s;
    });

    triggerHaptic(res?.is_gold_jackpot ? 'success' : 'medium');

    // 4. Stage 2: Show Result Summary Dialog after smooth 380ms delay
    // Note: Other 24 cards are NOT flipped simultaneously to prevent CPU/GPU stutters during modal open!
    setTimeout(() => {
      showResultModal = true;
      if (res?.is_gold_jackpot) {
        triggerHaptic('success');
        startGoldenConfetti();
      }
    }, 380);
  }

  /**
   * Dismiss result modal overlay and reveal all other 24 cards on the clean 5x5 board.
   * Keeps all 25 cards open and readable without any sliding needed.
   */
  function dismissResultModal() {
    playSfx('click_light');
    triggerHaptic('light');
    stopGoldenConfetti();
    showResultModal = false;

    // Smoothly reveal the remaining 24 cards on the clean 5x5 board
    if (pickResult && pickResult.all_slots) {
      playSfx('card_flip');
      const allSlotsMap = new Map(pickResult.all_slots.map(item => [item.slot_index, item]));
      slots = slots.map((s, idx) => {
        if (idx === chosenSlotIndex) return s;
        const matchData = allSlotsMap.get(idx) || s;
        return {
          ...s,
          ...matchData,
          isFlipped: true,
          isOpening: false,
          isGold: Boolean(matchData.id === 20 || matchData.rarity === 'gold')
        };
      });
      isRevealed = true;
      isPicking = false;
      triggerHaptic('selection');
    }
  }

  /**
   * Start next mystery card pick (if player has remaining picks or coins).
   * Smoothly resets deck to face-down for the next round.
   */
  function startNextPick() {
    playSfx('card_flip');
    triggerHaptic('medium');
    stopGoldenConfetti();
    showResultModal = false;
    pickErrorMessage = '';

    // Flip all cards back face-down with transition
    slots = slots.map(s => ({
      ...s,
      isFlipped: false,
      isChosen: false,
      isOpening: false
    }));

    setTimeout(() => {
      initEmptyDeck();
    }, 250);
  }

  /**
   * Close the modal and return to collection/tapper.
   * Automatically closes and resets all cards so next time it starts fresh face-down.
   */
  function handleClose() {
    playSfx('modal_close');
    triggerHaptic('light');
    stopGoldenConfetti();
    showResultModal = false;
    isGenericModalOpen.set(false);

    // Automatically close and reset all cards for the next session
    initEmptyDeck();
    dispatch('close');
  }

  // Golden particle fireworks for jackpot
  let confettiParticles = [];
  function startGoldenConfetti() {
    if (!canvasConfettiEl) return;
    const ctx = canvasConfettiEl.getContext('2d');
    canvasConfettiEl.width = window.innerWidth;
    canvasConfettiEl.height = window.innerHeight;

    confettiParticles = [];
    const colors = ['#fde047', '#eab308', '#ca8a04', '#ffffff', '#f59e0b', '#38bdf8'];
    for (let i = 0; i < 90; i++) {
      confettiParticles.push({
        x: canvasConfettiEl.width / 2 + (Math.random() - 0.5) * 80,
        y: canvasConfettiEl.height / 2 + (Math.random() - 0.5) * 80,
        vx: (Math.random() - 0.5) * 14,
        vy: -Math.random() * 16 - 4,
        color: colors[Math.floor(Math.random() * colors.length)],
        size: Math.random() * 6 + 3,
        rot: Math.random() * 360,
        vRot: (Math.random() - 0.5) * 12,
        gravity: 0.38,
        alpha: 1
      });
    }

    function loop() {
      ctx.clearRect(0, 0, canvasConfettiEl.width, canvasConfettiEl.height);
      let alive = false;
      for (const p of confettiParticles) {
        p.x += p.vx;
        p.y += p.vy;
        p.vy += p.gravity;
        p.rot += p.vRot;
        p.alpha -= 0.007;

        if (p.alpha > 0) {
          alive = true;
          ctx.save();
          ctx.globalAlpha = Math.max(0, p.alpha);
          ctx.translate(p.x, p.y);
          ctx.rotate((p.rot * Math.PI) / 180);
          ctx.fillStyle = p.color;
          ctx.fillRect(-p.size / 2, -p.size / 2, p.size, p.size * 1.5);
          ctx.restore();
        }
      }
      if (alive) {
        animRaf = requestAnimationFrame(loop);
      }
    }
    loop();
  }

  function stopGoldenConfetti() {
    if (animRaf) {
      cancelAnimationFrame(animRaf);
      animRaf = null;
    }
  }

  onDestroy(() => {
    stopGoldenConfetti();
    isGenericModalOpen.set(false);
    initEmptyDeck();
  });
</script>

{#if isOpen}
  <!-- 
    FULL SCREEN TACTICAL MODAL OVERLAY:
    100% Solid Opaque #050811 Background (NO bleed-through, completely covers the underlying Arena page).
    Zero-Scroll / Zero-Slide Layout: exactly 100dvh flex column so all cards, headers, and buttons fit in 1 viewport!
  -->
  <div 
    class="fixed inset-0 z-[100] flex flex-col justify-between select-none overflow-hidden h-[100dvh] max-h-[100dvh] px-2 py-1 xs:px-3 xs:py-2 overscroll-none"
    style="background-color: #050811 !important; background: #050811 !important; padding-top: max(0.4rem, var(--safe-top, 0px)); padding-bottom: max(0.5rem, calc(var(--safe-bottom, 0px) + 6px)); -webkit-overflow-scrolling: touch; touch-action: manipulation;"
  >
    <!-- Cyber Ambient Background Subtle Grid (Pure CSS, 0% CPU) -->
    <div class="pointer-events-none absolute inset-0 overflow-hidden" aria-hidden="true">
      <div class="absolute -top-20 left-1/2 -translate-x-1/2 w-[500px] h-[300px] bg-gradient-to-b from-amber-500/10 via-yellow-500/5 to-transparent rounded-full blur-3xl"></div>
      <div class="absolute inset-0 bg-[radial-gradient(#1e293b_1px,transparent_1px)] [background-size:20px_20px] opacity-20"></div>
    </div>

    <!-- 1. STREAMLINED TOP HEADER HUD (Height ~44px, Zero Overflow) -->
    <div class="relative z-20 w-full max-w-md mx-auto flex items-center justify-between gap-1.5 px-2 py-1.5 rounded-xl bg-slate-900/90 border border-slate-800 shadow-md flex-shrink-0">
      <!-- Back Button -->
      <button
        type="button"
        on:click={handleClose}
        disabled={isPicking}
        class="flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-white font-headline text-[10px] font-black uppercase tracking-wider transition-all cursor-pointer disabled:opacity-40 active:scale-95 flex-shrink-0"
        title="Orqaga qaytish"
      >
        <span class="material-symbols-outlined text-sm">arrow_back</span>
        <span class="hidden xs:inline">ORQAGA</span>
      </button>

      <!-- Central Tactical Status & Headline -->
      <div class="flex-1 min-w-0 text-center px-1">
        <div class="flex items-center justify-center gap-1.5 truncate">
          <span class="w-1.5 h-1.5 rounded-full {isRevealed ? 'bg-emerald-400' : 'bg-amber-400'} animate-ping flex-shrink-0"></span>
          <span class="font-headline text-[11px] sm:text-xs font-black uppercase tracking-wider text-white truncate drop-shadow-[0_0_8px_rgba(251,191,36,0.5)]">
            {#if isPicking}
              ✨ KARTA OCHILMOQDA...
            {:else if isRevealed && pickResult?.picked_card}
              ✨ {getCardLocalizedName(pickResult.picked_card, $currentLang)}
            {:else}
              25 TA SIRLI KARTA MATRITSASI
            {/if}
          </span>
        </div>
        <div class="font-mono text-[8.5px] text-slate-400 truncate">
          {#if isRevealed}
            <span class="text-emerald-400 font-bold">Barcha 25 ta karta ochildi</span>
          {:else if $cardPicksAvailable > 0}
            <span class="text-amber-300 font-bold">Mavjud: {$cardPicksAvailable} ta imkoniyat</span>
          {:else}
            <span>Keyingisiga: <strong class="text-amber-400">{$cardTapCountdown} coin</strong></span>
          {/if}
        </div>
      </div>

      <!-- Close (X) Button -->
      <button
        type="button"
        on:click={handleClose}
        disabled={isPicking}
        class="w-7 h-7 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-300 hover:text-white flex items-center justify-center transition-all cursor-pointer disabled:opacity-40 flex-shrink-0 active:scale-95"
        title="Yopish"
      >
        <span class="material-symbols-outlined text-base">close</span>
      </button>
    </div>

    <!-- 👑 JORIY MUSOBAQA ASOSIY SOVRINI BANNERI (GOLD REWARD BANNER) -->
    <div class="relative z-20 w-full max-w-md mx-auto my-0.5 px-2.5 py-1.5 rounded-xl bg-gradient-to-r from-amber-950/70 via-slate-900/95 to-yellow-950/50 border border-amber-500/50 shadow-[0_0_12px_rgba(245,158,11,0.25)] flex items-center justify-between gap-2 flex-shrink-0">
      <div class="flex items-center gap-2 min-w-0">
        <span class="text-sm shrink-0">👑</span>
        <div class="truncate">
          <div class="text-[9.5px] font-headline font-black text-amber-300 uppercase tracking-wide truncate flex items-center gap-1.5">
            <span>ASOSIY YUTUQ: GOLD KARTA #{($goldRewardConfig?.card_id || 20)}</span>
            <span class="px-1 py-0.2 rounded text-[7.5px] font-mono font-bold bg-amber-500 text-black">FAQAT YUTUQLI</span>
          </div>
          <div class="text-[8.5px] font-mono text-slate-200 truncate">
            {($goldRewardConfig?.extra_note || '50 000 FX Coins + VIP Maqomi')}
          </div>
        </div>
      </div>
      <div class="px-2 py-0.5 rounded-md bg-amber-500/20 border border-amber-500/40 text-[8.5px] font-mono font-black text-amber-300 shrink-0">
        JACKPOT
      </div>
    </div>

    <!-- Pick Error Banner (Only shown if error occurs) -->
    {#if pickErrorMessage}
      <div class="relative z-30 w-full max-w-md mx-auto my-1 p-2 rounded-lg bg-rose-950/95 border border-rose-500/80 text-rose-200 font-mono text-[10px] text-center shadow-lg flex items-center justify-between gap-2 flex-shrink-0">
        <span class="truncate">{pickErrorMessage}</span>
        <button type="button" on:click={() => (pickErrorMessage = '')} class="text-xs text-rose-300 font-black px-1">✕</button>
      </div>
    {/if}

    <!-- 2. 5x5 RESPONSIVE CYBER MATRIX (Zero-Scroll Flex Body) -->
    <div class="relative z-10 w-full max-w-md mx-auto flex-1 min-h-0 flex items-center justify-center py-1">
      <div class="grid grid-cols-5 gap-1 xs:gap-1.5 sm:gap-2 justify-items-center">
        {#each slots as slot, i (slot.slotIndex)}
          <button
            type="button"
            on:click={() => handleSlotClick(i)}
            disabled={isPicking || isRevealed}
            class="group relative flex flex-col items-center justify-center transition-transform duration-200 cursor-pointer
              {slot.isChosen ? 'scale-110 z-30 shadow-[0_0_18px_rgba(251,191,36,0.75)]' : ''}
              {slot.isOpening ? 'animate-pulse ring-2 ring-amber-400' : ''}
              {slot.isGold && slot.isFlipped ? 'ring-2 ring-amber-400 ring-offset-1 ring-offset-slate-950 animate-pulse' : ''}
              {!isPicking && !isRevealed ? 'hover:scale-105 active:scale-95' : ''}"
            style="perspective: 800px; -webkit-perspective: 800px; -webkit-tap-highlight-color: transparent; touch-action: manipulation;"
            aria-label="Sirli Karta #{i + 1}"
          >
            <!-- 3D Card Slot with hardware acceleration -->
            <div class="transition-transform duration-300 transform-gpu" style="-webkit-transform-style: preserve-3d; transform-style: preserve-3d;">
              <PubgCard3D
                card={slot}
                isFlipped={slot.isFlipped}
                isGrayscale={false}
                stars={slot.stars || 1}
                size="xs"
                interactive={false}
              />
            </div>

            <!-- Pulsing Target Aura if Picked -->
            {#if slot.isChosen}
              <div class="absolute inset-0 rounded-lg border-2 border-amber-300 animate-ping opacity-75 pointer-events-none"></div>
              <div class="absolute -top-2 px-1 rounded bg-amber-400 text-slate-950 font-mono text-[6px] font-black uppercase tracking-tighter shadow-md z-40">
                {slot.isOpening ? 'OCHILMOQDA...' : 'SIZNING TANLOV'}
              </div>
            {/if}

            <!-- Gold Card Spotlight Marker if revealed as Gold -->
            {#if slot.isFlipped && slot.isGold}
              <div class="absolute -bottom-1.5 px-1 rounded bg-amber-500 text-slate-950 font-mono text-[6px] font-black uppercase tracking-tighter shadow-md">
                GOLD #20
              </div>
            {/if}
          </button>
        {/each}
      </div>
    </div>

    <!-- 3. UNIFIED BOTTOM ACTION COCKPIT (Zero-Slide: Everything visible on 1 screen) -->
    <div class="relative z-20 w-full max-w-md mx-auto pt-1 flex-shrink-0">
      {#if isRevealed}
        <!-- Sleek High-Contrast Action Bar: Info + Next Pick + Close button in 1 line -->
        <div class="w-full flex items-center justify-between gap-1.5 p-1.5 rounded-xl bg-slate-900/95 border border-slate-700/80 shadow-2xl">
          <div class="min-w-0 flex items-center gap-1.5 pl-1">
            <span class="text-base flex-shrink-0">🃏</span>
            <div class="truncate">
              <span class="font-headline text-[10.5px] font-black text-amber-300 block truncate uppercase">
                {pickResult?.picked_card ? getCardLocalizedName(pickResult.picked_card, $currentLang) : 'Karta ochildi'}
              </span>
              <span class="font-mono text-[8px] text-emerald-400 block truncate flex items-center gap-1">
                <span class="w-1 h-1 rounded-full bg-emerald-400 inline-block"></span>
                25 ta karta ochiq ko'rsatildi
              </span>
            </div>
          </div>

          <div class="flex items-center gap-1.5 flex-shrink-0">
            {#if $cardPicksAvailable > 0 || $coinsBalance >= 1000}
              <button
                type="button"
                on:click={startNextPick}
                class="px-2.5 py-1.5 rounded-lg bg-gradient-to-r from-amber-500 to-yellow-400 hover:from-amber-400 text-slate-950 font-headline text-[9.5px] font-black uppercase tracking-wider shadow-md cursor-pointer active:scale-95 transition-transform flex items-center gap-1"
              >
                <span>🃏 YANA TANLASH</span>
              </button>
            {/if}

            <button
              type="button"
              on:click={handleClose}
              class="px-3 py-1.5 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-white border border-cyan-400/60 font-headline text-[9.5px] font-black uppercase tracking-wider cursor-pointer active:scale-95 transition-transform flex items-center gap-1 shadow-md"
            >
              <span class="material-symbols-outlined text-xs">arrow_back</span>
              <span>YOPISH</span>
            </button>
          </div>
        </div>
      {:else}
        <div class="w-full flex items-center justify-between px-2.5 py-1.5 rounded-xl bg-slate-900/80 border border-slate-800 text-[9px] font-mono text-slate-400">
          <span class="flex items-center gap-1 text-amber-300/90 font-medium">
            <span class="material-symbols-outlined text-[13px] text-amber-400">touch_app</span>
            Bitta sirli kartani tanlang va bosing!
          </span>
          <span class="text-slate-500">
            Jami: <strong class="text-white">25 ta</strong>
          </span>
        </div>
      {/if}
    </div>

    <!-- 4. REWARD CELEBRATION MODAL OVERLAY -->
    {#if showResultModal && pickResult}
      <!-- svelte-ignore a11y-click-events-have-key-events -->
      <!-- svelte-ignore a11y-no-static-element-interactions -->
      <div 
        class="fixed inset-0 z-[120] flex items-center justify-center p-3 animate-fadeIn cursor-pointer"
        role="dialog"
        aria-modal="true"
        tabindex="-1"
        style="background-color: rgba(5, 8, 17, 0.98) !important; -webkit-backdrop-filter: blur(8px); backdrop-filter: blur(8px); -webkit-tap-highlight-color: transparent;"
        on:click|self={dismissResultModal}
      >
        <!-- Canvas for golden sparks / confetti -->
        <canvas bind:this={canvasConfettiEl} class="absolute inset-0 pointer-events-none z-10" style="transform: translateZ(0); will-change: transform;"></canvas>

        <div class="relative z-20 w-full max-w-xs sm:max-w-sm rounded-2xl p-4 sm:p-5 text-center flex flex-col items-center border shadow-2xl transition-all max-h-[92dvh] overflow-y-auto
          {pickResult.is_gold_jackpot 
            ? 'bg-gradient-to-b from-[#1c1404] via-[#0b0802] to-[#050811] border-amber-400 shadow-[0_0_40px_rgba(251,191,36,0.6)]' 
            : 'bg-gradient-to-b from-slate-900 via-[#070b14] to-[#050811] border-slate-700 shadow-[0_0_25px_rgba(0,0,0,0.8)]'}">

          <!-- Close (X) button: closes the whole session and returns to collection -->
          <button
            type="button"
            on:click={handleClose}
            class="absolute top-2.5 right-2.5 w-7 h-7 rounded-full bg-slate-800/90 hover:bg-slate-700 text-slate-300 hover:text-white flex items-center justify-center border border-slate-600/80 cursor-pointer transition-colors shadow-md"
            title="Yopish va orqaga qaytish"
          >
            <span class="material-symbols-outlined text-sm">close</span>
          </button>

          <!-- Grand Gold Card Jackpot Banner -->
          {#if pickResult.is_gold_jackpot}
            <div class="w-10 h-10 rounded-full bg-gradient-to-tr from-amber-500 to-yellow-200 border-2 border-amber-300 flex items-center justify-center shadow-[0_0_20px_rgba(251,191,36,0.8)] animate-bounce mb-1">
              <span class="material-symbols-outlined text-slate-950 text-xl font-black">workspace_premium</span>
            </div>
            
            <span class="px-2 py-0.5 rounded-full bg-amber-400 text-slate-950 font-mono text-[8.5px] font-black uppercase tracking-widest shadow-md">
              👑 GRAND JACKPOT YUTUG'I!
            </span>
            
            <h2 class="font-headline text-base sm:text-lg font-black uppercase text-amber-300 mt-1 drop-shadow-[0_0_12px_rgba(251,191,36,0.8)]">
              TABRIKLAYMIZ! OLTIN KARTA!
            </h2>
          {:else}
            <span class="px-2 py-0.5 rounded-full bg-emerald-500/20 border border-emerald-400 text-emerald-300 font-mono text-[8.5px] font-black uppercase tracking-widest">
              ✨ YANGI KARTA QO'SHILDI
            </span>
            <h2 class="font-headline text-sm sm:text-base font-black uppercase text-white mt-1">
              {getCardLocalizedName(pickResult.picked_card, $currentLang)}
            </h2>
          {/if}

          <!-- 3D Card Display (Scaled to fit mobile screen effortlessly) -->
          <div class="my-2 transform scale-90 sm:scale-100 flex items-center justify-center">
            <PubgCard3D
              card={pickResult.picked_card}
              isFlipped={true}
              isGrayscale={false}
              stars={pickResult.picked_card?.stars || 1}
              size="md"
              interactive={true}
            />
          </div>

          <!-- Star Upgrade Indicator -->
          <div class="px-2.5 py-1 rounded-lg bg-slate-950/80 border border-slate-800 flex items-center justify-center gap-1.5 mb-2">
            <span class="font-mono text-[9px] text-slate-400 uppercase">Reyting darajasi:</span>
            <div class="flex items-center gap-0.5">
              {#each Array(Math.min(5, pickResult.picked_card?.stars || 1)) as _}
                <span class="text-amber-400 text-xs drop-shadow-[0_0_4px_#eab308]">★</span>
              {/each}
              {#if (pickResult.picked_card?.stars || 1) > 5}
                <span class="font-mono text-[9px] font-black text-amber-300">+{pickResult.picked_card.stars - 5}</span>
              {/if}
            </div>
          </div>

          <!-- Grand Prize Reward Box (if Gold) -->
          {#if pickResult.is_gold_jackpot && pickResult.grand_prize}
            <div class="w-full p-2 rounded-lg bg-amber-950/70 border border-amber-400/80 shadow-inner flex flex-col gap-0.5 mb-2">
              <span class="font-mono text-[8.5px] uppercase font-bold text-amber-200">MAXSUS SOVG'ANGIZ:</span>
              <div class="flex items-center justify-center gap-2">
                <span class="font-headline text-sm font-black text-amber-300 flex items-center gap-1">
                  🪙 +50,000 FXC
                </span>
                <span class="text-slate-400">•</span>
                <span class="font-headline text-sm font-black text-yellow-200 flex items-center gap-1">
                  👑 VIP STATUS
                </span>
              </div>
            </div>
          {/if}

          <!-- Action Buttons -->
          <div class="w-full flex flex-col gap-1.5 mt-0.5">
            <!-- 1. Primary Action: Sahifani Yopish va Kolleksiyaga Qaytish -->
            <button
              type="button"
              on:click={handleClose}
              class="w-full py-2.5 rounded-lg bg-gradient-to-r from-cyan-600 via-blue-600 to-cyan-600 hover:from-cyan-500 hover:to-blue-500 text-white font-headline text-xs font-black uppercase tracking-wider shadow-[0_0_20px_rgba(6,182,212,0.6)] transition-all active:scale-[0.98] cursor-pointer flex items-center justify-center gap-1.5 border border-cyan-400/50"
            >
              <span class="material-symbols-outlined text-sm">arrow_back</span>
              <span>SAHIFANI YOPISH (KOLLEKSIYAGA QAYTISH)</span>
            </button>

            <!-- 2. Secondary Action: Barcha 25 ta kartani ko'rish (kartalarni ochiq ko'rsatadi) -->
            <button
              type="button"
              on:click={dismissResultModal}
              class="w-full py-2 rounded-lg bg-slate-800/90 hover:bg-slate-700 text-slate-300 border border-slate-700 font-headline text-[10px] font-bold uppercase tracking-wider transition-all active:scale-[0.98] cursor-pointer"
            >
              👁 BARCHA 25 TA KARTANI KO'RISH
            </button>
          </div>
        </div>
      </div>
    {/if}
  </div>
{/if}
