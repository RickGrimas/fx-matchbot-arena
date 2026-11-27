export { isHapticEnabled, toggleHaptics, setHaptics, triggerHaptic, testHapticPattern } from './hapticStore.js';
import { writable } from 'svelte/store';
import { soundManager } from '../lib/audio/soundManager.js';

// SFX Initial Settings
const initialSfxMuted = typeof window !== 'undefined' 
  ? localStorage.getItem('fx_sfx_muted') === 'true'
  : false;

const initialSfxVolume = typeof window !== 'undefined'
  ? parseFloat(localStorage.getItem('fx_sfx_volume') || '0.75')
  : 0.75;

// BGM Initial Settings (Classic PUBG Mobile Theme)
const initialBgmMuted = typeof window !== 'undefined'
  ? localStorage.getItem('fx_bgm_muted') === 'true'
  : false;

const initialBgmVolume = typeof window !== 'undefined'
  ? parseFloat(localStorage.getItem('fx_bgm_volume') || '0.35')
  : 0.35;

export const isAudioMuted = writable(initialSfxMuted);
export const audioVolume = writable(initialSfxVolume);

export const isBgmMuted = writable(initialBgmMuted);
export const bgmVolume = writable(initialBgmVolume);
export const isBgmPlaying = writable(false);

// Two-way synchronization with soundManager BGM engine
soundManager.onBgmStateChange = (playing) => {
  isBgmPlaying.set(Boolean(playing));
};

/**
 * Toggle global SFX mute state
 */
export function toggleAudioMute() {
  const newMuted = soundManager.toggleMute();
  isAudioMuted.set(newMuted);
  if (!newMuted) {
    soundManager.play('toggle_on');
  }
  return newMuted;
}

/**
 * Update global SFX volume
 */
export function setAudioVolume(vol) {
  const normalized = Math.max(0, Math.min(1, vol));
  soundManager.setVolume(normalized);
  audioVolume.set(normalized);
}

/**
 * Toggle Background Music (BGM) mute state
 */
export function toggleBgmMute() {
  const newMuted = soundManager.toggleBgmMute();
  isBgmMuted.set(newMuted);
  if (!newMuted) {
    soundManager.play('toggle_on');
    isBgmPlaying.set(true);
  }
  return newMuted;
}

export function setBgmMute(val) {
  soundManager.setBgmMute(val);
  isBgmMuted.set(Boolean(val));
}

/**
 * Update Background Music (BGM) volume
 */
export function setBgmVolume(vol) {
  const normalized = Math.max(0, Math.min(1, vol));
  soundManager.setBgmVolume(normalized);
  bgmVolume.set(normalized);
}

/**
 * Start Background Music playback
 */
export function startBgm() {
  soundManager.unlock();
  soundManager.playBgm();
  isBgmPlaying.set(true);
}

/**
 * Pause Background Music playback
 */
export function pauseBgm() {
  soundManager.pauseBgm();
  isBgmPlaying.set(false);
}

/**
 * Master Toggle: Mute All / Unmute All (Both BGM & SFX)
 */
export function toggleAllAudio() {
  const isMutedNow = soundManager.isMuted && soundManager.isBgmMuted;
  if (isMutedNow) {
    // Unmute both
    soundManager.setMute(false);
    soundManager.setBgmMute(false);
    isAudioMuted.set(false);
    isBgmMuted.set(false);
    isBgmPlaying.set(true);
    soundManager.play('toggle_on');
    return false; // Unmuted
  } else {
    // Mute both
    soundManager.setMute(true);
    soundManager.setBgmMute(true);
    isAudioMuted.set(true);
    isBgmMuted.set(true);
    return true; // Muted
  }
}

/**
 * Helper to play sound with auto-unlock
 */
export function playSfx(soundId, options = {}) {
  soundManager.unlock();
  soundManager.play(soundId, options);
}

/**
 * Tactical Military Radar Opponent Search Sweep
 */
export function startRadarSearch() {
  soundManager.unlock();
  soundManager.startRadarSearch();
}

export function stopRadarSearch() {
  soundManager.stopRadarSearch();
}

/**
 * Tactical Queue Heartbeat (Aliased to Radar Search)
 */
export function startQueueHeartbeat() {
  startRadarSearch();
}

export function stopQueueHeartbeat() {
  stopRadarSearch();
}

/**
 * Lucky Spin Revolver Cylinder Deceleration Engine
 */
export function startWheelSpin(options = {}) {
  soundManager.unlock();
  return soundManager.startWheelSpin(options);
}

export function stopWheelSpin() {
  soundManager.stopWheelSpin();
}

export function playWheelTick(velocity = 1.0, isFinal = false) {
  soundManager.playWheelTick(velocity, isFinal);
}

// Pre-prime BGM engine on initial load; will actually start on first user interaction
if (typeof window !== 'undefined') {
  if (!initialBgmMuted && soundManager.isBgmAllowed()) {
    setTimeout(() => {
      soundManager.playBgm();
    }, 400);
  }
}
