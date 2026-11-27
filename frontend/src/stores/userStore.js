import { writable } from 'svelte/store';
import { getTelegramUser, ensureTelegramUserReady, getTelegramStartParam } from '../api/client';
import { authUser, getUserProfile, submitOnboarding, updateUserProfile } from '../api/users';
import { setLanguage } from './i18nStore';

export const currentUser = writable(null);
export const needsOnboarding = writable(false);
export const mandatorySubRequired = writable(null);
export const userLoading = writable(true);
export const userError = writable(null);

function setLocalCookie(name, val) {
  if (typeof document === 'undefined') return;
  try {
    const encoded = encodeURIComponent(typeof val === 'string' ? val : JSON.stringify(val));
    document.cookie = `${name}=${encoded}; max-age=31536000; path=/; SameSite=Lax`;
  } catch (_) {}
}

function getLocalCookie(name) {
  if (typeof document === 'undefined') return null;
  try {
    const match = document.cookie.match(new RegExp('(?:^|; )' + name + '=([^;]*)'));
    if (!match) return null;
    const raw = decodeURIComponent(match[1]);
    try {
      return JSON.parse(raw);
    } catch (_) {
      return raw;
    }
  } catch (_) {
    return null;
  }
}

export function saveLocalProfileBackup(tgId, data) {
  if (typeof window === 'undefined' || !data) return;
  const payloadStr = JSON.stringify(data);
  try {
    localStorage.setItem('user_custom_profile', payloadStr);
    if (tgId) localStorage.setItem(`fxtdm_onboarded_${tgId}`, 'true');
  } catch (_) {}
  try {
    sessionStorage.setItem('user_custom_profile', payloadStr);
    if (tgId) sessionStorage.setItem(`fxtdm_onboarded_${tgId}`, 'true');
  } catch (_) {}
  setLocalCookie('user_custom_profile', payloadStr);
  if (tgId) setLocalCookie(`fxtdm_onboarded_${tgId}`, 'true');
}

export function getLocalProfileBackup(tgId) {
  if (typeof window === 'undefined') return { data: {}, hasOnboardFlag: false };
  let data = {};
  let hasOnboardFlag = false;

  try {
    const l = localStorage.getItem('user_custom_profile');
    if (l) data = { ...data, ...JSON.parse(l) };
    if (tgId && localStorage.getItem(`fxtdm_onboarded_${tgId}`) === 'true') hasOnboardFlag = true;
  } catch (_) {}

  try {
    const s = sessionStorage.getItem('user_custom_profile');
    if (s) data = { ...data, ...JSON.parse(s) };
    if (tgId && sessionStorage.getItem(`fxtdm_onboarded_${tgId}`) === 'true') hasOnboardFlag = true;
  } catch (_) {}

  try {
    const c = getLocalCookie('user_custom_profile');
    if (c) {
      const parsed = typeof c === 'string' ? JSON.parse(c) : c;
      data = { ...data, ...parsed };
    }
    if (tgId && (getLocalCookie(`fxtdm_onboarded_${tgId}`) === 'true' || getLocalCookie(`fxtdm_onboarded_${tgId}`) === true)) {
      hasOnboardFlag = true;
    }
  } catch (_) {}

  if (data.pubg_id && data.in_game_name) {
    hasOnboardFlag = true;
  }

  return { data, hasOnboardFlag };
}

