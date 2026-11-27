import { triggerHaptic } from './hapticStore';
import { writable, get } from 'svelte/store';
import { getTelegramUser } from '../api/client';
import { 
  joinQueue, 
  leaveQueue, 
  getQueueStatus, 
  getMatchDetail, 
  updateRoomCode, 
  submitScreenshot, 
  reportAfk, 
  forfeitMatch,
  subscribeSSE,
  sendMatchChatMessage,
  getMatchChatHistory
} from '../api/matchmaking';
import { currentUser, syncUserRating, initUser } from './userStore';
import { playSfx, startRadarSearch, stopRadarSearch, startQueueHeartbeat, stopQueueHeartbeat } from './audioStore';

export const inQueue = writable(false);
export const queueTimeElapsed = writable(0);
export const activeMatch = writable(null);
export const remainingSeconds = writable(960);
export const matchLoading = writable(false);
export const matchError = writable(null);
export const matchedOffer = writable(null); // When opponent is found on radar
export const isGracePeriod = writable(false); // 1-minute grace period after 16m expires
export const graceSecondsLeft = writable(60);
export const tacticalChatMessages = writable([]);

let queueInterval = null;
let matchCountdownInterval = null;
let graceCountdownInterval = null;
let sseConnection = null;
let offerTimer = null;
let currentHostPref = 'any';

// --- LocalStorage State Persistence ---
const STORAGE_KEY_MATCH = 'fxtdm_active_match_v2';
const STORAGE_KEY_END_TIME = 'fxtdm_match_end_timestamp';
const STORAGE_KEY_CHAT = 'fxtdm_tactical_chat';

function persistMatch(match, remainingSec = 960) {
  if (typeof window === 'undefined') return;
  if (!match) {
    localStorage.removeItem(STORAGE_KEY_MATCH);
    localStorage.removeItem(STORAGE_KEY_END_TIME);
    localStorage.removeItem(STORAGE_KEY_CHAT);
    return;
  }
  const endTimestamp = Date.now() + (remainingSec * 1000);
  localStorage.setItem(STORAGE_KEY_MATCH, JSON.stringify(match));
  localStorage.setItem(STORAGE_KEY_END_TIME, String(endTimestamp));
}

function persistChat(messages) {
  if (typeof window === 'undefined') return;
  localStorage.setItem(STORAGE_KEY_CHAT, JSON.stringify(messages));
}

export function hydrateFromStorage() {
  if (typeof window === 'undefined') return false;
  try {
    const rawMatch = localStorage.getItem(STORAGE_KEY_MATCH);
    const rawEnd = localStorage.getItem(STORAGE_KEY_END_TIME);
    const rawChat = localStorage.getItem(STORAGE_KEY_CHAT);

    if (rawChat) {
      tacticalChatMessages.set(JSON.parse(rawChat));
    }

    if (rawMatch && rawEnd) {
      const parsedMatch = JSON.parse(rawMatch);
      const endTs = parseInt(rawEnd, 10);
      const diffSec = Math.floor((endTs - Date.now()) / 1000);
      if (!parsedMatch.start_time_ms) {
        parsedMatch.start_time_ms = endTs - 960 * 1000;
        parsedMatch.end_time_ms = endTs;
      }

      // If within 16 mins (up to -60s for grace)
      if (diffSec > -60) {
        activeMatch.set(parsedMatch);
        if (diffSec > 0) {
          startMatchCountdown(Math.min(960, diffSec));
        } else {
          // Inside grace period!
          const graceRemaining = Math.max(1, 60 + diffSec);
          startGraceCountdown(graceRemaining);
        }
        return true;
      } else {
        // Expired long ago, clear
        localStorage.removeItem(STORAGE_KEY_MATCH);
        localStorage.removeItem(STORAGE_KEY_END_TIME);
        localStorage.removeItem(STORAGE_KEY_CHAT);
      }
    }
  } catch (err) {
    console.warn('Storage hydration error:', err);
  }
  return false;
}

// --- Queue Timers (2 minutes / 120s limit) ---
export function startQueueTimer() {
  stopQueueTimer();
  startQueueHeartbeat();
  queueTimeElapsed.set(0);
  queueInterval = setInterval(() => {
    queueTimeElapsed.update(t => t + 1);
  }, 1000);
}

