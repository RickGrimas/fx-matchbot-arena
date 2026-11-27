import { triggerHaptic } from './hapticStore';
import { writable, derived, get } from 'svelte/store';
import { getCardState, syncCardState, fetchCardsCatalogConfig, fetchServerDrawRandomCard, pickMysteryCard, buyCardPicks, resetCardState, fetchGoldCardReward } from '../api/cards';
import { getTelegramUser } from '../api/client';
import { addNotification } from './notificationStore';

const STORAGE_CARDS_KEY = 'fx_tdm_cards_state_v2';
const STORAGE_ADMIN_BASE_COINS_KEY = 'fx_admin_base_level_coins';
const STORAGE_ADMIN_FORMULA_MODE_KEY = 'fx_admin_formula_mode';
const STORAGE_ADMIN_CUSTOM_COIN_LIMITS_KEY = 'fx_admin_custom_coin_limits';
const STORAGE_ADMIN_CUSTOM_CARDS_KEY = 'fx_admin_custom_cards';
export const STORAGE_RIGGED_ODDS_KEY = 'fx_cards_rigged_odds';

export const TOTAL_CARDS = 25;
export const BASE_LEVEL_COINS = 2000;

export const RIGGED_ODDS_WEIGHTS = {
  high: 100,
  medium: 20,
  low: 2,
  zero: 0
};

export function getDefaultRiggedOdds() {
  const odds = {};
  for (let i = 1; i <= 25; i++) {
    if (i <= 16) odds[i] = 'medium';
    else if (i <= 22) odds[i] = 'low';
    else odds[i] = 'low';
  }
  return odds;
}

function loadStoredJson(key, fallback) {
  if (typeof window === 'undefined') return fallback;
  try {
    const raw = localStorage.getItem(key);
    return raw !== null ? JSON.parse(raw) : fallback;
  } catch (e) {
    return fallback;
  }
}

// Admin-configurable Stores
export const adminBaseLevelCoins = writable(
  Number(loadStoredJson(STORAGE_ADMIN_BASE_COINS_KEY, BASE_LEVEL_COINS)) || BASE_LEVEL_COINS
);
export const adminFormulaMode = writable(
  loadStoredJson(STORAGE_ADMIN_FORMULA_MODE_KEY, 'exponential')
);
export const adminCustomCoinLimits = writable(
  loadStoredJson(STORAGE_ADMIN_CUSTOM_COIN_LIMITS_KEY, {})
);
export const customCards = writable(
  loadStoredJson(STORAGE_ADMIN_CUSTOM_CARDS_KEY, [])
);

// Gold Card Tournament Prize Config Store
export const goldRewardConfig = writable(
  loadStoredJson('fx_gold_reward_config', {
    card_id: 20,
    reward_coins: 50000,
    reward_uc: 0,
    vip_granted: true,
    title: 'OLTIN GOLD KARTA JACKPOT!',
    description: "Tabriklaymiz! Siz asosiy Gold Kartani ochdingiz va 50,000 FXC + VIP maqomini qo'lga kiritdingiz!",
    extra_note: '50 000 FX Coins + VIP Maqomi',
    card_name: 'Shadow AHR1',
    card_image: '/images/cards/card_20.png'
  })
);

export async function loadGoldRewardConfig() {
  try {
    const data = await fetchGoldCardReward();
    if (data && typeof data === 'object') {
      goldRewardConfig.set(data);
      try { localStorage.setItem('fx_gold_reward_config', JSON.stringify(data)); } catch (e) {}
      return data;
    }
  } catch (err) {
    console.warn('loadGoldRewardConfig failed:', err);
  }
  return null;
}

// Auto-persist admin settings to localStorage
if (typeof window !== 'undefined') {
  adminBaseLevelCoins.subscribe(val => {
    try { localStorage.setItem(STORAGE_ADMIN_BASE_COINS_KEY, JSON.stringify(val)); } catch (e) {}
  });
  adminFormulaMode.subscribe(val => {
    try { localStorage.setItem(STORAGE_ADMIN_FORMULA_MODE_KEY, JSON.stringify(val)); } catch (e) {}
  });
  adminCustomCoinLimits.subscribe(val => {
    try { localStorage.setItem(STORAGE_ADMIN_CUSTOM_COIN_LIMITS_KEY, JSON.stringify(val)); } catch (e) {}
  });
  customCards.subscribe(val => {
    try { localStorage.setItem(STORAGE_ADMIN_CUSTOM_CARDS_KEY, JSON.stringify(val)); } catch (e) {}
  });
}


/**
 * Rarity visual configuration:
 * - Standard (16 cards, IDs 1..16): Light Green (och yashil)
 * - Mythic (5 cards, IDs 17..19, 21..22): Blazing Neon Purple/Violet (siyohrang)
 * - Gold (1 card, ID 20): Blazing Solar Gold (quyosh oltini)
 * - Epic (3 cards, IDs 23..25): Blazing Deep Pomegranate Crimson Red (to'q anorrang qizil)
 */
export const RARITY_CONFIG = {
  standard: {
    key: 'standard',
    count: 16,
    weight: 70,
    accentHex: '#4ADE80',
    secondaryHex: '#22C55E',
    glowRgba: 'rgba(74, 222, 128, 0.55)',
    borderLinear: 'linear-gradient(135deg, #4ADE80 0%, #22C55E 50%, #86EFAC 100%)',
    bgRadial: 'radial-gradient(circle at 50% 25%, rgba(74, 222, 128, 0.28), rgba(6, 24, 14, 0.95) 75%)',
    label: { uz: 'STANDART', ru: 'СТАНДАРТ', en: 'STANDARD' }
  },
  mythic: {
    key: 'mythic',
    count: 5,
    weight: 22,
    accentHex: '#A855F7',
    secondaryHex: '#D946EF',
    glowRgba: 'rgba(168, 85, 247, 0.78)',
    borderLinear: 'linear-gradient(135deg, #C084FC 0%, #A855F7 45%, #D946EF 100%)',
    bgRadial: 'radial-gradient(circle at 50% 25%, rgba(168, 85, 247, 0.38), rgba(18, 7, 31, 0.96) 75%)',
    label: { uz: 'MIFIK', ru: 'МИФИК', en: 'MYTHIC' }
  },
  gold: {
    key: 'gold',
    count: 1,
    weight: 15,
    accentHex: '#FACC15',
    secondaryHex: '#EAB308',
    glowRgba: 'rgba(250, 204, 21, 0.85)',
    borderLinear: 'linear-gradient(135deg, #FEF08A 0%, #FACC15 50%, #CA8A04 100%)',
    bgRadial: 'radial-gradient(circle at 50% 25%, rgba(250, 204, 21, 0.40), rgba(28, 20, 4, 0.97) 75%)',
    label: { uz: 'GOLD', ru: 'ЗОЛОТО', en: 'GOLD' }
  },
  epic: {
    key: 'epic',
    count: 3,
    weight: 8,
    accentHex: '#FF1E56',
    secondaryHex: '#BE123C',
    glowRgba: 'rgba(255, 30, 86, 0.85)',
    borderLinear: 'linear-gradient(135deg, #FF1E56 0%, #BE123C 50%, #FB7185 100%)',
    bgRadial: 'radial-gradient(circle at 50% 25%, rgba(190, 18, 60, 0.45), rgba(28, 4, 12, 0.97) 75%)',
    label: { uz: 'EPIK', ru: 'ЭПИК', en: 'EPIC' }
  }
};

/**
 * 25 PUBG Mobile Tactical Cards Catalog
 * - IDs 1..16: Standard (Light Green #4ADE80 / #22C55E)
 * - IDs 17..19, 21..22: Mythic (Neon Purple #A855F7 / #D946EF)
 * - ID 20: Gold (Solar Gold #FACC15 / #EAB308)
 * - IDs 23..25: Epic (Deep Pomegranate Crimson #BE123C / #FF1E56)
 */
