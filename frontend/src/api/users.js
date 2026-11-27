import { apiClient, setPlayerToken } from './client';

export async function authUser(authData) {
  const res = await apiClient.post('/users/auth', authData);
  if (res.data?.access_token) {
    setPlayerToken(res.data.access_token);
  }
  return res.data?.user || res.data;
}

export async function submitOnboarding(payload) {
  const res = await apiClient.post('/users/onboarding', payload);
  return res.data;
}

export async function getPublicOnboardingQuestions() {
  const res = await apiClient.get('/users/onboarding-questions');
  return res.data;
}

export async function getUserProfile(telegramId) {
  const url = telegramId ? `/users/me/${telegramId}` : '/users/me';
  const res = await apiClient.get(url);
  return res.data;
}

export async function updateUserProfile(telegramId, payload) {
  const url = telegramId ? `/users/me/${telegramId}` : '/users/me';
  const res = await apiClient.patch(url, payload);
  return res.data;
}

export async function getLeaderboard(limit = 100, fps = null, weapon = null, type = 'coins') {
  const params = { limit, type };
  if (fps && fps !== 'all' && fps !== 'barchasi') {
    params.fps = fps;
  }
  if (weapon && weapon !== 'all' && weapon !== 'barchasi') {
    params.weapon = weapon;
  }
  const res = await apiClient.get('/users/leaderboard', { params });
  return res.data;
}