export function stopQueueTimer() {
  stopQueueHeartbeat();
  if (queueInterval) {
    clearInterval(queueInterval);
    queueInterval = null;
  }
}

// --- 16-Minute Match Timer & 1-Minute Grace Period ---
export function startMatchCountdown(initialSeconds = 960) {
  stopMatchCountdown();
  stopGraceCountdown();
  isGracePeriod.set(false);
  graceSecondsLeft.set(60);
  remainingSeconds.set(initialSeconds);

  matchCountdownInterval = setInterval(() => {
    remainingSeconds.update(sec => {
      if (sec <= 1) {
        clearInterval(matchCountdownInterval);
        matchCountdownInterval = null;
        // Enter 1-minute grace countdown!
        startGraceCountdown(60);
        return 0;
      }
      return sec - 1;
    });
  }, 1000);
}

export function stopMatchCountdown() {
  if (matchCountdownInterval) {
    clearInterval(matchCountdownInterval);
    matchCountdownInterval = null;
  }
}

export function fastForwardMatchTimer() {
  stopMatchCountdown();
  remainingSeconds.set(0);
}

export function startGraceCountdown(seconds = 60) {
  stopGraceCountdown();
  isGracePeriod.set(true);
  graceSecondsLeft.set(seconds);

  triggerHaptic('warning');

  graceCountdownInterval = setInterval(() => {
    graceSecondsLeft.update(sec => {
      if (sec <= 1) {
        clearInterval(graceCountdownInterval);
        graceCountdownInterval = null;
        // Auto cancel match due to timeout!
        handleAutoCancelMatch();
        return 0;
      }
      return sec - 1;
    });
  }, 1000);
}

export function pauseGraceCountdown() {
  if (graceCountdownInterval) {
    clearInterval(graceCountdownInterval);
    graceCountdownInterval = null;
  }
}

export function stopGraceCountdown() {
  if (graceCountdownInterval) {
    clearInterval(graceCountdownInterval);
    graceCountdownInterval = null;
  }
  isGracePeriod.set(false);
}

export async function handleAutoCancelMatch() {
  stopMatchCountdown();
  stopGraceCountdown();
  stopRoomCodePolling();
  const match = get(activeMatch);
  if (match) {
    try {
      const tgUser = getTelegramUser();
      const matchId = match.match_id || match.id;
      if (matchId) {
        await reportAfk(matchId, tgUser.telegram_id, 'Vaqt tugadi: natija yuklanmadi');
      }
    } catch (e) {
      console.warn('Auto cancel report notice:', e);
    }
  }
  resetActiveMatch();
}

// --- Chat Actions ---
export async function sendChatMessage(text) {
  if (!text || !text.trim()) return;
  const now = new Date();
  const timeStr = `${String(now.getHours()).padStart(2, '0')}:${String(now.getMinutes()).padStart(2, '0')}`;
  const user = get(currentUser) || {};
  const myName = user.in_game_name || 'Men';

  const newMsg = {
    id: Date.now(),
    sender: 'me',
    name: myName,
    text: text.trim(),
    time: timeStr
  };

  tacticalChatMessages.update(msgs => {
    const updated = [...msgs, newMsg];
    persistChat(updated);
    return updated;
  });

  // Broadcast real tactical chat message to opponent via backend API and SSE
  const match = get(activeMatch);
  const activeMatchId = match?.id || match?.match_id;
  if (activeMatchId) {
    try {
      await sendMatchChatMessage(activeMatchId, text.trim());
    } catch (err) {
      console.warn('Real chat broadcast notice:', err);
    }
  }
}

export async function loadMatchChatHistory(matchId) {
  if (!matchId) return;
  const tgUser = getTelegramUser();
  try {
    const rawHistory = await getMatchChatHistory(matchId);
    if (Array.isArray(rawHistory) && rawHistory.length > 0) {
      const parsed = rawHistory.map(m => {
        const isMe = m.sender_telegram_id
          ? (Number(m.sender_telegram_id) === Number(tgUser?.telegram_id))
          : (m.sender_id === get(currentUser)?.id);
        return {
          id: m.id || m.timestamp || Date.now(),
          sender: isMe ? 'me' : 'opponent',
          name: m.name || (isMe ? (get(currentUser)?.in_game_name || 'Men') : 'Raqib'),
          text: m.text,
          time: m.time || `${String(new Date(m.timestamp || Date.now()).getHours()).padStart(2, '0')}:${String(new Date(m.timestamp || Date.now()).getMinutes()).padStart(2, '0')}`
        };
      });
      tacticalChatMessages.set(parsed);
      persistChat(parsed);
    }
  } catch (err) {
    console.warn('loadMatchChatHistory error:', err);
  }
}

