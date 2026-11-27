import { apiClient } from './client';

export async function fetchTasks(telegramId) {
  const response = await apiClient.get('/tasks/', {
    params: { 
      telegram_id: telegramId,
      _t: Date.now() // Cache-busting for iOS WebKit & Safari
    }
  });
  return response.data;
}

export async function startTaskApi(taskId, telegramId) {
  const response = await apiClient.post(`/tasks/${taskId}/start`, {
    telegram_id: telegramId
  });
  return response.data;
}

export async function verifyTelegramTaskApi(taskId, telegramId) {
  const response = await apiClient.post(`/tasks/${taskId}/verify-telegram`, {
    telegram_id: telegramId
  });
  return response.data;
}

export async function verifyYouTubeTaskApi(taskId, telegramId, watchedSeconds) {
  const response = await apiClient.post(`/tasks/${taskId}/verify-youtube`, {
    telegram_id: telegramId,
    watched_seconds: watchedSeconds
  });
  return response.data;
}

export async function verifyTimerTaskApi(taskId, telegramId) {
  const response = await apiClient.post(`/tasks/${taskId}/verify-timer`, {
    telegram_id: telegramId
  });
  return response.data;
}

export async function verifyScreenshotTaskApi(taskId, telegramId, file, language = 'uz') {
  const formData = new FormData();
  formData.append('telegram_id', telegramId);
  formData.append('language', language);
  formData.append('file', file);

  const response = await apiClient.post(`/tasks/${taskId}/verify-screenshot`, formData, {
    headers: {
      'Content-Type': 'multipart/form-data'
    },
    timeout: 35000
  });
  return response.data;
}
