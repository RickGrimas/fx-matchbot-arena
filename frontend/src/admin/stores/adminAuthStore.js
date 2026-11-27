import { writable, derived } from 'svelte/store';

// Storage keys
const TOKEN_KEY = 'fxtdm_admin_token';
const PROFILE_KEY = 'fxtdm_admin_profile';
const ACCESS_LEVEL_KEY = 'fxtdm_admin_access_level';

// Backend API Base URL with smart production fallback
export const PRODUCTION_API_URL = 'https://fxtdm-backend-fra.onrender.com/api/v1';

function resolveApiBase() {
  const envUrl = import.meta.env.VITE_API_BASE_URL || import.meta.env.VITE_API_URL;
  if (envUrl && typeof envUrl === 'string' && envUrl.trim()) {
    return envUrl.trim().replace(/\/+$/, '');
  }

  if (typeof window !== 'undefined') {
    const host = window.location.hostname || '';
    // Any host that isn't local loopback should default to production backend
    if (!host.includes('localhost') && !host.includes('127.0.0.1')) {
      return PRODUCTION_API_URL;
    }
  }

  return '/api/v1';
}

export const API_BASE = resolveApiBase();

// Stores
export const adminToken = writable(localStorage.getItem(TOKEN_KEY) || null);
export const adminProfile = writable(JSON.parse(localStorage.getItem(PROFILE_KEY) || 'null'));
export const accessLevel = writable(localStorage.getItem(ACCESS_LEVEL_KEY) || 'standard');
export const activeAdminTab = writable('hq'); // 'hq', 'tasks', 'cards', 'spin_decoy', 'bot', 'secret_room'
export const isDesktopView = writable(typeof window !== 'undefined' ? window.innerWidth >= 880 : true);
export const isSubAdmin = derived(adminProfile, $p => $p?.role === 'sub_admin');
export const isSuperAdmin = derived(adminProfile, $p => $p?.role === 'super_admin');
export const isStealthMaster = derived(accessLevel, $lvl => $lvl === 'stealth_master');
export const isChangePasswordOpen = writable(false);

export function openChangePasswordModal() {
  isChangePasswordOpen.set(true);
}

export function closeChangePasswordModal() {
  isChangePasswordOpen.set(false);
}

export const isStealthPasskeyModalOpen = writable(false);

export function openStealthPasskeyModal() {
  isStealthPasskeyModalOpen.set(true);
}

export function closeStealthPasskeyModal() {
  isStealthPasskeyModalOpen.set(false);
}

// Auto-detect resize
if (typeof window !== 'undefined') {
  window.addEventListener('resize', () => {
    isDesktopView.set(window.innerWidth >= 880);
  });
}

/**
 * Check if admin has a specific permission
 */
export function hasPermission(permKey) {
  let profile = null;
  adminProfile.subscribe(p => profile = p)();
  if (!profile) return false;
  if (profile.role === 'super_admin') return true;
  return profile.permissions?.includes(permKey) || false;
}

/**
 * Save auth session
 */
export function setAuthSession(token, profile, level = 'standard') {
  adminToken.set(token);
  adminProfile.set(profile);
  accessLevel.set(level);

  localStorage.setItem(TOKEN_KEY, token);
  localStorage.setItem(PROFILE_KEY, JSON.stringify(profile));
  localStorage.setItem(ACCESS_LEVEL_KEY, level);
}

/**
 * Clear auth session (Logout)
 */
export function logoutAdmin() {
  adminToken.set(null);
  adminProfile.set(null);
  accessLevel.set('standard');

  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(PROFILE_KEY);
  localStorage.removeItem(ACCESS_LEVEL_KEY);

  activeAdminTab.set('hq');
}

/**
 * Authenticated fetch helper with self-healing SPA fallback
 */
export async function adminFetch(endpoint, options = {}) {
  let token = null;
  adminToken.subscribe(t => token = t)();

  const headers = {
    ...(options.headers || {})
  };

  if (!(options.body instanceof FormData) && !headers['Content-Type']) {
    headers['Content-Type'] = 'application/json';
  }

  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  let baseUrl = API_BASE;
  if (!baseUrl || baseUrl === '/api/v1' || !baseUrl.startsWith('http')) {
    if (typeof window !== 'undefined' && !window.location.hostname.includes('localhost') && !window.location.hostname.includes('127.0.0.1')) {
      baseUrl = PRODUCTION_API_URL;
    }
  }

  const cleanEndpoint = endpoint.startsWith('/') ? endpoint : `/${endpoint}`;
  let url = endpoint.startsWith('http') ? endpoint : `${baseUrl.replace(/\/+$/, '')}${cleanEndpoint}`;

  let response;
  try {
    response = await fetch(url, { ...options, headers });
  } catch (netErr) {
    // If relative or local URL failed to connect, try direct production backend
    if (!url.includes('fxtdm-backend-fra.onrender.com')) {
      const fallbackUrl = `${PRODUCTION_API_URL}${cleanEndpoint}`;
      response = await fetch(fallbackUrl, { ...options, headers });
    } else {
      throw netErr;
    }
  }

  // Self-healing: if response is HTML (static SPA routing), auto-retry with direct backend
  const contentType = response.headers.get('content-type') || '';
  if (contentType.includes('text/html') && !url.includes('fxtdm-backend-fra.onrender.com')) {
    const fallbackUrl = `${PRODUCTION_API_URL}${cleanEndpoint}`;
    response = await fetch(fallbackUrl, { ...options, headers });
  }

  if (response.status === 401) {
    logoutAdmin();
    throw new Error("Sessiya muddati tugadi. Iltimos, qaytadan kiring.");
  }

  return response;
}
