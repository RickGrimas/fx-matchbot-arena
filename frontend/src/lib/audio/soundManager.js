/**
 * Fx TDM Matchbot - High Performance Web Audio Sound Engine
 * Zero-asset procedural synthesis + AudioContext lifecycle management + Telegram Haptics
 */

class SoundEngine {
  constructor() {
    this.ctx = null;
    this.isUnlocked = false;
    this.isMuted = false;
    this.volume = 0.75;

    this.masterBus = null;
    this.compressor = null;
    this.masterGain = null;
    this.heartbeatTimer = null;
    this.radarTimer = null;
    this.radarLoopBuffer = null;
    this.radarBufferSampleRate = 0;
    this.currentRadarSource = null;
    this.currentRadarGain = null;
    this.radarHapticTimer = null;
    this.revolverCylinderBuffer = null;
    this.revolverBufferSampleRate = 0;
    this.revolverClickTimes = [];
    this.currentWheelSource = null;
    this.wheelSpinRaf = null;
    this.wheelSpinActive = false;
    this.wheelSpinTimeout = null;

    // Background Music (BGM) state - Classic PUBG Mobile Theme
    this.bgmAudio = null;
    this.isBgmMuted = false;
    this.bgmVolume = 0.35; // Default 35% for pleasant background ambiance
    this.isBgmPlaying = false;
    this.isBgmSuppressed = false; // Suppresses BGM specifically in Admin Panel
    this.bgmGainNode = null;
    this.bgmMediaSource = null;

    // iOS Specific Audio Session & Silent Switch bypass state
    this.iosSessionUnlocked = false;
    this.iosSilentAudio = null;
    this.isHapticEnabled = typeof window !== 'undefined'
      ? localStorage.getItem('fx_haptics_enabled') !== 'false'
      : true;

    // Load initial settings from localStorage
    if (typeof window !== 'undefined') {
      try {
        const savedMute = localStorage.getItem('fx_sfx_muted');
        if (savedMute !== null) this.isMuted = savedMute === 'true';

        const savedVol = localStorage.getItem('fx_sfx_volume');
        if (savedVol !== null) this.volume = Math.max(0, Math.min(1, parseFloat(savedVol)));

        const savedBgmMute = localStorage.getItem('fx_bgm_muted');
        if (savedBgmMute !== null) this.isBgmMuted = savedBgmMute === 'true';

        const savedBgmVol = localStorage.getItem('fx_bgm_volume');
        if (savedBgmVol !== null) this.bgmVolume = Math.max(0, Math.min(1, parseFloat(savedBgmVol)));
      } catch (e) {
        console.warn('[SoundEngine] Could not read localStorage:', e);
      }

      // iOS background/foreground recovery & Telegram tab management
      const handleResume = () => {
        this.handleForegroundResume();
      };

      if (typeof document !== 'undefined') {
        document.addEventListener('visibilitychange', () => {
          if (document.hidden) {
            this.pauseBgm();
            this.stopHeartbeat();
            this.stopRadarSearch();
            this.stopWheelSpin();
            if (this.ctx && this.ctx.state === 'running') {
              this.ctx.suspend().catch(() => {});
            }
          } else {
            handleResume();
          }
        });
      }

      window.addEventListener('pageshow', handleResume);
      window.addEventListener('focus', handleResume);
    }
  }

  /**
   * Recovers audio session when returning from iOS lock screen or switching apps
   */
  handleForegroundResume() {
    if (this.ctx && (this.ctx.state === 'suspended' || this.ctx.state === 'interrupted') && !this.isMuted) {
      const p = this.ctx.resume();
      if (p && typeof p.catch === 'function') p.catch(() => {});
    }
    if (this.isBgmAllowed() && !this.isBgmMuted && this.isBgmPlaying && this.bgmAudio && this.bgmVolume > 0 && this.bgmAudio.paused) {
      const p = this.bgmAudio.play();
      if (p && typeof p.catch === 'function') p.catch(() => {});
    }
  }

  /**
   * Check whether BGM is allowed to play in the current context.
   * Strictly disallows BGM in Admin Panel (/admin, #admin, #secret, or when suppressed).
   */
  isBgmAllowed() {
    if (this.isBgmSuppressed) return false;
    if (typeof window !== 'undefined') {
      const path = window.location.pathname || '';
      const hash = window.location.hash || '';
      if (path.startsWith('/admin') || hash.startsWith('#admin') || hash === '#secret') {
        return false;
      }
    }
    return true;
  }

  /**
   * Programmatically suppress or restore BGM (e.g., when entering/exiting Admin Panel)
   */
  setBgmSuppressed(val) {
    this.isBgmSuppressed = Boolean(val);
    if (this.isBgmSuppressed) {
      this.pauseBgm();
    } else if (!this.isBgmMuted && this.bgmVolume > 0 && !this.isBgmPlaying && this.isBgmAllowed()) {
      this.playBgm();
    }
  }

  /**
   * Master Limiter & Anti-Clipping Audio Bus
   */
  getMasterOutput(ctx) {
    if (!this.masterBus || this.masterCtx !== ctx) {
      this.masterCtx = ctx;

      // Dynamics Compressor (Limiter / anti-clipping for fast multi-taps)
      this.compressor = ctx.createDynamicsCompressor();
      this.compressor.threshold.setValueAtTime(-10, ctx.currentTime);
      this.compressor.knee.setValueAtTime(6, ctx.currentTime);
      this.compressor.ratio.setValueAtTime(8, ctx.currentTime);
      this.compressor.attack.setValueAtTime(0.002, ctx.currentTime);
      this.compressor.release.setValueAtTime(0.12, ctx.currentTime);

      this.masterGain = ctx.createGain();
      const currentVol = this.isMuted ? 0 : this.volume;
      this.masterGain.gain.setValueAtTime(currentVol, ctx.currentTime);

      this.compressor.connect(this.masterGain);
      this.masterGain.connect(ctx.destination);
      this.masterBus = this.compressor;
    }
    return this.masterBus;
  }

  /**
   * Initializes / gets running AudioContext with iOS fallback and interruption auto-recovery.
   */
  getContext() {
    if (typeof window === 'undefined') return null;

    if (!this.ctx) {
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (!AudioCtx) return null;
      try {
        this.ctx = new AudioCtx({ latencyHint: 'interactive' });
      } catch (e) {
        this.ctx = new AudioCtx();
      }

      // Auto-recover from iOS audio interruption (incoming call, Siri, lockscreen)
      try {
        this.ctx.addEventListener('statechange', () => {
          if (this.ctx && (this.ctx.state === 'suspended' || this.ctx.state === 'interrupted') && !this.isMuted && this.isUnlocked) {
            const p = this.ctx.resume();
            if (p && typeof p.catch === 'function') p.catch(() => {});
          }
        });
      } catch (e) {}
    }

    if (this.ctx.state === 'suspended' || this.ctx.state === 'interrupted') {
      const p = this.ctx.resume();
      if (p && typeof p.catch === 'function') p.catch(() => {});
    }

    return this.ctx;
  }

  /**
   * iOS Silent Switch Bypass & Audio Session Activator.
   * Plays a 0.05s silent HTML5 audio clip with playsinline to force iOS WebKit
   * into AVAudioSessionCategoryPlayback, allowing AudioContext SFX to be heard
   * through the iPhone speaker even when the physical silent switch is ON.
   */
  unlockIosAudioSession() {
    if (typeof window === 'undefined' || this.iosSessionUnlocked) return;
    try {
      if (!this.iosSilentAudio) {
        this.iosSilentAudio = new Audio('data:audio/wav;base64,UklGRjgAAABXQVZFZm10IBAAAAABAAEARKwAAIhYAQACABAAZGF0YRQAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA==');
        this.iosSilentAudio.playsInline = true;
        this.iosSilentAudio.setAttribute('playsinline', '');
        this.iosSilentAudio.setAttribute('webkit-playsinline', '');
        this.iosSilentAudio.volume = 0.01;
      }
      const p = this.iosSilentAudio.play();
      if (p !== undefined && typeof p.then === 'function') {
        p.then(() => {
          this.iosSessionUnlocked = true;
          if (this.iosSilentAudio) {
            this.iosSilentAudio.pause();
            this.iosSilentAudio.src = '';
            this.iosSilentAudio = null;
          }
        }).catch(() => {});
      }
    } catch (e) {}
  }

