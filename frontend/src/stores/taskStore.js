import { triggerHaptic } from './hapticStore';
import { writable, derived } from 'svelte/store';
import { 
  fetchTasks, 
  startTaskApi, 
  verifyTelegramTaskApi, 
  verifyYouTubeTaskApi, 
  verifyScreenshotTaskApi 
} from '../api/tasks';
import { addCoins } from './coinStore';
import { addBonusSpins } from './spinStore';
import { addNotification } from './notificationStore';

const TASKS_STORAGE_KEY = 'fxtdm_tasks_cache_v2';

function getInitialTasks() {
  if (typeof window === 'undefined') return [];
  try {
    const raw = localStorage.getItem(TASKS_STORAGE_KEY) || sessionStorage.getItem(TASKS_STORAGE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw);
      if (Array.isArray(parsed) && parsed.length > 0) return parsed;
    }
  } catch (_) {}
  return [];
}

export const tasksList = writable(getInitialTasks());
export const isLoadingTasks = writable(false);
export const activeCategory = writable('all'); // 'all' | 'telegram' | 'youtube' | 'social'
export const selectedTaskForModal = writable(null);
export const isVerificationModalOpen = writable(false);

// Filtered tasks by activeCategory
export const filteredTasks = derived(
  [tasksList, activeCategory],
  ([$tasksList, $activeCategory]) => {
    if ($activeCategory === 'all') return $tasksList;
    if ($activeCategory === 'telegram') return $tasksList.filter(t => t.task_type === 'telegram');
    if ($activeCategory === 'youtube') return $tasksList.filter(t => t.task_type === 'youtube');
    if ($activeCategory === 'social') return $tasksList.filter(t => ['instagram', 'tiktok', 'partner'].includes(t.task_type));
    return $tasksList;
  }
);

// Summary statistics
export const tasksSummary = derived(tasksList, ($tasksList) => {
  const total = $tasksList.length;
  const completed = $tasksList.filter(t => t.status === 'completed').length;
  const totalAvailableCoins = $tasksList
    .filter(t => t.status !== 'completed')
    .reduce((sum, t) => sum + (t.reward_coins || 0), 0);
  const totalAvailableSpins = $tasksList
    .filter(t => t.status !== 'completed')
    .reduce((sum, t) => sum + (t.reward_spin_tickets || 0), 0);

  return {
    total,
    completed,
    percent: total > 0 ? Math.round((completed / total) * 100) : 0,
    availableCoins: totalAvailableCoins,
    availableSpins: totalAvailableSpins
  };
});

/**
 * Resolves the player's Telegram ID synchronously from TMA initData or persistent storage.
 * Crucial for iOS WebKit cold startups where userStore hasn't finished async network calls.
 */
export function getStoredTelegramId() {
  if (typeof window === 'undefined') return null;

  // 1. Direct Telegram Mini App initDataUnsafe
  if (window.Telegram?.WebApp?.initDataUnsafe?.user?.id) {
    return Number(window.Telegram.WebApp.initDataUnsafe.user.id);
  }

  // 2. Primary persistent TMA user cache
  try {
    const raw = sessionStorage.getItem('fxtdm_last_tg_user') || localStorage.getItem('fxtdm_last_tg_user');
    if (raw) {
      const parsed = JSON.parse(raw);
      if (parsed?.telegram_id) return Number(parsed.telegram_id);
    }
  } catch (_) {}

  // 3. User custom profile cache
  try {
    const rawProfile = localStorage.getItem('user_custom_profile');
    if (rawProfile) {
      const parsed = JSON.parse(rawProfile);
      if (parsed?.telegram_id) return Number(parsed.telegram_id);
    }
  } catch (_) {}

  return null;
}

/**
 * Normalizes any external or internal URL so iOS Safari and Telegram WebApp never fail.
 * Handles @handles, missing protocols, t.me links, etc.
 */
export function extractYouTubeVideoId(rawUrl, identifier = '') {
  if (identifier && /^[a-zA-Z0-9_-]{11}$/.test(String(identifier).trim())) {
    return String(identifier).trim();
  }
  if (!rawUrl) return '';
  const str = String(rawUrl).trim();
  const patterns = [
    /(?:youtube\.com\/shorts\/)([a-zA-Z0-9_-]{11})/i,
    /(?:watch\?.*v=)([a-zA-Z0-9_-]{11})/i,
    /(?:youtu\.be\/)([a-zA-Z0-9_-]{11})/i,
    /(?:youtube\.com\/embed\/)([a-zA-Z0-9_-]{11})/i,
    /(?:youtube\.com\/v\/)([a-zA-Z0-9_-]{11})/i,
    /^([a-zA-Z0-9_-]{11})$/
  ];
  for (const p of patterns) {
    const m = str.match(p);
    if (m && m[1]) return m[1];
  }
  return '';
}

