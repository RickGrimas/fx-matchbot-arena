<script>
  import { onMount, onDestroy } from 'svelte';
  import { currentUser } from '../stores/userStore';
  import { getUserProfile } from '../api/users';
  import { getTelegramUser } from '../api/client';
  import { 
    REWARDS, 
    activeWheelSectors,
    initWheelConfig,
    spinsRemaining, 
    freeSpinsLeft,
    bonusSpins,
    syncSpinStatus,
    userSpinRewards,
    fetchUserSpinRewards,
    useSpinInventoryItem,
    spinHistory, 
    executeSpin, 
    claimReward, 
    getTimeUntilMidnight,
    computeShortLabel,
    activeSpinSubView
  } from '../stores/spinStore';
  import { navigateTo, isEditProfileOpen } from '../stores/navStore';
  import CoinTapper from '../components/CoinTapper.svelte';
  import CardCollectionView from '../components/CardCollectionView.svelte';
  import { initCoinStore, coinsBalance } from '../stores/coinStore';
  import { activeCardData, unlockedCardIds, TOTAL_CARDS, initCardStore } from '../stores/cardStore';
  import { t, formatMatchDateTime, currentLang } from '../stores/i18nStore';
  import { playSfx, startWheelSpin, stopWheelSpin, playWheelTick, triggerHaptic } from '../stores/audioStore';

  function getPrizeName(item, lang) {
    if (!item) return '';
    const rId = item.rewardId || REWARDS.find(r => r.name === item.name || r.id === item.id)?.id;
    if (rId) {
      const key = `reward_${rId}_name`;
      const trans = $t(key);
      if (trans && trans !== key) return trans;
    }
    // Fallback dictionary by Uzbek reward name
    if (lang === 'ru') {
      const ruNames = {
        '+100 FX Tangasi': '+100 Монет FXC',
        '1x Karta Ochish Imkoni': '1x Открытие Карты',
        '60 UC Vauchyer': '60 UC Ваучер',
        '+300 FX Tangasi': '+300 FX Монет',
        "To'liq Quvvat Booster": 'Бустер Полной Энергии',
        '30 UC Vauchyer': '30 UC Ваучер',
        '+250 FX Tangasi': '+250 FX Монет',
        'Classic Crate Kupon': 'Купон Classic Crate',
        "Secret Airdrop Sandig'i": "Секретный Ящик Аирдропа",
        '+50 FX Tangasi': '+50 FX Монет',
        '+500 FX Tangasi': '+500 FX Монет',
        '2x Karta Ochish Imkoni': '2x Открытия Карт',
        "+1 Qo'shimcha Urinish": '+1 Дополнительная Попытка',
        '+750 FX Tangasi': '+750 FX Монет',
        'Premium Crate Kupon': 'Купон Premium Crate'
      };
      return ruNames[item.name] || item.name;
    }
    if (lang === 'en') {
      const enNames = {
        '+100 FX Tangasi': '+100 FX Coins',
        '1x Karta Ochish Imkoni': '1x Card Pick Chance',
        '60 UC Vauchyer': '60 UC Voucher',
        '+300 FX Tangasi': '+300 FX Coins',
        "To'liq Quvvat Booster": 'Full Energy Booster',
        '30 UC Vauchyer': '30 UC Voucher',
        '+250 FX Tangasi': '+250 FX Coins',
        'Classic Crate Kupon': 'Classic Crate Coupon',
        "Secret Airdrop Sandig'i": "Secret Airdrop Crate",
        '+50 FX Tangasi': '+50 FX Coins',
        '+500 FX Tangasi': '+500 FX Coins',
        '2x Karta Ochish Imkoni': '2x Card Pick Chance',
        "+1 Qo'shimcha Urinish": '+1 Extra Attempt',
        '+750 FX Tangasi': '+750 FX Coins',
        'Premium Crate Kupon': 'Premium Crate Coupon'
      };
      return enNames[item.name] || item.name;
    }
    return item.name;
  }

  const OFFICIAL_SHORT_NAMES = [
    '+100 FXC',
    '1x Karta',
    '60 UC',
    '+300 FXC',
    "To'liq Quvvat",
    '30 UC',
    '+250 FXC',
    'Kupon',
    'Airdrop',
    '+50 FXC',
    '+500 FXC',
    '2x Karta',
    '+1 Omad',
    '+750 FXC',
    'Prem Kupon'
  ];

  function getSectorLabel(sector, index) {
    // 1. Dynamic short label directly from sector model if available
    if (sector?.shortName && typeof sector.shortName === 'string' && !sector.shortName.startsWith('reward_')) {
      return sector.shortName;
    }
    // 2. Computed short label from live prize fields (title, amount, reward_type)
    const dynamic = computeShortLabel(sector);
    if (dynamic) {
      return dynamic;
    }
    // 3. Fallback to default slot names
    const slotIdx = (sector?.slot_index ? sector.slot_index - 1 : index) % 15;
    return OFFICIAL_SHORT_NAMES[slotIdx] || `Slot #${slotIdx + 1}`;
  }

  function getPrizeDescription(item, lang) {
    if (!item) return '';
    const rId = item.rewardId || REWARDS.find(r => r.name === item.name || r.id === item.id)?.id || item.id;
    if (rId) {
      const key = `reward_${rId}_desc`;
      const trans = $t(key);
      if (trans && trans !== key && !trans.startsWith('reward_')) return trans;
    }
    if (item.description && typeof item.description === 'string' && !item.description.startsWith('reward_')) {
      return item.description;
    }
    // Dynamic fallback based on type and value
    const val = item.value || item.amount || 1;
    if (item.type === 'card_pick' || item.reward_type === 'card_pick') {
      if (lang === 'ru') return `Получено ${val} шанса открыть карту из секретной коллекции PUBG 25!`;
      if (lang === 'en') return `Granted ${val} free pick chance to reveal cards in the 25 PUBG collection!`;
      return `25-talik sirli PUBG kartalari uchun ${val} ta bepul ochish imkoniyati berildi!`;
    }
    if (item.type === 'energy_refill' || item.reward_type === 'energy_refill') {
      if (lang === 'ru') return `Энергия для тапа монет мгновенно восстановлена на 100% (3000 энергии)!`;
      if (lang === 'en') return `Tap energy instantly replenished to 100% (3,000 Energy)!`;
      return `Tangani bosish quvvati bir zumda 100% (3000 energiya) ga to'ldirildi!`;
    }
    if (item.type === 'coins' || item.reward_type === 'coins') {
      if (lang === 'ru') return `На ваш баланс успешно зачислено +${val} монет FXC!`;
      if (lang === 'en') return `+${val} FXC coins credited to your wallet balance!`;
      return `FX Arena hisobingizga +${val} FXC tangasi muvaffaqiyatli qo'shildi!`;
    }
    if (item.type === 'uc' || item.reward_type === 'uc') {
      if (lang === 'ru') return `Подарочный ваучер на ${val} UC для PUBG Mobile! Будет отправлен на ваш ID.`;
      if (lang === 'en') return `Direct ${val} UC voucher gift for PUBG Mobile sent to your ID!`;
      return `PUBG Mobile hisobingizga to'g'ridan-to'g'ri ${val} UC sovg'asi! ID raqamingizga yuboriladi.`;
    }
    if (item.type === 'spin' || item.reward_type === 'spin') {
      if (lang === 'ru') return `Вам начислена +${val} дополнительная попытка в Колесе Удачи!`;
      if (lang === 'en') return `+${val} Extra Lucky Spin attempt added to your balance!`;
      return `Omad Barabanini yana +${val} marta bepul aylantirish imkoniyati berildi!`;
    }
    if (item.type === 'coupon' || item.type === 'ticket' || item.reward_type === 'ticket') {
      if (lang === 'ru') return `Официальный промо-купон для открытия ящиков в PUBG Mobile.`;
      if (lang === 'en') return `Official promo coupon for opening crates in PUBG Mobile.`;
      return `PUBG Mobile sandig'ini ochish uchun maxsus rasmiy promo-kod.`;
    }
    if (item.type === 'crate' || item.type === 'item' || item.reward_type === 'item') {
      if (lang === 'ru') return `PUBG Airdrop секретный ящик с эксклюзивными наградами!`;
      if (lang === 'en') return `Secret PUBG Airdrop crate with exclusive loot rewards!`;
      return `PUBG Airdrop maxfiy sandig'i! Super eksklyuziv sovg'alar to'plami.`;
    }
    return `${item.name || item.title || "Omad sovg'asi"} - FX Arena yutug'i!`;
  }

  function getPrizeStatus(statusStr, lang) {
    if (!statusStr) return lang === 'ru' ? 'Получено' : (lang === 'en' ? 'Claimed' : 'Yutib olindi');
    if (lang === 'ru') {
      if (statusStr.includes('Hisobga')) return 'Зачислено';
      if (statusStr.includes('Faol')) return 'Активировано';
      if (statusStr.includes('Kupon')) return 'Купон выдан';
      if (statusStr.includes('Zahirada')) return 'В запасе';
      if (statusStr.includes("O'rnatilgan") || statusStr.includes("Ornatilgan")) return 'Установлено';
      if (statusStr.includes('Moderator')) return 'На проверке';
      return 'Получено';
    }
    if (lang === 'en') {
      if (statusStr.includes('Hisobga')) return 'Credited';
      if (statusStr.includes('Faol')) return 'Activated';
      if (statusStr.includes('Kupon')) return 'Coupon issued';
      if (statusStr.includes('Zahirada')) return 'In Stock';
      if (statusStr.includes("O'rnatilgan") || statusStr.includes("Ornatilgan")) return 'Equipped';
      if (statusStr.includes('Moderator')) return 'In Review';
      return 'Claimed';
    }
    return statusStr;
  }

  function handleGoToProfile() {
    playSfx('modal_open');
    triggerHaptic('medium');
    navigateTo('intel');
    isEditProfileOpen.set(true);
  }

  let activeSubView = 'spin'; // 'spin' | 'tapper' | 'cards'
  $: if ($activeSpinSubView && $activeSpinSubView !== activeSubView) {
    if ($activeSpinSubView === 'missions' || $activeSpinSubView === 'tasks') {
      navigateTo('tasks');
    } else if ($activeSpinSubView === 'tap' || $activeSpinSubView === 'tapper') {
      activeSubView = 'tapper';
    } else if ($activeSpinSubView === 'wheel' || $activeSpinSubView === 'spin') {
      activeSubView = 'spin';
    } else if ($activeSpinSubView === 'cards') {
      activeSubView = 'cards';
    } else {
      activeSubView = $activeSpinSubView;
    }
  }

  // Wheel configuration
  const WHEEL_RADIUS = 188;
  const CENTER_X = 200;
  const CENTER_Y = 200;

  // Dynamic 15 sectors loaded live from Super Admin backend
  $: currentWheelSectors = ($activeWheelSectors && $activeWheelSectors.length === 15) ? $activeWheelSectors : REWARDS;
  $: TOTAL_SECTORS = currentWheelSectors.length;
  $: SECTOR_ANGLE = 360 / TOTAL_SECTORS;

  // Wheel animation states
  let isSpinning = false;
  let wheelRotation = 0;
  let wonReward = null;
  let showWonModal = false;
  let showInfoModal = false;
  let pointerTicking = false;
  let tickInterval = null;
  let spinWarningMsg = '';
  let spinWarningTimeout = null;

  function toggleInfoModal() {
    showInfoModal = !showInfoModal;
    playSfx(showInfoModal ? 'modal_open' : 'modal_close');
    triggerHaptic('light');
  }

  // Countdown timer to midnight
    let bottomTab = 'history'; // 'history' | 'inventory'
  let copiedVoucherId = null;

  function copyVoucherCode(code, id) {
    if (!code) return;
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(code);
      } else {
        const ta = document.createElement('textarea');
        ta.value = code;
        document.body.appendChild(ta);
        ta.select();
        document.execCommand('copy');
        document.body.removeChild(ta);
      }
      copiedVoucherId = id;
      playSfx('click');
      triggerHaptic('light');
      setTimeout(() => {
        if (copiedVoucherId === id) copiedVoucherId = null;
      }, 2500);
    } catch (e) {
      console.warn("Could not copy voucher code:", e);
    }
  }

  let itemUsingId = null;

  async function handleUseItem(item) {
    if (itemUsingId || !item) return;
    itemUsingId = item.id;
    triggerHaptic('medium');
    try {
      const res = await useSpinInventoryItem(item.id);
      if (res && res.success) {
        if (['crate', 'item', 'airdrop'].includes(item.reward_type)) {
          playSfx('gacha_reveal');
        } else if (['ticket', 'vip'].includes(item.reward_type)) {
          playSfx('victory');
        } else {
          playSfx('claim');
        }
        triggerHaptic('success');
      }
    } catch (e) {
      triggerHaptic('error');
    } finally {
      itemUsingId = null;
    }
  }

  function getInventoryStatusMeta(item, lang) {
    const type = (item.reward_type || '').toLowerCase();
    const st = (item.status || 'pending').toLowerCase();
    if (type === 'uc') {
      if (st === 'delivered') {
        return {
          label: lang === 'ru' ? 'Доставлено' : lang === 'en' ? 'Delivered' : 'Yetkazildi',
          badgeClass: 'text-emerald-400 bg-emerald-500/10 border-emerald-500/30',
          icon: 'check_circle'
        };
      }
      return {
        label: lang === 'ru' ? 'В обработке (Midasbuy)' : lang === 'en' ? 'Pending (Midasbuy)' : 'Kutilmoqda (Admin yuboradi)',
        badgeClass: 'text-amber-400 bg-amber-500/10 border-amber-500/30',
        icon: 'hourglass_top'
      };
    }
    if (st === 'used') {
      return {
        label: lang === 'ru' ? 'Использовано' : lang === 'en' ? 'Used' : 'Ishlatilgan',
        badgeClass: 'text-slate-400 bg-slate-500/10 border-slate-500/30',
        icon: 'done_all'
      };
    }
    return {
      label: lang === 'ru' ? 'В запасе / Доступно' : lang === 'en' ? 'In Inventory' : 'Faol / Zahirada',
      badgeClass: 'text-cyber-cyan bg-cyan-500/10 border-cyber-cyan/30',
      icon: 'verified'
    };
  }

  let countdownStr = "00:00:00";
  let countdownTimer = null;

  // Reactively calculate SVG path for each sector based on live admin configuration
  $: sectorsData = currentWheelSectors.map((reward, i) => {
    const a1 = (i * SECTOR_ANGLE - 90) * Math.PI / 180;
    const aMid = ((i + 0.5) * SECTOR_ANGLE - 90) * Math.PI / 180;
    const a2 = ((i + 1) * SECTOR_ANGLE - 90) * Math.PI / 180;
    const x1 = CENTER_X + WHEEL_RADIUS * Math.cos(a1);
    const y1 = CENTER_Y + WHEEL_RADIUS * Math.sin(a1);
    const xm = CENTER_X + WHEEL_RADIUS * Math.cos(aMid);
    const ym = CENTER_Y + WHEEL_RADIUS * Math.sin(aMid);
    const x2 = CENTER_X + WHEEL_RADIUS * Math.cos(a2);
    const y2 = CENTER_Y + WHEEL_RADIUS * Math.sin(a2);
    const pathD = `M ${CENTER_X} ${CENTER_Y} L ${x1.toFixed(2)} ${y1.toFixed(2)} A ${WHEEL_RADIUS} ${WHEEL_RADIUS} 0 0 1 ${x2.toFixed(2)} ${y2.toFixed(2)} Z`;
    const halfPathD = `M ${CENTER_X} ${CENTER_Y} L ${x1.toFixed(2)} ${y1.toFixed(2)} A ${WHEEL_RADIUS} ${WHEEL_RADIUS} 0 0 1 ${xm.toFixed(2)} ${ym.toFixed(2)} Z`;

    // Inset glowing frame contour for 5 High-Tier Blazing Neon Gold sectors
    const padAngle = 1.9 * Math.PI / 180;
    const ia1 = a1 + padAngle;
    const ia2 = a2 - padAngle;
    const rIn = 53;
    const rOut = 181;
    const ix1In = CENTER_X + rIn * Math.cos(ia1);
    const iy1In = CENTER_Y + rIn * Math.sin(ia1);
    const ix1Out = CENTER_X + rOut * Math.cos(ia1);
    const iy1Out = CENTER_Y + rOut * Math.sin(ia1);
    const ix2Out = CENTER_X + rOut * Math.cos(ia2);
    const iy2Out = CENTER_Y + rOut * Math.sin(ia2);
    const ix2In = CENTER_X + rIn * Math.cos(ia2);
    const iy2In = CENTER_Y + rIn * Math.sin(ia2);
    const insetPathD = `M ${ix1In.toFixed(2)} ${iy1In.toFixed(2)} L ${ix1Out.toFixed(2)} ${iy1Out.toFixed(2)} A ${rOut} ${rOut} 0 0 1 ${ix2Out.toFixed(2)} ${iy2Out.toFixed(2)} L ${ix2In.toFixed(2)} ${iy2In.toFixed(2)} A ${rIn} ${rIn} 0 0 0 ${ix1In.toFixed(2)} ${iy1In.toFixed(2)} Z`;

    // Plasma beam polygon along center of High-tier sector
    const bPad = 4.6 * Math.PI / 180;
    const bx1In = CENTER_X + 52 * Math.cos(aMid - bPad);
    const by1In = CENTER_Y + 52 * Math.sin(aMid - bPad);
    const bx2In = CENTER_X + 52 * Math.cos(aMid + bPad);
    const by2In = CENTER_Y + 52 * Math.sin(aMid + bPad);
    const bx2Out = CENTER_X + 183 * Math.cos(aMid + bPad * 0.65);
    const by2Out = CENTER_Y + 183 * Math.sin(aMid + bPad * 0.65);
    const bx1Out = CENTER_X + 183 * Math.cos(aMid - bPad * 0.65);
    const by1Out = CENTER_Y + 183 * Math.sin(aMid - bPad * 0.65);
    const highBeamPoints = `${bx1In.toFixed(1)},${by1In.toFixed(1)} ${bx1Out.toFixed(1)},${by1Out.toFixed(1)} ${bx2Out.toFixed(1)},${by2Out.toFixed(1)} ${bx2In.toFixed(1)},${by2In.toFixed(1)}`;

    // Outer highlight arc for High-tier Neon Gold sectors
    const arcR = 185;
    const ax1 = CENTER_X + arcR * Math.cos(a1 + 0.015);
    const ay1 = CENTER_Y + arcR * Math.sin(a1 + 0.015);
    const ax2 = CENTER_X + arcR * Math.cos(a2 - 0.015);
    const ay2 = CENTER_Y + arcR * Math.sin(a2 - 0.015);
    const outerArcD = `M ${ax1.toFixed(2)} ${ay1.toFixed(2)} A ${arcR} ${arcR} 0 0 1 ${ax2.toFixed(2)} ${ay2.toFixed(2)}`;

    // Laser red divider spoke coordinates (from hub r=46 to rim r=188)
    const spokeStartX = CENTER_X + 46 * Math.cos(a1);
    const spokeStartY = CENTER_Y + 46 * Math.sin(a1);
    const spokeEndX = x1;
    const spokeEndY = y1;

    // Sector rotation for text/icon
    const rotDeg = (i + 0.5) * SECTOR_ANGLE;
    const isLeftHalf = rotDeg > 180;
    const textRot = isLeftHalf ? 90 : -90;

    // 5 High Slots (2, 5, 8, 11, 14 zero-indexed) -> PUBG Conqueror Dark-Gold, 10 Normal Slots -> Tactical Gunmetal Obsidian
    const isHigh = Boolean(reward.isHigh || reward.tier === 'high' || [2, 5, 8, 11, 14].includes(i));
    const prevIdx = (i - 1 + TOTAL_SECTORS) % TOTAL_SECTORS;
    const isGoldSpoke = isHigh || [2, 5, 8, 11, 14].includes(prevIdx);

    const fill = isHigh
      ? 'url(#pubgGoldSliceGrad)'
      : (i % 2 === 0 ? 'url(#pubgDarkGradA)' : 'url(#pubgDarkGradB)');

    const rType = (reward.type || reward.reward_type || '').toLowerCase();
    let neonColor = '#00f0ff';
    if (rType === 'uc') {
      neonColor = '#ffd700';
    } else if (rType === 'crate' || rType === 'item') {
      neonColor = '#ff2a6d';
    } else if (rType === 'card_pick') {
      neonColor = '#c084fc';
    } else if (rType === 'energy_refill') {
      neonColor = '#22c55e';
    } else if (rType === 'coupon' || rType === 'ticket') {
      neonColor = '#fb923c';
    } else if (rType === 'spin') {
      neonColor = '#2dd4bf';
    }

    const rawIcon = reward.icon || reward.icon_name || 'card_giftcard';
    const iconName = rawIcon === 'featured_play_list' ? 'package_2' : rawIcon;
    const stroke = isGoldSpoke ? '#ffd700' : '#00e5ff';

    // Hardware-accelerated vector icon type detection (iOS WebKit & Android 100% safe)
    let iconType = 'coins';
    const rawIconLower = String(rawIcon).toLowerCase();
    if (rType === 'uc' || rawIconLower.includes('monetization') || rawIconLower.includes('money')) {
      iconType = 'uc';
    } else if (rType === 'card_pick' || rawIconLower === 'style' || rawIconLower.includes('card')) {
      iconType = 'card_pick';
    } else if (rType === 'energy_refill' || rawIconLower === 'bolt' || rawIconLower.includes('energy') || rawIconLower.includes('power')) {
      iconType = 'energy_refill';
    } else if (rType === 'crate' || rType === 'item' || rawIconLower.includes('package') || rawIconLower.includes('gift')) {
      iconType = 'crate';
    } else if (rType === 'coupon' || rType === 'ticket' || rawIconLower.includes('inventory') || rawIconLower.includes('redeem')) {
      iconType = 'coupon';
    } else if (rType === 'spin' || rawIconLower.includes('replay') || rawIconLower.includes('refresh')) {
      iconType = 'spin';
    } else if (rType === 'coins' || rawIconLower.includes('toll') || rawIconLower.includes('coin')) {
      iconType = 'coins';
    }

    return {
      ...reward,
      isHigh,
      isGoldSpoke,
      pathD,
      halfPathD,
      insetPathD,
      highBeamPoints,
      outerArcD,
      spokeStartX,
      spokeStartY,
      spokeEndX,
      spokeEndY,
      rotDeg,
      textRot,
      fill,
      stroke,
      neonColor,
      iconName,
      iconType
    };
  });

  // Calculate LED lights around rim
  const ledLights = Array.from({ length: 30 }, (_, idx) => {
    const angle = (idx * (360 / 30)) * Math.PI / 180;
    const r = WHEEL_RADIUS + 4.5;
    return {
      cx: CENTER_X + r * Math.cos(angle),
      cy: CENTER_Y + r * Math.sin(angle),
      idx
    };
  });

  let lastMidnightSynced = false;
  function updateCountdown() {
    const time = getTimeUntilMidnight();
    countdownStr = time.formatted;
    if (time.totalSeconds <= 1 && !lastMidnightSynced) {
      lastMidnightSynced = true;
      initWheelConfig();
      syncSpinStatus();
      setTimeout(() => { lastMidnightSynced = false; }, 5000);
    }
  }

  onMount(async () => {
    initCoinStore();
    initCardStore();
    initWheelConfig();
    syncSpinStatus();
    fetchUserSpinRewards();
    updateCountdown();
    countdownTimer = setInterval(updateCountdown, 1000);

    // Refresh live user balance directly from backend
    try {
      const tgUser = getTelegramUser();
      if (tgUser && tgUser.telegram_id) {
        const freshUser = await getUserProfile(tgUser.telegram_id);
        if (freshUser && freshUser.coins !== undefined && freshUser.coins !== null) {
          currentUser.update(u => ({ ...u, ...freshUser }));
        }
      }
    } catch (e) {
      console.warn("SpinPage profile refresh notice:", e);
    }
  });

  let spinAnimationId = null;

  onDestroy(() => {
    if (countdownTimer) clearInterval(countdownTimer);
    if (tickInterval) clearInterval(tickInterval);
    if (tickPointerTimer) clearTimeout(tickPointerTimer);
    if (spinWarningTimeout) clearTimeout(spinWarningTimeout);
    if (spinAnimationId) cancelAnimationFrame(spinAnimationId);
    stopWheelSpin();
  });

  let tickPointerTimer = null;

  async function handleStartSpin() {
    if (isSpinning) return;
    if ($spinsRemaining <= 0) {
      playSfx('warning');
      triggerHaptic('warning');
      spinWarningMsg = $t('spins_ended_desc') || "Bugungi bepul urinishlar tugagan. Ertaga 00:00 da yangilanadi!";
      if (spinWarningTimeout) clearTimeout(spinWarningTimeout);
      spinWarningTimeout = setTimeout(() => { spinWarningMsg = ''; }, 3500);
      return;
    }

    playSfx('click_heavy');
    triggerHaptic('medium');
    if (spinAnimationId) {
      cancelAnimationFrame(spinAnimationId);
      spinAnimationId = null;
    }
    isSpinning = true;
    spinWarningMsg = '';

    // Instant Start Physics at t = 0 (Zero Network Delay)
    const startTime = performance.now();
    let lastTime = startTime;
    let currentAngle = wheelRotation;
    const maxCruiseSpeed = 1200; // ~3.3 full revolutions per second
    let currentVelocity = 0;
    let state = 'accelerating'; // 'accelerating' -> 'cruising' -> 'decelerating' -> 'done'
    let decelStartTime = 0;
    let decelStartAngle = 0;
    let finalTargetAngle = null;
    let resolvedReward = null;
    let lastTickSector = Math.floor(wheelRotation / SECTOR_ANGLE);

    // Trigger authoritative backend server RNG request
    const spinPromise = executeSpin(wheelRotation, currentWheelSectors);
    spinPromise.then(result => {
      if (result && result.success) {
        resolvedReward = result.reward;
        
        // Calculate exact landing angle for chosen sector
        const targetSectorIndex = result.sectorIndex !== undefined ? result.sectorIndex : 0;
        const targetOffset = (360 - (targetSectorIndex + 0.5) * SECTOR_ANGLE) % 360;
        const normalizedTargetOffset = (targetOffset + 360) % 360;

        // Ensure 3 full dramatic spins (1080 deg) from current position
        const currentMod = (currentAngle % 360 + 360) % 360;
        let diff = normalizedTargetOffset - currentMod;
        if (diff < 0) diff += 360;
        
        // Add subtle organic jitter (+- 3.5 deg within the 24 deg sector)
        const jitter = (Math.random() - 0.5) * (SECTOR_ANGLE * 0.28);
        finalTargetAngle = currentAngle + 3 * 360 + diff + jitter;

        // If already cruising or past acceleration, start deceleration immediately
        if (state === 'cruising') {
          state = 'decelerating';
          decelStartTime = performance.now();
          decelStartAngle = currentAngle;
        }
      } else {
        // If server failed (e.g. maintenance mode or network error)
        isSpinning = false;
        pointerTicking = false;
        if (spinAnimationId) cancelAnimationFrame(spinAnimationId);
        playSfx('error');
        triggerHaptic('error');
        spinWarningMsg = result?.error || "Urinishlar tugagan yoki tarmoq xatosi";
        if (spinWarningTimeout) clearTimeout(spinWarningTimeout);
        spinWarningTimeout = setTimeout(() => { spinWarningMsg = ''; }, 3500);
        syncSpinStatus();
      }
    }).catch(err => {
      isSpinning = false;
      pointerTicking = false;
      if (spinAnimationId) cancelAnimationFrame(spinAnimationId);
      playSfx('error');
      triggerHaptic('error');
      spinWarningMsg = err?.response?.data?.detail || err?.message || "Tarmoqda xatolik yuz berdi";
      if (spinWarningTimeout) clearTimeout(spinWarningTimeout);
      spinWarningTimeout = setTimeout(() => { spinWarningMsg = ''; }, 3500);
      syncSpinStatus();
    });

    // High-precision angle-coupled 60 FPS physics ticker
    const tickPhysics = (now) => {
      if (!isSpinning) return;
      const dt = Math.min(0.064, (now - lastTime) / 1000);
      lastTime = now;

      if (state === 'accelerating') {
        const elapsed = now - startTime;
        const p = Math.min(1.0, elapsed / 450); // 450ms smooth acceleration ramp
        currentVelocity = maxCruiseSpeed * Math.sin((p * Math.PI) / 2);
        currentAngle += currentVelocity * dt;

        if (p >= 1.0) {
          if (finalTargetAngle !== null) {
            state = 'decelerating';
            decelStartTime = now;
            decelStartAngle = currentAngle;
          } else {
            state = 'cruising';
          }
        }
      } else if (state === 'cruising') {
        currentVelocity = maxCruiseSpeed;
        currentAngle += currentVelocity * dt;

        if (finalTargetAngle !== null) {
          state = 'decelerating';
          decelStartTime = now;
          decelStartAngle = currentAngle;
        }
      } else if (state === 'decelerating') {
        const decelElapsed = now - decelStartTime;
        const decelDuration = 2800; // Snappy, exciting 2.8s deceleration
        const p = Math.min(1.0, decelElapsed / decelDuration);

        // Dynamic Quartic Deceleration curve: 1 - (1 - p)^3.2
        const ease = 1 - Math.pow(1 - p, 3.2);
        const baseAngle = decelStartAngle + (finalTargetAngle - decelStartAngle) * ease;

        // Realistic Detent Settling in last 300ms (p >= 0.89)
        if (p >= 0.89 && p < 1.0) {
          const settleProgress = (p - 0.89) / 0.11;
          const bounce = Math.sin(settleProgress * Math.PI) * 1.5 * (1 - settleProgress);
          currentAngle = baseAngle - bounce;
        } else {
          currentAngle = baseAngle;
        }

        currentVelocity = Math.max(12, (1 - p) * maxCruiseSpeed);

        if (p >= 1.0) {
          state = 'done';
          currentAngle = finalTargetAngle;
          wheelRotation = finalTargetAngle;
          pointerTicking = false;
          playWheelTick(1.0, true); // Authentic Revolver Cylinder Lock (KLIK-CHING!)
          finishSpin(resolvedReward);
          return;
        }
      }

      wheelRotation = currentAngle;

      // =========================================================================
      // AUDIO-PHYSICS SYNCHRONIZATION:
      // A sector divider passes the top pointer needle every SECTOR_ANGLE (24 deg)!
      // =========================================================================
      const currentTickSector = Math.floor(wheelRotation / SECTOR_ANGLE);
      if (currentTickSector > lastTickSector) {
        lastTickSector = currentTickSector;

        // Velocity-scaled mechanical ratchet tick sound
        const normVelocity = Math.min(1.0, Math.max(0.2, currentVelocity / maxCruiseSpeed));
        playWheelTick(normVelocity);

        // Needle flick animation
        pointerTicking = true;
        if (tickPointerTimer) clearTimeout(tickPointerTimer);
        const resetDelay = Math.max(18, Math.min(55, (24 / Math.max(12, currentVelocity)) * 480));
        tickPointerTimer = setTimeout(() => {
          pointerTicking = false;
        }, resetDelay);

        // Throttled tactile haptic feedback
        if (currentVelocity < 200) {
          triggerHaptic('light');
        } else if (currentVelocity < 600) {
          if (currentTickSector % 2 === 0) triggerHaptic('light');
        } else {
          if (currentTickSector % 4 === 0) triggerHaptic('light');
        }
      }

      spinAnimationId = requestAnimationFrame(tickPhysics);
    };

    spinAnimationId = requestAnimationFrame(tickPhysics);
  }

  function finishSpin(reward) {
    if (spinAnimationId) {
      cancelAnimationFrame(spinAnimationId);
      spinAnimationId = null;
    }
    if (tickPointerTimer) clearTimeout(tickPointerTimer);
    pointerTicking = false;
    isSpinning = false;
    wonReward = reward;

    // Reward sound reveal
    if (wonReward?.rarity === 'gold' || wonReward?.rarity === 'mythic' || wonReward?.rarity === 'legendary' || wonReward?.tier === 'high' || wonReward?.isHigh) {
      playSfx('victory');
    } else {
      playSfx('coin');
    }

    // Success haptic
    triggerHaptic('success');

    // Claim reward & show modal
    claimReward(wonReward);
    showWonModal = true;
  }

  function handleCloseModal() {
    playSfx('modal_close');
    triggerHaptic('light');
    showWonModal = false;
  }
