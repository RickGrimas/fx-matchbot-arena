<script>
  import { onMount, onDestroy } from 'svelte';
  import { adminFetch, isSubAdmin } from '../stores/adminAuthStore';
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
    deleteAdminCard
  } from '../../api/cards';

  let activeTab = 'catalog'; // 'catalog', 'live', 'decoy', 'cards'

  // Catalog State & 2-Tier Isolation
  let catalogItems = [];
  let isLoadingCatalog = false;
  let catalogTierFilter = 'all'; // 'all' | 'normal' | 'high'

  $: normalCatalogCount = catalogItems.filter(item => (item.tier || 'normal') === 'normal').length;
  $: highCatalogCount = catalogItems.filter(item => item.tier === 'high').length;
  $: filteredCatalog = catalogItems.filter(item => {
    if (catalogTierFilter === 'all') return true;
    return (item.tier || 'normal') === catalogTierFilter;
  });

  const NORMAL_SLOTS = [1, 2, 4, 5, 7, 8, 10, 11, 13, 14];
  const HIGH_SLOTS = [3, 6, 9, 12, 15];

  // Decoy Wheel State
  let decoyRewards = [];
  let isLoadingDecoy = false;
  let isSavingDecoy = false;

  // Rotation State & Telemetry
  let isRotatingWheel = false;
  let rotationStatus = null;
  let rotationTicker = null;
  let nextRotationSeconds = 0;
  let nextRotationFormatted = "00:00:00";

  // Modal State for Catalog Prize
  let isCatalogModalOpen = false;
  let editingCatalogItem = null;
  let isSavingCatalog = false;

  let catalogForm = {
    title: '',
    reward_type: 'ball',
    amount: 1.0,
    tier: 'normal',
    default_weight: 8.0,
    daily_max_drop: 0,
    icon_name: 'gift',
    color_hex: '#00f0ff',
    is_active: true
  };

  // Modal State for Single Live Sector Editing
  let isSectorModalOpen = false;
  let editingSector = null;
  let isSavingSector = false;
  let sectorForm = {
    slot_index: 1,
    title: '',
    reward_type: 'ball',
    amount: 1.0,
    tier: 'normal',
    fake_percentage: 6.66,
    icon_name: 'gift',
    color_hex: '#00f0ff'
  };

  const REWARD_TYPES = [
    { value: 'uc', label: 'UC (O\'yin Valyutasi - 60 UC, 30 UC)' },
    { value: 'ball', label: 'Ball (Reyting Balli - +1.0, +0.5, +0.2)' },
    { value: 'coins', label: 'Tangalar (FXC Tangalari - +300 FXC, +500 FXC)' },
    { value: 'booster', label: 'Buker (X2, X3 Ball Kuchaytirgich)' },
    { value: 'vip', label: 'VIP (Navbatsiz Duel Match Chiptasi)' },
    { value: 'ticket', label: 'Kupon (Classic / Premium Sandiq Kuponi)' },
    { value: 'spin', label: 'Omad (+1 Bepul Aylantirish)' },
    { value: 'item', label: 'Buyum / Sandiq (Airdrop, Skin, Titul)' }
  ];

  const COLOR_PRESETS = [
    '#ffd700', '#00f0ff', '#f59e0b', '#ec4899', '#10b981', '#a855f7', '#3b82f6', '#ef4444', '#eab308', '#818cf8', '#d946ef', '#34d399'
  ];

  onMount(async () => {
    await loadCatalog();
    await loadDecoyConfig();
    await loadRotationStatus();
    await loadCardsConfig();

    rotationTicker = setInterval(() => {
      if (nextRotationSeconds > 0) {
        nextRotationSeconds--;
        const h = Math.floor(nextRotationSeconds / 3600);
        const m = Math.floor((nextRotationSeconds % 3600) / 60);
        const s = nextRotationSeconds % 60;
        nextRotationFormatted = `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
      } else {
        loadRotationStatus();
      }
    }, 1000);
  });

  onDestroy(() => {
    if (rotationTicker) clearInterval(rotationTicker);
  });

  async function loadRotationStatus() {
    try {
      const res = await adminFetch('/admin/spin/rotation-status');
      if (res.ok) {
        rotationStatus = await res.json();
        nextRotationSeconds = rotationStatus.next_rotation_in_seconds || 0;
        nextRotationFormatted = rotationStatus.next_rotation_formatted || "00:00:00";
      }
    } catch (e) {
      console.warn("Load rotation status error:", e);
    }
  }

  async function loadCatalog() {
    isLoadingCatalog = true;
    try {
      const res = await adminFetch('/admin/spin/catalog');
      if (res.ok) {
        catalogItems = await res.json();
      }
    } catch (e) {
      console.warn("Load catalog error:", e);
    } finally {
      isLoadingCatalog = false;
    }
  }

  async function loadDecoyConfig() {
    isLoadingDecoy = true;
    try {
      const res = await adminFetch('/admin/spin/decoy-config');
      if (res.ok) {
        decoyRewards = await res.json();
      }
    } catch (e) {
      console.warn("Load decoy error:", e);
    } finally {
      isLoadingDecoy = false;
    }
  }

  function openCreateModal(defaultTier = 'normal') {
    editingCatalogItem = null;
    catalogForm = {
      title: '',
      reward_type: defaultTier === 'high' ? 'uc' : 'ball',
      amount: defaultTier === 'high' ? 30.0 : 1.0,
      tier: defaultTier,
      default_weight: defaultTier === 'high' ? 1.5 : 8.0,
      daily_max_drop: defaultTier === 'high' ? 5 : 0,
      icon_name: defaultTier === 'high' ? 'monetization_on' : 'military_tech',
      color_hex: defaultTier === 'high' ? '#ffd700' : '#00f0ff',
      is_active: true
    };
    isCatalogModalOpen = true;
  }

  function openEditModal(item) {
    editingCatalogItem = item;
    const isHigh = item.tier === 'high';
    catalogForm = {
      title: item.title,
      reward_type: item.reward_type,
      amount: item.amount,
      tier: item.tier || 'normal',
      default_weight: item.default_weight !== undefined ? item.default_weight : (isHigh ? 1.5 : 8.0),
      daily_max_drop: item.daily_max_drop !== undefined ? item.daily_max_drop : (isHigh ? 5 : 0),
      icon_name: item.icon_name || (isHigh ? 'monetization_on' : 'gift'),
      color_hex: item.color_hex || (isHigh ? '#ffd700' : '#00f0ff'),
      is_active: item.is_active
    };
    isCatalogModalOpen = true;
  }

  function openEditSectorModal(sector) {
    editingSector = sector;
    const isHighSlot = HIGH_SLOTS.includes(sector.slot_index);
    sectorForm = {
      slot_index: sector.slot_index,
      title: sector.title,
      reward_type: sector.reward_type,
      amount: sector.amount,
      tier: sector.tier || (isHighSlot ? 'high' : 'normal'),
      fake_percentage: sector.fake_percentage,
      icon_name: sector.icon_name || (isHighSlot ? 'monetization_on' : 'gift'),
      color_hex: sector.color_hex || (isHighSlot ? '#ffd700' : '#00f0ff')
    };
    isSectorModalOpen = true;
  }

  function applyCatalogPrizeToSector(prize) {
    if (!prize) return;
    sectorForm.title = prize.title;
    sectorForm.reward_type = prize.reward_type;
    sectorForm.amount = prize.amount;
    sectorForm.tier = prize.tier || 'normal';
    sectorForm.fake_percentage = prize.default_weight || (prize.tier === 'high' ? 1.5 : 8.0);
    sectorForm.icon_name = prize.icon_name || 'gift';
    sectorForm.color_hex = prize.color_hex || '#00f0ff';
  }

  async function handleSaveSector() {
    if (!sectorForm.title.trim()) {
      alert("Iltimos, sektor sovg'asi nomini kiriting!");
      return;
    }
    isSavingSector = true;
    try {
      const payload = {
        title: sectorForm.title.trim(),
        reward_type: sectorForm.reward_type,
        amount: parseFloat(sectorForm.amount) || 0,
        tier: sectorForm.tier || (HIGH_SLOTS.includes(sectorForm.slot_index) ? 'high' : 'normal'),
        fake_percentage: parseFloat(sectorForm.fake_percentage) || 0,
        icon_name: sectorForm.icon_name,
        color_hex: sectorForm.color_hex
      };

      const res = await adminFetch(`/admin/spin/sector/${sectorForm.slot_index}`, {
        method: 'PUT',
        body: JSON.stringify(payload)
      });

      if (res.ok) {
        alert(`✅ #${sectorForm.slot_index}-baraban sektori muvaffaqiyatli saqlandi!`);
        isSectorModalOpen = false;
        await loadDecoyConfig();
      } else {
        const err = await res.json();
        alert("Xatolik: " + (err.detail || "Saqlashda xatolik"));
      }
    } catch (e) {
      alert("Xatolik: " + e.message);
    } finally {
      isSavingSector = false;
    }
  }

  async function handleSaveCatalog() {
    if (!catalogForm.title.trim()) {
      alert("Iltimos, sovg'a nomini kiriting!");
      return;
    }
    isSavingCatalog = true;
    try {
      const payload = {
        title: catalogForm.title.trim(),
        reward_type: catalogForm.reward_type,
        amount: parseFloat(catalogForm.amount) || 0,
        tier: catalogForm.tier || 'normal',
        default_weight: parseFloat(catalogForm.default_weight) || (catalogForm.tier === 'high' ? 1.5 : 8.0),
        daily_max_drop: parseInt(catalogForm.daily_max_drop) || 0,
        icon_name: catalogForm.icon_name,
        color_hex: catalogForm.color_hex,
        is_active: catalogForm.is_active
      };

      let res;
      if (editingCatalogItem) {
        res = await adminFetch(`/admin/spin/catalog/${editingCatalogItem.id}`, {
          method: 'PUT',
          body: JSON.stringify(payload)
        });
      } else {
        res = await adminFetch('/admin/spin/catalog', {
          method: 'POST',
          body: JSON.stringify(payload)
        });
      }

      if (res.ok) {
        alert(editingCatalogItem ? "✅ Sovg'a ma'lumotlari yangilandi!" : "✅ Yangi sovg'a katalogga qo'shildi!");
        isCatalogModalOpen = false;
        await loadCatalog();
      } else {
        const err = await res.json();
        alert("Xatolik: " + (err.detail || "Saqlashda xatolik"));
      }
    } catch (e) {
      alert("Xatolik: " + e.message);
    } finally {
      isSavingCatalog = false;
    }
  }

  async function handleDeleteCatalog(id, title) {
    if (!confirm(`"${title}" sovg'asini katalogdan o'chirishni tasdiqlaysizmi?`)) return;
    try {
      const res = await adminFetch(`/admin/spin/catalog/${id}`, { method: 'DELETE' });
      if (res.ok) {
        await loadCatalog();
      } else {
        const err = await res.json();
        alert(err.detail || "O'chirishda xatolik");
      }
    } catch (e) {
      alert("Xatolik: " + e.message);
    }
  }

  async function handleRotateWheel() {
    if (!confirm("Katalogdagi faol sovg'alar asosida 15 ta baraban sektorini qayta yangilashni tasdiqlaysizmi?")) return;
    isRotatingWheel = true;
    try {
      const res = await adminFetch('/admin/spin/rotate-daily-wheel', { method: 'POST' });
      if (res.ok) {
        const data = await res.json();
        alert("✅ " + data.message);
        await loadDecoyConfig();
      } else {
        const err = await res.json();
        alert("Xatolik: " + (err.detail || "Yangilashda xatolik"));
      }
    } catch (e) {
      alert("Xatolik: " + e.message);
    } finally {
      isRotatingWheel = false;
    }
  }

  async function handleSaveDecoyConfig() {
    isSavingDecoy = true;
    try {
      const payload = {
        rewards: decoyRewards.map(r => ({
          slot_index: r.slot_index,
          title: r.title,
          reward_type: r.reward_type,
          amount: parseFloat(r.amount) || 0,
          fake_percentage: parseFloat(r.fake_percentage) || 0,
          icon_name: r.icon_name,
          color_hex: r.color_hex
        }))
      };

      const res = await adminFetch('/admin/spin/decoy-config', {
        method: 'PUT',
        body: JSON.stringify(payload)
      });

      if (res.ok) {
        alert("✅ Baraban ehtimollik sozlamalari saqlandi!");
        await loadDecoyConfig();
      } else {
        const err = await res.json();
        alert("Xatolik: " + (err.detail || "Saqlashda xatolik"));
      }
    } catch (e) {
      alert("Xatolik: " + e.message);
    } finally {
      isSavingDecoy = false;
    }
  }

  // Decoy total fake percentage counter
  $: totalDecoyPercentage = decoyRewards.reduce((sum, r) => sum + (parseFloat(r.fake_percentage) || 0), 0);

  // ==================== CARDS COLLECTION TAB STATE ====================
  let isLoadingCards = false;
  let isSavingCardsConfig = false;
  let cardsSearchQuery = '';
  let cardsRarityFilter = 'all'; // 'all', 'standard', 'mythic', 'epic', 'custom'

  // Modal: Coin Limits
  let isCoinLimitsModalOpen = false;
  let limitsBaseCoins = 2000;
  let limitsFormulaMode = 'exponential'; // 'exponential' | 'manual'
  let limitsCustomValues = {}; // { [cardId]: number }

  // Modal: Add / Edit Card
  let isCardModalOpen = false;
  let editingCard = null;
  let isQuickImagePickerOpen = false;
  let cardForm = {
    id: null,
    code: '',
    name: '',
    subtitle: '',
    rarity: 'standard',
    rating: 90,
    stage: 'I',
    weaponTag: 'TACTICAL OPERATIVE // FX SPECIAL',
    emblemIcon: 'military_tech',
    image: '/images/cards/card_01.png',
    atk: 90,
    def: 88,
    spd: 92,
    coin_limit: 12000,
    is_active: true
  };

  // 25 existing preset card artwork paths for quick selection
  const PRESET_CARD_IMAGES = Array.from({ length: 25 }, (_, i) => {
    const num = (i + 1) < 10 ? '0' + (i + 1) : String(i + 1);
    return `/images/cards/card_${num}.png`;
  });

  $: allCards = $allCardsCatalog && $allCardsCatalog.length > 0 ? $allCardsCatalog : CARDS_CATALOG;
  $: totalCardsCount = allCards.length;
  $: standardCardsCount = allCards.filter(c => c.rarity === 'standard').length;
  $: mythicCardsCount = allCards.filter(c => c.rarity === 'mythic').length;
  $: goldCardsCount = allCards.filter(c => c.rarity === 'gold').length;
  $: epicCardsCount = allCards.filter(c => c.rarity === 'epic').length;
  $: customCardsCount = ($customCards || []).length;

  $: filteredCards = allCards.filter(card => {
    if (cardsRarityFilter === 'standard' && card.rarity !== 'standard') return false;
    if (cardsRarityFilter === 'mythic' && card.rarity !== 'mythic') return false;
    if (cardsRarityFilter === 'gold' && card.rarity !== 'gold') return false;
    if (cardsRarityFilter === 'epic' && card.rarity !== 'epic') return false;
    if (cardsRarityFilter === 'custom' && card.id <= 25) return false;

    if (cardsSearchQuery.trim()) {
      const q = cardsSearchQuery.toLowerCase().trim();
      const codeMatch = (card.code || '').toLowerCase().includes(q);
      const nameUz = getCardLocalizedName(card, 'uz').toLowerCase();
      const nameRu = getCardLocalizedName(card, 'ru').toLowerCase();
      const nameEn = getCardLocalizedName(card, 'en').toLowerCase();
      const tagMatch = (card.weaponTag || '').toLowerCase().includes(q);
      return codeMatch || nameUz.includes(q) || nameRu.includes(q) || nameEn.includes(q) || tagMatch;
    }
    return true;
  });

  async function loadCardsConfig() {
    isLoadingCards = true;
    try {
      const raw = await fetchCardsAdminConfig();
      const data = (raw && typeof raw.json === 'function') ? await raw.json() : raw;
      if (data) {
        if (data.base_level_coins !== undefined) {
          adminBaseLevelCoins.set(Number(data.base_level_coins) || 2000);
        }
        if (data.formula_mode) {
          adminFormulaMode.set(data.formula_mode);
        }
        if (data.custom_coin_limits) {
          adminCustomCoinLimits.set(data.custom_coin_limits);
        }
        if (Array.isArray(data.custom_cards)) {
          customCards.set(data.custom_cards);
        }
        if (Array.isArray(data.all_cards)) {
          if (typeof allCardsCatalog.set === 'function') {
            allCardsCatalog.set(data.all_cards);
          }
        }
      }
    } catch (e) {
      console.warn("Load cards admin config error:", e);
    } finally {
      isLoadingCards = false;
    }
  }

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
        alert("✅ Tanga limitlari muvaffaqiyatli saqlandi!");
        isCoinLimitsModalOpen = false;
      } else {
        const err = res ? await res.json() : null;
        alert("Xatolik: " + (err?.detail || "Saqlashda xatolik"));
      }
    } catch (e) {
      alert("Xatolik: " + e.message);
    } finally {
      isSavingCardsConfig = false;
    }
  }

  function openCreateCardModal() {
    editingCard = null;
    isQuickImagePickerOpen = false;
    const nextNum = allCards.length + 1;
    cardForm = {
      id: null,
      code: `FX-${nextNum < 10 ? '0' + nextNum : nextNum}`,
      name: '',
      subtitle: 'PUBG Mobile Maxsus Taktik Karta',
      rarity: 'standard',
      rating: 92,
      stage: 'I',
      weaponTag: 'TACTICAL OPERATIVE // FX SPECIAL',
      emblemIcon: 'military_tech',
      image: `/images/cards/card_${((nextNum - 1) % 25) + 1 < 10 ? '0' + (((nextNum - 1) % 25) + 1) : (((nextNum - 1) % 25) + 1)}.png`,
      atk: 90,
      def: 88,
      spd: 92,
      coin_limit: 12000,
      is_active: true
    };
    isCardModalOpen = true;
  }

  function openEditCardModal(card) {
    editingCard = card;
    isQuickImagePickerOpen = false;
    const cardIdx = allCards.findIndex(c => c.id === card.id);
    const currentLimit = ($adminCustomCoinLimits && $adminCustomCoinLimits[String(card.id)])
      ? Number($adminCustomCoinLimits[String(card.id)])
      : getRequiredCoinsForLevel(cardIdx + 1, card.id);

    cardForm = {
      id: card.id,
      code: card.code || `FX-${card.id}`,
      name: getCardLocalizedName(card, 'uz') || getCardLocalizedName(card, 'ru') || getCardLocalizedName(card, 'en') || '',
      subtitle: getCardLocalizedSubtitle(card, 'uz') || getCardLocalizedSubtitle(card, 'ru') || getCardLocalizedSubtitle(card, 'en') || '',
      rarity: card.rarity || 'standard',
      rating: card.rating || 90,
      stage: card.stage || 'I',
      weaponTag: card.weaponTag || 'TACTICAL OPERATIVE',
      emblemIcon: card.emblemIcon || 'military_tech',
      image: card.image || '/images/cards/card_01.png',
      atk: card.stats?.atk || 90,
      def: card.stats?.def || 88,
      spd: card.stats?.spd || 92,
      coin_limit: currentLimit,
      is_active: card.is_active !== undefined ? card.is_active : true
    };
    isCardModalOpen = true;
  }

  async function handleSaveCard() {
    if (!cardForm.code.trim()) {
      alert("Iltimos, karta kodini kiriting (masalan: FX-26)!");
      return;
    }
    if (!cardForm.name.trim()) {
      alert("Iltimos, karta nomini kiriting!");
      return;
    }

    isSavingCardsConfig = true;
    try {
      const trimmedName = cardForm.name.trim();
      const trimmedSub = (cardForm.subtitle || '').trim() || "PUBG Mobile Maxsus Taktik Karta";

      const payload = {
        code: cardForm.code.trim().toUpperCase(),
        rarity: cardForm.rarity,
        rating: Number(cardForm.rating) || 90,
        stage: cardForm.stage || 'I',
        name: {
          uz: trimmedName,
          ru: trimmedName,
          en: trimmedName
        },
        subtitle: {
          uz: trimmedSub,
          ru: trimmedSub,
          en: trimmedSub
        },
        weaponTag: cardForm.weaponTag.trim() || "TACTICAL OPERATIVE // FX SPECIAL",
        emblemIcon: cardForm.emblemIcon || "military_tech",
        image: cardForm.image.trim() || "/images/cards/card_01.png",
        hasCustomImage: true,
        stats: {
          atk: Math.min(100, Math.max(0, Number(cardForm.atk) || 90)),
          def: Math.min(100, Math.max(0, Number(cardForm.def) || 88)),
          spd: Math.min(100, Math.max(0, Number(cardForm.spd) || 92))
        },
        coin_limit: Number(cardForm.coin_limit) || 12000,
        is_active: cardForm.is_active
      };

      let res;
      if (editingCard) {
        res = await updateAdminCard(editingCard.id, payload);
      } else {
        res = await createAdminCard(payload);
      }

      if (res && res.ok) {
        alert(editingCard ? "✅ Karta ma'lumotlari muvaffaqiyatli yangilandi!" : "✅ Yangi karta muvaffaqiyatli qo'shildi!");
        isCardModalOpen = false;
        await loadCardsConfig();
      } else if (res) {
        const err = await res.json();
        alert("Xatolik: " + (err?.detail || "Saqlashda xatolik"));
      }
    } catch (e) {
      alert("Xatolik: " + e.message);
    } finally {
      isSavingCardsConfig = false;
    }
  }

  async function handleDeleteCard(card) {
    if (card.id <= 25) {
      if (confirm(`"${card.code} - ${getCardLocalizedName(card, 'uz')}" baza kartasi. Uni o'chirib bo'lmaydi. Uning maxsus tanga limitini tozalashni xohlaysizmi?`)) {
        const updatedLimits = { ...($adminCustomCoinLimits || {}) };
        delete updatedLimits[String(card.id)];
        await saveCardCoinLimits({
          base_level_coins: $adminBaseLevelCoins,
          formula_mode: $adminFormulaMode,
          custom_coin_limits: updatedLimits
        });
        adminCustomCoinLimits.set(updatedLimits);
        alert("✅ Karta limiti standart holatga qaytarildi!");
      }
      return;
    }

    if (!confirm(`"${card.code} - ${getCardLocalizedName(card, 'uz')}" kartasini kolleksiyadan butunlay o'chirishni tasdiqlaysizmi?`)) return;

    try {
      const res = await deleteAdminCard(card.id);
      if (res && res.ok) {
        alert("✅ Karta muvaffaqiyatli o'chirildi!");
        await loadCardsConfig();
      } else if (res) {
        const err = await res.json();
        alert("Xatolik: " + (err?.detail || "O'chirishda xatolik"));
      }
    } catch (e) {
      alert("Xatolik: " + e.message);
    }
  }