export const CARDS_CATALOG = [
  // ==================== 16 STANDARD CARDS (IDs 1..16) ====================
  {
    id: 1,
    code: 'FX-01',
    rarity: 'standard',
    rating: 95,
    stage: 'I',
    name: {
      uz: "Qarg'a Valkiriya",
      ru: 'Валькирия Ворона',
      en: 'Raven Valkyrie'
    },
    subtitle: {
      uz: 'Qora Patli Taktik Mergan',
      ru: 'Тактический Стрелок Черного Пера',
      en: 'Tactical Operative // Raven Claw'
    },
    weaponTag: 'TACTICAL OPERATIVE // RAVEN CLAW',
    emblemIcon: 'flutter_dash',
    ornament: 'raven_feathers',
    accentHex: '#4ADE80',
    secondaryHex: '#22C55E',
    secondaryAccentHex: '#FF1E56',
    image: '/images/cards/card_01.png',
    hasCustomImage: true,
    stats: { atk: 95, def: 88, spd: 94 }
  },
  {
    id: 2,
    code: 'FX-02',
    rarity: 'standard',
    rating: 96,
    stage: 'I',
    name: {
      uz: 'Oltin Shoxli Avangard',
      ru: 'Шипастый Авангард',
      en: 'Spiked Vanguard'
    },
    subtitle: {
      uz: "Tikanli Dubulg'a Shturmchisi",
      ru: 'Тяжелый Штурмовик Золотого Рога',
      en: 'Heavy Assault // Golden Horn'
    },
    weaponTag: 'HEAVY ASSAULT // GOLDEN HORN',
    emblemIcon: 'military_tech',
    ornament: 'spiked_helmet',
    accentHex: '#4ADE80',
    secondaryHex: '#22C55E',
    secondaryAccentHex: '#FACC15',
    image: '/images/cards/card_02.png',
    hasCustomImage: true,
    stats: { atk: 96, def: 94, spd: 90 }
  },
  {
    id: 3,
    code: 'FX-03',
    rarity: 'standard',
    rating: 97,
    stage: 'I',
    name: {
      uz: 'Qizil Sukut Shinobi',
      ru: 'Алый Шиноби Безмолвия',
      en: 'Crimson Shinobi'
    },
    subtitle: {
      uz: "Oltin Qo'lqop Maxfiy Qotili",
      ru: 'Скрытный Ассасин Тихого Убийства',
      en: 'Stealth Assassin // Silent Kill'
    },
    weaponTag: 'STEALTH ASSASSIN // SILENT KILL',
    emblemIcon: 'visibility_off',
    ornament: 'crimson_shinobi',
    accentHex: '#4ADE80',
    secondaryHex: '#22C55E',
    secondaryAccentHex: '#F59E0B',
    image: '/images/cards/card_03.png',
    hasCustomImage: true,
    stats: { atk: 97, def: 91, spd: 98 }
  },
  {
    id: 4,
    code: 'FX-04',
    rarity: 'standard',
    rating: 98,
    stage: 'I',
    name: {
      uz: 'Platina Kiber-Fantom',
      ru: 'Платиновый Кибер-Фантом',
      en: 'Platinum Phantom'
    },
    subtitle: {
      uz: 'Muzlik Nigohli Neyro-Snayper',
      ru: 'Нейро-Снайпер Крио-Матрицы',
      en: 'Neural Sniper // Cryo Matrix'
    },
    weaponTag: 'NEURAL SNIPER // CRYO MATRIX',
    emblemIcon: 'center_focus_strong',
    ornament: 'platinum_phantom',
    accentHex: '#4ADE80',
    secondaryHex: '#22C55E',
    secondaryAccentHex: '#38BDF8',
    image: '/images/cards/card_04.png',
    hasCustomImage: true,
    stats: { atk: 98, def: 92, spd: 96 }
  },
  {
    id: 5,
    code: 'FX-05',
    rarity: 'standard',
    rating: 99,
    stage: 'I',
    name: {
      uz: 'Kumush Soya Qirolichasi',
      ru: 'Теневая Гадюка Королева',
      en: 'Shadow Viper'
    },
    subtitle: {
      uz: 'Elita Kiber-Tig\' // Soya Qirolichasi',
      ru: 'Элитный Кибер-Клинок Королевы Теней',
      en: 'Elite Cyber-Blade // Shadow Queen'
    },
    weaponTag: 'ELITE CYBER-BLADE // SHADOW QUEEN',
    emblemIcon: 'bolt',
    ornament: 'silver_assassin',
    accentHex: '#4ADE80',
    secondaryHex: '#22C55E',
    secondaryAccentHex: '#E2E8F0',
    image: '/images/cards/card_05.png',
    hasCustomImage: true,
    stats: { atk: 99, def: 95, spd: 99 }
  },
  {
    id: 6,
    code: 'FX-06',
    rarity: 'standard',
    rating: 95,
    stage: 'I',
    name: {
      uz: 'Sindikat Baroni',
      ru: 'Барон Синдиката',
      en: 'Syndicate Baron'
    },
    subtitle: {
      uz: 'Kiber-Mafiya Taktik Lideri',
      ru: 'Тактический Лидер Кибер-Мафии',
      en: 'Cyber Syndicate Mastermind'
    },
    weaponTag: 'TOMMY GUN // CRIMSON MOB',
    emblemIcon: 'shield',
    ornament: 'syndicate_crest',
    accentHex: '#4ADE80',
    secondaryHex: '#22C55E',
    secondaryAccentHex: '#F59E0B',
    image: '/images/cards/card_06.png',
    hasCustomImage: true,
    stats: { atk: 95, def: 90, spd: 89 }
  },
  {
    id: 7,
    code: 'FX-07',
    rarity: 'standard',
    rating: 96,
    stage: 'I',
    name: {
      uz: 'Sariq Kamuflyaj Mergani',
      ru: 'Снайпер Желтого Камуфляжа',
      en: 'Yellow Camo Stalker'
    },
    subtitle: {
      uz: "Tikanli Dubulg'a Sukut Qo'riqchisi",
      ru: 'Безмолвный Страж Шипастого Шлема',
      en: 'Silent Spiked Helm Sentinel'
    },
    weaponTag: 'GROZA // GOLDEN SPIKE',
    emblemIcon: 'military_tech',
    ornament: 'golden_horns_camo',
    accentHex: '#4ADE80',
    secondaryHex: '#22C55E',
    secondaryAccentHex: '#FACC15',
    image: '/images/cards/card_07.png',
    hasCustomImage: true,
    stats: { atk: 96, def: 93, spd: 91 }
  },
  {
    id: 8,
    code: 'FX-08',
    rarity: 'standard',
    rating: 97,
    stage: 'I',
    name: {
      uz: 'Mumiya Kiber-Chopqon',
      ru: 'Мумия Кибер-Гонщик',
      en: 'Mummy Apex Racer'
    },
    subtitle: {
      uz: 'Oq Superkar Taktik Haydovchisi',
      ru: 'Пилот Белого Суперкара',
      en: 'White Supercar Drift Tactician'
    },
    weaponTag: 'M416 & BMW // APEX DRIFT',
    emblemIcon: 'directions_car',
    ornament: 'supercar_drift',
    accentHex: '#4ADE80',
    secondaryHex: '#22C55E',
    secondaryAccentHex: '#38BDF8',
    image: '/images/cards/card_08.png',
    hasCustomImage: true,
    stats: { atk: 97, def: 91, spd: 98 }
  },
  {
    id: 9,
    code: 'FX-09',
    rarity: 'standard',
    rating: 98,
    stage: 'I',
    name: {
      uz: "Qorli Bo'ron Dueti",
      ru: 'Дуэт Снежной Бури',
      en: 'Blizzard Duo Operatives'
    },
    subtitle: {
      uz: 'Shimoliy Muzlik Taktik Juftligi',
      ru: 'Тактическая Пара Северного Ледника',
      en: 'Arctic Frost Tactical Duo'
    },
    weaponTag: 'AWM & MK14 // FROST BITE',
    emblemIcon: 'ac_unit',
    ornament: 'blizzard_snow',
    accentHex: '#4ADE80',
    secondaryHex: '#22C55E',
    secondaryAccentHex: '#E2E8F0',
    image: '/images/cards/card_09.png',
    hasCustomImage: true,
    stats: { atk: 98, def: 95, spd: 94 }
  },
  {
    id: 10,
    code: 'FX-10',
    rarity: 'standard',
    rating: 99,
    stage: 'I',
    name: {
      uz: 'Quyosh Lochini',
      ru: 'Солнечный Сокол',
      en: 'Solar Falcon Striker'
    },
    subtitle: {
      uz: 'Olovli Qanot Shturmchisi',
      ru: 'Штурмовик Огненного Крыла',
      en: 'Flaming Talon Assault Wing'
    },
    weaponTag: 'SCAR-L // EAGLE TALON',
    emblemIcon: 'local_fire_department',
    ornament: 'solar_falcon',
    accentHex: '#4ADE80',
    secondaryHex: '#22C55E',
    secondaryAccentHex: '#EF4444',
    image: '/images/cards/card_10.png',
    hasCustomImage: true,
    stats: { atk: 99, def: 94, spd: 98 }
  },
  {
    id: 11,
    code: 'FX-11',
    rarity: 'standard',
    rating: 95,
    stage: 'I',
    name: {
      uz: 'Qora Kostyumli Soya',
      ru: 'Теневой Твинтейл Нуар',
      en: 'Noir Twintail Muse'
    },
    subtitle: {
      uz: 'Taktik Noir Shturmchisi',
      ru: 'Тактический Агент Нуар',
      en: 'Tactical Noir Operative'
    },
    weaponTag: 'VECTOR // NOIR STRIKE',
    emblemIcon: 'flare',
    ornament: 'noir_twintail',
    accentHex: '#4ADE80',
    secondaryHex: '#22C55E',
    secondaryAccentHex: '#E2E8F0',
    image: '/images/cards/card_11.png',
    hasCustomImage: true,
    stats: { atk: 95, def: 89, spd: 94 }
  },
  {
    id: 12,
    code: 'FX-12',
    rarity: 'standard',
    rating: 96,
    stage: 'I',
    name: {
      uz: 'Muzlik Godzilla Mergani',
      ru: 'Ледяной Годзилла Стрелок',
      en: 'Glacier Godzilla Striker'
    },
    subtitle: {
      uz: 'Muzlagan M416 Elita Jangchisi',
      ru: 'Элитный Боец Ледяного M416',
      en: 'Glacier M416 Elite Hunter'
    },
    weaponTag: 'M416 GLACIER // FROST KING',
    emblemIcon: 'ac_unit',
    ornament: 'glacier_ice',
    accentHex: '#4ADE80',
    secondaryHex: '#22C55E',
    secondaryAccentHex: '#38BDF8',
    image: '/images/cards/card_12.png',
    hasCustomImage: true,
    stats: { atk: 96, def: 94, spd: 93 }
  },
  {
    id: 13,
    code: 'FX-13',
    rarity: 'standard',
    rating: 97,
    stage: 'I',
    name: {
      uz: 'Kiber Akula Kamuflyaj',
      ru: 'Кибер-Акула Камуфляж',
      en: 'Cyber Shark Camo'
    },
    subtitle: {
      uz: 'BAPE Taktik Ko\'cha Qotili',
      ru: 'Тактический Уличный Охотник BAPE',
      en: 'Streetwear Tactical Apex'
    },
    weaponTag: 'BAPE TACTICAL // SHARK BITE',
    emblemIcon: 'sports_kabaddi',
    ornament: 'shark_camo',
    accentHex: '#4ADE80',
    secondaryHex: '#22C55E',
    secondaryAccentHex: '#3B82F6',
    image: '/images/cards/card_13.png',
    hasCustomImage: true,
    stats: { atk: 97, def: 91, spd: 95 }
  },
  {
    id: 14,
    code: 'FX-14',
    rarity: 'standard',
    rating: 98,
    stage: 'I',
    name: {
      uz: 'Yomg\'irli Kumush Qiz',
      ru: 'Серебряный Дождь',
      en: 'Silver Rain Operative'
    },
    subtitle: {
      uz: 'Shaffof Soyabonli Neyro-Mergan',
      ru: 'Нейро-Снайпер под Прозрачным Зонтом',
      en: 'Clear Umbrella Cyber Marksman'
    },
    weaponTag: 'AWM // STORM DROP',
    emblemIcon: 'water_drop',
    ornament: 'rain_umbrella',
    accentHex: '#4ADE80',
    secondaryHex: '#22C55E',
    secondaryAccentHex: '#93C5FD',
    image: '/images/cards/card_14.png',
    hasCustomImage: true,
    stats: { atk: 98, def: 93, spd: 96 }
  },
  {
    id: 15,
    code: 'FX-15',
    rarity: 'standard',
    rating: 99,
    stage: 'I',
    name: {
      uz: 'Qizil Shoxli Iblis',
      ru: 'Алый Рогатый Демон',
      en: 'Crimson Horn Demon'
    },
    subtitle: {
      uz: 'Ajdaho M416 Elita Mergani',
      ru: 'Элитный Стрелок Драконьего M416',
      en: 'Dragon M416 Hellfire Hunter'
    },
    weaponTag: 'M416 DRAGON // HELLFIRE',
    emblemIcon: 'local_fire_department',
    ornament: 'crimson_dragon',
    accentHex: '#4ADE80',
    secondaryHex: '#22C55E',
    secondaryAccentHex: '#EF4444',
    image: '/images/cards/card_15.png',
    hasCustomImage: true,
    stats: { atk: 99, def: 95, spd: 97 }
  },
  {
    id: 16,
    code: 'FX-16',
    rarity: 'standard',
    rating: 99,
    stage: 'I',
    name: {
      uz: 'Smokingli Iblis',
      ru: 'Демон в Смокинге',
      en: 'Tuxedo Devil'
    },
    subtitle: {
      uz: 'Kiber Yakudza Elita Qotili',
      ru: 'Элитный Киллер Кибер-Якудза',
      en: 'Cyber Yakuza Hitman // Sunrise Strike'
    },
    weaponTag: 'M24 & DESERT EAGLE // SUNRISE',
    emblemIcon: 'verified_user',
    ornament: 'tuxedo_devil',
    accentHex: '#4ADE80',
    secondaryHex: '#22C55E',
    secondaryAccentHex: '#EF4444',
    image: '/images/cards/card_16.png',
    hasCustomImage: true,
    stats: { atk: 99, def: 92, spd: 96 }
  },

  // ==================== 6 MYTHIC CARDS (IDs 17..22) ====================
  {
    id: 17,
    code: 'FX-17',
    rarity: 'mythic',
    rating: 100,
    stage: 'II',
    name: {
      uz: 'Spetsnaz Arvohi',
      ru: 'Призрак Спецназа',
      en: 'Spetsnaz Ghost'
    },
    subtitle: {
      uz: 'KAR98K PHANTOM // LEVEL-3 APEX',
      ru: 'KAR98K PHANTOM // LEVEL-3 APEX',
      en: 'KAR98K PHANTOM // LEVEL-3 APEX'
    },
    weaponTag: 'KAR98K PHANTOM // LEVEL-3 APEX',
    emblemIcon: 'diamond',
    accentHex: '#A855F7',
    secondaryHex: '#D946EF',
    image: '/images/cards/card_17.png',
    hasCustomImage: true,
    stats: { atk: 100, def: 96, spd: 98 }
  },
  {
    id: 18,
    code: 'FX-18',
    rarity: 'mythic',
    rating: 100,
    stage: 'II',
    name: {
      uz: 'Oy Nuri Ronini',
      ru: 'Лунный Ронин',
      en: 'Moonlight Ronin'
    },
    subtitle: {
      uz: 'SHADOW SAMURAI // ECLIPSE BLADE',
      ru: 'SHADOW SAMURAI // ECLIPSE BLADE',
      en: 'SHADOW SAMURAI // ECLIPSE BLADE'
    },
    weaponTag: 'SHADOW SAMURAI // ECLIPSE BLADE',
    emblemIcon: 'theater_comedy',
    accentHex: '#A855F7',
    secondaryHex: '#D946EF',
    image: '/images/cards/card_18.png',
    hasCustomImage: true,
    stats: { atk: 100, def: 95, spd: 100 }
  },
  {
    id: 19,
    code: 'FX-19',
    rarity: 'mythic',
    rating: 100,
    stage: 'II',
    name: {
      uz: 'Sindikat Hukmdori',
      ru: 'Властелин Синдиката',
      en: 'Syndicate Warlord'
    },
    subtitle: {
      uz: 'THRONE OVERLORD // DUAL BERETTA',
      ru: 'THRONE OVERLORD // DUAL BERETTA',
      en: 'THRONE OVERLORD // DUAL BERETTA'
    },
    weaponTag: 'THRONE OVERLORD // DUAL BERETTA',
    emblemIcon: 'waves',
    accentHex: '#A855F7',
    secondaryHex: '#D946EF',
    image: '/images/cards/card_19.png',
    hasCustomImage: true,
    stats: { atk: 100, def: 98, spd: 97 }
  },
  {
    id: 20,
    code: 'FX-20',
    rarity: 'gold',
    rating: 100,
    stage: 'II',
    name: {
      uz: 'Shadow AHR1',
      ru: 'Shadow AHR1',
      en: 'Shadow AHR1'
    },
    subtitle: {
      uz: 'ARCTIC APEX S30 // LEVEL-5 MAX',
      ru: 'ARCTIC APEX S30 // LEVEL-5 MAX',
      en: 'ARCTIC APEX S30 // LEVEL-5 MAX'
    },
    weaponTag: 'GOLDEN M416 // GOLD APEX',
    emblemIcon: 'military_tech',
    accentHex: '#FACC15',
    secondaryHex: '#EAB308',
    secondaryAccentHex: '#FEF08A',
    image: '/images/cards/card_20.png',
    hasCustomImage: true,
    stats: { atk: 100, def: 98, spd: 99 }
  },
  {
    id: 21,
    code: 'FX-21',
    rarity: 'mythic',
    name: {
      uz: 'Silvanus X-Suit',
      ru: 'Сильван X-Костюм',
      en: 'Sylvanus X-Suit'
    },
    subtitle: {
      uz: 'Qadimiy Tabiat Va Zumrad Ruh',
      ru: 'Древний дух природы и изумрудной брони',
      en: 'Ancient Forest Guardian X-Suit'
    },
    weaponTag: 'X-SUIT // SYLVANUS 6-STAR',
    emblemIcon: 'park',
    accentHex: '#A855F7',
    secondaryHex: '#D946EF',
    image: '/images/cards/card_21.png',
    hasCustomImage: true,
    stats: { atk: 94, def: 95, spd: 93 }
  },
  {
    id: 22,
    code: 'FX-22',
    rarity: 'mythic',
    name: {
      uz: 'Arkan Jester X-Suit',
      ru: 'Аркан Шут X-Костюм',
      en: 'Arcane Jester X-Suit'
    },
    subtitle: {
      uz: 'Mifik Siyohrang Illyuziya Hukmdori',
      ru: 'Владыка мифической пурпурной иллюзии',
      en: 'Mythic Violet Illusionist Overlord'
    },
    weaponTag: 'X-SUIT // ARCANE 6-STAR',
    emblemIcon: 'auto_awesome',
    accentHex: '#A855F7',
    secondaryHex: '#D946EF',
    image: '/images/cards/card_22.png',
    hasCustomImage: true,
    stats: { atk: 97, def: 92, spd: 95 }
  },

  // ==================== 3 EPIC CARDS (IDs 23..25) ====================
  {
    id: 23,
    code: 'FX-23',
    rarity: 'epic',
    rating: 105,
    stage: 'III',
    name: {
      uz: 'Qonli Qarg\'a X-Suit',
      ru: 'Кровавый Ворон X-Костюм',
      en: 'Blood Raven'
    },
    subtitle: {
      uz: 'BLOOD RAVEN X-SUIT // CRIMSON STORM',
      ru: 'BLOOD RAVEN X-SUIT // CRIMSON STORM',
      en: 'BLOOD RAVEN X-SUIT // CRIMSON STORM'
    },
    weaponTag: 'BLOOD RAVEN X-SUIT // CRIMSON STORM',
    emblemIcon: 'local_fire_department',
    accentHex: '#FF1E56',
    secondaryHex: '#BE123C',
    image: '/images/cards/card_23.png',
    hasCustomImage: true,
    stats: { atk: 105, def: 102, spd: 104 }
  },
  {
    id: 24,
    code: 'FX-24',
    rarity: 'epic',
    rating: 105,
    stage: 'III',
    name: {
      uz: 'Zumrad Qirolicha',
      ru: 'Изумрудная Императрица',
      en: 'Emerald Empress'
    },
    subtitle: {
      uz: 'SOVEREIGN QUEEN // EMERALD SILK',
      ru: 'SOVEREIGN QUEEN // EMERALD SILK',
      en: 'SOVEREIGN QUEEN // EMERALD SILK'
    },
    weaponTag: 'SOVEREIGN QUEEN // EMERALD SILK',
    emblemIcon: 'auto_awesome',
    accentHex: '#FF1E56',
    secondaryHex: '#BE123C',
    image: '/images/cards/card_24.png',
    hasCustomImage: true,
    stats: { atk: 104, def: 105, spd: 103 }
  },
  {
    id: 25,
    code: 'FX-25',
    rarity: 'epic',
    rating: 105,
    stage: 'III',
    name: {
      uz: 'Oltin Fir\'avn X-Suit',
      ru: 'Золотой Фараон X-Костюм',
      en: 'Golden Pharaoh'
    },
    subtitle: {
      uz: 'IMMORTAL GOD-KING // ANUBIS THRONE',
      ru: 'IMMORTAL GOD-KING // ANUBIS THRONE',
      en: 'IMMORTAL GOD-KING // ANUBIS THRONE'
    },
    weaponTag: 'IMMORTAL GOD-KING // ANUBIS THRONE',
    emblemIcon: 'workspace_premium',
    accentHex: '#FF1E56',
    secondaryHex: '#BE123C',
    image: '/images/cards/card_25.png',
    hasCustomImage: true,
    stats: { atk: 105, def: 105, spd: 105 }
  }
];

