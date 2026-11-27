import { apiClient } from './client';
import { adminFetch } from '../admin/stores/adminAuthStore';

export async function getCardState(telegramId) {
  const res = await apiClient.get(`/cards/state/${telegramId}`);
  return res.data;
}

export async function syncCardState(telegramId, payload) {
  const res = await apiClient.post(`/cards/sync/${telegramId}`, payload);
  return res.data;
}

// ==================== ADMIN CARDS CONFIG & LIMITS ====================

export async function fetchCardsAdminConfig() {
  const res = await adminFetch('/admin/spin/cards/config');
  if (res && res.ok) {
    return await res.json();
  }
  return res;
}

export async function saveCardCoinLimits(payload) {
  return await adminFetch('/admin/spin/cards/coin-limits', {
    method: 'PUT',
    body: JSON.stringify(payload)
  });
}

export async function createAdminCard(cardData) {
  return await adminFetch('/admin/spin/cards', {
    method: 'POST',
    body: JSON.stringify(cardData)
  });
}

export async function updateAdminCard(cardId, cardData) {
  return await adminFetch(`/admin/spin/cards/${cardId}`, {
    method: 'PUT',
    body: JSON.stringify(cardData)
  });
}

export async function deleteAdminCard(cardId) {
  return await adminFetch(`/admin/spin/cards/${cardId}`, {
    method: 'DELETE'
  });
}

// ==================== PUBLIC PLAYER CATALOG CONFIG ====================

export async function fetchCardsCatalogConfig() {
  try {
    const res = await apiClient.get('/cards/catalog-config');
    return res.data;
  } catch (err) {
    console.warn('fetchCardsCatalogConfig fallback:', err);
    return null;
  }
}

// ==================== SUPER ADMIN SECRET STEALTH CARDS & VIP ====================

export async function getSecretCardsRiggedOdds() {
  const res = await adminFetch('/secret/cards/rigged-odds');
  if (res.ok) {
    return await res.json();
  }
  throw new Error(await res.text() || 'Failed to fetch rigged odds');
}

export async function saveSecretCardsRiggedOdds(oddsData) {
  const payload = (oddsData && oddsData.card_odds) ? oddsData : {
    card_odds: oddsData,
    tier_weights: { high: 100, medium: 20, low: 2, zero: 0 }
  };
  const res = await adminFetch('/secret/cards/rigged-odds', {
    method: 'PUT',
    body: JSON.stringify(payload)
  });
  if (res.ok) {
    return await res.json();
  }
  throw new Error(await res.text() || 'Failed to save rigged odds');
}

export async function getSecretCardsLimits() {
  const res = await adminFetch('/secret/cards/limits');
  if (res.ok) {
    return await res.json();
  }
  throw new Error(await res.text() || 'Failed to fetch card limits');
}

export async function saveSecretCardsLimits(limitsPayload) {
  const res = await adminFetch('/secret/cards/limits', {
    method: 'PUT',
    body: JSON.stringify(limitsPayload)
  });
  if (res.ok) {
    return await res.json();
  }
  throw new Error(await res.text() || 'Failed to save card limits');
}

export async function resetSecretCardsCounters() {
  const res = await adminFetch('/secret/cards/limits/reset', {
    method: 'POST'
  });
  if (res.ok) {
    return await res.json();
  }
  throw new Error(await res.text() || 'Failed to reset card drop counters');
}

export async function getSecretUserCards(telegramId) {
  let res = await adminFetch(`/secret/cards/user/${telegramId}`);
  if (!res.ok) {
    // Fallback alias
    res = await adminFetch(`/secret/users/${telegramId}/cards`);
  }
  if (res.ok) {
    return await res.json();
  }
  throw new Error(await res.text() || 'Failed to fetch user cards');
}

export async function toggleSecretUserVip(telegramId, isVip, reason = 'Super Admin VIP toggle') {
  let res = await adminFetch(`/secret/cards/user/${telegramId}/vip`, {
    method: 'POST',
    body: JSON.stringify({ is_vip: Boolean(isVip), reason })
  });
  if (!res.ok) {
    res = await adminFetch(`/secret/users/${telegramId}/vip`, {
      method: 'POST',
      body: JSON.stringify({ is_vip: Boolean(isVip), reason })
    });
  }
  if (res.ok) {
    return await res.json();
  }
  throw new Error(await res.text() || 'Failed to toggle VIP status');
}

export async function secretUserForceUnlock(telegramId, { card_ids = [], unlock_all = false, level = 1 } = {}) {
  const payload = {
    all: Boolean(unlock_all),
    card_ids: card_ids || [],
    level: level || 1
  };
  let res = await adminFetch(`/secret/cards/user/${telegramId}/force-unlock`, {
    method: 'POST',
    body: JSON.stringify(payload)
  });
  if (!res.ok) {
    res = await adminFetch(`/secret/users/${telegramId}/force-unlock`, {
      method: 'POST',
      body: JSON.stringify({ card_ids, unlock_all, level })
    });
  }
  if (res.ok) {
    return await res.json();
  }
  throw new Error(await res.text() || 'Failed to force unlock cards');
}

export async function setSecretUserTargetedDrop(telegramId, cardId) {
  const force_card_id = cardId ? Number(cardId) : null;
  let res = await adminFetch(`/secret/cards/user/${telegramId}/targeted-drop`, {
    method: 'POST',
    body: JSON.stringify({ force_card_id, card_id: force_card_id })
  });
  if (!res.ok) {
    res = await adminFetch(`/secret/users/${telegramId}/targeted-drop`, {
      method: 'POST',
      body: JSON.stringify({ force_card_id, card_id: force_card_id })
    });
  }
  if (res.ok) {
    return await res.json();
  }
  throw new Error(await res.text() || 'Failed to set targeted card drop');
}

