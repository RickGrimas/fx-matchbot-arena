<script>
  import { isEditProfileOpen } from '../stores/navStore';
  import { currentUser, handleProfileUpdate, userLoading } from '../stores/userStore';
  import { fetchUserSpinRewards } from '../stores/spinStore';
  import { t } from '../stores/i18nStore';
  import { playSfx, triggerHaptic } from '../stores/audioStore';

  let form = {
    first_name: '',
    in_game_name: '',
    pubg_id: '',
    bio: '',
    avatar_url: null,
    server: 'Yevropa',
    device: '90 FPS',
    fps: '90 FPS',
    play_style: 'Assaulter',
  };

  let fileInput;
  let isCropping = false;
  let error = '';
  let successMsg = '';

  let initialFps = '90 FPS';
  let isFpsLocked = false;
  let daysUntilFpsUnlock = 0;
  let nextFpsUnlockDateStr = '';

  $: if ($currentUser && $isEditProfileOpen) {
    const userFps = $currentUser.fps || $currentUser.device || '90 FPS';
    initialFps = userFps;
    form = {
      first_name: $currentUser.first_name || '',
      in_game_name: $currentUser.in_game_name || '',
      pubg_id: $currentUser.pubg_id || '',
      bio: $currentUser.bio || '',
      avatar_url: $currentUser.avatar_url || null,
      server: $currentUser.server || 'Yevropa',
      device: userFps,
      fps: userFps,
      play_style: $currentUser.play_style || 'Assaulter',
    };
    error = '';
    successMsg = '';

    // Check 30-day monthly limit on changing FPS
    const lastChange = $currentUser.fps_last_changed_at;
    if (lastChange) {
      const lastMs = new Date(lastChange).getTime();
      if (!isNaN(lastMs)) {
        const diffDays = (Date.now() - lastMs) / (1000 * 60 * 60 * 24);
        if (diffDays < 30) {
          isFpsLocked = true;
          daysUntilFpsUnlock = Math.max(1, Math.ceil(30 - diffDays));
          const unlockDate = new Date(lastMs + 30 * 24 * 60 * 60 * 1000);
          nextFpsUnlockDateStr = unlockDate.toLocaleDateString('uz-UZ', { day: '2-digit', month: '2-digit', year: 'numeric' });
        } else {
          isFpsLocked = false;
        }
      } else {
        isFpsLocked = false;
      }
    } else {
      isFpsLocked = false;
    }
  }

  function close() {
    playSfx('modal_close');
    isEditProfileOpen.set(false);
  }

  function triggerPickImage() {
    if (fileInput) {
      fileInput.click();
    }
  }

  function handleFileChange(event) {
    const file = event.target.files?.[0];
    if (!file) return;

    if (!file.type.startsWith('image/')) {
      error = 'Faqat rasm fayllarini yuklash mumkin (JPG, PNG, WEBP).';
      return;
    }

    isCropping = true;
    error = '';

    const reader = new FileReader();
    reader.onload = (e) => {
      const img = new Image();
      img.onload = () => {
        try {
          // HTML5 Canvas square 1:1 auto-crop
          const minDim = Math.min(img.width, img.height);
          const startX = (img.width - minDim) / 2;
          const startY = (img.height - minDim) / 2;

          const canvas = document.createElement('canvas');
          const targetSize = 400; // 400x400 high-res square avatar
          canvas.width = targetSize;
          canvas.height = targetSize;

          const ctx = canvas.getContext('2d');
          ctx.imageSmoothingEnabled = true;
          ctx.imageSmoothingQuality = 'high';

          ctx.drawImage(img, startX, startY, minDim, minDim, 0, 0, targetSize, targetSize);

          const squareBase64 = canvas.toDataURL('image/jpeg', 0.88);
          form.avatar_url = squareBase64;
          isCropping = false;

          triggerHaptic('success');
        } catch (cropErr) {
          console.error('Cropping error:', cropErr);
          form.avatar_url = e.target.result;
          isCropping = false;
        }
      };
      img.onerror = () => {
        error = 'Rasmni yuklashda xatolik yuz berdi.';
        isCropping = false;
      };
      img.src = e.target.result;
    };
    reader.readAsDataURL(file);
    event.target.value = '';
  }

  function removeAvatar() {
    form.avatar_url = null;
    triggerHaptic('light');
  }

  async function save() {
    error = '';
    if (!form.in_game_name.trim()) {
      playSfx('error');
      error = 'PUBG Nikneym bo\'sh bo\'lishi mumkin emas!';
      return;
    }
    if (!/^\d{7,12}$/.test(form.pubg_id.trim())) {
      error = $t('pubg_id_error') || 'PUBG ID 7 tadan 12 tagacha raqamdan iborat bo\'lishi kerak!';
      return;
    }

    form.device = form.fps || form.device || '90 FPS';
    form.fps = form.device;

    if (form.device !== initialFps && isFpsLocked) {
      error = `FPS parametrini oyiga faqat 1 marta o'zgartirish mumkin! Keyingi ruxsat ${daysUntilFpsUnlock} kundan keyin (${nextFpsUnlockDateStr}).`;
      return;
    }

    const res = await handleProfileUpdate(form);
    if (res.success) {
      playSfx('success');
      successMsg = 'O\'zgarishlar muvaffaqiyatli saqlandi!';
      triggerHaptic('success');
      fetchUserSpinRewards().catch(() => {});
      setTimeout(() => {
        close();
      }, 400);
    } else {
      error = res.error || 'Xatolik yuz berdi. Qaytadan urinib ko\'ring.';
    }
  }