  /**
   * Unlocks audio on mobile / Telegram WebApp user tap synchronously.
   */
  unlock() {
    if (typeof window === 'undefined') return true;

    const ctx = this.getContext();
    if (ctx) {
      if (ctx.state === 'suspended' || ctx.state === 'interrupted') {
        const p = ctx.resume();
        if (p && typeof p.catch === 'function') p.catch(() => {});
      }

      // Play 1-sample silent WebAudio buffer matching ctx.sampleRate
      try {
        const buffer = ctx.createBuffer(1, 1, ctx.sampleRate || 44100);
        const source = ctx.createBufferSource();
        source.buffer = buffer;
        source.connect(ctx.destination);
        source.start(0);
        source.stop(0.001);
      } catch (e) {}
    }

    // Force iOS WebKit into AVAudioSessionCategoryPlayback (bypasses iPhone silent switch)
    this.unlockIosAudioSession();

    // Start BGM on user gesture if not muted and not yet playing (strictly blocked in Admin Panel)
    if (this.isBgmAllowed() && !this.isBgmMuted && !this.isBgmPlaying && this.bgmAudio && this.bgmVolume > 0) {
      this.playBgm();
    }

    this.isUnlocked = true;
    return true;
  }

  setHapticEnabled(val) {
    this.isHapticEnabled = Boolean(val);
    if (typeof window !== 'undefined') {
      try {
        localStorage.setItem('fx_haptics_enabled', String(this.isHapticEnabled));
      } catch (e) {}
    }
  }

  /**
   * Universal Haptic Feedback Engine
   * Supports iOS Telegram WKWebView, Android Telegram WebApp, and HTML5 Vibration API fallback
   */
  triggerHaptic(type = 'light') {
    if (typeof window === 'undefined' || !this.isHapticEnabled) return;

    // 1. Primary: Telegram WebApp HapticFeedback (iOS WKWebView & Android Telegram)
    const tgHaptic = window.Telegram?.WebApp?.HapticFeedback;
    if (tgHaptic) {
      try {
        switch (type) {
          case 'light':
          case 'medium':
          case 'impact':
          case 'heavy':
          case 'rigid':
          case 'soft':
            tgHaptic.impactOccurred(type === 'impact' ? 'medium' : type);
            return;
          case 'success':
          case 'warning':
          case 'error':
            tgHaptic.notificationOccurred(type);
            return;
          case 'selection':
            tgHaptic.selectionChanged();
            return;
        }
      } catch (e) {}
    }

    // 2. Universal Fallback: HTML5 Vibration API (Android Chrome & mobile browsers outside Telegram)
    if (typeof navigator !== 'undefined' && typeof navigator.vibrate === 'function') {
      try {
        switch (type) {
          case 'light':
          case 'soft':
            navigator.vibrate(10);
            break;
          case 'medium':
          case 'selection':
            navigator.vibrate(22);
            break;
          case 'heavy':
          case 'rigid':
            navigator.vibrate(45);
            break;
          case 'success':
            navigator.vibrate([20, 40, 30]);
            break;
          case 'warning':
            navigator.vibrate([35, 50, 35]);
            break;
          case 'error':
            navigator.vibrate([45, 60, 45, 60, 45]);
            break;
          default:
            navigator.vibrate(15);
            break;
        }
      } catch (e) {}
    }
  }

  /**
   * Play any sound effect by ID with auto-resume for iOS
   */
  play(soundId = 'tap', options = {}) {
    if (this.isMuted || typeof window === 'undefined') return;

    const ctx = this.getContext();
    if (!ctx) return;

    // Pitch detune factor (±4% for organic feel)
    const pitchJitter = options.pitchShift !== false ? 1 + (Math.random() - 0.5) * 0.08 : 1;
    const effVolume = this.volume * (options.volumeMult !== undefined ? options.volumeMult : 1);

    const now = ctx.currentTime;

    switch (soundId) {
      case 'tap':
      case 'click':
        this.synthTap(ctx, now, pitchJitter, effVolume);
        if (options.haptic !== false) this.triggerHaptic('light');
        break;

      case 'click_heavy':
      case 'action':
        this.synthHeavyClick(ctx, now, pitchJitter, effVolume);
        if (options.haptic !== false) this.triggerHaptic('medium');
        break;

      case 'tab_switch':
      case 'tab':
        this.synthTabSwitch(ctx, now, pitchJitter, effVolume);
        if (options.haptic !== false) this.triggerHaptic('selection');
        break;

      case 'toggle_on':
        this.synthToggle(ctx, now, true, effVolume);
        if (options.haptic !== false) this.triggerHaptic('light');
        break;

      case 'toggle_off':
        this.synthToggle(ctx, now, false, effVolume);
        if (options.haptic !== false) this.triggerHaptic('light');
        break;

      case 'modal_open':
        this.synthSwoosh(ctx, now, 'in', effVolume);
        if (options.haptic !== false) this.triggerHaptic('light');
        break;

      case 'modal_close':
        this.synthSwoosh(ctx, now, 'out', effVolume);
        if (options.haptic !== false) this.triggerHaptic('light');
        break;

      case 'coin_tap':
      case 'coin_clink':
        this.synthCoinTap(ctx, now, pitchJitter, effVolume);
        if (options.haptic !== false) this.triggerHaptic('light');
        break;

      case 'coin':
      case 'reward':
        this.synthCoinTap(ctx, now, pitchJitter, effVolume);
        if (options.haptic !== false) this.triggerHaptic('light');
        break;

      case 'success':
        this.synthSuccess(ctx, now, effVolume);
        if (options.haptic !== false) this.triggerHaptic('success');
        break;

      case 'error':
      case 'reject':
        this.synthError(ctx, now, effVolume);
        if (options.haptic !== false) this.triggerHaptic('error');
        break;

      case 'countdown_tick':
        this.synthBeep(ctx, now, 440, 0.12, effVolume);
        if (options.haptic !== false) this.triggerHaptic('light');
        break;

      case 'countdown_go':
        this.synthBeep(ctx, now, 880, 0.35, effVolume * 1.2);
        if (options.haptic !== false) this.triggerHaptic('heavy');
        break;

      case 'card_flip':
        this.synthCardFlip(ctx, now, pitchJitter, effVolume);
        if (options.haptic !== false) this.triggerHaptic('light');
        break;

      case 'match_found':
      case 'target_locked':
        this.synthMatchFound(ctx, now, effVolume);
        if (options.haptic !== false) {
          this.triggerHaptic('heavy');
          setTimeout(() => {
            this.triggerHaptic('success');
          }, 220);
        }
        break;

      case 'radar_ping':
      case 'sonar_ping':
        this.synthRadarPing(ctx, now, effVolume);
        if (options.haptic !== false) this.triggerHaptic('light');
        break;

      case 'victory':
        this.synthVictory(ctx, now, effVolume);
        if (options.haptic !== false) this.triggerHaptic('success');
        break;

      case 'defeat':
        this.synthDefeat(ctx, now, effVolume);
        if (options.haptic !== false) this.triggerHaptic('error');
        break;

      case 'dispute':
      case 'alert':
        this.synthDispute(ctx, now, effVolume);
        if (options.haptic !== false) this.triggerHaptic('warning');
        break;

      case 'revolver_click':
      case 'wheel_tick':
        this.synthRevolverClick(ctx, now, pitchJitter, effVolume, false);
        if (options.haptic !== false) this.triggerHaptic('light');
        break;

      case 'revolver_lock':
        this.synthRevolverClick(ctx, now, pitchJitter, effVolume, true);
        if (options.haptic !== false) this.triggerHaptic('medium');
        break;

      default:
        this.synthTap(ctx, now, pitchJitter, effVolume);
        break;
    }
  }

  /* ---------------- PROCEDURAL SOUND SYNTHESIZERS ---------------- */

