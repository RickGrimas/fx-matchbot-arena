<script>
  import { onMount } from 'svelte';
  import { adminFetch } from '../stores/adminAuthStore';
  import AdminIcon from '../components/AdminIcon.svelte';
  import {
    CARDS_CATALOG,
    RARITY_CONFIG,
    adminBaseLevelCoins,
    adminFormulaMode,
    adminCustomCoinLimits,
    customCards,
    allCardsCatalog,
    getRequiredCoinsForLevel,
    getCardLocalizedName,
    getCardLocalizedSubtitle
  } from '../../stores/cardStore';
  import {
    fetchCardsAdminConfig,
    saveCardCoinLimits,
    createAdminCard,
    updateAdminCard,
    deleteAdminCard,
    fetchEventCardsSummary,
    fetchActiveEventCards,
    fetchDraftEventCards,
    initDraftEventCards,
    updateDraftEventCard,
    reprintCardToDraft,
    fetchArchivedCards,
    triggerEventCardsRollover,
    fetchAdminGoldCardReward,
    saveAdminGoldCardReward
  } from '../../api/cards';

  // Navigation Tabs: 'active' | 'draft' | 'archive'
  let activeTab = 'active';

  let isLoadingCards = false;
  let isSavingCardsConfig = false;
  let feedbackMsg = '';
  let errorMsg = '';

  let cardsSearchQuery = '';
  let cardsRarityFilter = 'all'; // 'all', 'standard', 'mythic', 'gold', 'epic', 'custom'

  // Modal States (Active Cards)
  let isCoinLimitsModalOpen = false;
  let limitsBaseCoins = 2000;
  let limitsFormulaMode = 'exponential';
  let limitsCustomValues = {};

  let isCardModalOpen = false;
  let isCardSaving = false;
  let editingCard = null;
  let cardForm = {
    id: null,
    code: '',
    name: '',
    name_uz: '',
    name_ru: '',
    name_en: '',
    subtitle: '',
    subtitle_uz: '',
    subtitle_ru: '',
    subtitle_en: '',
    rarity: 'standard',
    rating: 90,
    stage: 'I',
    weaponTag: '',
    emblemIcon: 'military_tech',
    image: '',
    atk: 90,
    def: 88,
    spd: 90,
    coin_limit: 2000,
    is_active: true
  };

  // ==================== EVENT CARDS & STAGING STATE ====================
  let stagingSummary = null;
  let isLoadingSummary = false;

  // Tab 2: Draft State
  let draftCards = [];
  let isLoadingDraft = false;
  let isInitDraftLoading = false;

  // Draft Card Edit Modal
  let isDraftModalOpen = false;
  let isDraftSaving = false;
  let editingDraftCard = null;
  let draftCardForm = {
    id: null,
    grid_position: 1,
    code: '',
    name_uz: '',
    name_ru: '',
    name_en: '',
    subtitle_uz: '',
    subtitle_ru: '',
    subtitle_en: '',
    rarity: 'standard',
    tier: 'I',
    rating: 90,
    weaponTag: '',
    image_url: '',
    atk: 90,
    def: 88,
    spd: 90,
    coin_cost: 2000
  };

  // Reprint Modal
  let isReprintModalOpen = false;
  let reprintTargetSlot = 1;
  let archivedCatalogForReprint = [];
  let isLoadingReprintCatalog = false;
  let isReprinting = false;
  let reprintSearchQuery = '';

  // Tab 3: Archive State
  let archivedCards = [];
  let isLoadingArchive = false;
  let archiveSeasonFilter = 'all';
  let archiveRarityFilter = 'all';
  let archiveSearchQuery = '';

  // Rollover Confirmation Modal
  let isRolloverModalOpen = false;
  let isRolloverExecuting = false;
  let rolloverAutoSeed = true;

  // ==================== GOLD CARD TOURNAMENT REWARD STATE ====================
  let isGoldRewardLoading = false;
  let isGoldRewardSaving = false;
  let goldRewardMsg = '';
  let goldRewardForm = {
    card_id: 20,
    reward_coins: 50000,
    reward_uc: 0,
    vip_granted: true,
    title: 'OLTIN GOLD KARTA JACKPOT!',
    description: "Tabriklaymiz! Siz asosiy Gold Kartani ochdingiz va 50,000 FXC + VIP maqomini qo'lga kiritdingiz!",
    season_number: null,
    extra_note: '50 000 FX Coins + VIP Maqomi',
    card_name: 'Shadow AHR1',
    card_image: '/images/cards/card_20.png'
  };

  async function loadAdminGoldReward(seasonNum = null) {
    isGoldRewardLoading = true;
    try {
      const data = await fetchAdminGoldCardReward(seasonNum);
      if (data && typeof data === 'object') {
        goldRewardForm = { ...goldRewardForm, ...data };
      }
    } catch (e) {
      console.error("Failed to load gold reward:", e);
    } finally {
      isGoldRewardLoading = false;
    }
  }

  async function handleSaveGoldReward() {
    isGoldRewardSaving = true;
    goldRewardMsg = '';
    try {
      const res = await saveAdminGoldCardReward(goldRewardForm);
      if (res) {
        goldRewardForm = { ...goldRewardForm, ...res };
        goldRewardMsg = "✅ Gold Karta musobaqa sovrini muvaffaqiyatli saqlandi!";
        showToast("Gold Karta musobaqa sovrini saqlandi!");
        setTimeout(() => { goldRewardMsg = ''; }, 4000);
      }
    } catch (e) {
      showToast("Sovg'ani saqlashda xatolik: " + e.message, true);
    } finally {
      isGoldRewardSaving = false;
    }
  }

  onMount(async () => {
    await Promise.all([
      loadCardsConfig(),
      loadStagingSummary(),
      loadAdminGoldReward()
    ]);
  });

  function showToast(msg, isErr = false) {
    if (isErr) {
      errorMsg = msg;
      setTimeout(() => { errorMsg = ''; }, 3500);
    } else {
      feedbackMsg = msg;
      setTimeout(() => { feedbackMsg = ''; }, 3000);
    }
  }

  async function loadStagingSummary() {
    isLoadingSummary = true;
    try {
      stagingSummary = await fetchEventCardsSummary();
    } catch (e) {
      console.warn('Failed to load staging summary:', e);
    } finally {
      isLoadingSummary = false;
    }
  }

  async function loadCardsConfig() {
    isLoadingCards = true;
    try {
      const raw = await fetchCardsAdminConfig();
      const cfg = (raw && typeof raw.json === 'function') ? await raw.json() : raw;
      if (cfg) {
        if (cfg.base_level_coins) adminBaseLevelCoins.set(cfg.base_level_coins);
        if (cfg.formula_mode) adminFormulaMode.set(cfg.formula_mode);
        if (cfg.custom_coin_limits) adminCustomCoinLimits.set(cfg.custom_coin_limits);
        if (Array.isArray(cfg.custom_cards)) customCards.set(cfg.custom_cards);
        if (Array.isArray(cfg.all_cards)) {
          if (typeof allCardsCatalog.set === 'function') {
            allCardsCatalog.set(cfg.all_cards);
          }
        }
      }
    } catch (e) {
      console.warn('Load cards config error:', e);
      showToast('Konfiguratsiyani yuklashda xatolik', true);
    } finally {
      isLoadingCards = false;
    }
  }

  // Reactive Card Pool (Tab 1: Active)
  $: allCards = $allCardsCatalog && $allCardsCatalog.length > 0 ? $allCardsCatalog : CARDS_CATALOG;
  $: totalCardsCount = allCards.length;
  $: standardCardsCount = allCards.filter(c => c.rarity === 'standard').length;
  $: mythicCardsCount = allCards.filter(c => c.rarity === 'mythic').length;
  $: goldCardsCount = allCards.filter(c => c.rarity === 'gold').length;
  $: epicCardsCount = allCards.filter(c => c.rarity === 'epic').length;
  $: customCardsCount = allCards.filter(c => c.id > 25).length;

  $: filteredCards = allCards.filter(c => {
    // 1. Rarity Filter
    if (cardsRarityFilter === 'custom') {
      if (c.id <= 25) return false;
    } else if (cardsRarityFilter !== 'all') {
      const r = (c.rarity || 'standard').toLowerCase();
      if (r !== cardsRarityFilter.toLowerCase()) return false;
    }

    // 2. Search Query
    if (cardsSearchQuery.trim()) {
      const q = cardsSearchQuery.toLowerCase();
      const code = (c.code || '').toLowerCase();
      const nameUz = getCardLocalizedName(c, 'uz').toLowerCase();
      const nameRu = getCardLocalizedName(c, 'ru').toLowerCase();
      const tag = (c.weaponTag || '').toLowerCase();
      return code.includes(q) || nameUz.includes(q) || nameRu.includes(q) || tag.includes(q);
    }
    return true;
  });

  // ==================== TAB 2: DRAFT METHODS ====================

  async function loadDraftCards() {
    isLoadingDraft = true;
    try {
      draftCards = await fetchDraftEventCards();
      await loadStagingSummary();
    } catch (e) {
      console.warn('Load draft cards error:', e);
      showToast('Qoralama kartalarni yuklashda xatolik: ' + e.message, true);
    } finally {
      isLoadingDraft = false;
    }
  }

  async function handleInitDraft() {
    if (!confirm("Haqiqatan ham joriy faol kartalardan kelgusi musobaqa uchun yangi 25 ta qoralama nusxasini yaratmoqchimisiz?")) {
      return;
    }
    isInitDraftLoading = true;
    try {
      draftCards = await initDraftEventCards();
      await loadStagingSummary();
      showToast("Kelgusi musobaqa qoralama kartalari qayta initsializatsiya qilindi!");
    } catch (e) {
      showToast("Qoralama nusxasini olishda xatolik: " + e.message, true);
    } finally {
      isInitDraftLoading = false;
    }
  }

  function openEditDraftModal(card) {
    editingDraftCard = card;
    draftCardForm = {
      id: card.id,
      grid_position: card.grid_position || 1,
      code: card.code || `FX-${card.grid_position < 10 ? '0' + card.grid_position : card.grid_position}`,
      name_uz: card.name_uz || '',
      name_ru: card.name_ru || '',
      name_en: card.name_en || '',
      subtitle_uz: card.subtitle_uz || '',
      subtitle_ru: card.subtitle_ru || '',
      subtitle_en: card.subtitle_en || '',
      rarity: card.rarity || 'standard',
      tier: card.tier || 'I',
      rating: card.rating || 90,
      weaponTag: card.weaponTag || '',
      image_url: card.image_url || '',
      atk: card.atk || 90,
      def: card.def || 88,
      spd: card.spd || 90,
      coin_cost: card.coin_cost || 2000
    };
    isDraftModalOpen = true;
  }

  async function handleSaveDraftCard() {
    if (!draftCardForm.name_uz) {
      showToast("Karta nomi (UZ) kiritilishi shart!", true);
      return;
    }
    isDraftSaving = true;
    try {
      const payload = {
        code: draftCardForm.code,
        name_uz: draftCardForm.name_uz,
        name_ru: draftCardForm.name_ru || draftCardForm.name_uz,
        name_en: draftCardForm.name_en || draftCardForm.name_uz,
        subtitle_uz: draftCardForm.subtitle_uz,
        subtitle_ru: draftCardForm.subtitle_ru || draftCardForm.subtitle_uz,
        subtitle_en: draftCardForm.subtitle_en || draftCardForm.subtitle_uz,
        rarity: draftCardForm.rarity,
        tier: draftCardForm.tier,
        rating: Number(draftCardForm.rating) || 90,
        weaponTag: draftCardForm.weaponTag,
        image_url: draftCardForm.image_url,
        atk: Number(draftCardForm.atk) || 90,
        def: Number(draftCardForm.def) || 88,
        spd: Number(draftCardForm.spd) || 90,
        coin_cost: Number(draftCardForm.coin_cost) || 2000
      };
      await updateDraftEventCard(draftCardForm.id, payload);
      showToast("Qoralama karta muvaffaqiyatli saqlandi!");
      isDraftModalOpen = false;
      await loadDraftCards();
    } catch (e) {
      showToast("Saqlashda xatolik: " + e.message, true);
    } finally {
      isDraftSaving = false;
    }
  }

  async function openReprintModal(slotPosition) {
    reprintTargetSlot = slotPosition;
    reprintSearchQuery = '';
    isReprintModalOpen = true;
    isLoadingReprintCatalog = true;
    try {
      archivedCatalogForReprint = await fetchArchivedCards();
    } catch (e) {
      showToast("Arxiv katalogini yuklashda xatolik: " + e.message, true);
    } finally {
      isLoadingReprintCatalog = false;
    }
  }

  $: filteredReprintCatalog = archivedCatalogForReprint.filter(c => {
    if (!reprintSearchQuery.trim()) return true;
    const q = reprintSearchQuery.toLowerCase();
    return (c.name_uz || '').toLowerCase().includes(q) ||
           (c.code || '').toLowerCase().includes(q) ||
           (c.weaponTag || '').toLowerCase().includes(q);
  });

  async function handleSelectReprintCard(sourceCard) {
    isReprinting = true;
    try {
      await reprintCardToDraft({
        source_card_id: sourceCard.id,
        target_grid_position: reprintTargetSlot
      });
      showToast(`"${sourceCard.name_uz}" kartasi Slot #${reprintTargetSlot} ga muvaffaqiyatli ko'chirildi!`);
      isReprintModalOpen = false;
      await loadDraftCards();
    } catch (e) {
      showToast("Reprint xatosi: " + e.message, true);
    } finally {
      isReprinting = false;
    }
  }

  // ==================== TAB 3: ARCHIVE METHODS ====================

  async function loadArchivedCards() {
    isLoadingArchive = true;
    try {
      const params = {};
      if (archiveSeasonFilter !== 'all') params.season_number = Number(archiveSeasonFilter);
      if (archiveRarityFilter !== 'all') params.rarity = archiveRarityFilter;
      archivedCards = await fetchArchivedCards(params);
      await loadStagingSummary();
    } catch (e) {
      showToast("Arxiv kartalarini yuklashda xatolik: " + e.message, true);
    } finally {
      isLoadingArchive = false;
    }
  }

  $: filteredArchivedCards = archivedCards.filter(c => {
    if (!archiveSearchQuery.trim()) return true;
    const q = archiveSearchQuery.toLowerCase();
    return (c.name_uz || '').toLowerCase().includes(q) ||
           (c.code || '').toLowerCase().includes(q) ||
           (c.weaponTag || '').toLowerCase().includes(q);
  });

  // ==================== ROLLOVER EXECUTION ====================

  async function handleConfirmRollover() {
    isRolloverExecuting = true;
    try {
      const res = await triggerEventCardsRollover({
        confirm: true,
        auto_seed_next_draft: rolloverAutoSeed
      });
      showToast(`🎉 ${res.message || "Yangi musobaqa kartalari rasman aktivlashtirildi!"}`);
      isRolloverModalOpen = false;
      // Refresh both active and draft pools
      await Promise.all([
        loadCardsConfig(),
        loadDraftCards(),
        loadStagingSummary()
      ]);
      activeTab = 'active';
    } catch (e) {
      showToast("Rollover xatosi: " + e.message, true);
    } finally {
      isRolloverExecuting = false;
    }
  }

  // Helpers
  function getRarityBadgeInfo(rarity) {
    const r = (rarity || 'standard').toLowerCase();
    if (r === 'gold') {
      return { name: 'GOLD (JACKPOT)', color: '#FACC15', bg: 'rgba(250, 204, 21, 0.15)', border: 'rgba(250, 204, 21, 0.4)' };
    } else if (r === 'epic') {
      return { name: 'EPIK', color: '#FF1E56', bg: 'rgba(255, 30, 86, 0.15)', border: 'rgba(255, 30, 86, 0.4)' };
    } else if (r === 'mythic') {
      return { name: 'MIFIK', color: '#A855F7', bg: 'rgba(168, 85, 247, 0.15)', border: 'rgba(168, 85, 247, 0.4)' };
    }
    return { name: 'STANDART', color: '#4ADE80', bg: 'rgba(74, 222, 128, 0.15)', border: 'rgba(74, 222, 128, 0.4)' };
  }

  // --- Coin Limits Modal Handlers ---
  function openCoinLimitsModal() {
    limitsBaseCoins = $adminBaseLevelCoins || 2000;
    limitsFormulaMode = $adminFormulaMode || 'exponential';

    const currentLimits = { ...($adminCustomCoinLimits || {}) };
    allCards.forEach((c, idx) => {
      const cid = String(c.id);
      if (currentLimits[cid] === undefined) {
        currentLimits[cid] = getRequiredCoinsForLevel(idx + 1, c.id);
      }
    });
    limitsCustomValues = currentLimits;
    isCoinLimitsModalOpen = true;
  }

  function applyStandard2xLimits() {
    const base = Number(limitsBaseCoins) || 2000;
    const newLimits = {};
    allCards.forEach((c, idx) => {
      newLimits[String(c.id)] = Math.round(base * Math.pow(2, idx));
    });
    limitsCustomValues = newLimits;
  }

  function applyAdd2000Limits() {
    const newLimits = { ...limitsCustomValues };
    allCards.forEach(c => {
      const cid = String(c.id);
      newLimits[cid] = (Number(newLimits[cid]) || 0) + 2000;
    });
    limitsCustomValues = newLimits;
  }

  function clearCustomLimits() {
    limitsCustomValues = {};
    limitsFormulaMode = 'exponential';
  }

  async function handleSaveCoinLimits() {
    isSavingCardsConfig = true;
    try {
      const payload = {
        base_level_coins: Number(limitsBaseCoins) || 2000,
        formula_mode: limitsFormulaMode,
        custom_coin_limits: limitsCustomValues
      };
      const res = await saveCardCoinLimits(payload);
      if (res && res.ok) {
        adminBaseLevelCoins.set(payload.base_level_coins);
        adminFormulaMode.set(payload.formula_mode);
        adminCustomCoinLimits.set(payload.custom_coin_limits);
        showToast("Tanga limitlari muvaffaqiyatli saqlandi!");
        isCoinLimitsModalOpen = false;
      } else {
        const err = res ? await res.json() : null;
        showToast(err?.detail || "Saqlashda xatolik", true);
      }
    } catch (e) {
      showToast("Xatolik: " + e.message, true);
    } finally {
      isSavingCardsConfig = false;
    }
  }

  // --- Add / Edit Card Modal Handlers (Active Cards) ---
  function openCreateCardModal() {
    editingCard = null;
    const nextNum = allCards.length + 1;
    cardForm = {
      id: null,
      code: `FX-${nextNum < 10 ? '0' + nextNum : nextNum}`,
      name: '',
      name_uz: '',
      name_ru: '',
      name_en: '',
      subtitle: '',
      subtitle_uz: '',
      subtitle_ru: '',
      subtitle_en: '',
      rarity: 'standard',
      rating: 90,
      stage: 'I',
      weaponTag: 'TACTICAL OPERATIVE // FX SPECIAL',
      emblemIcon: 'military_tech',
      image: `/images/cards/card_${((nextNum - 1) % 25) + 1 < 10 ? '0' + (((nextNum - 1) % 25) + 1) : (((nextNum - 1) % 25) + 1)}.png`,
      atk: 90,
      def: 88,
      spd: 90,
      coin_limit: 12000,
      is_active: true
    };
    isCardModalOpen = true;
  }

  function openEditCardModal(card) {
    editingCard = card;
    const cardIdx = allCards.findIndex(c => c.id === card.id);
    const currentLimit = ($adminCustomCoinLimits && $adminCustomCoinLimits[String(card.id)])
      ? Number($adminCustomCoinLimits[String(card.id)])
      : getRequiredCoinsForLevel(cardIdx + 1, card.id);

    const nameObj = typeof card.name === 'object' && card.name ? card.name : { uz: card.name || '', ru: '', en: '' };
    const subObj = typeof card.subtitle === 'object' && card.subtitle ? card.subtitle : { uz: card.subtitle || '', ru: '', en: '' };

    cardForm = {
      id: card.id,
      code: card.code || `FX-${card.id < 10 ? '0' + card.id : card.id}`,
      name: nameObj.uz || '',
      name_uz: nameObj.uz || '',
      name_ru: nameObj.ru || '',
      name_en: nameObj.en || '',
      subtitle: subObj.uz || '',
      subtitle_uz: subObj.uz || '',
      subtitle_ru: subObj.ru || '',
      subtitle_en: subObj.en || '',
      rarity: card.rarity || 'standard',
      rating: card.rating || 90,
      stage: card.stage || 'I',
      weaponTag: card.weaponTag || '',
      emblemIcon: card.emblemIcon || 'military_tech',
      image: card.image || '',
      atk: card.stats?.atk || 90,
      def: card.stats?.def || 88,
      spd: card.stats?.spd || 90,
      coin_limit: currentLimit,
      is_active: card.is_active !== false
    };
    isCardModalOpen = true;
  }

  async function handleSaveCard() {
    if (!cardForm.name_uz && !cardForm.name) {
      showToast("Karta nomi (UZ) kiritilishi shart!", true);
      return;
    }

    isCardSaving = true;
    try {
      const payload = {
        code: cardForm.code,
        name: {
          uz: cardForm.name_uz || cardForm.name,
          ru: cardForm.name_ru || cardForm.name_uz || cardForm.name,
          en: cardForm.name_en || cardForm.name_uz || cardForm.name
        },
        subtitle: {
          uz: cardForm.subtitle_uz || cardForm.subtitle,
          ru: cardForm.subtitle_ru || cardForm.subtitle_uz || cardForm.subtitle,
          en: cardForm.subtitle_en || cardForm.subtitle_uz || cardForm.subtitle
        },
        rarity: cardForm.rarity,
        rating: Number(cardForm.rating) || 90,
        stage: cardForm.stage || 'I',
        weaponTag: cardForm.weaponTag || 'TACTICAL WEAPON',
        emblemIcon: cardForm.emblemIcon || 'military_tech',
        image: cardForm.image,
        stats: {
          atk: Number(cardForm.atk) || 90,
          def: Number(cardForm.def) || 88,
          spd: Number(cardForm.spd) || 90
        },
        coin_limit: Number(cardForm.coin_limit) || 2000,
        is_active: cardForm.is_active
      };

      let res;
      if (editingCard && editingCard.id) {
        res = await updateAdminCard(editingCard.id, payload);
      } else {
        res = await createAdminCard(payload);
      }

      if (res && res.ok) {
        showToast(editingCard ? "Karta muvaffaqiyatli yangilandi!" : "Yangi karta yaratildi!");
        isCardModalOpen = false;
        await loadCardsConfig();
      } else {
        const err = res ? await res.json() : null;
        showToast(err?.detail || "Saqlashda xatolik", true);
      }
    } catch (e) {
      showToast("Xatolik: " + e.message, true);
    } finally {
      isCardSaving = false;
    }
  }

  async function handleDeleteCard(card) {
    if (card.id <= 25) {
      showToast("Dastlabki 25 ta asosiy bazaviy kartalarni butunlay o'chirib bo'lmaydi!", true);
      return;
    }

    if (!confirm(`Haqiqatan ham "${getCardLocalizedName(card, 'uz')}" (${card.code}) kartasini o'chirmoqchimisiz?`)) {
      return;
    }

    try {
      const res = await deleteAdminCard(card.id);
      if (res && res.ok) {
        showToast("Karta muvaffaqiyatli o'chirildi!");
        await loadCardsConfig();
      } else {
        const err = res ? await res.json() : null;
        showToast(err?.detail || "O'chirishda xatolik", true);
      }
    } catch (e) {
      showToast("Xatolik: " + e.message, true);
    }
  }
