import { writable, derived } from 'svelte/store';
import { getCoinState, submitTapBatch, useEnergyRefill, syncCoins } from '../api/coins';
import { getTelegramUser } from '../api/client';
import { addNotification } from './notificationStore';
import { advanceActiveCardTap } from './cardStore';

const STORAGE_COIN_KEY = 'fx_tdm_coins_state_v1';
const MAX_ENERGY = 3000;
const RECHARGE_RATE_PER_SEC = 3000 / 21600; // ~0.1389/s (1 energy per 7.2s = 3000 in exactly 6 hours)
const DAILY_CAP = 12000;

function getTodayStr() {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}

function loadInitialState() {
  const defaultState = {
    coins: 0, // Clean start: 0 FX Coins for all new users
    energy: MAX_ENERGY,
    maxEnergy: MAX_ENERGY,
    rechargeRate: RECHARGE_RATE_PER_SEC,
    dailyTaps: 0,
    dailyCap: DAILY_CAP,
    refillsRemaining: 2,
    lastUpdate: Date.now(),
    todayDate: getTodayStr()
  };

  if (typeof window === 'undefined') return defaultState;
  try {
    const raw = localStorage.getItem(STORAGE_COIN_KEY);
    if (raw) {
      const parsed = JSON.parse(raw);
      const today = getTodayStr();

      // Reset daily stats if it's a new day
      if (parsed.todayDate !== today) {
        parsed.dailyTaps = 0;
        parsed.refillsRemaining = 2;
        parsed.todayDate = today;
      }

      // Offline passive energy recovery calculation
      const elapsedSeconds = Math.max(0, (Date.now() - (parsed.lastUpdate || Date.now())) / 1000);
      const recovered = Math.floor(elapsedSeconds * RECHARGE_RATE_PER_SEC);
      parsed.energy = Math.min(MAX_ENERGY, (parsed.energy || 0) + recovered);
      parsed.lastUpdate = Date.now();

      return { ...defaultState, ...parsed };
    }
  } catch (e) {
    console.warn("Could not load coin state from localStorage:", e);
  }
  return defaultState;
}

let storagePersistTimeout = null;
let latestStateToPersist = null;

function persistStateNow(state) {
  if (typeof window !== 'undefined' && state) {
    try {
      localStorage.setItem(STORAGE_COIN_KEY, JSON.stringify({
        ...state,
        lastUpdate: Date.now()
      }));
    } catch (e) {
      console.warn("Could not persist coin state:", e);
    }
  }
}

/**
 * Flush any pending debounced coin state to localStorage immediately.
 */
export function flushCoinStorage() {
  if (storagePersistTimeout) {
    clearTimeout(storagePersistTimeout);
    storagePersistTimeout = null;
  }
  if (latestStateToPersist) {
    persistStateNow(latestStateToPersist);
    latestStateToPersist = null;
  }
}

/**
 * Persist state to localStorage with debouncing for rapid tapping (800ms)
 * while immediate writes can be forced for sync/refill events.
 */
export function persistState(state, immediate = false) {
  latestStateToPersist = state;
  if (immediate) {
    flushCoinStorage();
    return;
  }
  if (!storagePersistTimeout) {
    storagePersistTimeout = setTimeout(() => {
      flushCoinStorage();
    }, 800);
  }
}

// Stores
export const coinState = writable(loadInitialState());

export const coinsBalance = derived(coinState, $s => $s.coins);
export const currentEnergy = derived(coinState, $s => Math.floor($s.energy));
export const maxEnergyStore = derived(coinState, $s => $s.maxEnergy);
export const dailyTapsCount = derived(coinState, $s => $s.dailyTaps);
export const dailyCapStore = derived(coinState, $s => $s.dailyCap);
export const refillsLeft = derived(coinState, $s => $s.refillsRemaining);

// Debounced batch buffer
let pendingBatchTaps = 0;
let flushTimeout = null;
let lastTapTimestamp = 0;