export async function initUser(forceFresh = false) {
  userLoading.set(true);
  userError.set(null);

  // 6s safety timeout to guarantee loader never hangs indefinitely while waiting for server cold start
  const safetyTimeout = setTimeout(() => {
    userLoading.set(false);
  }, 6000);

  try {
    // Wait briefly for Telegram WebApp environment initialization on iOS WebKit
    const tgUser = await ensureTelegramUserReady(350);
    
    // Check multi-tier persistent profile backup
    const { data: localData, hasOnboardFlag: hasLocalOnboardFlag } = getLocalProfileBackup(tgUser.telegram_id);

    // Authenticate or get user
    let user;
    try {
      const startParam = getTelegramStartParam();
      user = await authUser({
        telegram_id: tgUser.telegram_id,
        username: tgUser.username,
        init_data: tgUser.init_data,
        ...(startParam ? { start_param: startParam } : {}),
        force_fresh: Boolean(forceFresh),
      });
      mandatorySubRequired.set(null);
    } catch (authErr) {
      const errDetail = authErr?.response?.data?.detail;
      if (errDetail?.error === 'MANDATORY_SUBSCRIPTION_REQUIRED' || authErr?.response?.data?.error === 'MANDATORY_SUBSCRIPTION_REQUIRED') {
        const subData = errDetail || authErr.response.data;
        mandatorySubRequired.set(subData);
        userLoading.set(false);
        clearTimeout(safetyTimeout);
        return;
      }
      // Fallback: try direct fetch
      user = await getUserProfile(tgUser.telegram_id);
    }

    // AUTO-RECOVERY CHECK:
    // If backend lost onboarding data (e.g. server restart/db wiped/cold-start) but user previously finished onboarding locally:
    if ((!user.pubg_id || !user.in_game_name) && hasLocalOnboardFlag && localData.pubg_id && localData.in_game_name) {
      console.log('Restoring lost user profile from local storage backup to server...');
      try {
        const recoveryPayload = {
          telegram_id: tgUser.telegram_id,
          pubg_id: localData.pubg_id,
          in_game_name: localData.in_game_name,
          server: localData.server || 'Yevropa',
          device: localData.device || localData.fps || '90 FPS',
          fps: localData.fps || localData.device || '90 FPS',
          play_style: localData.play_style || 'Assaulter',
        };
        const synced = await submitOnboarding(recoveryPayload);
        user = { ...user, ...synced };
      } catch (syncErr) {
        console.warn('Auto-sync to backend failed, restoring locally:', syncErr);
        user = { ...user, ...localData };
      }
    }

    currentUser.set(user);

    // Restore saved language from backend profile if not already set locally
    if (user.language && typeof window !== 'undefined' && !localStorage.getItem('app_lang')) {
      setLanguage(user.language);
    }

    // Check if player has completed onboarding (requires pubg_id and in_game_name)
    const hasCompletedOnboarding = Boolean(
      user.pubg_id && String(user.pubg_id).trim() &&
      user.in_game_name && String(user.in_game_name).trim()
    );
    needsOnboarding.set(!hasCompletedOnboarding);
  } catch (err) {
    console.error('Failed to init user:', err);
    // Provide a valid fallback profile for testing/offline mode
    const tgUser = getTelegramUser();
    const { data: localData } = getLocalProfileBackup(tgUser.telegram_id);

    const fallbackUser = {
      id: 1,
      telegram_id: tgUser.telegram_id,
      username: tgUser.username || 'ProOperator_UZ',
      first_name: localData.first_name || tgUser.first_name || 'Vortex Operator',
      bio: localData.bio || '⚡ FX ARENA Operator | Fair Play Only.',
      avatar_url: localData.avatar_url || null,
      language: 'uz',
      pubg_id: localData.pubg_id || null,
      in_game_name: localData.in_game_name || tgUser.first_name || 'Operator',
      server: localData.server || 'Yevropa',
      device: localData.device || localData.fps || '90 FPS',
      fps: localData.fps || localData.device || '90 FPS',
      play_style: localData.play_style || 'Assaulter',
      coins: typeof localData.coins === 'number' ? localData.coins : 0,
      bonus_spins: typeof localData.bonus_spins === 'number' ? localData.bonus_spins : 0,
      energy: 1000,
      role: 'user',
    };
    currentUser.set(fallbackUser);
    const hasLocalCompleted = Boolean(localData.pubg_id && localData.in_game_name);
    needsOnboarding.set(!hasLocalCompleted);
  } finally {
    // If user has local stored custom profile, merge cosmetic fields while preserving authoritative DB stats
    const storedLocal = localStorage.getItem('user_custom_profile');
    if (storedLocal) {
      try {
        const localData = JSON.parse(storedLocal);
        currentUser.update(u => {
          if (!u) return localData;
          // Prefer authoritative rating & stats from backend unless backend was 0/offline
          const backendHasElo = u.elo_rating !== null && u.elo_rating !== undefined && u.elo_rating > 0;
          const finalElo = backendHasElo ? u.elo_rating : (typeof localData.elo_rating === 'number' ? localData.elo_rating : (u.elo_rating || 0.0));
          const finalWins = u.wins !== undefined && u.wins > 0 ? u.wins : (localData.wins || u.wins || 0);
          const finalLosses = u.losses !== undefined && u.losses > 0 ? u.losses : (localData.losses || u.losses || 0);
          const finalMatches = u.matches_played !== undefined && u.matches_played > 0 ? u.matches_played : (localData.matches_played || u.matches_played || 0);

          // Keep localStorage up to date with authoritative values
          localData.elo_rating = finalElo;
          localData.wins = finalWins;
          localData.losses = finalLosses;
          localData.matches_played = finalMatches;
          try {
            localStorage.setItem('user_custom_profile', JSON.stringify(localData));
          } catch (e) {}

          return {
            ...localData,
            ...u,
            in_game_name: localData.in_game_name || u.in_game_name,
            bio: localData.bio || u.bio,
            first_name: localData.first_name || u.first_name,
            avatar_url: localData.avatar_url || u.avatar_url,
            fps_last_changed_at: u?.fps_last_changed_at || localData.fps_last_changed_at || null,
            fps: localData.fps || u.device || '90 FPS',
            elo_rating: finalElo,
            wins: finalWins,
            losses: finalLosses,
            matches_played: finalMatches,
          };
        });
      } catch (e) {
        console.warn('Failed to parse local user profile:', e);
      }
    }
    clearTimeout(safetyTimeout);
    userLoading.set(false);
  }
}

