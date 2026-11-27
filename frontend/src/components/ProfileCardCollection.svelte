<script>
  import { triggerHaptic as audioTriggerHaptic } from '../stores/audioStore';
  import { onMount, onDestroy } from 'svelte';
  import {
    CARDS_CATALOG,
    allCardsCatalog,
    totalCardsCount,
    unlockedCardIds,
    unlockedCardLevels,
    activeCardId,
    activeCardData,
    activeCardProgressRatio,
    TOTAL_CARDS,
    getCardLocalizedName,
    getCardLocalizedSubtitle,
    getCardStarsCount,
    initCardStore,
    goldRewardConfig
  } from '../stores/cardStore.js';
  import PubgCard3D from './PubgCard3D.svelte';
  import { t, currentLang } from '../stores/i18nStore.js';
  import { navigateTo, isGenericModalOpen } from '../stores/navStore.js';

  // Reactive state derived from card stores
  $: unlockedSet = new Set($unlockedCardIds || []);
  $: allCards = $allCardsCatalog && $allCardsCatalog.length > 0 ? $allCardsCatalog : CARDS_CATALOG;
  $: effectiveTotalCards = $totalCardsCount || allCards.length || TOTAL_CARDS;
  $: myCards = (() => {
    const list = [];
    const seen = new Set();
    for (const c of (allCards || [])) {
      if (!c || c.id === undefined || c.id === null) continue;
      const cid = Number(c.id);
      if (seen.has(cid)) continue;
      if (unlockedSet.has(cid) || $activeCardId === cid) {
        seen.add(cid);
        list.push(c);
      }
    }
    return list;
  })();
  $: hasCards = myCards.length > 0;
  $: unlockedCount = ($unlockedCardIds || []).length;

  // 3D Inspection Modal state
  let inspectModalOpen = false;
  let inspectedCard = null;
  let inspectedIsGrayscale = false;
  let inspectedLevel = 1;

  function triggerHaptic(type = 'light') {
    audioTriggerHaptic(type);
  }

  function openInspectModal(card) {
    if (!card) return;
    triggerHaptic('light');
    inspectedCard = card;
    const isUnlocked = unlockedSet.has(card.id);
    inspectedIsGrayscale = !isUnlocked && $activeCardId === card.id;
    inspectedLevel = isUnlocked ? (($unlockedCardLevels || {})[card.id] || 1) : 1;
    inspectModalOpen = true;
    isGenericModalOpen.set(true);
  }

  function closeInspectModal() {
    triggerHaptic('light');
    inspectModalOpen = false;
    inspectedCard = null;
    isGenericModalOpen.set(false);
  }

  function handleGoToSpin() {
    triggerHaptic('medium');
    closeInspectModal();
    navigateTo('spin');
  }

  onMount(() => {
    initCardStore();
  });

  onDestroy(() => {
    isGenericModalOpen.set(false);
  });
</script>

