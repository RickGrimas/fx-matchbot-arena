import { writable, derived } from 'svelte/store';
import { apiClient } from '../api/client';
import { currentUser } from './userStore';
import { addCoins, refillEnergy, setFullEnergy } from './coinStore';
import { addCardPicks } from './cardStore';
import { addNotification } from './notificationStore';
import { 
  addBooster, 
  addShield, 
  addVipToInventory, 
  addCouponToInventory, 
  addToInventory 
} from './perksStore';

const STORAGE_STATE_KEY = 'fx_tdm_spin_state';
const STORAGE_HISTORY_KEY = 'fx_tdm_spin_history';

// Active sub-tab state ('spin' | 'tapper' | 'cards' | 'missions')
export const activeSpinSubView = writable('spin');

// Persistent User Spin Inventory (UC vouchers, VIP tickets, boosters, items)
export const userSpinRewards = writable({
  loading: false,
  items: [],
  count: 0,
  pubgId: null,
  hasPubgId: false,
  error: null
});

export async function fetchUserSpinRewards() {
  userSpinRewards.update(s => ({ ...s, loading: true, error: null }));
  try {
    const res = await apiClient.get('/spin/my-rewards');
    if (res.data && res.data.success) {
      userSpinRewards.set({
        loading: false,
        items: res.data.items || [],
        count: res.data.count || 0,
        pubgId: res.data.pubg_id || null,
        hasPubgId: !!res.data.has_pubg_id,
        error: null
      });
      return res.data;
    }
  } catch (err) {
    console.warn("Failed to fetch user spin rewards:", err);
    userSpinRewards.update(s => ({
      ...s,
      loading: false,
      error: err.response?.data?.detail || "Sovrinlarni yuklab bo'lmadi"
    }));
  }
}

