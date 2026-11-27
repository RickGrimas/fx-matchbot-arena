import { apiClient } from './client';

export async function getCoinState(telegramId) {
  const res = await apiClient.get(`/coins/state/${telegramId}`);
  return res.data;
}

export async function submitTapBatch(telegramId, taps) {
  const res = await apiClient.post(`/coins/tap-batch/${telegramId}`, {
    taps,
    client_timestamp: Date.now()
  });
  return res.data;
}

export async function useEnergyRefill(telegramId) {
  const res = await apiClient.post(`/coins/refill/${telegramId}`);
  return res.data;
}

export async function syncCoins(telegramId, coins) {
  const res = await apiClient.post(`/coins/sync/${telegramId}`, {
    coins: Math.max(0, Number(coins) || 0),
    client_timestamp: Date.now(),
    reason: 'client_sync'
  });
  return res.data;
}

export async function addCoinsReward(telegramId, amount, reason = 'reward') {
  const res = await apiClient.post(`/coins/add/${telegramId}`, {
    amount: Math.max(1, Number(amount) || 1),
    reason
  });
  return res.data;
}
