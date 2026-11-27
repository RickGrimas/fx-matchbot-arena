import { writable, get } from 'svelte/store';
import { getLeaderboard } from '../api/users';

const STORAGE_LEADERBOARD_KEY = 'fxtdm_leaderboard_cache_v2';

function loadCachedLeaderboard() {
  if (typeof window === 'undefined') return [];
  try {
    const raw = localStorage.getItem(STORAGE_LEADERBOARD_KEY);
    if (raw) {
      const parsed = JSON.parse(raw);
      if (Array.isArray(parsed) && parsed.length > 0) {
        return parsed;
      }
    }
  } catch (e) {
    console.warn('Failed to load cached leaderboard:', e);
  }
  return [];
}

export const leaderboardPlayers = writable(loadCachedLeaderboard());
export const isLoadingLeaderboard = writable(false);
export const leaderboardError = writable(null);
export const lastUpdatedLeaderboard = writable(null);
export const activeLeaderboardMode = writable('coins'); // 'coins' | 'elo'

let refreshInterval = null;
let isFetchingInProgress = false;

/**
 * Fetch authoritative leaderboard from backend with instant cache update
 */
export async function fetchLeaderboard(limit = 100, type = null, weapon = null) {
  if (isFetchingInProgress) return;
  isFetchingInProgress = true;
  isLoadingLeaderboard.set(true);

  const reqType = type || get(activeLeaderboardMode) || 'coins';

  try {
    const data = await getLeaderboard(limit, null, weapon, reqType);
    if (Array.isArray(data)) {
      leaderboardPlayers.set(data);
      leaderboardError.set(null);
      lastUpdatedLeaderboard.set(Date.now());

      if (typeof window !== 'undefined' && reqType === 'coins') {
        try {
          localStorage.setItem(STORAGE_LEADERBOARD_KEY, JSON.stringify(data));
        } catch (_) {}
      }
    }
  } catch (err) {
    console.warn('fetchLeaderboard error:', err);
    leaderboardError.set(err?.message || "Reyting yuklanishida xatolik");
  } finally {
    isLoadingLeaderboard.set(false);
    isFetchingInProgress = false;
  }
}

/**
 * Switch leaderboard ranking mode ('coins' | 'elo')
 */
export function setLeaderboardMode(mode = 'coins', weapon = null) {
  activeLeaderboardMode.set(mode);
  fetchLeaderboard(100, mode, weapon);
}

/**
 * Start real-time auto-refresh polling while user is actively viewing the Ranks tab
 */
export function startLeaderboardAutoRefresh(intervalMs = 18000) {
  stopLeaderboardAutoRefresh();
  // Fetch immediately
  fetchLeaderboard();
  // Set background polling loop
  if (typeof window !== 'undefined') {
    refreshInterval = setInterval(() => {
      fetchLeaderboard();
    }, intervalMs);
  }
}

/**
 * Stop auto-refresh polling when user switches away to other tabs to save battery and network
 */
export function stopLeaderboardAutoRefresh() {
  if (refreshInterval) {
    clearInterval(refreshInterval);
    refreshInterval = null;
  }
}