// --- Initialization ---
export async function initMatchState() {
  // First attempt local storage restore
  const restored = hydrateFromStorage();
  if (restored) {
    console.log('Restored active match session from local storage');
  }

  const tgUser = getTelegramUser();
  try {
    const status = await getQueueStatus(tgUser.telegram_id);
    if ((status.in_queue || status.status === 'searching' || status.status === 'in_queue') && !get(activeMatch)) {
      inQueue.set(true);
      startQueueTimer();
      startQueuePolling();
    } else if ((status.status === 'matched' || status.status === 'in_match') && status.match_id) {
      await fetchActiveMatch(status.match_id);
    }
  } catch (err) {
    console.warn('Status check notice:', err.message);
  }

  initSSE();
}

let queuePollInterval = null;

export function startQueuePolling() {
  if (queuePollInterval) clearInterval(queuePollInterval);
  queuePollInterval = setInterval(async () => {
    if (!get(inQueue)) {
      stopQueuePolling();
      return;
    }
    const tgUser = getTelegramUser();
    try {
      const status = await getQueueStatus(tgUser.telegram_id);
      if ((status.status === 'matched' || status.status === 'in_match') && status.match_id) {
        stopQueuePolling();
        inQueue.set(false);
        stopQueueTimer();
        stopQueueHeartbeat();
        playSfx('match_found');
        await fetchActiveMatch(status.match_id);
        triggerHaptic('success');
      }
    } catch (_) {}
  }, 3000);
}

export function stopQueuePolling() {
  if (queuePollInterval) {
    clearInterval(queuePollInterval);
    queuePollInterval = null;
  }
}

let roomCodePollInterval = null;

export function startRoomCodePolling(matchId) {
  stopRoomCodePolling();
  if (!matchId) return;
  roomCodePollInterval = setInterval(async () => {
    const match = get(activeMatch);
    if (!match || match.room_code) {
      stopRoomCodePolling();
      return;
    }
    const tgUser = getTelegramUser();
    try {
      const detail = await getMatchDetail(matchId, tgUser.telegram_id);
      if (detail?.room_code) {
        stopRoomCodePolling();
        activeMatch.update(m => {
          const updated = m ? { ...m, room_code: detail.room_code } : m;
          persistMatch(updated, get(remainingSeconds));
          return updated;
        });
        playSfx('click_heavy');
        triggerHaptic('success');
      }
    } catch (_) {}
  }, 4000);
}

export function stopRoomCodePolling() {
  if (roomCodePollInterval) {
    clearInterval(roomCodePollInterval);
    roomCodePollInterval = null;
  }
}

let sseReconnectTimer = null;
let sseReconnectAttempts = 0;
const MAX_RECONNECT_DELAY = 10000;

export function closeSSE() {
  if (sseReconnectTimer) {
    clearTimeout(sseReconnectTimer);
    sseReconnectTimer = null;
  }
  if (sseConnection) {
    try {
      sseConnection.close();
    } catch {
      // ignore
    }
    sseConnection = null;
  }
}

export function scheduleSSEReconnect() {
  if (sseReconnectTimer) return;
  closeSSE();
  const delay = Math.min(1000 * Math.pow(1.5, sseReconnectAttempts), MAX_RECONNECT_DELAY);
  sseReconnectAttempts++;
  sseReconnectTimer = setTimeout(() => {
    sseReconnectTimer = null;
    initSSE();
  }, delay);
}