  // 1. Subtle Ceramic/Glass Micro-Click (35ms)
  synthTap(ctx, now, pitch, vol) {
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();

    osc.type = 'triangle';
    osc.frequency.setValueAtTime(1100 * pitch, now);
    osc.frequency.exponentialRampToValueAtTime(180, now + 0.035);

    gain.gain.setValueAtTime(0.22 * vol, now);
    gain.gain.exponentialRampToValueAtTime(0.001, now + 0.035);

    osc.connect(gain);
    gain.connect(this.getMasterOutput(ctx));

    osc.onended = () => {
      try { osc.disconnect(); gain.disconnect(); } catch (_) {}
    };

    osc.start(now);
    osc.stop(now + 0.035);
  }

  // 2. Heavy Tactical Mechanical Click (CS2/PUBG Button style)
  synthHeavyClick(ctx, now, pitch, vol) {
    // Metal click transient
    const osc1 = ctx.createOscillator();
    const gain1 = ctx.createGain();
    osc1.type = 'sawtooth';
    osc1.frequency.setValueAtTime(450 * pitch, now);
    osc1.frequency.exponentialRampToValueAtTime(80, now + 0.06);

    gain1.gain.setValueAtTime(0.28 * vol, now);
    gain1.gain.exponentialRampToValueAtTime(0.001, now + 0.06);

    osc1.connect(gain1);
    gain1.connect(this.getMasterOutput(ctx));
    osc1.onended = () => {
      try { osc1.disconnect(); gain1.disconnect(); } catch (_) {}
    };
    osc1.start(now);
    osc1.stop(now + 0.06);

    // Sub-thud body
    const osc2 = ctx.createOscillator();
    const gain2 = ctx.createGain();
    osc2.type = 'sine';
    osc2.frequency.setValueAtTime(120 * pitch, now);
    osc2.frequency.exponentialRampToValueAtTime(40, now + 0.08);

    gain2.gain.setValueAtTime(0.4 * vol, now);
    gain2.gain.exponentialRampToValueAtTime(0.001, now + 0.08);

    osc2.connect(gain2);
    gain2.connect(this.getMasterOutput(ctx));
    osc2.start(now);
    osc2.stop(now + 0.08);
  }

  // 3. Tab Switch Tick (Futuristic telemetry chirp)
  synthTabSwitch(ctx, now, pitch, vol) {
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();

    osc.type = 'sine';
    osc.frequency.setValueAtTime(850 * pitch, now);
    osc.frequency.exponentialRampToValueAtTime(1400 * pitch, now + 0.04);

    gain.gain.setValueAtTime(0.18 * vol, now);
    gain.gain.exponentialRampToValueAtTime(0.001, now + 0.04);

    osc.connect(gain);
    gain.connect(this.getMasterOutput(ctx));

    osc.start(now);
    osc.stop(now + 0.04);
  }

  // 4. Toggle Switch (Ascending on, Descending off)
  synthToggle(ctx, now, isOn, vol) {
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();

    osc.type = 'sine';
    const startF = isOn ? 440 : 880;
    const endF = isOn ? 880 : 440;

    osc.frequency.setValueAtTime(startF, now);
    osc.frequency.exponentialRampToValueAtTime(endF, now + 0.06);

    gain.gain.setValueAtTime(0.25 * vol, now);
    gain.gain.exponentialRampToValueAtTime(0.001, now + 0.06);

    osc.connect(gain);
    gain.connect(this.getMasterOutput(ctx));

    osc.start(now);
    osc.stop(now + 0.06);
  }

  // 5. Sci-Fi Swoosh / Modal Transition
  synthSwoosh(ctx, now, dir, vol) {
    const dur = 0.16;
    const osc = ctx.createOscillator();
    const filter = ctx.createBiquadFilter();
    const gain = ctx.createGain();

    osc.type = 'sawtooth';
    filter.type = 'lowpass';

    if (dir === 'in') {
      osc.frequency.setValueAtTime(140, now);
      osc.frequency.exponentialRampToValueAtTime(580, now + dur);
      filter.frequency.setValueAtTime(350, now);
      filter.frequency.exponentialRampToValueAtTime(2400, now + dur);
    } else {
      osc.frequency.setValueAtTime(580, now);
      osc.frequency.exponentialRampToValueAtTime(120, now + dur);
      filter.frequency.setValueAtTime(2400, now);
      filter.frequency.exponentialRampToValueAtTime(300, now + dur);
    }

    gain.gain.setValueAtTime(0.14 * vol, now);
    gain.gain.exponentialRampToValueAtTime(0.001, now + dur);

    osc.connect(filter);
    filter.connect(gain);
    gain.connect(this.getMasterOutput(ctx));

    osc.start(now);
    osc.stop(now + dur);
  }

  // 6. Realistic 3D Gold Coin Tap (Metal disc Bessel mode resonance & impact transient)
  synthCoinTap(ctx, now, pitch = 1.0, vol = 1.0) {
    const playHarmonic = (freq, startFreq, gainVal, dur, isTransient = false) => {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();

      osc.type = isTransient ? 'triangle' : 'sine';
      if (startFreq && startFreq !== freq) {
        osc.frequency.setValueAtTime(startFreq * pitch, now);
        osc.frequency.exponentialRampToValueAtTime(freq * pitch, now + dur);
      } else {
        osc.frequency.setValueAtTime(freq * pitch, now);
      }

      gain.gain.setValueAtTime(gainVal * vol, now);
      gain.gain.exponentialRampToValueAtTime(0.0001, now + dur);

      osc.connect(gain);
      gain.connect(this.getMasterOutput(ctx));

      osc.start(now);
      osc.stop(now + dur);
    };

    // 1. Fingernail / metal impact transient (4ms)
    playHarmonic(2400, 5200, 0.22, 0.004, true);

    // 2. Fundamental circular disc flexural mode (2560Hz, 110ms)
    playHarmonic(2560, null, 0.32, 0.11);

    // 3. First inharmonic overtone (4380Hz, 80ms)
    playHarmonic(4380, null, 0.20, 0.08);

    // 4. Dense core clink (1180Hz, 65ms)
    playHarmonic(1180, null, 0.15, 0.065);

    // 5. High gold sheen sparkle (7450Hz, 45ms)
    playHarmonic(7450, null, 0.12, 0.045);
  }

  synthCoin(ctx, now, vol) {
    this.synthCoinTap(ctx, now, 1.0 + (Math.random() - 0.5) * 0.08, vol);
  }

  // 7. Success Triad Chime
  synthSuccess(ctx, now, vol) {
    const notes = [523.25, 659.25, 783.99]; // C5, E5, G5
    notes.forEach((f, idx) => {
      const start = now + idx * 0.06;
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();

      osc.type = 'sine';
      osc.frequency.setValueAtTime(f, start);

      gain.gain.setValueAtTime(0.22 * vol, start);
      gain.gain.exponentialRampToValueAtTime(0.001, start + 0.35);

      osc.connect(gain);
      gain.connect(this.getMasterOutput(ctx));

      osc.start(start);
      osc.stop(start + 0.35);
    });
  }

  // 8. Error / Buzz Vibration
  synthError(ctx, now, vol) {
    const dur = 0.22;
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();

    osc.type = 'sawtooth';
    osc.frequency.setValueAtTime(110, now);
    osc.frequency.linearRampToValueAtTime(80, now + dur);

    gain.gain.setValueAtTime(0.24 * vol, now);
    gain.gain.exponentialRampToValueAtTime(0.001, now + dur);

    osc.connect(gain);
    gain.connect(this.getMasterOutput(ctx));

    osc.start(now);
    osc.stop(now + dur);
  }

  // 9. Countdown Beep
  synthBeep(ctx, now, freq, dur, vol) {
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();

    osc.type = 'sine';
    osc.frequency.setValueAtTime(freq, now);

    gain.gain.setValueAtTime(0.3 * vol, now);
    gain.gain.exponentialRampToValueAtTime(0.001, now + dur);

    osc.connect(gain);
    gain.connect(this.getMasterOutput(ctx));

    osc.start(now);
    osc.stop(now + dur);
  }

  // 10. Card Flip Snap
  synthCardFlip(ctx, now, pitch, vol) {
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();

    osc.type = 'triangle';
    osc.frequency.setValueAtTime(750 * pitch, now);
    osc.frequency.exponentialRampToValueAtTime(140, now + 0.05);

    gain.gain.setValueAtTime(0.25 * vol, now);
    gain.gain.exponentialRampToValueAtTime(0.001, now + 0.05);

    osc.connect(gain);
    gain.connect(this.getMasterOutput(ctx));

    osc.start(now);
    osc.stop(now + 0.05);
  }