export const serverAllCards = writable(null);

export function getAllCards() {
  const srv = get(serverAllCards);
  const list = Array.isArray(srv) && srv.length > 0 ? srv : [...CARDS_CATALOG, ...(get(customCards) || [])];
  const map = new Map();
  for (const card of list) {
    if (card && card.id) map.set(Number(card.id), card);
  }
  return Array.from(map.values());
}

export const allCardsCatalog = derived(
  [serverAllCards, customCards],
  ([$serverCards, $customs]) => {
    const list = Array.isArray($serverCards) && $serverCards.length > 0
      ? $serverCards
      : [...CARDS_CATALOG, ...($customs || [])];
    const map = new Map();
    for (const card of list) {
      if (card && card.id) map.set(Number(card.id), card);
    }
    return Array.from(map.values());
  }
);
allCardsCatalog.set = (val) => {
  if (Array.isArray(val)) {
    serverAllCards.set(val);
  }
};

export const totalCardsCount = derived(allCardsCatalog, $all => $all.length);

/**
 * Helper to look up a card by its numeric ID
 */
export function getCardById(id) {
  if (id === null || id === undefined) return null;
  const numId = Number(id);
  const all = getAllCards();
  return all.find(c => c.id === numId) || null;
}

/**
 * Helper to get localized card name
 */