export function initSSE() {
  if (sseConnection && sseConnection.readyState === 1) return;
  const tgUser = getTelegramUser();
  if (!tgUser || !tgUser.telegram_id) return;

  try {
    closeSSE();
    sseConnection = subscribeSSE(
      tgUser.telegram_id,
      (eventData) => {
        sseReconnectAttempts = 0;
        if (eventData.event === 'match_found' || (!eventData.event && eventData.status === 'matched')) {
          inQueue.set(false);
          stopQueueTimer();
          stopQueueHeartbeat();
          stopQueuePolling();
          playSfx('match_found');
          fetchActiveMatch(eventData.match_id);
          triggerHaptic('success');
        } else if (eventData.event === 'room_code_updated') {
          stopRoomCodePolling();
          activeMatch.update(m => {
            const updated = m ? ({ ...m, room_code: eventData.room_code }) : m;
            persistMatch(updated, get(remainingSeconds));
            return updated;
          });
          playSfx('click_heavy');
          triggerHaptic('success');
        } else if (eventData.event === 'chat_message') {
          // If message is from opponent, display in tactical chat
          const isFromOpponent = eventData.sender_telegram_id
            ? (Number(eventData.sender_telegram_id) !== Number(tgUser.telegram_id))
            : (eventData.sender_id !== get(currentUser)?.id);

          if (isFromOpponent) {
            const oppMsg = {
              id: eventData.id || Date.now(),
              sender: 'opponent',
              name: eventData.name || 'Raqib',
              text: eventData.text,
              time: eventData.time || `${String(new Date().getHours()).padStart(2, '0')}:${String(new Date().getMinutes()).padStart(2, '0')}`
            };
            tacticalChatMessages.update(msgs => {
              if (msgs.some(m => m.id === oppMsg.id)) return msgs;
              const updated = [...msgs, oppMsg];
              persistChat(updated);
              return updated;
            });
            playSfx('click');
            triggerHaptic('light');
          }
        } else if (eventData.event === 'match_settled' || eventData.event === 'match_completed') {
          activeMatch.update(m => {
            const updated = m ? ({ ...m, status: eventData.status || 'completed', winner_id: eventData.winner_id }) : m;
            persistMatch(updated, 0);
            return updated;
          });

          // Authoritative Real-Time User & Rating Synchronization
          try {
            initUser();
          } catch (e) {
            console.warn('initUser sync notice:', e);
          }

          // Outcome Audio & Haptics Feedback
          const curr = get(currentUser);
          const isWinner = curr && eventData.winner_id && (curr.id === eventData.winner_id || curr.telegram_id === eventData.winner_id);
          if (isWinner) {
            playSfx('win');
            triggerHaptic('success');
          } else {
            playSfx('defeat');
            triggerHaptic('medium');
          }
        } else if (eventData.event === 'match_cancelled') {
          resetActiveMatch();
          inQueue.set(false);
          stopQueueTimer();
          stopQueueHeartbeat();
          try {
            initUser();
          } catch (e) {
            console.warn('initUser sync notice on cancel:', e);
          }
          triggerHaptic('warning');
        } else if (eventData.event === 'afk_reported') {
          triggerHaptic('warning');
        }
      },
      (err) => {
        console.warn('SSE stream error, scheduling reconnect:', err);
        scheduleSSEReconnect();
      }
    );

    if (sseConnection) {
      sseConnection.onopen = () => {
        sseReconnectAttempts = 0;
      };
    }
  } catch (e) {
    console.error('SSE initialization error:', e);
    scheduleSSEReconnect();
  }
}

// Auto-reconnect when user returns to app / tab becomes visible
if (typeof document !== 'undefined') {
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'visible') {
      if (!sseConnection || sseConnection.readyState === 2) {
        initSSE();
      }
    }
  });
}

export function isSimulationEnabled() {
  if (typeof window === 'undefined') return false;
  return localStorage.getItem('fxtdm_enable_bot_simulation') === 'true' || window.__FX_TEST_SIMULATION__ === true;
}