// 15 ta PUBG Sovg'alari ro'yxati (10 Oddiy + 5 Yuqori, 2:1 Interleaved tartib)
export const REWARDS = [
  // Slot 1: Normal (+100 FX Tangasi)
  {
    id: 1,
    name: "+100 FX Tangasi",
    shortName: "+100 FXC",
    tier: "normal",
    isHigh: false,
    rarity: "rare",
    rarityLabel: "NOYOB",
    color: "#00f0ff",
    bgGradient: "linear-gradient(135deg, #00f0ff, #0284c7)",
    icon: "toll",
    chance: 6.0,
    type: "coins",
    value: 100,
    description: "FX Coin hisobingizga 100 FXC tangasi qo'shildi! Karta ochish va o'yinlar uchun ishlating."
  },
  // Slot 2: Normal (1x Karta Ochish Imkoni)
  {
    id: 2,
    name: "1x Karta Ochish Imkoni",
    shortName: "1x Karta",
    tier: "normal",
    isHigh: false,
    rarity: "rare",
    rarityLabel: "NOYOB",
    color: "#c084fc",
    bgGradient: "linear-gradient(135deg, #a855f7, #6b21a8)",
    icon: "style",
    chance: 9.0,
    type: "card_pick",
    value: 1,
    description: "25-talik sirli PUBG kartalari uchun 1 ta bepul ochish imkoniyati berildi!"
  },
  // Slot 3: HIGH #1 (60 UC)
  {
    id: 3,
    name: "60 UC Vauchyer",
    shortName: "60 UC",
    tier: "high",
    isHigh: true,
    rarity: "legendary",
    rarityLabel: "AFSONAVIY",
    color: "#ffd700",
    bgGradient: "linear-gradient(135deg, #ffd700, #b45309)",
    icon: "monetization_on",
    chance: 1.5,
    type: "uc",
    value: 60,
    description: "PUBG Mobile hisobingizga to'g'ridan-to'g'ri 60 UC sovg'asi! ID raqamingizga yuboriladi."
  },
  // Slot 4: Normal (+300 FX Tangasi)
  {
    id: 4,
    name: "+300 FX Tangasi",
    shortName: "+300 FXC",
    tier: "normal",
    isHigh: false,
    rarity: "rare",
    rarityLabel: "NOYOB",
    color: "#00f0ff",
    bgGradient: "linear-gradient(135deg, #00f0ff, #0284c7)",
    icon: "toll",
    chance: 8.0,
    type: "coins",
    value: 300,
    description: "FX Coin hisobingizga 300 FXC tangasi qo'shildi! Karta ochish va o'yinlar uchun ishlating."
  },
  // Slot 5: Normal (To'liq Quvvat Booster)
  {
    id: 5,
    name: "To'liq Quvvat Booster",
    shortName: "To'liq Quvvat",
    tier: "normal",
    isHigh: false,
    rarity: "rare",
    rarityLabel: "NOYOB",
    color: "#22c55e",
    bgGradient: "linear-gradient(135deg, #22c55e, #15803d)",
    icon: "bolt",
    chance: 7.0,
    type: "energy_refill",
    value: 1,
    description: "Tangani bosish quvvati bir zumda 100% (3000 energiya) ga to'ldirildi!"
  },
  // Slot 6: HIGH #2 (30 UC)
  {
    id: 6,
    name: "30 UC Vauchyer",
    shortName: "30 UC",
    tier: "high",
    isHigh: true,
    rarity: "epic",
    rarityLabel: "EPIK",
    color: "#f59e0b",
    bgGradient: "linear-gradient(135deg, #f59e0b, #b45309)",
    icon: "monetization_on",
    chance: 4.0,
    type: "uc",
    value: 30,
    description: "PUBG Mobile hisobingizga to'g'ridan-to'g'ri 30 UC sovg'asi! ID raqamingizga yuboriladi."
  },
  // Slot 7: Normal (+250 FX Tangasi)
  {
    id: 7,
    name: "+250 FX Tangasi",
    shortName: "+250 FXC",
    tier: "normal",
    isHigh: false,
    rarity: "rare",
    rarityLabel: "NOYOB",
    color: "#00f0ff",
    bgGradient: "linear-gradient(135deg, #00f0ff, #0284c7)",
    icon: "toll",
    chance: 8.0,
    type: "coins",
    value: 250,
    description: "FX Coin hisobingizga 250 FXC tangasi qo'shildi! Karta ochish va o'yinlar uchun ishlating."
  },
  // Slot 8: Normal (Classic Crate Kupon)
  {
    id: 8,
    name: "Classic Crate Kupon",
    shortName: "Kupon",
    tier: "normal",
    isHigh: false,
    rarity: "rare",
    rarityLabel: "NOYOB",
    color: "#fb923c",
    bgGradient: "linear-gradient(135deg, #f97316, #c2410c)",
    icon: "inventory_2",
    chance: 6.0,
    type: "coupon",
    value: 1,
    description: "PUBG Mobile Classic Crate sandig'ini ochish uchun maxsus promo-kupon."
  },
  // Slot 9: HIGH #3 (Secret Airdrop)
  {
    id: 9,
    name: "Secret Airdrop Sandig'i",
    shortName: "Airdrop",
    tier: "high",
    isHigh: true,
    rarity: "mythic",
    rarityLabel: "MIFIK",
    color: "#ff0055",
    bgGradient: "linear-gradient(135deg, #ff0055, #ffd700)",
    icon: "package_2",
    chance: 1.0,
    type: "crate",
    value: "super_crate",
    description: "PUBG Airdrop maxfiy sandig'i! Super sovg'a: Profilingizga 120 UC va maxsus sovrin beriladi!"
  },
  // Slot 10: Normal (+50 FX Tangasi)
  {
    id: 10,
    name: "+50 FX Tangasi",
    shortName: "+50 FXC",
    tier: "normal",
    isHigh: false,
    rarity: "common",
    rarityLabel: "ODDIY",
    color: "#94a3b8",
    bgGradient: "linear-gradient(135deg, #64748b, #334155)",
    icon: "toll",
    chance: 14.0,
    type: "coins",
    value: 50,
    description: "FX Coin hisobingizga +50 FXC tangasi qo'shildi!"
  },
  // Slot 11: Normal (+500 FX Tangasi)
  {
    id: 11,
    name: "+500 FX Tangasi",
    shortName: "+500 FXC",
    tier: "normal",
    isHigh: false,
    rarity: "rare",
    rarityLabel: "NOYOB",
    color: "#00f0ff",
    bgGradient: "linear-gradient(135deg, #00f0ff, #0284c7)",
    icon: "toll",
    chance: 7.0,
    type: "coins",
    value: 500,
    description: "FX Coin hisobingizga 500 FXC tangasi qo'shildi! Karta ochish va o'yinlar uchun ishlating."
  },
  // Slot 12: HIGH #4 (2x Karta Ochish Imkoni)
  {
    id: 12,
    name: "2x Karta Ochish Imkoni",
    shortName: "2x Karta",
    tier: "high",
    isHigh: true,
    rarity: "mythic",
    rarityLabel: "MIFIK",
    color: "#ff0055",
    bgGradient: "linear-gradient(135deg, #ff0055, #f43f5e)",
    icon: "style",
    chance: 1.0,
    type: "card_pick",
    value: 2,
    description: "25-talik sirli PUBG kartalari uchun 2 ta bepul ochish imkoniyati berildi!"
  },
  // Slot 13: Normal (+1 Qo'shimcha Urinish)
  {
    id: 13,
    name: "+1 Qo'shimcha Urinish",
    shortName: "+1 Omad",
    tier: "normal",
    isHigh: false,
    rarity: "rare",
    rarityLabel: "NOYOB",
    color: "#34d399",
    bgGradient: "linear-gradient(135deg, #10b981, #065f46)",
    icon: "replay",
    chance: 10.0,
    type: "spin",
    value: 1,
    description: "Omad sizga kulib boqdi! Barabanni yana 1 marotaba bepul aylantirish imkoni berildi."
  },
  // Slot 14: Normal (+750 FX Tangasi)
  {
    id: 14,
    name: "+750 FX Tangasi",
    shortName: "+750 FXC",
    tier: "normal",
    isHigh: false,
    rarity: "epic",
    rarityLabel: "EPIK",
    color: "#fbbf24",
    bgGradient: "linear-gradient(135deg, #f59e0b, #78350f)",
    icon: "toll",
    chance: 4.0,
    type: "coins",
    value: 750,
    description: "Katta sovrin: hisobingizga to'liq +750 FXC tangasi qo'shildi!"
  },
  // Slot 15: HIGH #5 (Premium Crate Kupon)
  {
    id: 15,
    name: "Premium Crate Kupon",
    shortName: "Prem Kupon",
    tier: "high",
    isHigh: true,
    rarity: "epic",
    rarityLabel: "EPIK",
    color: "#d946ef",
    bgGradient: "linear-gradient(135deg, #d946ef, #86198f)",
    icon: "redeem",
    chance: 4.0,
    type: "coupon",
    value: 1,
    description: "PUBG Mobile Premium Crate sandig'ini ochish uchun maxsus rasmiy promo-kod."
  }
];