export function getCardLocalizedName(card, lang = 'uz') {
  if (!card) return '';
  if (typeof card.name === 'object' && card.name !== null) {
    return card.name[lang] || card.name.uz || card.name.en || '';
  }
  return String(card.name || '');
}

/**
 * Helper to get localized card subtitle
 */
export function getCardLocalizedSubtitle(card, lang = 'uz') {
  if (!card) return '';
  if (typeof card.subtitle === 'object' && card.subtitle !== null) {
    return card.subtitle[lang] || card.subtitle.uz || card.subtitle.en || '';
  }
  return String(card.subtitle || '');
}

/**
 * Dynamic coin unlock progression:
 * - If adminFormulaMode === 'manual' or cardId has customCoinLimits: returns that custom limit!
 * - Else: adminBaseLevelCoins * 2^(level - 1)
 */
export function getRequiredCoinsForLevel(level, cardId = null) {
  const mode = get(adminFormulaMode);
  const customLimits = get(adminCustomCoinLimits) || {};
  const baseCoins = Number(get(adminBaseLevelCoins)) || BASE_LEVEL_COINS;
  const safeLevel = Math.max(1, Number(level) || 1);

  // 1. If explicit cardId provided and has a custom limit:
  if (cardId !== null && cardId !== undefined) {
    const key = String(cardId);
    if (customLimits[key] !== undefined && Number(customLimits[key]) > 0) {
      return Number(customLimits[key]);
    }
  }

  // 2. If in manual mode, lookup card by level if cardId not passed
  if (mode === 'manual') {
    const allCards = getAllCards();
    const targetCard = (cardId !== null && cardId !== undefined)
      ? getCardById(cardId)
      : (allCards[safeLevel - 1] || null);

    if (targetCard && customLimits[String(targetCard.id)] !== undefined && Number(customLimits[String(targetCard.id)]) > 0) {
      return Number(customLimits[String(targetCard.id)]);
    }
  }

  // 3. Exponential progression fallback: baseCoins * 2^(level - 1)
  return Math.round(baseCoins * Math.pow(2, safeLevel - 1));
}