<div class="flex flex-col gap-2.5 w-full profile-collection-section">
  <!-- 1. SECTION HEADER ROW -->
  <div class="flex items-center justify-between px-1">
    <div class="flex items-center gap-1.5 min-w-0">
      <span class="material-symbols-outlined text-[18px] text-cyber-cyan cyber-text-glow-cyan">
        style
      </span>
      <h2 class="font-headline text-xs sm:text-sm text-white uppercase font-black tracking-wider cyber-text-glow-cyan truncate">
        {$t('my_collection') || 'MENING KOLLEKSIYAM'}
      </h2>
    </div>

    <div class="flex items-center gap-2 flex-shrink-0">
      <!-- Unlocked Counter Badge -->
      <span class="font-telemetry text-[10px] text-emerald-300 bg-emerald-950/70 border border-emerald-500/50 px-2 py-0.5 font-black chamfer-cut-sm shadow-[0_0_8px_rgba(16,185,129,0.25)] flex items-center gap-1">
        <span class="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse"></span>
        <span>{unlockedCount} / {effectiveTotalCards}</span>
        <span class="hidden sm:inline">{$t('unlocked') || 'OCHILGAN'}</span>
      </span>

      <!-- Direct Link to Omad / Spin Cards Vault -->
      <button
        type="button"
        on:click={handleGoToSpin}
        class="font-telemetry text-[10px] text-cyan-300 hover:text-white bg-cyan-950/60 hover:bg-cyan-900/80 border border-cyan-500/50 hover:border-cyan-400 px-2 py-0.5 font-bold chamfer-cut-sm transition-all duration-200 active:scale-95 flex items-center gap-0.5 shadow-[0_0_8px_rgba(0,240,255,0.2)]"
        title="Barcha kartalarni ko'rish"
      >
        <span>{$t('view_all_cards') || 'Barchasi →'}</span>
      </button>
    </div>
  </div>

  <!-- 2. CARDS DISPLAY: GRID OR EMPTY STATE -->
  {#if hasCards}
    <div class="profile-cards-grid">
      {#each myCards as card, idx (card?.id ? `${card.id}_${idx}` : idx)}
        {@const isUnlocked = unlockedSet.has(card.id)}
        {@const isCurrentActive = $activeCardId === card.id}
        {@const cardLvl = isUnlocked ? (($unlockedCardLevels || {})[card.id] || 1) : 1}
        <button
          type="button"
          class="profile-card-item {isUnlocked ? 'is-unlocked-item' : 'is-active-item'}"
          on:click={() => openInspectModal(card)}
          aria-label="{getCardLocalizedName(card, $currentLang)} - {isUnlocked ? 'Ochilgan' : 'Faol'}"
        >
          <!-- Top rarity accent bar -->
          <div
            class="card-item-top-stripe"
            style="background: {card.accentHex || '#4ADE80'}; box-shadow: 0 0 6px {card.accentHex || '#4ADE80'};"
          ></div>

          <!-- 3D Card Miniature -->
          <div class="profile-card-thumb-wrapper pointer-events-none">
            <PubgCard3D
              {card}
              isFlipped={true}
              isGrayscale={!isUnlocked && isCurrentActive}
              stars={getCardStarsCount(card.id)}
              unlockProgress={isUnlocked ? 1 : ($activeCardProgressRatio || 0.5)}
              level={cardLvl}
              size="sm"
              interactive={false}
            />
          </div>

          <!-- Card Caption -->
          <div class="profile-card-caption">
            <span class="card-name-text">
              {getCardLocalizedName(card, $currentLang)}
            </span>
            <span class="card-status-badge {isUnlocked ? 'is-unlocked' : 'is-active'}">
              {#if isUnlocked}
                ★{getCardStarsCount(card.id)} • {card.id === 20 ? '👑 GOLD' : (getCardStarsCount(card.id) + 'x ' + ($t('unlocked') || 'OCHILGAN'))}
              {:else}
                ⚡ {$t('grayscale_status') || 'KULRANG'}
              {/if}
            </span>
          </div>
        </button>
      {/each}
    </div>
  {:else}
    <!-- Empty State: Player has no unlocked cards yet -->
    <div class="cyber-card p-5 border-2 border-dashed border-cyber-cyan/35 shadow-[0_0_16px_rgba(0,240,255,0.12)] chamfer-cut flex flex-col items-center text-center gap-3 bg-cyber-void/80 relative overflow-hidden">
      <!-- Background Cyber Grid Flare -->
      <div class="absolute inset-0 bg-gradient-to-b from-cyan-500/5 via-transparent to-transparent pointer-events-none"></div>

      <!-- Icon Medallion -->
      <div class="w-14 h-14 rounded-full bg-cyber-surface/90 border-2 border-cyber-cyan/40 flex items-center justify-center shadow-[0_0_14px_rgba(0,240,255,0.25)] text-cyber-cyan relative">
        <span class="material-symbols-outlined text-[28px] animate-pulse">style</span>
      </div>

      <!-- Text Details -->
      <div class="flex flex-col gap-1 max-w-xs z-10">
        <h3 class="font-headline text-sm font-black text-white tracking-wide uppercase">
          {$t('my_cards_empty_title') || "Hozircha kartalaringiz yo'q"}
        </h3>
        <p class="font-telemetry text-xs text-slate-300 leading-relaxed">
          {$t('profile_no_cards_desc') || "Omad sahifasidagi 3D kartalarni chiylang va o'z kolleksiyangizni to'plang!"}
        </p>
      </div>

      <!-- Action Button -->
      <button
        type="button"
        on:click={handleGoToSpin}
        class="cta-arena-btn font-telemetry text-xs font-black tracking-wider uppercase px-4 py-2 chamfer-cut-sm shadow-[0_0_12px_rgba(0,240,255,0.35)] transition-all duration-200 active:scale-95 z-10 flex items-center gap-1.5"
      >
        <span class="material-symbols-outlined text-[16px]">casino</span>
        <span>{$t('open_cards_arena') || "KARTALAR ARENASIGA O'TISH →"}</span>
      </button>
    </div>
  {/if}
</div>

<!-- ==================================================================== -->
<!-- 3D FULL CARD INSPECTION MODAL                                       -->
<!-- ==================================================================== -->
{#if inspectModalOpen && inspectedCard}
  <!-- svelte-ignore a11y-click-events-have-key-events -->
  <!-- svelte-ignore a11y-no-static-element-interactions -->
  <div class="card-modal-backdrop" on:click|self={closeInspectModal}>
    <div class="card-modal-sheet inspect-sheet chamfer-cut">
      <!-- Modal Top Bar -->
      <div class="modal-top-bar">
        <span class="modal-kicker">
          {inspectedIsGrayscale
            ? ($t('inspect_modal_locked_kicker') || '🔒 KULRANG KARTA TEKSHIRUVI')
            : ($t('inspect_modal_unlocked_kicker') || '🃏 3D KARTA KOLLEKSIYASI')}
        </span>
        <button
          type="button"
          class="modal-close-x"
          on:click={closeInspectModal}
          aria-label="Yopish"
        >
          ✕
        </button>
      </div>

      <!-- 3D Interactive Card Showcase -->
      <div class="modal-3d-showcase">
        <PubgCard3D
          card={inspectedCard}
          isFlipped={true}
          isGrayscale={inspectedIsGrayscale}
          stars={getCardStarsCount(inspectedCard.id)}
          unlockProgress={inspectedIsGrayscale ? ($activeCardProgressRatio || 0.5) : 1}
          level={inspectedLevel}
          size="lg"
          showFlipButton={true}
          interactive={true}
        />
      </div>

      <!-- Card Metadata & Stats -->
      <div class="modal-card-meta">
        <div class="modal-badges">
          <span class="spot-rarity-badge" data-rarity={inspectedCard.rarity}>
            {#if inspectedCard.rarity === 'gold'}
              🟡 GOLD
            {:else if inspectedCard.rarity === 'epic'}
              🔴 {$t('rarity_epic') || 'EPIK'}
            {:else if inspectedCard.rarity === 'mythic'}
              💜 {$t('rarity_mythic') || 'MIFIK'}
            {:else}
              🟢 {$t('rarity_standard') || 'STANDART'}
            {/if}
          </span>
          <span class="spot-code-badge">{inspectedCard.code}</span>
          <span class="spot-lvl-badge">LVL {inspectedLevel}</span>
          {#if unlockedSet.has(inspectedCard.id)}
            <span class="spot-stars-badge" style="background: rgba(28, 20, 4, 0.85); border: 1px solid rgba(250, 204, 21, 0.7); color: #facc15; padding: 2px 7px; border-radius: 4px; font-weight: 800; font-size: 10px;">
              ★ {getCardStarsCount(inspectedCard.id)} {$t('stars_unit') || 'Yulduz'} ({getCardStarsCount(inspectedCard.id)}x)
            </span>
          {/if}
        </div>

        <h3 class="modal-card-title">
          {getCardLocalizedName(inspectedCard, $currentLang)}
        </h3>
        <p class="modal-card-sub">
          {getCardLocalizedSubtitle(inspectedCard, $currentLang)}
        </p>

        <!-- Gold Card Tournament Prize or Collection Info Banner -->
        {#if inspectedCard.rarity === 'gold' || inspectedCard.id === ($goldRewardConfig?.card_id || 20)}
          <div class="my-2 p-2 rounded-xl bg-amber-500/15 border border-amber-500/50 flex items-center gap-2">
            <span class="text-base shrink-0">👑</span>
            <div class="text-left min-w-0">
              <div class="text-[10px] font-headline font-black text-amber-300 uppercase tracking-wide truncate">
                ASOSIY MUSOBAQA SOVRINI:
              </div>
              <div class="text-[9px] font-mono text-slate-200">
                {($goldRewardConfig?.extra_note || '50 000 FX Coins + VIP Maqomi')}
              </div>
            </div>
          </div>
        {:else}
          <div class="my-2 p-1.5 rounded-xl bg-slate-800/60 border border-slate-700/60 flex items-center gap-2">
            <span class="text-xs shrink-0">🎴</span>
            <div class="text-left min-w-0">
              <div class="text-[9.5px] font-headline font-bold text-slate-300">
                KOLLEKSIYA KARTASI
              </div>
              <div class="text-[8px] font-mono text-slate-400">
                Kolleksiya sifatida yig'ing. Vaqti kelganda ajoyib yangiliklar sizni kutmoqda!
              </div>
            </div>
          </div>
        {/if}

        <!-- Stats Row -->
        {#if inspectedCard.stats}
          <div class="inspect-stats-row">
            <div class="stat-pill">
              <span class="s-lbl">{$t('stat_atk') || 'HUJUM (ATK)'}</span>
              <span class="s-val">{inspectedCard.stats.atk}</span>
            </div>
            <div class="stat-pill">
              <span class="s-lbl">{$t('stat_def') || 'HIMOYA (DEF)'}</span>
              <span class="s-val">{inspectedCard.stats.def}</span>
            </div>
            <div class="stat-pill">
              <span class="s-lbl">{$t('stat_spd') || 'TEZLIK (SPD)'}</span>
              <span class="s-val">{inspectedCard.stats.spd}</span>
            </div>
          </div>
        {/if}

        <p class="inspect-tip">
          💡 {$t('inspect_tip_text') || "Kartani barmoq bilan 3D burchak ostida aylantiring yoki 'ORQA TOMON (FX)' tugmasi orqali oltin muhrini ko'ring."}
        </p>

        <!-- Action / Close Buttons -->
        {#if inspectedIsGrayscale}
          <button
            type="button"
            class="cta-arena-btn w-full py-2.5 text-xs font-black uppercase tracking-wider chamfer-cut-sm flex items-center justify-center gap-1.5"
            on:click={handleGoToSpin}
          >
            <span class="material-symbols-outlined text-[16px]">monetization_on</span>
            <span>{$t('inspect_open_in_arena_btn') || '🪙 FX COIN ARENADA OCHISH'}</span>
          </button>
        {:else}
          <button
            type="button"
            class="modal-secondary-btn chamfer-cut-sm"
            on:click={closeInspectModal}
          >
            {$t('inspect_close_btn') || 'Tushunarli ✓'}
          </button>
        {/if}
      </div>
    </div>
  </div>
{/if}

<style>
  /* ==========================================================================
     1. PROFILE CARDS GRID LAYOUT
     ========================================================================== */
  .profile-cards-grid {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 8px;
    width: 100%;
  }

  @media (max-width: 330px) {
    .profile-cards-grid {
      grid-template-columns: repeat(2, 1fr);
    }
  }

  /* Profile Card Item Button */
  .profile-card-item {
    position: relative;
    display: flex;
    flex-direction: column;
    align-items: center;
    padding: 8px 4px 6px;
    background: radial-gradient(circle at 50% 20%, rgba(15, 23, 42, 0.95), rgba(7, 10, 19, 0.98));
    border: 1px solid rgba(0, 240, 255, 0.28);
    border-radius: 12px;
    cursor: pointer;
    overflow: hidden;
    transition: transform 0.2s cubic-bezier(0.2, 0.8, 0.2, 1), border-color 0.2s ease, box-shadow 0.2s ease;
    text-align: center;
  }

  .profile-card-item:hover,
  .profile-card-item:focus-visible {
    transform: translateY(-2px);
    border-color: rgba(0, 240, 255, 0.6);
    box-shadow: 0 4px 14px rgba(0, 240, 255, 0.25);
    outline: none;
  }

  .profile-card-item:active {
    transform: scale(0.97);
  }

  .profile-card-item.is-unlocked-item {
    border-color: rgba(74, 222, 128, 0.35);
  }

  .profile-card-item.is-unlocked-item:hover {
    border-color: rgba(74, 222, 128, 0.7);
    box-shadow: 0 4px 14px rgba(74, 222, 128, 0.25);
  }

  .profile-card-item.is-active-item {
    border-color: rgba(0, 240, 255, 0.45);
    animation: activeBorderPulse 2.4s ease-in-out infinite;
  }

  @keyframes activeBorderPulse {
    0%, 100% {
      border-color: rgba(0, 240, 255, 0.45);
      box-shadow: 0 0 10px rgba(0, 240, 255, 0.2);
    }
    50% {
      border-color: rgba(250, 204, 21, 0.65);
      box-shadow: 0 0 14px rgba(250, 204, 21, 0.3);
    }
  }

  .card-item-top-stripe {
    position: absolute;
    top: 0;
    left: 0;
    right: 0;
    height: 2px;
    opacity: 0.85;
  }

  .profile-card-thumb-wrapper {
    position: relative;
    display: flex;
    align-items: center;
    justify-content: center;
    margin-bottom: 6px;
    margin-top: 2px;
    width: 100%;
    overflow: visible;
  }

  .profile-card-caption {
    width: 100%;
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 3px;
    padding: 0 2px;
  }

  .card-name-text {
    font-family: 'Rajdhani', 'Orbitron', sans-serif;
    font-size: 11px;
    font-weight: 800;
    color: #ffffff;
    line-height: 1.15;
    letter-spacing: 0.02em;
    width: 100%;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .card-status-badge {
    font-family: 'Share Tech Mono', 'Rajdhani', monospace;
    font-size: 8px;
    font-weight: 900;
    letter-spacing: 0.04em;
    padding: 1.5px 6px;
    border-radius: 4px;
    text-transform: uppercase;
    width: 100%;
    max-width: 90px;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .card-status-badge.is-unlocked {
    background: rgba(6, 78, 59, 0.8);
    border: 1px solid rgba(52, 211, 153, 0.5);
    color: #6ee7b7;
    box-shadow: 0 0 6px rgba(52, 211, 153, 0.2);
  }

  .card-status-badge.is-active {
    background: rgba(12, 74, 110, 0.85);
    border: 1px solid rgba(56, 189, 248, 0.6);
    color: #7dd3fc;
    box-shadow: 0 0 6px rgba(56, 189, 248, 0.3);
  }

  /* CTA Arena Button */
  .cta-arena-btn {
    background: linear-gradient(135deg, #0284c7 0%, #00f0ff 100%);
    color: #030712;
    font-weight: 900;
    border: 1px solid #7dd3fc;
    box-shadow: 0 0 14px rgba(0, 240, 255, 0.4);
    cursor: pointer;
    transition: all 0.2s ease;
  }

  .cta-arena-btn:hover {
    background: linear-gradient(135deg, #0369a1 0%, #38bdf8 100%);
    box-shadow: 0 0 20px rgba(0, 240, 255, 0.6);
  }

  /* ==========================================================================
     2. 3D INSPECTION MODAL STYLES
     ========================================================================== */
  .card-modal-backdrop {
    position: fixed;
    inset: 0;
    z-index: 9999;
    background: rgba(3, 7, 18, 0.96);
    display: flex;
    align-items: flex-start;
    justify-content: center;
    overflow-y: auto;
    -webkit-overflow-scrolling: touch;
    touch-action: pan-y;
    padding: 16px 12px calc(var(--safe-bottom, 16px) + 36px) 12px;
    animation: fadeInBackdrop 0.22s ease-out;
  }

  @keyframes fadeInBackdrop {
    from { opacity: 0; }
    to { opacity: 1; }
  }

  .card-modal-sheet {
    position: relative;
    width: 100%;
    max-width: 390px;
    margin: auto 0;
    border-radius: 20px;
    background: radial-gradient(circle at 50% 15%, rgba(30, 41, 59, 0.96), rgba(7, 10, 19, 0.99));
    border: 2px solid rgba(0, 240, 255, 0.45);
    padding: 16px 16px 28px 16px;
    display: flex;
    flex-direction: column;
    align-items: center;
    box-shadow: 0 25px 60px rgba(0, 0, 0, 0.95), 0 0 24px rgba(0, 240, 255, 0.25);
    touch-action: pan-y;
    animation: scaleUpSheet 0.25s cubic-bezier(0.16, 1, 0.3, 1);
  }

  @keyframes scaleUpSheet {
    from { transform: scale(0.92); opacity: 0; }
    to { transform: scale(1); opacity: 1; }
  }

  .modal-top-bar {
    width: 100%;
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 8px;
    z-index: 2;
  }

  .modal-kicker {
    font-family: 'Share Tech Mono', 'Rajdhani', monospace;
    font-size: 11px;
    font-weight: 900;
    letter-spacing: 0.08em;
    color: #fde047;
    text-shadow: 0 0 8px rgba(250, 204, 21, 0.4);
  }

  .modal-close-x {
    width: 30px;
    height: 30px;
    border-radius: 50%;
    background: rgba(255, 255, 255, 0.08);
    border: 1px solid rgba(255, 255, 255, 0.2);
    color: #e2e8f0;
    font-size: 13px;
    font-weight: 800;
    cursor: pointer;
    display: flex;
    align-items: center;
    justify-content: center;
    transition: background 0.15s ease, transform 0.15s ease;
  }

  .modal-close-x:hover {
    background: rgba(255, 255, 255, 0.18);
    transform: scale(1.08);
  }

  .modal-3d-showcase {
    position: relative;
    z-index: 2;
    margin: 4px 0 12px;
    display: flex;
    justify-content: center;
  }

  .modal-card-meta {
    width: 100%;
    text-align: center;
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 8px;
    z-index: 2;
  }

  .modal-badges {
    display: flex;
    justify-content: center;
    gap: 6px;
    flex-wrap: wrap;
  }

  .spot-rarity-badge {
    padding: 3px 9px;
    border-radius: 7px;
    font-family: 'Share Tech Mono', monospace;
    font-size: 10px;
    font-weight: 900;
    letter-spacing: 0.08em;
  }

  .spot-rarity-badge[data-rarity='standard'] {
    background: rgba(74, 222, 128, 0.18);
    border: 1px solid rgba(74, 222, 128, 0.55);
    color: #86efac;
    box-shadow: 0 0 8px rgba(74, 222, 128, 0.25);
  }

  .spot-rarity-badge[data-rarity='mythic'] {
    background: rgba(168, 85, 247, 0.22);
    border: 1px solid rgba(168, 85, 247, 0.65);
    color: #e9d5ff;
    box-shadow: 0 0 8px rgba(168, 85, 247, 0.3);
  }

  .spot-rarity-badge[data-rarity='gold'] {
    background: rgba(250, 204, 21, 0.22);
    border: 1px solid rgba(250, 204, 21, 0.7);
    color: #fef08a;
    box-shadow: 0 0 12px rgba(250, 204, 21, 0.45);
  }

  .spot-rarity-badge[data-rarity='epic'] {
    background: rgba(255, 30, 86, 0.25);
    border: 1px solid rgba(255, 30, 86, 0.7);
    color: #fda4af;
    box-shadow: 0 0 8px rgba(255, 30, 86, 0.35);
  }

  .spot-code-badge,
  .spot-lvl-badge {
    padding: 3px 8px;
    border-radius: 7px;
    background: rgba(15, 23, 42, 0.85);
    border: 1px solid rgba(148, 163, 184, 0.25);
    font-family: 'Share Tech Mono', monospace;
    font-size: 10px;
    font-weight: 800;
    color: #cbd5e1;
  }

  .modal-card-title {
    font-family: 'Rajdhani', 'Orbitron', sans-serif;
    font-size: 19px;
    font-weight: 900;
    color: #ffffff;
    margin: 2px 0 0;
    letter-spacing: 0.04em;
  }

  .modal-card-sub {
    font-family: 'Rajdhani', sans-serif;
    font-size: 11.5px;
    color: #94a3b8;
    margin: -4px 0 2px;
    letter-spacing: 0.02em;
  }

  .inspect-stats-row {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 8px;
    width: 100%;
    margin: 4px 0;
  }

  .stat-pill {
    display: flex;
    flex-direction: column;
    padding: 7px 6px;
    border-radius: 10px;
    background: rgba(15, 23, 42, 0.9);
    border: 1px solid rgba(148, 163, 184, 0.2);
  }

  .s-lbl {
    font-family: 'Share Tech Mono', monospace;
    font-size: 9px;
    font-weight: 800;
    color: #94a3b8;
  }

  .s-val {
    font-family: 'Share Tech Mono', monospace;
    font-size: 15px;
    font-weight: 900;
    color: #facc15;
    text-shadow: 0 0 6px rgba(250, 204, 21, 0.35);
  }

  .inspect-tip {
    font-family: 'Rajdhani', sans-serif;
    font-size: 11px;
    color: #94a3b8;
    line-height: 1.4;
    margin: 0 0 4px;
  }

  .modal-secondary-btn {
    width: 100%;
    padding: 12px 16px;
    margin-top: 6px;
    border-radius: 10px;
    background: rgba(30, 41, 59, 0.85);
    border: 1px solid rgba(148, 163, 184, 0.3);
    color: #f1f5f9;
    font-family: 'Share Tech Mono', monospace;
    font-size: 13px;
    font-weight: 800;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    cursor: pointer;
    transition: background 0.15s ease, border-color 0.15s ease;
  }

  .modal-secondary-btn:hover {
    background: rgba(51, 65, 85, 0.9);
    border-color: rgba(203, 213, 225, 0.5);
  }
</style>