// Initial demo history
const DEFAULT_HISTORY = [
  {
    id: 101,
    rewardId: 4,
    name: "+300 FX Tangasi",
    rarity: "rare",
    rarityLabel: "NOYOB",
    color: "#38bdf8",
    icon: "trending_up",
    timestamp: "Bugun, 15:20",
    status: "Hisobga qo'shildi"
  },
  {
    id: 102,
    rewardId: 14,
    name: "+500 FX Tangasi",
    rarity: "rare",
    rarityLabel: "NOYOB",
    color: "#00f0ff",
    icon: "toll",
    timestamp: "Bugun, 14:10",
    status: "Hisobga qo'shildi"
  },
  {
    id: 103,
    rewardId: 10,
    name: "Classic Crate Kupon",
    rarity: "rare",
    rarityLabel: "NOYOB",
    color: "#fb923c",
    icon: "inventory_2",
    timestamp: "15 Sentabr, 14:10",
    status: "Kupon berildi"
  }
];

function getTodayString() {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}

function loadState() {
  const today = getTodayString();
  if (typeof window === 'undefined') {
    return { lastDate: today, freeSpinsLeft: 3, bonusSpins: 0, spinsRemaining: 3, totalSpinsToday: 0 };
  }
  try {
    const raw = localStorage.getItem(STORAGE_STATE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw);
      if (parsed.lastDate === today) {
        // Bonus spins MUST come authoritatively from server, never trusted blindly from stale cache
        const freeLeft = typeof parsed.freeSpinsLeft === 'number' ? Math.min(3, Math.max(0, parsed.freeSpinsLeft)) : 3;
        return {
          lastDate: today,
          freeSpinsLeft: freeLeft,
          bonusSpins: 0, // Zero out stale cache until server confirms
          spinsRemaining: freeLeft,
          totalSpinsToday: parsed.totalSpinsToday || 0
        };
      }
    }
  } catch (e) {
    console.warn("Could not load spin state:", e);
  }
  // New day or first time -> Standard 3 daily free spins
  const newState = { lastDate: today, freeSpinsLeft: 3, bonusSpins: 0, spinsRemaining: 3, totalSpinsToday: 0 };
  saveState(newState);
  return newState;
}