export async function handleOnboardingComplete(formData) {
  userLoading.set(true);
  try {
    const tgUser = getTelegramUser();
    const chosenFps = formData.fps || formData.device || '90 FPS';
    const payload = {
      telegram_id: tgUser.telegram_id,
      pubg_id: formData.pubg_id,
      in_game_name: formData.in_game_name,
      server: formData.server || 'Yevropa',
      device: chosenFps,
      fps: chosenFps,
      play_style: formData.play_style || 'Assaulter',
    };

    // Save persistent multi-tier backup immediately so user never loses their account info on iOS/Android
    try {
      const { data: existing } = getLocalProfileBackup(tgUser.telegram_id);
      const mergedLocal = {
        ...existing,
        ...payload,
        onboarded: true,
      };
      saveLocalProfileBackup(tgUser.telegram_id, mergedLocal);
    } catch (localErr) {
      console.warn('Failed to save onboarded backup to multi-tier storage:', localErr);
    }

    let updatedUser;
    try {
      updatedUser = await submitOnboarding(payload);
    } catch (apiErr) {
      console.warn('Offline fallback state update during onboarding:', apiErr);
      currentUser.update(u => ({ ...u, ...payload }));
      updatedUser = { ...payload, elo_rating: 0.0, matches_played: 0, wins: 0, losses: 0 };
    }

    currentUser.set(updatedUser);
    needsOnboarding.set(false);
    return { success: true };
  } catch (err) {
    console.error('Onboarding submission failed:', err);
    return { success: false, error: err.message };
  } finally {
    userLoading.set(false);
  }
}

export async function handleProfileUpdate(formData) {
  try {
    const tgUser = getTelegramUser();
    let updated;
    try {
      updated = await updateUserProfile(tgUser.telegram_id, formData);
    } catch (apiErr) {
      const errorDetail = apiErr?.response?.data?.detail;
      if (errorDetail) {
        return { success: false, error: errorDetail };
      }
      console.warn('API update failed, updating locally:', apiErr);
      updated = formData;
    }

    let isCooldownError = false;
    let cooldownMsg = '';

    currentUser.update(u => {
      const isFpsChanged = (formData.device && u?.device && formData.device !== u.device) ||
                           (formData.fps && u?.fps && formData.fps !== u.fps);

      // Local cooldown check if backend was offline or didn't reject
      if (isFpsChanged && u?.fps_last_changed_at) {
        const lastMs = new Date(u.fps_last_changed_at).getTime();
        const diffDays = (Date.now() - lastMs) / (1000 * 60 * 60 * 24);
        if (diffDays < 30) {
          isCooldownError = true;
          const daysLeft = Math.ceil(30 - diffDays);
          cooldownMsg = `FPS parametrini oyiga faqat 1 marta o'zgartirish mumkin! Keyingi ruxsat ${daysLeft} kundan keyin.`;
          return u;
        }
      }

      const nowIso = new Date().toISOString();
      const newFpsTimestamp = updated?.fps_last_changed_at || (isFpsChanged ? nowIso : (u?.fps_last_changed_at || null));

      const merged = { 
        ...u, 
        ...formData, 
        ...(updated && typeof updated === 'object' ? updated : {}),
        fps_last_changed_at: newFpsTimestamp
      };

      try {
        localStorage.setItem('user_custom_profile', JSON.stringify({
          in_game_name: merged.in_game_name,
          first_name: merged.first_name,
          bio: merged.bio,
          avatar_url: merged.avatar_url,
          pubg_id: merged.pubg_id,
          server: merged.server,
          device: merged.device,
          fps: merged.fps || merged.device,
          play_style: merged.play_style,
          elo_rating: merged.elo_rating,
          wins: merged.wins,
          losses: merged.losses,
          matches_played: merged.matches_played,
          fps_last_changed_at: merged.fps_last_changed_at
        }));
      } catch (e) {
        console.warn('Could not cache user profile to localStorage:', e);
      }
      return merged;
    });

    if (isCooldownError) {
      return { success: false, error: cooldownMsg };
    }

    return { success: true };
  } catch (err) {
    console.error('Profile update failed:', err);
    return { success: false, error: err.message || 'Xatolik yuz berdi' };
  }
}