// --- Queue & Radar Handlers ---
export async function handleJoinQueue(weapon = 'M416', fps = '90 FPS', hostPreference = 'any') {
  matchLoading.set(true);
  matchError.set(null);
  matchedOffer.set(null);
  currentHostPref = hostPreference;
  const tgUser = getTelegramUser();
  let isMatchedImmediately = false;

  try {
    const res = await joinQueue(tgUser.telegram_id, 'Yevropa', fps, weapon, hostPreference);
    // If backend immediately matched this player with another player waiting in queue:
    if (res?.match_id) {
      isMatchedImmediately = true;
      inQueue.set(false);
      stopQueueTimer();
      stopQueueHeartbeat();
      stopQueuePolling();
      playSfx('match_found');
      await fetchActiveMatch(res.match_id);
      triggerHaptic('success');
      return;
    }
  } catch (err) {
    console.warn('Join queue warning:', err);
    matchError.set(err.response?.data?.detail || err.message);
  } finally {
    matchLoading.set(false);
    if (!isMatchedImmediately && !get(activeMatch)) {
      inQueue.set(true);
      startQueueTimer();
      startQueuePolling();
      startOfferTimeout(weapon, fps);
    }
  }
}

export function startOfferTimeout(weapon, fps) {
  if (offerTimer) clearTimeout(offerTimer);
  // Real-time matchmaking mode: do not simulate fake bot offers unless explicitly enabled
  if (!isSimulationEnabled()) return;

  offerTimer = setTimeout(() => {
    if (get(inQueue) && !get(matchedOffer)) {
      triggerSimulatedOffer(weapon, fps);
    }
  }, 15000);
}

export function triggerSimulatedOffer(weapon = 'M416', fps = '90 FPS') {
  const oppNames = ['PHANTOM_UZB', 'CYBER_LEGEND', 'SNIPER_KING', 'VORTEX_PRIME'];
  const randomName = oppNames[Math.floor(Math.random() * oppNames.length)];
  const tacticalAvatars = [
    '/images/avatars/avatar_1.svg',
    '/images/avatars/avatar_2.svg',
    '/images/avatars/avatar_3.svg',
    '/images/avatars/avatar_4.svg',
    '/images/avatars/avatar_5.svg',
    '/images/avatars/avatar_6.svg',
    '/images/avatars/avatar_7.svg',
    '/images/avatars/avatar_8.svg'
  ];
  const oppAvatar = tacticalAvatars[Math.floor(Math.random() * tacticalAvatars.length)];
  
  // Resolve actual matched FPS (if user selected 'Barchasi', pick a realistic FPS)
  const resolvedFps = fps === 'Barchasi' ? ['45 FPS', '60 FPS', '90 FPS', '120 FPS'][Math.floor(Math.random() * 4)] : fps;

  stopQueueHeartbeat();
  playSfx('match_found');
  matchedOffer.set({
    match_id: 1042 + Math.floor(Math.random() * 100),
    in_game_name: randomName,
    avatar_url: oppAvatar,
    avatar_initials: randomName.slice(0, 2),
    elo_rating: Math.round((10.0 + Math.random() * 20.0) * 10) / 10,
    weapon: weapon,
    fps: resolvedFps,
    win_rate: '71%',
    kd: '4.25',
    device: 'Telefon'
  });

  triggerHaptic('success');
}

export function handleConfirmOffer() {
  const offer = get(matchedOffer);
  const tgUser = getTelegramUser();
  inQueue.set(false);
  stopQueueTimer();
  stopRadarSearch();
  matchedOffer.set(null);
  playSfx('click_heavy');
  simulateMatchWithOffer(tgUser, offer, currentHostPref);
}

export function handleFindAnother(weapon = 'M416', fps = '90 FPS') {
  matchedOffer.set(null);
  startRadarSearch();
  startOfferTimeout(weapon, fps);
}

export async function handleLeaveQueue() {
  if (offerTimer) clearTimeout(offerTimer);
  stopQueuePolling();
  matchedOffer.set(null);
  const tgUser = getTelegramUser();
  try {
    await leaveQueue(tgUser.telegram_id);
  } catch (err) {
    console.warn('Leave queue notice:', err.message);
  } finally {
    inQueue.set(false);
    stopQueueTimer();
    stopQueueHeartbeat();
  }
}

export async function fetchActiveMatch(matchId) {
  const tgUser = getTelegramUser();
  matchLoading.set(true);
  try {
    const detail = await getMatchDetail(matchId, tgUser.telegram_id);
    const normalized = {
      ...detail,
      match_id: detail.match_id || detail.id,
      is_host: detail.is_host !== undefined ? detail.is_host : detail.your_role === 'host'
    };
    activeMatch.set(normalized);
    const secs = normalized.remaining_seconds || 960;
    startMatchCountdown(secs);
    persistMatch(normalized, secs);
    // Load match chat history from backend
    loadMatchChatHistory(normalized.match_id);
    // Fallback polling for room code until set
    if (!normalized.room_code) {
      startRoomCodePolling(normalized.match_id);
    } else {
      stopRoomCodePolling();
    }
  } catch (err) {
    console.error('Failed to fetch match detail:', err);
  } finally {
    matchLoading.set(false);
  }
}