function saveState(state) {
  if (typeof window !== 'undefined') {
    try {
      localStorage.setItem(STORAGE_STATE_KEY, JSON.stringify(state));
    } catch (e) {
      console.warn("Could not save spin state:", e);
    }
  }
}

function loadHistory() {
  if (typeof window === 'undefined') return DEFAULT_HISTORY;
  try {
    const raw = localStorage.getItem(STORAGE_HISTORY_KEY);
    if (raw) {
      const parsed = JSON.parse(raw);
      if (Array.isArray(parsed)) return parsed;
    }
  } catch (e) {
    console.warn("Could not load spin history:", e);
  }
  saveHistory(DEFAULT_HISTORY);
  return DEFAULT_HISTORY;
}

function saveHistory(history) {
  if (typeof window !== 'undefined') {
    try {
      localStorage.setItem(STORAGE_HISTORY_KEY, JSON.stringify(history));
    } catch (e) {
      console.warn("Could not save spin history:", e);
    }
  }
}

// Stores
export const spinState = writable(loadState());
export const spinHistory = writable(loadHistory());
export const spinsRemaining = derived(spinState, $s => $s.spinsRemaining ?? (($s.freeSpinsLeft || 0) + ($s.bonusSpins || 0)));
export const freeSpinsLeft = derived(spinState, $s => $s.freeSpinsLeft ?? Math.min(3, $s.spinsRemaining || 0));
export const bonusSpins = derived(spinState, $s => $s.bonusSpins ?? Math.max(0, ($s.spinsRemaining || 0) - ($s.freeSpinsLeft || 0)));
export const isSpinning = writable(false);

// Automatically sync spin state directly whenever currentUser loads or updates from backend
if (typeof window !== 'undefined') {
  currentUser.subscribe((user) => {
    if (user && (typeof user.daily_spins_count === 'number' || typeof user.bonus_spins === 'number')) {
      const today = getTodayString();
      const used = user.daily_spins_count || 0;
      const freeLeft = Math.max(0, 3 - used);
      const bonus = user.bonus_spins || 0;
      const total = freeLeft + bonus;
      const updated = {
        lastDate: today,
        freeSpinsLeft: freeLeft,
        bonusSpins: bonus,
        spinsRemaining: total,
        totalSpinsToday: used
      };
      saveState(updated);
      spinState.set(updated);
    }
  });
}

/**
 * Live sync with server backend to fetch real daily spins and bonus spins balance
 */