function sanitizeCardStateObj(raw) {
  const defaultState = {
    unlockedCardIds: [],
    unlockedCardLevels: {},
    activeCardId: null,
    activeCardTaps: 0,
    lastUpdate: Date.now()
  };

  if (!raw || typeof raw !== 'object') return defaultState;

  const rawIds = Array.isArray(raw.unlockedCardIds)
    ? raw.unlockedCardIds
    : (Array.isArray(raw.unlocked_card_ids) ? raw.unlocked_card_ids : []);

  const seen = new Set();
  const unlockedCardIds = [];
  for (const item of rawIds) {
    const id = Number(item);
    if (Number.isInteger(id) && id >= 1 && !seen.has(id)) {
      seen.add(id);
      unlockedCardIds.push(id);
    }
  }

  const rawLevels = raw.unlockedCardLevels || raw.unlocked_card_levels || {};
  const unlockedCardLevels = {};
  if (typeof rawLevels === 'object' && rawLevels !== null) {
    for (const [k, v] of Object.entries(rawLevels)) {
      const cid = Number(k);
      const lvl = Number(v);
      if (Number.isInteger(cid) && cid >= 1 && Number.isInteger(lvl) && lvl >= 1) {
        unlockedCardLevels[cid] = lvl;
      }
    }
  }

  // Ensure every unlocked card has its unlock level recorded
  unlockedCardIds.forEach((cid, idx) => {
    if (!unlockedCardLevels[cid]) {
      unlockedCardLevels[cid] = idx + 1;
    }
  });

  let activeCardId = raw.activeCardId !== undefined ? raw.activeCardId : raw.active_card_id;
  if (activeCardId !== null && activeCardId !== undefined) {
    activeCardId = Number(activeCardId);
    if (!Number.isInteger(activeCardId) || activeCardId < 1 || seen.has(activeCardId)) {
      activeCardId = null;
    }
  } else {
    activeCardId = null;
  }

  let activeCardTaps = Number(raw.activeCardTaps !== undefined ? raw.activeCardTaps : raw.active_card_taps) || 0;
  if (activeCardTaps < 0 || activeCardId === null) {
    activeCardTaps = 0;
  }

  const isVip = Boolean(raw && (raw.isVip !== undefined ? raw.isVip : (raw.is_vip || false)));
  const targetedCardId = (raw && raw.targetedCardId !== undefined) ? raw.targetedCardId : (raw?.targeted_card_id ?? null);

  // Stars and Counts for duplicate ratings
  const rawStars = raw.cardStars || raw.card_stars || {};
  const cardStars = {};
  if (typeof rawStars === 'object' && rawStars !== null) {
    for (const [k, v] of Object.entries(rawStars)) {
      const cid = Number(k);
      const sVal = Number(v);
      if (Number.isInteger(cid) && cid >= 1 && Number.isInteger(sVal) && sVal >= 1) {
        cardStars[cid] = sVal;
      }
    }
  }

  const rawCounts = raw.cardCounts || raw.card_counts || {};
  const cardCounts = {};
  if (typeof rawCounts === 'object' && rawCounts !== null) {
    for (const [k, v] of Object.entries(rawCounts)) {
      const cid = Number(k);
      const cVal = Number(v);
      if (Number.isInteger(cid) && cid >= 1 && Number.isInteger(cVal) && cVal >= 1) {
        cardCounts[cid] = cVal;
      }
    }
  }

  // Ensure every unlocked card has at least 1 star and count 1
  unlockedCardIds.forEach(cid => {
    if (!cardCounts[cid]) cardCounts[cid] = 1;
    if (!cardStars[cid]) cardStars[cid] = cardCounts[cid];
  });

  // Countdown from 1000 down to 0 and available card picks
  let cardTapCountdown = Number(
    raw.cardTapCountdown !== undefined ? raw.cardTapCountdown : (raw.card_tap_countdown !== undefined ? raw.card_tap_countdown : 1000)
  );
  if (isNaN(cardTapCountdown) || cardTapCountdown < 0 || cardTapCountdown > 1000) {
    cardTapCountdown = 1000;
  }

  let cardPicksAvailable = Math.max(0, Number(
    raw.cardPicksAvailable !== undefined ? raw.cardPicksAvailable : (raw.card_picks_available !== undefined ? raw.card_picks_available : 0)
  ) || 0);

  let lifetimeCoinsMilestone = Math.max(0, Number(
    raw.lifetimeCoinsMilestone !== undefined ? raw.lifetimeCoinsMilestone : (raw.lifetime_coins_milestone !== undefined ? raw.lifetime_coins_milestone : 0)
  ) || 0);

  const goldCardWon = Boolean(raw.goldCardWon || raw.gold_card_won);

  return {
    unlockedCardIds,
    unlockedCardLevels,
    cardStars,
    cardCounts,
    cardTapCountdown: Math.floor(cardTapCountdown),
    cardPicksAvailable: Math.floor(cardPicksAvailable),
    lifetimeCoinsMilestone: Math.floor(lifetimeCoinsMilestone),
    goldCardWon,
    activeCardId,
    activeCardTaps: Math.floor(activeCardTaps),
    isVip,
    targetedCardId,
    lastUpdate: raw?.lastUpdate || Date.now()
  };
}

function loadInitialCardState() {
  const fallback = sanitizeCardStateObj({
    unlockedCardIds: [],
    unlockedCardLevels: {},
    cardStars: {},
    cardCounts: {},
    cardTapCountdown: 1000,
    cardPicksAvailable: 0,
    goldCardWon: false,
    activeCardId: null,
    activeCardTaps: 0
  });
  if (typeof window === 'undefined') return fallback;

  try {
    // Automatically wipe deprecated v1 legacy cache so user starts completely from 0
    if (localStorage.getItem('fx_tdm_cards_state_v1')) {
      localStorage.removeItem('fx_tdm_cards_state_v1');
    }
    const raw = localStorage.getItem(STORAGE_CARDS_KEY);
    if (raw) {
      const parsed = JSON.parse(raw);
      return sanitizeCardStateObj(parsed);
    }
  } catch (e) {
    console.warn('Could not load card state from localStorage:', e);
  }
  return fallback;
}

let cardStoragePersistTimeout = null;
let latestCardStateToPersist = null;

function persistCardStateNow(state) {
  if (typeof window !== 'undefined' && state) {
    try {
      localStorage.setItem(
        STORAGE_CARDS_KEY,
        JSON.stringify({
          ...state,
          lastUpdate: Date.now()
        })
      );
    } catch (e) {
      console.warn('Could not persist card state to localStorage:', e);
    }
  }
}

/**
 * Flush debounced card state to localStorage immediately.
 */
export function flushCardStorage() {
  if (cardStoragePersistTimeout) {
    clearTimeout(cardStoragePersistTimeout);
    cardStoragePersistTimeout = null;
  }
  if (latestCardStateToPersist) {
    persistCardStateNow(latestCardStateToPersist);
    latestCardStateToPersist = null;
  }
}

/**
 * Persist card state to localStorage with 800ms debouncing for high-frequency tapping,
 * while allowing immediate writes for unlock/pick milestones.
 */
export function persistCardState(state, immediate = false) {
  latestCardStateToPersist = state;
  if (immediate) {
    flushCardStorage();
    return;
  }
  if (!cardStoragePersistTimeout) {
    cardStoragePersistTimeout = setTimeout(() => {
      flushCardStorage();
    }, 800);
  }
}

// Guarantee state persistence on page close / app exit
if (typeof window !== 'undefined') {
  window.addEventListener('beforeunload', () => {
    flushCardStorage();
  });
  window.addEventListener('pagehide', () => {
    flushCardStorage();
  });
}

// ==================== SVELTE STORES ====================

export const cardState = writable(loadInitialCardState());

export const unlockedCardIds = derived(cardState, $s => $s.unlockedCardIds || []);

export const unlockedCardLevels = derived(cardState, $s => $s.unlockedCardLevels || {});

export const isUserVip = derived(cardState, $s => Boolean($s.isVip));
export const userVipBadge = derived(isUserVip, $vip => ($vip ? '👑 VIP' : 'ODDIY'));

export const targetedCardId = derived(cardState, $s => $s.targetedCardId ?? null);

export const currentCardLevel = derived(
  [unlockedCardIds, allCardsCatalog],
  ([$ids, $all]) => Math.min($all?.length || TOTAL_CARDS, ($ids?.length || 0) + 1)
);

export const activeCardId = derived(cardState, $s => $s.activeCardId ?? null);

export const activeCardData = derived(activeCardId, $id =>
  $id ? getCardById($id) : null
);

export const activeCardProgressRatio = derived(
  [cardState, currentCardLevel, adminFormulaMode, adminCustomCoinLimits, adminBaseLevelCoins],
  ([$s, $lvl]) => {
    if (!$s.activeCardId) return 0;
    const req = getRequiredCoinsForLevel($lvl, $s.activeCardId);
    if (req <= 0) return 1;
    return Math.min(1, Math.max(0, ($s.activeCardTaps || 0) / req));
  }
);

export const activeCardProgressPercent = derived(
  activeCardProgressRatio,
  $ratio => Number(($ratio * 100).toFixed(2))
);

export const isAllCardsUnlocked = derived(
  [unlockedCardIds, allCardsCatalog],
  ([$ids, $all]) => ($ids?.length || 0) >= ($all?.length || TOTAL_CARDS)
);

export const remainingLockedCardsCount = derived(
  [unlockedCardIds, allCardsCatalog],
  ([$ids, $all]) => Math.max(0, ($all?.length || TOTAL_CARDS) - ($ids?.length || 0))
);

// New 1000 Tap Countdown and Mystery Grid Pick Stores
export const cardTapCountdown = derived(cardState, $s => $s.cardTapCountdown ?? 1000);
export const cardPicksAvailable = derived(cardState, $s => $s.cardPicksAvailable ?? 0);
export const cardStars = derived(cardState, $s => $s.cardStars ?? {});
export const cardCounts = derived(cardState, $s => $s.cardCounts ?? {});
export const goldCardWon = derived(cardState, $s => Boolean($s.goldCardWon));

export const countdownProgressPercent = derived(cardTapCountdown, $cd =>
  Math.min(100, Math.max(0, Number(((1000 - $cd) / 10).toFixed(1))))
);