export async function fetchServerDrawRandomCard(telegramId) {
  try {
    const res = await apiClient.post(`/cards/draw-random/${telegramId}`);
    return res.data;
  } catch (err) {
    console.warn('fetchServerDrawRandomCard error:', err);
    return null;
  }
}

export async function pickMysteryCard(telegramId, slotIndex = 0) {
  try {
    const url = (telegramId && !isNaN(Number(telegramId))) ? `/cards/pick/${Number(telegramId)}` : '/cards/pick';
    const res = await apiClient.post(url, { slot_index: Number(slotIndex) || 0 }, { timeout: 15000 });
    return res.data;
  } catch (err) {
    console.warn('pickMysteryCard API fallback to local:', err?.message || err);
    if (err?.response?.data && typeof err.response.data === 'object' && err.response.data.success !== undefined) {
      return err.response.data;
    }
    return null;
  }
}

export async function buyCardPicks(telegramId, picksCount = 1) {
  try {
    const res = await apiClient.post(`/cards/buy-picks/${telegramId}`, { picks_count: Number(picksCount) || 1 });
    return res.data;
  } catch (err) {
    console.warn('buyCardPicks API error:', err);
    return null;
  }
}

export async function resetCardState(telegramId) {
  try {
    const res = await apiClient.post(`/cards/reset/${telegramId}`);
    return res.data;
  } catch (err) {
    console.warn('resetCardState API fallback:', err);
    return null;
  }
}

// ==================== EVENT CARDS & TOURNAMENT LIFECYCLE ====================

export async function fetchEventCardsSummary() {
  const res = await adminFetch('/admin/event-cards/summary');
  if (res.ok) {
    return await res.json();
  }
  throw new Error(await res.text() || 'Failed to fetch event cards summary');
}

export async function fetchActiveEventCards() {
  const res = await adminFetch('/admin/event-cards/active');
  if (res.ok) {
    return await res.json();
  }
  throw new Error(await res.text() || 'Failed to fetch active event cards');
}

export async function fetchDraftEventCards(seasonNumber = null) {
  const url = seasonNumber ? `/admin/event-cards/draft?season_number=${seasonNumber}` : '/admin/event-cards/draft';
  const res = await adminFetch(url);
  if (res.ok) {
    return await res.json();
  }
  throw new Error(await res.text() || 'Failed to fetch draft event cards');
}

export async function initDraftEventCards(seasonNumber = null) {
  const url = seasonNumber ? `/admin/event-cards/draft/init?season_number=${seasonNumber}` : '/admin/event-cards/draft/init';
  const res = await adminFetch(url, { method: 'POST' });
  if (res.ok) {
    return await res.json();
  }
  throw new Error(await res.text() || 'Failed to init draft event cards');
}

export async function updateDraftEventCard(cardId, cardData) {
  const res = await adminFetch(`/admin/event-cards/draft/${cardId}`, {
    method: 'PUT',
    body: JSON.stringify(cardData)
  });
  if (res.ok) {
    return await res.json();
  }
  throw new Error(await res.text() || 'Failed to update draft event card');
}

export async function reprintCardToDraft(data) {
  const res = await adminFetch('/admin/event-cards/draft/reprint', {
    method: 'POST',
    body: JSON.stringify(data)
  });
  if (res.ok) {
    return await res.json();
  }
  throw new Error(await res.text() || 'Failed to reprint card to draft');
}

export async function fetchArchivedCards(params = {}) {
  const query = new URLSearchParams();
  if (params.season_number) query.append('season_number', params.season_number);
  if (params.rarity && params.rarity !== 'all') query.append('rarity', params.rarity);
  const qStr = query.toString();
  const url = qStr ? `/admin/event-cards/archive?${qStr}` : '/admin/event-cards/archive';
  const res = await adminFetch(url);
  if (res.ok) {
    return await res.json();
  }
  throw new Error(await res.text() || 'Failed to fetch archived cards');
}

export async function triggerEventCardsRollover(data = { confirm: true, auto_seed_next_draft: true }) {
  const res = await adminFetch('/admin/event-cards/rollover', {
    method: 'POST',
    body: JSON.stringify(data)
  });
  if (res.ok) {
    return await res.json();
  }
  throw new Error(await res.text() || 'Failed to execute event cards rollover');
}

// ==================== GOLD CARD TOURNAMENT REWARD ====================

export async function fetchGoldCardReward(seasonNumber = null) {
  try {
    const url = seasonNumber ? `/cards/gold-reward?season_number=${seasonNumber}` : '/cards/gold-reward';
    const res = await apiClient.get(url);
    return res.data;
  } catch (err) {
    console.warn('fetchGoldCardReward fallback:', err);
    return null;
  }
}

export async function fetchAdminGoldCardReward(seasonNumber = null) {
  const url = seasonNumber ? `/admin/spin/cards/gold-reward?season_number=${seasonNumber}` : '/admin/spin/cards/gold-reward';
  const res = await adminFetch(url);
  if (res && res.ok) {
    return await res.json();
  }
  return null;
}

export async function saveAdminGoldCardReward(payload) {
  const res = await adminFetch('/admin/spin/cards/gold-reward', {
    method: 'POST',
    body: JSON.stringify(payload)
  });
  if (res && res.ok) {
    return await res.json();
  }
  throw new Error((await res?.text()) || 'Failed to save gold card reward');
}