export async function syncSpinStatus() {
  try {
    const res = await apiClient.get('/spin/status');
    if (res.data && res.data.success) {
      const data = res.data;
      const today = getTodayString();
      const updated = {
        lastDate: today,
        freeSpinsLeft: data.free_spins_left ?? 0,
        bonusSpins: data.bonus_spins ?? 0,
        spinsRemaining: data.total_spins_available ?? ((data.free_spins_left ?? 0) + (data.bonus_spins ?? 0)),
        totalSpinsToday: data.daily_spins_used ?? 0
      };
      saveState(updated);
      spinState.set(updated);
      return updated;
    }
  } catch (err) {
    console.warn("Could not sync spin status with server:", err);
  }
  return null;
}

/**
 * Open or redeem an available inventory item (Crate, Airdrop, Ticket, Booster)
 */
export async function useSpinInventoryItem(itemId) {
  try {
    const res = await apiClient.post(`/spin/use-item/${itemId}`);
    if (res.data && res.data.success) {
      await fetchUserSpinRewards();
      if (res.data.reward_coins && res.data.reward_coins > 0) {
        addCoins(res.data.reward_coins);
      }
      if (res.data.reward_spins && res.data.reward_spins > 0) {
        await syncSpinStatus();
      }
      if (res.data.reward_picks && res.data.reward_picks > 0) {
        addCardPicks(res.data.reward_picks);
      }
      if (res.data.energy_refilled) {
        setFullEnergy();
      }
      addNotification({
        type: 'success',
        title: "Sovrin ishlatildi",
        message: res.data.message
      });
      return res.data;
    }
    return null;
  } catch (err) {
    const errMsg = err.response?.data?.detail || "Sovrinni ishlatib bo'lmadi";
    addNotification({
      type: 'error',
      title: "Xatolik",
      message: errMsg
    });
    throw err;
  }
}

// Dynamic 15 Active Wheel Sectors synchronized with Super Admin backend
export const activeWheelSectors = writable([...REWARDS]);

/**
 * Compute tactical short label (<= 12 chars) for wheel sectors dynamically
 */
export function computeShortLabel(item) {
  if (!item) return '';
  const title = (item.title || item.name || '').trim();
  const rType = (item.reward_type || item.type || '').toLowerCase().trim();
  const amt = Number(item.amount !== undefined ? item.amount : item.value) || 0;

  if (rType === 'coin' || rType === 'coins' || title.toLowerCase().includes('tangasi') || title.toLowerCase().includes('fxc')) {
    const val = amt > 0 ? amt : (parseInt(title.replace(/\D+/g, ''), 10) || 100);
    return `+${val} FXC`;
  }
  if (rType === 'uc' || title.toLowerCase().includes('uc')) {
    const ucVal = amt > 0 ? amt : (parseInt(title.replace(/\D+/g, ''), 10) || 30);
    return `${ucVal} UC`;
  }
  if (rType === 'card_pick' || rType === 'pick' || rType === 'card' || title.toLowerCase().includes('karta')) {
    const pVal = amt > 0 ? amt : (parseInt(title.replace(/\D+/g, ''), 10) || 1);
    return `${pVal}x Karta`;
  }
  if (rType === 'energy_refill' || rType === 'energy' || title.toLowerCase().includes('quvvat') || title.toLowerCase().includes('booster')) {
    return "To'liq Quvvat";
  }
  if (rType === 'spin' || rType === 'spins' || title.toLowerCase().includes('omad') || title.toLowerCase().includes('urinish')) {
    const sVal = amt > 0 ? amt : (parseInt(title.replace(/\D+/g, ''), 10) || 1);
    return `+${sVal} Omad`;
  }

  const tLower = title.toLowerCase();
  if (tLower.includes('airdrop')) return 'Airdrop';
  if (tLower.includes('premium')) return 'Prem Kupon';
  if (tLower.includes('classic') || tLower.includes('kupon')) return 'Kupon';
  if (tLower.includes('sandiq') || tLower.includes('crate')) return 'Sandiq';

  if (title.length <= 12) {
    return title;
  }
  return title.slice(0, 11).trim();
}