export function normalizeExternalUrl(rawUrl, taskType = '') {
  if (!rawUrl) return '';
  let url = String(rawUrl).trim();
  if (url.startsWith('tg://')) return url;

  // Strip all leading broken/duplicated protocol prefixes (https://, https//, https:/, http://, etc.)
  while (/^https?:?\/*/i.test(url)) {
    const cleaned = url.replace(/^https?:?\/*/i, '');
    if (cleaned === url) break;
    url = cleaned;
  }
  url = url.trim();

  const cleanHandle = url.replace(/^@/, '').replace(/\/$/, '').trim();
  const isDomain = url.includes('.') || url.includes('/');

  if (taskType === 'instagram') {
    if (url.toLowerCase().includes('instagram.com')) {
      const handle = url.replace(/^(www\.)?instagram\.com\/?/i, '').replace(/\/$/, '').trim();
      return `https://www.instagram.com/${handle}/`;
    }
    return `https://www.instagram.com/${cleanHandle}/`;
  }

  if (taskType === 'tiktok') {
    // 1. Short links (vt.tiktok.com / vm.tiktok.com)
    const shortMatch = url.match(/(?:www\.)?(?:vt|vm)\.tiktok\.com\/([a-zA-Z0-9_\-]+)/i);
    if (shortMatch && shortMatch[1]) {
      return `https://vt.tiktok.com/${shortMatch[1]}`;
    }

    // 2. Video links: tiktok.com/@user/video/12345
    const videoMatch = url.match(/(?:www\.)?tiktok\.com\/@?([a-zA-Z0-9_\.\-]+)\/video\/(\d+)/i);
    if (videoMatch && videoMatch[1] && videoMatch[2]) {
      return `https://www.tiktok.com/@${videoMatch[1]}/video/${videoMatch[2]}`;
    }

    // 3. Profile links with domain
    if (url.toLowerCase().includes('tiktok.com')) {
      let handle = url.replace(/^(www\.)?tiktok\.com\/?/i, '').replace(/\/$/, '').trim();
      handle = handle.replace(/^@/, '').trim();
      return `https://www.tiktok.com/@${handle}`;
    }

    // 4. Pure handle or @handle
    return `https://www.tiktok.com/@${cleanHandle}`;
  }

  if (taskType === 'telegram') {
    if (url.toLowerCase().includes('t.me/') || url.toLowerCase().includes('telegram.me/')) {
      const handle = url.replace(/^(www\.)?(t|telegram)\.me\/?/i, '').replace(/\/$/, '').trim();
      return `https://t.me/${handle}`;
    }
    return `https://t.me/${cleanHandle}`;
  }

  if (taskType === 'youtube') {
    const ytId = extractYouTubeVideoId(url, cleanHandle);
    if (ytId) {
      return `https://www.youtube.com/watch?v=${ytId}`;
    }
    if (!isDomain) {
      return `https://www.youtube.com/@${cleanHandle}`;
    }
    return `https://${url}`;
  }

  if (url.startsWith('http://') || url.startsWith('https://')) {
    return url;
  }
  return `https://${url}`;
}

/**
 * Universal, iOS-safe external link opener for Telegram Mini App.
 * MUST be invoked synchronously within the user's click/tap event.
 */
export function openExternalUrl(rawUrl, taskType = '') {
  if (!rawUrl || typeof window === 'undefined') return;
  const url = normalizeExternalUrl(rawUrl, taskType);
  if (!url) return;

  const isTelegram = url.startsWith('https://t.me/') || url.startsWith('tg://') || taskType === 'telegram';
  const tg = window.Telegram?.WebApp;

  // 1. Telegram Mini App environment
  if (tg) {
    // For Telegram links, use openTelegramLink to stay in Telegram smoothly
    if (isTelegram && typeof tg.openTelegramLink === 'function') {
      try {
        tg.openTelegramLink(url);
        return;
      } catch (err) {
        console.warn('Telegram.WebApp.openTelegramLink failed, trying openLink:', err);
      }
    }

    // For external links (Instagram, TikTok, YouTube, etc.)
    if (typeof tg.openLink === 'function') {
      try {
        tg.openLink(url, { try_instant_view: false });
        return;
      } catch (err) {
        console.warn('Telegram.WebApp.openLink failed:', err);
      }
    }
  }

  // 2. Standard Web Browser / iOS Safari / PWA Fallback
  try {
    const win = window.open(url, '_blank', 'noopener,noreferrer');
    if (!win || win.closed || typeof win.closed === 'undefined') {
      const a = document.createElement('a');
      a.href = url;
      a.target = '_blank';
      a.rel = 'noopener noreferrer';
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
    }
  } catch (e) {
    console.error('Failed to open external url:', e);
  }
}