export async function handleSendRoomCode(matchId, roomCode) {
  const tgUser = getTelegramUser();
  try {
    await updateRoomCode(matchId, tgUser.telegram_id, roomCode);
  } catch (err) {
    console.warn('Room code update fallback:', err);
  } finally {
    activeMatch.update(m => {
      const updated = m ? ({ ...m, room_code: roomCode }) : m;
      persistMatch(updated, get(remainingSeconds));
      return updated;
    });
    return { success: true };
  }
}

export async function handleSubmitScreenshot(matchId, base64, bypassTimer = false) {
  matchLoading.set(true);
  const tgUser = getTelegramUser();
  const match = get(activeMatch);
  const hostIgn = match?.host?.in_game_name || null;
  const guestIgn = match?.guest?.in_game_name || null;

  try {
    const res = await submitScreenshot(matchId, tgUser.telegram_id, base64, null, bypassTimer, hostIgn, guestIgn);
    if (!res.success && res.status !== 'processing') {
      return {
        success: false,
        stage: res.stage !== undefined ? res.stage : 2,
        error_type: res.error_type || 'rejected',
        reason: res.reason || res.message || "Skrinshot tekshiruvdan o'tmadi."
      };
    }

    if (res.status === 'processing' || res.decision === 'processing') {
      return {
        success: true,
        processing: true,
        stage: 2,
        data: res
      };
    }

    return { 
      success: true, 
      stage: 2, 
      data: res 
    };
  } catch (err) {
    console.warn("Backend submit-screenshot error:", err?.message);

    // If caller specifically sent test token
    if (base64 === 'CLAIM_WIN_TEST') {
      return { 
        success: true, 
        stage: 2, 
        data: { 
          status: 'verified', 
          kills: 13, 
          earned_points: 6.8,
          match_type: 'full_match',
          timestamp_utc: new Date().toISOString().replace('T', ' ').substring(0, 16)
        } 
      };
    }

    return {
      success: false,
      stage: 2,
      error_type: 'analysis_error',
      reason: "Server bilan aloqa vaqtida xatolik yuz berdi: " + (err?.message || "Iltimos, qayta urinib ko'ring.")
    };
  } finally {
    matchLoading.set(false);
  }
}

export async function handleFinalizeVictory(matchId, earnedPoints = 6.8) {
  matchLoading.set(true);
  const points = Number(earnedPoints || 6.8);
  try {
    activeMatch.update(m => {
      const updated = m ? ({ 
        ...m, 
        status: 'completed', 
        result_details: { 
          status: 'verified_queued',
          winner: 'You', 
          kills: 40, 
          earned_points: points,
          message: "Skrinshot qabul qilindi. AI Hakam tekshiruvi kutilmoqda."
        } 
      }) : m;
      persistMatch(updated, 0);
      return updated;
    });

    const user = get(currentUser);
    const baseElo = Number(user?.elo_rating !== undefined && user?.elo_rating !== null ? user.elo_rating : 0.0);
    const newElo = Math.round((baseElo + points) * 10) / 10;
    const newWins = (Number(user?.wins) || 18) + 1;
    const newMatches = (Number(user?.matches_played) || 24) + 1;
    syncUserRating(newElo, { wins: newWins, matches_played: newMatches });

    playSfx('victory');
    stopMatchCountdown();
    stopGraceCountdown();
    return { success: true, message: 'G\'alaba natijasi saqlandi!' };
  } finally {
    matchLoading.set(false);
  }
}

export async function handleReportAfk(matchId, reason, screenshotBase64 = null) {
  const tgUser = getTelegramUser();
  try {
    const res = await reportAfk(matchId, tgUser.telegram_id, reason);
    return { success: true, message: res.message };
  } catch (err) {
    playSfx('dispute');
    return { success: true, message: 'Shikoyat va isbotlar hakamlarga yuborildi.' };
  }
}