export function syncUserRating(newElo, stats = {}) {
  const roundedElo = Math.round(Number(newElo) * 10) / 10;
  currentUser.update(u => {
    if (!u) return u;
    const updated = {
      ...u,
      elo_rating: roundedElo,
      ...(stats.wins !== undefined ? { wins: stats.wins } : {}),
      ...(stats.losses !== undefined ? { losses: stats.losses } : {}),
      ...(stats.matches_played !== undefined ? { matches_played: stats.matches_played } : {}),
    };

    // Update localStorage
    try {
      const stored = localStorage.getItem('user_custom_profile');
      const parsed = stored ? JSON.parse(stored) : {};
      parsed.elo_rating = roundedElo;
      if (stats.wins !== undefined) parsed.wins = stats.wins;
      if (stats.losses !== undefined) parsed.losses = stats.losses;
      if (stats.matches_played !== undefined) parsed.matches_played = stats.matches_played;
      localStorage.setItem('user_custom_profile', JSON.stringify(parsed));
    } catch (e) {
      console.warn('Failed to persist rating to localStorage:', e);
    }

    // Background sync to backend DB
    try {
      const tgUser = getTelegramUser();
      if (tgUser && tgUser.telegram_id) {
        updateUserProfile(tgUser.telegram_id, {
          elo_rating: roundedElo,
          ...(stats.wins !== undefined ? { wins: stats.wins } : {}),
          ...(stats.losses !== undefined ? { losses: stats.losses } : {}),
          ...(stats.matches_played !== undefined ? { matches_played: stats.matches_played } : {})
        }).catch(err => {
          console.warn('Could not sync rating to backend DB:', err);
        });
      }
    } catch (err) {
      console.warn('Telegram user not available for rating sync:', err);
    }

    return updated;
  });
}

export function addBonusElo(amount) {
  if (!amount || isNaN(amount)) return;
  currentUser.update(u => {
    if (!u) return u;
    const current = Number(u.elo_rating !== undefined && u.elo_rating !== null ? u.elo_rating : 0.0);
    const updatedElo = Math.round((current + Number(amount)) * 10) / 10;
    const updatedUser = { ...u, elo_rating: updatedElo };

    try {
      const stored = localStorage.getItem('user_custom_profile');
      const parsed = stored ? JSON.parse(stored) : {};
      parsed.elo_rating = updatedElo;
      localStorage.setItem('user_custom_profile', JSON.stringify(parsed));
    } catch (e) {
      console.warn('Could not persist bonus elo to localStorage:', e);
    }

    // Background sync to backend
    try {
      const tgUser = getTelegramUser();
      if (tgUser && tgUser.telegram_id) {
        updateUserProfile(tgUser.telegram_id, { elo_rating: updatedElo }).catch(err => {
          console.warn('Could not sync bonus elo to backend:', err);
        });
      }
    } catch (err) {
      console.warn('Telegram user not available for elo sync:', err);
    }

    return updatedUser;
  });
}

// Global listener to keep currentUser profile coins reactive
if (typeof window !== 'undefined') {
  window.addEventListener('fx_add_coins', (e) => {
    if (e.detail && e.detail.amount) {
      currentUser.update(u => u ? { ...u, coins: (u.coins || 0) + Number(e.detail.amount) } : u);
    }
  });
  window.addEventListener('fx_deduct_coins', (e) => {
    if (e.detail && e.detail.amount) {
      currentUser.update(u => u ? { ...u, coins: Math.max(0, (u.coins || 0) - Number(e.detail.amount)) } : u);
    }
  });
}

