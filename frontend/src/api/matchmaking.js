import { apiClient, API_BASE, getPlayerToken } from './client';

export async function joinQueue(telegramId, server = 'Yevropa', device = 'Telefon', weapon = 'M416', hostPreference = 'any') {
  const res = await apiClient.post('/matchmaking/join', {
    telegram_id: telegramId,
    server,
    device,
    weapon,
    host_preference: hostPreference,
  });
  return res.data;
}

export async function leaveQueue(telegramId) {
  const res = await apiClient.post('/matchmaking/leave', {
    telegram_id: telegramId,
  });
  return res.data;
}

export async function getQueueStatus(telegramId) {
  const res = await apiClient.get('/matchmaking/status', {
    params: { telegram_id: telegramId },
  });
  return res.data;
}

export async function getMatchDetail(matchId, telegramId) {
  const res = await apiClient.get(`/matchmaking/matches/${matchId}`, {
    params: { telegram_id: telegramId },
  });
  return res.data;
}

export async function updateRoomCode(matchId, telegramId, roomCode) {
  const res = await apiClient.post(`/matchmaking/matches/${matchId}/room-code`, {
    telegram_id: telegramId,
    room_code: roomCode,
  });
  return res.data;
}

export async function submitScreenshot(matchId, telegramId, imageBase64, imageUrl = null, bypassTimer = false, expectedHostIgn = null, expectedGuestIgn = null) {
  const res = await apiClient.post(`/matchmaking/matches/${matchId}/submit-screenshot`, {
    telegram_id: telegramId,
    image_base64: imageBase64,
    image_url: imageUrl,
    bypass_timer: bypassTimer,
    expected_host_ign: expectedHostIgn,
    expected_guest_ign: expectedGuestIgn,
  }, {
    timeout: 60000 // 60s timeout to allow full OpenAI GPT-4o Vision analysis
  });
  return res.data;
}

export async function reportAfk(matchId, telegramId, reason = 'Raqib kelmadi') {
  const res = await apiClient.post(`/matchmaking/matches/${matchId}/report-afk`, {
    telegram_id: telegramId,
    reason,
  });
  return res.data;
}

export async function forfeitMatch(matchId, telegramId) {
  const res = await apiClient.post(`/matchmaking/matches/${matchId}/forfeit`, {
    telegram_id: telegramId,
  });
  return res.data;
}

export async function getMatchHistory(telegramId, limit = 20) {
  try {
    const res = await apiClient.get(`/matchmaking/matches/history/${telegramId}`, {
      params: { limit },
      timeout: 5000
    });
    return res.data;
  } catch (err) {
    console.warn("Match history API fetch fallback:", err);
    return [];
  }
}


export async function sendMatchChatMessage(matchId, text) {
  const res = await apiClient.post(`/matchmaking/matches/${matchId}/chat`, {
    text,
  });
  return res.data;
}

export async function getMatchChatHistory(matchId) {
  try {
    const res = await apiClient.get(`/matchmaking/matches/${matchId}/chat`);
    return res.data?.messages || [];
  } catch (err) {
    console.warn("Failed to fetch match chat history:", err);
    return [];
  }
}

export function subscribeSSE(telegramId, onEvent, onError) {
  const token = getPlayerToken();
  const tokenQuery = token ? `?token=${encodeURIComponent(token)}` : '';
  const sseUrl = `${API_BASE}/matchmaking/events/${telegramId}${tokenQuery}`;
  const eventSource = new EventSource(sseUrl);

  const handleData = (eventName, rawData) => {
    try {
      const data = JSON.parse(rawData);
      if (onEvent) onEvent({ event: eventName || data.event, ...data });
    } catch {
      // Ignored heartbeat or raw string
    }
  };

  eventSource.onmessage = (event) => {
    handleData(null, event.data);
  };

  const knownEvents = [
    'match_found',
    'room_code_updated',
    'chat_message',
    'match_completed',
    'match_settled',
    'match_cancelled',
    'afk_reported'
  ];

  knownEvents.forEach((eventName) => {
    eventSource.addEventListener(eventName, (e) => {
      handleData(eventName, e.data);
    });
  });

  eventSource.onerror = (err) => {
    if (onError) onError(err);
  };

  return eventSource;
}
