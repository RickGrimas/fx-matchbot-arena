<script>
  import { onMount, onDestroy } from 'svelte';
  import { 
    selectedTaskForModal, 
    isVerificationModalOpen, 
    closeTaskModal, 
    startTask, 
    onRewardClaimed,
    openExternalUrl,
    openSocialApp,
    getTaskLocalizedTitle,
    getTaskLocalizedDesc,
    extractYouTubeVideoId
  } from '../stores/taskStore';
  import { 
    verifyTelegramTaskApi, 
    verifyYouTubeTaskApi, 
    verifyScreenshotTaskApi,
    verifyTimerTaskApi
  } from '../api/tasks';
  import { currentUser } from '../stores/userStore';
  import { t, currentLang } from '../stores/i18nStore';
  import { playSfx, triggerHaptic } from '../stores/audioStore';

  let isSubmitting = false;
  let statusMessage = '';
  let statusType = ''; // 'info' | 'error' | 'success'

  // YouTube in-app player tracking
  let ytWatchSeconds = 0;
  let ytTimerInterval = null;
  let ytIsPlaying = false;
  let ytVideoId = '';
  let ytEmbedUrl = '';
  let isVideoActive = false;
  let ytLastHandledTaskId = null;

  // Instagram/TikTok countdown & file upload
  let countdownSeconds = 0;
  let countdownInterval = null;
  let uploadedFile = null;
  let previewUrl = null;
  let isCompressing = false;

  // Wait-timer tracking
  let timerCountdown = 0;
  let totalTimerSeconds = 15;
  let timerInterval = null;
  let isTimerStarted = false;
  let isTimerRunning = false;

  $: task = $selectedTaskForModal;

  $: if (task) {
    statusMessage = '';
    statusType = '';
    uploadedFile = null;
    previewUrl = null;

    if (timerInterval) {
      clearInterval(timerInterval);
      timerInterval = null;
    }
    isTimerStarted = false;
    isTimerRunning = false;
    totalTimerSeconds = task.timer_seconds || 15;
    timerCountdown = totalTimerSeconds;

    if (task.status === 'in_progress' && task.seconds_remaining > 0) {
      startCountdown(task.seconds_remaining);
    } else {
      countdownSeconds = 0;
    }

    if (task.task_type === 'youtube') {
      if (ytLastHandledTaskId !== task.id) {
        ytLastHandledTaskId = task.id;
        ytWatchSeconds = 0;
        ytIsPlaying = false;
        isVideoActive = false;
        if (ytTimerInterval) {
          clearInterval(ytTimerInterval);
          ytTimerInterval = null;
        }
        ytVideoId = extractYouTubeVideoId(task.target_url, task.target_identifier);
        ytEmbedUrl = getEmbedYouTubeUrl(task.target_url, task.target_identifier);
      }
    } else {
      ytLastHandledTaskId = null;
      isVideoActive = false;
      if (ytTimerInterval) {
        clearInterval(ytTimerInterval);
        ytTimerInterval = null;
      }
      ytIsPlaying = false;
    }
  }

  function startCountdown(sec) {
    if (countdownInterval) clearInterval(countdownInterval);
    countdownSeconds = sec;
    countdownInterval = setInterval(() => {
      countdownSeconds -= 1;
      if (countdownSeconds <= 0) {
        clearInterval(countdownInterval);
        countdownSeconds = 0;
      }
    }, 1000);
  }

  function setYouTubePlaying(playing) {
    if (ytIsPlaying === playing) return;
    ytIsPlaying = playing;

    if (playing) {
      if (!ytTimerInterval) {
        ytTimerInterval = setInterval(() => {
          if (task && ytWatchSeconds < task.required_watch_seconds) {
            ytWatchSeconds += 1;
            if (ytWatchSeconds >= task.required_watch_seconds) {
              clearInterval(ytTimerInterval);
              ytTimerInterval = null;
              playSfx('coin');
            }
          }
        }, 1000);
      }
      if (task && task.status !== 'in_progress' && $currentUser?.telegram_id) {
        startTask(task, $currentUser.telegram_id).catch(() => {});
      }
    } else {
      if (ytTimerInterval) {
        clearInterval(ytTimerInterval);
        ytTimerInterval = null;
      }
    }
  }

  function handleStartInAppVideo() {
    playSfx('click_heavy');
    isVideoActive = true;
    setYouTubePlaying(true);
  }

  function togglePlayPause() {
    playSfx('click_tiny');
    setYouTubePlaying(!ytIsPlaying);
  }

  function handleYouTubeMessage(event) {
    if (!task || task.task_type !== 'youtube') return;
    try {
      let data = event.data;
      if (typeof data === 'string') {
        data = JSON.parse(data);
      }
      if (!data) return;

      // 1. YouTube API onStateChange (1: PLAYING, 2: PAUSED, 0: ENDED)
      if (data.event === 'onStateChange') {
        if (data.info === 1) setYouTubePlaying(true);
        else if (data.info === 2 || data.info === 0) setYouTubePlaying(false);
      }
      // 2. YouTube infoDelivery playerState
      if (data.event === 'infoDelivery' && data.info) {
        if (data.info.playerState === 1) setYouTubePlaying(true);
        else if (data.info.playerState === 2 || data.info.playerState === 0) setYouTubePlaying(false);
      }
    } catch (_) {}
  }

  function handleOpenYouTubeApp() {
    if (!task) return;
    playSfx('click_heavy');
    const url = ytVideoId ? `https://www.youtube.com/watch?v=${ytVideoId}` : task.target_url;
    openExternalUrl(url, 'youtube');
    // Start watch timer so user can complete task while watching in YouTube app or floating PiP
    setYouTubePlaying(true);
    statusType = 'info';
    statusMessage = "YouTube ochildi. Video tomosha qilingach ilovaga qaytib mukofotni tasdiqlang.";
  }

  onMount(() => {
    if (typeof window !== 'undefined') {
      window.addEventListener('message', handleYouTubeMessage);
    }
  });

  onDestroy(() => {
    if (countdownInterval) clearInterval(countdownInterval);
    if (ytTimerInterval) clearInterval(ytTimerInterval);
    if (timerInterval) clearInterval(timerInterval);
    if (typeof window !== 'undefined') {
      window.removeEventListener('message', handleYouTubeMessage);
    }
  });

  function handleCloseModal() {
    playSfx('modal_close');
    isVideoActive = false;
    setYouTubePlaying(false);
    if (timerInterval) {
      clearInterval(timerInterval);
      timerInterval = null;
    }
    isTimerRunning = false;
    closeTaskModal();
  }

  async function handleStartTimerTask() {
    if (!task) return;
    playSfx('click_heavy');
    triggerHaptic('medium');
    isTimerStarted = true;
    isTimerRunning = true;
    totalTimerSeconds = task.timer_seconds || 15;
    timerCountdown = totalTimerSeconds;
    openExternalUrl(task.target_url, task.task_type);
    if ($currentUser?.telegram_id) {
      startTask(task, $currentUser.telegram_id).catch(() => {});
    }
    if (timerInterval) clearInterval(timerInterval);
    timerInterval = setInterval(() => {
      timerCountdown -= 1;
      if (timerCountdown <= 0) {
        clearInterval(timerInterval);
        timerInterval = null;
        isTimerRunning = false;
        timerCountdown = 0;
        playSfx('bonus_ready');
        triggerHaptic('success');
      }
    }, 1000);
  }

  async function handleVerifyTimer() {
    if (!task || !$currentUser || timerCountdown > 0) return;
    isSubmitting = true;
    statusType = 'info';
    statusMessage = 'Taymer yakuni tasdiqlanmoqda...';

    try {
      playSfx('click_heavy');
      triggerHaptic('medium');
      const res = await verifyTimerTaskApi(task.id, $currentUser.telegram_id);
      if (res.success) {
        playSfx('coin');
        statusType = 'success';
        statusMessage = res.message || "Vazifa muvaffaqiyatli bajarildi!";
        onRewardClaimed(task, res);
        setTimeout(() => {
          handleCloseModal();
        }, 1200);
      } else {
        statusType = 'error';
        statusMessage = res.message || "Tasdiqlashda xatolik";
      }
    } catch (err) {
      statusType = 'error';
      statusMessage = err.response?.data?.detail || err.message || "Server xatosi";
    } finally {
      isSubmitting = false;
    }
  }

  function handleOpenSocialLink() {
    if (!task) return;
    playSfx('click_heavy');

    // Open safely via Telegram WebApp openLink (never triggers net::ERR_UNKNOWN_URL_SCHEME)
    openExternalUrl(task.target_url, task.task_type);

    if (task.status !== 'in_progress') {
      startCountdown(task.timer_seconds || 20);
      statusType = 'info';
      statusMessage = "Sahifa ochilmoqda. Sahifaga o'tib obuna bo'ling va skrinshot yuklang.";

      if ($currentUser?.telegram_id) {
        startTask(task, $currentUser.telegram_id).catch(err => {
          console.warn("startTask background notify error:", err);
        });
      }
    }
  }

  async function handleVerifyTelegram() {
    if (!task || !$currentUser) return;
    isSubmitting = true;
    statusMessage = 'Telegram kanali tekshirilmoqda...';
    statusType = 'info';

    try {
      const res = await verifyTelegramTaskApi(task.id, $currentUser.telegram_id);
      if (res.success) {
        playSfx('coin');
        statusType = 'success';
        statusMessage = res.message;
        onRewardClaimed(task, res);
        setTimeout(() => {
          handleCloseModal();
        }, 1800);
      }
    } catch (err) {
      playSfx('error');
      statusType = 'error';
      statusMessage = err.response?.data?.detail || "Kanalga a'zo ekanligingiz tasdiqlanmadi.";
      triggerHaptic('error');
    } finally {
      isSubmitting = false;
    }
  }

  async function handleVerifyYouTube() {
    if (!task || !$currentUser) return;
    if (ytWatchSeconds < task.required_watch_seconds) {
      playSfx('error');
      statusType = 'error';
      statusMessage = `Videoni kamida ${task.required_watch_seconds} soniya ko'rishingiz kerak.`;
      return;
    }

    isSubmitting = true;
    statusMessage = 'Ko\'rish vaqti tasdiqlanmoqda...';
    statusType = 'info';

    try {
      const res = await verifyYouTubeTaskApi(task.id, $currentUser.telegram_id, ytWatchSeconds);
      if (res.success) {
        playSfx('coin');
        statusType = 'success';
        statusMessage = res.message;
        onRewardClaimed(task, res);
        setTimeout(() => {
          handleCloseModal();
        }, 1800);
      }
    } catch (err) {
      playSfx('error');
      statusType = 'error';
      statusMessage = err.response?.data?.detail || "YouTube tekshiruvida xatolik.";
      triggerHaptic('error');
    } finally {
      isSubmitting = false;
    }
  }

  // Client-side canvas image compression to keep payload under 200KB and prevent RAM spikes
  async function compressImageFile(file) {
    return new Promise((resolve) => {
      const reader = new FileReader();
      reader.onload = (e) => {
        const img = new Image();
        img.onload = () => {
          const maxDim = 1000;
          let width = img.width;
          let height = img.height;
          if (width > height && width > maxDim) {
            height = Math.round((height * maxDim) / width);
            width = maxDim;
          } else if (height > maxDim) {
            width = Math.round((width * maxDim) / height);
            height = maxDim;
          }

          const canvas = document.createElement('canvas');
          canvas.width = width;
          canvas.height = height;
          const ctx = canvas.getContext('2d');
          ctx.drawImage(img, 0, 0, width, height);
          canvas.toBlob((blob) => {
            const compressed = new File([blob], file.name || "screenshot.jpg", { type: 'image/jpeg' });
            resolve(compressed);
          }, 'image/jpeg', 0.82);
        };
        img.src = e.target.result;
      };
      reader.readAsDataURL(file);
    });
  }

  async function handleFileChange(event) {
    const file = event.target.files?.[0];
    if (!file) return;

    isCompressing = true;
    try {
      const compressed = await compressImageFile(file);
      uploadedFile = compressed;
      previewUrl = URL.createObjectURL(compressed);
      statusMessage = '';
      statusType = '';
    } catch (err) {
      console.error('Image compression error:', err);
      uploadedFile = file;
      previewUrl = URL.createObjectURL(file);
    } finally {
      isCompressing = false;
    }
  }

  async function handleVerifyScreenshot() {
    if (!task || !$currentUser || !uploadedFile) return;
    isSubmitting = true;
    statusType = 'info';
    statusMessage = 'AI Agent skrinshotni tahlil qilmoqda (GPT-4o Vision)...';

    try {
      const res = await verifyScreenshotTaskApi(
        task.id, 
        $currentUser.telegram_id, 
        uploadedFile, 
        $currentLang || 'uz'
      );
      if (res.success) {
        playSfx('coin');
        statusType = 'success';
        statusMessage = res.message;
        onRewardClaimed(task, res);
        setTimeout(() => {
          handleCloseModal();
        }, 2200);
      }
    } catch (err) {
      playSfx('error');
      statusType = 'error';
      statusMessage = err.response?.data?.detail || "Skrinshot tasdiqlanmadi. Iltimos sahifadagi obunani aniq ko'rsatuvchi rasm yuklang.";
      triggerHaptic('error');
    } finally {
      isSubmitting = false;
    }
  }

  function getEmbedYouTubeUrl(url, identifier) {
    const videoId = extractYouTubeVideoId(url, identifier);
    if (!videoId) return '';
    return `https://www.youtube.com/embed/${videoId}?autoplay=1&playsinline=1&controls=1&rel=0&enablejsapi=1`;
  }