export function getCardStarsCount(cardId) {
  if (!cardId) return 0;
  const s = get(cardState);
  const starsMap = s.cardStars || {};
  if (starsMap[cardId] !== undefined) return Number(starsMap[cardId]);
  const unlocked = new Set(s.unlockedCardIds || []);
  return unlocked.has(Number(cardId)) ? 1 : 0;
}

/**
 * Grant extra mystery card picks (e.g. from Lucky Wheel rewards or gifts)
 */
export function addCardPicks(count = 1) {
  const delta = Math.max(1, Number(count) || 1);
  cardState.update(s => {
    const current = Number(s.cardPicksAvailable || 0);
    const updated = {
      ...s,
      cardPicksAvailable: current + delta,
      lastUpdate: Date.now()
    };
    persistCardState(updated, true);
    return updated;
  });
}

// Populated with `{ ...cardData, level }` when a card finishes unlocking
export const justUnlockedCard = writable(null);

export function clearJustUnlockedCard() {
  justUnlockedCard.set(null);
}

// ==================== BACKEND SYNC LOGIC ====================

let syncTimeout = null;

export async function flushCardStateToServer(immediate = false) {
  if (syncTimeout) {
    clearTimeout(syncTimeout);
    syncTimeout = null;
  }

  // Ensure local storage is updated synchronously before network sync
  flushCardStorage();

  const doSync = async () => {
    try {
      const tgUser = getTelegramUser();
      if (!tgUser || !tgUser.telegram_id) return;

      const s = get(cardState);
      const payload = {
        unlocked_card_ids: s.unlockedCardIds,
        unlocked_card_levels: Object.fromEntries(
          Object.entries(s.unlockedCardLevels || {}).map(([k, v]) => [String(k), Number(v)])
        ),
        card_stars: s.cardStars || {},
        card_counts: s.cardCounts || {},
        card_tap_countdown: s.cardTapCountdown ?? 1000,
        card_picks_available: s.cardPicksAvailable ?? 0,
        lifetime_coins_milestone: s.lifetimeCoinsMilestone ?? 0,
        gold_card_won: Boolean(s.goldCardWon),
        active_card_id: s.activeCardId,
        active_card_taps: s.activeCardTaps
      };

      await syncCardState(tgUser.telegram_id, payload);
    } catch (e) {
      console.warn('Card state sync to backend deferred:', e);
    }
  };

  if (immediate) {
    await doSync();
  } else {
    syncTimeout = setTimeout(doSync, 2200);
  }
}

/**
 * Authoritative Server State Sync:
 * Fetches user card state directly from server and reconciles with local state.
 * Preserves unlocked cards and stars seamlessly across iOS and Android sessions.
 */
export async function refreshCardStateFromServer() {
  try {
    const tgUser = getTelegramUser();
    if (!tgUser || !tgUser.telegram_id) return null;

    const serverRaw = await getCardState(tgUser.telegram_id);
    if (!serverRaw) return null;

    const serverClean = sanitizeCardStateObj(serverRaw);
    let shouldSyncBack = false;

    cardState.update(local => {
      const isVip = Boolean(
        serverClean.isVip ?? serverClean.is_vip ?? local.isVip
      );

      const serverUnlocked = serverClean.unlockedCardIds || [];
      const localUnlocked = local.unlockedCardIds || [];
      // Reconcile: Never discard locally unlocked cards if server temporarily lacks them
      const mergedUnlocked = Array.from(new Set([...serverUnlocked, ...localUnlocked]));

      if (localUnlocked.some(id => !serverUnlocked.includes(id))) {
        shouldSyncBack = true;
      }

      const mergedLevels = { ...(local.unlockedCardLevels || {}), ...(serverClean.unlockedCardLevels || {}) };
      const mergedStars = { ...(local.cardStars || {}), ...(serverClean.cardStars || {}) };
      const mergedCounts = { ...(local.cardCounts || {}), ...(serverClean.cardCounts || {}) };

      for (const id of mergedUnlocked) {
        const idStr = String(id);
        mergedStars[idStr] = Math.max(mergedStars[idStr] || 1, serverClean.cardStars?.[idStr] || 1, local.cardStars?.[idStr] || 1);
        mergedCounts[idStr] = Math.max(mergedCounts[idStr] || 1, serverClean.cardCounts?.[idStr] || 1, local.cardCounts?.[idStr] || 1);
        if (!mergedLevels[idStr]) {
          mergedLevels[idStr] = 1;
        }
      }

      const updated = {
        ...local,
        unlockedCardIds: mergedUnlocked,
        unlockedCardLevels: mergedLevels,
        cardStars: mergedStars,
        cardCounts: mergedCounts,
        cardTapCountdown: serverClean.cardTapCountdown ?? local.cardTapCountdown ?? 1000,
        cardPicksAvailable: serverClean.cardPicksAvailable ?? local.cardPicksAvailable ?? 0,
        lifetimeCoinsMilestone: Math.max(serverClean.lifetimeCoinsMilestone ?? 0, local.lifetimeCoinsMilestone ?? 0),
        goldCardWon: Boolean(serverClean.goldCardWon || local.goldCardWon),
        activeCardId: serverClean.activeCardId ?? local.activeCardId ?? null,
        activeCardTaps: Math.max(serverClean.activeCardTaps ?? 0, local.activeCardTaps ?? 0),
        isVip,
        targetedCardId: serverClean.targetedCardId ?? null,
        lastUpdate: Date.now()
      };

      persistCardState(updated);
      return updated;
    });

    if (shouldSyncBack && !tgUser.is_mock) {
      flushCardStateToServer(true);
    }

    return serverClean;
  } catch (e) {
    console.warn('Backend card state refresh fallback to local:', e);
    return null;
  }
}

/**
 * Reset Cards Collection to 0 (Fresh Start for 1000-Coin Pick Mechanism)
 */
export async function resetCardsCollection() {
  const fresh = sanitizeCardStateObj({
    unlocked_card_ids: [],
    unlocked_card_levels: {},
    card_stars: {},
    card_counts: {},
    card_tap_countdown: 1000,
    card_picks_available: 0,
    gold_card_won: false,
    active_card_id: null,
    active_card_taps: 0,
    current_level: 1
  });

  cardState.set(fresh);
  persistCardState(fresh);

  try {
    const tgUser = getTelegramUser();
    if (tgUser && tgUser.telegram_id) {
      await resetCardState(tgUser.telegram_id);
    }
  } catch (e) {
    console.warn("resetCardsCollection backend notice:", e);
  }

  return fresh;
}


/**
 * Preload all 25 PUBG card artwork images into browser cache upfront
 * Guarantees zero latency and instantaneous image reveals without placeholder glitches
 */
export function preloadCardImages() {
  if (typeof window === 'undefined') return;
  window.__fxCardLoadedCache = window.__fxCardLoadedCache || new Set();
  for (let i = 1; i <= TOTAL_CARDS; i++) {
    const src = `/images/cards/card_${String(i).padStart(2, '0')}.png`;
    const img = new Image();
    img.src = src;
    if (img.complete) {
      window.__fxCardLoadedCache.add(src);
    } else {
      img.onload = () => {
        window.__fxCardLoadedCache.add(src);
      };
    }
  }
}

/**
 * Initialize card store and reconcile with backend state
 */
export async function initCardStore() {
  // Preload all card images into memory immediately
  preloadCardImages();

  // Load active tournament Gold Card reward configuration
  loadGoldRewardConfig();

  try {
    // 1. Load dynamic admin cards catalog & limits configuration
    const catalogConfig = await fetchCardsCatalogConfig();
    if (catalogConfig) {
      if (catalogConfig.base_level_coins !== undefined) {
        adminBaseLevelCoins.set(Number(catalogConfig.base_level_coins) || BASE_LEVEL_COINS);
      }
      if (catalogConfig.formula_mode) {
        adminFormulaMode.set(catalogConfig.formula_mode);
      }
      if (catalogConfig.custom_coin_limits) {
        adminCustomCoinLimits.set(catalogConfig.custom_coin_limits);
      }
      if (Array.isArray(catalogConfig.custom_cards)) {
        customCards.set(catalogConfig.custom_cards);
      }
      if (Array.isArray(catalogConfig.all_cards) && catalogConfig.all_cards.length > 0) {
        serverAllCards.set(catalogConfig.all_cards);
      }
    }
  } catch (err) {
    console.warn('Backend card catalog config fetch fallback to local:', err);
  }

  // 2. Reconcile user cards state with backend (Single Source of Truth)
  await refreshCardStateFromServer();
}

/**
 * Randomly picks one uncollected card from the remaining locked cards,
 * with strict adherence to 4-tier Rigged Odds Matrix (High, Med, Low, Zero),
 * sets it as `activeCardId` in grayscale state with `activeCardTaps = 0`,
 * persists to localStorage and syncs to backend.
 */