  // 11. Target Lock / Match Found Serious Military Alert
  synthMatchFound(ctx, now, vol) {
    // Phase 1: High-urgency Target Lock Electronic Warning Beeps (PIP - PIP - PEEEEEEP!)
    const beeps = [
      { t: 0.00, f: 1200, d: 0.05, g: 0.28 },
      { t: 0.09, f: 1400, d: 0.05, g: 0.28 },
      { t: 0.18, f: 1850, d: 0.18, g: 0.35 }
    ];

    beeps.forEach(b => {
      const start = now + b.t;
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();

      osc.type = 'square';
      osc.frequency.setValueAtTime(b.f, start);

      gain.gain.setValueAtTime(b.g * vol, start);
      gain.gain.exponentialRampToValueAtTime(0.0001, start + b.d);

      osc.connect(gain);
      gain.connect(this.getMasterOutput(ctx));

      osc.start(start);
      osc.stop(start + b.d);
    });

    // Phase 2: Massive Tactical Brass War Horn (starting at t = 0.18s when target locks)
    const hornStart = now + 0.18;
    const hornDur = 0.85;

    // Heavy Sub-Bass Shockwave Drop (145Hz -> 30Hz)
    const sub = ctx.createOscillator();
    const subGain = ctx.createGain();
    sub.type = 'sine';
    sub.frequency.setValueAtTime(145, hornStart);
    sub.frequency.exponentialRampToValueAtTime(30, hornStart + 0.75);

    subGain.gain.setValueAtTime(0.42 * vol, hornStart);
    subGain.gain.exponentialRampToValueAtTime(0.0001, hornStart + 0.75);

    sub.connect(subGain);
    subGain.connect(this.getMasterOutput(ctx));
    sub.start(hornStart);
    sub.stop(hornStart + 0.75);

    // Deep Tactical Brass Power Chord: Low D2 (73.4Hz), A2 (110Hz), D3 (146.8Hz)
    [73.4, 110.0, 146.8].forEach((f, idx) => {
      const osc = ctx.createOscillator();
      const filter = ctx.createBiquadFilter();
      const gain = ctx.createGain();

      osc.type = 'sawtooth';
      osc.frequency.setValueAtTime(f, hornStart);

      filter.type = 'lowpass';
      filter.frequency.setValueAtTime(320, hornStart);
      filter.frequency.exponentialRampToValueAtTime(2400, hornStart + 0.08);
      filter.frequency.exponentialRampToValueAtTime(420, hornStart + hornDur);

      const chordGain = (0.22 - idx * 0.04) * vol;
      gain.gain.setValueAtTime(chordGain, hornStart);
      gain.gain.exponentialRampToValueAtTime(0.0001, hornStart + hornDur);

      osc.connect(filter);
      filter.connect(gain);
      gain.connect(this.getMasterOutput(ctx));

      osc.start(hornStart);
      osc.stop(hornStart + hornDur);
    });
  }

  // 12. Victory Fanfare (4-note triumphant brass stinger)
  synthVictory(ctx, now, vol) {
    const notes = [
      { f: 523.25, t: 0, d: 0.16 },    // C5
      { f: 659.25, t: 0.15, d: 0.16 }, // E5
      { f: 783.99, t: 0.30, d: 0.22 }, // G5
      { f: 1046.50, t: 0.48, d: 0.75 } // C6 (Golden sustained climax)
    ];

    notes.forEach(({ f, t, d }) => {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();

      osc.type = 'triangle';
      osc.frequency.setValueAtTime(f, now + t);

      gain.gain.setValueAtTime(0.32 * vol, now + t);
      gain.gain.exponentialRampToValueAtTime(0.001, now + t + d);

      osc.connect(gain);
      gain.connect(this.getMasterOutput(ctx));

      osc.start(now + t);
      osc.stop(now + t + d);
    });
  }

  // 13. Defeat Somber Drone
  synthDefeat(ctx, now, vol) {
    const dur = 1.1;
    const osc = ctx.createOscillator();
    const filter = ctx.createBiquadFilter();
    const gain = ctx.createGain();

    osc.type = 'sawtooth';
    osc.frequency.setValueAtTime(98, now); // Low G2
    osc.frequency.exponentialRampToValueAtTime(45, now + dur);

    filter.type = 'lowpass';
    filter.frequency.setValueAtTime(400, now);
    filter.frequency.exponentialRampToValueAtTime(80, now + dur);

    gain.gain.setValueAtTime(0.28 * vol, now);
    gain.gain.exponentialRampToValueAtTime(0.001, now + dur);

    osc.connect(filter);
    filter.connect(gain);
    gain.connect(this.getMasterOutput(ctx));

    osc.start(now);
    osc.stop(now + dur);
  }

  // 14. Dispute Alert Klaxon
  synthDispute(ctx, now, vol) {
    for (let i = 0; i < 2; i++) {
      const start = now + (i * 0.24);
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();

      osc.type = 'square';
      osc.frequency.setValueAtTime(740, start);
      osc.frequency.linearRampToValueAtTime(520, start + 0.18);

      gain.gain.setValueAtTime(0.2 * vol, start);
      gain.gain.exponentialRampToValueAtTime(0.001, start + 0.18);

      osc.connect(gain);
      gain.connect(this.getMasterOutput(ctx));

      osc.start(start);
      osc.stop(start + 0.18);
    }
  }

