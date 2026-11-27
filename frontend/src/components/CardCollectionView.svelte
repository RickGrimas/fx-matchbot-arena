<script>
  import { onMount, onDestroy, createEventDispatcher } from 'svelte';
  import {
    CARDS_CATALOG,
    allCardsCatalog,
    totalCardsCount,
    RARITY_CONFIG,
    TOTAL_CARDS,
    unlockedCardIds,
    unlockedCardLevels,
    currentCardLevel,
    justUnlockedCard,
    clearJustUnlockedCard,
    initCardStore,
    getCardLocalizedName,
    getCardLocalizedSubtitle,
    cardPicksAvailable,
    cardTapCountdown,
    getCardStarsCount,
    resetCardsCollection,
    goldRewardConfig
  } from '../stores/cardStore.js';
  import PubgCard3D from './PubgCard3D.svelte';
  import MysteryCardGridModal from './MysteryCardGridModal.svelte';
  import { activeSpinSubView } from '../stores/spinStore';
  import { isGenericModalOpen } from '../stores/navStore';
  import { coinsBalance } from '../stores/coinStore';
  import { t, currentLang } from '../stores/i18nStore.js';
  import { playSfx, triggerHaptic as centralTriggerHaptic } from '../stores/audioStore';

  const dispatch = createEventDispatcher();

  let isMysteryModalOpen = false;
  let activeVaultTab = 'all'; // 'all' | 'my_cards'

  // Full-Screen 3D Card Inspection Modal state
  let inspectModalOpen = false;
  let inspectedCard = null;
  let inspectedLevel = 1;

  // Locked Card Interactive HUD Toast Notification
  let lockedCardToastMsg = '';
  let lockedCardToastTimer = null;

  function showLockedCardToast(msg) {
    lockedCardToastMsg = msg;
    if (lockedCardToastTimer) clearTimeout(lockedCardToastTimer);
    lockedCardToastTimer = setTimeout(() => {
      lockedCardToastMsg = '';
    }, 3200);
  }

  function triggerHaptic(type = 'light') {
    centralTriggerHaptic(type);
  }

  // Vault cards & collection state
  $: unlockedSet = new Set($unlockedCardIds || []);
  $: allCards = $allCardsCatalog && $allCardsCatalog.length > 0 ? $allCardsCatalog : CARDS_CATALOG;
  $: effectiveTotalCards = $totalCardsCount || allCards.length || TOTAL_CARDS;

  $: vaultCards = (() => {
    const list = activeVaultTab === 'my_cards'
      ? (allCards || []).filter((c) => c && c.id && unlockedSet.has(c.id))
      : (allCards || []).filter((c) => c && c.id);
    const seen = new Set();
    const deduped = [];
    for (const c of list) {
      if (!seen.has(c.id)) {
        seen.add(c.id);
        deduped.push(c);
      }
    }
    return deduped;
  })();

  $: myCardsCount = (allCards || []).filter(
    (c) => c && c.id && unlockedSet.has(c.id)
  ).length;

  function handleGoToTapper() {
    playSfx('tap');
    triggerHaptic('medium');
    inspectModalOpen = false;
    if ($justUnlockedCard) {
      clearJustUnlockedCard();
    }
    activeSpinSubView.set('tapper');
    dispatch('goToTapper');
  }

  function handleVaultCardClick(card) {
    const isUnlocked = unlockedSet.has(card.id);

    if (isUnlocked) {
      playSfx('card_flip');
      triggerHaptic('light');
      inspectedCard = card;
      inspectedLevel = $unlockedCardLevels[card.id] || 1;
      inspectModalOpen = true;
      isGenericModalOpen.set(true);
      return;
    }

    // Locked / Unrevealed card clicked
    triggerHaptic('warning');

    if ($cardPicksAvailable > 0) {
      // If player has picks ready, immediately open the Mystery Pick Grid!
      playSfx('modal_open');
      isMysteryModalOpen = true;
    } else if (($coinsBalance || 0) >= 1000) {
      // Player has 1,000+ coins in wallet! Directly open the Mystery Pick Grid!
      playSfx('modal_open');
      isMysteryModalOpen = true;
    } else {
      playSfx('error');
      showLockedCardToast(
        $currentLang === 'ru'
          ? `🔒 Карта не открыта! Нужно 1,000 монет или нажимайте монету (у вас: ${$coinsBalance}).`
          : $currentLang === 'en'
          ? `🔒 Card locked! Need 1,000 coins or tap the coin (you have: ${$coinsBalance}).`
          : `🔒 Ushbu karta hali ochilmagan! Kamida 1,000 coin yoki tanga bosish kerak (sizda: ${$coinsBalance} coin).`
      );
    }
  }

  function closeInspectModal() {
    playSfx('modal_close');
    triggerHaptic('light');
    inspectModalOpen = false;
    isGenericModalOpen.set(false);
  }

  function createMaskedLockedCard(card) {
    return {
      id: card.id,
      code: 'FX',
      rarity: 'standard',
      name_uz: 'FX',
      name: {
        uz: 'FX',
        ru: 'FX',
        en: 'FX'
      },
      title_uz: '',
      subtitle: {
        uz: '',
        ru: '',
        en: ''
      },
      weaponTag: '',
      hasCustomImage: false,
      image: '',
      stats: { atk: '???', def: '???', spd: '???' }
    };
  }

  function handleVisibilityChange() {
    if (typeof document !== 'undefined' && !document.hidden) {
      initCardStore();
    }
  }

  onMount(() => {
    initCardStore();
    if (typeof document !== 'undefined') {
      document.addEventListener('visibilitychange', handleVisibilityChange);
    }
  });

  onDestroy(() => {
    isGenericModalOpen.set(false);
    if (lockedCardToastTimer) clearTimeout(lockedCardToastTimer);
    if (typeof document !== 'undefined') {
      document.removeEventListener('visibilitychange', handleVisibilityChange);
    }
  });