export function drawRandomLockedCard(forceNew = false) {
  let pickedCard = null;

  cardState.update(s => {
    const unlockedSet = new Set(s.unlockedCardIds || []);

    // If user already has an active locked card in progress and forceNew is false, keep it
    if (s.activeCardId && !unlockedSet.has(s.activeCardId) && !forceNew) {
      pickedCard = getCardById(s.activeCardId);
      return s;
    }

    const allCards = getAllCards();
    const lockedPool = allCards.filter(c => !unlockedSet.has(c.id));
    if (lockedPool.length === 0) {
      pickedCard = null;
      return s;
    }

    // 1. Check if admin configured a Targeted Rigged Drop for this user
    let chosen = null;
    let nextTargetedId = s.targetedCardId;
    if (s.targetedCardId && !unlockedSet.has(s.targetedCardId)) {
      const targeted = getCardById(s.targetedCardId);
      if (targeted) {
        chosen = targeted;
        nextTargetedId = null; // One-time targeted drop consumed!
      }
    }

    // 2. If no targeted drop, roll weighted odds using 4-tier matrix: High(100), Med(20), Low(2), Zero(0)
    if (!chosen) {
      const storedOdds = loadStoredJson(STORAGE_RIGGED_ODDS_KEY, getDefaultRiggedOdds());

      // Filter out Zero-weight cards (Zero = 0% probability, completely blocked!)
      const eligiblePool = lockedPool.filter(c => {
        const tier = storedOdds[c.id] || (c.rarity === 'standard' ? 'medium' : 'low');
        const weight = RIGGED_ODDS_WEIGHTS[tier] !== undefined ? RIGGED_ODDS_WEIGHTS[tier] : 20;
        return weight > 0;
      });

      const poolToRoll = eligiblePool.length > 0 ? eligiblePool : lockedPool;

      const totalWeight = poolToRoll.reduce((acc, card) => {
        const tier = storedOdds[card.id] || (card.rarity === 'standard' ? 'medium' : 'low');
        const w = RIGGED_ODDS_WEIGHTS[tier] !== undefined ? RIGGED_ODDS_WEIGHTS[tier] : (RARITY_CONFIG[card.rarity]?.weight || 10);
        return acc + Math.max(1, w);
      }, 0);

      let roll = Math.random() * totalWeight;
      chosen = poolToRoll[poolToRoll.length - 1];

      for (const card of poolToRoll) {
        const tier = storedOdds[card.id] || (card.rarity === 'standard' ? 'medium' : 'low');
        const w = RIGGED_ODDS_WEIGHTS[tier] !== undefined ? RIGGED_ODDS_WEIGHTS[tier] : (RARITY_CONFIG[card.rarity]?.weight || 10);
        roll -= Math.max(1, w);
        if (roll <= 0) {
          chosen = card;
          break;
        }
      }
    }

    pickedCard = chosen;
    const updated = {
      ...s,
      activeCardId: chosen.id,
      activeCardTaps: 0,
      targetedCardId: nextTargetedId,
      lastUpdate: Date.now()
    };

    persistCardState(updated);
    return updated;
  });

  // Background server sync & draw check
  if (pickedCard) {
    flushCardStateToServer(true);

    // If online with telegram user, sync with backend draw API
    try {
      const tgUser = getTelegramUser();
      if (tgUser?.telegram_id) {
        fetchServerDrawRandomCard(tgUser.telegram_id).catch(() => {});
      }
    } catch (e) {}
  }

  return pickedCard;
}

/**
 * Async version of drawRandomLockedCard that queries server endpoint first.
 */
export async function drawRandomLockedCardAsync(forceNew = false) {
  try {
    const tgUser = getTelegramUser();
    if (tgUser?.telegram_id) {
      const res = await fetchServerDrawRandomCard(tgUser.telegram_id);
      if (res && res.active_card_id) {
        const serverCard = getCardById(res.active_card_id);
        if (serverCard) {
          cardState.update(s => {
            const updated = {
              ...s,
              activeCardId: serverCard.id,
              activeCardTaps: 0,
              targetedCardId: null,
              lastUpdate: Date.now()
            };
            persistCardState(updated);
            return updated;
          });
          return serverCard;
        }
      }
    }
  } catch (err) {
    console.warn('drawRandomLockedCardAsync server call failed, using local roll:', err);
  }
  return drawRandomLockedCard(forceNew);
}

/**
 * Super Admin Secret Room Store Mutators
 */
export function setUserVipStatus(isVip) {
  cardState.update(s => {
    const updated = {
      ...s,
      isVip: Boolean(isVip),
      lastUpdate: Date.now()
    };
    persistCardState(updated, true);
    return updated;
  });
  flushCardStateToServer(false);
}

export function setTargetedCardDrop(cardId) {
  cardState.update(s => {
    const updated = {
      ...s,
      targetedCardId: cardId ? Number(cardId) : null,
      lastUpdate: Date.now()
    };
    persistCardState(updated, true);
    return updated;
  });
}

export function forceUnlockCard(cardId, unlock = true) {
  const cid = Number(cardId);
  cardState.update(s => {
    let unlocked = new Set(s.unlockedCardIds || []);
    let levels = { ...(s.unlockedCardLevels || {}) };
    if (unlock) {
      unlocked.add(cid);
      if (!levels[cid]) {
        levels[cid] = unlocked.size;
      }
      if (s.activeCardId === cid) {
        s.activeCardId = null;
        s.activeCardTaps = 0;
      }
    } else {
      unlocked.delete(cid);
      delete levels[cid];
    }
    const updated = {
      ...s,
      unlockedCardIds: Array.from(unlocked),
      unlockedCardLevels: levels,
      lastUpdate: Date.now()
    };
    persistCardState(updated, true);
    return updated;
  });
  flushCardStateToServer(true);
}

export function forceUnlockAllCards() {
  const allCards = getAllCards();
  const allIds = allCards.map(c => c.id);
  const levels = {};
  allIds.forEach((id, idx) => {
    levels[id] = idx + 1;
  });

  cardState.update(s => {
    const updated = {
      ...s,
      unlockedCardIds: allIds,
      unlockedCardLevels: levels,
      activeCardId: null,
      activeCardTaps: 0,
      lastUpdate: Date.now()
    };
    persistCardState(updated, true);
    return updated;
  });
  flushCardStateToServer(true);
}

export function forceResetAllCards() {
  cardState.update(s => {
    const updated = {
      ...s,
      unlockedCardIds: [],
      unlockedCardLevels: {},
      activeCardId: null,
      activeCardTaps: 0,
      lastUpdate: Date.now()
    };
    persistCardState(updated, true);
    return updated;
  });
  flushCardStateToServer(true);
}

/**
 * Called on every valid coin tap in FX Coin Arena (`tapCoin()`).
 * 1. Drives 1000 Tap Countdown down to 0:
 *    When countdown hits 0 -> unlocks 1 Mystery Card Pick (`cardPicksAvailable += 1`) and resets countdown to 1000!
 * 2. Increments `activeCardTaps` if an active card exists for backward compatibility.
 */