/**
 * Fetch latest 15 live wheel sectors configured by admins from backend
 */
export async function initWheelConfig() {
  try {
    const res = await apiClient.get('/spin/config');
    const data = res.data;
    if (data && Array.isArray(data.sectors) && data.sectors.length === 15) {
        const mapped = data.sectors.map((s, idx) => {
          const defaultRef = REWARDS[idx] || {};
          const isHighSlot = [2, 5, 8, 11, 14].includes(idx); // slots 3, 6, 9, 12, 15
          const resolvedTier = s.tier || defaultRef.tier || (isHighSlot ? 'high' : 'normal');
          const isHigh = resolvedTier === 'high';
          const dynamicShort = computeShortLabel(s);
          return {
            id: s.id || defaultRef.id || (idx + 1),
            name: s.title || defaultRef.name || `Sovg'a #${idx + 1}`,
            shortName: s.shortName || dynamicShort || defaultRef.shortName || s.title || `Sektor #${idx + 1}`,
            tier: resolvedTier,
            isHigh,
            rarity: defaultRef.rarity || (isHigh ? 'legendary' : 'rare'),
            rarityLabel: defaultRef.rarityLabel || (isHigh ? 'AFSONAVIY' : 'NOYOB'),
            color: s.color || defaultRef.color || (isHigh ? '#ffd700' : '#00f0ff'),
            bgGradient: defaultRef.bgGradient || (isHigh ? 'linear-gradient(135deg, #ffd700, #b45309)' : `linear-gradient(135deg, ${s.color || '#00f0ff'}, #080c14)`),
            icon: s.icon || defaultRef.icon || 'gift',
            chance: s.fake_percentage !== undefined ? s.fake_percentage : (defaultRef.chance || (isHigh ? 1.5 : 8.0)),
            type: s.reward_type || defaultRef.type || 'item',
            value: s.amount !== undefined ? s.amount : (defaultRef.value || 1),
            description: defaultRef.description || `${s.title} - Omad barabani yutug'i`
          };
        });
        activeWheelSectors.set(mapped);
        return mapped;
      }
  } catch (e) {
    console.warn("Could not fetch live wheel config from backend:", e);
  }
  return null;
}

/**
 * Weighted random pick of reward
 */
export function pickRandomReward(rewardsList = null) {
  const list = (rewardsList && rewardsList.length > 0) ? rewardsList : REWARDS;
  
  // Strictly filter items with positive weight (zero-probability rewards NEVER drop)
  const validCandidates = [];
  for (let i = 0; i < list.length; i++) {
    const r = list[i];
    const rawWeight = (r.chance !== undefined) ? Number(r.chance) : ((r.probability_weight !== undefined) ? Number(r.probability_weight) : 1);
    if (!isNaN(rawWeight) && rawWeight > 0) {
      validCandidates.push({ reward: r, index: i, weight: rawWeight });
    }
  }

  if (validCandidates.length === 0) {
    const fallbackIdx = Math.min(12, list.length - 1);
    return { reward: list[fallbackIdx], index: fallbackIdx };
  }

  const totalWeight = validCandidates.reduce((sum, c) => sum + c.weight, 0);
  let random = Math.random() * totalWeight;

  for (const c of validCandidates) {
    if (random <= c.weight) {
      return { reward: c.reward, index: c.index };
    }
    random -= c.weight;
  }
  const last = validCandidates[validCandidates.length - 1];
  return { reward: last.reward, index: last.index };
}

/**
 * Calculate target angle for sector index
 * Pointer is at top (-90 deg / 12 o'clock)
 * Sector i spans i*24 to (i+1)*24, center is (i+0.5)*24
 * To align center with top, clockwise rotation is (360 - (i+0.5)*24) % 360
 */
