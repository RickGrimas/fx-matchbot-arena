import { writable } from 'svelte/store';
import { apiClient } from '../api/client';

export const activeTournament = writable(null);
export const isLoadingTournament = writable(false);
export const tournamentCountdown = writable('--k --:--:--');

let countdownInterval = null;

function updateCountdown(endIso) {
  if (!endIso) {
    tournamentCountdown.set('00k 00:00:00');
    return;
  }
  const end = new Date(endIso).getTime();
  const now = Date.now();
  const diff = Math.max(0, Math.floor((end - now) / 1000));

  const days = Math.floor(diff / 86400);
  const hours = Math.floor((diff % 86400) / 3600);
  const minutes = Math.floor((diff % 3600) / 60);
  const seconds = diff % 60;

  const pad = (n) => String(n).padStart(2, '0');
  tournamentCountdown.set(`${days}k ${pad(hours)}:${pad(minutes)}:${pad(seconds)}`);
}

export async function fetchActiveTournament() {
  isLoadingTournament.set(true);
  try {
    const res = await apiClient.get('/tournaments/active');
    const data = res.data;
    activeTournament.set(data);

    if (countdownInterval) clearInterval(countdownInterval);

    if (data && data.end_date) {
      updateCountdown(data.end_date);
      countdownInterval = setInterval(() => {
        updateCountdown(data.end_date);
      }, 1000);
    } else {
      tournamentCountdown.set('00k 00:00:00');
    }
  } catch (err) {
    console.warn('Active tournament check deferred:', err?.message);
  } finally {
    isLoadingTournament.set(false);
  }
}
