import { writable, get } from 'svelte/store';
import { soundManager } from '../lib/audio/soundManager.js';

const STORAGE_KEY = 'fx_haptics_enabled';

const initialEnabled = typeof window !== 'undefined'
  ? localStorage.getItem(STORAGE_KEY) !== 'false'
  : true;

export const isHapticEnabled = writable(initialEnabled);

/**
 * Toggle haptic feedback on/off and sync with localStorage & soundManager
 */
export function toggleHaptics(forceVal) {
  const current = get(isHapticEnabled);
  const next = typeof forceVal === 'boolean' ? forceVal : !current;

  isHapticEnabled.set(next);

  if (typeof window !== 'undefined') {
    try {
      localStorage.setItem(STORAGE_KEY, String(next));
    } catch (e) {}
  }

  soundManager.setHapticEnabled(next);

  // If turning ON, give immediate tactile confirmation
  if (next) {
    soundManager.triggerHaptic('medium');
  }

  return next;
}

export function setHaptics(enabled) {
  return toggleHaptics(Boolean(enabled));
}

/**
 * Trigger universal haptic feedback (iOS WKWebView + Android Telegram + Android HTML5 vibrate)
 */
export function triggerHaptic(type = 'light') {
  soundManager.triggerHaptic(type);
}

/**
 * Test haptic pattern with explicit intensity
 */
export function testHapticPattern(pattern = 'medium') {
  if (!get(isHapticEnabled)) return;
  soundManager.triggerHaptic(pattern);
}