export function calculateRotation(sectorIndex, currentRotation = 0, totalSectors = 15) {
  const sectorsCount = totalSectors || 15;
  const sectorAngle = 360 / sectorsCount;
  
  const targetOffset = (360 - (sectorIndex + 0.5) * sectorAngle) % 360;
  
  // Safe small jitter inside sector (+- 5 degrees, sector is 24 deg wide)
  const jitter = (Math.random() - 0.5) * (sectorAngle * 0.4);
  
  // Add 6 to 8 full spins (2160 - 2880 deg) for dramatic spin effect
  const fullSpins = (6 + Math.floor(Math.random() * 2)) * 360;
  
  // Total target angle preserving cumulative rotation
  const currentMod = currentRotation % 360;
  let angleDiff = targetOffset - currentMod;
  if (angleDiff < 0) angleDiff += 360;
  
  return currentRotation + fullSpins + angleDiff + jitter;
}

/**
 * Execute Spin using Authoritative Backend True RNG
 * (The True Secret Probability Matrix determines what drops; Super Admin Decoy percentages do NOT affect drops)
 */
export async function executeSpin(currentWheelRotation = 0, currentRewards = null) {
  const state = loadState();
  const list = (currentRewards && currentRewards.length > 0) ? currentRewards : REWARDS;

  let chosenIndex = -1;
  let chosenReward = null;

  // 1. Authoritative Backend True RNG Call (Secret Stealth Probability Matrix)
  try {
    const res = await apiClient.post('/spin/play');

    if (res.data && res.data.success && res.data.sector_index !== undefined) {
      const data = res.data;
      chosenIndex = data.sector_index;
      const matched = list[chosenIndex] || REWARDS[chosenIndex] || {};
      const isHigh = Boolean(data.reward?.tier === 'high' || matched?.isHigh || [2, 5, 8, 11, 14].includes(chosenIndex));
      chosenReward = {
        ...matched,
        ...(data.reward || {}),
        name: data.reward?.title || matched?.name || `Sovg'a #${chosenIndex + 1}`,
        shortName: matched?.shortName || (data.reward?.title ? data.reward.title.split(' ')[0] : `Slot #${chosenIndex + 1}`),
        tier: isHigh ? 'high' : 'normal',
        isHigh,
        rarity: matched?.rarity || (isHigh ? 'legendary' : 'rare'),
        rarityLabel: matched?.rarityLabel || (isHigh ? 'AFSONAVIY' : 'NOYOB'),
        color: matched?.color || data.reward?.color || (isHigh ? '#ffd700' : '#00f0ff'),
        icon: matched?.icon || data.reward?.icon || 'gift',
        value: data.reward?.amount !== undefined ? data.reward.amount : (matched?.value || 1)
      };

      // Sync remaining spins directly from server
      if (data.free_spins_left !== undefined) {
        state.freeSpinsLeft = data.free_spins_left;
        state.bonusSpins = data.bonus_spins || 0;
        state.spinsRemaining = data.total_spins_available ?? (data.free_spins_left + (data.bonus_spins || 0));
      } else {
        state.spinsRemaining = Math.max(0, state.spinsRemaining - 1);
        if (state.freeSpinsLeft > 0) state.freeSpinsLeft--;
        else if (state.bonusSpins > 0) state.bonusSpins--;
      }
      state.totalSpinsToday = (state.totalSpinsToday || 0) + 1;
      saveState(state);
      spinState.set(state);

      if (data.inventory_item && chosenReward) {
        chosenReward.inventoryItem = data.inventory_item;
      }
    }
  } catch (err) {
    const errorMsg = err.response?.data?.detail || "Omad barabanini aylantirish imkoni yo'q";
    // Synchronize live spin state immediately to guarantee accurate UI counter
    syncSpinStatus().catch(() => {});
    return { success: false, error: errorMsg };
  }

  // If backend returned no reward or failed
  if (chosenIndex < 0 || !chosenReward) {
    return { success: false, error: "Omad barabanidan sovg'a tanlab bo'lmadi" };
  }

  const targetRotation = calculateRotation(chosenIndex, currentWheelRotation, list.length);

  return {
    success: true,
    reward: chosenReward,
    sectorIndex: chosenIndex,
    targetRotation,
    spinsRemaining: state.spinsRemaining
  };
}

