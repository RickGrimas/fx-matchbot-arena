import { triggerHaptic } from './hapticStore';
import { writable, derived, get } from 'svelte/store';

// Active page: 'hq' | 'duel' | 'tasks' | 'spin' | 'ranks' | 'intel'
export const activeTab = writable('hq');

// Modal and Drawer states
export const isSettingsOpen = writable(false);
export const isEditProfileOpen = writable(false);
export const isSidebarOpen = writable(false);
export const isNotificationsOpen = writable(false);
export const isAiCoachOpen = writable(false);
export const isGenericModalOpen = writable(false);

// Derived store to check if any modal or drawer is currently active
export const isAnyModalOpen = derived(
  [isSettingsOpen, isEditProfileOpen, isSidebarOpen, isNotificationsOpen, isAiCoachOpen, isGenericModalOpen],
  ([$settings, $edit, $sidebar, $notif, $ai, $generic]) => {
    return Boolean($settings || $edit || $sidebar || $notif || $ai || $generic);
  }
);

/**
 * Closes the topmost active modal dialog.
 * Returns true if a modal was closed, false otherwise.
 */
export function closeTopModal() {
  if (get(isAiCoachOpen)) {
    isAiCoachOpen.set(false);
    triggerHaptic('light');
    return true;
  }
  if (get(isNotificationsOpen)) {
    isNotificationsOpen.set(false);
    triggerHaptic('light');
    return true;
  }
  if (get(isEditProfileOpen)) {
    isEditProfileOpen.set(false);
    triggerHaptic('light');
    return true;
  }
  if (get(isSettingsOpen)) {
    isSettingsOpen.set(false);
    triggerHaptic('light');
    return true;
  }
  if (get(isSidebarOpen)) {
    isSidebarOpen.set(false);
    triggerHaptic('light');
    return true;
  }
  if (get(isGenericModalOpen)) {
    isGenericModalOpen.set(false);
    triggerHaptic('light');
    return true;
  }
  return false;
}

export function navigateTo(tab) {
  let target = tab;
  if (tab === 'profile') target = 'intel';
  else if (tab === 'omad' || tab === 'wheel') target = 'spin';
  else if (tab === 'missions' || tab === 'vazifalar') target = 'tasks';
  else if (tab === 'home' || tab === 'asosiy') target = 'hq';
  else if (tab === 'leaderboard' || tab === 'reyting' || tab === 'ranks') target = 'ranks';
  else if (tab === 'arena' || tab === 'duel' || tab === 'match' || tab === 'battle') target = 'duel';

  activeTab.set(target);
  if (typeof window !== 'undefined') {
    window.scrollTo({ top: 0, left: 0, behavior: 'instant' });
    document.body.scrollTop = 0;
    document.documentElement.scrollTop = 0;
    const containers = document.querySelectorAll('.overflow-y-auto, .overflow-auto');
    containers.forEach(c => c.scrollTop = 0);
  }
  triggerHaptic('light');
}