// Auto-recharge loop (smooth 100ms ticks = +0.3 energy)
if (typeof window !== 'undefined') {
  setInterval(() => {
    coinState.update(s => {
      if (s.energy < s.maxEnergy) {
        const nextEnergy = Math.min(s.maxEnergy, s.energy + (s.rechargeRate * 0.1));
        const updated = { ...s, energy: nextEnergy };
        return updated;
      }
      return s;
    });
  }, 100);

  // Periodically save state
  setInterval(() => {
    coinState.update(s => {
      persistState(s, false);
      return s;
    });
  }, 5000);

  // Unload event listeners to guarantee state persistence on page close / app exit
  window.addEventListener('beforeunload', () => {
    flushCoinStorage();
  });
  window.addEventListener('pagehide', () => {
    flushCoinStorage();
  });
}

/**
 * Initialize coin store with authoritative server data
 */
export async function initCoinStore() {
  try {
    const tgUser = getTelegramUser();
    if (tgUser && tgUser.telegram_id) {
      const serverState = await getCoinState(tgUser.telegram_id);
      if (serverState) {
        coinState.update(s => {
          const serverCoins = Number(serverState.coins) || 0;
          // Server is authoritative source of truth.
          // Account for pending local taps in flight
          const finalCoins = serverCoins + (pendingBatchTaps > 0 ? pendingBatchTaps : 0);

          const updated = {
            ...s,
            coins: finalCoins,
            energy: serverState.energy !== undefined ? serverState.energy : s.energy,
            maxEnergy: serverState.max_energy || MAX_ENERGY,
            dailyTaps: serverState.daily_taps_count !== undefined ? serverState.daily_taps_count : s.dailyTaps,
            dailyCap: serverState.daily_cap || DAILY_CAP,
            refillsRemaining: serverState.daily_refills_left !== undefined ? serverState.daily_refills_left : s.refillsRemaining,
            lastUpdate: Date.now()
          };
          persistState(updated, true);
          return updated;
        });

        // Flush any pending taps to keep backend immediately in sync
        if (pendingBatchTaps > 0) {
          flushPendingTaps();
        }
      }
    }
  } catch (err) {
    console.warn("Backend coin state fetch fallback to local:", err);
  }
}

/**
 * Flush pending taps batch to the server
 */
export async function flushPendingTaps() {
  if (flushTimeout) {
    clearTimeout(flushTimeout);
    flushTimeout = null;
  }

  // Ensure local storage is also flushed synchronously
  flushCoinStorage();

  if (pendingBatchTaps <= 0) return;

  const tapsToSync = pendingBatchTaps;
  pendingBatchTaps = 0;

  try {
    const tgUser = getTelegramUser();
    if (tgUser && tgUser.telegram_id) {
      const res = await submitTapBatch(tgUser.telegram_id, tapsToSync);
      if (res && res.success) {
        coinState.update(s => {
          const updated = {
            ...s,
            coins: res.coins,
            energy: res.energy,
            dailyTaps: res.daily_taps_count,
            refillsRemaining: res.daily_refills_left !== undefined ? res.daily_refills_left : s.refillsRemaining,
            lastUpdate: Date.now()
          };
          persistState(updated, true);
          return updated;
        });
      }
    }
  } catch (err) {
    console.warn("Failed to sync tap batch to backend, preserved locally:", err);
  }
}

/**
 * Tap coin action with single-touch & rate limiting
 */