  // 15. Revolver Cylinder Ratchet / Mechanical Wheel Click (Jarangdor & Crisp Metallic)
  synthRevolverClick(ctx, now, pitch = 1.0, vol = 1.0, isFinal = false) {
    if (isFinal) {
      // Final solid metallic cylinder lock into battery alignment (Resounding KLIK-CHING!)
      // 1. High metallic latch snap (8.6 kHz -> 4.8 kHz)
      const osc1 = ctx.createOscillator();
      const gain1 = ctx.createGain();
      osc1.type = 'triangle';
      osc1.frequency.setValueAtTime(8600 * pitch, now);
      osc1.frequency.exponentialRampToValueAtTime(4800 * pitch, now + 0.016);
      gain1.gain.setValueAtTime(0.42 * vol, now);
      gain1.gain.exponentialRampToValueAtTime(0.001, now + 0.016);
      osc1.connect(gain1);
      gain1.connect(this.getMasterOutput(ctx));
      osc1.onended = () => { try { osc1.disconnect(); gain1.disconnect(); } catch (_) {} };
      osc1.start(now);
      osc1.stop(now + 0.016);

      // 2. Jarangdor primary metallic chime (4.8 kHz -> 3.3 kHz lingering ring)
      const osc2 = ctx.createOscillator();
      const gain2 = ctx.createGain();
      osc2.type = 'sine';
      osc2.frequency.setValueAtTime(4800 * pitch, now);
      osc2.frequency.exponentialRampToValueAtTime(3300 * pitch, now + 0.14);
      gain2.gain.setValueAtTime(0.55 * vol, now);
      gain2.gain.exponentialRampToValueAtTime(0.001, now + 0.14);
      osc2.connect(gain2);
      gain2.connect(this.getMasterOutput(ctx));
      osc2.onended = () => { try { osc2.disconnect(); gain2.disconnect(); } catch (_) {} };
      osc2.start(now);
      osc2.stop(now + 0.14);

      // 3. Lingering bell overtone (7.4 kHz ring)
      const osc3 = ctx.createOscillator();
      const gain3 = ctx.createGain();
      osc3.type = 'sine';
      osc3.frequency.setValueAtTime(7400 * pitch, now);
      gain3.gain.setValueAtTime(0.35 * vol, now);
      gain3.gain.exponentialRampToValueAtTime(0.001, now + 0.09);
      osc3.connect(gain3);
      gain3.connect(this.getMasterOutput(ctx));
      osc3.onended = () => { try { osc3.disconnect(); gain3.disconnect(); } catch (_) {} };
      osc3.start(now);
      osc3.stop(now + 0.09);

      // 4. Hardened steel chassis (1.68 kHz crisp acoustic)
      const osc4 = ctx.createOscillator();
      const gain4 = ctx.createGain();
      osc4.type = 'triangle';
      osc4.frequency.setValueAtTime(1680 * pitch, now);
      osc4.frequency.exponentialRampToValueAtTime(1150 * pitch, now + 0.045);
      gain4.gain.setValueAtTime(0.35 * vol, now);
      gain4.gain.exponentialRampToValueAtTime(0.001, now + 0.045);
      osc4.connect(gain4);
      gain4.connect(this.getMasterOutput(ctx));
      osc4.onended = () => { try { osc4.disconnect(); gain4.disconnect(); } catch (_) {} };
      osc4.start(now);
      osc4.stop(now + 0.045);
      return;
    }

    // Single Crisp Metallic Detent Ratchet Ping (Pawl catching steel tooth)
    // 1. Ultra-sharp contact transient snap (9.2 kHz -> 4.2 kHz)
    const osc1 = ctx.createOscillator();
    const gain1 = ctx.createGain();
    osc1.type = 'triangle';
    osc1.frequency.setValueAtTime(9200 * pitch, now);
    osc1.frequency.exponentialRampToValueAtTime(4200 * pitch, now + 0.008);
    gain1.gain.setValueAtTime(0.35 * vol, now);
    gain1.gain.exponentialRampToValueAtTime(0.001, now + 0.008);
    osc1.connect(gain1);
    gain1.connect(this.getMasterOutput(ctx));
    osc1.onended = () => { try { osc1.disconnect(); gain1.disconnect(); } catch (_) {} };
    osc1.start(now);
    osc1.stop(now + 0.008);

    // 2. Primary Jarangdor Ringing Chime (4.15 kHz resonant ring)
    const osc2 = ctx.createOscillator();
    const gain2 = ctx.createGain();
    osc2.type = 'sine';
    osc2.frequency.setValueAtTime(4150 * pitch, now);
    osc2.frequency.exponentialRampToValueAtTime(3600 * pitch, now + 0.038);
    gain2.gain.setValueAtTime(0.48 * vol, now);
    gain2.gain.exponentialRampToValueAtTime(0.001, now + 0.038);
    osc2.connect(gain2);
    gain2.connect(this.getMasterOutput(ctx));
    osc2.onended = () => { try { osc2.disconnect(); gain2.disconnect(); } catch (_) {} };
    osc2.start(now);
    osc2.stop(now + 0.038);

    // 3. Sparkling Chime Overtone (7.35 kHz harmonic shimmer)
    const osc3 = ctx.createOscillator();
    const gain3 = ctx.createGain();
    osc3.type = 'sine';
    osc3.frequency.setValueAtTime(7350 * pitch, now);
    gain3.gain.setValueAtTime(0.32 * vol, now);
    gain3.gain.exponentialRampToValueAtTime(0.001, now + 0.024);
    osc3.connect(gain3);
    gain3.connect(this.getMasterOutput(ctx));
    osc3.onended = () => { try { osc3.disconnect(); gain3.disconnect(); } catch (_) {} };
    osc3.start(now);
    osc3.stop(now + 0.024);

    // 4. Hardened steel tooth body (1.92 kHz -> 1.45 kHz)
    const osc4 = ctx.createOscillator();
    const gain4 = ctx.createGain();
    osc4.type = 'triangle';
    osc4.frequency.setValueAtTime(1920 * pitch, now);
    osc4.frequency.exponentialRampToValueAtTime(1450 * pitch, now + 0.015);
    gain4.gain.setValueAtTime(0.22 * vol, now);
    gain4.gain.exponentialRampToValueAtTime(0.001, now + 0.015);
    osc4.connect(gain4);
    gain4.connect(this.getMasterOutput(ctx));
    osc4.onended = () => { try { osc4.disconnect(); gain4.disconnect(); } catch (_) {} };
    osc4.start(now);
    osc4.stop(now + 0.015);
  }

  /**
   * Pre-renders sample-accurate Jarangdor Revolver Cylinder AudioBuffer.
   * Eliminates boomy low mud and produces a brilliant, crisp, resonant metallic ratchet deceleration.
   */
  buildRevolverBuffer(ctx) {
    const sampleRate = ctx.sampleRate || 44100;
    const T = 5.12;
    let t = 0.0;
    const clicks = [];
    const I_min = 0.015; // 15ms (~66 clicks/sec initial crisp high-speed whirr)
    const I_max = 0.50;  // 500ms final suspense click before lock
    const p = 3.2;       // cubic deceleration curve matching wheel easing

    while (t < T) {
      clicks.push(t);
      const frac = t / T;
      const interval = I_min + Math.pow(frac, p) * (I_max - I_min);
      t += interval;
    }
    this.revolverClickTimes = clicks;

    const totalSamples = Math.floor(sampleRate * (T + 0.35));
    const audioBuffer = ctx.createBuffer(1, totalSamples, sampleRate);
    const channelData = audioBuffer.getChannelData(0);

    for (let i = 0; i < clicks.length; i++) {
      const ct = clicks[i];
      const progress = ct / T;
      const startSample = Math.floor(ct * sampleRate);

      // Deterministic slight detent pitch jitter for organic mechanical realism
      const detentJitter = ((i % 7) - 3) * 65;
      const f_primary = 4150 + detentJitter - progress * 320;
      const f_chime = 7350 + detentJitter * 1.4 - progress * 400;
      const f_sparkle = 10400 + detentJitter * 1.8;
      const f_body = 1920 + detentJitter * 0.6 - progress * 160;

      // Resonant ringing duration widens as wheel slows down (longer resonant tail)
      const ringDuration = 0.020 + progress * 0.048; // 20ms up to 68ms ringing tail
      const ringSamples = Math.floor(sampleRate * ringDuration);
      const vol = 0.42 + progress * 0.52;

      for (let s = 0; s < ringSamples && (startSample + s) < totalSamples; s++) {
        const ts = s / sampleRate;

        // Dual-decay envelope: razor-sharp attack + sustained bright metallic chime tail (jarangdorlik)
        const env_attack = Math.exp(-s / (sampleRate * 0.0035) * 3.6);
        const env_body = Math.exp(-s / (sampleRate * (0.014 + progress * 0.022)) * 3.6);
        const env_ring = Math.exp(-s / (sampleRate * (0.022 + progress * 0.038)) * 2.6);

        // Pseudo-random deterministic transient noise without Math.random() in audio loop
        const noise = (((Math.sin((startSample + s) * 12345.67) * 43758.5453) % 2.0) - 1.0);

        const toothWave = (
          noise * 0.16 * env_attack +
          Math.sin(2 * Math.PI * f_sparkle * ts) * 0.26 * env_attack +
          Math.sin(2 * Math.PI * f_chime * ts) * 0.48 * env_body +
          Math.sin(2 * Math.PI * f_primary * ts) * 0.65 * env_ring +
          Math.sin(2 * Math.PI * f_body * ts) * 0.28 * env_body
        ) * vol;

        channelData[startSample + s] += toothWave;
      }
    }

    // Final Cylinder Battery Lock Snap (at T = 5.12s) - Crisp Resounding Clack & Chime
    const lockSample = Math.floor(T * sampleRate);
    const lockDuration = Math.floor(sampleRate * 0.22);
    for (let s = 0; s < lockDuration && (lockSample + s) < totalSamples; s++) {
      const ts = s / sampleRate;
      const env_snap = Math.exp(-s / (sampleRate * 0.008) * 3.6);
      const env_lock = Math.exp(-s / (sampleRate * 0.048) * 3.0);
      const env_ring = Math.exp(-s / (sampleRate * 0.15) * 2.4);

      const noise = (((Math.sin((lockSample + s) * 9876.54) * 43758.5453) % 2.0) - 1.0);
      const lockWave = (
        noise * 0.20 * env_snap +
        Math.sin(2 * Math.PI * 8600 * ts) * 0.35 * env_snap +
        Math.sin(2 * Math.PI * 4800 * ts) * 0.68 * env_lock +
        Math.sin(2 * Math.PI * 3300 * ts) * 0.72 * env_ring +
        Math.sin(2 * Math.PI * 1680 * ts) * 0.42 * env_lock
      ) * 0.95;
      channelData[lockSample + s] += lockWave;
    }

    // Peak normalize to 0.90 for sparkling, high-fidelity headroom
    let maxPeak = 0;
    for (let i = 0; i < totalSamples; i++) {
      const abs = Math.abs(channelData[i]);
      if (abs > maxPeak) maxPeak = abs;
    }
    if (maxPeak > 0) {
      const normFactor = 0.90 / maxPeak;
      for (let i = 0; i < totalSamples; i++) {
        channelData[i] *= normFactor;
      }
    }

    return audioBuffer;
  }