/**
 * Finalize won prize after wheel stops
 */
export function claimReward(reward) {
  if (!reward) return;

  const now = new Date();
  const timeStr = `${String(now.getHours()).padStart(2, '0')}:${String(now.getMinutes()).padStart(2, '0')}`;
  
  // Handle specific reward types
  if (reward.type === 'coins' && reward.value) {
    addCoins(Number(reward.value));
  } else if (reward.type === 'card_pick') {
    addCardPicks(Number(reward.value) || 1);
  } else if (reward.type === 'energy_refill') {
    refillEnergy();
  } else if (reward.type === 'coupon' || reward.type === 'ticket') {
    addCouponToInventory(reward.value || 1);
    addToInventory({
      type: 'coupon',
      name: reward.name,
      value: reward.value,
      icon: reward.icon,
      color: reward.color,
      status: 'Zahirada'
    });
  } else if (['uc', 'crate', 'item'].includes(reward.type)) {
    addToInventory({
      type: reward.type,
      name: reward.name,
      value: reward.value,
      icon: reward.icon,
      color: reward.color,
      status: 'Moderator ko\'rigida'
    });
  }

  // NOTE: If reward is +1 spin, server ALREADY updated user.bonus_spins
  // in the database during /spin/play and synced to state.spinsRemaining.
  // We do NOT double-add it here.

  // Add to Spin History
  const historyItem = {
    id: Date.now(),
    rewardId: reward.id,
    name: reward.name,
    rarity: reward.rarity,
    rarityLabel: reward.rarityLabel,
    color: reward.color,
    icon: reward.icon,
    timestamp: `Bugun, ${timeStr}`,
    status: (reward.type === 'coins' || reward.type === 'card_pick' || reward.type === 'energy_refill') ? 'Hisobga qo\'shildi' : 'Yutib olindi'
  };

  spinHistory.update(h => {
    const updated = [historyItem, ...h];
    saveHistory(updated);
    return updated;
  });

  // Add Notification to Center
  addNotification({
    title: `🎁 Omad Barabani: ${reward.name}`,
    message: reward.description,
    type: reward.rarity === 'gold' || reward.rarity === 'mythic' || reward.rarity === 'legendary' ? 'victory' : 'system',
    matchId: null,
    ballDelta: reward.type === 'coins' ? `+${reward.value} FXC` : (reward.type === 'card_pick' ? `+${reward.value} Karta` : null)
  });

  // Re-fetch authoritative inventory from server
  fetchUserSpinRewards().catch(() => {});
}

/**
 * Get time left until midnight (00:00:00)
 */
export function getTimeUntilMidnight() {
  const now = new Date();
  const midnight = new Date();
  midnight.setHours(24, 0, 0, 0);
  const diffMs = midnight - now;
  
  const hours = Math.floor(diffMs / (1000 * 60 * 60));
  const minutes = Math.floor((diffMs % (1000 * 60 * 60)) / (1000 * 60));
  const seconds = Math.floor((diffMs % (1000 * 60)) / 1000);

  return {
    hours: String(hours).padStart(2, '0'),
    minutes: String(minutes).padStart(2, '0'),
    seconds: String(seconds).padStart(2, '0'),
    formatted: `${String(hours).padStart(2, '0')}:${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}`
  };
}

/**
 * Add bonus spin tickets to user from missions or events
 */
export function addBonusSpins(amount = 1) {
  if (!amount || amount <= 0) return;
  spinState.update(s => {
    const free = s.freeSpinsLeft ?? Math.min(3, s.spinsRemaining || 0);
    const newBonus = (s.bonusSpins || 0) + amount;
    const updated = {
      ...s,
      freeSpinsLeft: free,
      bonusSpins: newBonus,
      spinsRemaining: free + newBonus
    };
    saveState(updated);
    return updated;
  });
  syncSpinStatus().catch(() => {});
}