export function tapCoin() {
  const now = Date.now();
  // Throttle: minimum 55ms between consecutive taps
  if (now - lastTapTimestamp < 55) {
    return { success: false, reason: 'rate_limited' };
  }
  lastTapTimestamp = now;

  let result = { success: false, reason: '' };

  coinState.update(s => {
    if (s.energy < 1) {
      result = { success: false, reason: 'no_energy' };
      return s;
    }
    if (s.dailyTaps >= s.dailyCap) {
      result = { success: false, reason: 'daily_cap' };
      return s;
    }

    const nextCoins = s.coins + 1;
    const nextEnergy = Math.max(0, s.energy - 1);
    const nextDailyTaps = s.dailyTaps + 1;

    pendingBatchTaps += 1;
    result = {
      success: true,
      coins: nextCoins,
      energy: Math.floor(nextEnergy)
    };

    const updated = {
      ...s,
      coins: nextCoins,
      energy: nextEnergy,
      dailyTaps: nextDailyTaps
    };

    // Debounced localStorage persist (800ms) - preserves 60 FPS without disk I/O lock
    persistState(updated, false);
    return updated;
  });

  // Schedule or trigger debounced server sync & advance active card progress
  if (result.success) {
    advanceActiveCardTap(1);
    if (pendingBatchTaps >= 30) {
      flushPendingTaps();
    } else {
      if (flushTimeout) clearTimeout(flushTimeout);
      flushTimeout = setTimeout(flushPendingTaps, 2500);
    }
  }

  return result;
}

/**
 * Instantly refill energy using daily booster
 */
export async function refillEnergy() {
  let canRefill = false;
  coinState.update(s => {
    if (s.refillsRemaining > 0) {
      canRefill = true;
      const updated = {
        ...s,
        energy: s.maxEnergy,
        refillsRemaining: s.refillsRemaining - 1,
        lastUpdate: Date.now()
      };
      persistState(updated, true);
      return updated;
    }
    return s;
  });

  if (!canRefill) {
    return { success: false, message: "Bugungi to'liq quvvat limitlari tugagan!" };
  }

  // Background sync with server
  try {
    const tgUser = getTelegramUser();
    if (tgUser && tgUser.telegram_id) {
      await useEnergyRefill(tgUser.telegram_id);
    }
  } catch (e) {
    console.warn("Backend refill notice:", e);
  }

  return { success: true, message: "Energiyangiz 100% to'ldirildi!" };
}

/**
 * Instantly set energy to maximum 3000 (e.g. from To'liq Quvvat Booster reward)
 */
export function setFullEnergy() {
  coinState.update(s => {
    const updated = {
      ...s,
      energy: s.maxEnergy,
      lastUpdate: Date.now()
    };
    persistState(updated, true);
    return updated;
  });
}

/**
 * Add coins directly to balance (e.g. from Lucky Wheel rewards or gifts)
 */
export function addCoins(amount, reason = 'reward') {
  const delta = Number(amount) || 0;
  if (delta <= 0) return;
  coinState.update(s => {
    const nextCoins = (s.coins || 0) + delta;
    const updated = { ...s, coins: nextCoins };
    persistState(updated, true);
    return updated;
  });

  // Reconcile balance with server authoritatively (avoids 403 admin endpoint errors)
  try {
    const tgUser = getTelegramUser();
    if (tgUser && tgUser.telegram_id && !tgUser.is_mock) {
      syncCoins(tgUser.telegram_id, delta).catch(e => {
        console.debug('Background coin balance sync notice:', e);
      });
    }
  } catch (_) {}
}

/**
 * Deduct coins directly from balance (e.g. for card picks or purchases)
 */
export function deductCoins(amount, reason = 'card_pick') {
  const delta = Number(amount) || 0;
  if (delta <= 0) return;
  coinState.update(s => {
    const nextCoins = Math.max(0, (s.coins || 0) - delta);
    const updated = { ...s, coins: nextCoins };
    persistState(updated, true);
    return updated;
  });
}

// Global listener for special card rewards & deductions
if (typeof window !== 'undefined') {
  window.addEventListener('fx_add_coins', (e) => {
    if (e.detail && e.detail.amount) {
      addCoins(e.detail.amount);
    }
  });
  window.addEventListener('fx_deduct_coins', (e) => {
    if (e.detail && e.detail.amount) {
      deductCoins(e.detail.amount);
    }
  });
}

