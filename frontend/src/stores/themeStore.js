import { writable } from 'svelte/store';

// Application is permanently locked to 'dark' mode
export const theme = writable('dark');
export const resolvedTheme = writable('dark');

export function setTheme(mode = 'dark') {
  if (typeof window !== 'undefined') {
    localStorage.setItem('app_theme', 'dark');
    document.documentElement.classList.add('dark');
  }
  theme.set('dark');
  resolvedTheme.set('dark');
}

export function toggleTheme() {
  // Always maintain dark mode
  setTheme('dark');
}

export function initTheme() {
  if (typeof window !== 'undefined') {
    localStorage.setItem('app_theme', 'dark');
    document.documentElement.classList.add('dark');
    theme.set('dark');
    resolvedTheme.set('dark');
  }
}