</script>

{#if $isVerificationModalOpen && task}
  <div 
    class="fixed inset-0 z-50 flex items-center justify-center p-3 sm:p-4 bg-black/85 backdrop-blur-md animate-fade-in"
    on:click|self={closeTaskModal}
    on:keydown={(e) => e.key === 'Escape' && closeTaskModal()}
    role="dialog"
    aria-modal="true"
    tabindex="-1"
  >
    <div class="relative w-full max-w-sm bg-[#080d16] border border-cyber-cyan/50 p-4 chamfer-cut shadow-[0_0_35px_rgba(0,240,255,0.25)] flex flex-col max-h-[92vh] overflow-y-auto">
      <!-- Top Accent Line -->
      <div class="absolute top-0 inset-x-0 h-[2px] bg-gradient-to-r from-transparent via-cyber-cyan to-transparent"></div>

      <!-- Header -->
      <div class="flex items-start justify-between pb-3 border-b border-slate-800">
        <div class="flex items-center gap-2.5">
          <div class="w-8 h-8 rounded bg-cyber-cyan/15 border border-cyber-cyan/40 text-cyber-cyan flex items-center justify-center shadow-sm">
            <span class="material-symbols-outlined text-[19px]">{task.icon}</span>
          </div>
          <div>
            <h3 class="font-headline text-xs font-black uppercase tracking-wider text-white line-clamp-1">
              {getTaskLocalizedTitle(task, $currentLang)}
            </h3>
            <span class="font-mono text-[9px] text-amber-400 font-bold uppercase tracking-wider">
              +{task.reward_coins} FXC &bull; +{task.reward_spin_tickets} SPIN
            </span>
          </div>
        </div>

        <button 
          type="button" 
          on:click={handleCloseModal}
          class="w-7 h-7 rounded flex items-center justify-center text-slate-400 hover:text-white hover:bg-slate-800 transition-colors"
          title="{$t('close')}"
        >
          <span class="material-symbols-outlined text-[18px]">close</span>
        </button>
      </div>

      <!-- Body / Mode Content -->
      <div class="py-3.5 space-y-3 font-mono text-xs">
        <p class="text-slate-300 text-[11px] leading-relaxed">
          {getTaskLocalizedDesc(task, $currentLang) || "Ushbu taktik missiyani bajaring va sovrinlarga ega bo'ling."}
        </p>

        <!-- 1. TELEGRAM MODE -->
        {#if task.task_type === 'telegram'}
          <div class="bg-slate-900/70 border border-slate-800 p-3 chamfer-cut-sm space-y-2.5">
            <div class="flex items-center justify-between text-[11px]">
              <span class="text-slate-400">{$t('target_channel_lbl') || 'Maqsadli kanal:'}</span>
              <span class="text-cyber-cyan font-bold">{task.target_identifier || task.target_url}</span>
            </div>

            <button 
              type="button"
              on:click={() => openExternalUrl(task.target_url, 'telegram')}
              class="w-full py-2 px-3 bg-gradient-to-r from-blue-600/30 to-cyan-500/20 border border-cyber-cyan/60 text-cyber-cyan hover:text-white text-center font-bold text-xs uppercase tracking-wider flex items-center justify-center gap-1.5 chamfer-cut-sm transition-all cursor-pointer active:scale-95"
            >
              <span class="material-symbols-outlined text-[16px]">open_in_new</span>
              {$t('go_to_channel_and_join') || "Kanalga o'tish va a'zo bo'lish"}
            </button>

            <button 
              type="button"
              on:click={handleVerifyTelegram}
              disabled={isSubmitting}
              class="w-full py-2.5 px-3 cyber-btn-primary text-white font-black text-xs uppercase tracking-widest flex items-center justify-center gap-1.5 shadow-[0_0_12px_rgba(0,240,255,0.4)] disabled:opacity-50 cursor-pointer"
            >
              {#if isSubmitting}
                <span class="material-symbols-outlined text-[16px] animate-spin">refresh</span>
                {$t('verifying_status') || 'Tekshirilmoqda...'}
              {:else}
                <span class="material-symbols-outlined text-[16px]">verified</span>
                {$t('channel_membership_verify') || "A'zolikni Tekshirish"}
              {/if}
            </button>
          </div>

        <!-- 2. YOUTUBE IN-APP VIDEO WATCH MODE -->
        {:else if task.task_type === 'youtube' && (task.action_type === 'video_watch' || task.verification_method === 'youtube_inapp' || ytVideoId)}
          <div class="space-y-2.5">
            <!-- In-App Iframe Container or Thumbnail Preview -->
            <div class="relative w-full aspect-video rounded-lg overflow-hidden border border-red-500/50 bg-[#050811] shadow-[0_0_20px_rgba(239,68,68,0.25)]">
              {#if !isVideoActive}
                <!-- Click-to-Play Thumbnail Cover -->
                <button
                  type="button"
                  on:click={handleStartInAppVideo}
                  class="relative w-full h-full group flex items-center justify-center overflow-hidden cursor-pointer focus:outline-none text-left"
                  title="Videoni boshlash"
                >
                  {#if ytVideoId}
                    <img 
                      src={`https://i.ytimg.com/vi/${ytVideoId}/hqdefault.jpg`}
                      alt="YouTube Thumbnail"
                      class="absolute inset-0 w-full h-full object-cover transition-transform duration-500 group-hover:scale-105"
                      loading="lazy"
                      decoding="async"
                      on:error={(e) => { e.currentTarget.src = `https://img.youtube.com/vi/${ytVideoId}/mqdefault.jpg`; }}
                    />
                  {/if}
                  <!-- Gradient overlay -->
                  <div class="absolute inset-0 bg-gradient-to-t from-black/90 via-black/40 to-black/60 group-hover:via-black/25 transition-colors"></div>

                  <!-- Badge -->
                  <div class="absolute top-2.5 left-2.5 px-2 py-0.5 rounded bg-red-600/90 text-white font-mono text-[9px] font-black uppercase tracking-wider flex items-center gap-1 shadow">
                    <span class="material-symbols-outlined text-[12px]">smart_display</span>
                    YouTube
                  </div>

                  <!-- Central Red Play Button -->
                  <div class="relative z-10 flex flex-col items-center gap-2">
                    <div class="w-14 h-10 sm:w-16 sm:h-11 rounded-xl bg-red-600 hover:bg-red-500 flex items-center justify-center shadow-[0_0_25px_rgba(239,68,68,0.85)] transition-all duration-300 group-hover:scale-110 active:scale-90">
                      <!-- YouTube Triangle -->
                      <svg class="w-6 h-6 text-white ml-0.5" viewBox="0 0 24 24" fill="currentColor">
                        <polygon points="5 3 19 12 5 21 5 3"></polygon>
                      </svg>
                    </div>
                    <span class="text-white text-[11px] font-bold tracking-wider uppercase drop-shadow-[0_2px_4px_rgba(0,0,0,0.8)]">
                      Videoni Boshlash (Play)
                    </span>
                  </div>

                  <!-- Bottom duration hint -->
                  <div class="absolute bottom-2 inset-x-2 text-center text-[10px] text-slate-300 font-mono drop-shadow">
                    ⏱ Kerakli vaqt: <span class="text-amber-400 font-bold">{task.required_watch_seconds} soniya</span>
                  </div>
                </button>
              {:else}
                <!-- Active Iframe Player -->
                {#if ytEmbedUrl}
                  <iframe 
                    id="yt-mission-iframe"
                    src={ytEmbedUrl}
                    title="YouTube Mission Video"
                    class="w-full h-full border-0"
                    allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share"
                    allowfullscreen
                  ></iframe>
                {:else}
                  <div class="w-full h-full flex items-center justify-center text-slate-400 text-xs p-4 text-center">
                    YouTube video havolasi yuklanmadi.
                  </div>
                {/if}
              {/if}
            </div>

            <!-- YouTube Action Bar & Controls -->
            <div class="flex items-center justify-between text-[11px] px-1 gap-2 flex-wrap">
              <button
                type="button"
                on:click={handleOpenYouTubeApp}
                class="text-red-400 hover:text-red-300 font-bold flex items-center gap-1 transition-colors underline cursor-pointer"
                title="YouTube ilovasida ko'rish"
              >
                <span class="material-symbols-outlined text-[14px]">open_in_new</span>
                YouTube ilovasida ko'rish
              </button>

              <div class="flex items-center gap-2">
                {#if isVideoActive}
                  <button
                    type="button"
                    on:click={togglePlayPause}
                    class="px-2 py-0.5 rounded border border-slate-700 bg-slate-800/80 text-[10px] font-mono text-slate-200 hover:text-white flex items-center gap-1 cursor-pointer transition-colors"
                  >
                    <span class="material-symbols-outlined text-[12px]">
                      {ytIsPlaying ? 'pause' : 'play_arrow'}
                    </span>
                    {ytIsPlaying ? 'Pauza' : 'Davom ettirish'}
                  </button>
                {/if}

                {#if ytWatchSeconds >= task.required_watch_seconds}
                  <span class="text-emerald-400 font-bold flex items-center gap-1">
                    <span class="material-symbols-outlined text-[14px]">check_circle</span>
                    Tayyor!
                  </span>
                {:else if ytIsPlaying}
                  <span class="text-amber-400 font-bold flex items-center gap-1 animate-pulse">
                    <span class="material-symbols-outlined text-[14px]">play_circle</span>
                    Ko'rilmoqda...
                  </span>
                {:else}
                  <span class="text-slate-500 font-bold flex items-center gap-1">
                    <span class="material-symbols-outlined text-[14px]">pause_circle</span>
                    To'xtatilgan
                  </span>
                {/if}
              </div>
            </div>

            <!-- Progress bar -->
            <div class="bg-slate-900/80 p-2.5 border border-slate-800 rounded space-y-1.5">
              <div class="flex items-center justify-between text-[10px]">
                <span class="text-slate-400">{$t('watch_time') || "Ko'rish vaqti:"}</span>
                <span class="text-red-400 font-bold">{ytWatchSeconds}s / {task.required_watch_seconds}s</span>
              </div>
              <div class="w-full h-1.5 bg-slate-800 rounded-full overflow-hidden">
                <div 
                  class="h-full bg-gradient-to-r from-red-600 to-amber-500 transition-all duration-300"
                  style="width: {Math.min(100, Math.round((ytWatchSeconds / task.required_watch_seconds) * 100))}%;"
                ></div>
              </div>
              <p class="text-[9px] text-slate-400 italic">
                {#if ytWatchSeconds >= task.required_watch_seconds}
                  ✅ Kerakli vaqt tomosha qilindi. Mukofotni qabul qiling!
                {:else if ytIsPlaying}
                  ▶️ Taymer video tomosha qilinayotganda hisoblanmoqda...
                {:else}
                  ℹ️ Videoni boshlash uchun <b>Play (▶)</b> tugmasini bosing.
                {/if}
              </p>
            </div>

            <button 
              type="button"
              on:click={handleVerifyYouTube}
              disabled={isSubmitting || ytWatchSeconds < task.required_watch_seconds}
              class="w-full py-2.5 px-3 bg-gradient-to-r from-red-600 to-amber-600 hover:from-red-500 hover:to-amber-500 text-white font-black text-xs uppercase tracking-widest flex items-center justify-center gap-1.5 shadow-[0_0_15px_rgba(239,68,68,0.4)] disabled:opacity-50 cursor-pointer chamfer-cut-sm transition-all active:scale-95"
            >
              {#if isSubmitting}
                <span class="material-symbols-outlined text-[16px] animate-spin">refresh</span>
                {$t('verifying_status') || 'Tasdiqlanmoqda...'}
              {:else if ytWatchSeconds < task.required_watch_seconds}
                <span class="material-symbols-outlined text-[16px]">timer</span>
                {task.required_watch_seconds - ytWatchSeconds}s {$t('waiting_seconds') || 'Kutilmoqda...'}
              {:else}
                <span class="material-symbols-outlined text-[16px]">redeem</span>
                {$t('claim_reward_btn') || 'Mukofotni Qabul Qilish'}
              {/if}
            </button>
          </div>

        <!-- 3. WAIT-TIMER TASK MODE (Hamkorlik / B2B / Link Tasks) -->
        {:else if task.verification_method === 'timer'}
          <div class="space-y-3">
            <div class="bg-slate-900/70 border border-slate-800 p-3 chamfer-cut-sm space-y-2.5">
              <div class="flex items-center justify-between text-xs">
                <span class="text-slate-400 font-bold uppercase tracking-wider text-[10px]">
                  1-Bosqich: Havolaga o'ting
                </span>
                {#if isTimerRunning}
                  <span class="text-cyber-cyan font-mono font-bold animate-pulse text-[11px]">
                    ⏳ {timerCountdown}s qoldi
                  </span>
                {:else if timerCountdown === 0 && isTimerStarted}
                  <span class="text-emerald-400 font-bold text-[11px] flex items-center gap-1">
                    <span class="material-symbols-outlined text-[13px]">check_circle</span> Tayyor!
                  </span>
                {/if}
              </div>

              <button
                type="button"
                on:click={handleStartTimerTask}
                class="w-full py-2 px-3 bg-cyber-void border border-cyber-cyan/40 hover:border-cyber-cyan text-white text-xs font-bold rounded-lg flex items-center justify-between transition-all group cursor-pointer"
              >
                <div class="flex items-center gap-2 truncate">
                  <span class="material-symbols-outlined text-[16px] text-cyber-cyan">open_in_new</span>
                  <span class="truncate">{task.sponsor_name || task.title}</span>
                </div>
                <span class="text-[10px] text-cyber-cyan uppercase font-bold flex items-center gap-1 group-hover:translate-x-1 transition-transform">
                  Sahifani Ochish ➔
                </span>
              </button>
            </div>

            <!-- Timer Progress Bar -->
            {#if isTimerStarted}
              <div class="space-y-1">
                <div class="flex justify-between text-[10px] text-slate-400 font-mono">
                  <span>Kutish taymeri:</span>
                  <span class="text-cyan-300 font-bold">{timerCountdown} soniya</span>
                </div>
                <div class="w-full h-1.5 bg-slate-800 rounded-full overflow-hidden">
                  <div 
                    class="h-full bg-gradient-to-r from-cyan-500 to-emerald-400 transition-all duration-1000"
                    style="width: {Math.max(0, Math.min(100, Math.round(((totalTimerSeconds - timerCountdown) / (totalTimerSeconds || 1)) * 100)))}%"
                  ></div>
                </div>
              </div>
            {/if}

            <!-- Claim Reward Button -->
            <button
              type="button"
              on:click={handleVerifyTimer}
              disabled={isSubmitting || !isTimerStarted || timerCountdown > 0}
              class="w-full py-2.5 px-3 bg-gradient-to-r from-emerald-500 to-cyan-500 hover:from-emerald-400 hover:to-cyan-400 text-slate-950 font-black text-xs uppercase tracking-widest flex items-center justify-center gap-1.5 shadow-[0_0_15px_rgba(0,255,157,0.4)] disabled:opacity-50 cursor-pointer chamfer-cut-sm transition-all active:scale-95"
            >
              {#if isSubmitting}
                <span class="material-symbols-outlined text-[16px] animate-spin">refresh</span>
                {$t('verifying_status') || 'Tasdiqlanmoqda...'}
              {:else if !isTimerStarted}
                <span class="material-symbols-outlined text-[16px]">play_arrow</span>
                Avval Havolaga O'ting
              {:else if timerCountdown > 0}
                <span class="material-symbols-outlined text-[16px]">timer</span>
                {timerCountdown}s Kutilmoqda...
              {:else}
                <span class="material-symbols-outlined text-[16px]">redeem</span>
                {$t('claim_reward_btn') || 'Mukofotni Qabul Qilish'}
              {/if}
            </button>
          </div>

        <!-- 4. INSTAGRAM & TIKTOK SOCIAL WITH AI VISION & SCREENSHOT -->
        {:else}
          <div class="space-y-3">
            <!-- Step 1: Start & Countdown -->
            <div class="bg-slate-900/70 border border-slate-800 p-3 chamfer-cut-sm space-y-2.5">
              <!-- VPN Warning for TikTok -->
              {#if task.task_type === 'tiktok'}
                <div class="p-2.5 rounded bg-amber-500/10 border border-amber-500/40 text-amber-300 text-[10px] space-y-1">
                  <div class="flex items-center gap-1.5 font-bold uppercase tracking-wider text-amber-400">
                    <span class="material-symbols-outlined text-[15px]">vpn_key</span>
                    Muhim Eslatma: Avval VPN yoqing!
                  </div>
                  <p class="text-[9.5px] text-amber-200/90 leading-normal">
                    O'zbekistonda TikTok cheklangan. Profilni ochish va obuna bo'lish uchun avval telefoningizda <b>VPN</b> yoqing.
                  </p>
                </div>
              {/if}

              <div class="flex items-center justify-between text-[11px]">
                <span class="text-slate-400">{$t('step1_visit_and_follow') || "1. Sahifaga o'ting va obuna bo'ling:"}</span>
                {#if countdownSeconds > 0}
                  <span class="text-amber-400 font-bold animate-pulse">⏱️ 00:{countdownSeconds < 10 ? '0' : ''}{countdownSeconds}</span>
                {:else if task.status === 'in_progress'}
                  <span class="text-emerald-400 font-bold">✓ {$t('ready') || 'Tayyor'}</span>
                {/if}
              </div>

              {#if task.target_identifier}
                <div class="flex items-center justify-between text-[10.5px] px-1 py-0.5 bg-slate-950/50 rounded border border-slate-800">
                  <span class="text-slate-400">Maqsadli Akkaunt:</span>
                  <span class="text-cyan-400 font-bold">@{task.target_identifier}</span>
                </div>
              {/if}

              <!-- Primary Action -->
              <button 
                type="button"
                on:click={handleOpenSocialLink}
                class="w-full py-2.5 px-3 bg-gradient-to-r from-purple-600/40 via-pink-600/30 to-cyan-500/30 border border-purple-500/60 hover:border-purple-400 text-white text-center font-black text-xs uppercase tracking-wider flex items-center justify-center gap-2 chamfer-cut-sm transition-all cursor-pointer active:scale-95 shadow-[0_0_15px_rgba(168,85,247,0.3)]"
              >
                <span class="material-symbols-outlined text-[18px]">
                  {task.task_type === 'tiktok' ? 'music_video' : task.task_type === 'youtube' ? 'smart_display' : 'photo_camera'}
                </span>
                {task.task_type === 'instagram' ? 'Instagram Profiliga O\'tish' : task.task_type === 'tiktok' ? 'TikTok Video / Profiliga O\'tish' : task.task_type === 'youtube' ? 'YouTube Kanaliga O\'tish' : 'Havolaga O\'tish'}
              </button>

              {#if task.task_type === 'tiktok'}
                <p class="text-[9.5px] text-slate-400 text-center leading-normal">
                  💡 <i>Sahifa ochilgach "Open TikTok" yoki "Open TikTok Lite" tugmasi orqali ilovaga kirishingiz mumkin.</i>
                </p>
              {/if}
            </div>

            <!-- Step 2: Upload Screenshot -->
            <div class="bg-slate-900/70 border border-slate-800 p-3 chamfer-cut-sm space-y-2.5">
              <div class="flex items-center justify-between text-[11px]">
                <span class="text-slate-400">{$t('step2_upload_screenshot') || '2. Obuna skrinshotini yuklang:'}</span>
                <span class="text-cyan-400 font-bold">AI Vision OCR</span>
              </div>

              {#if previewUrl}
                <div class="relative w-full h-36 rounded overflow-hidden border border-cyber-cyan/50 bg-black flex items-center justify-center">
                  <img src={previewUrl} alt="Screenshot Preview" class="h-full object-contain" loading="lazy" decoding="async" />
                  {#if isSubmitting}
                    <!-- AI Scanning HUD effect -->
                    <div class="absolute inset-0 bg-cyan-950/40 flex flex-col items-center justify-center">
                      <div class="w-full h-1 bg-cyber-cyan shadow-[0_0_12px_#00f0ff] animate-bounce"></div>
                      <span class="font-mono text-[10px] text-cyber-cyan font-black mt-2 bg-black/80 px-2 py-0.5 rounded border border-cyber-cyan/50 animate-pulse">
                        {$t('ai_checking_status') || 'AI Tekshirmoqda...'}
                      </span>
                    </div>
                  {/if}
                </div>
              {:else}
                <label class="w-full py-4 border-2 border-dashed border-slate-700 hover:border-cyber-cyan/60 rounded flex flex-col items-center justify-center gap-1.5 text-slate-400 hover:text-cyan-300 cursor-pointer bg-slate-950/40 transition-colors">
                  <span class="material-symbols-outlined text-2xl text-cyber-cyan">add_photo_alternate</span>
                  <span class="font-bold text-[11px]">{$t('select_screenshot_lbl') || 'Skrinshotni tanlang'}</span>
                  <span class="text-[9px] text-slate-500">(Following / Obuna)</span>
                  <input type="file" accept="image/*" on:change={handleFileChange} class="hidden" />
                </label>
              {/if}

              {#if previewUrl && !isSubmitting}
                <label class="block text-center text-[10px] text-slate-400 hover:text-white underline cursor-pointer">
                  {$t('select_other_image') || 'Boshqa rasm tanlash'}
                  <input type="file" accept="image/*" on:change={handleFileChange} class="hidden" />
                </label>
              {/if}

              <button 
                type="button"
                on:click={handleVerifyScreenshot}
                disabled={isSubmitting || !uploadedFile || countdownSeconds > 0}
                class="w-full py-2.5 px-3 cyber-btn-primary text-white font-black text-xs uppercase tracking-widest flex items-center justify-center gap-1.5 shadow-[0_0_15px_rgba(0,240,255,0.4)] disabled:opacity-50 cursor-pointer"
              >
                {#if isSubmitting}
                  <span class="material-symbols-outlined text-[16px] animate-spin">refresh</span>
                  {$t('ai_checking_status') || 'AI Tekshirmoqda...'}
                {:else if countdownSeconds > 0}
                  <span class="material-symbols-outlined text-[16px]">lock_clock</span>
                  {$currentLang === 'ru' ? `Таймер: осталось ${countdownSeconds}с` : $currentLang === 'en' ? `Timer: ${countdownSeconds}s left` : `Taymer: ${countdownSeconds}s qoldi`}
                {:else}
                  <span class="material-symbols-outlined text-[16px]">smart_toy</span>
                  {$t('verify_via_ai_btn') || 'AI Orqali Tekshirish'}
                {/if}
              </button>
            </div>
          </div>
        {/if}

        <!-- Status & Feedback Alerts -->
        {#if statusMessage}
          <div 
            class="p-2.5 rounded text-[10.5px] font-mono flex items-start gap-2 border animate-fade-in {statusType === 'success' ? 'bg-emerald-500/15 border-emerald-500/50 text-emerald-300' : statusType === 'error' ? 'bg-rose-500/15 border-rose-500/50 text-rose-300' : 'bg-cyan-500/15 border-cyan-500/50 text-cyan-300'}"
          >
            <span class="material-symbols-outlined text-[16px] flex-shrink-0 mt-0.5">
              {statusType === 'success' ? 'check_circle' : statusType === 'error' ? 'error' : 'info'}
            </span>
            <div class="leading-snug">{statusMessage}</div>
          </div>
        {/if}
      </div>
    </div>
  </div>
{/if}