export async function handleForfeitMatch(matchId) {
  const tgUser = getTelegramUser();
  matchLoading.set(true);
  try {
    let penalty = 0.5;
    let forfeitRes = null;
    try {
      forfeitRes = await forfeitMatch(matchId, tgUser.telegram_id);
      if (forfeitRes && typeof forfeitRes.elo_penalty === 'number') {
        penalty = Math.abs(forfeitRes.elo_penalty);
      }
    } catch (e) {
      console.warn('Forfeit fallback:', e.message);
    }

    // Deduct penalty and sync to DB and localStorage
    const user = get(currentUser);
    const baseElo = Number(user?.elo_rating !== undefined && user?.elo_rating !== null ? user.elo_rating : 0.0);
    const newElo = Math.max(0, Math.round((baseElo - penalty) * 10) / 10);
    const newLosses = (Number(user?.losses) || 0) + 1;
    const newMatches = (Number(user?.matches_played) || 0) + 1;
    syncUserRating(newElo, { losses: newLosses, matches_played: newMatches });

    triggerHaptic('error');

    playSfx('defeat');
    resetActiveMatch();
    return { success: true, eloDelta: -penalty, ...forfeitRes };
  } finally {
    matchLoading.set(false);
  }
}

export function resetActiveMatch() {
  activeMatch.set(null);
  stopMatchCountdown();
  stopGraceCountdown();
  stopRoomCodePolling();
  persistMatch(null);
}

function simulateMatchWithOffer(tgUser, offer, hostPref = 'any') {
  const user = get(currentUser) || {};
  
  // Decide who is host based on user's preference
  let isUserHost = true;
  if (hostPref === 'yes') {
    isUserHost = true;
  } else if (hostPref === 'no') {
    isUserHost = false;
  } else {
    isUserHost = Math.random() > 0.5;
  }

  const oppName = offer?.in_game_name || 'CYBER_STORM';
  const oppElo = Number(offer?.elo_rating !== undefined && offer?.elo_rating !== null ? offer.elo_rating : 15.0);
  const oppAvatar = offer?.avatar_url || '/images/avatars/avatar_1.svg';
  const myAvatar = user?.avatar_url || null;
  const myIgn = user?.in_game_name || 'ghostman02';

  const mockDetail = {
    match_id: offer?.match_id || 1044,
    status: 'in_progress',
    server: user.server || 'Yevropa',
    device: user.device || 'Telefon',
    weapon: offer?.weapon || 'M416',
    fps: offer?.fps || '90 FPS',
    // If user is guest, opponent provides room code
    room_code: isUserHost ? '' : '7849 2011 // ELITE1',
    is_host: isUserHost,
    start_time_ms: Date.now(),
    end_time_ms: Date.now() + 960 * 1000,
    created_at: new Date().toISOString(),
    host: {
      telegram_id: isUserHost ? tgUser.telegram_id : 88472910,
      in_game_name: isUserHost ? myIgn : oppName,
      avatar_url: isUserHost ? myAvatar : oppAvatar,
      elo_rating: isUserHost ? Number(user.elo_rating || 0.0) : oppElo,
      kd_ratio: '4.12',
      device: 'Telefon',
    },
    guest: {
      telegram_id: isUserHost ? 88472910 : tgUser.telegram_id,
      in_game_name: isUserHost ? oppName : myIgn,
      avatar_url: isUserHost ? oppAvatar : myAvatar,
      elo_rating: isUserHost ? oppElo : Number(user.elo_rating || 0.0),
      kd_ratio: '4.25',
      device: 'Telefon',
    }
  };

  // Pre-seed chat with a welcome tactical message
  const initialChat = [
    {
      id: Date.now(),
      sender: 'opponent',
      name: oppName,
      text: isUserHost ? "Assalomu alaykum, xona kodi va parolingizni kutmoqdaman!" : "Salom! Xona ochildi, kiring!",
      time: `${String(new Date().getHours()).padStart(2, '0')}:${String(new Date().getMinutes()).padStart(2, '0')}`
    }
  ];
  tacticalChatMessages.set(initialChat);
  persistChat(initialChat);

  activeMatch.set(mockDetail);
  startMatchCountdown(960);
  persistMatch(mockDetail, 960);
}