  /**
   * Sample-accurate Revolver Cylinder Deceleration Engine for Lucky Spin
   * Plays directly on the C++ audio thread via AudioBufferSourceNode with zero timer jitter.
   */
  startWheelSpin(options = {}) {
    this.stopWheelSpin();
    if (this.isMuted) return;

    const ctx = this.getContext();
    if (!ctx) return;
    if (ctx.state === 'suspended') ctx.resume().catch(() => {});

    // 1. Build or retrieve pre-rendered Revolver Cylinder AudioBuffer
    if (!this.revolverCylinderBuffer || this.revolverBufferSampleRate !== ctx.sampleRate) {
      this.revolverCylinderBuffer = this.buildRevolverBuffer(ctx);
      this.revolverBufferSampleRate = ctx.sampleRate;
    }

    // 2. Play AudioBufferSourceNode via master output
    try {
      const source = ctx.createBufferSource();
      source.buffer = this.revolverCylinderBuffer;
      source.connect(this.getMasterOutput(ctx));
      source.start(ctx.currentTime);
      this.currentWheelSource = source;
    } catch (e) {
      console.warn('[SoundEngine] Error playing revolver buffer:', e);
    }

    // 3. Drive needle flutter & Telegram haptics in sync with exact click timestamps
    const startTime = performance.now();
    let clickIdx = 0;
    const totalClicks = this.revolverClickTimes.length;
    this.wheelSpinActive = true;

    const tickTimer = () => {
      if (!this.wheelSpinActive) return;
      const elapsed = (performance.now() - startTime) / 1000;

      while (clickIdx < totalClicks && this.revolverClickTimes[clickIdx] <= elapsed) {
        const ct = this.revolverClickTimes[clickIdx];
        const progress = ct / 5.12;
        const nextInterval = clickIdx < totalClicks - 1 
          ? (this.revolverClickTimes[clickIdx + 1] - ct) * 1000 
          : 500;

        // Throttled Telegram Haptic feedback
        if (options.haptic !== false) {
          if (nextInterval < 70) {
            if (clickIdx % 4 === 0) this.triggerHaptic('light');
          } else if (nextInterval < 180) {
            if (clickIdx % 2 === 0) this.triggerHaptic('light');
          } else {
            this.triggerHaptic('light');
          }
        }

        // Needle animation callback
        if (typeof options.onTick === 'function') {
          try { options.onTick(progress, nextInterval); } catch (e) {}
        }

        clickIdx++;
      }

      if (elapsed < 5.2 && this.wheelSpinActive) {
        this.wheelSpinRaf = requestAnimationFrame(tickTimer);
      } else {
        this.wheelSpinActive = false;
        if (options.haptic !== false) this.triggerHaptic('medium');
        if (typeof options.onComplete === 'function') {
          try { options.onComplete(); } catch (e) {}
        }
      }
    };

    this.wheelSpinRaf = requestAnimationFrame(tickTimer);
  }

  stopWheelSpin() {
    this.wheelSpinActive = false;
    if (this.currentWheelSource) {
      try {
        this.currentWheelSource.stop();
      } catch (e) {}
      this.currentWheelSource = null;
    }
    if (this.wheelSpinRaf) {
      cancelAnimationFrame(this.wheelSpinRaf);
      this.wheelSpinRaf = null;
    }
    if (this.wheelSpinTimeout) {
      clearTimeout(this.wheelSpinTimeout);
      this.wheelSpinTimeout = null;
    }
  }

  /**
   * High-Precision Angle-Coupled Revolver Cylinder Ratchet Wheel Tick
   * Fires smoothly when a physical wheel spoke crosses the top pointer needle.
   * Produces the iconic crisp metallic revolver cylinder ratchet click and final lock (KLIK-CHING).
   */
  playWheelTick(velocity = 1.0, isFinal = false) {
    if (this.isMuted || typeof window === 'undefined') return;
    const ctx = this.getContext();
    if (!ctx) return;
    if (ctx.state === 'suspended') ctx.resume().catch(() => {});

    const now = ctx.currentTime;
    if (!isFinal) {
      if (this._lastWheelTick && (now - this._lastWheelTick < 0.024)) {
        return; // 24ms audio throttle to prevent oscillator congestion at peak cruise speed
      }
      this._lastWheelTick = now;
    }

    const v = Math.min(1.0, Math.max(0.35, velocity));
    const vol = v * this.volume;
    const pitchJitter = 1.0 + (Math.random() - 0.5) * 0.06;

    this.synthRevolverClick(ctx, now, pitchJitter, vol, isFinal);
  }

  // 16. Tactical Military Active Radar / Sonar Sweep Ping
  synthRadarPing(ctx, now, vol = 1.0) {
    // 1. High Resonant Active Sonar / Radar Sweep Ping (1820Hz with soft pitch dive to 1640Hz)
    const osc = ctx.createOscillator();
    const filter = ctx.createBiquadFilter();
    const gain = ctx.createGain();

    osc.type = 'sine';
    osc.frequency.setValueAtTime(1820, now);
    osc.frequency.exponentialRampToValueAtTime(1640, now + 0.45);

    filter.type = 'bandpass';
    filter.frequency.setValueAtTime(1750, now);
    filter.Q.setValueAtTime(8.5, now); // High Q gives that distinct submarine/military radar ping ring!

    gain.gain.setValueAtTime(0.38 * vol, now);
    gain.gain.exponentialRampToValueAtTime(0.0001, now + 0.55);

    osc.connect(filter);
    filter.connect(gain);
    gain.connect(this.getMasterOutput(ctx));

    osc.start(now);
    osc.stop(now + 0.55);

    // 2. High Harmonic Radar Scope Glint (3640Hz subtle second harmonic shimmer)
    const oscHigh = ctx.createOscillator();
    const gainHigh = ctx.createGain();
    oscHigh.type = 'sine';
    oscHigh.frequency.setValueAtTime(3640, now);
    oscHigh.frequency.exponentialRampToValueAtTime(3280, now + 0.25);

    gainHigh.gain.setValueAtTime(0.12 * vol, now);
    gainHigh.gain.exponentialRampToValueAtTime(0.0001, now + 0.25);

    oscHigh.connect(gainHigh);
    gainHigh.connect(this.getMasterOutput(ctx));
    oscHigh.start(now);
    oscHigh.stop(now + 0.25);

    // 3. Low Military Tension Sub-pulse (58Hz -> 32Hz)
    const oscSub = ctx.createOscillator();
    const gainSub = ctx.createGain();
    oscSub.type = 'sine';
    oscSub.frequency.setValueAtTime(58, now);
    oscSub.frequency.exponentialRampToValueAtTime(32, now + 0.35);

    gainSub.gain.setValueAtTime(0.28 * vol, now);
    gainSub.gain.exponentialRampToValueAtTime(0.0001, now + 0.35);

    oscSub.connect(gainSub);
    gainSub.connect(this.getMasterOutput(ctx));
    oscSub.start(now);
    oscSub.stop(now + 0.35);
  }