</script>

{#if $isEditProfileOpen}
  <!-- Dedicated Full-View Slide-Over Page -->
  <div class="fixed inset-0 z-50 bg-cyber-void/98 backdrop-blur-2xl text-slate-100 flex flex-col overflow-y-auto animate-fade-in">
    <!-- Top Navigation Bar -->
    <div class="sticky top-0 z-10 bg-cyber-surface/90 backdrop-blur-xl border-b border-cyber-cyan/30 px-4 py-3 flex items-center justify-between shadow-neon-card max-w-md w-full mx-auto">
      <button 
        type="button"
        on:click={close}
        class="flex items-center gap-1.5 text-slate-400 hover:text-cyber-cyan transition-colors text-xs font-telemetry font-bold active:scale-95"
      >
        <span class="material-symbols-outlined text-[18px]">arrow_back</span>
        <span>{$t('back')}</span>
      </button>

      <span class="font-headline text-xs uppercase font-black tracking-wider text-white cyber-text-glow-cyan">
        {$t('edit_profile')}
      </span>

      <button 
        type="button"
        on:click={save}
        disabled={$userLoading}
        class="cyber-btn-primary px-3 py-1 font-headline text-[11px] font-black uppercase tracking-wider transition-all active:scale-95 shadow-sm chamfer-cut-sm"
      >
        {$t('save').toUpperCase()}
      </button>
    </div>

    <!-- Main Content Form Body -->
    <div class="flex-1 w-full max-w-md mx-auto p-4 space-y-4 pb-12">
      <!-- 1. AVATAR MANAGEMENT (Instagram & Esports Style, Square 1:1 Auto-Crop) -->
      <div class="cyber-card p-4 flex flex-col items-center justify-center relative shadow-neon-card">
        <div class="relative group">
          <!-- Square 1:1 Avatar Box -->
          <div class="w-24 h-24 sm:w-28 sm:h-28 bg-cyber-void border-2 border-cyan-400 shadow-[0_0_12px_rgba(0,240,255,0.3)] overflow-hidden relative flex items-center justify-center chamfer-cut-sm">
            {#if form.avatar_url}
              <img src="{form.avatar_url}" alt="Profil rasmi" class="w-full h-full object-cover" loading="lazy" decoding="async" />
            {:else}
              <div class="w-full h-full flex flex-col items-center justify-center bg-gradient-to-br from-cyber-surface to-cyber-void text-slate-300">
                <span class="material-symbols-outlined text-3xl text-cyber-cyan mb-0.5">account_circle</span>
                <span class="font-headline text-xs font-black tracking-wider text-slate-400 uppercase">
                  {form.in_game_name ? form.in_game_name.slice(0, 2).toUpperCase() : 'FX'}
                </span>
              </div>
            {/if}

            {#if isCropping}
              <div class="absolute inset-0 bg-black/70 flex flex-col items-center justify-center gap-1 text-[10px] font-telemetry text-white">
                <div class="w-5 h-5 border-2 border-cyber-cyan border-t-transparent rounded-full animate-spin shadow-[0_0_8px_#00f0ff]"></div>
                <span>Kesilmoqda...</span>
              </div>
            {/if}
          </div>

          <!-- Active Live Dot Badge -->
          <span class="absolute -bottom-1 -right-1 w-3.5 h-3.5 bg-cyber-emerald shadow-[0_0_6px_rgba(0,255,157,0.8)] border-2 border-cyber-void rounded-full"></span>
        </div>

        <!-- Hidden Native File Input -->
        <input 
          type="file" 
          accept="image/*" 
          bind:this={fileInput} 
          on:change={handleFileChange} 
          class="hidden" 
        />

        <!-- Avatar Action Buttons -->
        <div class="flex items-center gap-2 mt-3 font-telemetry">
          <button 
            type="button"
            on:click={triggerPickImage}
            class="cyber-btn-primary py-1.5 px-3 text-[11px] font-bold uppercase flex items-center gap-1.5 transition-all active:scale-95 shadow-sm chamfer-cut-sm"
          >
            <span class="material-symbols-outlined text-[15px]">photo_camera</span>
            <span>{form.avatar_url ? $t('change_avatar_btn') : $t('upload_avatar_btn')}</span>
          </button>

          {#if form.avatar_url}
            <button 
              type="button"
              on:click={removeAvatar}
              class="py-1.5 px-2.5 bg-slate-800/90 hover:bg-slate-700 text-slate-300 hover:text-cyber-red text-[11px] font-bold uppercase flex items-center gap-1 transition-all active:scale-95 border border-slate-700 chamfer-cut-sm"
              title="Standart rasmga qaytarish"
            >
              <span class="material-symbols-outlined text-[15px]">delete</span>
              <span>{$t('delete_avatar_btn')}</span>
            </button>
          {/if}
        </div>

        <span class="text-[9px] text-slate-500 font-telemetry mt-2 text-center">
          {$t('crop_notice')}
        </span>
      </div>

      <!-- Feedback Messages -->
      {#if error}
        <div class="p-2.5 bg-cyber-red/10 border border-cyber-red/60 text-cyber-red text-xs font-telemetry flex items-center gap-2 chamfer-cut-sm shadow-neon-red/20">
          <span class="material-symbols-outlined text-[16px] text-cyber-red">error</span>
          <span>{error}</span>
        </div>
      {/if}

      {#if successMsg}
        <div class="p-2.5 bg-cyber-emerald/10 border border-cyber-emerald/60 text-cyber-emerald text-xs font-telemetry flex items-center gap-2 chamfer-cut-sm shadow-neon-emerald/20">
          <span class="material-symbols-outlined text-[16px] text-cyber-emerald">check_circle</span>
          <span>{successMsg}</span>
        </div>
      {/if}

      <!-- 2. IDENTITY CREDENTIALS (Instagram-Style Structure) -->
      <div class="cyber-card p-4 space-y-3.5 shadow-neon-card">
        <div class="flex items-center gap-1.5 pb-2 border-b border-slate-800/80">
          <span class="material-symbols-outlined text-cyber-red text-[18px]">badge</span>
          <span class="font-headline text-xs text-white uppercase font-bold tracking-wider cyber-text-glow-cyan">
            {$t('personal_info')}
          </span>
        </div>

        <!-- Telegram Name (Display Name) -->
        <div class="space-y-1">
          <label for="edit-fname" class="text-[10px] text-slate-400 font-telemetry uppercase font-bold flex items-center justify-between">
            <span>{$t('telegram_name_label')}</span>
            <span class="text-[9px] text-slate-500">{$t('main_header_sub')}</span>
          </label>
          <input 
            id="edit-fname"
            type="text"
            bind:value={form.first_name}
            placeholder="Vortex Operator"
            class="w-full bg-cyber-void border border-slate-800 focus:border-cyber-cyan focus:shadow-neon-cyan/20 p-2 text-white font-telemetry text-[16px] sm:text-xs outline-none transition-colors chamfer-cut-sm"
          />
        </div>

        <!-- PUBG Nickname (Handle) -->
        <div class="space-y-1">
          <label for="edit-ign" class="text-[10px] text-slate-400 font-telemetry uppercase font-bold flex items-center justify-between">
            <span>{$t('pubg_ign_label')}</span>
            <span class="text-cyber-red text-[9px] font-black">{$t('required_badge')}</span>
          </label>
          <div class="relative flex items-center">
            <span class="absolute left-2.5 text-slate-500 font-telemetry text-xs font-bold">@</span>
            <input 
              id="edit-ign"
              type="text"
              bind:value={form.in_game_name}
              placeholder="GHOSTMAN02"
              class="w-full bg-cyber-void border border-slate-800 focus:border-cyber-cyan focus:shadow-neon-cyan/20 pl-6 p-2 text-white font-telemetry text-[16px] sm:text-xs outline-none transition-colors uppercase font-bold chamfer-cut-sm"
            />
          </div>
        </div>

        <!-- PUBG Official ID -->
        <div class="space-y-1">
          <label for="edit-pubgid" class="text-[10px] text-slate-400 font-telemetry uppercase font-bold flex items-center justify-between">
            <span>{$t('pubg_official_id')}</span>
            <span class="text-slate-500 text-[9px]">7-12 xonali raqam</span>
          </label>
          <input 
            id="edit-pubgid"
            type="text"
            inputmode="numeric"
            maxlength="12"
            bind:value={form.pubg_id}
            on:input={(e) => form.pubg_id = e.target.value.replace(/\D/g, '').slice(0, 12)}
            placeholder="5192840192"
            class="w-full bg-cyber-void border border-slate-800 focus:border-cyber-cyan focus:shadow-neon-cyan/20 p-2 text-white font-telemetry text-[16px] sm:text-xs outline-none transition-colors font-bold tracking-wider chamfer-cut-sm"
          />
        </div>

        <!-- Gaming FPS Selection (45, 60, 90, 120 FPS) -->
        <div class="space-y-1.5">
          <div class="text-[10px] text-slate-400 font-telemetry uppercase font-bold flex items-center justify-between">
            <span class="flex items-center gap-1">
              <span class="material-symbols-outlined text-[14px] text-cyber-cyan">bolt</span>
              <span>{$t('game_fps_label')}</span>
            </span>
            {#if isFpsLocked}
              <span class="text-amber-400 text-[9px] font-bold flex items-center gap-1 bg-amber-500/10 px-1.5 py-0.5 border border-amber-500/30 chamfer-cut-sm">
                <span class="material-symbols-outlined text-[11px]">lock</span>
                <span>{daysUntilFpsUnlock} {$t('fps_locked_hint')} ({nextFpsUnlockDateStr})</span>
              </span>
            {:else}
              <span class="text-cyber-cyan text-[9px] font-bold flex items-center gap-1">
                <span class="material-symbols-outlined text-[11px]">history</span>
                <span>{$t('monthly_fps_limit')}</span>
              </span>
            {/if}
          </div>

          <div class="grid grid-cols-4 gap-1.5 pt-0.5">
            {#each ['45 FPS', '60 FPS', '90 FPS', '120 FPS'] as fpsOpt}
              {@const isSelected = (form.fps === fpsOpt || form.device === fpsOpt)}
              {@const isDisabled = isFpsLocked && !isSelected}
              <button
                type="button"
                disabled={isDisabled}
                on:click={() => {
                  if (isDisabled) return;
                  form.fps = fpsOpt;
                  form.device = fpsOpt;
                }}
                class="py-2 px-1 text-center font-telemetry text-xs font-black uppercase transition-all border chamfer-cut-sm {isSelected ? 'bg-cyber-cyan/20 border-2 border-cyber-cyan text-cyber-cyan shadow-[0_0_12px_rgba(0,240,255,0.4)]' : isDisabled ? 'opacity-40 cursor-not-allowed bg-slate-900 border-slate-800 text-slate-600' : 'bg-cyber-void border-slate-800 text-slate-400 hover:text-white hover:border-slate-700'}"
                title={isDisabled ? `Oyiga faqat 1 marta o'zgartirish mumkin. Keyingi ruxsat: ${nextFpsUnlockDateStr}` : fpsOpt}
              >
                <div class="flex items-center justify-center gap-0.5">
                  {#if isDisabled}
                    <span class="material-symbols-outlined text-[10px] text-slate-500">lock</span>
                  {/if}
                  <span>{fpsOpt}</span>
                </div>
              </button>
            {/each}
          </div>

          {#if isFpsLocked}
            <div class="p-2 bg-amber-500/10 border border-amber-500/30 text-amber-300 text-[10px] font-telemetry flex items-start gap-1.5 chamfer-cut-sm mt-1">
              <span class="material-symbols-outlined text-[14px] text-amber-400 flex-shrink-0 mt-0.5">lock_clock</span>
              <span>FPS parametri oyiga faqat 1 marta o'zgartiriladi. Sizning navbatdagi o'zgartirish ruxsatingiz <strong>{nextFpsUnlockDateStr}</strong> sanasida ochiladi ({daysUntilFpsUnlock} kun qoldi).</span>
            </div>
          {/if}
        </div>

        <!-- O'zingiz haqingizda (Bio / Description) -->
        <div class="space-y-1">
          <label for="edit-bio" class="text-[10px] text-slate-400 font-telemetry uppercase font-bold flex items-center justify-between">
            <span>{$t('bio_label')}</span>
            <span class="text-[9px] text-slate-500 font-mono">{form.bio ? form.bio.length : 0}/200</span>
          </label>
          <textarea 
            id="edit-bio"
            rows="3"
            maxlength="200"
            bind:value={form.bio}
            placeholder="⚡ 90 FPS Assaulter | Fx Clan | Fair Play Only. TDM Warehouse arenasida 1v1 matchlar uchun tayyorman."
            class="w-full bg-cyber-void border border-slate-800 focus:border-cyber-cyan focus:shadow-neon-cyan/20 p-2 text-slate-200 font-telemetry text-xs outline-none transition-colors resize-none chamfer-cut-sm"
          ></textarea>
        </div>
      </div>

      <!-- Bottom Action Buttons -->
      <div class="pt-2 flex items-center gap-2">
        <button 
          type="button"
          on:click={close}
          class="flex-1 py-2.5 bg-slate-800 hover:bg-slate-700 text-slate-300 font-headline text-xs font-bold uppercase transition-colors chamfer-cut-sm"
        >
          {$t('cancel')}
        </button>

        <button 
          type="button"
          on:click={save}
          disabled={$userLoading}
          class="cyber-btn-primary flex-1 py-2.5 font-headline text-xs font-black uppercase tracking-wider transition-all active:scale-95 shadow-md flex items-center justify-center gap-1.5 chamfer-cut-sm"
        >
          {#if $userLoading}
            <span class="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin"></span>
            <span>{$t('saving')}</span>
          {:else}
            <span class="material-symbols-outlined text-[16px]">save</span>
            <span>{$t('save')}</span>
          {/if}
        </button>
      </div>
    </div>
  </div>
{/if}