</script>

<div class="flex flex-col w-full px-grid-margin {activeSubView === 'tapper' ? 'h-full flex-1 min-h-0 overflow-hidden gap-1.5 pb-1' : activeSubView === 'cards' ? 'pb-28 gap-3.5' : 'pb-16 gap-3.5'} pt-1.5 max-w-md mx-auto">
  <!-- Sub-Navigation Switcher Tabs (3 Teng Ustunli Grid: Baraban | Arena | Kartalar) -->
  <div class="grid grid-cols-3 gap-1.5 p-1 bg-cyber-void/90 border border-slate-800 chamfer-cut-sm shadow-md">
    <!-- 1. BARABAN -->
    <button 
      type="button"
      on:click={() => {
        if (activeSubView !== 'spin') playSfx('tab_switch');
        activeSubView = 'spin';
        activeSpinSubView.set('spin');
        triggerHaptic('light');
      }}
      class="w-full flex items-center justify-center gap-1.5 py-2 px-1 font-headline text-[10px] sm:text-xs font-black uppercase tracking-tight transition-all chamfer-cut-sm cursor-pointer {activeSubView === 'spin' ? 'bg-gradient-to-r from-amber-500/25 to-amber-600/10 text-amber-400 border border-amber-500/60 shadow-[0_0_10px_rgba(251,191,36,0.25)]' : 'text-slate-400 hover:text-white border border-transparent'}"
    >
      <span class="material-symbols-outlined text-[15px] flex-shrink-0">casino</span>
      <span class="truncate">{$t('tab_spin_wheel')}</span>
    </button>

    <!-- 2. ARENA -->
    <button 
      type="button"
      on:click={() => {
        if (activeSubView !== 'tapper') playSfx('tab_switch');
        activeSubView = 'tapper';
        activeSpinSubView.set('tapper');
        triggerHaptic('light');
      }}
      class="w-full flex items-center justify-center gap-1.5 py-2 px-1 font-headline text-[10px] sm:text-xs font-black uppercase tracking-tight transition-all chamfer-cut-sm cursor-pointer {activeSubView === 'tapper' ? 'bg-gradient-to-r from-cyan-500/25 to-cyber-cyan/10 text-cyber-cyan border border-cyber-cyan/60 shadow-[0_0_10px_rgba(0,240,255,0.25)]' : 'text-slate-400 hover:text-white border border-transparent'}"
    >
      <span class="material-symbols-outlined text-[15px] flex-shrink-0">paid</span>
      <span class="truncate">{$t('tab_coin_arena')}</span>
    </button>

    <!-- 3. KARTALAR -->
    <button 
      type="button"
      on:click={() => {
        if (activeSubView !== 'cards') playSfx('tab_switch');
        activeSubView = 'cards';
        activeSpinSubView.set('cards');
        triggerHaptic('light');
      }}
      class="relative w-full flex items-center justify-center gap-1.5 py-2 px-1 font-headline text-[10px] sm:text-xs font-black uppercase tracking-tight transition-all chamfer-cut-sm cursor-pointer {activeSubView === 'cards' ? 'bg-gradient-to-r from-purple-500/25 via-rose-500/15 to-emerald-500/10 text-purple-300 border border-purple-500/60 shadow-[0_0_10px_rgba(168,85,247,0.3)]' : 'text-slate-400 hover:text-white border border-transparent'}"
    >
      <span class="material-symbols-outlined text-[15px] flex-shrink-0">style</span>
      <span class="truncate">{$t('tab_pubg_cards')}</span>
      {#if !$activeCardData && $unlockedCardIds.length < TOTAL_CARDS}
        <span class="absolute top-1 right-1 w-1.5 h-1.5 rounded-full bg-rose-500 shadow-[0_0_6px_#ff1e56] animate-pulse pointer-events-none"></span>
      {/if}
    </button>
  </div>

  {#if activeSubView === 'spin'}
    <!-- Omad Barabani Telemetriyasi (Faqat Barabanga oid ma'lumotlar) -->
    <div class="grid grid-cols-2 gap-2 font-telemetry">
      <!-- 1. Spins Left -->
      <div class="bg-slate-900/85 border border-amber-500/30 p-2.5 chamfer-cut-sm flex items-center justify-between">
        <div class="flex flex-col">
          <div class="flex items-center gap-1.5">
            <span class="font-mono text-[9px] uppercase tracking-wider text-slate-400 font-bold">{$t('spin_attempts')}</span>
            {#if $bonusSpins > 0}
              <span class="px-1.5 py-0.2 rounded text-[8px] font-bold bg-amber-500/20 text-amber-300 border border-amber-500/40 animate-pulse">
                +{$bonusSpins} BONUS
              </span>
            {/if}
          </div>
          <div class="flex items-baseline gap-1 mt-0.5">
            <span class="font-mono text-sm font-black {$spinsRemaining > 0 ? 'text-amber-400' : 'text-slate-500'}">
              {$spinsRemaining}
            </span>
            <span class="text-[9.5px] text-slate-400 font-medium tracking-tight">
              ({$freeSpinsLeft}/3 bepul{#if $bonusSpins > 0}, +{$bonusSpins}{/if})
            </span>
          </div>
        </div>
        <span class="w-2.5 h-2.5 rounded-full {$spinsRemaining > 0 ? 'bg-amber-400 shadow-[0_0_8px_#fbbf24] animate-pulse' : 'bg-slate-600'}"></span>
      </div>

      <!-- 2. Yangilanish Countdown & Compact Info Button (?) -->
      <div class="bg-slate-900/85 border border-slate-800 p-2.5 chamfer-cut-sm flex items-center justify-between">
        <div class="flex flex-col">
          <span class="font-mono text-[9px] uppercase tracking-wider text-slate-400 font-bold">{$t('spin_refresh')}</span>
          <span class="font-mono text-xs font-bold text-slate-200 mt-0.5">
            {countdownStr}
          </span>
        </div>
        <button 
          type="button"
          on:click={toggleInfoModal}
          class="w-7 h-7 rounded flex items-center justify-center bg-slate-800/80 hover:bg-slate-700 text-slate-400 hover:text-amber-400 transition-colors cursor-pointer border border-slate-700/60"
          title="{$t('rules_spin_title')}"
        >
          <span class="material-symbols-outlined text-[15px]">help_outline</span>
        </button>
      </div>
    </div>

    <!-- Wheel Interactive Arena -->
    <div class="relative flex flex-col items-center justify-center pt-5 pb-5 px-3.5 sm:px-4 bg-[#060a12]/95 border border-cyber-cyan/35 chamfer-cut overflow-hidden shadow-[0_0_30px_rgba(0,240,255,0.08)]">
    <!-- Ambient PUBG Tactical Glow -->
    <div class="absolute inset-0 bg-gradient-to-b from-amber-500/5 via-transparent to-cyber-cyan/5 pointer-events-none"></div>

    <!-- SVG Wheel Container -->
    <div class="relative w-[290px] h-[290px] xs:w-[315px] xs:h-[315px] sm:w-[335px] sm:h-[335px] flex items-center justify-center select-none mt-1">
      <!-- The Top Pointer (PUBG Gold & Tactical Cyan Needle) -->
      <div class="absolute -top-3.5 left-1/2 -translate-x-1/2 z-20 flex flex-col items-center pointer-events-none transition-transform duration-75 {pointerTicking ? '-rotate-12 scale-110' : 'rotate-0'}">
        <svg width="28" height="32" viewBox="0 0 28 32" style="filter: drop-shadow(0 0 8px rgba(255, 215, 0, 0.85)) drop-shadow(0 0 4px rgba(0, 240, 255, 0.7));">
          <polygon points="14,30 2,4 26,4" fill="#ffd700" stroke="#070b14" stroke-width="2" stroke-linejoin="round" />
          <polygon points="14,25 7,6 21,6" fill="#f59e0b" />
          <circle cx="14" cy="7.5" r="2.8" fill="#060a12" stroke="#00f0ff" stroke-width="1.4" />
        </svg>
      </div>

      <!-- Outer Decorative Tactical Halo -->
      <div class="absolute inset-0 rounded-full border-2 border-cyber-cyan/35 shadow-[0_0_24px_rgba(0,240,255,0.18),inset_0_0_20px_rgba(255,215,0,0.14)] pointer-events-none"></div>
      
      <!-- Rotating Wheel Disc (Driven by 60/120 FPS Physics Engine with Hardware Compositing) -->
      <svg 
        class="w-full h-full transform will-change-transform {isSpinning ? 'pointer-events-none' : ''}" 
        style="transform: rotate({wheelRotation.toFixed(2)}deg) translateZ(0); -webkit-transform: rotate({wheelRotation.toFixed(2)}deg) translateZ(0); contain: paint; backface-visibility: hidden;"
        viewBox="0 0 400 400"
      >
        <defs>
          <!-- PUBG Conqueror Dark-Gold Gradient for 5 High-Tier Slots -->
          <radialGradient id="pubgGoldSliceGrad" gradientUnits="userSpaceOnUse" cx="200" cy="200" r="188">
            <stop offset="20%" stop-color="#120b03" />
            <stop offset="50%" stop-color="#2d1a04" />
            <stop offset="80%" stop-color="#6b3e08" />
            <stop offset="100%" stop-color="#b4690e" />
          </radialGradient>

          <!-- High-Tier Plasma Energy Core Beam -->
          <radialGradient id="highGoldPlasmaGrad" gradientUnits="userSpaceOnUse" cx="200" cy="200" r="185">
            <stop offset="22%" stop-color="#fbbf24" stop-opacity="0.15" />
            <stop offset="60%" stop-color="#ffd700" stop-opacity="0.38" />
            <stop offset="90%" stop-color="#ffea00" stop-opacity="0.65" />
            <stop offset="100%" stop-color="#fffbeb" stop-opacity="0.8" />
          </radialGradient>

          <!-- Tactical Gunmetal Obsidian Gradients (Alternating) for 10 Normal Slots -->
          <radialGradient id="pubgDarkGradA" gradientUnits="userSpaceOnUse" cx="200" cy="200" r="188">
            <stop offset="20%" stop-color="#060a12" />
            <stop offset="60%" stop-color="#0b1322" />
            <stop offset="100%" stop-color="#122038" />
          </radialGradient>
          <radialGradient id="pubgDarkGradB" gradientUnits="userSpaceOnUse" cx="200" cy="200" r="188">
            <stop offset="20%" stop-color="#080d18" />
            <stop offset="60%" stop-color="#0f192d" />
            <stop offset="100%" stop-color="#172846" />
          </radialGradient>

          <!-- Tactical Cyan Neon Bloom Filter -->
          <filter id="cyanNeonFilter" x="-25%" y="-25%" width="150%" height="150%">
            <feGaussianBlur stdDeviation="2" result="cBlur" />
            <feMerge>
              <feMergeNode in="cBlur" />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>

          <!-- Conqueror Gold Neon Bloom Filter -->
          <filter id="goldNeonFilter" x="-25%" y="-25%" width="150%" height="150%">
            <feGaussianBlur stdDeviation="2.4" result="gBlur1" />
            <feGaussianBlur stdDeviation="4.8" result="gBlur2" />
            <feMerge>
              <feMergeNode in="gBlur2" />
              <feMergeNode in="gBlur1" />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>
        </defs>

        <!-- 1. Base Sector Fills, 3D Metallic Facets & Tactical Neon Accents -->
        {#each sectorsData as sector, i}
          <g>
            <path 
              d={sector.pathD} 
              fill={sector.fill}
            />
            <!-- Subtle 3D Metallic Facet Split -->
            <path 
              d={sector.halfPathD} 
              fill={sector.isHigh ? 'rgba(255, 215, 0, 0.08)' : 'rgba(255, 255, 255, 0.03)'}
            />
            {#if sector.isHigh}
              <!-- Center Conqueror Gold Plasma Beam (Zero-Jank Hardware Vector) -->
              <polygon 
                points={sector.highBeamPoints} 
                fill="url(#highGoldPlasmaGrad)"
              />
              <!-- Inner Conqueror Neon Gold Frame -->
              <path 
                d={sector.insetPathD} 
                fill="rgba(255, 215, 0, 0.08)" 
                stroke="#fbbf24" 
                stroke-width="1.6"
                stroke-opacity="0.9"
              />
              <!-- Outer Neon Gold Crown Arc -->
              <path 
                d={sector.outerArcD} 
                fill="none" 
                stroke="#ffd700" 
                stroke-width="4.5" 
                stroke-opacity="0.8"
                stroke-linecap="round"
              />
              <path 
                d={sector.outerArcD} 
                fill="none" 
                stroke="#fffbeb" 
                stroke-width="1.5" 
                stroke-linecap="round"
              />
            {:else}
              <!-- Subtle Category Neon Arc Accent at Rim for Normal Slots -->
              <path 
                d={sector.outerArcD} 
                fill="none" 
                stroke={sector.neonColor} 
                stroke-width="2" 
                stroke-opacity="0.65"
                stroke-linecap="round"
              />
            {/if}
          </g>
        {/each}

        <!-- 2. Concentric Tactical HUD Radar Rings -->
        <circle 
          cx="200" 
          cy="200" 
          r="134" 
          fill="none" 
          stroke="#00f0ff" 
          stroke-width="0.8" 
          stroke-opacity="0.16" 
          stroke-dasharray="3 6"
        />
        <circle 
          cx="200" 
          cy="200" 
          r="62" 
          fill="none" 
          stroke="#fbbf24" 
          stroke-width="0.9" 
          stroke-opacity="0.22" 
          stroke-dasharray="2 5"
        />

        <!-- 3. Tactical Laser Sector Dividers (Gold around High Slots, Cyan between Normal) -->
        {#each sectorsData as sector, i}
          <g>
            <!-- Gunmetal Seam Channel -->
            <line 
              x1={sector.spokeStartX} 
              y1={sector.spokeStartY} 
              x2={sector.spokeEndX} 
              y2={sector.spokeEndY} 
              stroke="#04070e" 
              stroke-width="2.8" 
            />
            <!-- Neon Laser Divider -->
            <line 
              x1={sector.spokeStartX} 
              y1={sector.spokeStartY} 
              x2={sector.spokeEndX} 
              y2={sector.spokeEndY} 
              stroke={sector.isGoldSpoke ? '#ffd700' : '#00e5ff'} 
              stroke-width={sector.isGoldSpoke ? '1.6' : '1.1'} 
              stroke-opacity={sector.isGoldSpoke ? '0.95' : '0.55'}
              filter={sector.isGoldSpoke ? 'url(#goldNeonFilter)' : 'url(#cyanNeonFilter)'}
            />
          </g>
        {/each}

        <!-- 4. Sector Content: Tactical Hardware-Accelerated Vector Emblems (iOS WebKit & Android 100% Safe) -->
        {#each sectorsData as sector, i}
          <g transform="rotate({sector.rotDeg} 200 200)">
            <!-- Translucent Tactical Neon Ring -->
            <circle 
              cx="200" 
              cy="38" 
              r="13" 
              fill="rgba(7, 11, 20, 0.55)" 
              stroke={sector.isHigh ? '#ffd700' : sector.neonColor} 
              stroke-width={sector.isHigh ? '1.8' : '1.2'}
              style="filter: drop-shadow(0 0 4px {sector.isHigh ? '#ffd700' : sector.neonColor});"
            />

            <!-- Universal Zero-Lag Vector Icons (Never breaks or turns into raw text on iOS Safari / WebKit) -->
            {#if sector.iconType === 'uc'}
              <polygon points="200,30.5 207.5,38 200,45.5 192.5,38" fill="rgba(255,215,0,0.22)" stroke="#ffd700" stroke-width="1.3" />
              <text x="200" y="38.5" fill="#ffd700" font-family="'JetBrains Mono', monospace" font-size="7.5" font-weight="900" text-anchor="middle" dominant-baseline="central" letter-spacing="-0.3">UC</text>
            {:else if sector.iconType === 'coins'}
              <circle cx="200" cy="38" r="8" fill="rgba(0,240,255,0.12)" stroke={sector.isHigh ? '#ffd700' : sector.neonColor} stroke-width="1.4" />
              <circle cx="200" cy="38" r="5.2" fill="none" stroke={sector.isHigh ? '#ffd700' : sector.neonColor} stroke-width="0.9" stroke-dasharray="2 1.2" />
              <text x="200" y="38.5" fill={sector.isHigh ? '#ffd700' : sector.neonColor} font-family="'JetBrains Mono', monospace" font-size="7.5" font-weight="900" text-anchor="middle" dominant-baseline="central">C</text>
            {:else if sector.iconType === 'card_pick'}
              <rect x="194" y="31.5" width="8.5" height="12" rx="1.5" fill="none" stroke={sector.isHigh ? '#ffd700' : sector.neonColor} stroke-width="1.1" transform="rotate(-14 198 37.5)" stroke-opacity="0.6" />
              <rect x="196.5" y="32" width="8.5" height="12" rx="1.5" fill="rgba(7, 11, 20, 0.85)" stroke={sector.isHigh ? '#ffd700' : sector.neonColor} stroke-width="1.4" transform="rotate(10 200.5 38)" />
              <line x1="198.5" y1="36" x2="203" y2="36" stroke={sector.isHigh ? '#ffd700' : sector.neonColor} stroke-width="1" transform="rotate(10 200.5 38)" />
              <line x1="198.5" y1="39" x2="203" y2="39" stroke={sector.isHigh ? '#ffd700' : sector.neonColor} stroke-width="1" transform="rotate(10 200.5 38)" />
            {:else if sector.iconType === 'energy_refill'}
              <path d="M201.2 29.5 L194.2 38.2 H199.2 L198.2 46.5 L205.8 37.5 H200.5 Z" fill="#22c55e" stroke="#22c55e" stroke-width="0.5" stroke-linejoin="round" />
            {:else if sector.iconType === 'crate'}
              <rect x="193" y="33" width="14" height="11" rx="1.2" fill="rgba(15, 23, 42, 0.85)" stroke="#38bdf8" stroke-width="1.3" />
              <line x1="193" y1="37" x2="207" y2="37" stroke="#38bdf8" stroke-width="1" />
              <line x1="200" y1="33" x2="200" y2="44" stroke="#38bdf8" stroke-width="1" />
              <path d="M192 33 C192 31.5 194 31 196 31 H204 C206 31 208 31.5 208 33 Z" fill="#ef4444" stroke="#ef4444" stroke-width="0.8" />
            {:else if sector.iconType === 'coupon'}
              <path d="M192.5 33 C192.5 32 193.5 31.5 194.5 31.5 H205.5 C206.5 31.5 207.5 32 207.5 33 V36 C206 36 205 37 205 38 C205 39 206 40 207.5 40 V43 C207.5 44 206.5 44.5 205.5 44.5 H194.5 C193.5 44.5 192.5 44 192.5 43 V40 C194 40 195 39 195 38 C195 37 194 36 192.5 36 Z" fill="rgba(7, 11, 20, 0.6)" stroke={sector.isHigh ? '#ffd700' : sector.neonColor} stroke-width="1.3" />
              <line x1="197" y1="38" x2="203" y2="38" stroke={sector.isHigh ? '#ffd700' : sector.neonColor} stroke-width="1" stroke-dasharray="1.5 1.5" />
            {:else if sector.iconType === 'spin'}
              <path d="M195 38 A 5.5 5.5 0 1 1 200 43.5" fill="none" stroke="#34d399" stroke-width="1.6" stroke-linecap="round" />
              <polygon points="193,35 196.5,39.5 192,39.5" fill="#34d399" />
            {:else}
              <polygon points="200,31.5 202.5,36 207.5,36.5 203.8,40 204.8,45 200,42.5 195.2,45 196.2,40 192.5,36.5 197.5,36" fill="none" stroke={sector.isHigh ? '#ffd700' : sector.neonColor} stroke-width="1.3" />
            {/if}

            <!-- Backgroundless Radial Prize Text -->
            <text 
              x="200" 
              y="102" 
              transform="rotate({sector.textRot} 200 102)"
              fill={sector.isHigh ? '#fde047' : '#f1f5f9'} 
              font-family="system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif" 
              font-weight="800" 
              font-size="9.2" 
              letter-spacing="0.4" 
              text-anchor="middle" 
              dominant-baseline="central"
              style="filter: drop-shadow(0 1px 3px rgba(0,0,0,0.95)) drop-shadow(0 0 5px {sector.isHigh ? 'rgba(251,191,36,0.55)' : 'rgba(0,229,255,0.25)'});"
            >
              {getSectorLabel(sector, i)}
            </text>
          </g>
        {/each}

        <!-- 5. Center Hub Protection Rings -->
        <circle 
          cx="200" 
          cy="200" 
          r="48" 
          fill="none" 
          stroke="#04070e" 
          stroke-width="4" 
        />
        <circle 
          cx="200" 
          cy="200" 
          r="48" 
          fill="none" 
          stroke="#00e5ff" 
          stroke-width="1.6" 
          stroke-opacity="0.8"
          filter="url(#cyanNeonFilter)"
        />
        <circle 
          cx="200" 
          cy="200" 
          r="46" 
          fill="none" 
          stroke="#ffd700" 
          stroke-width="1.4" 
          stroke-opacity="0.9"
        />

        <!-- 6. Armored Outer Gunmetal Bezel with Dual Neon Rim -->
        <circle 
          cx="200" 
          cy="200" 
          r="191" 
          fill="none" 
          stroke="#050911" 
          stroke-width="6.5" 
        />
        <circle 
          cx="200" 
          cy="200" 
          r="191" 
          fill="none" 
          stroke="#00e5ff" 
          stroke-width="2" 
          stroke-opacity="0.8"
          filter="url(#cyanNeonFilter)"
        />
        <circle 
          cx="200" 
          cy="200" 
          r="189" 
          fill="none" 
          stroke="#ffd700" 
          stroke-width="0.9" 
          stroke-opacity="0.5"
        />

        <!-- Tactical Rim LEDs (Alternating Conqueror Gold & Tactical Cyan) -->
        {#each ledLights as led}
          <circle 
            cx={led.cx} 
            cy={led.cy} 
            r="2.1" 
            fill={led.idx % 2 === 0 ? '#ffd700' : '#00f0ff'} 
            class={isSpinning ? 'animate-pulse' : ''}
          />
        {/each}
      </svg>

      <!-- Center Hub Button (Interactive Spin Trigger with High-Precision Touch) -->
      <div class="absolute inset-0 flex items-center justify-center pointer-events-auto z-30">
        <button 
          type="button"
          on:click={handleStartSpin}
          disabled={isSpinning}
          class="group relative w-22 h-22 xs:w-24 xs:h-24 rounded-full flex flex-col items-center justify-center transition-all disabled:opacity-85 cursor-pointer touch-manipulation select-none active:scale-95"
          style="-webkit-tap-highlight-color: transparent;"
        >
          <!-- Outer pulsing Conqueror Gold & Tactical Cyan Reactor Glow -->
          <div class="absolute inset-0 rounded-full bg-gradient-to-tr from-amber-500 via-yellow-400 to-cyan-400 opacity-85 blur-[6px] {isSpinning ? 'animate-spin' : 'group-hover:opacity-100'}"></div>
          
          <!-- Middle metallic core -->
          <div class="absolute inset-1 rounded-full bg-[#060a12] border-2 border-amber-400/85 shadow-[inset_0_0_12px_rgba(251,191,36,0.45),0_0_14px_rgba(0,240,255,0.25)]"></div>
          
          <!-- Text and Action -->
          <div class="relative z-10 flex flex-col items-center justify-center text-center">
            {#if isSpinning}
              <span class="material-symbols-outlined text-amber-300 text-2xl animate-spin drop-shadow-[0_0_8px_rgba(251,191,36,0.85)]">autorenew</span>
              <span class="font-headline text-[9px] font-black text-amber-300 uppercase tracking-widest mt-0.5 animate-pulse">AYLANMOQDA</span>
            {:else if $spinsRemaining > 0}
              <span class="font-headline text-[13px] font-black text-white tracking-widest drop-shadow-[0_0_6px_rgba(251,191,36,0.8)]">
                SPIN
              </span>
              <span class="font-mono text-[8px] font-black text-amber-400 uppercase tracking-widest mt-0.2">
                {$spinsRemaining} {$t('spin_button_active')}
              </span>
            {:else}
              <span class="material-symbols-outlined text-slate-500 text-lg">lock</span>
              <span class="font-mono text-[8px] font-black text-slate-400 uppercase tracking-widest">0 QOLDI</span>
            {/if}
          </div>
        </button>
      </div>
    </div>

    <!-- Spin status bar under wheel (strictly aligned with wheel width) -->
    <div class="w-full max-w-[290px] xs:max-w-[315px] sm:max-w-[335px] mx-auto mt-3.5 sm:mt-4 font-mono select-none px-1">
      {#if spinWarningMsg}
        <div class="w-full mb-2 py-2 px-3 rounded-xl bg-amber-500/20 border border-amber-400/80 text-amber-300 text-[11px] font-mono font-bold flex items-center justify-center gap-1.5 animate-bounce shadow-[0_0_15px_rgba(251,191,36,0.3)] text-center">
          <span class="material-symbols-outlined text-[16px]">info</span>
          <span>{spinWarningMsg}</span>
        </div>
      {/if}
      {#if $spinsRemaining > 0 && !isSpinning}
        <div class="w-full py-2 px-3 rounded-xl bg-amber-500/10 border border-amber-400/30 text-amber-400 text-[11px] font-mono font-bold flex items-center justify-center gap-1.5 animate-pulse shadow-sm text-center">
          <span class="material-symbols-outlined text-[16px]">touch_app</span>
          <span>{$t('spin_instruction')}</span>
        </div>
      {:else if isSpinning}
        <div class="w-full py-2 px-3 rounded-xl bg-amber-500/10 border border-amber-400/40 text-amber-300 text-[11px] font-mono font-bold flex items-center justify-center gap-1.5 animate-pulse shadow-sm text-center">
          <span class="material-symbols-outlined text-[16px] animate-spin">autorenew</span>
          <span>BARABAN AYLANMOQDA...</span>
        </div>
      {:else}
        <!-- Spins Ended & Refresh Countdown Card -->
        <div class="w-full p-2.5 sm:p-3 rounded-xl bg-[#070b14]/90 border border-slate-800/90 shadow-[0_4px_16px_rgba(0,0,0,0.5)] flex flex-col gap-2">
          <!-- Top Row: Icon + Status text on Left, Digital Countdown on Right -->
          <div class="flex items-center justify-between gap-2">
            <div class="flex items-center gap-1.5 min-w-0">
              <span class="material-symbols-outlined text-amber-400 text-[15px] flex-shrink-0">schedule</span>
              <span class="text-[10px] sm:text-[10.5px] font-mono text-slate-300 font-bold tracking-tight truncate">
                {$t('spins_ended_title') || "Urinishlar tugadi"}
              </span>
            </div>
            <div class="flex items-center gap-1 px-2 py-0.5 rounded bg-amber-500/15 border border-amber-500/40 text-amber-300 font-mono text-[11px] sm:text-xs font-black tracking-wider flex-shrink-0 shadow-[0_0_8px_rgba(251,191,36,0.2)]">
              <span>{countdownStr}</span>
            </div>
          </div>

          <!-- Bottom Row: CTA Button to Tasks/Missions Page -->
          <button 
            type="button"
            on:click={() => {
              playSfx('tab_switch');
              triggerHaptic('light');
              navigateTo('tasks');
            }}
            class="w-full py-1.5 px-2.5 bg-gradient-to-r from-amber-500/20 via-amber-400/25 to-cyber-cyan/20 hover:from-amber-500/30 hover:to-cyber-cyan/30 border border-amber-400/50 hover:border-amber-400 rounded-lg text-[10px] sm:text-[10.5px] font-headline font-bold text-amber-300 hover:text-white flex items-center justify-center gap-1.5 shadow-[0_0_10px_rgba(251,191,36,0.2)] active:scale-[0.98] transition-all cursor-pointer"
          >
            <span class="material-symbols-outlined text-[14px] text-emerald-400 flex-shrink-0">task_alt</span>
            <span class="truncate">{$t('get_more_spins_btn') || "Missiyalarni bajaring va +Spin oling!"}</span>
            <span class="material-symbols-outlined text-[13px] text-amber-300/80 flex-shrink-0">arrow_forward</span>
          </button>
        </div>
      {/if}
    </div>
  </div>

  <!-- Dual Tab Section: Sovg'alar Tarixi vs Mening Sovrinlarim (Inventar) -->
  <div class="bg-cyber-void/90 border border-cyber-cyan/30 chamfer-cut p-3.5 shadow-[0_0_15px_rgba(0,0,0,0.5)]">
    <!-- Header with 2 segmented tabs + Refresh -->
    <div class="flex items-center justify-between pb-2.5 mb-2.5 border-b border-slate-800 gap-2">
      <div class="flex items-center gap-1 p-0.5 bg-slate-950/80 rounded-lg border border-slate-800">
        <button
          type="button"
          on:click={() => { bottomTab = 'history'; triggerHaptic('selection'); }}
          class="flex items-center gap-1.5 px-2.5 py-1 rounded text-[11px] font-headline font-bold uppercase tracking-wider transition-all cursor-pointer {bottomTab === 'history' ? 'bg-cyber-cyan/20 border border-cyber-cyan/50 text-white shadow-[0_0_8px_rgba(0,240,255,0.2)]' : 'text-slate-400 hover:text-slate-200'}"
        >
          <span class="material-symbols-outlined text-[15px] {bottomTab === 'history' ? 'text-cyber-cyan' : 'text-slate-500'}">history</span>
          <span>{$t('spin_history_title') || "Tarix"}</span>
        </button>

        <button
          type="button"
          on:click={() => { bottomTab = 'inventory'; fetchUserSpinRewards(); triggerHaptic('selection'); }}
          class="flex items-center gap-1.5 px-2.5 py-1 rounded text-[11px] font-headline font-bold uppercase tracking-wider transition-all cursor-pointer relative {bottomTab === 'inventory' ? 'bg-amber-500/20 border border-amber-500/50 text-white shadow-[0_0_8px_rgba(251,191,36,0.2)]' : 'text-slate-400 hover:text-slate-200'}"
        >
          <span class="material-symbols-outlined text-[15px] {bottomTab === 'inventory' ? 'text-amber-400' : 'text-slate-500'}">inventory_2</span>
          <span>{$t('my_won_rewards_tab') || "Mening Sovrinlarim"}</span>
          {#if $userSpinRewards.count > 0}
            <span class="px-1.5 py-0.2 bg-amber-500 text-slate-950 font-mono text-[9px] font-black rounded-full shadow-[0_0_5px_rgba(251,191,36,0.5)]">
              {$userSpinRewards.count}
            </span>
          {/if}
        </button>
      </div>

      <button
        type="button"
        on:click={() => {
          if (bottomTab === 'inventory') fetchUserSpinRewards();
          else syncSpinStatus();
          triggerHaptic('light');
        }}
        class="text-slate-400 hover:text-cyber-cyan p-1 transition-colors flex-shrink-0"
        title="Yangilash"
      >
        <span class="material-symbols-outlined text-[16px] {$userSpinRewards.loading ? 'animate-spin text-cyber-cyan' : ''}">refresh</span>
      </button>
    </div>

    {#if bottomTab === 'history'}
      <!-- TAB 1: LOCAL SPIN HISTORY -->
      {#if $spinHistory.length === 0}
        <div class="py-6 text-center text-slate-500 font-mono text-xs flex flex-col items-center gap-1.5">
          <span class="material-symbols-outlined text-2xl text-slate-600">history</span>
          {$t('no_prizes_yet')}
        </div>
      {:else}
        <div class="space-y-2 max-h-64 overflow-y-auto pr-1">
          {#each $spinHistory as item (item.id)}
            <div class="flex items-center justify-between p-2 bg-slate-900/80 border border-slate-800/90 hover:border-cyber-cyan/40 chamfer-cut-sm transition-colors">
              <div class="flex items-center gap-2.5">
                <!-- Item Icon Badge -->
                <div 
                  class="w-8 h-8 rounded flex items-center justify-center flex-shrink-0"
                  style="background: {item.color}20; border: 1px solid {item.color}60;"
                >
                  <span class="material-symbols-outlined text-[17px]" style="color: {item.color};">
                    {item.icon}
                  </span>
                </div>

                <!-- Item Details -->
                <div class="flex flex-col min-w-0">
                  <div class="flex items-center gap-1.5">
                    <span class="font-mono text-xs font-bold text-slate-100 truncate">
                      {getPrizeName(item, $currentLang)}
                    </span>
                    <span 
                      class="px-1 py-0.2 text-[7px] font-black uppercase rounded flex-shrink-0"
                      style="background: {item.color}25; color: {item.color}; border: 1px solid {item.color}40;"
                    >
                      {$t('rarity_' + item.rarity) || item.rarityLabel}
                    </span>
                  </div>
                  <span class="font-mono text-[9px] text-slate-400 mt-0.5">
                    {formatMatchDateTime(item.timestamp, $currentLang)}
                  </span>
                </div>
              </div>

              <!-- Status -->
              <div class="flex items-center gap-1 text-[10px] font-mono text-emerald-400 bg-emerald-500/10 px-2 py-0.5 rounded border border-emerald-500/30 flex-shrink-0">
                <span class="material-symbols-outlined text-[12px]">check_circle</span>
                {getPrizeStatus(item.status, $currentLang)}
              </div>
            </div>
          {/each}
        </div>
      {/if}

    {:else}
      <!-- TAB 2: AUTHORITATIVE PERSISTENT INVENTORY (UC, Tickets, Boosters, Items) -->
      {#if !$userSpinRewards.hasPubgId && !($currentUser?.pubg_id && $currentUser.pubg_id.trim())}
        <div class="mb-3 p-2.5 bg-amber-500/10 border border-amber-500/40 rounded-lg flex items-start gap-2 text-[11px] font-mono text-amber-300">
          <span class="material-symbols-outlined text-amber-400 text-base flex-shrink-0 mt-0.5">warning</span>
          <div class="flex-1">
            <strong class="block text-amber-200 font-bold">PUBG ID kiritilmagan!</strong>
            <p class="text-[10px] text-amber-300/80 leading-tight mt-0.5">
              Yutib olingan UC sovg'alarini hisobingizga tezda yetkazishimiz uchun profilingizga PUBG ID raqamingizni kiriting.
            </p>
            <button
              type="button"
              on:click={handleGoToProfile}
              class="mt-1.5 px-2.5 py-1 bg-amber-500/25 hover:bg-amber-500/40 border border-amber-400/80 rounded text-[10px] font-bold text-amber-100 flex items-center gap-1.5 cursor-pointer transition-all active:scale-95 shadow-sm"
            >
              <span>Profilga o'tish</span>
              <span class="material-symbols-outlined text-[13px]">arrow_forward</span>
            </button>
          </div>
        </div>
      {/if}

      {#if $userSpinRewards.loading && $userSpinRewards.items.length === 0}
        <div class="py-6 text-center text-slate-400 font-mono text-xs flex flex-col items-center gap-2">
          <span class="material-symbols-outlined text-2xl animate-spin text-amber-400">sync</span>
          <span>Sovrinlar bazadan yuklanmoqda...</span>
        </div>
      {:else if $userSpinRewards.items.length === 0}
        <div class="py-6 text-center text-slate-500 font-mono text-xs flex flex-col items-center gap-1.5">
          <span class="material-symbols-outlined text-2xl text-slate-600">redeem</span>
          <span class="font-bold text-slate-300">Hozircha saqlangan moddiy sovrinlar yo'q</span>
          <span class="text-[10px] text-slate-500 max-w-xs">
            {$currentLang === 'ru' ? 'Крутите колесо фортуны: 60 UC, FX Монеты, билеты на открытие карт и сундуки аирдропа!' : 'Omad barabanini aylantiring: 60 UC, FX Tangalar, Karta chiptalari va airdrop sandiqlarini yutib oling!'}
          </span>
        </div>
      {:else}
        <div class="space-y-2 max-h-72 overflow-y-auto pr-1">
          {#each $userSpinRewards.items as item (item.id)}
            {@const meta = getInventoryStatusMeta(item, $currentLang)}
            <div class="p-2.5 bg-slate-900/80 border border-slate-800/90 hover:border-amber-400/40 chamfer-cut-sm transition-all flex flex-col gap-2">
              <div class="flex items-center justify-between gap-2">
                <div class="flex items-center gap-2.5 min-w-0">
                  <div 
                    class="w-8 h-8 rounded flex items-center justify-center flex-shrink-0"
                    style="background: {item.color_hex || '#ffd700'}20; border: 1px solid {item.color_hex || '#ffd700'}60;"
                  >
                    <span class="material-symbols-outlined text-[18px]" style="color: {item.color_hex || '#ffd700'};">
                      {item.icon_name || (item.reward_type === 'uc' ? 'monetization_on' : item.reward_type === 'ticket' ? 'confirmation_number' : item.reward_type === 'booster' ? 'bolt' : 'redeem')}
                    </span>
                  </div>
                  <div class="min-w-0">
                    <span class="font-mono text-xs font-bold text-slate-100 block truncate">
                      {item.title}
                    </span>
                    {#if item.notes}
                      <span class="font-mono text-[9.5px] text-slate-400 block truncate mt-0.5">
                        {item.notes}
                      </span>
                    {/if}
                  </div>
                </div>

                <!-- Status badge -->
                <div class="flex items-center gap-1 text-[9.5px] font-mono px-2 py-0.5 rounded border flex-shrink-0 {meta.badgeClass}">
                  <span class="material-symbols-outlined text-[12px]">{meta.icon}</span>
                  <span>{meta.label}</span>
                </div>
              </div>

              <!-- Interactive Actions for Available Items -->
              {#if item.status === 'available'}
                {#if ['crate', 'item', 'airdrop'].includes(item.reward_type)}
                  <div class="flex items-center justify-between pt-1.5 border-t border-slate-800/80 gap-2">
                    <span class="text-[9.5px] font-mono text-purple-300 flex items-center gap-1">
                      <span class="material-symbols-outlined text-[13px] text-purple-400">package_2</span>
                      Mukofot: +500 FXC & +2 Spin
                    </span>
                    <button
                      type="button"
                      disabled={itemUsingId === item.id}
                      on:click={() => handleUseItem(item)}
                      class="px-2.5 py-1 rounded bg-gradient-to-r from-purple-600 to-indigo-600 hover:from-purple-500 hover:to-indigo-500 text-white font-headline text-[10px] font-black tracking-wider uppercase border border-purple-400/50 shadow-[0_0_10px_rgba(168,85,247,0.3)] active:scale-95 transition-all flex items-center gap-1 cursor-pointer disabled:opacity-50"
                    >
                      {#if itemUsingId === item.id}
                        <span class="material-symbols-outlined text-[12px] animate-spin">sync</span>
                        <span>Ochilmoqda...</span>
                      {:else}
                        <span class="material-symbols-outlined text-[12px]">lock_open</span>
                        <span>Ochish</span>
                      {/if}
                    </button>
                  </div>
                {:else if ['ticket', 'vip'].includes(item.reward_type)}
                  <div class="flex items-center justify-between pt-1.5 border-t border-slate-800/80 gap-2">
                    <span class="text-[9.5px] font-mono text-amber-300 flex items-center gap-1">
                      <span class="material-symbols-outlined text-[13px] text-amber-400">monetization_on</span>
                      Qiymati: +800 FXC Tanga
                    </span>
                    <button
                      type="button"
                      disabled={itemUsingId === item.id}
                      on:click={() => handleUseItem(item)}
                      class="px-2.5 py-1 rounded bg-gradient-to-r from-amber-600 to-yellow-500 hover:from-amber-500 hover:to-yellow-400 text-slate-950 font-headline text-[10px] font-black tracking-wider uppercase border border-amber-300/60 shadow-[0_0_10px_rgba(251,191,36,0.3)] active:scale-95 transition-all flex items-center gap-1 cursor-pointer disabled:opacity-50"
                    >
                      {#if itemUsingId === item.id}
                        <span class="material-symbols-outlined text-[12px] animate-spin">sync</span>
                        <span>Almashmoqda...</span>
                      {:else}
                        <span class="material-symbols-outlined text-[12px]">currency_exchange</span>
                        <span>Almashtirish (+800)</span>
                      {/if}
                    </button>
                  </div>
                {:else if item.reward_type === 'booster'}
                  <div class="pt-1.5 border-t border-slate-800/80 flex items-center justify-between text-[9.5px] font-mono text-cyan-300 bg-cyan-500/5 px-2 py-1 rounded border border-cyan-500/20">
                    <div class="flex items-center gap-1.5">
                      <span class="material-symbols-outlined text-[13px] text-cyber-cyan animate-pulse">bolt</span>
                      <span>1v1 g'alabasida avtomatik {item.amount > 1 ? item.amount : 2}X ELO beradi</span>
                    </div>
                    <span class="px-1.5 py-0.5 rounded bg-cyan-500/20 text-cyber-cyan font-bold text-[8.5px] uppercase tracking-wider">Avto-Faol</span>
                  </div>
                {/if}
              {/if}

              <!-- Voucher code & delivery details footer if voucher exists -->
              {#if item.voucher_code}
                <div class="flex items-center justify-between pt-1.5 border-t border-slate-800/80 text-[10px] font-mono">
                  <div class="flex items-center gap-1 text-slate-400">
                    <span>Vaucher:</span>
                    <strong class="text-amber-300 font-mono tracking-wider">{item.voucher_code}</strong>
                  </div>
                  <button
                    type="button"
                    on:click={() => copyVoucherCode(item.voucher_code, item.id)}
                    class="flex items-center gap-1 px-1.5 py-0.5 rounded bg-slate-800 hover:bg-slate-700 text-slate-300 hover:text-white border border-slate-700 cursor-pointer active:scale-95 transition-all text-[9px]"
                  >
                    <span class="material-symbols-outlined text-[11px]">{copiedVoucherId === item.id ? 'check' : 'content_copy'}</span>
                    <span>{copiedVoucherId === item.id ? 'Nusxa olindi!' : 'Nusxalash'}</span>
                  </button>
                </div>
              {/if}

              {#if item.admin_notes}
                <div class="text-[9.5px] font-mono text-emerald-400/90 bg-emerald-500/5 px-2 py-1 rounded border border-emerald-500/20">
                  💬 Moderator: {item.admin_notes}
                </div>
              {/if}
            </div>
          {/each}
        </div>
      {/if}
    {/if}
  </div>

  <!-- Platform Rules & Protocol -->
  <div class="p-3 bg-slate-900/50 border border-slate-800/80 chamfer-cut-sm text-[10px] font-mono text-slate-400 space-y-1.5">
    <div class="font-bold text-slate-300 uppercase tracking-wider flex items-center gap-1">
      <span class="material-symbols-outlined text-[14px] text-cyber-cyan">verified</span>
      {$t('rules_spin_title')}
    </div>
    <p>{$t('rules_spin_p1')}</p>
    <p>{$t('rules_spin_p2')}</p>
    <p>{$t('rules_spin_p3')}</p>
  </div>
  {:else if activeSubView === 'tapper'}
    <CoinTapper on:goToCards={() => { activeSubView = 'cards'; activeSpinSubView.set('cards'); }} />
  {:else if activeSubView === 'cards'}
    <CardCollectionView on:goToTapper={() => { activeSubView = 'tapper'; activeSpinSubView.set('tapper'); }} />
  {/if}
</div>

<!-- OMAD BARABANI / FX COIN ARENA / FX KARTALAR INFO MODAL (Kichkina ochilib yopiluvchi ma'lumot sahifachasi) -->
{#if showInfoModal}
  <div 
    class="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm animate-fade-in"
    on:click|self={toggleInfoModal}
    on:keydown={(e) => e.key === 'Escape' && toggleInfoModal()}
    role="dialog"
    aria-modal="true"
    tabindex="-1"
  >
    <div class="relative w-full max-w-sm bg-[#090e17] border {activeSubView === 'spin' ? 'border-amber-500/60 shadow-[0_0_30px_rgba(251,191,36,0.25)]' : activeSubView === 'tapper' ? 'border-cyber-cyan/60 shadow-[0_0_30px_rgba(0,240,255,0.25)]' : 'border-purple-500/60 shadow-[0_0_30px_rgba(168,85,247,0.28)]'} p-4 chamfer-cut flex flex-col animate-scale-up text-left">
      <!-- Top Decorative Accent Line -->
      <div class="absolute top-0 inset-x-0 h-[2px] bg-gradient-to-r from-transparent {activeSubView === 'spin' ? 'via-amber-400' : activeSubView === 'tapper' ? 'via-cyber-cyan' : 'via-purple-400'} to-transparent"></div>

      <!-- Header with Icon, Title and Close Button -->
      <div class="flex items-center justify-between pb-3 border-b border-slate-800/80">
        <div class="flex items-center gap-2">
          <div class="w-7 h-7 rounded {activeSubView === 'spin' ? 'bg-amber-500/20 border-amber-500/40 text-amber-400' : activeSubView === 'tapper' ? 'bg-cyan-500/20 border-cyber-cyan/40 text-cyber-cyan' : 'bg-purple-500/20 border-purple-500/40 text-purple-300'} border flex items-center justify-center shadow-sm">
            <span class="material-symbols-outlined text-[17px]">
              {activeSubView === 'spin' ? 'casino' : activeSubView === 'tapper' ? 'paid' : 'style'}
            </span>
          </div>
          <div>
            <h3 class="font-headline text-xs font-black uppercase tracking-wider text-white">
              {activeSubView === 'spin' ? $t('rules_spin_title').replace(/:$/, '') : activeSubView === 'tapper' ? $t('rules_tapper_title') : $t('rules_cards_title')}
            </h3>
            <span class="font-mono text-[9px] {activeSubView === 'spin' ? 'text-amber-400/90' : activeSubView === 'tapper' ? 'text-cyber-cyan/90' : 'text-purple-300/90'} font-semibold tracking-wide">
              {activeSubView === 'spin' ? $t('rules_spin_sub') : activeSubView === 'tapper' ? $t('rules_tapper_sub') : $t('rules_cards_sub')}
            </span>
          </div>
        </div>
        
        <button 
          type="button"
          on:click={toggleInfoModal}
          class="w-7 h-7 rounded flex items-center justify-center text-slate-400 hover:text-white hover:bg-slate-800/80 transition-colors"
          title="{$t('close')}"
        >
          <span class="material-symbols-outlined text-[18px]">close</span>
        </button>
      </div>

      <!-- Content Points -->
      {#if activeSubView === 'spin'}
        <div class="py-3 space-y-2 font-mono text-[11px] text-slate-300">
          <div class="flex items-start gap-2.5 bg-slate-900/60 p-2 border border-slate-800/80 chamfer-cut-sm">
            <span class="material-symbols-outlined text-amber-400 text-[18px] flex-shrink-0 mt-0.5">refresh</span>
            <div>
              <span class="text-slate-300 text-[11px] leading-relaxed">{$t('rules_spin_p1')}</span>
            </div>
          </div>
          <div class="flex items-start gap-2.5 bg-slate-900/60 p-2 border border-slate-800/80 chamfer-cut-sm">
            <span class="material-symbols-outlined text-cyber-emerald text-[18px] flex-shrink-0 mt-0.5">military_tech</span>
            <div>
              <span class="text-slate-300 text-[11px] leading-relaxed">{$t('rules_spin_p2')}</span>
            </div>
          </div>
          <div class="flex items-start gap-2.5 bg-slate-900/60 p-2 border border-slate-800/80 chamfer-cut-sm">
            <span class="material-symbols-outlined text-cyber-gold text-[18px] flex-shrink-0 mt-0.5">redeem</span>
            <div>
              <span class="text-slate-300 text-[11px] leading-relaxed">{$t('rules_spin_p3')}</span>
            </div>
          </div>
        </div>
      {:else if activeSubView === 'tapper'}
        <div class="py-3 space-y-2 font-mono text-[11px] text-slate-300">
          <div class="flex items-start gap-2.5 bg-slate-900/60 p-2 border border-slate-800/80 chamfer-cut-sm">
            <span class="material-symbols-outlined text-cyber-cyan text-[18px] flex-shrink-0 mt-0.5">touch_app</span>
            <div>
              <strong class="text-white block font-bold text-[11px]">{$t('rule_tap_single_title')}</strong>
              <span class="text-slate-400 text-[10px] leading-tight">{$t('rule_tap_single_desc')}</span>
            </div>
          </div>
          <div class="flex items-start gap-2.5 bg-slate-900/60 p-2 border border-slate-800/80 chamfer-cut-sm">
            <span class="material-symbols-outlined text-cyber-emerald text-[18px] flex-shrink-0 mt-0.5">bolt</span>
            <div>
              <strong class="text-white block font-bold text-[11px]">{$t('rule_energy_title')}</strong>
              <span class="text-slate-400 text-[10px] leading-tight">{$t('rule_energy_desc')}</span>
            </div>
          </div>
          <div class="flex items-start gap-2.5 bg-slate-900/60 p-2 border border-slate-800/80 chamfer-cut-sm">
            <span class="material-symbols-outlined text-amber-400 text-[18px] flex-shrink-0 mt-0.5">lock_clock</span>
            <div>
              <strong class="text-white block font-bold text-[11px]">{$t('rule_cap_title')}</strong>
              <span class="text-slate-400 text-[10px] leading-tight">{$t('rule_cap_desc')}</span>
            </div>
          </div>
          <div class="flex items-start gap-2.5 bg-slate-900/60 p-2 border border-slate-800/80 chamfer-cut-sm">
            <span class="material-symbols-outlined text-purple-400 text-[18px] flex-shrink-0 mt-0.5">autorenew</span>
            <div>
              <strong class="text-white block font-bold text-[11px]">{$t('rule_refill_title')}</strong>
              <span class="text-slate-400 text-[10px] leading-tight">{$t('rule_refill_desc')}</span>
            </div>
          </div>
        </div>
      {:else}
        <div class="py-3 space-y-2 font-mono text-[11px] text-slate-300">
          <div class="flex items-start gap-2.5 bg-slate-900/60 p-2 border border-slate-800/80 chamfer-cut-sm">
            <span class="material-symbols-outlined text-emerald-400 text-[18px] flex-shrink-0 mt-0.5">style</span>
            <div>
              <strong class="text-white block font-bold text-[11px]">{$t('rule_cards_tier_title')}</strong>
              <span class="text-slate-400 text-[10px] leading-tight">{$t('rule_cards_tier_desc')}</span>
            </div>
          </div>
          <div class="flex items-start gap-2.5 bg-slate-900/60 p-2 border border-slate-800/80 chamfer-cut-sm">
            <span class="material-symbols-outlined text-purple-400 text-[18px] flex-shrink-0 mt-0.5">shuffle</span>
            <div>
              <strong class="text-white block font-bold text-[11px]">{$t('rule_cards_shuffle_title')}</strong>
              <span class="text-slate-400 text-[10px] leading-tight">{$t('rule_cards_shuffle_desc')}</span>
            </div>
          </div>
          <div class="flex items-start gap-2.5 bg-slate-900/60 p-2 border border-slate-800/80 chamfer-cut-sm">
            <span class="material-symbols-outlined text-amber-400 text-[18px] flex-shrink-0 mt-0.5">paid</span>
            <div>
              <strong class="text-white block font-bold text-[11px]">{$t('rule_cards_unlock_title')}</strong>
              <span class="text-slate-400 text-[10px] leading-tight">{$t('rule_cards_unlock_desc')}</span>
            </div>
          </div>
          <div class="flex items-start gap-2.5 bg-slate-900/60 p-2 border border-slate-800/80 chamfer-cut-sm">
            <span class="material-symbols-outlined text-rose-400 text-[18px] flex-shrink-0 mt-0.5">workspace_premium</span>
            <div>
              <strong class="text-white block font-bold text-[11px]">{$t('rule_cards_levels_title')}</strong>
              <span class="text-slate-400 text-[10px] leading-tight">{$t('rule_cards_levels_desc')}</span>
            </div>
          </div>
        </div>
      {/if}

      <!-- Bottom Action Button -->
      <button 
        type="button"
        on:click={toggleInfoModal}
        class="w-full py-2 bg-gradient-to-r {activeSubView === 'spin' ? 'from-amber-500/20 to-yellow-500/20 border-amber-500/50 text-amber-300' : activeSubView === 'tapper' ? 'from-cyan-500/20 to-cyber-cyan/20 border-cyber-cyan/50 text-cyber-cyan' : 'from-purple-500/20 to-rose-500/20 border-purple-500/50 text-purple-300'} border font-headline font-black text-xs uppercase tracking-widest chamfer-cut-sm transition-all active:scale-[0.99] flex items-center justify-center gap-1.5 shadow-sm"
      >
        <span class="material-symbols-outlined text-[16px]">check</span>
        <span>{$t('understood')}</span>
      </button>
    </div>
  </div>
{/if}

<!-- WON REWARD CELEBRATION MODAL (Loot Box Open) -->
{#if showWonModal && wonReward}
  <div class="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/85 backdrop-blur-md animate-fade-in">
    <!-- Confetti / Ambient Beams -->
    <div class="absolute inset-0 bg-radial from-amber-500/15 via-transparent to-transparent pointer-events-none"></div>

    <div class="relative w-full max-w-sm bg-[#060a12] border-2 border-amber-400 p-6 chamfer-cut shadow-[0_0_50px_rgba(251,191,36,0.4)] flex flex-col items-center text-center animate-scale-up">
      <!-- Glow Aura -->
      <div 
        class="absolute -top-12 w-28 h-28 rounded-full blur-2xl opacity-60 pointer-events-none"
        style="background: {wonReward.color};"
      ></div>

      <!-- Top Rarity Pill -->
      <div 
        class="px-3 py-1 rounded text-[9px] font-black uppercase tracking-widest mb-3"
        style="background: {wonReward.color}25; color: {wonReward.color}; border: 1px solid {wonReward.color};"
      >
        {$t('rarity_' + wonReward.rarity) || wonReward.rarityLabel} {($t('rewards_tab') || 'SOVRIN').toUpperCase()}
      </div>

      <!-- Big Icon Box -->
      <div 
        class="w-20 h-20 rounded-2xl flex items-center justify-center mb-4 shadow-lg relative"
        style="background: {wonReward.color}15; border: 2px solid {wonReward.color}; box-shadow: 0 0 25px {wonReward.color}50;"
      >
        <span 
          class="material-symbols-outlined text-5xl animate-bounce"
          style="color: {wonReward.color}; filter: drop-shadow(0 0 10px {wonReward.color});"
        >
          {wonReward.icon}
        </span>
      </div>

      <!-- Win Announcement -->
      <span class="font-headline text-[11px] font-black text-amber-400 tracking-widest uppercase">
        {$t('congrats_title')}
      </span>
      <h3 class="font-headline text-lg font-black text-white mt-1 uppercase tracking-wider">
        {getPrizeName(wonReward, $currentLang)}
      </h3>

      <!-- Description -->
      <p class="font-mono text-xs text-slate-300 mt-2.5 px-2 leading-relaxed">
        {getPrizeDescription(wonReward, $currentLang)}
      </p>

      <!-- Reward specifics badge -->
      {#if wonReward.type === 'elo' || wonReward.reward_type === 'ball'}
        <div class="mt-3 px-3 py-1 bg-cyber-cyan/10 border border-cyber-cyan/40 rounded font-mono text-xs text-cyber-cyan font-bold">
          ⚡ +{Math.round(wonReward.value || wonReward.amount || 1)} {$t('ball_unit')}
        </div>
      {:else if wonReward.type === 'coins' || wonReward.reward_type === 'coins'}
        <div class="mt-3 px-3 py-1 bg-cyber-cyan/10 border border-cyber-cyan/40 rounded font-mono text-xs text-cyber-cyan font-bold">
          🪙 +{wonReward.value || wonReward.amount} FXC
        </div>
      {:else if wonReward.type === 'spin' || wonReward.reward_type === 'spin'}
        <div class="mt-3 px-3 py-1.5 bg-emerald-500/15 border border-emerald-500/40 rounded-lg font-mono text-xs text-emerald-400 font-bold flex flex-col items-center gap-0.5">
          <span>🎰 +{wonReward.value || wonReward.amount || 1} ta Bonus Urinish Qo'shildi!</span>
          <span class="text-[10px] text-emerald-300/80 font-normal">Hisobingizga qo'shimcha bonus aylantirish berildi</span>
        </div>
      {:else if wonReward.type === 'uc' || wonReward.reward_type === 'uc'}
        <div class="mt-3 w-full p-2.5 bg-amber-500/15 border border-amber-400/50 rounded-lg font-mono text-xs text-amber-300 font-bold flex flex-col gap-1 items-center">
          <span class="text-sm">💎 {wonReward.value || wonReward.amount} UC VAUCHYERI</span>
          {#if wonReward.inventoryItem?.voucher_code}
            <div class="flex items-center gap-1.5 bg-slate-900/90 px-2 py-1 rounded border border-slate-700 text-[11px] text-slate-200">
              <span>Kod: {wonReward.inventoryItem.voucher_code}</span>
            </div>
          {/if}
          <span class="text-[10px] text-amber-300/80 font-normal mt-0.5">
            Admin Midasbuy orqali PUBG ID raqamingizga yuboradi. Sovrin saqlandi!
          </span>
        </div>
      {:else if wonReward.type === 'card_pick' || wonReward.reward_type === 'card_pick'}
        <div class="mt-3 px-3 py-1.5 bg-purple-500/15 border border-purple-500/40 rounded-lg font-mono text-xs text-purple-300 font-bold">
          🃏 +{wonReward.value || wonReward.amount || 1} Karta Ochish Imkoniyati Qo'shildi!
        </div>
      {:else if wonReward.type === 'energy_refill' || wonReward.reward_type === 'energy_refill'}
        <div class="mt-3 px-3 py-1.5 bg-emerald-500/15 border border-emerald-500/40 rounded-lg font-mono text-xs text-emerald-400 font-bold">
          ⚡ Quvvat 100% (3,000 energiya) to'ldirildi!
        </div>
      {:else if wonReward.type === 'coupon' || wonReward.type === 'ticket'}
        <div class="mt-3 px-3 py-1.5 bg-amber-500/15 border border-amber-400/40 rounded-lg font-mono text-xs text-amber-300 font-bold">
          🎟️ Kupon hisobingizga saqlandi!
        </div>
      {:else if ['ticket', 'vip', 'booster', 'item', 'crate'].includes(wonReward.type || wonReward.reward_type)}
        <div class="mt-3 px-3 py-1.5 bg-purple-500/15 border border-purple-500/40 rounded-lg font-mono text-xs text-purple-300 font-bold">
          🎁 Zahiraga saqlandi (Mening Sovrinlarim)
        </div>
      {/if}

      <!-- Claim Button -->
      <button 
        type="button"
        on:click={handleCloseModal}
        class="mt-5 w-full py-3 bg-gradient-to-r from-amber-500 to-yellow-400 hover:from-amber-400 hover:to-yellow-300 text-slate-950 font-headline font-black text-xs uppercase tracking-widest chamfer-cut shadow-[0_0_20px_rgba(251,191,36,0.6)] transition-all cursor-pointer"
      >
        {$t('claim_prize_btn')}
      </button>
    </div>
  </div>
{/if}

<style>
  @keyframes fadeIn {
    from { opacity: 0; }
    to { opacity: 1; }
  }
  @keyframes scaleUp {
    from { transform: scale(0.85); opacity: 0; }
    to { transform: scale(1); opacity: 1; }
  }
  .animate-fade-in {
    animation: fadeIn 0.25s ease-out forwards;
  }
  .animate-scale-up {
    animation: scaleUp 0.3s cubic-bezier(0.16, 1, 0.3, 1) forwards;
  }
</style>