  /**
   * Pre-renders high-fidelity 2.4s seamless looping military tactical radar audio buffer.
   * Brief: Modern military radar sonar sweep effect, serious tactical warfare atmosphere,
   * looping pulse scan, low sci-fi hum, high-tech submarine sonar ping, immersive video game sound design.
   */
  buildRadarLoopBuffer(ctx) {
    const sampleRate = ctx.sampleRate || 44100;
    const T = 2.4; // Exact period of .radar-sweep-beam CSS animation (2.4s)
    const totalSamples = Math.floor(sampleRate * T);
    const audioBuffer = ctx.createBuffer(1, totalSamples, sampleRate);
    const buf = audioBuffer.getChannelData(0);

    // 1. Continuous Low Sci-Fi Military Command Hum (Integer cycles for zero boundary click)
    // 55Hz * 2.4 = 132 cycles; 110Hz * 2.4 = 264 cycles; 165Hz * 2.4 = 396 cycles
    for (let s = 0; s < totalSamples; s++) {
      const ts = s / sampleRate;
      const phase55 = 2 * Math.PI * 55 * ts;
      const phase110 = 2 * Math.PI * 110 * ts;
      const phase165 = 2 * Math.PI * 165 * ts;
      const sweepMod = 0.82 + 0.18 * Math.cos(2 * Math.PI * (ts / T));

      const hum = (
        Math.sin(phase55) * 0.20 +
        Math.sin(phase110) * 0.09 +
        Math.sin(phase165) * 0.04
      ) * sweepMod;
      buf[s] += hum;
    }

    // 2. Looping Radar Beam Sweep Swish (Continuous atmospheric/electromagnetic scan cone)
    for (let s = 0; s < totalSamples; s++) {
      const ts = s / sampleRate;
      const angle = 2 * Math.PI * (ts / T);
      const sweepEnv = Math.pow((1 + Math.cos(angle)) / 2, 3); // Peaks as beam sweeps past
      const sweepFreq = 420 + 340 * sweepEnv;
      const sweepWave = (
        Math.sin(2 * Math.PI * sweepFreq * ts) * 0.07 +
        ((Math.sin(s * 12.9898) * 43758.5453) % 1) * 0.02
      ) * sweepEnv;
      buf[s] += sweepWave;
    }

    // 3. High-Tech Submarine Sonar Ping (at ts = 0, synchronized with 360° sweep)
    const pingDur = 0.8;
    const pingSamples = Math.floor(sampleRate * pingDur);
    for (let s = 0; s < pingSamples; s++) {
      const ts = s / sampleRate;
      const env = Math.exp(-ts / 0.15); // Pristine ring down
      const freq = 1760 * Math.pow(1620 / 1760, ts / 0.5);
      
      const pingWave = (
        Math.sin(2 * Math.PI * freq * ts) * 0.52 +
        Math.sin(2 * Math.PI * (freq * 2) * ts) * 0.16 * Math.exp(-ts / 0.08)
      ) * env;
      buf[s] += pingWave;
    }

    // 4. Low Sub Pulse at ts = 0 (Physical room presence)
    const subDur = 0.35;
    const subSamples = Math.floor(sampleRate * subDur);
    for (let s = 0; s < subSamples; s++) {
      const ts = s / sampleRate;
      const env = Math.exp(-ts / 0.1);
      const subFreq = 54 * Math.pow(28 / 54, ts / 0.35);
      buf[s] += Math.sin(2 * Math.PI * subFreq * ts) * 0.35 * env;
    }

    // 5. Seamless boundary smoothing (50 samples micro crossfade for 100% clickless loop)
    const fadeLen = 50;
    for (let i = 0; i < fadeLen; i++) {
      const f = i / fadeLen;
      const avg = (buf[i] + buf[totalSamples - fadeLen + i]) / 2;
      buf[i] = buf[i] * f + avg * (1 - f);
      buf[totalSamples - fadeLen + i] = buf[totalSamples - fadeLen + i] * (1 - f) + avg * f;
    }

    // Peak normalize to 0.78
    let maxPeak = 0;
    for (let i = 0; i < totalSamples; i++) {
      const abs = Math.abs(buf[i]);
      if (abs > maxPeak) maxPeak = abs;
    }
    if (maxPeak > 0) {
      const norm = 0.78 / maxPeak;
      for (let i = 0; i < totalSamples; i++) buf[i] *= norm;
    }

    return audioBuffer;
  }

  /**
   * Starts the continuous looping military radar scan sound.
   * Plays seamless 2.4s AudioBuffer with source.loop = true on native audio thread.
   */
  startRadarSearch() {
    this.stopRadarSearch();
    if (this.isMuted) return;

    const ctx = this.getContext();
    if (!ctx) return;
    if (ctx.state === 'suspended') ctx.resume().catch(() => {});

    // 1. Build or retrieve pre-rendered 2.4s Seamless Radar Loop AudioBuffer
    if (!this.radarLoopBuffer || this.radarBufferSampleRate !== ctx.sampleRate) {
      this.radarLoopBuffer = this.buildRadarLoopBuffer(ctx);
      this.radarBufferSampleRate = ctx.sampleRate;
    }

    // 2. Play AudioBufferSourceNode with loop = true!
    try {
      const source = ctx.createBufferSource();
      source.buffer = this.radarLoopBuffer;
      source.loop = true; // Seamless hardware audio loop!
      source.loopStart = 0;
      source.loopEnd = 2.4;

      const gainNode = ctx.createGain();
      gainNode.gain.setValueAtTime(this.volume, ctx.currentTime);
      source.connect(gainNode);
      gainNode.connect(this.getMasterOutput(ctx));

      source.start(ctx.currentTime);
      this.currentRadarSource = source;
      this.currentRadarGain = gainNode;
    } catch (e) {
      console.warn('[SoundEngine] Error playing radar loop:', e);
    }

    // 3. Periodic Telegram Haptic pulse synchronized with 2.4s radar beam sweep
    const triggerSweepHaptic = () => {
      this.triggerHaptic('light');
    };
    triggerSweepHaptic();
    this.radarHapticTimer = window.setInterval(triggerSweepHaptic, 2400);
  }

  stopRadarSearch() {
    if (this.currentRadarSource) {
      try {
        if (this.currentRadarGain && this.ctx) {
          const now = this.ctx.currentTime;
          this.currentRadarGain.gain.setValueAtTime(this.currentRadarGain.gain.value, now);
          this.currentRadarGain.gain.exponentialRampToValueAtTime(0.0001, now + 0.08);
          this.currentRadarSource.stop(now + 0.08);
        } else {
          this.currentRadarSource.stop();
        }
      } catch (e) {}
      this.currentRadarSource = null;
      this.currentRadarGain = null;
    }

    if (this.radarHapticTimer) {
      clearInterval(this.radarHapticTimer);
      this.radarHapticTimer = null;
    }

    if (this.radarTimer) {
      clearInterval(this.radarTimer);
      this.radarTimer = null;
    }
  }

  // Backward compatibility aliases
  startHeartbeat() {
    this.startRadarSearch();
  }

  stopHeartbeat() {
    this.stopRadarSearch();
  }

  /* ---------------- BACKGROUND MUSIC (BGM) ENGINE ---------------- */

  /**
   * Routes HTML5 Audio through dedicated Web Audio GainNode directly to destination
   * (Completely isolated from SFX limiter/compressor bus so BGM never ducks or stutters during clicks/taps)
   */
  setupBgmGain(ctx, audio) {
    if (this.bgmGainNode) return this.bgmGainNode;
    try {
      if (!this.bgmMediaSource) {
        this.bgmMediaSource = ctx.createMediaElementSource(audio);
      }
      this.bgmGainNode = ctx.createGain();
      const effVol = this.isBgmMuted ? 0 : this.bgmVolume;
      this.bgmGainNode.gain.setValueAtTime(effVol, ctx.currentTime);
      this.bgmMediaSource.connect(this.bgmGainNode);
      // CONNECT DIRECTLY TO ctx.destination (Bypass SFX dynamics compressor & SFX master gain)
      this.bgmGainNode.connect(ctx.destination);
    } catch (e) {
      this.bgmGainNode = null;
    }
    return this.bgmGainNode;
  }