/**
 * Direct safe social link opener for Telegram Mini App.
 * Uses Telegram.WebApp.openLink with clean HTTPS URLs to avoid net::ERR_UNKNOWN_URL_SCHEME.
 */
export function openSocialApp(rawUrl, taskType = '', identifier = '') {
  if (!rawUrl || typeof window === 'undefined') return;
  const webUrl = normalizeExternalUrl(rawUrl, taskType);
  openExternalUrl(webUrl, taskType);
}

let inFlightTasksPromise = null;
let safetyTimeoutId = null;

export async function loadTasks(telegramId = null, forceRefresh = false) {
  const tgId = telegramId || getStoredTelegramId();
  if (!tgId) {
    isLoadingTasks.set(false);
    return;
  }

  // De-duplicate concurrent network calls to prevent iOS WebKit race conditions
  if (inFlightTasksPromise && !forceRefresh) {
    return inFlightTasksPromise;
  }

  isLoadingTasks.set(true);

  // Clear any existing safety timer
  if (safetyTimeoutId) {
    clearTimeout(safetyTimeoutId);
    safetyTimeoutId = null;
  }

  // Fail-safe timeout: guarantees loader never stays stuck on iOS WebKit if connection stalls
  safetyTimeoutId = setTimeout(() => {
    isLoadingTasks.set(false);
  }, 6000);

  inFlightTasksPromise = (async () => {
    try {
      const res = await fetchTasks(tgId);
      if (res && res.success && Array.isArray(res.tasks)) {
        tasksList.set(res.tasks);
        try {
          localStorage.setItem(TASKS_STORAGE_KEY, JSON.stringify(res.tasks));
          sessionStorage.setItem(TASKS_STORAGE_KEY, JSON.stringify(res.tasks));
        } catch (_) {}
      }
      return res;
    } catch (err) {
      console.error('Failed to load missions tasks:', err);
    } finally {
      if (safetyTimeoutId) {
        clearTimeout(safetyTimeoutId);
        safetyTimeoutId = null;
      }
      isLoadingTasks.set(false);
      inFlightTasksPromise = null;
    }
  })();

  return inFlightTasksPromise;
}

export function initTaskStore() {
  const tgId = getStoredTelegramId();
  if (tgId) {
    loadTasks(tgId);
  }
}

export function openTaskModal(task) {
  selectedTaskForModal.set(task);
  isVerificationModalOpen.set(true);
  triggerHaptic('light');
}

export function closeTaskModal() {
  isVerificationModalOpen.set(false);
  selectedTaskForModal.set(null);
}

export async function startTask(task, telegramId) {
  try {
    const tgId = telegramId || getStoredTelegramId();
    const res = await startTaskApi(task.id, tgId);
    if (res && res.success) {
      tasksList.update(list => list.map(item => {
        if (item.id === task.id) {
          return {
            ...item,
            status: 'in_progress',
            started_at: res.started_at,
            seconds_remaining: res.timer_seconds || item.timer_seconds
          };
        }
        return item;
      }));

      // Update selected modal task if open
      selectedTaskForModal.update(curr => {
        if (curr && curr.id === task.id) {
          return {
            ...curr,
            status: 'in_progress',
            started_at: res.started_at,
            seconds_remaining: res.timer_seconds || curr.timer_seconds
          };
        }
        return curr;
      });

      return { success: true, target_url: res.target_url };
    }
    return { success: false, message: res?.message || "Vazifani boshlab bo'lmadi" };
  } catch (err) {
    const msg = err.response?.data?.detail || err.message || "Xatolik yuz berdi";
    return { success: false, message: msg };
  }
}

export function onRewardClaimed(task, res) {
  // 1. Update task in local store to completed
  tasksList.update(list => list.map(item => {
    if (item.id === task.id) {
      return { ...item, status: 'completed' };
    }
    return item;
  }));

  if (task.reward_coins > 0) {
    addCoins(task.reward_coins);
  }
  if (task.reward_spin_tickets > 0) {
    addBonusSpins(task.reward_spin_tickets);
  }

  // Notification
  addNotification({
    title: `🎯 Missiya Bajarildi: ${task.title}`,
    message: `Sizga +${task.reward_coins} FX Coins va +${task.reward_spin_tickets} Omad Barabani chiptasi berildi!`,
    type: 'victory'
  });

  // Haptic feedback
  triggerHaptic('success');
}