</script>

<div class="card-collection-root">
  <!-- ==================================================================== -->
  <!-- TOP TACTICAL TELEMETRY HEADER                                        -->
  <!-- ==================================================================== -->
  <header class="telemetry-header-card">
    <div class="telemetry-top-row">
      <div class="telemetry-brand">
        <span class="telemetry-live-dot"></span>
        <span class="telemetry-tag">FX TACTICAL CARD VAULT // 3D ARENA</span>
      </div>
      <div class="telemetry-level-pill">
        <span class="lvl-icon">⚡</span>
        <span>{$t('level_label') || 'Bosqich'}: <strong>LVL {$currentCardLevel} / {effectiveTotalCards}</strong></span>
      </div>
    </div>

    <div class="telemetry-main-stats">
      <div class="collection-count-box">
        <span class="count-label">{$t('unlocked_label') || 'Ochilgan'}:</span>
        <span class="count-val">{$unlockedCardIds.length} / {effectiveTotalCards}</span>
      </div>

      <div class="collection-overall-bar">
        <div
          class="collection-overall-fill"
          style="width: {Math.round(($unlockedCardIds.length / effectiveTotalCards) * 100)}%"
        ></div>
      </div>
    </div>
  </header>

  <!-- Optional Newly Unlocked Card Banner (from $justUnlockedCard store) -->
  {#if $justUnlockedCard}
    <div class="just-unlocked-banner">
      <div class="jub-left">
        <span class="jub-badge">🎉 {$t('card_unlocked_notification') || 'YANGI OCHILGAN KARTA!'}</span>
        <h4 class="jub-title">
          {getCardLocalizedName($justUnlockedCard, $currentLang)} — LVL {$justUnlockedCard.level || 1}
        </h4>
        <p class="jub-sub">{$t('card_unlocked_sub') || "Karta to'liq rangga kirdi va kolleksiyangizga qo'shildi!"}</p>
      </div>
      <button type="button" class="jub-close-btn" on:click={clearJustUnlockedCard}>
        {$t('got_it_btn') || 'TUSHUNARLI ✓'}
      </button>
    </div>
  {/if}

  <!-- ==================================================================== -->
  <!-- TOP OVERVIEW & MYSTERY CARD PICK HUB                                 -->
  <!-- ==================================================================== -->
  <section class="stage-one-hub p-3 sm:p-4 rounded-xl bg-gradient-to-b from-slate-900/90 to-[#070b14]/95 border border-slate-800 shadow-[0_4px_20px_rgba(0,0,0,0.6)] mb-4">
    <!-- Header Row -->
    <div class="flex items-center justify-between gap-2 mb-3">
      <div class="flex items-center gap-2 min-w-0 flex-1">
        <span class="w-2.5 h-2.5 rounded-full bg-amber-400 animate-ping flex-shrink-0"></span>
        <h2 class="font-headline text-[11px] sm:text-xs font-black uppercase tracking-wider text-white truncate">
          {$t('pubg_cards_collection_title') || '25 TA PUBG MOBILE KARTALAR KOLLEKSIYASI'}
        </h2>
      </div>

      <button
        type="button"
        on:click={async () => {
          if (confirm($t('reset_collection_confirm') || "Haqiqatan ham barcha kartalarni noldan boshlamoqchimisiz?")) {
            await resetCardsCollection();
          }
        }}
        class="text-[9px] font-mono font-bold text-slate-400 hover:text-amber-300 px-2 py-0.5 rounded bg-slate-900/80 border border-slate-800 hover:border-amber-400/40 transition-colors flex items-center gap-1 cursor-pointer flex-shrink-0"
        title="{$t('reset_collection_title') || 'Kolleksiyani noldan boshlash'}"
      >
        <span class="material-symbols-outlined text-xs">restart_alt</span>
        <span>{$t('reset_btn') || 'RESET'}</span>
      </button>
    </div>

    <!-- 3 Quick Stats Chips -->
    <div class="grid grid-cols-3 gap-2 mb-3">
      <div class="p-2 rounded bg-slate-950/80 border border-slate-800 flex flex-col items-center text-center">
        <span class="font-mono text-[8px] text-slate-400 uppercase">{$t('in_collection') || 'Kolleksiyada'}</span>
        <span class="font-headline text-xs sm:text-sm font-black text-emerald-400 mt-0.5">
          {$unlockedCardIds.length} / {effectiveTotalCards}
        </span>
      </div>

      <div class="p-2 rounded bg-slate-950/80 border border-slate-800 flex flex-col items-center text-center">
        <span class="font-mono text-[8px] text-slate-400 uppercase">{$t('ready_picks') || 'Tayyor Tanlashlar'}</span>
        <span class="font-headline text-xs sm:text-sm font-black text-amber-300 mt-0.5">
          {$cardPicksAvailable} {$t('unit_ta') || 'ta'}
        </span>
      </div>

      <div class="p-2 rounded bg-slate-950/80 border border-slate-800 flex flex-col items-center text-center">
        <span class="font-mono text-[8px] text-slate-400 uppercase">Keyingi Imkoniyat</span>
        <span class="font-headline text-xs sm:text-sm font-black text-cyan-300 mt-0.5">
          {$cardTapCountdown} coin
        </span>
      </div>
    </div>

    <!-- Hero Card Pick Action Banner -->
    {#if $cardPicksAvailable > 0}
      <div class="p-3 rounded-lg bg-gradient-to-r from-amber-500/25 via-yellow-500/15 to-amber-500/25 border-2 border-amber-400 shadow-[0_0_20px_rgba(251,191,36,0.35)] flex flex-col sm:flex-row items-center justify-between gap-3 animate-pulse">
        <div class="flex items-center gap-2.5 min-w-0 text-center sm:text-left">
          <span class="text-2xl animate-bounce flex-shrink-0">🃏</span>
          <div>
            <h3 class="font-headline text-xs sm:text-sm font-black uppercase text-amber-300">
              {$cardPicksAvailable} {$t('picks_available_title') || 'TA SIRLI KARTA OCHISH IMKONIYATI TAYYOR!'}
            </h3>
            <p class="font-mono text-[9px] text-amber-100/90 mt-0.5">
              25 ta sirli kartadan bittasini tanlang! Har 1,000 coin uchun imkoniyat beriladi (coinlaringiz kamaymaydi).
            </p>
          </div>
        </div>

        <button
          type="button"
          on:click={() => { isMysteryModalOpen = true; }}
          class="w-full sm:w-auto px-5 py-2 rounded-lg bg-gradient-to-r from-amber-500 via-yellow-400 to-amber-500 text-slate-950 font-headline text-xs font-black uppercase tracking-wider shadow-lg flex-shrink-0 hover:scale-105 active:scale-95 transition-all cursor-pointer"
        >
          {$t('pick_card_btn') || 'KARTANI TANLASH'}
        </button>
      </div>
    {:else}
      <div class="w-full p-2.5 sm:p-3 rounded-lg bg-slate-950/80 border border-slate-800 flex flex-col gap-2 overflow-hidden shadow-sm">
        <div class="flex items-center gap-2.5 min-w-0 w-full">
          <div class="w-8 h-8 rounded-lg bg-amber-500/10 border border-amber-500/30 flex items-center justify-center flex-shrink-0 text-base shadow-sm">
            🪙
          </div>
          <div class="min-w-0 flex-1">
            <span class="font-headline text-[11px] sm:text-xs font-black text-white block uppercase leading-tight truncate">
              {$t('tap_coin_to_unlock') || 'YANGI KARTA OCHISH UCHUN COIN BOSING'}
            </span>
            <span class="font-mono text-[8.5px] sm:text-[9px] text-slate-400 block truncate mt-0.5">
              Har 1,000 coin to'plaganingizda 1 ta karta ochish imkoni beriladi (keyingisiga: {$cardTapCountdown} coin qoldi)
            </span>
          </div>
        </div>

        <button
          type="button"
          on:click={handleGoToTapper}
          class="w-full py-2 px-3 rounded-lg bg-gradient-to-r from-slate-900 via-amber-950/40 to-slate-900 hover:from-amber-900/50 hover:to-slate-800 border border-amber-500/40 text-amber-300 font-headline text-[10.5px] sm:text-xs font-black uppercase tracking-wider flex items-center justify-center gap-1.5 cursor-pointer active:scale-98 transition-all shadow-[0_0_10px_rgba(251,191,36,0.15)]"
        >
          <span>COIN ARENA</span>
          <span class="material-symbols-outlined text-sm">arrow_forward</span>
        </button>
      </div>
    {/if}
  </section>

  <!-- ==================================================================== -->
  <!-- STAGE 2: 25-CARD COLLECTION VAULT                                    -->
  <!-- ==================================================================== -->
  <section class="stage-two-vault">
    <div class="vault-header">
      <div class="vault-title-row">
        <h3 class="vault-title">{$t('my_collection') || 'MENING KOLLEKSIYAM'}</h3>
        <span class="vault-counter-badge">{$unlockedCardIds.length} / {effectiveTotalCards} {$t('unlocked') || 'OCHILGAN'}</span>
      </div>

      <!-- Two Clean Mini Sub-Tabs: Barcha Kartalar vs Mening Kartalarim -->
      <div class="vault-mini-tabs" role="tablist">
        <button
          type="button"
          role="tab"
          aria-selected={activeVaultTab === 'all'}
          class="vault-mini-tab"
          class:active={activeVaultTab === 'all'}
          on:click={() => {
            if (activeVaultTab !== 'all') playSfx('tab_switch');
            triggerHaptic('selection');
            activeVaultTab = 'all';
          }}
        >
          <span class="mini-tab-icon">🃏</span>
          <span>{$t('tab_all_cards') || 'BARCHA KARTALAR'} ({effectiveTotalCards})</span>
        </button>

        <button
          type="button"
          role="tab"
          aria-selected={activeVaultTab === 'my_cards'}
          class="vault-mini-tab"
          class:active={activeVaultTab === 'my_cards'}
          on:click={() => {
            if (activeVaultTab !== 'my_cards') playSfx('tab_switch');
            triggerHaptic('selection');
            activeVaultTab = 'my_cards';
          }}
        >
          <span class="mini-tab-icon">⭐</span>
          <span>
            {$t('tab_my_cards') || 'MENING KARTALARIM'} ({myCardsCount})
          </span>
        </button>
      </div>
    </div>

    {#if activeVaultTab === 'my_cards' && vaultCards.length === 0}
      <!-- Empty State for My Cards -->
      <div class="empty-my-cards-box">
        <div class="empty-icon-ring">🃏</div>
        <h4 class="empty-title">{$t('my_cards_empty_title') || "Hozircha kartalaringiz yo'q"}</h4>
        <p class="empty-desc">
          {$t('my_cards_empty_desc') || "Har 1,000 coin bosganda sirli kartalardan bittasini tanlab kolleksiyangizni to'ldiring!"}
        </p>
        {#if $cardPicksAvailable > 0}
          <button
            type="button"
            class="btn-empty-action"
            on:click={() => {
              triggerHaptic('medium');
              isMysteryModalOpen = true;
            }}
          >
            🃏 KARTANI TANLASH ({$cardPicksAvailable} TA IMKONIYAT)
          </button>
        {:else if $coinsBalance >= 1000}
          <button
            type="button"
            class="btn-empty-action"
            on:click={() => {
              triggerHaptic('medium');
              isMysteryModalOpen = true;
            }}
          >
            🪙 1,000 COIN BILAN KARTA OCHISH ({Math.floor($coinsBalance / 1000)} TA)
          </button>
        {:else}
          <button
            type="button"
            class="btn-empty-action"
            on:click={handleGoToTapper}
          >
            🪙 COIN ARENAGA O'TISH
          </button>
        {/if}
      </div>
    {:else}
      <!-- AVAILABLE PICKS CTA BANNER (If player has 1+ picks available or 1,000+ coins) -->
      {#if $cardPicksAvailable > 0}
        <div class="mb-3.5 p-3 rounded-lg bg-gradient-to-r from-amber-500/25 via-yellow-500/15 to-amber-500/25 border-2 border-amber-400 shadow-[0_0_20px_rgba(251,191,36,0.35)] flex items-center justify-between gap-3 animate-pulse">
          <div class="flex items-center gap-2.5 min-w-0">
            <span class="text-2xl animate-bounce flex-shrink-0">🃏</span>
            <div class="min-w-0">
              <span class="font-headline text-xs sm:text-sm font-black text-amber-300 block uppercase truncate">
                {$cardPicksAvailable} TA SIRLI KARTA OCHISH IMKONIYATI TAYYOR!
              </span>
              <span class="font-mono text-[9px] text-amber-200/90 block truncate">
                25 ta yopiq kartadan bittasini tanlang va asosiy Oltin Gold Kartani qidiring!
              </span>
            </div>
          </div>
          <button
            type="button"
            on:click={() => { isMysteryModalOpen = true; }}
            class="px-3.5 py-1.5 rounded bg-gradient-to-r from-amber-500 to-yellow-400 hover:from-amber-400 hover:to-yellow-300 text-slate-950 font-headline text-[10.5px] font-black uppercase tracking-wider shadow-lg flex-shrink-0 cursor-pointer active:scale-95 transition-transform"
          >
            OCHISH
          </button>
        </div>
      {:else if $coinsBalance >= 1000}
        <div class="mb-3.5 p-3 rounded-lg bg-gradient-to-r from-cyan-950/40 via-amber-950/30 to-cyan-950/40 border-2 border-amber-400/80 shadow-[0_0_20px_rgba(251,191,36,0.25)] flex items-center justify-between gap-3">
          <div class="flex items-center gap-2.5 min-w-0">
            <span class="text-2xl flex-shrink-0 animate-bounce">🪙</span>
            <div class="min-w-0">
              <span class="font-headline text-xs sm:text-sm font-black text-amber-300 block uppercase truncate">
                COIN BILAN KARTA OCHISH ({Math.floor($coinsBalance / 1000)} TA TAYYOR)
              </span>
              <span class="font-mono text-[9px] text-amber-200/90 block truncate">
                Sizda {$coinsBalance} coin bor. Har 1,000 coin sarflab yangi karta oching!
              </span>
            </div>
          </div>
          <button
            type="button"
            on:click={() => { isMysteryModalOpen = true; }}
            class="px-3.5 py-1.5 rounded bg-gradient-to-r from-amber-500 to-yellow-400 hover:from-amber-400 hover:to-yellow-300 text-slate-950 font-headline text-[10.5px] font-black uppercase tracking-wider shadow-lg flex-shrink-0 cursor-pointer active:scale-95 transition-transform"
          >
            OCHISH
          </button>
        </div>
      {/if}

      <!-- Responsive 25-Card Grid -->
      <div class="vault-cards-grid">
        {#each vaultCards as card, idx (card?.id ? `${card.id}_${idx}` : idx)}
          {@const isUnlocked = unlockedSet.has(card.id)}
          {@const cardStarsCount = getCardStarsCount(card.id)}
          {@const isGoldCard = card.id === 20 || card.rarity === 'gold'}
          {@const cardLvl = isUnlocked ? (($unlockedCardLevels || {})[card.id] || 1) : 1}

          <div
            class="vault-card-cell"
            class:is-unlocked={isUnlocked}
            class:is-locked-back={!isUnlocked}
            class:is-gold-spotlight={isGoldCard && isUnlocked}
          >
            {#if isUnlocked}
              <!-- UNLOCKED CARD: Full Vibrant Color + Blazing Neon + Star Rating -->
              <PubgCard3D
                {card}
                isFlipped={true}
                isGrayscale={false}
                stars={cardStarsCount}
                unlockProgress={1}
                level={cardLvl}
                size="sm"
                interactive={false}
                onClick={() => handleVaultCardClick(card)}
              />
              <div class="cell-caption unlocked-cap" data-rarity={card.rarity}>
                <span class="cap-name" title="{getCardLocalizedName(card, $currentLang)}">
                  {getCardLocalizedName(card, $currentLang)}
                </span>
                <span class="cap-status">
                  {#if isGoldCard}
                    <span>👑 {$t('gold_card_badge') || 'OLTIN GOLD KARTA'}</span>
                  {:else}
                    <span class="cap-stars text-amber-400 font-black">★{cardStarsCount}</span>
                    <span class="opacity-40">•</span>
                    <span>{cardStarsCount}x {$t('unlocked') || 'OCHILGAN'}</span>
                  {/if}
                </span>
              </div>

            {:else}
              <!-- UNREVEALED / LOCKED CARD: Face-Down Showing Golden FX Back (No spoiler text) -->
              <PubgCard3D
                card={createMaskedLockedCard(card)}
                isFlipped={false}
                isGrayscale={false}
                unlockProgress={0}
                level={1}
                size="sm"
                interactive={false}
                onClick={() => handleVaultCardClick(card)}
              />
            {/if}
          </div>
        {/each}
      </div>
    {/if}
  </section>

  <!-- ==================================================================== -->
  <!-- MODAL: FULL-SCREEN 3D CARD INSPECTION MODAL                          -->
  <!-- ==================================================================== -->
  {#if inspectModalOpen && inspectedCard}
    <!-- svelte-ignore a11y-click-events-have-key-events -->
    <!-- svelte-ignore a11y-no-static-element-interactions -->
    <div class="card-modal-backdrop" on:click|self={closeInspectModal}>
      <div class="card-modal-sheet inspect-sheet">
        <div class="modal-top-bar">
          <span class="modal-kicker">
            🃏 {$t('card_inspect_title') || "3D KARTA MA'LUMOTLARI"}
          </span>
          <button type="button" class="modal-close-x" on:click={closeInspectModal} aria-label="{$t('close') || 'Yopish'}">
            ✕
          </button>
        </div>

        <div class="modal-3d-showcase">
          <PubgCard3D
            card={inspectedCard}
            isFlipped={true}
            isGrayscale={false}
            stars={getCardStarsCount(inspectedCard.id)}
            unlockProgress={1}
            level={inspectedLevel}
            size="lg"
            showFlipButton={true}
            interactive={true}
          />
        </div>

        <div class="modal-card-meta is-visible">
          <div class="modal-badges">
            <span class="spot-rarity-badge" data-rarity={inspectedCard.rarity}>
              {#if inspectedCard.rarity === 'gold'}
                🟡 {$t('rarity_gold') || 'GOLD'}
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

          <h3 class="modal-card-title">{getCardLocalizedName(inspectedCard, $currentLang)}</h3>
          <p class="modal-card-sub">{getCardLocalizedSubtitle(inspectedCard, $currentLang)}</p>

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

          <button type="button" class="modal-secondary-btn" on:click={closeInspectModal}>
            {$t('close') || 'Yopish'}
          </button>
        </div>
      </div>
    </div>
  {/if}

  <!-- Locked Card Interactive HUD Toast Notification -->
  {#if lockedCardToastMsg}
    <div class="locked-card-hud-toast" role="alert">
      <div class="toast-content">
        <span class="toast-ico">🔒</span>
        <span class="toast-text">{lockedCardToastMsg}</span>
        <button type="button" class="toast-x-btn" on:click={() => (lockedCardToastMsg = '')} aria-label="Yopish">
          ✕
        </button>
      </div>
    </div>
  {/if}

  <!-- 25-Card Mystery Grid Pick Modal -->
  <MysteryCardGridModal
    isOpen={isMysteryModalOpen}
    on:close={() => { isMysteryModalOpen = false; }}
  />
</div>

<style>
  /* Locked Card HUD Toast Banner */
  .locked-card-hud-toast {
    position: fixed;
    bottom: 84px;
    left: 50%;
    transform: translateX(-50%);
    width: calc(100% - 32px);
    max-width: 440px;
    z-index: 150;
    pointer-events: auto;
    animation: toastSlideUp 0.35s cubic-bezier(0.16, 1, 0.3, 1) forwards;
  }

  @keyframes toastSlideUp {
    from {
      opacity: 0;
      transform: translate(-50%, 18px) scale(0.96);
    }
    to {
      opacity: 1;
      transform: translate(-50%, 0) scale(1);
    }
  }

  .toast-content {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 12px 14px;
    background: linear-gradient(135deg, rgba(24, 18, 9, 0.96), rgba(12, 10, 6, 0.98));
    border: 1px solid rgba(251, 191, 36, 0.6);
    border-radius: 12px;
    box-shadow:
      0 12px 32px -4px rgba(0, 0, 0, 0.8),
      0 0 20px rgba(245, 158, 11, 0.35),
      inset 0 1px 0 rgba(255, 255, 255, 0.15);
    backdrop-filter: blur(12px);
  }

  .toast-ico {
    font-size: 1.25rem;
    flex-shrink: 0;
  }

  .toast-text {
    flex: 1;
    font-family: 'JetBrains Mono', monospace, sans-serif;
    font-size: 0.75rem;
    font-weight: 600;
    line-height: 1.35;
    color: #fef3c7;
  }

  .toast-x-btn {
    flex-shrink: 0;
    width: 24px;
    height: 24px;
    display: flex;
    align-items: center;
    justify-content: center;
    background: rgba(255, 255, 255, 0.08);
    border: 1px solid rgba(255, 255, 255, 0.15);
    border-radius: 6px;
    color: #94a3b8;
    font-size: 0.75rem;
    cursor: pointer;
    transition: all 0.2s;
  }

  .toast-x-btn:hover {
    color: #fff;
    background: rgba(255, 255, 255, 0.18);
  }

  .card-collection-root {
    display: flex;
    flex-direction: column;
    gap: 16px;
    width: 100%;
    padding-bottom: 100px;
    color: #f8fafc;
  }

  /* Telemetry Header */
  .telemetry-header-card {
    position: relative;
    background: linear-gradient(145deg, rgba(15, 23, 42, 0.92), rgba(7, 11, 22, 0.96));
    border: 1px solid rgba(250, 204, 21, 0.25);
    border-radius: 16px;
    padding: 14px 16px;
    box-shadow:
      0 12px 28px -8px rgba(0, 0, 0, 0.7),
      inset 0 1px 0 rgba(255, 255, 255, 0.08);
    overflow: hidden;
  }

  .telemetry-top-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    margin-bottom: 10px;
  }

  .telemetry-brand {
    display: flex;
    align-items: center;
    gap: 7px;
  }

  .telemetry-live-dot {
    width: 7px;
    height: 7px;
    border-radius: 999px;
    background: #facc15;
    box-shadow: 0 0 8px #facc15;
    animation: livePulse 2s infinite ease-in-out;
  }

  .telemetry-tag {
    font-size: 10px;
    font-weight: 800;
    letter-spacing: 0.12em;
    color: #94a3b8;
    text-transform: uppercase;
  }

  .telemetry-level-pill {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    padding: 4px 10px;
    border-radius: 999px;
    background: rgba(250, 204, 21, 0.14);
    border: 1px solid rgba(250, 204, 21, 0.4);
    font-size: 11px;
    color: #fef08a;
  }

  .telemetry-level-pill strong {
    font-weight: 900;
    color: #facc15;
  }

  .telemetry-main-stats {
    display: flex;
    align-items: center;
    gap: 12px;
    margin-bottom: 12px;
  }

  .collection-count-box {
    display: flex;
    align-items: baseline;
    gap: 6px;
    flex-shrink: 0;
  }

  .count-label {
    font-size: 12px;
    font-weight: 700;
    color: #cbd5e1;
  }

  .count-val {
    font-size: 18px;
    font-weight: 900;
    color: #ffffff;
    letter-spacing: 0.03em;
  }

  .collection-overall-bar {
    flex: 1;
    height: 8px;
    border-radius: 999px;
    background: rgba(15, 23, 42, 0.9);
    border: 1px solid rgba(148, 163, 184, 0.2);
    overflow: hidden;
  }

  .collection-overall-fill {
    height: 100%;
    border-radius: 999px;
    background: linear-gradient(90deg, #f59e0b, #facc15, #4ade80);
    box-shadow: 0 0 12px rgba(250, 204, 21, 0.6);
    transition: width 0.45s cubic-bezier(0.22, 1, 0.36, 1);
  }

  /* Newly Unlocked Celebration Banner */
  .just-unlocked-banner {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    padding: 12px 16px;
    border-radius: 14px;
    background: linear-gradient(135deg, rgba(22, 101, 52, 0.45), rgba(15, 23, 42, 0.95));
    border: 1px solid rgba(74, 222, 128, 0.55);
    box-shadow: 0 0 24px rgba(74, 222, 128, 0.25);
  }

  .jub-badge {
    display: inline-block;
    font-size: 10px;
    font-weight: 900;
    color: #4ade80;
    letter-spacing: 0.08em;
    margin-bottom: 2px;
  }

  .jub-title {
    font-size: 14px;
    font-weight: 900;
    color: #ffffff;
    margin: 0;
  }

  .jub-sub {
    font-size: 11px;
    color: #cbd5e1;
    margin: 2px 0 0;
  }

  .jub-close-btn {
    flex-shrink: 0;
    padding: 7px 12px;
    border-radius: 10px;
    background: rgba(74, 222, 128, 0.2);
    border: 1px solid rgba(74, 222, 128, 0.5);
    color: #86efac;
    font-size: 11px;
    font-weight: 800;
    cursor: pointer;
  }

  /* Stage 2: 25-Card Collection Vault */
  .stage-two-vault {
    background: rgba(9, 13, 24, 0.85);
    border: 1px solid rgba(148, 163, 184, 0.16);
    border-radius: 20px;
    padding: 16px 12px;
  }

  .vault-header {
    margin-bottom: 14px;
  }

  .vault-title-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    margin-bottom: 10px;
    padding: 0 4px;
  }

  .vault-title {
    font-size: 13.5px;
    font-weight: 900;
    letter-spacing: 0.05em;
    color: #f8fafc;
    margin: 0;
  }

  .vault-counter-badge {
    padding: 3px 9px;
    border-radius: 999px;
    background: rgba(74, 222, 128, 0.14);
    border: 1px solid rgba(74, 222, 128, 0.4);
    font-size: 10px;
    font-weight: 900;
    color: #86efac;
  }

  .vault-mini-tabs {
    display: flex;
    align-items: center;
    gap: 8px;
    width: 100%;
    margin-bottom: 12px;
  }

  .vault-mini-tab {
    flex: 1;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 5px;
    padding: 7px 6px;
    border-radius: 12px;
    background: rgba(15, 23, 42, 0.85);
    border: 1px solid rgba(148, 163, 184, 0.2);
    color: #94a3b8;
    font-size: 10px;
    font-weight: 800;
    letter-spacing: 0.03em;
    cursor: pointer;
    transition: all 0.2s ease;
    min-width: 0;
  }

  .vault-mini-tab span {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .vault-mini-tab .mini-tab-icon {
    font-size: 13px;
  }

  .vault-mini-tab.active {
    background: linear-gradient(135deg, rgba(250, 204, 21, 0.2), rgba(234, 179, 8, 0.08));
    border-color: rgba(250, 204, 21, 0.6);
    color: #fef08a;
    box-shadow: 0 0 14px rgba(250, 204, 21, 0.22);
  }

  .empty-my-cards-box {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    text-align: center;
    padding: 32px 16px;
    border-radius: 16px;
    background: rgba(15, 23, 42, 0.6);
    border: 1px dashed rgba(250, 204, 21, 0.3);
    margin: 8px 0;
  }

  .empty-icon-ring {
    width: 48px;
    height: 48px;
    border-radius: 50%;
    background: rgba(250, 204, 21, 0.12);
    border: 1px solid rgba(250, 204, 21, 0.35);
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 24px;
    margin-bottom: 12px;
  }

  .empty-title {
    font-size: 14px;
    font-weight: 900;
    color: #f8fafc;
    margin: 0 0 6px;
  }

  .empty-desc {
    font-size: 11.5px;
    color: #94a3b8;
    margin: 0 0 16px;
    max-width: 320px;
    line-height: 1.45;
  }

  .btn-empty-action {
    padding: 10px 18px;
    border-radius: 12px;
    background: linear-gradient(135deg, #f59e0b, #eab308);
    border: none;
    color: #090d16;
    font-size: 11.5px;
    font-weight: 900;
    cursor: pointer;
    box-shadow: 0 4px 16px rgba(245, 158, 11, 0.4);
    transition: transform 0.18s ease;
  }

  .btn-empty-action:hover {
    transform: translateY(-1px);
  }

  /* Responsive 25-Card Vault Grid */
  .vault-cards-grid {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 12px 8px;
  }

  @media (min-width: 420px) {
    .vault-cards-grid {
      grid-template-columns: repeat(4, minmax(0, 1fr));
    }
  }

  @media (min-width: 640px) {
    .vault-cards-grid {
      grid-template-columns: repeat(5, minmax(0, 1fr));
      gap: 16px 12px;
    }
  }

  .vault-card-cell {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 4px;
    width: 100%;
    min-width: 0;
    max-width: 100%;
    overflow: hidden;
    padding: 6px 2px 5px;
    border-radius: 12px;
    background: rgba(15, 23, 42, 0.45);
    border: 1px solid rgba(255, 255, 255, 0.05);
    box-sizing: border-box;
    transition: transform 0.2s ease, border-color 0.2s ease;
  }

  .vault-card-cell:hover {
    transform: translateY(-2px);
    border-color: rgba(250, 204, 21, 0.3);
  }

  .vault-card-cell.is-locked-back {
    justify-content: center;
    cursor: pointer;
  }

  .vault-card-cell.is-locked-back:hover {
    border-color: rgba(250, 204, 21, 0.45);
    background: rgba(250, 204, 21, 0.05);
  }

  .cell-caption {
    display: flex;
    flex-direction: column;
    align-items: center;
    text-align: center;
    width: 100%;
    min-width: 0;
    max-width: 100%;
    overflow: hidden;
    padding: 2px 1px 0;
    box-sizing: border-box;
  }

  .cap-name {
    display: block;
    width: 100%;
    max-width: 100%;
    min-width: 0;
    font-size: 9.5px;
    font-weight: 800;
    color: #e2e8f0;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    text-align: center;
    line-height: 1.25;
    box-sizing: border-box;
  }

  .cap-status {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 2.5px;
    width: 100%;
    max-width: 100%;
    min-width: 0;
    font-size: 8px;
    font-weight: 800;
    letter-spacing: 0.02em;
    color: #64748b;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    margin-top: 1.5px;
    box-sizing: border-box;
  }

  .cap-stars {
    font-size: 8.5px;
    line-height: 1;
    display: inline-flex;
    align-items: center;
  }

  .unlocked-cap[data-rarity='standard'] .cap-status {
    color: #4ade80;
  }

  .unlocked-cap[data-rarity='mythic'] .cap-status {
    color: #c084fc;
  }

  .unlocked-cap[data-rarity='gold'] .cap-status {
    color: #facc15;
  }

  .unlocked-cap[data-rarity='epic'] .cap-status {
    color: #fb7185;
  }

  /* Inspection Modal */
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
    animation: fadeInModal 0.22s ease-out;
  }

  .card-modal-sheet {
    position: relative;
    width: 100%;
    max-width: 390px;
    margin: auto 0;
    border-radius: 24px;
    background: radial-gradient(circle at 50% 15%, rgba(30, 41, 59, 0.96), rgba(7, 10, 19, 0.99));
    border: 1px solid rgba(250, 204, 21, 0.45);
    padding: 16px 16px 28px 16px;
    display: flex;
    flex-direction: column;
    align-items: center;
    box-shadow: 0 25px 60px rgba(0, 0, 0, 0.95);
    touch-action: pan-y;
  }

  .modal-top-bar {
    width: 100%;
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 10px;
    z-index: 2;
  }

  .modal-kicker {
    font-size: 11px;
    font-weight: 900;
    letter-spacing: 0.08em;
    color: #fde047;
  }

  .modal-close-x {
    width: 30px;
    height: 30px;
    border-radius: 50%;
    background: rgba(255, 255, 255, 0.08);
    border: 1px solid rgba(255, 255, 255, 0.16);
    color: #e2e8f0;
    font-size: 13px;
    font-weight: 800;
    cursor: pointer;
  }

  .modal-3d-showcase {
    position: relative;
    z-index: 2;
    margin: 6px 0 14px;
    transition: transform 0.45s cubic-bezier(0.22, 1, 0.36, 1);
  }

  .modal-card-meta {
    width: 100%;
    text-align: center;
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 8px;
    opacity: 0.4;
    transform: translateY(6px);
    transition: opacity 0.35s ease, transform 0.35s ease;
    z-index: 2;
  }

  .modal-card-meta.is-visible {
    opacity: 1;
    transform: translateY(0);
  }

  .modal-badges {
    display: flex;
    justify-content: center;
    gap: 6px;
  }

  .spot-rarity-badge {
    padding: 3px 9px;
    border-radius: 7px;
    font-size: 10px;
    font-weight: 900;
    letter-spacing: 0.08em;
  }

  .spot-rarity-badge[data-rarity='standard'] {
    background: rgba(74, 222, 128, 0.16);
    border: 1px solid rgba(74, 222, 128, 0.5);
    color: #86efac;
  }

  .spot-rarity-badge[data-rarity='mythic'] {
    background: rgba(168, 85, 247, 0.2);
    border: 1px solid rgba(168, 85, 247, 0.6);
    color: #e9d5ff;
  }

  .spot-rarity-badge[data-rarity='gold'] {
    background: rgba(250, 204, 21, 0.2);
    border: 1px solid rgba(250, 204, 21, 0.7);
    color: #fef08a;
  }

  .spot-rarity-badge[data-rarity='epic'] {
    background: rgba(255, 30, 86, 0.22);
    border: 1px solid rgba(255, 30, 86, 0.65);
    color: #fda4af;
  }

  .spot-code-badge,
  .spot-lvl-badge {
    padding: 3px 8px;
    border-radius: 7px;
    background: rgba(15, 23, 42, 0.85);
    border: 1px solid rgba(148, 163, 184, 0.25);
    font-size: 10px;
    font-weight: 800;
    color: #cbd5e1;
  }

  .modal-card-title {
    font-size: 19px;
    font-weight: 900;
    color: #ffffff;
    margin: 2px 0 0;
  }

  .modal-card-sub {
    font-size: 11.5px;
    color: #94a3b8;
    margin: -4px 0 2px;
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
    font-size: 9px;
    font-weight: 800;
    color: #94a3b8;
  }

  .s-val {
    font-size: 15px;
    font-weight: 900;
    color: #facc15;
  }

  .inspect-tip {
    font-size: 11px;
    color: #94a3b8;
    line-height: 1.4;
    margin: 0 0 4px;
  }

  .inspect-tip :global(strong) {
    color: #fde047;
  }

  .modal-secondary-btn {
    width: 100%;
    padding: 12px 16px;
    margin-top: 6px;
    border-radius: 12px;
    background: rgba(30, 41, 59, 0.9);
    border: 1px solid rgba(250, 204, 21, 0.4);
    color: #f1f5f9;
    font-size: 13px;
    font-weight: 800;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    cursor: pointer;
    box-shadow: 0 4px 14px rgba(0, 0, 0, 0.5);
    transition: all 0.2s ease;
  }

  .modal-secondary-btn:active {
    transform: scale(0.98);
  }

  @keyframes livePulse {
    0%, 100% { opacity: 1; transform: scale(1); }
    50% { opacity: 0.45; transform: scale(0.85); }
  }

  @keyframes fadeInModal {
    from { opacity: 0; }
    to { opacity: 1; }
  }
</style>
