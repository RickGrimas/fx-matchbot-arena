import axios from 'axios';

function resolveApiBase() {
  const envUrl = import.meta.env.VITE_API_BASE_URL || import.meta.env.VITE_API_URL;
  if (envUrl && typeof envUrl === 'string' && envUrl.trim()) {
    return envUrl.trim().replace(/\/+$/, '');
  }

  if (typeof window !== 'undefined') {
    const host = window.location.hostname || '';
    if (!host.includes('localhost') && !host.includes('127.0.0.1')) {
      return 'https://fxtdm-backend-fra.onrender.com/api/v1';
    }
  }

  return '/api/v1';
}

export const API_BASE = resolveApiBase();

export const apiClient = axios.create({
  baseURL: API_BASE,
  headers: {
    'Content-Type': 'application/json',
  },
  timeout: 30000, // 30s to comfortably handle Render free tier wakeups & mobile network delays
});

const PLAYER_TOKEN_KEY = 'fxtdm_player_token';

export function setPlayerToken(token) {
  if (typeof window === 'undefined') return;
  try {
    if (token) {
      localStorage.setItem(PLAYER_TOKEN_KEY, token);
      sessionStorage.setItem(PLAYER_TOKEN_KEY, token);
      setCookieVal(PLAYER_TOKEN_KEY, token);
    } else {
      localStorage.removeItem(PLAYER_TOKEN_KEY);
      sessionStorage.removeItem(PLAYER_TOKEN_KEY);
    }
  } catch (_) {}
}

export function getPlayerToken() {
  if (typeof window === 'undefined') return null;
  try {
    const s = sessionStorage.getItem(PLAYER_TOKEN_KEY);
    if (s) return s;
    const l = localStorage.getItem(PLAYER_TOKEN_KEY);
    if (l) return l;
    const c = getCookieVal(PLAYER_TOKEN_KEY);
    if (c) return c;
  } catch (_) {}
  return null;
}

// Automatic Bearer token injector for authenticated Zero-Trust requests
apiClient.interceptors.request.use((config) => {
  const token = getPlayerToken();
  if (token && !config.headers['Authorization']) {
    config.headers['Authorization'] = `Bearer ${token}`;
  }
  return config;
});

// Automatic 401 recovery interceptor: silently refreshes player session via Telegram initData
let isRefreshing = false;
let refreshSubscribers = [];

function subscribeTokenRefresh(cb) {
  refreshSubscribers.push(cb);
}

function onRefreshed(token) {
  refreshSubscribers.forEach((cb) => cb(token));
  refreshSubscribers = [];
}

apiClient.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;

    // Only intercept 401 Unauthorized errors and avoid retry loops
    if (error.response && error.response.status === 401 && originalRequest && !originalRequest._retry) {
      if (originalRequest.url && (originalRequest.url.includes('/users/auth') || originalRequest.url.includes('/auth/telegram-webapp'))) {
        setPlayerToken(null);
        return Promise.reject(error);
      }

      if (isRefreshing) {
        return new Promise((resolve) => {
          subscribeTokenRefresh((newToken) => {
            if (newToken) {
              originalRequest.headers['Authorization'] = `Bearer ${newToken}`;
              resolve(apiClient(originalRequest));
            } else {
              resolve(Promise.reject(error));
            }
          });
        });
      }

      originalRequest._retry = true;
      isRefreshing = true;

      try {
        const tgUser = getTelegramUser();
        const initData = (typeof window !== 'undefined' && window.Telegram?.WebApp?.initData) || tgUser?.init_data || '';

        if (initData) {
          const authRes = await axios.post(`${API_BASE}/users/auth`, {
            init_data: initData
          }, {
            headers: { 'Content-Type': 'application/json' },
            timeout: 8000
          });

          const newToken = authRes.data?.access_token || authRes.data?.token;
          if (newToken) {
            setPlayerToken(newToken);
            onRefreshed(newToken);
            originalRequest.headers['Authorization'] = `Bearer ${newToken}`;
            return apiClient(originalRequest);
          }
        }

        setPlayerToken(null);
        onRefreshed(null);
      } catch (refreshErr) {
        setPlayerToken(null);
        onRefreshed(null);
      } finally {
        isRefreshing = false;
      }
    }

    return Promise.reject(error);
  }
);