</script>

<div class="space-y-3 sm:space-y-4">
  <!-- Top Page Header: 🎁 OMAD BARABANI BOSHQARUVI -->
  <div class="p-2.5 sm:p-3 rounded-2xl bg-cyber-bunker border border-rose-500/25 flex flex-col sm:flex-row sm:items-center justify-between gap-2 shadow-sm relative overflow-hidden">
    <div class="absolute -right-6 -top-6 w-24 h-24 bg-amber-500/10 rounded-full blur-2xl pointer-events-none"></div>
    <div class="flex items-center gap-2.5 min-w-0 relative z-10">
      <div class="w-7 h-7 sm:w-8 sm:h-8 rounded-xl bg-amber-500/10 border border-amber-500/30 flex items-center justify-center flex-shrink-0 shadow-[0_0_10px_rgba(251,191,36,0.2)]">
        <AdminIcon name="wheel" size={15} color="#fbbf24" />
      </div>
      <div class="min-w-0">
        <h2 class="font-headline font-black text-xs sm:text-sm tracking-wider text-slate-100 flex items-center gap-2 truncate">
          <span>🎁 OMAD BARABANI BOSHQARUVI</span>
        </h2>
        <p class="text-[10px] sm:text-[11px] font-mono text-slate-400 truncate">
          Sovg'alar katalogi, ehtimolliklar va jonli baraban sozlamalari
        </p>
      </div>
    </div>
    <div class="flex items-center gap-2 self-start sm:self-auto flex-wrap relative z-10">
      <div class="flex items-center gap-1.5 px-2 py-0.5 rounded-xl bg-cyber-void border border-slate-800 text-[10px] font-mono text-slate-300">
        <AdminIcon name="gift" size={12} color="#00f0ff" />
        <span>Katalog: <strong class="text-cyber-cyan">{catalogItems.length}</strong></span>
      </div>
      <div class="flex items-center gap-1.5 px-2 py-0.5 rounded-xl bg-cyber-void border border-amber-500/30 text-[10px] font-mono text-slate-300">
        <AdminIcon name="wheel" size={12} color="#fbbf24" />
        <span>Jonli Sektorlar: <strong class="text-amber-400">{decoyRewards.length}/15</strong></span>
      </div>
      <div class="flex items-center gap-1.5 px-2 py-0.5 rounded-xl bg-cyber-void border border-emerald-500/30 text-[10px] font-mono text-slate-300">
        <span class="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-ping"></span>
        <span>00:00 Gacha: <strong class="text-emerald-400">{nextRotationFormatted}</strong></span>
      </div>
      <div class="flex items-center gap-1.5 px-2 py-0.5 rounded-xl bg-cyber-void border border-purple-500/30 text-[10px] font-mono text-slate-300">
        <AdminIcon name="grid" size={12} color="#a855f7" />
        <span>Kartalar: <strong class="text-purple-400">{allCards.length}</strong></span>
      </div>
    </div>
  </div>

  <!-- Navigation Tabs (Compact Horizontally Scrollable Pills) -->
  <div class="flex items-center gap-1.5 overflow-x-auto no-scrollbar py-1 px-0.5 border-b border-slate-800">
    <button
      type="button"
      on:click={() => activeTab = 'catalog'}
      class="px-3 py-1.5 rounded-xl text-[11px] font-mono font-bold whitespace-nowrap transition-all flex items-center gap-1.5 {activeTab === 'catalog' ? 'bg-cyber-cyan text-cyber-void shadow-neon-cyan' : 'text-slate-400 hover:text-slate-200 bg-cyber-bunker/60 border border-slate-800 hover:border-slate-700'}"
    >
      <AdminIcon name="gift" size={14} color={activeTab === 'catalog' ? '#07090e' : 'currentColor'} />
      <span>🎁 SOVG'ALAR KATALOGI ({catalogItems.length})</span>
    </button>
    <button
      type="button"
      on:click={() => activeTab = 'live'}
      class="px-3 py-1.5 rounded-xl text-[11px] font-mono font-bold whitespace-nowrap transition-all flex items-center gap-1.5 {activeTab === 'live' ? 'bg-gradient-to-r from-amber-400 to-amber-500 text-cyber-void shadow-neon-amber font-black' : 'text-slate-400 hover:text-slate-200 bg-cyber-bunker/60 border border-slate-800 hover:border-slate-700'}"
    >
      <AdminIcon name="wheel" size={14} color={activeTab === 'live' ? '#07090e' : 'currentColor'} />
      <span>🎯 JONLI BARABAN ({decoyRewards.length})</span>
    </button>
    <button
      type="button"
      on:click={() => activeTab = 'decoy'}
      class="px-3 py-1.5 rounded-xl text-[11px] font-mono font-bold whitespace-nowrap transition-all flex items-center gap-1.5 {activeTab === 'decoy' ? 'bg-amber-400 text-cyber-void shadow-neon-amber' : 'text-slate-400 hover:text-slate-200 bg-cyber-bunker/60 border border-slate-800 hover:border-slate-700'}"
    >
      <AdminIcon name="tune" size={14} color={activeTab === 'decoy' ? '#07090e' : 'currentColor'} />
      <span>🎭 SOXTA (DECOY) EHTIMOLLIKLAR</span>
    </button>
    <button
      type="button"
      on:click={() => activeTab = 'cards'}
      class="px-3 py-1.5 rounded-xl text-[11px] font-mono font-bold whitespace-nowrap transition-all flex items-center gap-1.5 {activeTab === 'cards' ? 'bg-gradient-to-r from-purple-500 to-fuchsia-500 text-white shadow-[0_0_15px_rgba(168,85,247,0.4)]' : 'text-slate-400 hover:text-slate-200 bg-cyber-bunker/60 border border-slate-800 hover:border-slate-700'}"
    >
      <AdminIcon name="grid" size={14} color={activeTab === 'cards' ? '#ffffff' : 'currentColor'} />
      <span>🎴 KARTALAR KOLLEKSIYASI ({allCards.length})</span>
    </button>
  </div>

  <!-- TAB 1: MASTER PRIZES CATALOG & LIVE WHEEL -->
  {#if activeTab === 'catalog'}
    <div class="space-y-4 sm:space-y-5">
      <!-- ⏰ Daily 00:00 Auto-Rotation Telemetry Banner -->
      <div class="p-3 sm:p-4 rounded-2xl bg-gradient-to-r from-cyber-surface via-cyber-bunker to-cyber-surface border border-emerald-500/30 flex flex-col sm:flex-row sm:items-center justify-between gap-3 shadow-[0_0_20px_rgba(16,185,129,0.05)]">
        <div class="space-y-1">
          <div class="flex items-center gap-2">
            <span class="w-2.5 h-2.5 rounded-full bg-emerald-400 animate-pulse"></span>
            <span class="font-headline font-black text-xs sm:text-sm text-slate-100 uppercase tracking-wide">
              ⏰ HAR KUNLIK 00:00 AVTO-YANGILANISH (TOSHKENT VAQTI)
            </span>
          </div>
          <p class="text-[10px] sm:text-[11px] font-mono text-slate-400 flex items-center gap-2 flex-wrap">
            <span>Keyingi avtomatik yangilanish: <strong class="text-emerald-400 font-bold">{nextRotationFormatted}</strong></span>
            <span class="text-slate-600">|</span>
            <span>Master Baza: <strong class="text-amber-400 font-bold">{catalogItems.filter(i => i.is_active).length} ta faol</strong> sovg'a</span>
            <span class="text-slate-600">|</span>
            <span>15 ta sektor doimiy sinxron</span>
          </p>
        </div>

        <div class="flex items-center gap-2 self-start sm:self-auto flex-wrap">
          <button
            type="button"
            on:click={handleRotateWheel}
            disabled={isRotatingWheel || catalogItems.length === 0}
            class="px-3.5 py-2 rounded-xl bg-cyber-void hover:bg-slate-800 border border-cyber-cyan/50 text-[11px] font-mono text-cyber-cyan font-bold flex items-center gap-1.5 transition-all disabled:opacity-50 shadow-sm"
            title="Katalogdagi sovg'alardan 15 tasini hoziroq barabanga joylashtirish"
          >
            <AdminIcon name="refresh" size={13} color="#00f0ff" />
            <span>{#if isRotatingWheel}Yangilanmoqda...{:else}🔄 Hoziroq Yangilash{/if}</span>
          </button>
          <button
            type="button"
            on:click={openCreateModal}
            class="px-3.5 py-2 rounded-xl bg-cyber-cyan hover:bg-cyber-cyan/90 text-cyber-void font-headline font-bold text-[11px] shadow-neon-cyan flex items-center gap-1.5 transition-all"
          >
            <AdminIcon name="add" size={13} color="#07090e" />
            <span>➕ Sovg'a Qo'shish</span>
          </button>
        </div>
      </div>

      <!-- 2-Tier Filter Bar & Counter -->
      <div class="flex items-center justify-between gap-2 flex-wrap border-b border-slate-800 pb-2">
        <div class="flex items-center gap-1.5 p-1 bg-cyber-void border border-slate-800 rounded-xl">
          <button
            type="button"
            on:click={() => catalogTierFilter = 'all'}
            class="px-3 py-1 rounded-lg text-[10px] font-mono font-bold transition-all {catalogTierFilter === 'all' ? 'bg-slate-700 text-white shadow-sm' : 'text-slate-400 hover:text-slate-200'}"
          >
            Barchasi ({catalogItems.length})
          </button>
          <button
            type="button"
            on:click={() => catalogTierFilter = 'normal'}
            class="px-3 py-1 rounded-lg text-[10px] font-mono font-bold transition-all flex items-center gap-1.5 {catalogTierFilter === 'normal' ? 'bg-cyan-500/20 text-cyan-300 border border-cyan-500/40 shadow-sm' : 'text-slate-400 hover:text-slate-200'}"
          >
            <span>📦 Oddiy Pul (10 slot uchun)</span>
            <span class="px-1.5 py-0.2 rounded-full bg-slate-800 text-[9px] text-cyan-400 font-bold">{normalCatalogCount}</span>
          </button>
          <button
            type="button"
            on:click={() => catalogTierFilter = 'high'}
            class="px-3 py-1 rounded-lg text-[10px] font-mono font-bold transition-all flex items-center gap-1.5 {catalogTierFilter === 'high' ? 'bg-amber-500/20 text-amber-300 border border-amber-500/40 shadow-sm' : 'text-slate-400 hover:text-slate-200'}"
          >
            <span>👑 Yuqori Pul (5 slot uchun)</span>
            <span class="px-1.5 py-0.2 rounded-full bg-slate-800 text-[9px] text-amber-400 font-bold">{highCatalogCount}</span>
          </button>
        </div>

        <div class="flex items-center gap-1.5">
          <button
            type="button"
            on:click={() => openCreateModal('normal')}
            class="px-3 py-1.5 rounded-xl bg-cyan-500/10 hover:bg-cyan-500/20 border border-cyan-500/40 text-cyan-300 text-[10.5px] font-mono font-bold transition-all"
          >
            + Oddiy Sovg'a
          </button>
          <button
            type="button"
            on:click={() => openCreateModal('high')}
            class="px-3 py-1.5 rounded-xl bg-amber-500/10 hover:bg-amber-500/20 border border-amber-500/40 text-amber-300 text-[10.5px] font-mono font-bold transition-all"
          >
            + Yuqori Sovg'a
          </button>
        </div>
      </div>

      <!-- Catalog Grid (1-2 columns for mobile/sub-admin) -->
      {#if isLoadingCatalog}
        <div class="p-12 rounded-2xl bg-cyber-void border border-slate-800 text-center flex flex-col items-center justify-center gap-3 animate-pulse">
          <div class="w-8 h-8 border-2 border-cyber-cyan border-t-transparent rounded-full animate-spin"></div>
          <div class="text-[11px] font-mono text-cyber-cyan">SOVG'ALAR KATALOGI YUKLANMOQDA...</div>
        </div>
      {:else if filteredCatalog.length === 0}
        <div class="p-10 rounded-2xl bg-cyber-void border border-slate-800 text-center flex flex-col items-center justify-center gap-2.5">
          <AdminIcon name="gift" size={28} color="#94a3b8" />
          <div class="font-headline font-bold text-xs text-slate-200">KATALOG BO'SH</div>
          <p class="text-[11px] font-mono text-slate-400">Ushbu bo'limda hali sovg'a yo'q. "+ Sovg'a" tugmasi orqali qo'shing.</p>
        </div>
      {:else}
        <div class="grid {$isSubAdmin ? 'grid-cols-1 sm:grid-cols-2' : 'grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4'} gap-2.5 sm:gap-3">
          {#each filteredCatalog as item}
            <div class="p-3 sm:p-3.5 rounded-2xl bg-cyber-surface border {item.tier === 'high' ? 'border-amber-500/40 shadow-[0_0_15px_rgba(251,191,36,0.08)]' : 'border-slate-800'} space-y-2 relative hover:border-slate-700 transition-all shadow-sm flex flex-col justify-between">
              <div class="flex items-center justify-between">
                <div class="flex items-center gap-1.5">
                  <span class="px-2 py-0.5 rounded text-[9px] font-mono font-bold uppercase" style="background-color: {item.color_hex}22; color: {item.color_hex}; border: 1px solid {item.color_hex}55;">
                    {item.reward_type}
                  </span>
                  {#if item.tier === 'high'}
                    <span class="px-1.5 py-0.5 rounded text-[8.5px] font-mono font-black bg-amber-500/20 text-amber-300 border border-amber-500/40">
                      👑 YUQORI
                    </span>
                  {:else}
                    <span class="px-1.5 py-0.5 rounded text-[8.5px] font-mono font-bold bg-cyan-500/10 text-cyan-300 border border-cyan-500/30">
                      📦 ODDIY
                    </span>
                  {/if}
                </div>
                <span class="text-[9px] font-mono font-bold {item.is_active ? 'text-emerald-400 bg-emerald-500/10 px-1.5 py-0.5 rounded border border-emerald-500/30' : 'text-slate-500 bg-slate-800 px-1.5 py-0.5 rounded'}">
                  {item.is_active ? '● FAOL' : 'NOFAOL'}
                </span>
              </div>

              <div class="py-0.5">
                <div class="font-headline font-black text-sm truncate" style="color: {item.color_hex || '#fff'};">
                  {item.title}
                </div>
                <div class="text-[10px] font-mono text-slate-400 mt-1 flex items-center justify-between">
                  <span>Miqdori: <b class="text-slate-100">{item.amount}</b></span>
                  <span>Vazn: <b class="text-amber-400 font-bold">{item.default_weight || (item.tier === 'high' ? 1.5 : 8.0)}%</b></span>
                </div>
                {#if item.daily_max_drop > 0}
                  <div class="text-[9px] font-mono text-rose-400 mt-0.5">
                    Kunlik Limit: {item.daily_max_drop} ta
                  </div>
                {/if}
              </div>

              <div class="pt-2 border-t border-slate-800 flex items-center justify-between gap-2">
                <span class="text-[9px] font-mono text-slate-500">#{item.id}</span>
                <div class="flex items-center gap-1">
                  <button
                    type="button"
                    on:click={() => openEditModal(item)}
                    class="px-2 py-1 rounded-lg bg-cyber-void hover:bg-slate-800 text-slate-300 border border-slate-700 text-[10px] font-mono transition-colors"
                    title="Tahrirlash"
                  >
                    ✏️ Tahrir
                  </button>
                  <button
                    type="button"
                    on:click={() => handleDeleteCatalog(item.id, item.title)}
                    class="p-1 px-2 rounded-lg bg-rose-500/10 hover:bg-rose-500/20 text-rose-400 border border-rose-500/30 text-[10px] font-mono transition-colors"
                    title="O'chirish"
                  >
                    🗑️
                  </button>
                </div>
              </div>
            </div>
          {/each}
        </div>
      {/if}

      <!-- Current Active 15 Wheel Sectors Display with Direct Edit -->
      <div class="pt-3 border-t border-slate-800 space-y-2.5">
        <div class="flex items-center justify-between">
          <h4 class="font-headline font-bold text-xs text-amber-400 uppercase tracking-wider flex items-center gap-2">
            <span>🎯 JORIY JONLI BARABAN SEKTORLARI (15 TA SEKTOR)</span>
          </h4>
          <span class="text-[10px] font-mono text-slate-400">Har bir sektorni bevosita tahrirlash mumkin</span>
        </div>
        <div class="grid {$isSubAdmin ? 'grid-cols-2 sm:grid-cols-3' : 'grid-cols-2 sm:grid-cols-3 md:grid-cols-5'} gap-2">
          {#each decoyRewards as r}
            {@const isHigh = HIGH_SLOTS.includes(r.slot_index)}
            <div class="p-2.5 rounded-xl bg-cyber-void border space-y-1.5 transition-colors flex flex-col justify-between {isHigh ? 'border-amber-500/50 bg-gradient-to-b from-amber-950/20 to-cyber-void' : 'border-slate-800 hover:border-slate-700'}">
              <div>
                <div class="flex items-center justify-between text-[9px] font-mono">
                  <div class="flex items-center gap-1">
                    <span class="font-bold {isHigh ? 'text-amber-300' : 'text-slate-300'}">#{r.slot_index}</span>
                    {#if isHigh}
                      <span class="px-1 py-0.2 rounded text-[8px] bg-amber-400/20 text-amber-300 border border-amber-400/40 font-bold">👑 YUQORI</span>
                    {:else}
                      <span class="px-1 py-0.2 rounded text-[8px] bg-slate-800 text-slate-400 border border-slate-700 font-mono">📦 ODDIY</span>
                    {/if}
                  </div>
                  <span class="text-emerald-400 font-bold">{r.fake_percentage}%</span>
                </div>
                <div class="font-headline font-bold text-[11px] truncate mt-0.5" style="color: {r.color_hex || '#fff'};">
                  {r.title}
                </div>
                <div class="text-[9px] font-mono text-slate-400 uppercase truncate">
                  {r.reward_type}: {r.amount}
                </div>
              </div>
              <button
                type="button"
                on:click={() => openEditSectorModal(r)}
                class="w-full py-1 rounded-lg bg-cyber-surface hover:bg-slate-800 text-slate-300 border border-slate-700 text-[10px] font-mono flex items-center justify-center gap-1 transition-colors"
              >
                <AdminIcon name="edit" size={10} color="#38bdf8" />
                <span>✏️ Tahrir</span>
              </button>
            </div>
          {/each}
        </div>
      </div>
    </div>

  <!-- TAB 2: DEDICATED LIVE WHEEL SECTORS (15) -->
  {:else if activeTab === 'live'}
    <div class="space-y-4 sm:space-y-5">
      <!-- Toolbar -->
      <div class="p-3 sm:p-4 rounded-2xl bg-cyber-surface border border-slate-800 flex flex-col sm:flex-row sm:items-center justify-between gap-2.5">
        <div>
          <h4 class="font-headline font-bold text-xs sm:text-sm text-amber-400 uppercase tracking-wider flex items-center gap-2">
            <span>🎯 15 TA JONLI BARABAN SEKTORI</span>
            <span class="px-2 py-0.5 rounded text-[9px] font-mono bg-emerald-500/20 text-emerald-400 border border-emerald-500/30">ILOVADA FAOL</span>
          </h4>
          <p class="text-[10px] sm:text-[11px] font-mono text-slate-400 mt-0.5">
            Bu sovg'alar foydalanuvchilar Mini App'da ko'rib turgan jonli baraban sektorlaridir. Har birini bevosita tahrirlashingiz mumkin.
          </p>
        </div>

        <button
          type="button"
          on:click={handleRotateWheel}
          disabled={isRotatingWheel || catalogItems.length === 0}
          class="px-4 py-2 rounded-xl bg-amber-400 hover:bg-amber-300 text-cyber-void font-headline font-bold text-[11px] shadow-neon-amber flex items-center gap-1.5 transition-all disabled:opacity-50 self-start sm:self-auto"
        >
          <AdminIcon name="refresh" size={13} color="#07090e" />
          <span>{#if isRotatingWheel}Yangilanmoqda...{:else}🔄 Katalogdan Yangilash{/if}</span>
        </button>
      </div>

      <!-- 15 Live Sectors Grid -->
      <div class="grid {$isSubAdmin ? 'grid-cols-1 sm:grid-cols-2' : 'grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-5'} gap-2.5 sm:gap-3">
        {#each decoyRewards as r}
          {@const isHigh = HIGH_SLOTS.includes(r.slot_index)}
          <div class="p-3 sm:p-3.5 rounded-2xl bg-cyber-surface border space-y-2 relative transition-all shadow-sm flex flex-col justify-between group {isHigh ? 'border-amber-500/60 bg-gradient-to-b from-amber-950/30 to-cyber-surface ring-1 ring-amber-500/30' : 'border-slate-800 hover:border-amber-500/40'}">
            <div class="flex items-center justify-between">
              <div class="flex items-center gap-1.5">
                <span class="w-6 h-6 rounded-lg {isHigh ? 'bg-amber-400 text-cyber-void font-black' : 'bg-cyber-void text-amber-400 border border-slate-700 font-bold'} flex items-center justify-center text-[11px] font-mono shadow-sm">
                  #{r.slot_index}
                </span>
                {#if isHigh}
                  <span class="px-1.5 py-0.5 rounded text-[8.5px] font-mono font-bold bg-amber-400/20 text-amber-300 border border-amber-400/50 flex items-center gap-1">
                    👑 YUQORI
                  </span>
                {:else}
                  <span class="px-1.5 py-0.5 rounded text-[8.5px] font-mono text-slate-400 bg-slate-800 border border-slate-700">
                    📦 ODDIY
                  </span>
                {/if}
              </div>
              <span class="px-2 py-0.5 rounded text-[9px] font-mono font-bold uppercase" style="background-color: {r.color_hex}22; color: {r.color_hex}; border: 1px solid {r.color_hex}55;">
                {r.reward_type}
              </span>
            </div>

            <div class="py-1">
              <div class="font-headline font-black text-sm truncate" style="color: {r.color_hex || '#fff'};">
                {r.title}
              </div>
              <div class="text-[11px] font-mono text-slate-400 mt-1 flex items-center justify-between">
                <span>Miqdori: <b class="text-slate-100">{r.amount}</b></span>
                <span class="text-amber-400 font-bold">{r.fake_percentage}%</span>
              </div>
            </div>

            <div class="pt-2 border-t border-slate-800">
              <button
                type="button"
                on:click={() => openEditSectorModal(r)}
                class="w-full py-1.5 px-3 rounded-xl bg-cyber-void hover:bg-slate-800 text-slate-200 border border-slate-700 text-[11px] font-mono font-bold flex items-center justify-center gap-1.5 transition-colors group-hover:border-amber-500/60"
              >
                <AdminIcon name="edit" size={12} color="#fbbf24" />
                <span>✏️ Tahrirlash</span>
              </button>
            </div>
          </div>
        {/each}
      </div>
    </div>

  <!-- TAB 2: DECOY PERCENTAGE MATRIX -->
  {:else if activeTab === 'decoy'}
    <div class="space-y-4 sm:space-y-5">
      <!-- Decoy Notice Banner -->
      <div class="p-3 sm:p-3.5 rounded-2xl bg-amber-950/20 border border-amber-500/40 text-[11px] font-mono text-amber-300 flex items-start gap-2.5 shadow-sm">
        <span class="p-1 rounded-lg bg-amber-500/20 text-amber-400 mt-0.5">
          <AdminIcon name="visibility" size={16} color="#f59e0b" />
        </span>
        <div class="space-y-0.5">
          <div class="font-headline font-bold text-xs text-amber-300 uppercase tracking-wider flex items-center gap-1.5">
            <span>🎭 KO'RGAZMALI (SOXTA / DECOY) EHTIMOLLIK FOIZLARI</span>
            <span class="px-1.5 py-0.2 rounded bg-amber-400/20 text-[9px] text-amber-300">VIZUAL REJIM</span>
          </div>
          <p class="text-[10px] text-slate-300 leading-relaxed font-mono">
            Bu yerdagi foizlar faqat ilovada foydalanuvchilar va sub-adminlarga <b>ko'rsatish (decoy)</b> uchun xizmat qiladi. Ular o'yinchining baraban aylantirishdagi haqiqiy yutuqlariga <b>mutlaqo ta'sir qilmaydi</b>. Haqiqiy tushish ehtimolliklari va 0% cheklovlari faqat <b>Maxfiy Xona (Secret Room) True RNG</b> matritsasida belgilanadi.
          </p>
        </div>
      </div>

      <!-- Action Bar -->
      <div class="p-3 sm:p-4 rounded-2xl bg-cyber-surface border border-slate-800 flex flex-col sm:flex-row sm:items-center justify-between gap-2.5">
        <div>
          <div class="text-xs font-mono text-slate-300 flex items-center gap-2">
            <span>Jami Ko'rgazmali Foizlar:</span>
            <b class="text-amber-300 text-sm font-bold">{totalDecoyPercentage.toFixed(2)}%</b>
          </div>
          <p class="text-[10px] font-mono text-slate-400 mt-0.5">
            15 ta sektor bo'yicha ilovada ko'rinib turadigan soxta ehtimollik foizlari.
          </p>
        </div>

        <button
          type="button"
          on:click={handleSaveDecoyConfig}
          disabled={isSavingDecoy}
          class="px-4 py-2 rounded-xl bg-amber-400 hover:bg-amber-300 text-cyber-void font-headline font-black text-[11px] shadow-neon-amber flex items-center gap-1.5 transition-all disabled:opacity-50 self-start sm:self-auto"
        >
          <AdminIcon name="save" size={14} color="#07090e" />
          <span>{#if isSavingDecoy}Saqlanmoqda...{:else}💾 Sozlamalarni Saqlash{/if}</span>
        </button>
      </div>

      {#if isLoadingDecoy}
        <div class="p-12 rounded-2xl bg-cyber-void border border-slate-800 text-center flex flex-col items-center justify-center gap-3 animate-pulse">
          <div class="w-8 h-8 border-2 border-amber-400 border-t-transparent rounded-full animate-spin"></div>
          <div class="text-[11px] font-mono text-amber-400">EHTIMOLLIK MATRITSASI YUKLANMOQDA...</div>
        </div>
      {:else}
        <!-- 15 Editable Decoy Sectors Grid -->
        <div class="grid {$isSubAdmin ? 'grid-cols-1 sm:grid-cols-2' : 'grid-cols-1 md:grid-cols-2 lg:grid-cols-3'} gap-2.5">
          {#each decoyRewards as r}
            <div class="p-3 rounded-2xl bg-cyber-surface border border-slate-800 space-y-2 relative hover:border-slate-700 transition-all">
              <div class="flex items-center justify-between">
                <span class="w-6 h-6 rounded-lg bg-cyber-void border border-slate-700 flex items-center justify-center text-[11px] font-mono font-bold text-amber-400">
                  #{r.slot_index}
                </span>
                <div class="flex items-center gap-1">
                  <span class="text-[9px] font-mono text-slate-400">FOIZ:</span>
                  <input
                    type="number"
                    step="0.01"
                    bind:value={r.fake_percentage}
                    class="w-16 px-1.5 py-0.5 bg-cyber-void border border-amber-500/50 rounded text-xs font-mono text-amber-300 font-bold text-right focus:outline-none"
                  />
                  <span class="text-xs font-mono text-amber-300">%</span>
                </div>
              </div>

              <div>
                <label for="decoy-title-{r.slot_index}" class="block text-[9px] font-mono text-slate-400 mb-0.5 font-bold">SOVG'A NOMI</label>
                <input
                  id="decoy-title-{r.slot_index}"
                  type="text"
                  bind:value={r.title}
                  class="w-full px-2 py-1 bg-cyber-void border border-slate-700 rounded-lg text-xs font-mono text-slate-100 focus:border-cyber-cyan focus:outline-none"
                />
              </div>

              <div class="grid grid-cols-2 gap-2">
                <div>
                  <label for="decoy-type-{r.slot_index}" class="block text-[9px] font-mono text-slate-400 mb-0.5">TURI</label>
                  <select
                    id="decoy-type-{r.slot_index}"
                    bind:value={r.reward_type}
                    class="w-full px-2 py-1 bg-cyber-void border border-slate-700 rounded-lg text-[11px] font-mono text-slate-200 focus:border-cyber-cyan focus:outline-none"
                  >
                    {#each REWARD_TYPES as t}
                      <option value={t.value}>{t.value.toUpperCase()}</option>
                    {/each}
                  </select>
                </div>
                <div>
                  <label for="decoy-amount-{r.slot_index}" class="block text-[9px] font-mono text-slate-400 mb-0.5">MIQDORI</label>
                  <input
                    id="decoy-amount-{r.slot_index}"
                    type="number"
                    step="0.1"
                    bind:value={r.amount}
                    class="w-full px-2 py-1 bg-cyber-void border border-slate-700 rounded-lg text-xs font-mono text-slate-100 focus:border-cyber-cyan focus:outline-none"
                  />
                </div>
              </div>
            </div>
          {/each}
        </div>
      {/if}
    </div>
  {/if}

  <!-- TAB 3: CARDS COLLECTION MANAGEMENT -->
  {#if activeTab === 'cards'}
    <div class="space-y-4 sm:space-y-5">
      <!-- Section Info Banner -->
      <div class="p-3 sm:p-4 rounded-2xl bg-gradient-to-r from-purple-950/40 via-cyber-surface to-slate-900 border border-purple-500/30 flex flex-col sm:flex-row sm:items-center justify-between gap-3 relative overflow-hidden">
        <div class="absolute -left-10 -bottom-10 w-32 h-32 bg-purple-500/10 rounded-full blur-3xl pointer-events-none"></div>
        <div>
          <h3 class="font-headline font-black text-xs sm:text-sm text-slate-100 uppercase tracking-wider flex items-center gap-2">
            <span class="text-purple-400">🎴</span>
            <span>PUBG MOBILE KARTALAR KOLLEKSIYASI & TANGA LIMITLARI</span>
          </h3>
          <p class="text-[10px] sm:text-[11px] font-mono text-slate-400 mt-0.5">
            25 ta rasmiy baza kartalari va maxsus qo'shilgan jang kartalarini boshqarish, stats, tanga limitlari matritsasi
          </p>
        </div>

        <div class="flex items-center gap-2 self-start sm:self-auto flex-wrap">
          <button
            type="button"
            on:click={loadCardsConfig}
            disabled={isLoadingCards}
            class="px-3 py-1.5 rounded-xl bg-cyber-void hover:bg-slate-800 border border-slate-700 text-[11px] font-mono text-slate-300 font-bold flex items-center gap-1.5 transition-all disabled:opacity-50"
            title="Konfiguratsiyani serverdan qayta yuklash"
          >
            <AdminIcon name="refresh" size={13} color="#94a3b8" />
            <span>{#if isLoadingCards}Yuklanmoqda...{:else}🔄 Yangilash{/if}</span>
          </button>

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

      <!-- A) Telemetry KPI Paneli (Standart, Mifik, Gold, Epik + Baza limitlari) -->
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

        <!-- 2. Standart Kartalar (🟢 och yashil) -->
        <div class="p-2.5 rounded-xl bg-cyber-surface border border-emerald-500/20 relative overflow-hidden">
          <div class="text-[10px] font-mono text-emerald-400 uppercase tracking-wider flex items-center gap-1">
            <span class="w-1.5 h-1.5 rounded-full bg-emerald-400"></span>
            STANDART
          </div>
          <div class="text-lg sm:text-xl font-headline font-black text-emerald-400 mt-1">{standardCardsCount} ta</div>
          <div class="text-[9px] font-mono text-slate-500 mt-0.5">70% ehtimollik</div>
        </div>

        <!-- 3. Mifik Kartalar (🟣 neon binafsha) -->
        <div class="p-2.5 rounded-xl bg-cyber-surface border border-purple-500/20 relative overflow-hidden">
          <div class="text-[10px] font-mono text-purple-400 uppercase tracking-wider flex items-center gap-1">
            <span class="w-1.5 h-1.5 rounded-full bg-purple-400"></span>
            MIFIK
          </div>
          <div class="text-lg sm:text-xl font-headline font-black text-purple-400 mt-1">{mythicCardsCount} ta</div>
          <div class="text-[9px] font-mono text-slate-500 mt-0.5">22% ehtimollik</div>
        </div>

        <!-- 4. Gold Karta (🟡 quyosh oltini - YANGI SXEMA) -->
        <div class="p-2.5 rounded-xl bg-cyber-surface border border-amber-400/40 shadow-[0_0_12px_rgba(250,204,21,0.15)] relative overflow-hidden">
          <div class="text-[10px] font-mono text-amber-400 uppercase tracking-wider flex items-center gap-1 font-bold">
            <span class="w-1.5 h-1.5 rounded-full bg-amber-400 animate-pulse"></span>
            👑 GOLD
          </div>
          <div class="text-lg sm:text-xl font-headline font-black text-amber-300 mt-1">{goldCardsCount} ta</div>
          <div class="text-[9px] font-mono text-amber-400/80 mt-0.5 font-bold">Asosiy Jackpot / VIP</div>
        </div>

        <!-- 5. Epik Kartalar (🔴 to'q qizil) -->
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

      <!-- B) Asosiy boshqaruv asboblari (Toolbar) -->
      <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-2.5 p-3 rounded-2xl bg-cyber-surface border border-slate-800">
        <!-- Search Input -->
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

        <!-- Rarity Filtr Tugmalari -->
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
            <!-- Top Ambient Glow -->
            <div class="absolute -top-10 -right-10 w-28 h-28 rounded-full blur-2xl pointer-events-none" style="background-color: {rarityHex}20;"></div>

            <!-- Card Header: Code, Rarity Badge & Stage -->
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

              <!-- Card Thumbnail & Artwork -->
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

              <!-- Card Name & Subtitle -->
              <div class="mt-2.5 space-y-0.5">
                <h4 class="font-headline font-black text-xs sm:text-sm text-slate-100 truncate tracking-wide">
                  {getCardLocalizedName(card, 'uz')}
                </h4>
                <p class="text-[10px] font-mono text-slate-400 truncate">
                  {getCardLocalizedSubtitle(card, 'uz')}
                </p>
                {#if getCardLocalizedName(card, 'ru') !== getCardLocalizedName(card, 'uz')}
                  <div class="text-[9px] font-mono text-slate-500 truncate flex gap-2">
                    <span>RU: {getCardLocalizedName(card, 'ru')}</span>
                    <span>EN: {getCardLocalizedName(card, 'en')}</span>
                  </div>
                {/if}
              </div>

              <!-- Tactical Stats Barlari (ATK, DEF, SPD) -->
              <div class="mt-2.5 p-2 rounded-xl bg-cyber-void/60 border border-slate-800/80 space-y-1">
                <!-- ATK -->
                <div class="flex items-center justify-between text-[9px] font-mono">
                  <span class="text-rose-400 font-bold">ATK</span>
                  <div class="flex-1 mx-2 bg-slate-800 h-1.5 rounded-full overflow-hidden">
                    <div class="h-full bg-rose-500 rounded-full" style="width: {card.stats?.atk || 90}%"></div>
                  </div>
                  <span class="text-slate-300 font-bold">{card.stats?.atk || 90}</span>
                </div>
                <!-- DEF -->
                <div class="flex items-center justify-between text-[9px] font-mono">
                  <span class="text-cyan-400 font-bold">DEF</span>
                  <div class="flex-1 mx-2 bg-slate-800 h-1.5 rounded-full overflow-hidden">
                    <div class="h-full bg-cyan-400 rounded-full" style="width: {card.stats?.def || 88}%"></div>
                  </div>
                  <span class="text-slate-300 font-bold">{card.stats?.def || 88}</span>
                </div>
                <!-- SPD -->
                <div class="flex items-center justify-between text-[9px] font-mono">
                  <span class="text-amber-400 font-bold">SPD</span>
                  <div class="flex-1 mx-2 bg-slate-800 h-1.5 rounded-full overflow-hidden">
                    <div class="h-full bg-amber-400 rounded-full" style="width: {card.stats?.spd || 92}%"></div>
                  </div>
                  <span class="text-slate-300 font-bold">{card.stats?.spd || 92}</span>
                </div>
              </div>
            </div>

            <!-- Card Bottom: Coin Limit Badge & Action Buttons -->
            <div class="mt-3 pt-2.5 border-t border-slate-800/80 space-y-2">
              <!-- Coin Limit Badge -->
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

              <!-- Action Buttons -->
              <div class="flex items-center gap-1.5">
                <button
                  type="button"
                  on:click={() => openEditCardModal(card)}
                  class="flex-1 py-1.5 px-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 font-headline font-bold text-[10px] flex items-center justify-center gap-1 transition-colors"
                >
                  <AdminIcon name="edit" size={11} color="#cbd5e1" />
                  <span>Tahrirlash</span>
                </button>
                <button
                  type="button"
                  on:click={() => handleDeleteCard(card)}
                  class="py-1.5 px-2.5 rounded-xl bg-rose-500/10 hover:bg-rose-500/20 text-rose-400 border border-rose-500/30 font-headline font-bold text-[10px] flex items-center justify-center transition-colors"
                  title={card.id <= 25 ? "Limitni tozalash" : "Kartani o'chirish"}
                >
                  <AdminIcon name="delete" size={11} color="#f43f5e" />
                </button>
              </div>
            </div>
          </div>
        {:else}
          <div class="col-span-full p-8 text-center rounded-2xl bg-cyber-surface border border-slate-800">
            <div class="text-3xl mb-2">🔍</div>
            <h4 class="text-slate-200 font-headline font-bold text-sm">Mos kartalar topilmadi</h4>
            <p class="text-slate-400 text-xs mt-1">Qidiruv so'zini yoki kamyoblik filtrini o'zgartirib ko'ring.</p>
          </div>
        {/each}
      </div>
    </div>
  {/if}
</div>

<!-- MODAL: ADD / EDIT CATALOG ITEM -->
{#if isCatalogModalOpen}
  <div class="fixed inset-0 z-50 bg-black/80 backdrop-blur-sm flex items-center justify-center p-3 sm:p-4">
    <div class="w-full max-w-sm sm:max-w-md bg-cyber-surface border border-slate-700 rounded-2xl shadow-2xl p-4 sm:p-5 space-y-3.5 max-h-[92vh] overflow-y-auto">
      <div class="flex items-center justify-between border-b border-slate-800 pb-2.5">
        <h3 class="font-headline font-bold text-xs sm:text-sm text-slate-100 flex items-center gap-2">
          <AdminIcon name="gift" size={16} color="#00f0ff" />
          <span>{editingCatalogItem ? "SOVG'ANI TAHRIRLASH" : "YANGI SOVG'A QO'SHISH"}</span>
        </h3>
        <button
          type="button"
          on:click={() => isCatalogModalOpen = false}
          class="p-1 rounded text-slate-400 hover:text-white"
        >
          <AdminIcon name="close" size={16} />
        </button>
      </div>

      <div class="space-y-3 text-xs font-mono">
        <div>
          <label for="modal-title" class="block text-slate-400 mb-1 font-bold text-[10px]">SOVG'A NOMI (TITLE)</label>
          <input
            id="modal-title"
            type="text"
            placeholder="Masalan: 60 UC, +1.0 Ball, VIP Kupon..."
            bind:value={catalogForm.title}
            class="w-full px-3 py-2 bg-[#080c14] border border-slate-700 rounded-xl text-slate-100 focus:border-cyber-cyan focus:outline-none"
          />
        </div>

        <!-- 2-Tier Selector -->
        <div>
          <span class="block text-slate-400 mb-1.5 font-bold text-[10px]">SOVG'A TOIFASI (TIER)</span>
          <div class="grid grid-cols-2 gap-2">
            <button
              type="button"
              on:click={() => catalogForm.tier = 'normal'}
              class="p-2 rounded-xl border text-left transition-all {catalogForm.tier === 'normal' ? 'border-cyan-400 bg-cyan-950/30 text-cyan-200' : 'border-slate-800 bg-cyber-void text-slate-400 hover:border-slate-700'}"
            >
              <div class="font-bold text-[11px] flex items-center gap-1.5">
                <span>📦 ODDIY</span>
                {#if catalogForm.tier === 'normal'}<span class="text-cyan-400 text-xs">✓</span>{/if}
              </div>
              <div class="text-[9px] text-slate-400 mt-0.5">10 ta oddiy sektorga tushadi</div>
            </button>

            <button
              type="button"
              on:click={() => catalogForm.tier = 'high'}
              class="p-2 rounded-xl border text-left transition-all {catalogForm.tier === 'high' ? 'border-amber-400 bg-amber-950/30 text-amber-200' : 'border-slate-800 bg-cyber-void text-slate-400 hover:border-slate-700'}"
            >
              <div class="font-bold text-[11px] flex items-center gap-1.5">
                <span>👑 YUQORI</span>
                {#if catalogForm.tier === 'high'}<span class="text-amber-400 text-xs">✓</span>{/if}
              </div>
              <div class="text-[9px] text-slate-400 mt-0.5">5 ta yuqori sektorga (#3,6,9,12,15)</div>
            </button>
          </div>
        </div>

        <div class="grid grid-cols-2 gap-2">
          <div>
            <label for="modal-reward-type" class="block text-slate-400 mb-1 font-bold text-[10px]">SOVG'A TURI</label>
            <select
              id="modal-reward-type"
              bind:value={catalogForm.reward_type}
              class="w-full px-2.5 py-2 bg-[#080c14] border border-slate-700 rounded-xl text-slate-100 focus:border-cyber-cyan focus:outline-none text-[11px]"
            >
              {#each REWARD_TYPES as t}
                <option value={t.value}>{t.label}</option>
              {/each}
            </select>
          </div>
          <div>
            <label for="modal-amount" class="block text-slate-400 mb-1 font-bold text-[10px]">MIQDORI (AMOUNT)</label>
            <input
              id="modal-amount"
              type="number"
              step="0.1"
              bind:value={catalogForm.amount}
              class="w-full px-3 py-2 bg-[#080c14] border border-slate-700 rounded-xl text-slate-100 focus:border-cyber-cyan focus:outline-none"
            />
          </div>
        </div>

        <!-- Weights and Drop Caps -->
        <div class="grid grid-cols-2 gap-2 p-2.5 rounded-xl bg-cyber-void border border-slate-800">
          <div>
            <label for="modal-weight" class="block text-slate-400 mb-1 font-bold text-[10px]">EHTIMOLLIK VAZNI</label>
            <input
              id="modal-weight"
              type="number"
              step="0.1"
              min="0.1"
              bind:value={catalogForm.default_weight}
              class="w-full px-2.5 py-1.5 bg-[#080c14] border border-slate-700 rounded-lg text-slate-100 text-xs focus:border-cyber-cyan focus:outline-none"
              placeholder="10.0"
            />
            <span class="text-[8.5px] text-slate-500 mt-0.5 block">Nisbiy vazn (True RNG)</span>
          </div>
          <div>
            <label for="modal-max-drop" class="block text-slate-400 mb-1 font-bold text-[10px]">KUNLIK LIMIT (MAX DROP)</label>
            <input
              id="modal-max-drop"
              type="number"
              step="1"
              min="0"
              bind:value={catalogForm.daily_max_drop}
              class="w-full px-2.5 py-1.5 bg-[#080c14] border border-slate-700 rounded-lg text-slate-100 text-xs focus:border-cyber-cyan focus:outline-none"
              placeholder="0 (cheksiz)"
            />
            <span class="text-[8.5px] text-slate-500 mt-0.5 block">0 = cheksiz, 1,2 = limit</span>
          </div>
        </div>

        <div>
          <label for="modal-color" class="block text-slate-400 mb-1 font-bold text-[10px]">RANG (COLOR HEX)</label>
          <div class="flex items-center gap-2">
            <input
              id="modal-color"
              type="text"
              bind:value={catalogForm.color_hex}
              class="w-full px-3 py-1.5 bg-[#080c14] border border-slate-700 rounded-xl text-slate-100 focus:border-cyber-cyan focus:outline-none text-xs"
            />
            <div class="w-8 h-8 rounded-xl border border-slate-700 flex-shrink-0" style="background-color: {catalogForm.color_hex};"></div>
          </div>
          <div class="flex flex-wrap gap-1 mt-1.5">
            {#each COLOR_PRESETS as col}
              <button
                type="button"
                on:click={() => catalogForm.color_hex = col}
                class="w-5 h-5 rounded-lg border border-slate-700 transition-transform active:scale-90"
                style="background-color: {col};"
                title={col}
              ></button>
            {/each}
          </div>
        </div>

        <div class="pt-2 border-t border-slate-800 flex items-center justify-between">
          <span class="text-slate-300 font-bold text-[11px]">STATUS:</span>
          <label class="flex items-center gap-2 cursor-pointer">
            <input
              type="checkbox"
              bind:checked={catalogForm.is_active}
              class="accent-cyber-cyan w-4 h-4"
            />
            <span class={catalogForm.is_active ? "text-emerald-400 font-bold text-[11px]" : "text-slate-500 text-[11px]"}>
              {catalogForm.is_active ? "FAOL (Active)" : "NOFAOL (Inactive)"}
            </span>
          </label>
        </div>
      </div>

      <div class="pt-2.5 border-t border-slate-800 flex items-center justify-end gap-2">
        <button
          type="button"
          on:click={() => isCatalogModalOpen = false}
          class="px-3.5 py-1.5 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-300 font-mono text-[11px]"
        >
          Bekor qilish
        </button>
        <button
          type="button"
          on:click={handleSaveCatalog}
          disabled={isSavingCatalog}
          class="px-4 py-1.5 rounded-xl bg-cyber-cyan hover:bg-cyber-cyan/90 text-cyber-void font-headline font-bold text-[11px] shadow-neon-cyan disabled:opacity-50"
        >
          {#if isSavingCatalog}Saqlanmoqda...{:else}💾 Saqlash{/if}
        </button>
      </div>
    </div>
  </div>
{/if}

<!-- MODAL: EDIT SINGLE LIVE WHEEL SECTOR -->
{#if isSectorModalOpen}
  <div class="fixed inset-0 z-50 bg-black/85 backdrop-blur-sm flex items-center justify-center p-3 sm:p-4">
    <div class="w-full max-w-sm sm:max-w-md bg-cyber-surface border border-amber-500/40 rounded-2xl shadow-2xl p-4 sm:p-5 space-y-3.5 max-h-[92vh] overflow-y-auto">
      <div class="flex items-center justify-between border-b border-slate-800 pb-2.5">
        <h3 class="font-headline font-bold text-xs sm:text-sm text-slate-100 flex items-center gap-2">
          <AdminIcon name="wheel" size={16} color="#fbbf24" />
          <span>#{sectorForm.slot_index}-BARABAN SEKTORINI TAHRIRLASH</span>
        </h3>
        <button
          type="button"
          on:click={() => isSectorModalOpen = false}
          class="p-1 rounded text-slate-400 hover:text-white"
        >
          <AdminIcon name="close" size={16} />
        </button>
      </div>

      <!-- Sector Slot Tier Info Banner -->
      <div class="p-2 rounded-xl border flex items-center justify-between text-[10px] font-mono {HIGH_SLOTS.includes(sectorForm.slot_index) ? 'bg-amber-950/30 border-amber-500/50 text-amber-300' : 'bg-slate-900/60 border-slate-800 text-slate-300'}">
        <span class="flex items-center gap-1.5 font-bold">
          {#if HIGH_SLOTS.includes(sectorForm.slot_index)}👑 YUQORI SEKTOR (High Slot){:else}📦 ODDIY SEKTOR (Normal Slot){/if}
        </span>
        <span class="text-[9px] text-slate-400">
          {#if HIGH_SLOTS.includes(sectorForm.slot_index)}5 ta maxsus o'rindan biri (#3, 6, 9, 12, 15){:else}10 ta oddiy o'rindan biri{/if}
        </span>
      </div>

      <!-- Quick Fill from Master Catalog -->
      {#if catalogItems.length > 0}
        <div class="p-2.5 rounded-xl bg-cyber-void border border-slate-800 space-y-1.5">
          <label for="sector-catalog-picker" class="block text-[10px] font-mono text-amber-400 font-bold">
            ⚡ MASTER KATALOGDAN TEZKOR TANLASH:
          </label>
          <select
            id="sector-catalog-picker"
            on:change={(e) => {
              const selectedId = parseInt(e.target.value);
              const found = catalogItems.find(c => c.id === selectedId);
              if (found) applyCatalogPrizeToSector(found);
            }}
            class="w-full px-2.5 py-1.5 bg-[#080c14] border border-slate-700 rounded-lg text-slate-200 text-xs font-mono focus:border-amber-400 focus:outline-none"
          >
            <option value="">-- Katalogdan sovg'a tanlang (Avto-to'ldirish) --</option>
            {#each catalogItems as cat}
              <option value={cat.id}>[{cat.tier === 'high' ? '👑 YUQORI' : '📦 ODDIY'}] #{cat.id} - {cat.title} ({cat.reward_type}: {cat.amount})</option>
            {/each}
          </select>
        </div>
      {/if}

      <div class="space-y-3 text-xs font-mono">
        <div>
          <label for="sector-modal-title" class="block text-slate-400 mb-1 font-bold text-[10px]">SEKTOR NOMI (TITLE)</label>
          <input
            id="sector-modal-title"
            type="text"
            placeholder="Masalan: 60 UC, +1.0 Ball, VIP..."
            bind:value={sectorForm.title}
            class="w-full px-3 py-2 bg-[#080c14] border border-slate-700 rounded-xl text-slate-100 focus:border-amber-400 focus:outline-none"
          />
        </div>

        <div class="grid grid-cols-2 gap-2">
          <div>
            <label for="sector-modal-type" class="block text-slate-400 mb-1 font-bold text-[10px]">SOVG'A TURI</label>
            <select
              id="sector-modal-type"
              bind:value={sectorForm.reward_type}
              class="w-full px-2.5 py-2 bg-[#080c14] border border-slate-700 rounded-xl text-slate-100 focus:border-amber-400 focus:outline-none text-[11px]"
            >
              {#each REWARD_TYPES as t}
                <option value={t.value}>{t.label}</option>
              {/each}
            </select>
          </div>
          <div>
            <label for="sector-modal-amount" class="block text-slate-400 mb-1 font-bold text-[10px]">MIQDORI (AMOUNT)</label>
            <input
              id="sector-modal-amount"
              type="number"
              step="0.1"
              bind:value={sectorForm.amount}
              class="w-full px-3 py-2 bg-[#080c14] border border-slate-700 rounded-xl text-slate-100 focus:border-amber-400 focus:outline-none"
            />
          </div>
        </div>

        <div>
          <label for="sector-modal-pct" class="block text-slate-400 mb-1 font-bold text-[10px]">EHTIMOLLIK FOIZI (%)</label>
          <input
            id="sector-modal-pct"
            type="number"
            step="0.01"
            bind:value={sectorForm.fake_percentage}
            class="w-full px-3 py-2 bg-[#080c14] border border-slate-700 rounded-xl text-slate-100 focus:border-amber-400 focus:outline-none text-xs"
          />
        </div>

        <div>
          <label for="sector-modal-color" class="block text-slate-400 mb-1 font-bold text-[10px]">SEKTOR RANGI (COLOR HEX)</label>
          <div class="flex items-center gap-2">
            <input
              id="sector-modal-color"
              type="text"
              bind:value={sectorForm.color_hex}
              class="w-full px-3 py-1.5 bg-[#080c14] border border-slate-700 rounded-xl text-slate-100 focus:border-amber-400 focus:outline-none text-xs"
            />
            <div class="w-8 h-8 rounded-xl border border-slate-700 flex-shrink-0" style="background-color: {sectorForm.color_hex};"></div>
          </div>
          <div class="flex flex-wrap gap-1 mt-1.5">
            {#each COLOR_PRESETS as col}
              <button
                type="button"
                on:click={() => sectorForm.color_hex = col}
                class="w-5 h-5 rounded-lg border border-slate-700 transition-transform active:scale-90"
                style="background-color: {col};"
                title={col}
              ></button>
            {/each}
          </div>
        </div>
      </div>

      <div class="pt-2.5 border-t border-slate-800 flex items-center justify-end gap-2">
        <button
          type="button"
          on:click={() => isSectorModalOpen = false}
          class="px-3.5 py-1.5 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-300 font-mono text-[11px]"
        >
          Bekor qilish
        </button>
        <button
          type="button"
          on:click={handleSaveSector}
          disabled={isSavingSector}
          class="px-4 py-1.5 rounded-xl bg-amber-400 hover:bg-amber-300 text-cyber-void font-headline font-black text-[11px] shadow-neon-amber disabled:opacity-50"
        >
          {#if isSavingSector}Saqlanmoqda...{:else}💾 Sektorni Saqlash{/if}
        </button>
      </div>
    </div>
  </div>
{/if}

<!-- MODAL: CONFIGURE COIN LIMITS -->
{#if isCoinLimitsModalOpen}
  <div class="fixed inset-0 z-50 bg-black/85 backdrop-blur-md flex items-center justify-center p-3 sm:p-4">
    <div class="w-full max-w-2xl bg-cyber-surface border border-amber-500/40 rounded-2xl shadow-2xl p-4 sm:p-5 flex flex-col max-h-[92vh] overflow-hidden">
      <!-- Modal Header -->
      <div class="flex items-center justify-between border-b border-slate-800 pb-3 flex-shrink-0">
        <div class="flex items-center gap-2.5">
          <div class="w-8 h-8 rounded-xl bg-amber-500/10 border border-amber-500/30 flex items-center justify-center text-amber-400">
            <AdminIcon name="settings" size={16} color="#fbbf24" />
          </div>
          <div>
            <h3 class="font-headline font-black text-xs sm:text-sm text-slate-100 uppercase tracking-wide">
              TANGA LIMITLARINI SOZLASH (COIN LIMITS MATRIX)
            </h3>
            <p class="text-[10px] font-mono text-slate-400">
              Kartalarni ochish uchun zarur bo'lgan FX Tanga talablari va formulasi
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

      <!-- Modal Body (Scrollable) -->
      <div class="overflow-y-auto space-y-4 py-3 flex-1 text-xs font-mono pr-1">
        <!-- 1. Baza Tanga Limiti -->
        <div class="p-3 rounded-xl bg-cyber-void border border-slate-800 space-y-1.5">
          <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
            <div>
              <label for="limit-base-coins" class="text-slate-200 font-headline font-bold text-xs uppercase">
                BAZA TANGA LIMITI (BASE LEVEL COINS)
              </label>
              <p class="text-[10px] text-slate-400 mt-0.5">
                1-darajali kartani ochish uchun boshlang'ich tanga talabi (default 2,000)
              </p>
            </div>
            <div class="flex items-center gap-2">
              <span class="text-amber-400 font-bold">🪙</span>
              <input
                id="limit-base-coins"
                type="number"
                min="100"
                step="500"
                bind:value={limitsBaseCoins}
                class="w-32 px-3 py-1.5 bg-[#080c14] border border-slate-700 rounded-xl text-slate-100 font-bold font-mono focus:border-amber-400 focus:outline-none text-right"
              />
            </div>
          </div>
        </div>

        <!-- 2. Hisoblash Rejimi (Formula Mode) -->
        <div class="p-3 rounded-xl bg-cyber-void border border-slate-800 space-y-2">
          <div class="text-slate-200 font-headline font-bold text-xs uppercase block">
            HISOBLASH REJIMI (FORMULA MODE)
          </div>
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-2">
            <!-- Mode 1: Exponential -->
            <label
              class="p-2.5 rounded-xl border cursor-pointer transition-all flex items-start gap-2.5 {limitsFormulaMode === 'exponential' ? 'bg-purple-950/30 border-purple-500 shadow-[0_0_10px_rgba(168,85,247,0.2)]' : 'bg-cyber-bunker border-slate-800 hover:border-slate-700'}"
            >
              <input
                type="radio"
                name="formula-mode"
                value="exponential"
                bind:group={limitsFormulaMode}
                class="accent-purple-500 mt-1"
              />
              <div>
                <div class="font-headline font-bold text-[11px] text-slate-100 flex items-center gap-1">
                  <span>📈 Avtomatik Eksponentsial (2x)</span>
                </div>
                <p class="text-[10px] text-slate-400 mt-0.5">
                  Har darajada 2 barobar: 2K, 4K, 8K, 16K, 32K...
                </p>
              </div>
            </label>

            <!-- Mode 2: Manual -->
            <label
              class="p-2.5 rounded-xl border cursor-pointer transition-all flex items-start gap-2.5 {limitsFormulaMode === 'manual' ? 'bg-amber-950/30 border-amber-500 shadow-[0_0_10px_rgba(251,191,36,0.2)]' : 'bg-cyber-bunker border-slate-800 hover:border-slate-700'}"
            >
              <input
                type="radio"
                name="formula-mode"
                value="manual"
                bind:group={limitsFormulaMode}
                class="accent-amber-400 mt-1"
              />
              <div>
                <div class="font-headline font-bold text-[11px] text-slate-100 flex items-center gap-1">
                  <span>✍️ Qo'lda Belgilash (Manual)</span>
                </div>
                <p class="text-[10px] text-slate-400 mt-0.5">
                  Har bir karta uchun quyidagi ro'yxatda maxsus tanga talabi qo'llaniladi.
                </p>
              </div>
            </label>
          </div>
        </div>

        <!-- 3. Tezkor Amallar Toolbar -->
        <div class="flex items-center justify-between gap-2 p-2.5 rounded-xl bg-slate-900 border border-slate-800 flex-wrap">
          <span class="text-[10px] text-slate-400 font-bold uppercase tracking-wider">Tezkor Amallar:</span>
          <div class="flex items-center gap-1.5 flex-wrap">
            <button
              type="button"
              on:click={applyStandard2xLimits}
              class="px-2.5 py-1 rounded-lg bg-cyber-void hover:bg-slate-800 border border-slate-700 text-[10px] font-bold text-slate-200 transition-colors"
            >
              ⚡ Standart 2x qo'llash
            </button>
            <button
              type="button"
              on:click={applyAdd2000Limits}
              class="px-2.5 py-1 rounded-lg bg-cyber-void hover:bg-slate-800 border border-slate-700 text-[10px] font-bold text-slate-200 transition-colors"
            >
              ➕ +2,000 barchasiga
            </button>
            <button
              type="button"
              on:click={clearCustomLimits}
              class="px-2.5 py-1 rounded-lg bg-rose-500/10 hover:bg-rose-500/20 text-rose-400 border border-rose-500/30 text-[10px] font-bold transition-colors"
            >
              🔄 Tozalash
            </button>
          </div>
        </div>

        <!-- 4. Kartalar Limitlari Ro'yxati / Jadvali -->
        <div class="border border-slate-800 rounded-xl overflow-hidden bg-cyber-void">
          <div class="max-h-72 overflow-y-auto divide-y divide-slate-800/80">
            {#each allCards as card, idx (card.id)}
              {@const cid = String(card.id)}
              {@const rarityHex = card.rarity === 'gold' ? '#FACC15' : card.rarity === 'epic' ? '#FF1E56' : card.rarity === 'mythic' ? '#A855F7' : '#4ADE80'}

              <div class="p-2 sm:px-3 flex items-center justify-between gap-2 hover:bg-slate-800/40 transition-colors">
                <!-- Card Code & Name -->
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

                <!-- Coin Limit Input -->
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

      <!-- Modal Footer -->
      <div class="pt-3 border-t border-slate-800 flex items-center justify-end gap-2 flex-shrink-0">
        <button
          type="button"
          on:click={() => isCoinLimitsModalOpen = false}
          class="px-3.5 py-1.5 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-300 font-mono text-[11px] transition-colors"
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

<!-- MODAL: ADD / EDIT PUBG CARD -->
{#if isCardModalOpen}
  <div class="fixed inset-0 z-50 bg-black/85 backdrop-blur-md flex items-center justify-center p-3 sm:p-4">
    <div class="w-full max-w-2xl bg-cyber-surface border border-purple-500/40 rounded-2xl shadow-2xl p-4 sm:p-5 flex flex-col max-h-[92vh] overflow-hidden">
      <!-- Modal Header -->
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
              Karta kodi, kamyobligi, ko'p tilli nomlari, qurol tegi va stats parametrlarini belgilash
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

      <!-- Modal Body (Scrollable) -->
      <div class="overflow-y-auto space-y-3.5 py-3 flex-1 text-xs font-mono pr-1">
        <!-- Row 1: Code, Rarity, Stage, Rating -->
        <div class="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
          <div>
            <label for="card-code" class="block text-slate-400 mb-1 font-bold text-[10px]">KARTA KODI</label>
            <input
              id="card-code"
              type="text"
              placeholder="Masalan: FX-26"
              bind:value={cardForm.code}
              class="w-full px-2.5 py-1.5 bg-[#080c14] border border-slate-700 rounded-xl text-slate-100 font-bold focus:border-purple-500 focus:outline-none"
            />
          </div>

          <div>
            <label for="card-rarity" class="block text-slate-400 mb-1 font-bold text-[10px]">KAMYOBLIK</label>
            <select
              id="card-rarity"
              bind:value={cardForm.rarity}
              class="w-full px-2.5 py-1.5 bg-[#080c14] border border-slate-700 rounded-xl text-slate-100 font-bold focus:border-purple-500 focus:outline-none"
            >
              <option value="standard">🟢 STANDART (70%)</option>
              <option value="mythic">🟣 MIFIK (22%)</option>
              <option value="gold">🟡 GOLD (15%)</option>
              <option value="epic">🔴 EPIK (8%)</option>
            </select>
          </div>

          <div>
            <label for="card-stage" class="block text-slate-400 mb-1 font-bold text-[10px]">BOSQICH (STAGE)</label>
            <select
              id="card-stage"
              bind:value={cardForm.stage}
              class="w-full px-2.5 py-1.5 bg-[#080c14] border border-slate-700 rounded-xl text-slate-100 font-bold focus:border-purple-500 focus:outline-none"
            >
              <option value="I">Bosqich I</option>
              <option value="II">Bosqich II</option>
              <option value="III">Bosqich III</option>
            </select>
          </div>

          <div>
            <label for="card-rating" class="block text-slate-400 mb-1 font-bold text-[10px]">REYTİNG (1..100)</label>
            <input
              id="card-rating"
              type="number"
              min="1"
              max="100"
              bind:value={cardForm.rating}
              class="w-full px-2.5 py-1.5 bg-[#080c14] border border-slate-700 rounded-xl text-slate-100 font-bold focus:border-purple-500 focus:outline-none"
            />
          </div>
        </div>

        <!-- Row 2: Karta Nomi (Yagona umumiy band) -->
        <div class="p-3 rounded-xl bg-cyber-void border border-slate-800 space-y-1.5">
          <label for="card-name" class="block text-slate-300 font-bold text-[10px] uppercase tracking-wider">
            KARTA NOMI
          </label>
          <input
            id="card-name"
            type="text"
            placeholder="Masalan: Qarg'a Valkiriya, Oltin Shoxli Avangard..."
            bind:value={cardForm.name}
            class="w-full px-3 py-2 bg-[#080c14] border border-slate-700 rounded-lg text-slate-100 placeholder-slate-500 focus:border-purple-500 focus:ring-1 focus:ring-purple-500/50 focus:outline-none text-xs font-headline font-bold"
          />
        </div>

        <!-- Row 3: Ta'rif / Subtitr (Yagona umumiy band) -->
        <div class="p-3 rounded-xl bg-cyber-void border border-slate-800 space-y-1.5">
          <label for="card-sub" class="block text-slate-300 font-bold text-[10px] uppercase tracking-wider">
            TA'RIF / SUBTITR
          </label>
          <input
            id="card-sub"
            type="text"
            placeholder="Masalan: Qora Patli Taktik Mergan // ARCTIC APEX S30"
            bind:value={cardForm.subtitle}
            class="w-full px-3 py-2 bg-[#080c14] border border-slate-700 rounded-lg text-slate-100 placeholder-slate-500 focus:border-purple-500 focus:ring-1 focus:ring-purple-500/50 focus:outline-none text-xs"
          />
        </div>

        <!-- Row 4: Weapon Tag & Emblem Icon -->
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
          <div>
            <label for="card-weapontag" class="block text-slate-400 mb-1 font-bold text-[10px]">QUROL TEGI (WEAPON TAG)</label>
            <input
              id="card-weapontag"
              type="text"
              placeholder="M416 // GLACIER STRIKE"
              bind:value={cardForm.weaponTag}
              class="w-full px-2.5 py-1.5 bg-[#080c14] border border-slate-700 rounded-xl text-slate-100 focus:border-purple-500 focus:outline-none text-xs"
            />
          </div>

          <div>
            <label for="card-emblem" class="block text-slate-400 mb-1 font-bold text-[10px]">EMBLEMA / IKONKA</label>
            <select
              id="card-emblem"
              bind:value={cardForm.emblemIcon}
              class="w-full px-2.5 py-1.5 bg-[#080c14] border border-slate-700 rounded-xl text-slate-100 focus:border-purple-500 focus:outline-none text-xs"
            >
              <option value="military_tech">Military Tech</option>
              <option value="workspace_premium">Workspace Premium</option>
              <option value="sports_esports">Esports Controller</option>
              <option value="shield">Shield</option>
              <option value="bolt">Lightning Bolt</option>
              <option value="flutter_dash">Raven Feathers</option>
              <option value="emoji_events">Champion Trophy</option>
            </select>
          </div>
        </div>

        <!-- Row 5: Stats (ATK, DEF, SPD) -->
        <div class="p-2.5 rounded-xl bg-cyber-void border border-slate-800 space-y-2">
          <div class="text-[10px] font-bold text-slate-300 uppercase">JANG STATLARI (0..100)</div>
          <div class="grid grid-cols-3 gap-2.5">
            <div>
              <label for="stat-atk" class="block text-rose-400 mb-1 font-bold text-[10px]">ATK (HUJUM)</label>
              <input
                id="stat-atk"
                type="number"
                min="0"
                max="100"
                bind:value={cardForm.atk}
                class="w-full px-2.5 py-1.5 bg-[#080c14] border border-slate-700 rounded-xl text-rose-300 font-bold focus:border-rose-400 focus:outline-none text-center"
              />
            </div>
            <div>
              <label for="stat-def" class="block text-cyan-400 mb-1 font-bold text-[10px]">DEF (HIMOYA)</label>
              <input
                id="stat-def"
                type="number"
                min="0"
                max="100"
                bind:value={cardForm.def}
                class="w-full px-2.5 py-1.5 bg-[#080c14] border border-slate-700 rounded-xl text-cyan-300 font-bold focus:border-cyan-400 focus:outline-none text-center"
              />
            </div>
            <div>
              <label for="stat-spd" class="block text-amber-400 mb-1 font-bold text-[10px]">SPD (TEZLIK)</label>
              <input
                id="stat-spd"
                type="number"
                min="0"
                max="100"
                bind:value={cardForm.spd}
                class="w-full px-2.5 py-1.5 bg-[#080c14] border border-slate-700 rounded-xl text-amber-300 font-bold focus:border-amber-400 focus:outline-none text-center"
              />
            </div>
          </div>
        </div>

        <!-- Row 6: Image Input & Quick Image Selector -->
        <div class="p-2.5 rounded-xl bg-cyber-void border border-slate-800 space-y-2">
          <div class="flex items-center justify-between">
            <label for="card-image-url" class="text-[10px] font-bold text-slate-300 uppercase">
              KARTA RASMI (IMAGE PATH YOKI URL)
            </label>
            <button
              type="button"
              on:click={() => isQuickImagePickerOpen = !isQuickImagePickerOpen}
              class="text-[10px] text-purple-400 hover:text-purple-300 underline font-bold"
            >
              {isQuickImagePickerOpen ? "Yopish ▲" : "25 ta mavjud rasmdan tanlash ▼"}
            </button>
          </div>

          <div class="flex items-center gap-2">
            <input
              id="card-image-url"
              type="text"
              placeholder="/images/cards/card_01.png"
              bind:value={cardForm.image}
              class="w-full px-2.5 py-1.5 bg-[#080c14] border border-slate-700 rounded-xl text-slate-100 focus:border-purple-500 focus:outline-none text-xs"
            />
            {#if cardForm.image}
              <div class="w-10 h-10 rounded-lg bg-black border border-slate-700 overflow-hidden flex-shrink-0">
                <img
                  src={cardForm.image}
                  alt="preview"
                  class="w-full h-full object-contain p-0.5"
                  on:error={(e) => { e.target.style.display = 'none'; }}
                />
              </div>
            {/if}
          </div>

          <!-- Quick Image Picker Grid -->
          {#if isQuickImagePickerOpen}
            <div class="pt-2 border-t border-slate-800">
              <div class="text-[9px] text-slate-400 mb-1">Mavjud 25 ta PUBG karta san'atidan tanlang:</div>
              <div class="grid grid-cols-5 sm:grid-cols-9 gap-1.5 max-h-36 overflow-y-auto p-1 bg-[#080c14] rounded-xl border border-slate-800">
                {#each PRESET_CARD_IMAGES as imgPath, i}
                  <button
                    type="button"
                    on:click={() => { cardForm.image = imgPath; isQuickImagePickerOpen = false; }}
                    class="relative aspect-[3/4] rounded-lg bg-black/60 border hover:border-purple-400 transition-all overflow-hidden p-0.5 {cardForm.image === imgPath ? 'border-purple-500 ring-2 ring-purple-500/50' : 'border-slate-800'}"
                    title={`Card #${i + 1}`}
                  >
                    <img src={imgPath} alt={`#${i + 1}`} class="w-full h-full object-contain" />
                    <span class="absolute bottom-0.5 right-0.5 text-[8px] bg-black/80 px-1 rounded text-slate-300 font-mono">
                      {i + 1}
                    </span>
                  </button>
                {/each}
              </div>
            </div>
          {/if}
        </div>

        <!-- Row 7: Coin Limit & Status -->
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
          <div>
            <label for="card-coin-limit" class="block text-slate-400 mb-1 font-bold text-[10px]">
              OCHILISH COIN LIMITI (COIN)
            </label>
            <div class="flex items-center gap-1.5">
              <span class="text-amber-400 font-bold">🪙</span>
              <input
                id="card-coin-limit"
                type="number"
                min="0"
                step="1000"
                placeholder="Masalan: 12,000"
                bind:value={cardForm.coin_limit}
                class="w-full px-2.5 py-1.5 bg-[#080c14] border border-slate-700 rounded-xl text-slate-100 font-bold focus:border-amber-400 focus:outline-none"
              />
            </div>
          </div>

          <div class="flex items-center justify-between sm:justify-start sm:gap-4 self-end pb-1.5">
            <span class="text-slate-300 font-bold text-[11px]">HOLAT:</span>
            <label class="flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                bind:checked={cardForm.is_active}
                class="accent-purple-500 w-4 h-4"
              />
              <span class={cardForm.is_active ? "text-emerald-400 font-bold text-[11px]" : "text-slate-500 text-[11px]"}>
                {cardForm.is_active ? "FAOL (Active)" : "NOFAOL (Inactive)"}
              </span>
            </label>
          </div>
        </div>
      </div>

      <!-- Modal Footer -->
      <div class="pt-3 border-t border-slate-800 flex items-center justify-end gap-2 flex-shrink-0">
        <button
          type="button"
          on:click={() => isCardModalOpen = false}
          class="px-3.5 py-1.5 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-300 font-mono text-[11px] transition-colors"
        >
          Bekor qilish
        </button>
        <button
          type="button"
          on:click={handleSaveCard}
          disabled={isSavingCardsConfig}
          class="px-4 py-1.5 rounded-xl bg-gradient-to-r from-purple-600 to-fuchsia-600 hover:from-purple-500 hover:to-fuchsia-500 text-white font-headline font-bold text-[11px] shadow-[0_0_15px_rgba(168,85,247,0.4)] disabled:opacity-50 transition-all flex items-center gap-1.5"
        >
          {#if isSavingCardsConfig}
            <span>Saqlanmoqda...</span>
          {:else}
            <span>💾 Saqlash</span>
          {/if}
        </button>
      </div>
    </div>
  </div>
{/if}