  initBgm() {
    if (typeof window === 'undefined') return null;
    if (this.bgmAudio) return this.bgmAudio;

    try {
      // Direct reliable MP3 playback (hardware decoded on iOS WebKit & Android)
      this.bgmAudio = new Audio('/audio/bgm/pubg_classic_theme.mp3');
      this.bgmAudio.playsInline = true;
      this.bgmAudio.setAttribute('playsinline', '');
      this.bgmAudio.setAttribute('webkit-playsinline', '');
      this.bgmAudio.setAttribute('x-webkit-airplay', 'allow');
      this.bgmAudio.loop = true;
      this.bgmAudio.preload = 'auto';

      this.applyBgmVolumeAndMute();

      // On iOS WebKit, route through Web Audio GainNode to provide slider volume control
      const isIOS = typeof navigator !== 'undefined' && (
        /iPad|iPhone|iPod/.test(navigator.userAgent) || 
        (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1)
      );

      const ctx = this.getContext();
      if (ctx && isIOS) {
        this.setupBgmGain(ctx, this.bgmAudio);
      }

      this.bgmAudio.addEventListener('play', () => {
        this.isBgmPlaying = true;
        if (typeof this.onBgmStateChange === 'function') {
          this.onBgmStateChange(true);
        }
      });

      this.bgmAudio.addEventListener('pause', () => {
        this.isBgmPlaying = false;
        if (typeof this.onBgmStateChange === 'function') {
          this.onBgmStateChange(false);
        }
      });

      this.bgmAudio.addEventListener('error', (e) => {
        console.warn('[SoundEngine] BGM audio error:', e);
      });

      this.bgmAudio.load();
    } catch (e) {
      console.warn('[SoundEngine] BGM init error:', e);
    }
    return this.bgmAudio;
  }

  /**
   * Synchronizes volume across both HTML5 Audio tag and Web Audio GainNode
   */
  applyBgmVolumeAndMute() {
    const isSilenced = this.isBgmMuted || this.bgmVolume === 0;
    const targetVol = isSilenced ? 0 : this.bgmVolume;

    // 1. HTMLAudioElement level
    if (this.bgmAudio) {
      this.bgmAudio.muted = isSilenced;
      try {
        this.bgmAudio.volume = targetVol;
      } catch (e) {}
    }

    // 2. Web Audio GainNode level (Provides true volume control on iOS!)
    if (this.bgmGainNode && this.ctx) {
      try {
        this.bgmGainNode.gain.cancelScheduledValues(this.ctx.currentTime);
        this.bgmGainNode.gain.setValueAtTime(targetVol, this.ctx.currentTime);
      } catch (e) {}
    }
  }

  playBgm() {
    if (typeof window === 'undefined' || !this.isBgmAllowed()) return;
    const audio = this.initBgm();
    if (!audio) return;

    if (this.isBgmMuted || this.bgmVolume === 0) {
      this.applyBgmVolumeAndMute();
      audio.pause();
      return;
    }

    // Seamless guard: If audio is ALREADY playing, never call play() again to prevent dropouts
    if (!audio.paused && audio.currentTime > 0) {
      this.isBgmPlaying = true;
      this.applyBgmVolumeAndMute();
      return;
    }

    const ctx = this.getContext();
    if (ctx && ctx.state === 'suspended') {
      ctx.resume().catch(() => {});
    }

    this.applyBgmVolumeAndMute();

    const playPromise = audio.play();
    if (playPromise !== undefined && typeof playPromise.then === 'function') {
      playPromise
        .then(() => {
          this.isBgmPlaying = true;
          if (typeof this.onBgmStateChange === 'function') {
            this.onBgmStateChange(true);
          }
        })
        .catch(() => {
          this.isBgmPlaying = false;
          if (typeof this.onBgmStateChange === 'function') {
            this.onBgmStateChange(false);
          }
          // Autoplay policy prevented immediate playback until user interaction
          const startOnInteraction = () => {
            if (this.isBgmAllowed() && !this.isBgmMuted && this.bgmAudio && this.bgmVolume > 0) {
              this.applyBgmVolumeAndMute();
              const p = this.bgmAudio.play();
              if (p !== undefined && typeof p.then === 'function') {
                p.then(() => {
                  this.isBgmPlaying = true;
                  if (typeof this.onBgmStateChange === 'function') {
                    this.onBgmStateChange(true);
                  }
                }).catch(() => {});
              }
            }
            window.removeEventListener('touchstart', startOnInteraction, true);
            window.removeEventListener('touchend', startOnInteraction, true);
            window.removeEventListener('click', startOnInteraction, true);
          };

          window.addEventListener('touchstart', startOnInteraction, { capture: true, once: true });
          window.addEventListener('touchend', startOnInteraction, { capture: true, once: true });
          window.addEventListener('click', startOnInteraction, { capture: true, once: true });
        });
    }
  }

  pauseBgm() {
    if (this.bgmAudio) {
      try {
        this.bgmAudio.pause();
      } catch (e) {}
    }
    this.isBgmPlaying = false;
    if (typeof this.onBgmStateChange === 'function') {
      this.onBgmStateChange(false);
    }
  }

  toggleBgmMute() {
    this.isBgmMuted = !this.isBgmMuted;
    this.applyBgmVolumeAndMute();
    if (!this.isBgmMuted && this.bgmVolume > 0) {
      this.playBgm();
    } else if (this.bgmAudio) {
      this.bgmAudio.pause();
    }

    if (typeof window !== 'undefined') {
      try {
        localStorage.setItem('fx_bgm_muted', String(this.isBgmMuted));
      } catch (e) {}
    }
    return this.isBgmMuted;
  }

  setBgmMute(val) {
    this.isBgmMuted = Boolean(val);
    this.applyBgmVolumeAndMute();
    if (!this.isBgmMuted && this.bgmVolume > 0 && this.isBgmPlaying) {
      this.playBgm();
    } else if (this.isBgmMuted && this.bgmAudio) {
      this.bgmAudio.pause();
    }
    if (typeof window !== 'undefined') {
      try {
        localStorage.setItem('fx_bgm_muted', String(this.isBgmMuted));
      } catch (e) {}
    }
  }

  setBgmVolume(val) {
    this.bgmVolume = Math.max(0, Math.min(1, Number(val) || 0));
    this.applyBgmVolumeAndMute();
    if (this.bgmVolume === 0 && this.bgmAudio) {
      this.bgmAudio.pause();
    } else if (!this.isBgmMuted && this.bgmVolume > 0 && !this.isBgmPlaying) {
      this.playBgm();
    }
    if (typeof window !== 'undefined') {
      try {
        localStorage.setItem('fx_bgm_volume', String(this.bgmVolume));
      } catch (e) {}
    }
  }

  /* ---------------- STATE MANAGERS ---------------- */

  toggleMute() {
    this.isMuted = !this.isMuted;
    if (this.masterGain && this.ctx) {
      try {
        this.masterGain.gain.setValueAtTime(this.isMuted ? 0 : this.volume, this.ctx.currentTime);
      } catch (e) {}
    }
    if (typeof window !== 'undefined') {
      try {
        localStorage.setItem('fx_sfx_muted', String(this.isMuted));
      } catch (e) {}
    }
    return this.isMuted;
  }

  setMute(val) {
    this.isMuted = Boolean(val);
    if (this.masterGain && this.ctx) {
      try {
        this.masterGain.gain.setValueAtTime(this.isMuted ? 0 : this.volume, this.ctx.currentTime);
      } catch (e) {}
    }
    if (typeof window !== 'undefined') {
      try {
        localStorage.setItem('fx_sfx_muted', String(this.isMuted));
      } catch (e) {}
    }
  }

  setVolume(val) {
    this.volume = Math.max(0, Math.min(1, val));
    if (this.masterGain && this.ctx) {
      try {
        this.masterGain.gain.setValueAtTime(this.isMuted ? 0 : this.volume, this.ctx.currentTime);
      } catch (e) {}
    }
    if (typeof window !== 'undefined') {
      try {
        localStorage.setItem('fx_sfx_volume', String(this.volume));
      } catch (e) {}
    }
  }
}

export const soundManager = new SoundEngine();

/**
 * Svelte Directive `use:sound`
 * Example: <button use:sound={'tap'}> or <button use:sound={{ event: 'click_heavy', volume: 1.2 }}>
 */
export function sound(node, param = 'tap') {
  let config = typeof param === 'string' ? { event: param } : (param || { event: 'tap' });

  const handler = () => {
    soundManager.unlock();
    soundManager.play(config.event || 'tap', {
      volumeMult: config.volume,
      haptic: config.haptic,
      pitchShift: config.pitchShift
    });
  };

  const trigger = config.trigger || 'click';
  node.addEventListener(trigger, handler);

  return {
    update(newParam) {
      config = typeof newParam === 'string' ? { event: newParam } : (newParam || { event: 'tap' });
    },
    destroy() {
      node.removeEventListener(trigger, handler);
    }
  };
}