const TG_STORAGE_KEY = 'fxtdm_last_tg_user';

function setCookieVal(name, val) {
  if (typeof document === 'undefined') return;
  try {
    const encoded = encodeURIComponent(typeof val === 'string' ? val : JSON.stringify(val));
    document.cookie = `${name}=${encoded}; max-age=31536000; path=/; SameSite=Lax`;
  } catch (_) {}
}

function getCookieVal(name) {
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

function saveUserCache(userObj) {
  if (!userObj || !userObj.telegram_id || userObj.is_mock) return;
  const payload = JSON.stringify({
    telegram_id: Number(userObj.telegram_id),
    username: userObj.username || `user_${userObj.telegram_id}`,
    first_name: userObj.first_name || 'Operator',
    init_data: userObj.init_data || '',
    saved_at: Date.now()
  });

  try {
    localStorage.setItem(TG_STORAGE_KEY, payload);
  } catch (_) {}

  try {
    sessionStorage.setItem(TG_STORAGE_KEY, payload);
  } catch (_) {}

  setCookieVal(TG_STORAGE_KEY, payload);
}

function loadUserCache() {
  if (typeof window === 'undefined') return null;

  // 1. Try sessionStorage first (isolated per tab)
  try {
    const s = sessionStorage.getItem(TG_STORAGE_KEY);
    if (s) {
      const parsed = JSON.parse(s);
      if (parsed?.telegram_id && !parsed.is_mock) return parsed;
    }
  } catch (_) {}

  // 2. Try localStorage
  try {
    const l = localStorage.getItem(TG_STORAGE_KEY);
    if (l) {
      const parsed = JSON.parse(l);
      if (parsed?.telegram_id && !parsed.is_mock) return parsed;
    }
  } catch (_) {}

  // 3. Try long-lived Cookie (critical fallback for iOS WebKit where localStorage might be cleared)
  try {
    const c = getCookieVal(TG_STORAGE_KEY);
    if (c) {
      const parsed = typeof c === 'string' ? JSON.parse(c) : c;
      if (parsed?.telegram_id && !parsed.is_mock) return parsed;
    }
  } catch (_) {}

  return null;
}

function parseUserFromInitDataString(rawInitData) {
  if (!rawInitData || typeof rawInitData !== 'string') return null;
  try {
    const params = new URLSearchParams(rawInitData);
    const userParam = params.get('user');
    if (userParam) {
      const user = JSON.parse(decodeURIComponent(userParam));
      if (user && (user.id || user.telegram_id)) {
        return {
          telegram_id: Number(user.id || user.telegram_id),
          username: user.username || `user_${user.id || user.telegram_id}`,
          first_name: user.first_name || 'Operator',
          init_data: rawInitData,
          is_mock: false,
        };
      }
    }
  } catch (_) {}
  return null;
}

function extractFromUrl() {
  if (typeof window === 'undefined') return null;

  try {
    // Check URL Hash (#tgWebAppData=... or user=...)
    const hash = window.location.hash ? window.location.hash.replace(/^#/, '') : '';
    if (hash) {
      const hashParams = new URLSearchParams(hash);
      const tgWebAppData = hashParams.get('tgWebAppData');
      if (tgWebAppData) {
        const u = parseUserFromInitDataString(tgWebAppData);
        if (u) return u;
      }
      const directUser = parseUserFromInitDataString(hash);
      if (directUser) return directUser;
    }

    // Check URL Search Query (?tgWebAppData=...)
    const search = window.location.search ? window.location.search.replace(/^\?/, '') : '';
    if (search) {
      const searchParams = new URLSearchParams(search);
      const tgWebAppData = searchParams.get('tgWebAppData');
      if (tgWebAppData) {
        const u = parseUserFromInitDataString(tgWebAppData);
        if (u) return u;
      }
      const directUser = parseUserFromInitDataString(search);
      if (directUser) return directUser;
    }
  } catch (_) {}

  return null;
}

/**
 * Universal Telegram User Resolver:
 * Works reliably across iOS WKWebView, Android Chromium, Desktop Telegram, and Browser.
 * 1. Checks window.Telegram.WebApp.initDataUnsafe.user
 * 2. Parses window.Telegram.WebApp.initData string
 * 3. Parses URL hash & search parameters (#tgWebAppData=...)
 * 4. Falls back to multi-tier persistence (Cookie, sessionStorage, localStorage)
 * 5. Uses mock user ONLY for offline browser development
 */
export function getTelegramUser() {
  if (typeof window === 'undefined') {
    return {
      telegram_id: 9989012345,
      username: 'ProOperator_UZ',
      first_name: 'Vortex',
      init_data: '',
      is_mock: true,
    };
  }

  // 1. Direct Telegram SDK initDataUnsafe.user
  if (window.Telegram?.WebApp?.initDataUnsafe?.user) {
    const tgUser = window.Telegram.WebApp.initDataUnsafe.user;
    const resolved = {
      telegram_id: Number(tgUser.id),
      username: tgUser.username || `user_${tgUser.id}`,
      first_name: tgUser.first_name || 'Operator',
      init_data: window.Telegram.WebApp.initData || '',
      is_mock: false,
    };
    saveUserCache(resolved);
    return resolved;
  }

  // 2. Parse Telegram SDK initData string
  if (window.Telegram?.WebApp?.initData) {
    const parsed = parseUserFromInitDataString(window.Telegram.WebApp.initData);
    if (parsed) {
      saveUserCache(parsed);
      return parsed;
    }
  }

  // 3. Parse URL Hash or Query params (Telegram iOS Mini App launch mechanism)
  const fromUrl = extractFromUrl();
  if (fromUrl) {
    saveUserCache(fromUrl);
    return fromUrl;
  }

  // 4. Multi-tier persistent cache (restores session after iOS closes/reloads WKWebView)
  const cached = loadUserCache();
  if (cached && cached.telegram_id) {
    return {
      ...cached,
      init_data: (window.Telegram?.WebApp?.initData) || cached.init_data || '',
      is_mock: false,
    };
  }

  // 5. Local development fallback
  const storedId = localStorage.getItem('tg_mock_id');
  const mockId = storedId ? parseInt(storedId) : 9989012345;
  return {
    telegram_id: mockId,
    username: 'ProOperator_UZ',
    first_name: 'Vortex',
    init_data: '',
    is_mock: true,
  };
}

/**
 * Resolves Telegram Mini App start_param (e.g. ?startapp=ref_123456)
 * across WebApp SDK, URL search query, and hash params.
 */
export function getTelegramStartParam() {
  if (typeof window === 'undefined') return null;

  try {
    const directParam = window.Telegram?.WebApp?.initDataUnsafe?.start_param;
    if (directParam && typeof directParam === 'string' && directParam.trim()) {
      return directParam.trim();
    }

    const rawInitData = window.Telegram?.WebApp?.initData;
    if (rawInitData && typeof rawInitData === 'string') {
      const p = new URLSearchParams(rawInitData);
      const sp = p.get('start_param');
      if (sp && sp.trim()) return sp.trim();
    }

    const search = window.location.search ? window.location.search.replace(/^\?/, '') : '';
    if (search) {
      const sp = new URLSearchParams(search);
      const found = sp.get('tgWebAppStartParam') || sp.get('startapp') || sp.get('start_param');
      if (found && found.trim()) return found.trim();
      const tgWebAppData = sp.get('tgWebAppData');
      if (tgWebAppData) {
        const inner = new URLSearchParams(tgWebAppData).get('start_param');
        if (inner && inner.trim()) return inner.trim();
      }
    }

    const hash = window.location.hash ? window.location.hash.replace(/^#/, '') : '';
    if (hash) {
      const hp = new URLSearchParams(hash);
      const found = hp.get('tgWebAppStartParam') || hp.get('startapp') || hp.get('start_param');
      if (found && found.trim()) return found.trim();
      const tgWebAppData = hp.get('tgWebAppData');
      if (tgWebAppData) {
        const inner = new URLSearchParams(tgWebAppData).get('start_param');
        if (inner && inner.trim()) return inner.trim();
      }
    }
  } catch (_) {}

  return null;
}

/**
 * Startup helper that waits up to timeoutMs for Telegram SDK injection (critical on iOS WebKit)
 */
export async function ensureTelegramUserReady(timeoutMs = 400) {
  if (typeof window === 'undefined') return getTelegramUser();

  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    const u = getTelegramUser();
    if (u && u.telegram_id && !u.is_mock) {
      return u;
    }
    await new Promise((res) => setTimeout(res, 30));
  }
  return getTelegramUser();
}