</script>

<div class="space-y-4">
  <!-- Toast Messages -->
  {#if feedbackMsg}
    <div class="p-3 rounded-xl bg-emerald-500/20 border border-emerald-500/50 text-emerald-300 font-mono text-xs flex items-center justify-between animate-fade-in shadow-[0_0_20px_rgba(16,185,129,0.2)]">
      <span>✅ {feedbackMsg}</span>
      <button type="button" on:click={() => feedbackMsg = ''} class="text-emerald-400 hover:text-white">✕</button>
    </div>
  {/if}

  {#if errorMsg}
    <div class="p-3 rounded-xl bg-rose-500/20 border border-rose-500/50 text-rose-300 font-mono text-xs flex items-center justify-between animate-fade-in shadow-[0_0_20px_rgba(244,63,94,0.2)]">
      <span>⚠️ {errorMsg}</span>
      <button type="button" on:click={() => errorMsg = ''} class="text-rose-400 hover:text-white">✕</button>
    </div>
  {/if}

  <!-- Section Info Banner -->
  <div class="p-3 sm:p-4 rounded-2xl bg-gradient-to-r from-purple-950/40 via-cyber-surface to-slate-900 border border-purple-500/30 flex flex-col sm:flex-row sm:items-center justify-between gap-3 relative overflow-hidden">
    <div class="absolute -left-10 -bottom-10 w-32 h-32 bg-purple-500/10 rounded-full blur-3xl pointer-events-none"></div>
    <div>
      <h3 class="font-headline font-black text-xs sm:text-sm text-slate-100 uppercase tracking-wider flex items-center gap-2">
        <span class="text-purple-400">🎴</span>
        <span>PUBG MOBILE KARTALAR HUBI & MUSOBAQA STAGING BOSHQARUVI</span>
      </h3>
      <p class="text-[10px] sm:text-[11px] font-mono text-slate-400 mt-0.5">
        25 ta rasmiy karta, 4-darajali noyoblik, kelgusi musobaqa qoralama to'ri va tarixiy arxiv reprinti
      </p>
    </div>

    <div class="flex items-center gap-2 self-start sm:self-auto flex-wrap">
      {#if stagingSummary}
        <div class="px-2.5 py-1 rounded-xl bg-purple-500/10 border border-purple-500/30 text-[10px] font-mono text-purple-300 flex items-center gap-1.5">
          <span class="w-2 h-2 rounded-full bg-emerald-400 animate-pulse"></span>
          <span>Faol: Musobaqa #{stagingSummary.active_season_number || 1}</span>
        </div>
      {/if}

      <button
        type="button"
        on:click={() => { loadCardsConfig(); loadStagingSummary(); if (activeTab === 'draft') loadDraftCards(); if (activeTab === 'archive') loadArchivedCards(); }}
        disabled={isLoadingCards || isLoadingDraft}
        class="px-3 py-1.5 rounded-xl bg-cyber-void hover:bg-slate-800 border border-slate-700 text-[11px] font-mono text-slate-300 font-bold flex items-center gap-1.5 transition-all disabled:opacity-50"
        title="Serverdan qayta yuklash"
      >
        <AdminIcon name="refresh" size={13} color="#94a3b8" />
        <span>🔄 Yangilash</span>
      </button>
    </div>
  </div>

  <!-- NAVIGATION TABS (3-Tab Layout) -->
  <div class="grid grid-cols-1 sm:grid-cols-3 gap-2 p-1.5 rounded-2xl bg-cyber-bunker/90 border border-slate-800">
    <!-- Tab 1: Faol Kartalar -->
    <button
      type="button"
      on:click={() => activeTab = 'active'}
      class="py-2.5 px-3 rounded-xl font-headline font-bold text-xs flex items-center justify-center gap-2 transition-all {activeTab === 'active' ? 'bg-gradient-to-r from-purple-600/30 via-purple-600/20 to-fuchsia-600/30 border border-purple-500/50 text-white shadow-neon-purple' : 'text-slate-400 hover:text-slate-200 hover:bg-slate-800/40 border border-transparent'}"
    >
      <span class="text-sm">🎴</span>
      <span>FAOL KARTALAR</span>
      <span class="px-1.5 py-0.5 rounded-md text-[9px] font-mono bg-purple-500/20 text-purple-300 border border-purple-500/40">
        {totalCardsCount}
      </span>
    </button>

    <!-- Tab 2: Kelgusi Musobaqa Qoralamasi -->
    <button
      type="button"
      on:click={() => { activeTab = 'draft'; loadDraftCards(); }}
      class="py-2.5 px-3 rounded-xl font-headline font-bold text-xs flex items-center justify-center gap-2 transition-all {activeTab === 'draft' ? 'bg-gradient-to-r from-amber-600/30 via-amber-600/20 to-yellow-600/30 border border-amber-500/50 text-white shadow-neon-amber' : 'text-slate-400 hover:text-slate-200 hover:bg-slate-800/40 border border-transparent'}"
    >
      <span class="text-sm">🛠️</span>
      <span>MUSOBAQA QORALAMASI</span>
      <span class="px-1.5 py-0.5 rounded-md text-[9px] font-mono bg-amber-500/20 text-amber-300 border border-amber-500/40">
        {stagingSummary ? `${stagingSummary.draft_ready_count || 0}/25` : 'Staging'}
      </span>
    </button>

    <!-- Tab 3: Arxiv Hubi -->
    <button
      type="button"
      on:click={() => { activeTab = 'archive'; loadArchivedCards(); }}
      class="py-2.5 px-3 rounded-xl font-headline font-bold text-xs flex items-center justify-center gap-2 transition-all {activeTab === 'archive' ? 'bg-gradient-to-r from-cyan-600/30 via-cyan-600/20 to-blue-600/30 border border-cyan-500/50 text-white shadow-neon-cyan' : 'text-slate-400 hover:text-slate-200 hover:bg-slate-800/40 border border-transparent'}"
    >
      <span class="text-sm">🏛️</span>
      <span>ARXIV HUBI</span>
      <span class="px-1.5 py-0.5 rounded-md text-[9px] font-mono bg-cyan-500/20 text-cyan-300 border border-cyan-500/40">
        {stagingSummary ? `${stagingSummary.archived_cards_count || 0}` : '0'}
      </span>
    </button>
  </div>

  <!-- ==================== TAB 1: FAOL KARTALAR ==================== -->
  {#if activeTab === 'active'}
    <!-- Quick Actions Sub-bar -->
    <div class="flex items-center justify-between gap-2 p-2.5 rounded-xl bg-cyber-surface border border-slate-800 flex-wrap">
      <div class="flex items-center gap-2">
        <span class="text-xs font-headline font-bold text-slate-300">⚡ Tezkor Harakatlar:</span>
      </div>
      <div class="flex items-center gap-2 flex-wrap">
        <button
          type="button"
          on:click={openCoinLimitsModal}
          class="px-3 py-1.5 rounded-xl bg-amber-500/15 hover:bg-amber-500/25 border border-amber-500/40 text-[11px] font-headline font-bold text-amber-400 flex items-center gap-1.5 transition-all shadow-[0_0_10px_rgba(251,191,36,0.15)]"
        >
          <AdminIcon name="settings" size={13} color="#fbbf24" />
          <span>⚙️ Coin Limitlarini Sozlash</span>
        </button>

        <button
          type="button"
          on:click={openCreateCardModal}
          class="px-3.5 py-1.5 rounded-xl bg-gradient-to-r from-purple-600 to-fuchsia-600 hover:from-purple-500 hover:to-fuchsia-500 text-white font-headline font-bold text-[11px] shadow-[0_0_15px_rgba(168,85,247,0.4)] flex items-center gap-1.5 transition-all"
        >
          <AdminIcon name="add" size={13} color="#ffffff" />
          <span>➕ Yangi Karta</span>
        </button>
      </div>
    </div>

    <!-- 👑 GOLD CARD TOURNAMENT REWARD HUD (MINI-QISM) -->
    <div class="rounded-2xl p-4 sm:p-5 bg-gradient-to-r from-amber-950/40 via-cyber-surface to-yellow-950/30 border border-amber-500/40 relative overflow-hidden shadow-[0_0_25px_rgba(245,158,11,0.12)] space-y-4">
      <div class="flex items-center justify-between gap-3 flex-wrap">
        <div class="flex items-center gap-2.5">
          <div class="w-9 h-9 rounded-xl bg-amber-500/20 border border-amber-500/50 flex items-center justify-center text-lg shadow-[0_0_12px_rgba(245,158,11,0.3)]">
            👑
          </div>
          <div>
            <div class="text-sm font-headline font-black text-amber-300 tracking-wide flex items-center gap-2">
              <span>MUSOBAQA GOLD KARTA SOVRINI (GOLD CARD REWARD)</span>
              <span class="px-2 py-0.5 rounded-md text-[9px] font-mono bg-amber-500/20 text-amber-200 border border-amber-500/40">
                FAOL MAVSUM #{goldRewardForm.season_number || 'GENESIS'}
              </span>
            </div>
            <div class="text-[11px] font-mono text-slate-400 mt-0.5">
              25 ta karta ichida faqatgina mana shu karta o'yinchiga to'g'ridan-to'g'ri yutuq olib keladi. Qolgan barcha kartalar faqat kolleksiya uchun yig'iladi.
            </div>
          </div>
        </div>

        {#if goldRewardMsg}
          <div class="px-3 py-1 rounded-xl bg-emerald-500/20 border border-emerald-500/40 text-emerald-300 text-xs font-mono font-bold animate-pulse">
            {goldRewardMsg}
          </div>
        {/if}
      </div>

      <!-- Config Grid -->
      <div class="grid grid-cols-1 md:grid-cols-12 gap-3.5 pt-1">
        <!-- 1. Karta Ko'rinishi va ID -->
        <div class="md:col-span-3 p-3 rounded-xl bg-cyber-bunker/90 border border-amber-500/30 flex items-center gap-3">
          <div class="w-14 h-18 rounded-lg overflow-hidden bg-slate-900 border border-amber-500/50 relative shrink-0 shadow-[0_0_10px_rgba(245,158,11,0.2)]">
            <img
              src={goldRewardForm.card_image || '/images/cards/card_20.png'}
              alt={goldRewardForm.card_name || 'Gold Card'}
              class="w-full h-full object-cover"
              on:error={(e) => e.target.src = '/images/cards/card_20.png'}
            />
            <div class="absolute top-1 left-1 px-1 rounded text-[8px] font-black bg-amber-500 text-black">
              #{goldRewardForm.card_id}
            </div>
          </div>
          <div class="space-y-1.5 flex-1 min-w-0">
            <label class="block text-[10px] font-mono text-slate-400 uppercase">Karta Tanlovi (ID)</label>
            <select
              bind:value={goldRewardForm.card_id}
              class="w-full py-1.5 px-2 rounded-lg bg-cyber-void border border-slate-700 text-xs font-mono font-bold text-amber-300 focus:border-amber-500 outline-none"
            >
              {#each Array(25) as _, i}
                <option value={i + 1}>Karta #{i + 1} {i + 1 === 20 ? '(Gold Standart)' : ''}</option>
              {/each}
            </select>
            <div class="text-[10px] font-headline font-bold text-slate-200 truncate">
              {goldRewardForm.card_name || 'Shadow AHR1'}
            </div>
          </div>
        </div>

        <!-- 2. Tangalar va UC Mukofotlari -->
        <div class="md:col-span-5 p-3 rounded-xl bg-cyber-bunker/90 border border-slate-800 grid grid-cols-2 gap-2.5">
          <!-- Coins Jackpot -->
          <div class="space-y-1">
            <label class="block text-[10px] font-mono text-amber-400 uppercase font-bold flex items-center gap-1">
              <span>🪙 FX Coins Jackpot</span>
            </label>
            <div class="relative">
              <input
                type="number"
                bind:value={goldRewardForm.reward_coins}
                min="0"
                step="5000"
                class="w-full py-1.5 px-2.5 rounded-lg bg-cyber-void border border-slate-700 text-xs font-mono font-black text-amber-300 focus:border-amber-500 outline-none"
              />
            </div>
            <div class="text-[9px] font-mono text-slate-400">Balansga to'g'ri o'tadi</div>
          </div>

          <!-- UC Vaucher -->
          <div class="space-y-1">
            <label class="block text-[10px] font-mono text-cyan-400 uppercase font-bold flex items-center gap-1">
              <span>💎 UC Vaucher (Ixtiyoriy)</span>
            </label>
            <div class="relative">
              <input
                type="number"
                bind:value={goldRewardForm.reward_uc}
                min="0"
                step="10"
                class="w-full py-1.5 px-2.5 rounded-lg bg-cyber-void border border-slate-700 text-xs font-mono font-black text-cyan-300 focus:border-cyan-500 outline-none"
              />
            </div>
            <div class="text-[9px] font-mono text-slate-400">0 = faqat tanga</div>
          </div>

          <!-- VIP Status Switch -->
          <div class="col-span-2 pt-1 flex items-center justify-between border-t border-slate-800/80">
            <span class="text-xs font-mono text-slate-300 flex items-center gap-1.5">
              <span>🛡️ VIP Maqomini Berish:</span>
              <span class="text-[10px] text-slate-400 font-normal">(Profilda VIP nishoni faollashadi)</span>
            </span>
            <label class="relative inline-flex items-center cursor-pointer">
              <input
                type="checkbox"
                bind:checked={goldRewardForm.vip_granted}
                class="sr-only peer"
              />
              <div class="w-9 h-5 bg-slate-800 peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-slate-300 after:border after:rounded-full after:h-4 after:w-4 after:transition-all peer-checked:bg-amber-500"></div>
            </label>
          </div>
        </div>

        <!-- 3. Sarlavha, Tavsif va Saqlash -->
        <div class="md:col-span-4 p-3 rounded-xl bg-cyber-bunker/90 border border-slate-800 flex flex-col justify-between gap-2.5">
          <div class="space-y-1.5">
            <input
              type="text"
              bind:value={goldRewardForm.title}
              placeholder="Yutuq sarlavhasi (masalan: OLTIN GOLD KARTA JACKPOT!)"
              class="w-full py-1.5 px-2.5 rounded-lg bg-cyber-void border border-slate-700 text-xs font-mono font-bold text-slate-200 focus:border-amber-500 outline-none"
            />
            <textarea
              bind:value={goldRewardForm.description}
              rows="2"
              placeholder="Tabriknoma matni..."
              class="w-full py-1 px-2 rounded-lg bg-cyber-void border border-slate-700 text-[11px] font-mono text-slate-300 focus:border-amber-500 outline-none resize-none"
            ></textarea>
          </div>

          <div class="flex items-center justify-between gap-2 pt-1">
            <div class="text-[10px] font-mono text-amber-400 truncate font-bold">
              {goldRewardForm.extra_note || '50 000 FXC + VIP'}
            </div>
            <button
              type="button"
              on:click={handleSaveGoldReward}
              disabled={isGoldRewardSaving}
              class="px-4 py-1.5 rounded-xl bg-gradient-to-r from-amber-500 to-yellow-500 hover:from-amber-400 hover:to-yellow-400 text-black font-headline font-black text-xs shadow-[0_0_15px_rgba(245,158,11,0.35)] flex items-center gap-1.5 transition-all disabled:opacity-50 shrink-0"
            >
              {#if isGoldRewardSaving}
                <span class="animate-spin text-xs">⏳</span>
                <span>Saqlanmoqda...</span>
              {:else}
                <span>💾 Sovg'ani Saqlash</span>
              {/if}
            </button>
          </div>
        </div>
      </div>
    </div>

    <!-- A) Telemetry KPI Paneli -->
    <div class="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-7 gap-2 sm:gap-2.5">
      <!-- 1. Jami Kartalar -->
      <div class="p-2.5 rounded-xl bg-cyber-surface border border-slate-800 relative overflow-hidden">
        <div class="text-[10px] font-mono text-slate-400 uppercase tracking-wider">JAMI KARTALAR</div>
        <div class="text-lg sm:text-xl font-headline font-black text-slate-100 mt-1 flex items-baseline gap-1">
          <span>{totalCardsCount}</span>
          <span class="text-[10px] font-mono font-normal text-slate-500">(25 + {customCardsCount})</span>
        </div>
        <div class="text-[9px] font-mono text-cyan-400 mt-0.5">Kolleksiya havzasi</div>
      </div>

      <!-- 2. Standart Kartalar (🟢) -->
      <div class="p-2.5 rounded-xl bg-cyber-surface border border-emerald-500/20 relative overflow-hidden">
        <div class="text-[10px] font-mono text-emerald-400 uppercase tracking-wider flex items-center gap-1">
          <span class="w-1.5 h-1.5 rounded-full bg-emerald-400"></span>
          STANDART
        </div>
        <div class="text-lg sm:text-xl font-headline font-black text-emerald-400 mt-1">{standardCardsCount} ta</div>
        <div class="text-[9px] font-mono text-slate-500 mt-0.5">70% ehtimollik</div>
      </div>

      <!-- 3. Mifik Kartalar (🟣) -->
      <div class="p-2.5 rounded-xl bg-cyber-surface border border-purple-500/20 relative overflow-hidden">
        <div class="text-[10px] font-mono text-purple-400 uppercase tracking-wider flex items-center gap-1">
          <span class="w-1.5 h-1.5 rounded-full bg-purple-400"></span>
          MIFIK
        </div>
        <div class="text-lg sm:text-xl font-headline font-black text-purple-400 mt-1">{mythicCardsCount} ta</div>
        <div class="text-[9px] font-mono text-slate-500 mt-0.5">22% ehtimollik</div>
      </div>

      <!-- 4. Gold Karta (🟡 👑 Jackpot) -->
      <div class="p-2.5 rounded-xl bg-cyber-surface border border-amber-400/40 shadow-[0_0_12px_rgba(250,204,21,0.15)] relative overflow-hidden">
        <div class="text-[10px] font-mono text-amber-400 uppercase tracking-wider flex items-center gap-1 font-bold">
          <span class="w-1.5 h-1.5 rounded-full bg-amber-400 animate-pulse"></span>
          👑 GOLD
        </div>
        <div class="text-lg sm:text-xl font-headline font-black text-amber-300 mt-1">{goldCardsCount} ta</div>
        <div class="text-[9px] font-mono text-amber-400/80 mt-0.5 font-bold">Asosiy Jackpot / VIP</div>
      </div>

      <!-- 5. Epik Kartalar (🔴) -->
      <div class="p-2.5 rounded-xl bg-cyber-surface border border-rose-500/20 relative overflow-hidden">
        <div class="text-[10px] font-mono text-rose-400 uppercase tracking-wider flex items-center gap-1">
          <span class="w-1.5 h-1.5 rounded-full bg-rose-400"></span>
          EPIK
        </div>
        <div class="text-lg sm:text-xl font-headline font-black text-rose-400 mt-1">{epicCardsCount} ta</div>
        <div class="text-[9px] font-mono text-slate-500 mt-0.5">8% ehtimollik</div>
      </div>

      <!-- 6. Baza Coin Talabi -->
      <div class="p-2.5 rounded-xl bg-cyber-surface border border-amber-500/20 relative overflow-hidden">
        <div class="text-[10px] font-mono text-amber-400 uppercase tracking-wider">BAZA LIMITI</div>
        <div class="text-lg sm:text-xl font-headline font-black text-amber-400 mt-1 flex items-baseline gap-1">
          <span>🪙 {($adminBaseLevelCoins || 2000).toLocaleString()}</span>
        </div>
        <div class="text-[9px] font-mono text-slate-500 mt-0.5">1-daraja boshlanishi</div>
      </div>

      <!-- 7. Limit Rejimi -->
      <div class="p-2.5 rounded-xl bg-cyber-surface border border-cyan-500/20 relative overflow-hidden">
        <div class="text-[10px] font-mono text-cyan-400 uppercase tracking-wider">LIMIT REJIMI</div>
        <div class="text-xs sm:text-sm font-headline font-bold text-slate-200 mt-1 truncate">
          {$adminFormulaMode === 'manual' ? "✍️ Qo'lda (Manual)" : "📈 Avtomatik (2x)"}
        </div>
        <div class="text-[9px] font-mono text-slate-500 mt-0.5">
          {Object.keys($adminCustomCoinLimits || {}).length} ta maxsus limit
        </div>
      </div>
    </div>

    <!-- B) Toolbar: Qidiruv va Rarity filtri -->
    <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-2.5 p-3 rounded-2xl bg-cyber-surface border border-slate-800">
      <div class="relative flex-1 min-w-[200px]">
        <span class="absolute left-3 top-1/2 -translate-y-1/2 text-slate-500">
          <AdminIcon name="search" size={14} />
        </span>
        <input
          type="text"
          placeholder="Qidiruv: FX-01, Valkiriya, M416..."
          bind:value={cardsSearchQuery}
          class="w-full pl-8 pr-8 py-1.5 bg-cyber-void border border-slate-700/80 rounded-xl text-xs text-slate-200 placeholder-slate-500 focus:border-purple-500 focus:outline-none font-mono"
        />
        {#if cardsSearchQuery}
          <button
            type="button"
            on:click={() => cardsSearchQuery = ''}
            class="absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-200 text-xs"
          >
            ✕
          </button>
        {/if}
      </div>

      <div class="flex items-center gap-1 overflow-x-auto no-scrollbar py-0.5">
        <button
          type="button"
          on:click={() => cardsRarityFilter = 'all'}
          class="px-2.5 py-1 rounded-lg text-[10px] font-mono font-bold transition-all whitespace-nowrap {cardsRarityFilter === 'all' ? 'bg-slate-700 text-white shadow-sm' : 'text-slate-400 bg-cyber-void hover:text-slate-200 border border-slate-800'}"
        >
          Barchasi ({allCards.length})
        </button>
        <button
          type="button"
          on:click={() => cardsRarityFilter = 'standard'}
          class="px-2.5 py-1 rounded-lg text-[10px] font-mono font-bold transition-all whitespace-nowrap {cardsRarityFilter === 'standard' ? 'bg-emerald-500 text-cyber-void shadow-sm' : 'text-emerald-400 bg-cyber-void hover:bg-emerald-500/10 border border-emerald-500/30'}"
        >
          🟢 Standart ({standardCardsCount})
        </button>
        <button
          type="button"
          on:click={() => cardsRarityFilter = 'mythic'}
          class="px-2.5 py-1 rounded-lg text-[10px] font-mono font-bold transition-all whitespace-nowrap {cardsRarityFilter === 'mythic' ? 'bg-purple-500 text-white shadow-sm' : 'text-purple-400 bg-cyber-void hover:bg-purple-500/10 border border-purple-500/30'}"
        >
          🟣 Mifik ({mythicCardsCount})
        </button>
        <button
          type="button"
          on:click={() => cardsRarityFilter = 'gold'}
          class="px-2.5 py-1 rounded-lg text-[10px] font-mono font-bold transition-all whitespace-nowrap {cardsRarityFilter === 'gold' ? 'bg-amber-400 text-cyber-void shadow-sm' : 'text-amber-400 bg-cyber-void hover:bg-amber-400/10 border border-amber-400/30'}"
        >
          🟡 Gold ({goldCardsCount})
        </button>
        <button
          type="button"
          on:click={() => cardsRarityFilter = 'epic'}
          class="px-2.5 py-1 rounded-lg text-[10px] font-mono font-bold transition-all whitespace-nowrap {cardsRarityFilter === 'epic' ? 'bg-rose-500 text-white shadow-sm' : 'text-rose-400 bg-cyber-void hover:bg-rose-500/10 border border-rose-500/30'}"
        >
          🔴 Epik ({epicCardsCount})
        </button>
        {#if customCardsCount > 0}
          <button
            type="button"
            on:click={() => cardsRarityFilter = 'custom'}
            class="px-2.5 py-1 rounded-lg text-[10px] font-mono font-bold transition-all whitespace-nowrap {cardsRarityFilter === 'custom' ? 'bg-amber-400 text-cyber-void shadow-sm' : 'text-amber-400 bg-cyber-void hover:bg-amber-500/10 border border-amber-500/30'}"
          >
            🌟 Maxsus ({customCardsCount})
          </button>
        {/if}
      </div>
    </div>

    <!-- C) Kartalar Grid / Ro'yxati -->
    <div class="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 xl:grid-cols-4 gap-3 sm:gap-4">
      {#each filteredCards as card (card.id)}
        {@const cardIndex = allCards.findIndex(c => c.id === card.id)}
        {@const cardCoinLimit = getRequiredCoinsForLevel(cardIndex + 1, card.id)}
        {@const hasCustomLimit = $adminCustomCoinLimits && $adminCustomCoinLimits[String(card.id)] !== undefined}
        {@const rarityHex = card.rarity === 'gold' ? '#FACC15' : card.rarity === 'epic' ? '#FF1E56' : card.rarity === 'mythic' ? '#A855F7' : '#4ADE80'}
        {@const rarityBg = card.rarity === 'gold' ? 'rgba(250, 204, 21, 0.14)' : card.rarity === 'epic' ? 'rgba(255, 30, 86, 0.12)' : card.rarity === 'mythic' ? 'rgba(168, 85, 247, 0.12)' : 'rgba(74, 222, 128, 0.12)'}

        <div
          class="relative rounded-2xl bg-cyber-bunker/90 border p-3 flex flex-col justify-between transition-all duration-200 hover:-translate-y-1 hover:shadow-lg group overflow-hidden"
          style="border-color: {rarityHex}40; box-shadow: 0 4px 20px {rarityHex}15;"
        >
          <div class="absolute -top-10 -right-10 w-28 h-28 rounded-full blur-2xl pointer-events-none" style="background-color: {rarityHex}20;"></div>

          <div>
            <div class="flex items-center justify-between gap-2 relative z-10">
              <div class="flex items-center gap-1.5">
                <span class="px-2 py-0.5 rounded-lg bg-cyber-void border border-slate-800 text-[11px] font-mono font-black text-slate-200">
                  {card.code}
                </span>
                <span
                  class="px-2 py-0.5 rounded-md text-[9px] font-headline font-black uppercase tracking-wider flex items-center gap-1"
                  style="background-color: {rarityBg}; color: {rarityHex}; border: 1px solid {rarityHex}50;"
                >
                  {#if card.rarity === 'gold'}
                    <span class="text-amber-400 animate-pulse">👑</span> GOLD (JACKPOT)
                  {:else if card.rarity === 'epic'}
                    EPIK
                  {:else if card.rarity === 'mythic'}
                    MIFIK
                  {:else}
                    STANDART
                  {/if}
                </span>
              </div>
              <div class="flex items-center gap-1">
                <span class="text-[10px] font-mono font-bold text-slate-400">
                  LVL {cardIndex + 1}
                </span>
                {#if card.id > 25}
                  <span class="px-1.5 py-0.5 rounded bg-amber-500/20 text-amber-400 text-[8px] font-bold border border-amber-500/40">
                    MAXSUS
                  </span>
                {/if}
              </div>
            </div>

            <div class="relative w-full h-36 mt-2.5 rounded-xl bg-cyber-void/80 border border-slate-800 overflow-hidden flex items-center justify-center group-hover:border-slate-700 transition-colors">
              {#if card.image}
                <img
                  src={card.image}
                  alt={card.code}
                  class="w-full h-full object-contain p-1 transition-transform duration-300 group-hover:scale-105"
                  loading="lazy"
                  on:error={(e) => { e.target.style.display = 'none'; }}
                />
              {/if}
              <div class="absolute bottom-1.5 left-2 px-1.5 py-0.5 rounded bg-black/70 backdrop-blur-sm text-[9px] font-mono text-slate-300 border border-white/10 truncate max-w-[90%]">
                {card.weaponTag || 'TACTICAL WEAPON'}
              </div>
            </div>

            <div class="mt-2.5 space-y-0.5">
              <h4 class="font-headline font-black text-xs sm:text-sm text-slate-100 truncate tracking-wide">
                {getCardLocalizedName(card, 'uz')}
              </h4>
              <p class="text-[10px] font-mono text-slate-400 truncate">
                {getCardLocalizedSubtitle(card, 'uz')}
              </p>
            </div>

            <div class="mt-2.5 p-2 rounded-xl bg-cyber-void/60 border border-slate-800/80 space-y-1">
              <div class="flex items-center justify-between text-[9px] font-mono">
                <span class="text-rose-400 font-bold">ATK</span>
                <div class="flex-1 mx-2 bg-slate-800 h-1.5 rounded-full overflow-hidden">
                  <div class="h-full bg-rose-500 rounded-full" style="width: {card.stats?.atk || 90}%"></div>
                </div>
                <span class="text-slate-300 font-bold">{card.stats?.atk || 90}</span>
              </div>
              <div class="flex items-center justify-between text-[9px] font-mono">
                <span class="text-cyan-400 font-bold">DEF</span>
                <div class="flex-1 mx-2 bg-slate-800 h-1.5 rounded-full overflow-hidden">
                  <div class="h-full bg-cyan-400 rounded-full" style="width: {card.stats?.def || 88}%"></div>
                </div>
                <span class="text-slate-300 font-bold">{card.stats?.def || 88}</span>
              </div>
              <div class="flex items-center justify-between text-[9px] font-mono">
                <span class="text-amber-400 font-bold">SPD</span>
                <div class="flex-1 mx-2 bg-slate-800 h-1.5 rounded-full overflow-hidden">
                  <div class="h-full bg-amber-400 rounded-full" style="width: {card.stats?.spd || 92}%"></div>
                </div>
                <span class="text-slate-300 font-bold">{card.stats?.spd || 92}</span>
              </div>
            </div>
          </div>

          <div class="mt-3 pt-2.5 border-t border-slate-800/80 space-y-2">
            <div class="flex items-center justify-between gap-1.5 p-1.5 px-2 rounded-xl bg-cyber-void border {hasCustomLimit ? 'border-amber-500/40 bg-amber-500/5' : 'border-slate-800'}">
              <div class="flex items-center gap-1 min-w-0">
                <span class="text-amber-400 text-xs">🪙</span>
                <span class="text-[11px] font-mono font-black text-amber-300 truncate">
                  {cardCoinLimit.toLocaleString()} Coin
                </span>
              </div>
              {#if hasCustomLimit}
                <span class="px-1.5 py-0.2 rounded bg-amber-500/20 text-amber-400 text-[8px] font-bold border border-amber-500/30 whitespace-nowrap">
                  Qo'lda
                </span>
              {:else}
                <span class="text-[8px] font-mono text-slate-500 whitespace-nowrap">
                  Avto (2x)
                </span>
              {/if}
            </div>

            <div class="flex items-center justify-end gap-1.5">
              <button
                type="button"
                on:click={() => openEditCardModal(card)}
                class="flex-1 py-1 rounded-lg bg-cyber-void hover:bg-slate-800 border border-slate-700 text-slate-300 text-[10px] font-headline font-bold flex items-center justify-center gap-1 transition-all"
              >
                <AdminIcon name="edit" size={12} color="#94a3b8" />
                <span>Tahrirlash</span>
              </button>

              {#if card.id > 25}
                <button
                  type="button"
                  on:click={() => handleDeleteCard(card)}
                  class="p-1 rounded-lg bg-rose-500/10 hover:bg-rose-500/20 border border-rose-500/30 text-rose-400 transition-all"
                  title="Kartani o'chirish"
                >
                  <AdminIcon name="trash" size={13} color="#f43f5e" />
                </button>
              {/if}
            </div>
          </div>
        </div>
      {/each}
    </div>
  {/if}

  <!-- ==================== TAB 2: KELGUSI MUSOBAQA QORALAMASI (STAGING DESK) ==================== -->
  {#if activeTab === 'draft'}
    <!-- Staging Telemetry Cockpit -->
    <div class="p-4 rounded-2xl bg-gradient-to-r from-amber-950/30 via-cyber-surface to-slate-900 border border-amber-500/30 space-y-4">
      <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <div class="flex items-center gap-2">
            <span class="px-2.5 py-0.5 rounded-full bg-amber-500/20 text-amber-300 border border-amber-500/40 font-mono text-xs font-bold">
              🛠️ STAGING DESK // KELGUSI MUSOBAQA #{stagingSummary ? stagingSummary.draft_season_number : 2}
            </span>
            <span class="text-xs font-mono text-slate-400">
              (Jami: {draftCards.length}/25 slot)
            </span>
          </div>
          <p class="text-xs font-mono text-slate-300 mt-1">
            Yangi musobaqa boshlanishidan oldin 25-talik kartalar qoralamasini to'liq tayyorlash, arxivdan reprint qilish va 1-klik bilan aktivlashtirish
          </p>
        </div>

        <div class="flex items-center gap-2 flex-wrap">
          <button
            type="button"
            on:click={handleInitDraft}
            disabled={isInitDraftLoading}
            class="px-3 py-1.5 rounded-xl bg-slate-800 hover:bg-slate-700 border border-slate-700 text-xs font-mono text-slate-200 flex items-center gap-1.5 transition-all disabled:opacity-50"
            title="Faol kartalardan qoralamaga yangi nusxa olish"
          >
            <span>⚡ Faol Kartalardan Nusxalash</span>
          </button>

          <button
            type="button"
            on:click={() => isRolloverModalOpen = true}
            disabled={draftCards.length < 25}
            class="px-4 py-2 rounded-xl bg-gradient-to-r from-emerald-600 to-teal-500 hover:from-emerald-500 hover:to-teal-400 text-white font-headline font-black text-xs shadow-[0_0_20px_rgba(16,185,129,0.35)] flex items-center gap-2 transition-all disabled:opacity-50"
          >
            <span>🚀 Musobaqa Kartalarini Aktivlashtirish (Rollover)</span>
          </button>
        </div>
      </div>

      <!-- Grid Completion Progress Bar -->
      {#if stagingSummary}
        {@const readyPct = Math.round(((stagingSummary.draft_ready_count || 0) / 25) * 100)}
        <div class="p-3 rounded-xl bg-cyber-void/80 border border-slate-800 space-y-1.5">
          <div class="flex items-center justify-between text-xs font-mono">
            <span class="text-slate-300 font-bold flex items-center gap-1.5">
              <span>🎯 5x5 Mystery Grid Tayyorligi:</span>
              <span class="text-amber-400">{stagingSummary.draft_ready_count || 0} / 25 Slot</span>
            </span>
            <span class="{readyPct === 100 ? 'text-emerald-400 font-black' : 'text-amber-400'} font-bold">
              {readyPct}% TAYYOR
            </span>
          </div>
          <div class="w-full bg-slate-800 h-2.5 rounded-full overflow-hidden">
            <div
              class="h-full bg-gradient-to-r from-amber-500 to-emerald-400 transition-all duration-500"
              style="width: {readyPct}%"
            ></div>
          </div>
        </div>
      {/if}
    </div>

    <!-- 5x5 Tactical Staging Grid (25 Slots) -->
    {#if isLoadingDraft}
      <div class="p-12 text-center text-slate-400 font-mono text-xs animate-pulse">
        ⏳ Kelgusi musobaqa qoralama kartalari yuklanmoqda...
      </div>
    {:else}
      <div class="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-5 gap-3">
        {#each Array(25) as _, slotIdx}
          {@const slotNum = slotIdx + 1}
          {@const card = draftCards.find(c => c.grid_position === slotNum)}
          {@const badge = card ? getRarityBadgeInfo(card.rarity) : null}

          <div
            class="relative rounded-2xl bg-cyber-surface/90 border p-3 flex flex-col justify-between transition-all duration-200 hover:border-amber-400/50 group overflow-hidden"
            style="border-color: {card ? badge.border : 'rgba(51, 65, 85, 0.4)'}; min-height: 280px;"
          >
            <!-- Slot Header -->
            <div>
              <div class="flex items-center justify-between">
                <span class="px-2 py-0.5 rounded-md bg-cyber-void border border-slate-800 text-[10px] font-mono font-black text-amber-400">
                  SLOT #{slotNum < 10 ? '0' + slotNum : slotNum}
                </span>

                {#if card}
                  <span
                    class="px-1.5 py-0.5 rounded text-[8px] font-headline font-bold uppercase tracking-wider"
                    style="background-color: {badge.bg}; color: {badge.color}; border: 1px solid {badge.border};"
                  >
                    {badge.name}
                  </span>
                {:else}
                  <span class="px-1.5 py-0.5 rounded bg-rose-500/20 text-rose-400 border border-rose-500/40 text-[8px] font-mono font-bold">
                    ⚠️ BO'SH
                  </span>
                {/if}
              </div>

              <!-- Card Thumbnail -->
              <div class="relative w-full h-28 mt-2 rounded-xl bg-cyber-void border border-slate-800 overflow-hidden flex items-center justify-center">
                {#if card && card.image_url}
                  <img
                    src={card.image_url}
                    alt={card.code}
                    class="w-full h-full object-contain p-1 group-hover:scale-105 transition-transform"
                    loading="lazy"
                    on:error={(e) => { e.target.style.display = 'none'; }}
                  />
                {:else}
                  <div class="text-center p-2 text-slate-500 text-[10px] font-mono">
                    <span class="text-xl block mb-1">🎴</span>
                    <span>Karta tanlanmagan</span>
                  </div>
                {/if}

                {#if card && card.code}
                  <div class="absolute bottom-1 right-1 px-1.5 py-0.5 rounded bg-black/80 font-mono text-[8px] text-slate-300">
                    {card.code}
                  </div>
                {/if}
              </div>

              <!-- Name & Subtitle -->
              <div class="mt-2 space-y-0.5">
                <h4 class="font-headline font-bold text-xs text-slate-100 truncate">
                  {card ? card.name_uz : `Slot #${slotNum}`}
                </h4>
                <p class="text-[9px] font-mono text-slate-400 truncate">
                  {card ? (card.weaponTag || card.subtitle_uz || 'TACTICAL WEAPON') : "Ushbu slot bo'sh"}
                </p>
              </div>

              <!-- Stats & Cost -->
              {#if card}
                <div class="mt-2 p-1.5 rounded-lg bg-cyber-void border border-slate-800/80 flex items-center justify-between text-[9px] font-mono">
                  <span class="text-amber-400 font-bold">🪙 {(card.coin_cost || 2000).toLocaleString()}</span>
                  <span class="text-slate-400">OVR {card.rating || 90}</span>
                </div>
              {/if}
            </div>

            <!-- Actions -->
            <div class="mt-2.5 pt-2 border-t border-slate-800 flex items-center gap-1.5">
              {#if card}
                <button
                  type="button"
                  on:click={() => openEditDraftModal(card)}
                  class="flex-1 py-1 rounded-lg bg-cyber-void hover:bg-slate-800 border border-slate-700 text-slate-300 text-[10px] font-headline font-bold flex items-center justify-center gap-1 transition-all"
                >
                  <AdminIcon name="edit" size={11} color="#94a3b8" />
                  <span>Tahrirlash</span>
                </button>
              {/if}

              <button
                type="button"
                on:click={() => openReprintModal(slotNum)}
                class="flex-1 py-1 rounded-lg bg-cyan-500/10 hover:bg-cyan-500/20 border border-cyan-500/30 text-cyan-300 text-[10px] font-headline font-bold flex items-center justify-center gap-1 transition-all"
                title="Arxivdan ushbu slotga kartani ko'chirish"
              >
                <span>📑 Arxivdan</span>
              </button>
            </div>
          </div>
        {/each}
      </div>
    {/if}
  {/if}

  <!-- ==================== TAB 3: ARXIV HUBI (ARCHIVED CARDS) ==================== -->
  {#if activeTab === 'archive'}
    <div class="p-4 rounded-2xl bg-gradient-to-r from-cyan-950/30 via-cyber-surface to-slate-900 border border-cyan-500/30 space-y-3">
      <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h3 class="font-headline font-black text-xs sm:text-sm text-cyan-300 uppercase tracking-wider flex items-center gap-2">
            <span>🏛️</span>
            <span>TARIXIY MUSOBAQALAR VA ARXIVLANGAN KARTALAR GALEREYASI</span>
          </h3>
          <p class="text-[10px] sm:text-[11px] font-mono text-slate-400 mt-0.5">
            O'tgan mavsumlarda o'ynalgan barcha kartalarni ko'rish, qidirish va yangi musobaqa qoralamasiga 1-klik bilan qayta ishlatish (reprint)
          </p>
        </div>

        {#if stagingSummary}
          <div class="px-3 py-1.5 rounded-xl bg-cyan-500/10 border border-cyan-500/30 font-mono text-xs text-cyan-300">
            Arxivda: <strong class="text-white">{stagingSummary.archived_cards_count || 0}</strong> ta karta
          </div>
        {/if}
      </div>

      <!-- Filters Toolbar -->
      <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-2.5 pt-2 border-t border-slate-800">
        <div class="relative flex-1 min-w-[200px]">
          <span class="absolute left-3 top-1/2 -translate-y-1/2 text-slate-500">
            <AdminIcon name="search" size={14} />
          </span>
          <input
            type="text"
            placeholder="Arxivdan qidiruv: Valkiriya, FX-01..."
            bind:value={archiveSearchQuery}
            class="w-full pl-8 pr-8 py-1.5 bg-cyber-void border border-slate-700 rounded-xl text-xs text-slate-200 placeholder-slate-500 focus:border-cyan-500 focus:outline-none font-mono"
          />
        </div>

        <div class="flex items-center gap-2 flex-wrap">
          <!-- Season Filter -->
          <select
            bind:value={archiveSeasonFilter}
            on:change={loadArchivedCards}
            class="px-2.5 py-1.5 bg-cyber-void border border-slate-700 rounded-xl text-xs font-mono text-slate-200 focus:border-cyan-500 focus:outline-none"
          >
            <option value="all">Barcha Mavsumlar</option>
            <option value="1">Mavsum #1</option>
            <option value="2">Mavsum #2</option>
            <option value="3">Mavsum #3</option>
          </select>

          <!-- Rarity Filter -->
          <select
            bind:value={archiveRarityFilter}
            on:change={loadArchivedCards}
            class="px-2.5 py-1.5 bg-cyber-void border border-slate-700 rounded-xl text-xs font-mono text-slate-200 focus:border-cyan-500 focus:outline-none"
          >
            <option value="all">Barcha Rarity</option>
            <option value="standard">🟢 Standart</option>
            <option value="mythic">🟣 Mifik</option>
            <option value="gold">🟡 Gold</option>
            <option value="epic">🔴 Epik</option>
          </select>
        </div>
      </div>
    </div>

    <!-- Archived Cards Grid -->
    {#if isLoadingArchive}
      <div class="p-12 text-center text-slate-400 font-mono text-xs animate-pulse">
        ⏳ Arxivlangan kartalar yuklanmoqda...
      </div>
    {:else if filteredArchivedCards.length === 0}
      <div class="p-12 text-center text-slate-400 font-mono text-xs bg-cyber-surface rounded-2xl border border-slate-800">
        📭 Arxivda hozircha kartalar mavjud emas. (Yangi musobaqa Rollover qilinganda avvalgi kartalar shu yerda jamlanadi).
      </div>
    {:else}
      <div class="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 xl:grid-cols-4 gap-3 sm:gap-4">
        {#each filteredArchivedCards as card (card.id)}
          {@const badge = getRarityBadgeInfo(card.rarity)}
          <div
            class="relative rounded-2xl bg-cyber-surface/90 border p-3 flex flex-col justify-between transition-all duration-200 hover:-translate-y-1 hover:shadow-lg group overflow-hidden"
            style="border-color: {badge.border};"
          >
            <div>
              <div class="flex items-center justify-between gap-2">
                <span class="px-2 py-0.5 rounded-lg bg-cyber-void border border-slate-800 text-[11px] font-mono font-black text-slate-200">
                  {card.code}
                </span>
                <span
                  class="px-2 py-0.5 rounded-md text-[9px] font-headline font-black uppercase tracking-wider"
                  style="background-color: {badge.bg}; color: {badge.color}; border: 1px solid {badge.border};"
                >
                  {badge.name}
                </span>
              </div>

              <div class="relative w-full h-36 mt-2 rounded-xl bg-cyber-void border border-slate-800 overflow-hidden flex items-center justify-center">
                {#if card.image_url}
                  <img
                    src={card.image_url}
                    alt={card.code}
                    class="w-full h-full object-contain p-1 group-hover:scale-105 transition-transform"
                    loading="lazy"
                    on:error={(e) => { e.target.style.display = 'none'; }}
                  />
                {/if}
                <div class="absolute top-1.5 left-1.5 px-2 py-0.5 rounded bg-black/80 font-mono text-[9px] text-cyan-300 border border-cyan-500/30">
                  Mavsum #{card.season_number}
                </div>
              </div>

              <div class="mt-2.5 space-y-0.5">
                <h4 class="font-headline font-black text-xs sm:text-sm text-slate-100 truncate">
                  {card.name_uz}
                </h4>
                <p class="text-[10px] font-mono text-slate-400 truncate">
                  {card.weaponTag || card.subtitle_uz || 'TACTICAL WEAPON'}
                </p>
              </div>

              <!-- Reused Telemetry -->
              <div class="mt-2 p-2 rounded-xl bg-cyber-void/80 border border-slate-800 flex items-center justify-between text-[10px] font-mono">
                <span class="text-slate-400">Qayta ishlatilgan:</span>
                <span class="text-cyan-400 font-bold">{card.times_reused || 0} marta</span>
              </div>
            </div>

            <!-- Action -->
            <div class="mt-3 pt-2.5 border-t border-slate-800">
              <button
                type="button"
                on:click={() => openReprintModal(card.grid_position || 1)}
                class="w-full py-1.5 rounded-xl bg-gradient-to-r from-cyan-600 to-blue-600 hover:from-cyan-500 hover:to-blue-500 text-white font-headline font-bold text-[11px] flex items-center justify-center gap-1.5 transition-all shadow-[0_0_10px_rgba(6,182,212,0.25)]"
              >
                <span>➕ Qoralamaga Reprint Qilish</span>
              </button>
            </div>
          </div>
        {/each}
      </div>
    {/if}
  {/if}
</div>

<!-- ==================== MODAL 1: COIN LIMITS CONFIGURATION ==================== -->
{#if isCoinLimitsModalOpen}
  <div class="fixed inset-0 z-50 bg-black/85 backdrop-blur-md flex items-center justify-center p-3 sm:p-4 animate-fade-in">
    <div class="w-full max-w-xl bg-cyber-surface border border-amber-500/40 rounded-2xl shadow-2xl p-4 sm:p-5 flex flex-col max-h-[90vh] overflow-hidden">
      <div class="flex items-center justify-between border-b border-slate-800 pb-3 flex-shrink-0">
        <div class="flex items-center gap-2.5">
          <div class="w-8 h-8 rounded-xl bg-amber-500/10 border border-amber-500/30 flex items-center justify-center text-amber-400">
            <AdminIcon name="settings" size={16} color="#fbbf24" />
          </div>
          <div>
            <h3 class="font-headline font-black text-xs sm:text-sm text-slate-100 uppercase tracking-wide">
              KARTA OCHISH COIN LIMITLARI
            </h3>
            <p class="text-[10px] font-mono text-slate-400">
              O'yinchilar kartalarni ochishi uchun zarur bo'lgan FX Coin talabini sozlash
            </p>
          </div>
        </div>
        <button
          type="button"
          on:click={() => isCoinLimitsModalOpen = false}
          class="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 transition-colors"
        >
          <AdminIcon name="close" size={16} />
        </button>
      </div>

      <div class="overflow-y-auto space-y-4 py-3 flex-1 text-xs font-mono pr-1">
        <div class="p-3 rounded-xl bg-cyber-bunker border border-slate-800 space-y-3">
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label for="base-coins-input" class="block text-slate-400 text-[10px] uppercase font-bold mb-1">
                Baza Limit (1-Daraja)
              </label>
              <input
                id="base-coins-input"
                type="number"
                min="100"
                step="500"
                bind:value={limitsBaseCoins}
                class="w-full px-3 py-1.5 bg-[#080c14] border border-slate-700 rounded-lg text-amber-400 font-bold focus:border-amber-400 focus:outline-none"
              />
            </div>

            <div>
              <label for="formula-mode-select" class="block text-slate-400 text-[10px] uppercase font-bold mb-1">
                Hisoblash Rejimi
              </label>
              <select
                id="formula-mode-select"
                bind:value={limitsFormulaMode}
                class="w-full px-3 py-1.5 bg-[#080c14] border border-slate-700 rounded-lg text-slate-200 focus:border-amber-400 focus:outline-none"
              >
                <option value="exponential">Avtomatik (Har daraja 2x)</option>
                <option value="manual">Faqat qo'lda kiritilgan limitlar</option>
              </select>
            </div>
          </div>

          <div class="pt-2 border-t border-slate-800/80 flex items-center justify-between gap-2 flex-wrap">
            <span class="text-[10px] text-slate-500 uppercase font-bold">Tezkor shablonlar:</span>
            <div class="flex items-center gap-1.5 flex-wrap">
              <button
                type="button"
                on:click={applyStandard2xLimits}
                class="px-2 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-300 text-[10px]"
              >
                Standard 2x
              </button>
              <button
                type="button"
                on:click={applyAdd2000Limits}
                class="px-2 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-300 text-[10px]"
              >
                +2,000 Coin
              </button>
              <button
                type="button"
                on:click={clearCustomLimits}
                class="px-2 py-1 rounded bg-rose-500/10 hover:bg-rose-500/20 text-rose-400 text-[10px] border border-rose-500/20"
              >
                Tozalash
              </button>
            </div>
          </div>
        </div>

        <div class="space-y-1.5">
          <div class="text-[10px] font-mono text-slate-400 uppercase font-bold px-1">
            Har Bir Karta Uchun Maxsus Limitlar:
          </div>
          <div class="space-y-1 max-h-64 overflow-y-auto pr-1">
            {#each allCards as card, idx (card.id)}
              {@const cid = String(card.id)}
              {@const rarityHex = card.rarity === 'gold' ? '#FACC15' : card.rarity === 'epic' ? '#FF1E56' : card.rarity === 'mythic' ? '#A855F7' : '#4ADE80'}
              <div class="flex items-center justify-between p-2 rounded-lg bg-cyber-bunker/60 border border-slate-800/80 text-xs">
                <div class="flex items-center gap-2 min-w-0">
                  <span class="w-6 text-[10px] font-bold text-slate-500 text-right">{idx + 1}.</span>
                  <span class="px-1.5 py-0.5 rounded bg-cyber-bunker text-[10px] font-mono font-bold text-slate-200 border border-slate-800">
                    {card.code}
                  </span>
                  <div class="min-w-0">
                    <div class="text-[11px] font-headline font-bold text-slate-200 truncate max-w-[130px] sm:max-w-[200px]">
                      {getCardLocalizedName(card, 'uz')}
                    </div>
                    <div class="text-[9px] font-mono uppercase" style="color: {rarityHex}">
                      {card.rarity}
                    </div>
                  </div>
                </div>

                <div class="flex items-center gap-2 flex-shrink-0">
                  <span class="text-amber-400 text-xs">🪙</span>
                  <input
                    type="number"
                    min="0"
                    step="500"
                    placeholder="Avto (2x)"
                    bind:value={limitsCustomValues[cid]}
                    class="w-28 sm:w-36 px-2.5 py-1 bg-[#080c14] border border-slate-700 rounded-lg text-slate-100 font-bold font-mono focus:border-amber-400 focus:outline-none text-right text-xs"
                  />
                  {#if limitsCustomValues[cid]}
                    <button
                      type="button"
                      on:click={() => { delete limitsCustomValues[cid]; limitsCustomValues = { ...limitsCustomValues }; }}
                      class="text-slate-500 hover:text-rose-400 text-xs px-1"
                      title="Ushbu limitni tozalash"
                    >
                      ✕
                    </button>
                  {/if}
                </div>
              </div>
            {/each}
          </div>
        </div>
      </div>

      <div class="pt-3 border-t border-slate-800 flex items-center justify-end gap-2 flex-shrink-0">
        <button
          type="button"
          on:click={() => isCoinLimitsModalOpen = false}
          class="px-3.5 py-1.5 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-300 font-mono text-[11px]"
        >
          Bekor qilish
        </button>
        <button
          type="button"
          on:click={handleSaveCoinLimits}
          disabled={isSavingCardsConfig}
          class="px-4 py-1.5 rounded-xl bg-amber-400 hover:bg-amber-300 text-cyber-void font-headline font-bold text-[11px] shadow-neon-amber disabled:opacity-50 transition-all flex items-center gap-1.5"
        >
          {#if isSavingCardsConfig}
            <span>Saqlanmoqda...</span>
          {:else}
            <span>💾 Limitlarni Saqlash</span>
          {/if}
        </button>
      </div>
    </div>
  </div>
{/if}

<!-- ==================== MODAL 2: ADD / EDIT PUBG CARD (ACTIVE) ==================== -->
{#if isCardModalOpen}
  <div class="fixed inset-0 z-50 bg-black/85 backdrop-blur-md flex items-center justify-center p-3 sm:p-4 animate-fade-in">
    <div class="w-full max-w-2xl bg-cyber-surface border border-purple-500/40 rounded-2xl shadow-2xl p-4 sm:p-5 flex flex-col max-h-[92vh] overflow-hidden">
      <div class="flex items-center justify-between border-b border-slate-800 pb-3 flex-shrink-0">
        <div class="flex items-center gap-2.5">
          <div class="w-8 h-8 rounded-xl bg-purple-500/10 border border-purple-500/30 flex items-center justify-center text-purple-400">
            <AdminIcon name="edit" size={16} color="#a855f7" />
          </div>
          <div>
            <h3 class="font-headline font-black text-xs sm:text-sm text-slate-100 uppercase tracking-wide">
              {editingCard ? `KARTANI TAHRIRLASH (${cardForm.code})` : "YANGI PUBG KARTASI QO'SHISH"}
            </h3>
            <p class="text-[10px] font-mono text-slate-400">
              Karta kodi, kamyobligi, ko'p tilli nomlari va stats parametrlarini belgilash
            </p>
          </div>
        </div>
        <button
          type="button"
          on:click={() => isCardModalOpen = false}
          class="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 transition-colors"
        >
          <AdminIcon name="close" size={16} />
        </button>
      </div>

      <div class="overflow-y-auto space-y-3.5 py-3 flex-1 text-xs font-mono pr-1">
        <div class="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
          <div>
            <label for="card-code-input" class="block text-slate-400 text-[10px] uppercase font-bold mb-1">Karta Kodi</label>
            <input
              id="card-code-input"
              type="text"
              bind:value={cardForm.code}
              placeholder="FX-26"
              class="w-full px-2.5 py-1.5 bg-[#080c14] border border-slate-700 rounded-lg text-slate-100 font-bold focus:border-purple-500 focus:outline-none"
            />
          </div>

          <div>
            <label for="card-rarity-select" class="block text-slate-400 text-[10px] uppercase font-bold mb-1">Kamyoblik (Rarity)</label>
            <select
              id="card-rarity-select"
              bind:value={cardForm.rarity}
              class="w-full px-2 py-1.5 bg-[#080c14] border border-slate-700 rounded-lg text-slate-200 focus:border-purple-500 focus:outline-none font-bold"
            >
              <option value="standard">🟢 Standart (70%)</option>
              <option value="mythic">🟣 Mifik (22%)</option>
              <option value="gold">🟡 Gold Jackpot (VIP)</option>
              <option value="epic">🔴 Epik (8%)</option>
            </select>
          </div>

          <div>
            <label for="card-rating-input" class="block text-slate-400 text-[10px] uppercase font-bold mb-1">OVR Rating</label>
            <input
              id="card-rating-input"
              type="number"
              min="50"
              max="99"
              bind:value={cardForm.rating}
              class="w-full px-2.5 py-1.5 bg-[#080c14] border border-slate-700 rounded-lg text-slate-100 font-bold focus:border-purple-500 focus:outline-none text-right"
            />
          </div>

          <div>
            <label for="card-limit-input" class="block text-slate-400 text-[10px] uppercase font-bold mb-1">Coin Limiti (🪙)</label>
            <input
              id="card-limit-input"
              type="number"
              min="0"
              step="500"
              bind:value={cardForm.coin_limit}
              class="w-full px-2.5 py-1.5 bg-[#080c14] border border-slate-700 rounded-lg text-amber-400 font-bold focus:border-amber-400 focus:outline-none text-right"
            />
          </div>
        </div>

        <div class="p-2.5 rounded-xl bg-cyber-bunker border border-slate-800 space-y-2">
          <div class="text-[10px] text-purple-400 uppercase font-bold">Karta Nomi (3 Tilda):</div>
          <div class="grid grid-cols-1 sm:grid-cols-3 gap-2">
            <div>
              <label for="card-name-uz" class="block text-slate-500 text-[9px] mb-0.5">O'zbekcha (UZ)*</label>
              <input
                id="card-name-uz"
                type="text"
                bind:value={cardForm.name_uz}
                placeholder="VALKIRIYA M416"
                class="w-full px-2 py-1 bg-[#080c14] border border-slate-700 rounded text-slate-100 focus:border-purple-500 focus:outline-none text-xs"
              />
            </div>
            <div>
              <label for="card-name-ru" class="block text-slate-500 text-[9px] mb-0.5">Ruscha (RU)</label>
              <input
                id="card-name-ru"
                type="text"
                bind:value={cardForm.name_ru}
                placeholder="ВАЛЬКИРИЯ M416"
                class="w-full px-2 py-1 bg-[#080c14] border border-slate-700 rounded text-slate-100 focus:border-purple-500 focus:outline-none text-xs"
              />
            </div>
            <div>
              <label for="card-name-en" class="block text-slate-500 text-[9px] mb-0.5">Inglizcha (EN)</label>
              <input
                id="card-name-en"
                type="text"
                bind:value={cardForm.name_en}
                placeholder="VALKYRIE M416"
                class="w-full px-2 py-1 bg-[#080c14] border border-slate-700 rounded text-slate-100 focus:border-purple-500 focus:outline-none text-xs"
              />
            </div>
          </div>
        </div>

        <div class="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
          <div>
            <label for="card-weapontag-input" class="block text-slate-400 text-[10px] uppercase font-bold mb-1">Qurol Tegi</label>
            <input
              id="card-weapontag-input"
              type="text"
              bind:value={cardForm.weaponTag}
              placeholder="AR // 5.56MM HIGH MOBILITY"
              class="w-full px-2.5 py-1.5 bg-[#080c14] border border-slate-700 rounded-lg text-slate-200 focus:border-purple-500 focus:outline-none"
            />
          </div>

          <div>
            <label for="card-image-input" class="block text-slate-400 text-[10px] uppercase font-bold mb-1">Rasm URL</label>
            <input
              id="card-image-input"
              type="text"
              bind:value={cardForm.image}
              placeholder="/images/cards/card_01.png"
              class="w-full px-2.5 py-1.5 bg-[#080c14] border border-slate-700 rounded-lg text-slate-200 focus:border-purple-500 focus:outline-none text-xs"
            />
          </div>
        </div>

        <div class="p-2.5 rounded-xl bg-cyber-bunker border border-slate-800 space-y-2">
          <div class="text-[10px] text-slate-400 uppercase font-bold">Taktik Xarakteristikalar (Stats 50-99):</div>
          <div class="grid grid-cols-3 gap-2">
            <div>
              <label for="card-atk-input" class="block text-rose-400 text-[9px] font-bold mb-0.5">ATK</label>
              <input
                id="card-atk-input"
                type="number"
                min="50"
                max="99"
                bind:value={cardForm.atk}
                class="w-full px-2 py-1 bg-[#080c14] border border-slate-700 rounded text-slate-100 font-bold focus:border-rose-500 focus:outline-none text-right text-xs"
              />
            </div>
            <div>
              <label for="card-def-input" class="block text-cyan-400 text-[9px] font-bold mb-0.5">DEF</label>
              <input
                id="card-def-input"
                type="number"
                min="50"
                max="99"
                bind:value={cardForm.def}
                class="w-full px-2 py-1 bg-[#080c14] border border-slate-700 rounded text-slate-100 font-bold focus:border-cyan-500 focus:outline-none text-right text-xs"
              />
            </div>
            <div>
              <label for="card-spd-input" class="block text-amber-400 text-[9px] font-bold mb-0.5">SPD</label>
              <input
                id="card-spd-input"
                type="number"
                min="50"
                max="99"
                bind:value={cardForm.spd}
                class="w-full px-2 py-1 bg-[#080c14] border border-slate-700 rounded text-slate-100 font-bold focus:border-amber-500 focus:outline-none text-right text-xs"
              />
            </div>
          </div>
        </div>
      </div>

      <div class="pt-3 border-t border-slate-800 flex items-center justify-end gap-2 flex-shrink-0">
        <button
          type="button"
          on:click={() => isCardModalOpen = false}
          class="px-3.5 py-1.5 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-300 font-mono text-[11px]"
        >
          Bekor qilish
        </button>
        <button
          type="button"
          on:click={handleSaveCard}
          disabled={isCardSaving}
          class="px-4 py-1.5 rounded-xl bg-gradient-to-r from-purple-600 to-fuchsia-600 hover:from-purple-500 hover:to-fuchsia-500 text-white font-headline font-bold text-[11px] shadow-neon-purple disabled:opacity-50 transition-all flex items-center gap-1.5"
        >
          {#if isCardSaving}
            <span>Saqlanmoqda...</span>
          {:else}
            <span>💾 Kartani Saqlash</span>
          {/if}
        </button>
      </div>
    </div>
  </div>
{/if}

<!-- ==================== MODAL 3: EDIT DRAFT CARD (STAGING) ==================== -->
{#if isDraftModalOpen}
  <div class="fixed inset-0 z-50 bg-black/85 backdrop-blur-md flex items-center justify-center p-3 sm:p-4 animate-fade-in">
    <div class="w-full max-w-2xl bg-cyber-surface border border-amber-500/40 rounded-2xl shadow-2xl p-4 sm:p-5 flex flex-col max-h-[92vh] overflow-hidden">
      <div class="flex items-center justify-between border-b border-slate-800 pb-3 flex-shrink-0">
        <div class="flex items-center gap-2.5">
          <div class="w-8 h-8 rounded-xl bg-amber-500/10 border border-amber-500/30 flex items-center justify-center text-amber-400">
            <AdminIcon name="edit" size={16} color="#f59e0b" />
          </div>
          <div>
            <h3 class="font-headline font-black text-xs sm:text-sm text-slate-100 uppercase tracking-wide">
              QORALAMA KARTANI TAHRIRLASH (SLOT #{draftCardForm.grid_position})
            </h3>
            <p class="text-[10px] font-mono text-slate-400">
              Kelgusi musobaqa uchun karta parametrlarini sozlash
            </p>
          </div>
        </div>
        <button
          type="button"
          on:click={() => isDraftModalOpen = false}
          class="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 transition-colors"
        >
          <AdminIcon name="close" size={16} />
        </button>
      </div>

      <div class="overflow-y-auto space-y-3.5 py-3 flex-1 text-xs font-mono pr-1">
        <div class="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
          <div>
            <label for="draft-code-input" class="block text-slate-400 text-[10px] uppercase font-bold mb-1">Karta Kodi</label>
            <input
              id="draft-code-input"
              type="text"
              bind:value={draftCardForm.code}
              class="w-full px-2.5 py-1.5 bg-[#080c14] border border-slate-700 rounded-lg text-slate-100 font-bold focus:border-amber-500 focus:outline-none"
            />
          </div>

          <div>
            <label for="draft-rarity-select" class="block text-slate-400 text-[10px] uppercase font-bold mb-1">Kamyoblik (Rarity)</label>
            <select
              id="draft-rarity-select"
              bind:value={draftCardForm.rarity}
              class="w-full px-2 py-1.5 bg-[#080c14] border border-slate-700 rounded-lg text-slate-200 focus:border-amber-500 focus:outline-none font-bold"
            >
              <option value="standard">🟢 Standart</option>
              <option value="mythic">🟣 Mifik</option>
              <option value="gold">🟡 Gold (Jackpot)</option>
              <option value="epic">🔴 Epik</option>
            </select>
          </div>

          <div>
            <label for="draft-rating-input" class="block text-slate-400 text-[10px] uppercase font-bold mb-1">OVR Rating</label>
            <input
              id="draft-rating-input"
              type="number"
              min="50"
              max="99"
              bind:value={draftCardForm.rating}
              class="w-full px-2.5 py-1.5 bg-[#080c14] border border-slate-700 rounded-lg text-slate-100 font-bold focus:border-amber-500 focus:outline-none text-right"
            />
          </div>

          <div>
            <label for="draft-cost-input" class="block text-slate-400 text-[10px] uppercase font-bold mb-1">Ochish Narxi (🪙)</label>
            <input
              id="draft-cost-input"
              type="number"
              min="0"
              step="500"
              bind:value={draftCardForm.coin_cost}
              class="w-full px-2.5 py-1.5 bg-[#080c14] border border-slate-700 rounded-lg text-amber-400 font-bold focus:border-amber-400 focus:outline-none text-right"
            />
          </div>
        </div>

        <div class="p-2.5 rounded-xl bg-cyber-bunker border border-slate-800 space-y-2">
          <div class="text-[10px] text-amber-400 uppercase font-bold">Karta Nomi (3 Tilda):</div>
          <div class="grid grid-cols-1 sm:grid-cols-3 gap-2">
            <div>
              <label for="draft-name-uz" class="block text-slate-500 text-[9px] mb-0.5">O'zbekcha (UZ)*</label>
              <input
                id="draft-name-uz"
                type="text"
                bind:value={draftCardForm.name_uz}
                placeholder="VALKIRIYA M416"
                class="w-full px-2 py-1 bg-[#080c14] border border-slate-700 rounded text-slate-100 focus:border-amber-500 focus:outline-none text-xs"
              />
            </div>
            <div>
              <label for="draft-name-ru" class="block text-slate-500 text-[9px] mb-0.5">Ruscha (RU)</label>
              <input
                id="draft-name-ru"
                type="text"
                bind:value={draftCardForm.name_ru}
                placeholder="ВАЛЬКИРИЯ M416"
                class="w-full px-2 py-1 bg-[#080c14] border border-slate-700 rounded text-slate-100 focus:border-amber-500 focus:outline-none text-xs"
              />
            </div>
            <div>
              <label for="draft-name-en" class="block text-slate-500 text-[9px] mb-0.5">Inglizcha (EN)</label>
              <input
                id="draft-name-en"
                type="text"
                bind:value={draftCardForm.name_en}
                placeholder="VALKYRIE M416"
                class="w-full px-2 py-1 bg-[#080c14] border border-slate-700 rounded text-slate-100 focus:border-amber-500 focus:outline-none text-xs"
              />
            </div>
          </div>
        </div>

        <div class="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
          <div>
            <label for="draft-weapontag-input" class="block text-slate-400 text-[10px] uppercase font-bold mb-1">Qurol Tegi</label>
            <input
              id="draft-weapontag-input"
              type="text"
              bind:value={draftCardForm.weaponTag}
              placeholder="AR // 5.56MM HIGH MOBILITY"
              class="w-full px-2.5 py-1.5 bg-[#080c14] border border-slate-700 rounded-lg text-slate-200 focus:border-amber-500 focus:outline-none"
            />
          </div>

          <div>
            <label for="draft-image-input" class="block text-slate-400 text-[10px] uppercase font-bold mb-1">Rasm URL</label>
            <input
              id="draft-image-input"
              type="text"
              bind:value={draftCardForm.image_url}
              placeholder="/images/cards/card_01.png"
              class="w-full px-2.5 py-1.5 bg-[#080c14] border border-slate-700 rounded-lg text-slate-200 focus:border-amber-500 focus:outline-none text-xs"
            />
          </div>
        </div>

        <div class="p-2.5 rounded-xl bg-cyber-bunker border border-slate-800 space-y-2">
          <div class="text-[10px] text-slate-400 uppercase font-bold">Stats (50-99):</div>
          <div class="grid grid-cols-3 gap-2">
            <div>
              <label for="draft-atk-input" class="block text-rose-400 text-[9px] font-bold mb-0.5">ATK</label>
              <input
                id="draft-atk-input"
                type="number"
                min="50"
                max="99"
                bind:value={draftCardForm.atk}
                class="w-full px-2 py-1 bg-[#080c14] border border-slate-700 rounded text-slate-100 font-bold focus:border-rose-500 focus:outline-none text-right text-xs"
              />
            </div>
            <div>
              <label for="draft-def-input" class="block text-cyan-400 text-[9px] font-bold mb-0.5">DEF</label>
              <input
                id="draft-def-input"
                type="number"
                min="50"
                max="99"
                bind:value={draftCardForm.def}
                class="w-full px-2 py-1 bg-[#080c14] border border-slate-700 rounded text-slate-100 font-bold focus:border-cyan-500 focus:outline-none text-right text-xs"
              />
            </div>
            <div>
              <label for="draft-spd-input" class="block text-amber-400 text-[9px] font-bold mb-0.5">SPD</label>
              <input
                id="draft-spd-input"
                type="number"
                min="50"
                max="99"
                bind:value={draftCardForm.spd}
                class="w-full px-2 py-1 bg-[#080c14] border border-slate-700 rounded text-slate-100 font-bold focus:border-amber-500 focus:outline-none text-right text-xs"
              />
            </div>
          </div>
        </div>
      </div>

      <div class="pt-3 border-t border-slate-800 flex items-center justify-end gap-2 flex-shrink-0">
        <button
          type="button"
          on:click={() => isDraftModalOpen = false}
          class="px-3.5 py-1.5 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-300 font-mono text-[11px]"
        >
          Bekor qilish
        </button>
        <button
          type="button"
          on:click={handleSaveDraftCard}
          disabled={isDraftSaving}
          class="px-4 py-1.5 rounded-xl bg-gradient-to-r from-amber-500 to-amber-600 hover:from-amber-400 hover:to-amber-500 text-black font-headline font-black text-[11px] shadow-neon-amber disabled:opacity-50 transition-all flex items-center gap-1.5"
        >
          {#if isDraftSaving}
            <span>Saqlanmoqda...</span>
          {:else}
            <span>💾 Qoralamani Saqlash</span>
          {/if}
        </button>
      </div>
    </div>
  </div>
{/if}

<!-- ==================== MODAL 4: REPRINT FROM ARCHIVE TO SLOT ==================== -->
{#if isReprintModalOpen}
  <div class="fixed inset-0 z-50 bg-black/85 backdrop-blur-md flex items-center justify-center p-3 sm:p-4 animate-fade-in">
    <div class="w-full max-w-3xl bg-cyber-surface border border-cyan-500/40 rounded-2xl shadow-2xl p-4 sm:p-5 flex flex-col max-h-[90vh] overflow-hidden">
      <div class="flex items-center justify-between border-b border-slate-800 pb-3 flex-shrink-0">
        <div class="flex items-center gap-2.5">
          <div class="w-8 h-8 rounded-xl bg-cyan-500/10 border border-cyan-500/30 flex items-center justify-center text-cyan-400">
            <AdminIcon name="grid" size={16} color="#06b6d4" />
          </div>
          <div>
            <h3 class="font-headline font-black text-xs sm:text-sm text-slate-100 uppercase tracking-wide">
              ARXIVDAN REPRINT QILISH // SLOT #{reprintTargetSlot}
            </h3>
            <p class="text-[10px] font-mono text-slate-400">
              Ushbu slotga o'rnatish uchun o'tgan mavsumlar kartalaridan birini tanlang
            </p>
          </div>
        </div>
        <button
          type="button"
          on:click={() => isReprintModalOpen = false}
          class="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 transition-colors"
        >
          <AdminIcon name="close" size={16} />
        </button>
      </div>

      <!-- Search in Reprint Modal -->
      <div class="py-2 flex-shrink-0">
        <input
          type="text"
          placeholder="Arxivdan qidirish (nomi, kodi)..."
          bind:value={reprintSearchQuery}
          class="w-full px-3 py-1.5 bg-[#080c14] border border-slate-700 rounded-xl text-xs font-mono text-slate-200 placeholder-slate-500 focus:border-cyan-500 focus:outline-none"
        />
      </div>

      <!-- Catalog List -->
      <div class="overflow-y-auto space-y-2 py-2 flex-1 pr-1">
        {#if isLoadingReprintCatalog}
          <div class="p-8 text-center text-slate-400 font-mono text-xs animate-pulse">
            ⏳ Arxiv katalogi yuklanmoqda...
          </div>
        {:else if filteredReprintCatalog.length === 0}
          <div class="p-8 text-center text-slate-400 font-mono text-xs">
            Arxivda hozircha kartalar topilmadi.
          </div>
        {:else}
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-2">
            {#each filteredReprintCatalog as sourceCard}
              {@const badge = getRarityBadgeInfo(sourceCard.rarity)}
              <div class="p-2.5 rounded-xl bg-cyber-bunker border border-slate-800 hover:border-cyan-500/50 flex items-center justify-between gap-3 transition-colors">
                <div class="flex items-center gap-2.5 min-w-0">
                  <div class="w-12 h-14 rounded-lg bg-cyber-void border border-slate-800 overflow-hidden flex items-center justify-center flex-shrink-0">
                    {#if sourceCard.image_url}
                      <img src={sourceCard.image_url} alt={sourceCard.code} class="w-full h-full object-contain p-0.5" />
                    {:else}
                      <span class="text-xs">🎴</span>
                    {/if}
                  </div>
                  <div class="min-w-0">
                    <div class="flex items-center gap-1.5">
                      <span class="font-mono text-[10px] font-bold text-slate-400">{sourceCard.code}</span>
                      <span class="px-1.5 py-0.2 rounded text-[8px] font-bold" style="background-color: {badge.bg}; color: {badge.color};">
                        {badge.name}
                      </span>
                    </div>
                    <div class="font-headline font-bold text-xs text-slate-100 truncate mt-0.5">
                      {sourceCard.name_uz}
                    </div>
                    <div class="text-[9px] font-mono text-cyan-400 mt-0.5">
                      Mavsum #{sourceCard.season_number} (Ishlatilgan: {sourceCard.times_reused || 0})
                    </div>
                  </div>
                </div>

                <button
                  type="button"
                  on:click={() => handleSelectReprintCard(sourceCard)}
                  disabled={isReprinting}
                  class="px-3 py-1.5 rounded-lg bg-cyan-500 hover:bg-cyan-400 text-black font-headline font-bold text-xs flex-shrink-0 shadow-[0_0_10px_rgba(6,182,212,0.3)] disabled:opacity-50 transition-all"
                >
                  {#if isReprinting}
                    <span>Ko'chirilmoqda...</span>
                  {:else}
                    <span>Tanlash ➔</span>
                  {/if}
                </button>
              </div>
            {/each}
          </div>
        {/if}
      </div>

      <div class="pt-3 border-t border-slate-800 flex items-center justify-end flex-shrink-0">
        <button
          type="button"
          on:click={() => isReprintModalOpen = false}
          class="px-4 py-1.5 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-300 font-mono text-[11px]"
        >
          Yopish
        </button>
      </div>
    </div>
  </div>
{/if}

<!-- ==================== MODAL 5: ROLLOVER CONFIRMATION MODAL ==================== -->
{#if isRolloverModalOpen}
  <div class="fixed inset-0 z-50 bg-black/90 backdrop-blur-md flex items-center justify-center p-3 sm:p-4 animate-fade-in">
    <div class="w-full max-w-lg bg-cyber-surface border border-emerald-500/50 rounded-2xl shadow-2xl p-5 flex flex-col space-y-4">
      <div class="flex items-center gap-3">
        <div class="w-12 h-12 rounded-2xl bg-emerald-500/20 border border-emerald-500/40 flex items-center justify-center text-emerald-400 text-2xl flex-shrink-0 shadow-[0_0_20px_rgba(16,185,129,0.3)]">
          🚀
        </div>
        <div>
          <h3 class="font-headline font-black text-sm text-slate-100 uppercase tracking-wide">
            MUSOBAQA KARTALARINI AKTIVLASHTIRISH (ROLLOVER)
          </h3>
          <p class="text-[11px] font-mono text-emerald-400">
            Yangi musobaqa kartalari rasman jonli efirga uzatiladi
          </p>
        </div>
      </div>

      <div class="p-3.5 rounded-xl bg-cyber-bunker border border-slate-800 space-y-2.5 text-xs font-mono text-slate-300">
        <div class="font-bold text-slate-200">Ushbu amal quyidagi o'zgarishlarni amalga oshiradi:</div>
        <ul class="space-y-1.5 pl-4 list-disc text-slate-300 text-[11px]">
          <li>Joriy faol kartalar arxivlanadi (Arxiv Hubida saqlanadi).</li>
          <li>Tayyorlangan 25 ta qoralama karta rasman jonli efirga (Mystery Grid va o'yinchilar TMA ilovasiga) o'tkaziladi.</li>
          <li>O'yinchilar Mini App kesh konfiguratsiyasi bir zumda avtomatik yangilanadi.</li>
          <li>Keyingi musobaqa uchun yangi 25 ta qoralama slotlari zaxiralanadi.</li>
        </ul>
      </div>

      <label class="flex items-center gap-2.5 p-2 rounded-xl bg-cyber-void border border-slate-800 cursor-pointer">
        <input
          type="checkbox"
          bind:checked={rolloverAutoSeed}
          class="rounded border-slate-700 text-emerald-500 focus:ring-0"
        />
        <span class="text-xs font-mono text-slate-300">
          Rolloverdan so'ng keyingi mavsum uchun avtomatik yangi qoralama nusxasini yaratish
        </span>
      </label>

      <div class="pt-2 flex items-center justify-end gap-2.5">
        <button
          type="button"
          on:click={() => isRolloverModalOpen = false}
          disabled={isRolloverExecuting}
          class="px-4 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-300 font-mono text-xs"
        >
          Bekor qilish
        </button>
        <button
          type="button"
          on:click={handleConfirmRollover}
          disabled={isRolloverExecuting}
          class="px-5 py-2 rounded-xl bg-gradient-to-r from-emerald-600 to-teal-500 hover:from-emerald-500 hover:to-teal-400 text-white font-headline font-black text-xs shadow-[0_0_20px_rgba(16,185,129,0.4)] disabled:opacity-50 transition-all flex items-center gap-2"
        >
          {#if isRolloverExecuting}
            <span>Aktivlashtirilmoqda...</span>
          {:else}
            <span>✅ Tasdiqlayman va Ishga Tushiraman</span>
          {/if}
        </button>
      </div>
    </div>
  </div>
{/if}