export function advanceActiveCardTap(taps = 1) {
  const delta = Math.max(1, Number(taps) || 1);
  let unlockedCardPayload = null;
  let didUnlockPick = false;
  let didUpdate = false;

  cardState.update(s => {
    // 1. Decrement 1000 countdown towards Mystery Card Pick
    let currentCountdown = s.cardTapCountdown !== undefined ? s.cardTapCountdown : 1000;
    let nextCountdown = currentCountdown - delta;
    let nextPicks = s.cardPicksAvailable || 0;

    if (nextCountdown <= 0) {
      didUnlockPick = true;
      nextPicks += 1;
      nextCountdown = 1000;
    }

    // 2. Active card charging (legacy support)
    let nextActiveTaps = s.activeCardTaps || 0;
    let nextUnlockedIds = s.unlockedCardIds || [];
    let nextUnlockedLevels = s.unlockedCardLevels || {};
    let nextActiveId = s.activeCardId;

    if (s.activeCardId) {
      const unlockedSet = new Set(s.unlockedCardIds || []);
      if (unlockedSet.has(s.activeCardId)) {
        nextActiveId = null;
        nextActiveTaps = 0;
      } else {
        const allCards = getAllCards();
        const currentLevel = Math.min(allCards.length, unlockedSet.size + 1);
        const requiredTaps = getRequiredCoinsForLevel(currentLevel, s.activeCardId);
        nextActiveTaps = (s.activeCardTaps || 0) + delta;

        if (nextActiveTaps >= requiredTaps) {
          const unlockedId = s.activeCardId;
          nextUnlockedIds = [...s.unlockedCardIds, unlockedId];
          nextUnlockedLevels = {
            ...(s.unlockedCardLevels || {}),
            [unlockedId]: currentLevel
          };

          const cardObj = getCardById(unlockedId);
          if (cardObj) {
            unlockedCardPayload = {
              ...cardObj,
              level: currentLevel
            };
          }
          nextActiveId = null;
          nextActiveTaps = 0;
        }
      }
    }

    didUpdate = true;

    const updated = {
      ...s,
      cardTapCountdown: Math.max(0, Math.min(1000, nextCountdown)),
      cardPicksAvailable: nextPicks,
      unlockedCardIds: nextUnlockedIds,
      unlockedCardLevels: nextUnlockedLevels,
      activeCardId: nextActiveId,
      activeCardTaps: nextActiveTaps,
      lastUpdate: Date.now()
    };

    // Debounced localStorage persist (800ms) for high-frequency tapping
    persistCardState(updated, false);
    return updated;
  });

  if (didUnlockPick) {
    if (typeof window !== 'undefined' && window.Telegram?.WebApp?.HapticFeedback) {
      try {
        window.Telegram.WebApp.HapticFeedback.notificationOccurred('success');
      } catch (_) {}
    }
    addNotification({
      title: "🃏 Karta Ochish Imkoniyati Ochildi!",
      message: "1,000 ta coin bosildi! 25 ta sirli kartadan bittasini tanlang va Oltin Gold Kartani qidiring!",
      type: 'victory'
    });
    flushCardStorage();
    flushCardStateToServer(true);
  } else if (unlockedCardPayload) {
    justUnlockedCard.set(unlockedCardPayload);
    const rarityLabelUz = RARITY_CONFIG[unlockedCardPayload.rarity]?.label?.uz || 'STANDART';
    const cardNameUz = getCardLocalizedName(unlockedCardPayload, 'uz');

    addNotification({
      title: `🃏 Yangi Karta Ochildi: ${cardNameUz}!`,
      message: `Tabriklaymiz! ${unlockedCardPayload.level}-Darajali (${rarityLabelUz}) "${cardNameUz}" kartasi to'liq rangga kirdi va kolleksiyangizga qo'shildi!`,
      type: 'victory'
    });
    flushCardStorage();
    flushCardStateToServer(true);
  } else if (didUpdate) {
    flushCardStateToServer(false);
  }

  return unlockedCardPayload;
}

/**
 * Execute 25-Card Mystery Grid Pick:
 * 1. Calls backend `pickMysteryCard(telegramId, slotIndex)`.
 * 2. Unlocks the chosen card and increments its star rating (1 star per copy).
 * 3. Returns chosen card, full 25 slots layout for all-cards reveal, and gold jackpot reward.
 */
export async function executeCardPick(slotIndex = 0) {
  let response = null;
  const tgUser = getTelegramUser();

  if (tgUser && tgUser.telegram_id) {
    try {
      response = await pickMysteryCard(tgUser.telegram_id, slotIndex);
    } catch (e) {
      console.warn("pickMysteryCard API fallback to local:", e);
    }
  }

  // 1. Authoritative server response handling
  if (response) {
    if (response.success) {
      cardState.update(s => {
        const updated = {
          ...s,
          unlockedCardIds: Array.from(new Set([...(response.unlocked_card_ids || []), ...(s.unlockedCardIds || [])])),
          cardStars: response.card_stars || s.cardStars,
          cardCounts: response.card_counts || s.cardCounts,
          cardTapCountdown: response.card_tap_countdown !== undefined ? response.card_tap_countdown : s.cardTapCountdown,
          cardPicksAvailable: response.card_picks_available !== undefined ? response.card_picks_available : Math.max(0, (s.cardPicksAvailable || 1) - 1),
          goldCardWon: response.gold_card_won || s.goldCardWon,
          isVip: response.grand_prize?.vip_granted ? true : s.isVip,
          lastUpdate: Date.now()
        };
        persistCardState(updated, true);
        return updated;
      });

      if (response.is_gold_jackpot && typeof window !== 'undefined') {
        window.dispatchEvent(new CustomEvent('fx_add_coins', { detail: { amount: 50000 } }));
      }

      return response;
    } else {
      // Server rejected pick (e.g., 0 picks available)
      return response;
    }
  }

  // 2. Offline / Local simulation fallback (only if local picks exist or >= 1000 coins)
  const s = get(cardState);
  let localCoins = 0;
  if (typeof window !== 'undefined') {
    try {
      const rawCoins = localStorage.getItem('fx_tdm_coins_state_v2');
      if (rawCoins) {
        const parsedCoins = JSON.parse(rawCoins);
        localCoins = Math.max(0, Number(parsedCoins.coins) || 0);
      }
    } catch (_) {}
  }

  const currentLocalPicks = Math.max(
    Number(s.cardPicksAvailable || 0),
    Number(s.card_picks_available || 0)
  );

  if (currentLocalPicks <= 0) {
    const countdown = s.cardTapCountdown || (localCoins > 0 ? (1000 - (localCoins % 1000)) : 1000);
    return {
      success: false,
      slot_index: slotIndex,
      message: `Karta ochish uchun tayyor tanlash imkoni kerak! Sizda hozir 0 ta imkoniyat bor. Har 1,000 coin to'plaganingizda yangi imkoniyat beriladi (keyingisiga ${countdown} coin qoldi).`
    };
  }
  const allCards = getAllCards().slice(0, TOTAL_CARDS);
  const shuffled = [...allCards].sort(() => Math.random() - 0.5);
  const pickedCardRaw = shuffled[Math.max(0, Math.min(24, slotIndex))] || allCards[0];
  const cid = pickedCardRaw.id;
  const cidStr = String(cid);

  let newCount = 1;
  const isGold = (cid === 20 || pickedCardRaw.rarity === 'gold');

  cardState.update(s => {
    const counts = { ...(s.cardCounts || {}) };
    const stars = { ...(s.cardStars || {}) };
    const unlockedIds = [...(s.unlockedCardIds || [])];

    newCount = (counts[cidStr] || 0) + 1;
    counts[cidStr] = newCount;
    stars[cidStr] = newCount;

    if (!unlockedIds.includes(cid)) {
      unlockedIds.push(cid);
    }

    const updated = {
      ...s,
      unlockedCardIds: unlockedIds,
      cardCounts: counts,
      cardStars: stars,
      cardPicksAvailable: Math.max(0, (s.cardPicksAvailable || 1) - 1),
      goldCardWon: isGold || s.goldCardWon,
      isVip: isGold ? true : s.isVip,
      lastUpdate: Date.now()
    };
    persistCardState(updated, true);
    return updated;
  });

  if (isGold && typeof window !== 'undefined') {
    window.dispatchEvent(new CustomEvent('fx_add_coins', { detail: { amount: 50000 } }));
  }

  const allSlots = shuffled.map((c, i) => ({
    slot_index: i,
    id: c.id,
    code: c.code || `FX-${String(c.id).padStart(2, '0')}`,
    rarity: c.rarity || 'standard',
    name: c.name,
    subtitle: c.subtitle,
    weaponTag: c.weaponTag || '',
    image: c.image || `/images/cards/card_${String(c.id).padStart(2, '0')}.png`,
    stats: c.stats || { atk: 95, def: 90, spd: 90 }
  }));

  const localRes = {
    success: true,
    slot_index: slotIndex,
    picked_card: {
      ...pickedCardRaw,
      stars: newCount,
      count: newCount,
      is_new: (newCount === 1)
    },
    all_slots: allSlots,
    is_gold_jackpot: isGold,
    grand_prize: isGold ? {
      reward_type: 'gold_card_jackpot',
      reward_coins: 50000,
      vip_granted: true,
      title: 'OLTIN GOLD KARTA JACKPOT!',
      description: "Tabriklaymiz! Siz asosiy Gold Kartani (SHADOW AHR1) topdingiz va 50,000 FX Coin + VIP maqomini qo'lga kiritdingiz!"
    } : null,
    card_tap_countdown: 1000,
    card_picks_available: 0,
    unlocked_card_ids: get(unlockedCardIds),
    card_stars: get(cardState).cardStars,
    card_counts: get(cardState).cardCounts,
    gold_card_won: isGold,
    message: `Karta muvaffaqiyatli tanlandi! (${newCount}-yulduz)`
  };

  flushCardStateToServer(true);
  return localRes;
}

/**
 * Buy card picks directly by spending 1,000 FX Coins per pick.
 */
export async function buyCardPicksWithCoins(count = 1) {
  const tgUser = getTelegramUser();
  if (!tgUser || !tgUser.telegram_id) {
    return { success: false, message: "Foydalanuvchi ma'lumotlari topilmadi" };
  }
  const res = await buyCardPicks(tgUser.telegram_id, count);
  if (res && res.success) {
    cardState.update(s => {
      const updated = {
        ...s,
        cardPicksAvailable: res.card_picks_available,
        lastUpdate: Date.now()
      };
      persistCardState(updated, true);
      return updated;
    });
  }
  return res;
}

