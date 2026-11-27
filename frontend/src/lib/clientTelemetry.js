/**
 * FX ARENA - Telegram Mini App Client Telemetry Radar
 * Captures unhandled JavaScript errors, WebGL context loss, AudioContext failures,
 * and promise rejections, sending throttled diagnostics to backend `system_issues`.
 */

import { API_BASE } from '../api/client';

const THROTTLE_WINDOW_MS = 60000; // 60s window per error signature
const sentErrorSignatures = new Map();

function getDeviceInfo() {
  if (typeof window === 'undefined') return {};
  const tg = window.Telegram?.WebApp;
  return {
    ua: navigator.userAgent ? navigator.userAgent.slice(0, 150) : '',
    screen: `${window.innerWidth}x${window.innerHeight}`,
    platform: tg?.platform || navigator.platform || 'web',
    tgVersion: tg?.version || 'browser',
    theme: tg?.colorScheme || 'dark',
  };
}

function getStoredTelegramId() {
  if (typeof window === 'undefined') return null;
  try {
    const raw = localStorage.getItem('fxtdm_user');
    if (raw) {
      const parsed = JSON.parse(raw);
      return parsed.telegram_id || parsed.id || null;
    }
  } catch (_) {}
  return null;
}

/**
 * Send client error report to backend telemetry.
 * Non-blocking, fails gracefully without throwing.
 */
export async function reportClientError(error, context = {}) {
  if (typeof window === 'undefined') return;

  try {
    const errorMessage = typeof error === 'string'
      ? error
      : (error?.message || error?.name || 'Unknown Client Error');
    const stackTrace = error?.stack || context.stack || '';
    const component = context.component || 'App';
    const severity = context.severity || 'P2';

    // Signature for client-side deduplication
    const signature = `${component}:${errorMessage.slice(0, 80)}`;
    const now = Date.now();
    const lastSent = sentErrorSignatures.get(signature) || 0;

    if (now - lastSent < THROTTLE_WINDOW_MS) {
      return; // Throttled, avoid flooding network
    }
    sentErrorSignatures.set(signature, now);

    // Limit map size to 100 entries to prevent memory growth
    if (sentErrorSignatures.size > 100) {
      const oldestKey = sentErrorSignatures.keys().next().value;
      sentErrorSignatures.delete(oldestKey);
    }

    const payload = {
      error_message: errorMessage.slice(0, 500),
      stack_trace: String(stackTrace).slice(0, 3000),
      component: component.slice(0, 64),
      source_url: window.location.href.slice(0, 256),
      device_info: getDeviceInfo(),
      telegram_id: context.telegram_id || getStoredTelegramId(),
      severity: severity,
    };

    const targetUrl = `${API_BASE}/system/client-telemetry`;

    // Try sendBeacon first if payload fits, fallback to fetch with keepalive
    let sent = false;
    if (navigator.sendBeacon) {
      try {
        const blob = new Blob([JSON.stringify(payload)], { type: 'application/json' });
        sent = navigator.sendBeacon(targetUrl, blob);
      } catch (_) {}
    }

    if (!sent) {
      fetch(targetUrl, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
        keepalive: true,
      }).catch(() => {});
    }
  } catch (err) {
    // Telemetry must never crash the host application
    console.debug('[Telemetry] Internal error reporting failure:', err);
  }
}

/**
 * Initialize global error hooks in the window.
 */
export function initClientTelemetry() {
  if (typeof window === 'undefined' || window.__fxTelemetryInitialized) return;
  window.__fxTelemetryInitialized = true;

  // 1. Unhandled JavaScript runtime errors
  window.addEventListener('error', (event) => {
    // Ignore benign cross-origin script errors or ad blockers
    if (event.message === 'Script error.' && !event.filename) return;

    reportClientError(event.error || event.message, {
      component: event.filename ? event.filename.split('/').pop() : 'GlobalError',
      stack: event.error?.stack || `${event.filename}:${event.lineno}:${event.colno}`,
      severity: 'P2',
    });
  });

  // 2. Unhandled Promise Rejections
  window.addEventListener('unhandledrejection', (event) => {
    const reason = event.reason;
    const msg = reason?.message || String(reason || 'Unhandled Promise Rejection');

    // Skip benign cancelled requests
    if (msg.includes('canceled') || msg.includes('aborted')) return;

    reportClientError(reason || msg, {
      component: 'PromiseRejection',
      stack: reason?.stack || '',
      severity: 'P2',
    });
  });

  // Expose global helper for components (ThreeCoin, soundManager)
  window.reportFxClientError = reportClientError;
  console.info('📡 [FX Telemetry] Client-side Error Radar initialized.');
}