/**
 * Localized Task Title Helper
 */
export function getTaskLocalizedTitle(task, lang = 'uz') {
  if (!task) return '';
  if (lang === 'uz') return task.title || '';

  if (lang === 'ru' && task.title_ru) return task.title_ru;
  if (lang === 'en' && task.title_en) return task.title_en;

  const standardTitles = {
    1: {
      ru: 'Официальный Telegram-канал Apex Vanguard',
      en: 'Apex Vanguard Official Telegram Channel'
    },
    2: {
      ru: 'Хайлайты PUBG Mobile Masters',
      en: 'PUBG Mobile Masters Highlight Video'
    },
    3: {
      ru: 'Подпишитесь на наш Instagram',
      en: 'Follow our Instagram Page'
    },
    4: {
      ru: 'Присоединяйтесь к сообществу в TikTok',
      en: 'Join our TikTok Community'
    }
  };

  if (task.id && standardTitles[task.id] && standardTitles[task.id][lang]) {
    return standardTitles[task.id][lang];
  }

  const tLower = (task.title || '').toLowerCase();
  if (tLower.includes('telegram')) {
    return lang === 'ru' ? 'Официальный Telegram-канал Apex Vanguard' : 'Apex Vanguard Official Telegram Channel';
  }
  if (tLower.includes('highlight') || tLower.includes('video')) {
    return lang === 'ru' ? 'Хайлайты PUBG Mobile Masters' : 'PUBG Mobile Masters Highlight Video';
  }
  if (tLower.includes('instagram')) {
    return lang === 'ru' ? 'Подпишитесь на наш Instagram' : 'Follow our Instagram Page';
  }
  if (tLower.includes('tiktok')) {
    return lang === 'ru' ? 'Присоединяйтесь к сообществу в TikTok' : 'Join our TikTok Community';
  }

  return task.title || '';
}

/**
 * Localized Task Description Helper
 */
export function getTaskLocalizedDesc(task, lang = 'uz') {
  if (!task) return '';
  if (lang === 'uz') return task.description || '';

  if (lang === 'ru' && task.description_ru) return task.description_ru;
  if (lang === 'en' && task.description_en) return task.description_en;

  const standardDescriptions = {
    1: {
      ru: 'Подпишитесь на канал, чтобы первыми узнавать новости турниров, ID и пароли комнат.',
      en: 'Subscribe to get tournament news, room IDs and passwords first.'
    },
    2: {
      ru: 'Смотрите самые горячие моменты чемпионата M416 1v1 в течение 30 секунд.',
      en: 'Watch the hottest moments of the M416 1v1 championship for 30 seconds.'
    },
    3: {
      ru: 'Подпишитесь на страницу @apex_vanguard_esports в Instagram и загрузите скриншот подписки.',
      en: 'Follow @apex_vanguard_esports on Instagram and upload a screenshot.'
    },
    4: {
      ru: 'Подпишитесь на профиль @pubg_apex_arena в TikTok и отправьте скриншот для подтверждения.',
      en: 'Follow @pubg_apex_arena on TikTok and submit confirmation screenshot.'
    }
  };

  if (task.id && standardDescriptions[task.id] && standardDescriptions[task.id][lang]) {
    return standardDescriptions[task.id][lang];
  }

  const dLower = (task.description || '').toLowerCase();
  if (dLower.includes('telegram') || dLower.includes('kanal')) {
    return lang === 'ru'
      ? 'Подпишитесь на канал, чтобы первыми узнавать новости турниров, ID и пароли комнат.'
      : 'Subscribe to get tournament news, room IDs and passwords first.';
  }
  if (dLower.includes('chempionat') || dLower.includes('tomosha') || dLower.includes('lahzalar')) {
    return lang === 'ru'
      ? 'Смотрите самые горячие моменты чемпионата M416 1v1 в течение 30 секунд.'
      : 'Watch the hottest moments of the M416 1v1 championship for 30 seconds.';
  }
  if (dLower.includes('instagram')) {
    return lang === 'ru'
      ? 'Подпишитесь на страницу @apex_vanguard_esports в Instagram и загрузите скриншот подписки.'
      : 'Follow @apex_vanguard_esports on Instagram and upload a screenshot.';
  }
  if (dLower.includes('tiktok')) {
    return lang === 'ru'
      ? 'Подпишитесь на профиль @pubg_apex_arena в TikTok и отправьте скриншот для подтверждения.'
      : 'Follow @pubg_apex_arena on TikTok and submit confirmation screenshot.';
  }

  return task.description || '';
}
