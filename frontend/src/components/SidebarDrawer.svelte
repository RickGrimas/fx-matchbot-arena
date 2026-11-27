<script>
  import { isSidebarOpen, isEditProfileOpen, navigateTo } from '../stores/navStore';
  import { openReferralSection, claimableReferralsCount } from '../stores/referralStore';
  import { currentLang, setLanguage, t, formatUserName } from '../stores/i18nStore';
  import { currentUser } from '../stores/userStore';
  import { coinsBalance } from '../stores/coinStore';
  import { userSpinRewards, fetchUserSpinRewards, useSpinInventoryItem } from '../stores/spinStore';
  import { notificationsEnabled, toggleNotifications } from '../stores/notificationStore';
  import { 
    isAudioMuted, 
    audioVolume,
    toggleAudioMute, 
    setAudioVolume,
    isBgmMuted,
    bgmVolume,
    isBgmPlaying,
    toggleBgmMute,
    setBgmVolume,
    startBgm,
    pauseBgm,
    toggleAllAudio,
    playSfx,
    isHapticEnabled,
    toggleHaptics,
    triggerHaptic,
    testHapticPattern
  } from '../stores/audioStore';

  // Navigation views: 'menu' (main list) | 'rewards' | 'audio' | 'settings'
  let currentView = 'menu';
  let feedbackMsg = '';
  let toastTimer;
  let isUsingItem = false;

  // Whenever sidebar closes or opens, reset to main menu view
  $: if (!$isSidebarOpen) {
    currentView = 'menu';
    feedbackMsg = '';
  }

  $: availableSpinRewards = ($userSpinRewards?.items || []).filter(i => i.status !== 'used');
  $: totalItems = availableSpinRewards.length;

  function setView(view) {
    playSfx('tap');
    currentView = view;
    triggerHaptic('light');
    if (view === 'rewards') {
      fetchUserSpinRewards().catch(() => {});
    }
  }

  async function handleUseSpinItem(item) {
    if (isUsingItem || !item || item.status === 'used') return;
    if (item.reward_type === 'uc') {
      showToast($currentLang === 'ru' ? 'UC начисляется администратором через Midasbuy' : "UC admin tomonidan Midasbuy orqali yuboriladi");
      return;
    }
    isUsingItem = true;
    playSfx('tap');
    triggerHaptic('medium');
    try {
      const res = await useSpinInventoryItem(item.id);
      if (res && res.success) {
        playSfx('success');
        showToast(res.message || "Muvaffaqiyatli ishlatildi!");
      } else {
        showToast(res?.message || "Xatolik yuz berdi");
      }
    } catch (err) {
      showToast("Xatolik yuz berdi");
    } finally {
      isUsingItem = false;
    }
  }

  function showToast(msg) {
    feedbackMsg = msg;
    triggerHaptic('success');
    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { feedbackMsg = ''; }, 3000);
  }

  function close() {
    playSfx('modal_close');
    isSidebarOpen.set(false);
  }

  function handleOpenEditProfile() {
    playSfx('modal_open');
    isSidebarOpen.set(false);
    isEditProfileOpen.set(true);
    triggerHaptic('medium');
  }

  function handleToggleNotif() {
    const next = !$notificationsEnabled;
    toggleNotifications(next);
    playSfx(next ? 'toggle_on' : 'toggle_off');
    triggerHaptic(next ? 'medium' : 'light');
    showToast(
      next 
        ? ($currentLang === 'ru' ? 'Уведомления включены' : 'Bildirishnomalar yoqildi')
        : ($currentLang === 'ru' ? 'Уведомления отключены' : 'Bildirishnomalar o\'chirildi')
    );
  }

  function handleToggleHaptics() {
    const next = toggleHaptics();
    playSfx(next ? 'toggle_on' : 'toggle_off');
    if (next) {
      triggerHaptic('medium');
    }
    showToast(
      next 
        ? ($currentLang === 'ru' ? 'Вибрация включена' : $currentLang === 'en' ? 'Haptics enabled' : 'Tebranish yoqildi')
        : ($currentLang === 'ru' ? 'Вибрация отключена' : $currentLang === 'en' ? 'Haptics disabled' : "Tebranish o'chirildi")
    );
  }

  function testHapticStyle(type = 'medium') {
    playSfx('ui_tap');
    triggerHaptic(type);
    showToast(
      $currentLang === 'ru' ? `Тест вибрации: ${type}` : $currentLang === 'en' ? `Haptic test: ${type}` : `Tebranish testi: ${type}`
    );
  }

  function handleSetLang(lang) {
    playSfx('tap');
    setLanguage(lang);
    triggerHaptic('light');
  }

  function testHaptic(type) {
    triggerHaptic(type === 'impact' ? 'heavy' : 'success');
  }

  // Audio actions
  function handleToggleMasterAudio() {
    const isMutedNow = toggleAllAudio();
    showToast(
      isMutedNow 
        ? ($currentLang === 'ru' ? 'Все звуки выключены' : 'Barcha ovozlar o\'chirildi') 
        : ($currentLang === 'ru' ? 'Все звуки включены' : 'Barcha ovozlar yoqildi')
    );
    triggerHaptic('medium');
  }

  function handleToggleBgm() {
    const muted = toggleBgmMute();
    showToast(
      muted 
        ? ($currentLang === 'ru' ? 'Музыка выключена' : 'Musiqa o\'chirildi') 
        : ($currentLang === 'ru' ? 'Музыка включена' : 'Musiqa yoqildi')
    );
    triggerHaptic('light');
  }

  function handleToggleSfx() {
    const muted = toggleAudioMute();
    showToast(
      muted 
        ? ($currentLang === 'ru' ? 'SFX выключен' : 'SFX ovozlari o\'chirildi') 
        : ($currentLang === 'ru' ? 'SFX включен' : 'SFX ovozlari yoqildi')
    );
    triggerHaptic('light');
  }

  function testSfxSound() {
    playSfx('ui_tap');
    triggerHaptic('light');
  }
</script>

{#if $isSidebarOpen}
  <!-- Backdrop: closes menu on click -->
  <div 
    class="fixed inset-0 z-50 bg-black/65 backdrop-blur-[2px] animate-fade-in"
    on:click={close}
    on:keydown={(e) => (e.key === 'Escape' || e.key === 'Enter') && close()}
    role="button"
    tabindex="0"
    aria-label="Yopish"
  ></div>

  <!-- Centered App Boundary Constraint (Ensures sidebar stays inside app bounds on PC) -->
  <div class="fixed inset-0 z-50 pointer-events-none">
    <div class="max-w-md mx-auto h-full relative">
      <!-- Compact Floating Sidebar Menu anchored at top-right under the menu button -->
      <aside 
        class="pointer-events-auto absolute top-14 right-2 sm:right-3 w-[250px] sm:w-[270px] max-w-[calc(100vw-24px)] bg-[#070b13]/98 border border-cyber-cyan/50 shadow-[0_8px_32px_rgba(0,0,0,0.85),0_0_20px_rgba(0,240,255,0.2)] flex flex-col z-50 select-none overflow-hidden max-h-[calc(100vh-76px)] chamfer-cut-sm animate-scale-in"
        aria-label="Sidebar Menyu"
      >
        <!-- ============================================== -->
        <!-- VIEW 1: MAIN MENU (Hierarchical List)         -->
        <!-- ============================================== -->
        {#if currentView === 'menu'}
          <!-- Top Header -->
          <div class="h-10 px-3 flex items-center justify-between border-b border-cyber-cyan/40 bg-cyber-void/90 flex-shrink-0">
            <div class="flex items-center gap-1.5">
              <span class="w-1.5 h-1.5 bg-cyber-cyan rounded-full animate-ping"></span>
              <span class="font-headline text-[10.5px] font-black uppercase tracking-wider text-white cyber-text-glow-cyan">
                FX ARENA // {$currentLang === 'ru' ? 'МЕНЮ' : $currentLang === 'en' ? 'MENU' : 'MENYU'}
              </span>
            </div>
            <button 
              type="button" 
              on:click={close}
              class="w-6 h-6 flex items-center justify-center bg-cyber-void border border-slate-700/80 hover:border-cyber-red text-slate-300 hover:text-cyber-red transition-colors chamfer-cut-sm active:scale-95"
              title="{$t('close')}"
            >
              <span class="material-symbols-outlined text-[15px]">close</span>
            </button>
          </div>

          <!-- Main Menu Body -->
          <div class="flex-1 overflow-y-auto p-2 space-y-1.5 font-telemetry animate-slide-view">
            <!-- User Mini HUD Card -->
            <button 
              type="button"
              on:click={handleOpenEditProfile}
              class="w-full text-left cyber-card p-2 border border-cyber-cyan/35 hover:border-cyber-cyan/60 chamfer-cut-sm bg-[#0a0f1d]/90 flex items-center gap-2 transition-all active:scale-[0.99] cursor-pointer"
              title="{$t('edit_profile')}"
            >
              <div class="w-8 h-8 bg-slate-900 border border-cyber-cyan/60 flex items-center justify-center chamfer-cut-sm overflow-hidden flex-shrink-0 shadow-[0_0_8px_rgba(0,240,255,0.3)]">
                {#if $currentUser?.avatar_url}
                  <img src="{$currentUser.avatar_url}" alt="Avatar" class="w-full h-full object-cover" loading="lazy" decoding="async" />
                {:else}
                  <span class="font-black text-cyber-cyan text-[11px]">
                    {($currentUser?.in_game_name || 'FX').slice(0, 2).toUpperCase()}
                  </span>
                {/if}
              </div>
              <div class="flex-1 min-w-0">
                <div class="flex items-center gap-1.5">
                  <span class="font-headline text-[11px] font-bold text-white truncate">
                    {formatUserName($currentUser?.in_game_name || 'VORTEX', $currentLang)}
                  </span>
                  <span class="w-1.5 h-1.5 bg-cyber-emerald rounded-full flex-shrink-0 animate-pulse"></span>
                </div>
                <div class="flex items-center gap-1.5 mt-0.5 text-[8.5px]">
                  <span class="text-amber-400 font-bold font-mono">
                    🪙 {($coinsBalance || 0).toLocaleString()} FXC
                  </span>
                  <span class="text-slate-600">•</span>
                  <span class="text-slate-400 font-mono truncate">
                    ID: {$currentUser?.pubg_id || ($currentLang === 'ru' ? 'Не указан' : 'Kiritilmagan')}
                  </span>
                </div>
              </div>
            </button>

            <!-- Tagma-tag Bo'limlar Ro'yxati (Stacked Menu Items) -->
            <div class="space-y-1.5 pt-0.5">
              <!-- Item 0: Do'stlarni Taklif Qilish (Referal) -->
              <button 
                type="button"
                on:click={() => { isSidebarOpen.set(false); openReferralSection(); playSfx('tab_switch'); }}
                class="w-full text-left p-2 cyber-card border border-amber-400/45 hover:border-amber-300 hover:bg-amber-500/10 transition-all duration-150 chamfer-cut-sm flex items-center justify-between gap-2 group active:scale-[0.98]"
              >
                <div class="flex items-center gap-2 min-w-0">
                  <div class="w-6 h-6 rounded bg-amber-500/15 border border-amber-400/60 flex items-center justify-center text-amber-300 group-hover:scale-105 transition-transform flex-shrink-0">
                    <span class="material-symbols-outlined text-[15px]">group_add</span>
                  </div>
                  <div class="flex flex-col min-w-0 text-left">
                    <span class="font-headline text-[10.5px] font-black uppercase tracking-wider text-white group-hover:text-amber-300 transition-colors truncate">
                      {$currentLang === 'ru' ? 'ПРИГЛАСИТЬ ДРУЗЕЙ' : $currentLang === 'en' ? 'INVITE FRIENDS' : "DO'STLARNI TAKLIF QILISH"}
                    </span>
                    <span class="text-[8.5px] text-slate-400 truncate">
                      {$currentLang === 'ru' ? 'Реферальная ссылка & бонусы' : $currentLang === 'en' ? 'Referral link & milestone chests' : 'Referal havola va bosqich bonuslari'}
                    </span>
                  </div>
                </div>
                <div class="flex items-center gap-1 flex-shrink-0">
                  {#if $claimableReferralsCount > 0}
                    <span class="text-[8.5px] font-bold px-1.5 py-0.5 bg-amber-500/25 text-amber-300 border border-amber-400/60 chamfer-cut-sm font-mono animate-pulse">
                      {$claimableReferralsCount}
                    </span>
                  {/if}
                  <span class="material-symbols-outlined text-[15px] text-slate-500 group-hover:text-amber-300 group-hover:translate-x-0.5 transition-all">
                    chevron_right
                  </span>
                </div>
              </button>

              <!-- Item 1: Profilni Tahrirlash (Direct Edit Profile) -->
              <button 
                type="button"
                on:click={handleOpenEditProfile}
                class="w-full text-left p-2 cyber-card border border-cyber-cyan/30 hover:border-cyber-cyan hover:bg-cyber-cyan/5 transition-all duration-150 chamfer-cut-sm flex items-center justify-between gap-2 group active:scale-[0.98]"
              >
                <div class="flex items-center gap-2 min-w-0">
                  <div class="w-6 h-6 rounded bg-cyber-cyan/10 border border-cyber-cyan/40 flex items-center justify-center text-cyber-cyan group-hover:scale-105 transition-transform flex-shrink-0">
                    <span class="material-symbols-outlined text-[15px]">edit_square</span>
                  </div>
                  <div class="flex flex-col min-w-0 text-left">
                    <span class="font-headline text-[10.5px] font-black uppercase tracking-wider text-white group-hover:text-cyber-cyan transition-colors truncate">
                      {$t('edit_profile') || 'PROFILNI TAHRIRLASH'}
                    </span>
                    <span class="text-[8.5px] text-slate-400 truncate">
                      {$currentLang === 'ru' ? 'Никнейм, ID, FPS' : 'Nikneym, ID, FPS sozlamalari'}
                    </span>
                  </div>
                </div>
                <span class="material-symbols-outlined text-[15px] text-slate-500 group-hover:text-cyber-cyan group-hover:translate-x-0.5 transition-all flex-shrink-0">
                  chevron_right
                </span>
              </button>

              <!-- Item 2: Sovg'alar & Inventar -->
              <button 
                type="button"
                on:click={() => setView('rewards')}
                class="w-full text-left p-2 cyber-card border border-amber-500/30 hover:border-amber-400 hover:bg-amber-500/5 transition-all duration-150 chamfer-cut-sm flex items-center justify-between gap-2 group active:scale-[0.98]"
              >
                <div class="flex items-center gap-2 min-w-0">
                  <div class="w-6 h-6 rounded bg-amber-500/10 border border-amber-500/40 flex items-center justify-center text-amber-400 group-hover:scale-105 transition-transform flex-shrink-0">
                    <span class="material-symbols-outlined text-[15px]">inventory_2</span>
                  </div>
                  <div class="flex flex-col min-w-0 text-left">
                    <span class="font-headline text-[10.5px] font-black uppercase tracking-wider text-white group-hover:text-amber-400 transition-colors truncate">
                      {$t('rewards_tab').toUpperCase()} & {$currentLang === 'ru' ? 'ИНВЕНТАРЬ' : $currentLang === 'en' ? 'INVENTORY' : 'INVENTAR'}
                    </span>
                    <span class="text-[8.5px] text-slate-400 truncate">
                      {$currentLang === 'ru' ? 'Выигранные ваучеры и призы' : $currentLang === 'en' ? 'Won vouchers & rewards' : 'Yutilgan vaucher va sovrinlar'}
                    </span>
                  </div>
                </div>
                <div class="flex items-center gap-1 flex-shrink-0">
                  <span class="text-[8.5px] font-bold px-1.5 py-0.5 bg-amber-500/20 text-amber-300 border border-amber-500/40 chamfer-cut-sm font-mono">
                    {totalItems} {$currentLang === 'ru' ? 'предм.' : 'ta'}
                  </span>
                  <span class="material-symbols-outlined text-[15px] text-slate-500 group-hover:text-amber-400 group-hover:translate-x-0.5 transition-all">
                    chevron_right
                  </span>
                </div>
              </button>

              <!-- Item 3: Yangi Ovoz Sozlamalari Bo'limi (Audio Settings) -->
              <button 
                type="button"
                on:click={() => setView('audio')}
                class="w-full text-left p-2 cyber-card border border-cyber-cyan/35 hover:border-cyber-cyan hover:bg-cyber-cyan/5 transition-all duration-150 chamfer-cut-sm flex items-center justify-between gap-2 group active:scale-[0.98]"
              >
                <div class="flex items-center gap-2 min-w-0">
                  <div class="w-6 h-6 rounded bg-cyber-cyan/15 border border-cyber-cyan/40 flex items-center justify-center text-cyber-cyan group-hover:scale-105 transition-transform flex-shrink-0">
                    <span class="text-xs select-none">
                      {#if $isAudioMuted && $isBgmMuted}
                        🔇
                      {:else if !$isBgmMuted && $isBgmPlaying}
                        🎵
                      {:else}
                        🔊
                      {/if}
                    </span>
                  </div>
                  <div class="flex flex-col min-w-0 text-left">
                    <span class="font-headline text-[10.5px] font-black uppercase tracking-wider text-white group-hover:text-cyber-cyan transition-colors truncate">
                      {$t('audio_settings') || 'OVOZ SOZLAMALARI'}
                    </span>
                    <span class="text-[8.5px] text-slate-400 truncate">
                      {$t('audio_settings_desc') || 'Musiqa va SFX tovushlari'}
                    </span>
                  </div>
                </div>
                <div class="flex items-center gap-1 flex-shrink-0">
                  <span class="text-[8.5px] font-bold px-1.5 py-0.5 chamfer-cut-sm font-mono {$isAudioMuted && $isBgmMuted ? 'bg-rose-500/20 text-rose-300 border border-rose-500/40' : 'bg-cyber-cyan/20 text-cyber-cyan border border-cyber-cyan/40'}">
                    {#if $isAudioMuted && $isBgmMuted}
                      {$currentLang === 'ru' ? 'ВЫКЛ' : 'O\'CHIQ'}
                    {:else if !$isBgmMuted && $isBgmPlaying}
                      🎵 ON
                    {:else}
                      {Math.round($audioVolume * 100)}%
                    {/if}
                  </span>
                  <span class="material-symbols-outlined text-[15px] text-slate-500 group-hover:text-cyber-cyan group-hover:translate-x-0.5 transition-all">
                    chevron_right
                  </span>
                </div>
              </button>

              <!-- Item 4: Ilova Sozlamalari (General Settings) -->
              <button 
                type="button"
                on:click={() => setView('settings')}
                class="w-full text-left p-2 cyber-card border border-slate-700/80 hover:border-cyber-cyan hover:bg-cyber-cyan/5 transition-all duration-150 chamfer-cut-sm flex items-center justify-between gap-2 group active:scale-[0.98]"
              >
                <div class="flex items-center gap-2 min-w-0">
                  <div class="w-6 h-6 rounded bg-slate-800/80 border border-slate-700 flex items-center justify-center text-cyber-cyan group-hover:scale-105 transition-transform flex-shrink-0">
                    <span class="material-symbols-outlined text-[15px]">settings</span>
                  </div>
                  <div class="flex flex-col min-w-0 text-left">
                    <span class="font-headline text-[10.5px] font-black uppercase tracking-wider text-white group-hover:text-cyber-cyan transition-colors truncate">
                      {$t('settings').toUpperCase()}
                    </span>
                    <span class="text-[8.5px] text-slate-400 truncate">
                      {$currentLang === 'ru' ? 'Язык, вибрация, система' : 'Til, bildirishnoma, sozlamalar'}
                    </span>
                  </div>
                </div>
                <span class="material-symbols-outlined text-[15px] text-slate-500 group-hover:text-cyber-cyan group-hover:translate-x-0.5 transition-all flex-shrink-0">
                  chevron_right
                </span>
              </button>
            </div>
          </div>

        <!-- ============================================== -->
        <!-- VIEW 2: REWARDS & INVENTORY DRILL-DOWN        -->
        <!-- ============================================== -->
        {:else if currentView === 'rewards'}
          <!-- Header with Back Button -->
          <div class="h-10 px-3 flex items-center justify-between border-b border-amber-500/40 bg-cyber-void/90 flex-shrink-0">
            <button 
              type="button"
              on:click={() => setView('menu')}
              class="flex items-center gap-1 text-[10.5px] font-headline font-bold uppercase text-amber-400 hover:text-white transition-colors active:scale-95"
            >
              <span class="material-symbols-outlined text-[15px]">arrow_back</span>
              <span>{$t('back') || 'Orqaga'}</span>
            </button>
            <span class="font-headline text-[10.5px] font-black uppercase tracking-wider text-white">
              {$t('rewards_tab').toUpperCase()}
            </span>
            <button 
              type="button" 
              on:click={close}
              class="w-6 h-6 flex items-center justify-center bg-cyber-void border border-slate-700/80 hover:border-cyber-red text-slate-300 hover:text-cyber-red transition-colors chamfer-cut-sm active:scale-95"
              title="{$t('close')}"
            >
              <span class="material-symbols-outlined text-[15px]">close</span>
            </button>
          </div>

          <!-- Rewards Body -->
          <div class="flex-1 overflow-y-auto p-2 space-y-2 font-telemetry animate-slide-view">
            <!-- Toast feedback banner if active -->
            {#if feedbackMsg}
              <div class="p-1.5 bg-emerald-950/90 border border-cyber-emerald text-emerald-200 text-center font-bold chamfer-cut-sm text-[9.5px] animate-fade-in shadow-neon-emerald">
                {feedbackMsg}
              </div>
            {/if}

            <div class="flex items-center justify-between px-0.5">
              <span class="text-[9px] text-amber-400 font-bold uppercase tracking-wider flex items-center gap-1">
                <span class="material-symbols-outlined text-[12px]">inventory_2</span>
                {$currentLang === 'ru' ? 'СОКРОВИЩНИЦА & ИНВЕНТАРЬ' : 'SOVRINLAR & INVENTAR'}
              </span>
              <span class="text-[8.5px] font-mono text-amber-300 font-bold px-1.5 py-0.2 bg-amber-500/20 border border-amber-500/40 chamfer-cut-sm">
                {totalItems} {$currentLang === 'ru' ? 'предм.' : 'ta'}
              </span>
            </div>

            <!-- 1. Real Server Spin Rewards Section -->
            {#if $userSpinRewards?.loading}
              <div class="p-4 flex flex-col items-center justify-center gap-2 bg-slate-900/60 border border-slate-800 chamfer-cut-sm">
                <div class="w-5 h-5 border-2 border-amber-400 border-t-transparent rounded-full animate-spin"></div>
                <span class="text-[8.5px] text-slate-400 uppercase font-mono">Yuklanmoqda...</span>
              </div>
            {:else if availableSpinRewards.length > 0}
              <div class="space-y-1.5">
                {#each availableSpinRewards as item (item.id)}
                  <div class="bg-gradient-to-r from-slate-900/95 via-slate-900/90 to-amber-950/30 border border-amber-500/40 p-2 chamfer-cut-sm flex items-center justify-between gap-2 shadow-[0_0_10px_rgba(245,158,11,0.08)]">
                    <div class="flex items-center gap-2 min-w-0">
                      <div class="w-7 h-7 rounded bg-amber-500/15 border border-amber-400/50 flex items-center justify-center text-amber-300 flex-shrink-0 text-xs shadow-inner">
                        {#if item.reward_type === 'uc'}
                          💎
                        {:else if item.reward_type === 'card_pick'}
                          🎴
                        {:else if item.reward_type === 'energy_refill' || item.reward_type === 'booster'}
                          ⚡
                        {:else if item.reward_type === 'crate' || item.reward_type === 'airdrop' || item.reward_type === 'item'}
                          📦
                        {:else if item.reward_type === 'ticket' || item.reward_type === 'vip' || item.reward_type === 'coupon'}
                          🎟️
                        {:else if item.reward_type === 'coins' || item.reward_type === 'coin'}
                          🪙
                        {:else if item.reward_type === 'spin' || item.reward_type === 'spins'}
                          🎰
                        {:else}
                          🎁
                        {/if}
                      </div>
                      <div class="flex flex-col min-w-0">
                        <span class="font-headline font-bold text-white text-[10px] truncate leading-tight">
                          {item.title}
                        </span>
                        <div class="flex items-center gap-1.5 text-[8px] text-slate-400 mt-0.5">
                          <span class="font-mono text-amber-400 font-bold">{item.voucher_code || 'VOUCHER'}</span>
                          {#if item.reward_type === 'uc'}
                            <span class="px-1 py-0.2 rounded text-[7px] font-mono {item.status === 'sent' ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/40' : 'bg-amber-500/20 text-amber-300 border border-amber-500/40'}">
                              {item.status === 'sent' ? 'YUBORILGAN' : 'KUTILMOQDA'}
                            </span>
                          {/if}
                        </div>
                      </div>
                    </div>

                    <div class="flex-shrink-0">
                      {#if item.reward_type === 'uc'}
                        <button 
                          type="button"
                          on:click={() => handleUseSpinItem(item)}
                          class="px-2 py-1 text-[8px] font-bold uppercase chamfer-cut-sm bg-slate-800 text-amber-300 border border-amber-500/30 hover:bg-slate-700 transition-all"
                        >
                          Holat
                        </button>
                      {:else}
                        <button 
                          type="button" 
                          on:click={() => handleUseSpinItem(item)}
                          disabled={isUsingItem}
                          class="px-2.5 py-1 text-[8.5px] font-headline font-bold uppercase transition-all chamfer-cut-sm bg-gradient-to-r from-amber-500 to-amber-600 hover:from-amber-400 hover:to-amber-500 text-slate-950 shadow-[0_0_8px_rgba(245,158,11,0.4)] active:scale-95 disabled:opacity-50"
                        >
                          {item.reward_type === 'card_pick' ? 'Olish' : ((item.reward_type === 'crate' || item.reward_type === 'airdrop' || item.reward_type === 'item') ? 'Ochish' : ((item.reward_type === 'energy_refill' || item.reward_type === 'booster') ? 'Tiklash' : 'Ishlatish'))}
                        </button>
                      {/if}
                    </div>
                  </div>
                {/each}
              </div>
            {/if}

            <!-- Empty State if no rewards at all -->
            {#if totalItems === 0 && !$userSpinRewards?.loading}
              <div class="py-8 px-4 text-center bg-slate-900/40 border border-slate-800/80 chamfer-cut-sm space-y-2.5 mt-2">
                <span class="text-3xl block">🎁</span>
                <span class="text-[11px] font-headline font-bold text-white block uppercase tracking-wide">
                  {$currentLang === 'ru' ? 'Инвентарь пока пуст' : 'Sovrinlar inventari hozircha bo\'sh'}
                </span>
                <p class="text-[9px] text-slate-400 max-w-[220px] mx-auto leading-relaxed">
                  {$currentLang === 'ru' ? 'Крутите колесо фортуны и открывайте карты чтобы получить UC ваучеры и призы!' : 'Omad barabanini aylantirib va sirli kartalarni ochib qimmatbaho UC vaucherlari va sovrinlar yuting!'}
                </p>
                <div class="pt-2 flex justify-center">
                  <button
                    type="button"
                    on:click={() => { close(); navigateTo('omad'); }}
                    class="px-3 py-1.5 text-[9px] font-headline font-black uppercase chamfer-cut-sm bg-gradient-to-r from-amber-500 to-amber-600 hover:from-amber-400 hover:to-amber-500 text-slate-950 shadow-[0_0_10px_rgba(245,158,11,0.4)] active:scale-95"
                  >
                    🎲 {$currentLang === 'ru' ? 'Колесо Удачи' : 'Omad Barabani'}
                  </button>
                </div>
              </div>
            {/if}
          </div>

        <!-- ============================================== -->
        <!-- VIEW 3: OVOZ SOZLAMALARI (Audio Settings)      -->
        <!-- ============================================== -->
        {:else if currentView === 'audio'}
          <!-- Header with Back Button -->
          <div class="h-10 px-3 flex items-center justify-between border-b border-cyber-cyan/40 bg-cyber-void/90 flex-shrink-0">
            <button 
              type="button"
              on:click={() => setView('menu')}
              class="flex items-center gap-1 text-[10.5px] font-headline font-bold uppercase text-cyber-cyan hover:text-white transition-colors active:scale-95"
            >
              <span class="material-symbols-outlined text-[15px]">arrow_back</span>
              <span>{$t('back') || 'Orqaga'}</span>
            </button>
            <span class="font-headline text-[10.5px] font-black uppercase tracking-wider text-white cyber-text-glow-cyan">
              {$t('audio_settings') || 'OVOZ SOZLAMALARI'}
            </span>
            <button 
              type="button" 
              on:click={close}
              class="w-6 h-6 flex items-center justify-center bg-cyber-void border border-slate-700/80 hover:border-cyber-red text-slate-300 hover:text-cyber-red transition-colors chamfer-cut-sm active:scale-95"
              title="{$t('close')}"
            >
              <span class="material-symbols-outlined text-[15px]">close</span>
            </button>
          </div>

          <!-- Audio Body -->
          <div class="flex-1 overflow-y-auto p-2 space-y-2 font-telemetry animate-slide-view">
            <!-- Toast feedback banner if active -->
            {#if feedbackMsg}
              <div class="p-1.5 bg-emerald-950/90 border border-cyber-emerald text-emerald-200 text-center font-bold chamfer-cut-sm text-[9.5px] animate-fade-in shadow-neon-emerald">
                {feedbackMsg}
              </div>
            {/if}

            <!-- Master Mute/Unmute Controller -->
            <div class="p-2 bg-slate-900/90 border chamfer-cut-sm flex items-center justify-between gap-2 shadow-sm {$isAudioMuted && $isBgmMuted ? 'border-rose-500/40' : 'border-cyber-cyan/40'}">
              <div class="flex items-center gap-2 min-w-0">
                <span class="w-2 h-2 rounded-full {$isAudioMuted && $isBgmMuted ? 'bg-rose-500' : 'bg-cyber-cyan animate-pulse shadow-[0_0_8px_#00f0ff]'}"></span>
                <div class="flex flex-col min-w-0">
                  <span class="text-[10px] font-bold text-white uppercase truncate">
                    {$t('master_audio') || 'Barcha Ovozlar'}
                  </span>
                  <span class="text-[8px] text-slate-400 truncate">
                    {$isAudioMuted && $isBgmMuted ? ($currentLang === 'ru' ? 'Все звуки выключены' : 'Barcha tovushlar o\'chiq') : ($currentLang === 'ru' ? 'Звуки активны' : 'Barcha tovushlar yoqiq')}
                  </span>
                </div>
              </div>
              <button 
                type="button"
                on:click={handleToggleMasterAudio}
                class="px-2 py-1 text-[8.5px] font-mono font-bold uppercase chamfer-cut-sm transition-all {$isAudioMuted && $isBgmMuted ? 'bg-rose-950/80 text-rose-300 border border-rose-500/60 shadow-[0_0_6px_rgba(244,63,94,0.3)]' : 'bg-cyber-cyan/20 text-cyber-cyan border border-cyber-cyan/60 shadow-[0_0_6px_rgba(0,240,255,0.3)]'}"
              >
                {$isAudioMuted && $isBgmMuted ? ($t('unmute_all') || 'YOQISH') : ($t('mute_all') || "O'CHIRISH")}
              </button>
            </div>

            <!-- 1. BGM Section (PUBG Classic Fon Musiqasi) -->
            <div class="bg-black/60 border border-cyber-yellow/30 p-2.5 rounded space-y-2">
              <div class="flex items-center justify-between gap-1.5">
                <div class="flex items-center gap-2 min-w-0">
                  <div class="w-6 h-6 rounded bg-cyber-yellow/15 border border-cyber-yellow/40 flex items-center justify-center text-cyber-yellow text-xs flex-shrink-0">
                    🎵
                  </div>
                  <div class="flex flex-col min-w-0">
                    <div class="flex items-center gap-1">
                      <span class="text-[10px] text-cyber-yellow font-bold uppercase truncate">
                        PUBG Classic BGM
                      </span>
                      {#if $isBgmPlaying && !$isBgmMuted}
                        <span class="w-1.5 h-1.5 rounded-full bg-cyber-yellow animate-ping flex-shrink-0"></span>
                      {/if}
                    </div>
                    <span class="text-[8px] text-slate-400 font-telemetry truncate">
                      {$isBgmMuted ? ($currentLang === 'ru' ? 'Отключено' : "O'chirilgan") : $isBgmPlaying ? ($t('bgm_playing') || 'Ijro etilmoqda...') : ($t('bgm_paused') || "To'xtatilgan")}
                    </span>
                  </div>
                </div>

                <div class="flex items-center gap-1 flex-shrink-0">
                  <button 
                    type="button"
                    on:click={handleToggleBgm}
                    class="px-2 py-0.5 bg-cyber-void border chamfer-cut-sm text-[8.5px] font-mono uppercase transition-all {$isBgmMuted ? 'border-slate-800 text-slate-500' : 'border-cyber-yellow text-cyber-yellow shadow-[0_0_6px_rgba(255,184,0,0.3)]'}"
                  >
                    {$isBgmMuted ? '🔇 MUTE' : '🔊 ON'}
                  </button>
                </div>
              </div>

              <!-- BGM Play / Pause Switch -->
              <div class="flex items-center justify-between pt-0.5 border-t border-slate-800/80 text-[8.5px]">
                <span class="text-slate-400">{$t('status_label') || 'Holat:'}</span>
                {#if $isBgmPlaying && !$isBgmMuted}
                  <button 
                    type="button" 
                    on:click={pauseBgm}
                    class="px-2 py-0.5 bg-cyber-void border border-cyber-yellow/40 hover:border-cyber-yellow text-cyber-yellow rounded font-mono transition-colors"
                  >
                    ⏸ {$currentLang === 'ru' ? 'ПАУЗА' : 'PAUZA'}
                  </button>
                {:else}
                  <button 
                    type="button" 
                    on:click={startBgm}
                    class="px-2 py-0.5 bg-cyber-void border border-cyber-emerald/50 hover:border-cyber-emerald text-cyber-emerald rounded font-mono transition-colors"
                  >
                    ▶ {$currentLang === 'ru' ? 'ИГРАТЬ' : 'IJRO ETISH'}
                  </button>
                {/if}
              </div>

              <!-- BGM Volume Stepper & Slider -->
              <div class="space-y-1 pt-0.5">
                <div class="flex items-center justify-between text-[9px] font-telemetry">
                  <span class="text-slate-400">{$t('bgm_volume') || 'Musiqa Balandligi'}:</span>
                  <span class="font-mono font-bold text-cyber-yellow">{Math.round($bgmVolume * 100)}%</span>
                </div>
                <div class="flex items-center gap-1.5">
                  <button 
                    type="button" 
                    class="w-6 h-6 flex items-center justify-center bg-slate-900 hover:bg-slate-800 text-slate-300 hover:text-white text-xs rounded border border-slate-700 active:scale-95 transition-colors"
                    on:click={() => setBgmVolume(Math.max(0, $bgmVolume - 0.1))}
                    title="Musiqani pasaytirish (-10%)"
                  >−</button>
                  <input 
                    type="range" 
                    min="0" 
                    max="1" 
                    step="0.05" 
                    value={$bgmVolume} 
                    on:input={(e) => setBgmVolume(parseFloat(e.target.value))}
                    class="flex-1 accent-cyber-yellow h-1.5 bg-slate-800 rounded cursor-pointer"
                  />
                  <button 
                    type="button" 
                    class="w-6 h-6 flex items-center justify-center bg-slate-900 hover:bg-slate-800 text-slate-300 hover:text-white text-xs rounded border border-slate-700 active:scale-95 transition-colors"
                    on:click={() => setBgmVolume(Math.min(1, $bgmVolume + 0.1))}
                    title="Musiqani ko'tarish (+10%)"
                  >+</button>
                </div>

                <!-- BGM Volume Preset Pills -->
                <div class="grid grid-cols-4 gap-1 pt-0.5">
                  <button 
                    type="button"
                    class="py-0.5 text-center text-[8px] font-mono rounded border transition-colors {$bgmVolume === 0 ? 'bg-cyber-yellow/20 text-cyber-yellow border-cyber-yellow/60' : 'bg-slate-900 text-slate-400 border-slate-800 hover:text-white'}"
                    on:click={() => setBgmVolume(0)}
                  >0%</button>
                  <button 
                    type="button"
                    class="py-0.5 text-center text-[8px] font-mono rounded border transition-colors {Math.round($bgmVolume * 100) === 25 ? 'bg-cyber-yellow/20 text-cyber-yellow border-cyber-yellow/60' : 'bg-slate-900 text-slate-400 border-slate-800 hover:text-white'}"
                    on:click={() => setBgmVolume(0.25)}
                  >25%</button>
                  <button 
                    type="button"
                    class="py-0.5 text-center text-[8px] font-mono rounded border transition-colors {Math.round($bgmVolume * 100) === 50 ? 'bg-cyber-yellow/20 text-cyber-yellow border-cyber-yellow/60' : 'bg-slate-900 text-slate-400 border-slate-800 hover:text-white'}"
                    on:click={() => setBgmVolume(0.50)}
                  >50%</button>
                  <button 
                    type="button"
                    class="py-0.5 text-center text-[8px] font-mono rounded border transition-colors {Math.round($bgmVolume * 100) === 100 ? 'bg-cyber-yellow/20 text-cyber-yellow border-cyber-yellow/60' : 'bg-slate-900 text-slate-400 border-slate-800 hover:text-white'}"
                    on:click={() => setBgmVolume(1.0)}
                  >100%</button>
                </div>
              </div>
            </div>

            <!-- 2. SFX Section (Sound Effects) -->
            <div class="bg-black/60 border border-cyber-cyan/30 p-2.5 rounded space-y-2">
              <div class="flex items-center justify-between gap-1.5">
                <div class="flex items-center gap-2 min-w-0">
                  <div class="w-6 h-6 rounded bg-cyber-cyan/15 border border-cyber-cyan/40 flex items-center justify-center text-cyber-cyan text-xs flex-shrink-0">
                    ⚡
                  </div>
                  <div class="flex flex-col min-w-0">
                    <span class="text-[10px] text-cyber-cyan font-bold uppercase truncate">
                      {$t('sfx_title') || 'SFX Tovushlar'}
                    </span>
                    <span class="text-[8px] text-slate-400 font-telemetry truncate">
                      Radar, revolver, tanga & jang
                    </span>
                  </div>
                </div>

                <div class="flex items-center gap-1 flex-shrink-0">
                  <button 
                    type="button"
                    on:click={handleToggleSfx}
                    class="px-2 py-0.5 bg-cyber-void border chamfer-cut-sm text-[8.5px] font-mono uppercase transition-all {$isAudioMuted ? 'border-slate-800 text-slate-500' : 'border-cyber-cyan text-cyber-cyan shadow-[0_0_6px_rgba(0,240,255,0.3)]'}"
                  >
                    {$isAudioMuted ? '🔇 MUTE' : '🔊 ON'}
                  </button>
                </div>
              </div>

              <!-- SFX Volume Stepper & Slider -->
              <div class="space-y-1 pt-0.5">
                <div class="flex items-center justify-between text-[9px] font-telemetry">
                  <span class="text-slate-400">{$t('sound_volume') || 'SFX Balandligi'}:</span>
                  <span class="font-mono font-bold text-cyber-cyan">{Math.round($audioVolume * 100)}%</span>
                </div>
                <div class="flex items-center gap-1.5">
                  <button 
                    type="button" 
                    class="w-6 h-6 flex items-center justify-center bg-slate-900 hover:bg-slate-800 text-slate-300 hover:text-white text-xs rounded border border-slate-700 active:scale-95 transition-colors"
                    on:click={() => setAudioVolume(Math.max(0, $audioVolume - 0.1))}
                    title="SFX pasaytirish (-10%)"
                  >−</button>
                  <input 
                    type="range" 
                    min="0" 
                    max="1" 
                    step="0.05" 
                    value={$audioVolume} 
                    on:input={(e) => setAudioVolume(parseFloat(e.target.value))}
                    class="flex-1 accent-cyber-cyan h-1.5 bg-slate-800 rounded cursor-pointer"
                  />
                  <button 
                    type="button" 
                    class="w-6 h-6 flex items-center justify-center bg-slate-900 hover:bg-slate-800 text-slate-300 hover:text-white text-xs rounded border border-slate-700 active:scale-95 transition-colors"
                    on:click={() => setAudioVolume(Math.min(1, $audioVolume + 0.1))}
                    title="SFX ko'tarish (+10%)"
                  >+</button>
                </div>

                <!-- SFX Presets & Test Sound -->
                <div class="flex items-center gap-1 pt-0.5">
                  <div class="grid grid-cols-3 gap-1 flex-1">
                    <button 
                      type="button"
                      class="py-0.5 text-center text-[8px] font-mono rounded border transition-colors {$audioVolume === 0 ? 'bg-cyber-cyan/20 text-cyber-cyan border-cyber-cyan/60' : 'bg-slate-900 text-slate-400 border-slate-800 hover:text-white'}"
                      on:click={() => setAudioVolume(0)}
                    >0%</button>
                    <button 
                      type="button"
                      class="py-0.5 text-center text-[8px] font-mono rounded border transition-colors {Math.round($audioVolume * 100) === 50 ? 'bg-cyber-cyan/20 text-cyber-cyan border-cyber-cyan/60' : 'bg-slate-900 text-slate-400 border-slate-800 hover:text-white'}"
                      on:click={() => setAudioVolume(0.50)}
                    >50%</button>
                    <button 
                      type="button"
                      class="py-0.5 text-center text-[8px] font-mono rounded border transition-colors {Math.round($audioVolume * 100) === 100 ? 'bg-cyber-cyan/20 text-cyber-cyan border-cyber-cyan/60' : 'bg-slate-900 text-slate-400 border-slate-800 hover:text-white'}"
                      on:click={() => setAudioVolume(1.0)}
                    >100%</button>
                  </div>

                  <!-- Test SFX Sound button -->
                  <button 
                    type="button"
                    on:click={testSfxSound}
                    class="px-2 py-0.5 bg-cyber-void border border-cyber-cyan/40 hover:border-cyber-cyan text-cyber-cyan hover:text-white text-[8px] font-mono uppercase rounded transition-colors flex items-center gap-1 active:scale-95"
                    title="Ovozni eshitib ko'rish"
                  >
                    <span>⚡</span>
                    <span>{$t('sound_test') || 'TEST'}</span>
                  </button>
                </div>
              </div>
            </div>

            <!-- 3. Haptic Feedback Section (Tebranish va Taktik Sezgi) -->
            <div class="bg-black/60 border border-cyber-emerald/30 p-2.5 rounded space-y-2">
              <div class="flex items-center justify-between gap-1.5">
                <div class="flex items-center gap-2 min-w-0">
                  <div class="w-6 h-6 rounded bg-cyber-emerald/15 border border-cyber-emerald/40 flex items-center justify-center text-cyber-emerald text-xs flex-shrink-0">
                    📳
                  </div>
                  <div class="flex flex-col min-w-0">
                    <div class="flex items-center gap-1.5">
                      <span class="text-[10px] text-cyber-emerald font-bold uppercase truncate">
                        {$t('haptic_feedback') || 'Tebranish (Vibratsiya)'}
                      </span>
                      <span class="text-[7.5px] font-mono px-1 py-0.2 rounded font-bold {$isHapticEnabled ? 'bg-cyber-emerald/20 text-cyber-emerald border border-cyber-emerald/50' : 'bg-slate-800 text-slate-400 border border-slate-700'}">
                        {$isHapticEnabled ? 'ON' : 'OFF'}
                      </span>
                    </div>
                    <span class="text-[8px] text-slate-400 font-telemetry truncate">
                      {$t('haptic_desc') || ($currentLang === 'ru' ? 'Тактильный отклик кнопок, радара и наград' : 'Tugmalar, radar va sovrinlar tebranishi')}
                    </span>
                  </div>
                </div>

                <!-- ON/OFF Switch -->
                <button 
                  type="button"
                  on:click={handleToggleHaptics}
                  class="relative w-9 h-5 rounded-full transition-all p-0.5 border flex-shrink-0 {$isHapticEnabled ? 'bg-cyber-emerald/30 border-cyber-emerald shadow-[0_0_8px_rgba(0,255,157,0.4)]' : 'bg-slate-800 border-slate-700'}"
                  title={$isHapticEnabled ? "Tebranishni o'chirish" : "Tebranishni yoqish"}
                >
                  <span class="block w-3.5 h-3.5 rounded-full transition-transform {$isHapticEnabled ? 'bg-cyber-emerald translate-x-4 shadow-[0_0_6px_rgba(0,255,157,0.8)]' : 'bg-slate-400 translate-x-0'}"></span>
                </button>
              </div>

              <!-- Haptic Test & Strength Presets (visible if enabled) -->
              {#if $isHapticEnabled}
                <div class="pt-1.5 border-t border-slate-800/80 space-y-1 animate-fade-in">
                  <div class="flex items-center justify-between text-[8px] text-slate-400">
                    <span>{$currentLang === 'ru' ? 'Проверка тактильного отклика:' : 'Tebranish kuchini sinash:'}</span>
                    <span class="font-mono text-cyber-emerald text-[7.5px]">iOS & Android</span>
                  </div>
                  <div class="grid grid-cols-3 gap-1">
                    <button 
                      type="button"
                      on:click={() => testHapticStyle('light')}
                      class="py-1 text-center font-mono text-[8px] uppercase bg-slate-900 hover:bg-slate-800 text-slate-300 hover:text-white border border-slate-800 hover:border-cyber-emerald/40 rounded transition-all active:scale-95"
                    >
                      {$currentLang === 'ru' ? 'Легкая' : 'Yengil'}
                    </button>
                    <button 
                      type="button"
                      on:click={() => testHapticStyle('medium')}
                      class="py-1 text-center font-mono text-[8px] uppercase bg-slate-900 hover:bg-slate-800 text-cyber-cyan border border-cyber-cyan/30 rounded transition-all active:scale-95"
                    >
                      {$currentLang === 'ru' ? 'Средняя' : "O'rta"}
                    </button>
                    <button 
                      type="button"
                      on:click={() => testHapticStyle('heavy')}
                      class="py-1 text-center font-mono text-[8px] uppercase bg-cyber-emerald/15 hover:bg-cyber-emerald/25 text-cyber-emerald border border-cyber-emerald/40 rounded transition-all active:scale-95 shadow-[0_0_6px_rgba(0,255,157,0.2)]"
                    >
                      {$currentLang === 'ru' ? 'Сильная 📳' : 'Kuchli 📳'}
                    </button>
                  </div>
                </div>
              {/if}
            </div>
          </div>

        <!-- ============================================== -->
        <!-- VIEW 4: SETTINGS DRILL-DOWN                    -->
        <!-- ============================================== -->
        {:else if currentView === 'settings'}
          <!-- Header with Back Button -->
          <div class="h-10 px-3 flex items-center justify-between border-b border-cyber-cyan/40 bg-cyber-void/90 flex-shrink-0">
            <button 
              type="button"
              on:click={() => setView('menu')}
              class="flex items-center gap-1 text-[10.5px] font-headline font-bold uppercase text-cyber-cyan hover:text-white transition-colors active:scale-95"
            >
              <span class="material-symbols-outlined text-[15px]">arrow_back</span>
              <span>{$t('back') || 'Orqaga'}</span>
            </button>
            <span class="font-headline text-[10.5px] font-black uppercase tracking-wider text-white cyber-text-glow-cyan">
              {$t('settings').toUpperCase()}
            </span>
            <button 
              type="button" 
              on:click={close}
              class="w-6 h-6 flex items-center justify-center bg-cyber-void border border-slate-700/80 hover:border-cyber-red text-slate-300 hover:text-cyber-red transition-colors chamfer-cut-sm active:scale-95"
              title="{$t('close')}"
            >
              <span class="material-symbols-outlined text-[15px]">close</span>
            </button>
          </div>

          <!-- Settings Body -->
          <div class="flex-1 overflow-y-auto p-2 space-y-2 font-telemetry animate-slide-view">
            <!-- Toast feedback banner if active -->
            {#if feedbackMsg}
              <div class="p-1.5 bg-emerald-950/90 border border-cyber-emerald text-emerald-200 text-center font-bold chamfer-cut-sm text-[9.5px] animate-fade-in shadow-neon-emerald">
                {feedbackMsg}
              </div>
            {/if}

            <!-- Language Selector -->
            <div class="space-y-1">
              <span class="text-[9.5px] text-slate-400 font-bold uppercase block">
                🌐 {$t('language')}
              </span>
              <div class="grid grid-cols-3 gap-1">
                <button 
                  type="button"
                  on:click={() => handleSetLang('uz')}
                  class="py-1 text-center font-bold text-[9.5px] uppercase transition-all chamfer-cut-sm border {$currentLang === 'uz' ? 'cyber-btn-cyan text-slate-950 font-black shadow-neon-cyan border-transparent' : 'cyber-card border-slate-800 text-slate-300 hover:text-white'}"
                >
                  O'ZBEK
                </button>
                <button 
                  type="button"
                  on:click={() => handleSetLang('ru')}
                  class="py-1 text-center font-bold text-[9.5px] uppercase transition-all chamfer-cut-sm border {$currentLang === 'ru' ? 'cyber-btn-cyan text-slate-950 font-black shadow-neon-cyan border-transparent' : 'cyber-card border-slate-800 text-slate-300 hover:text-white'}"
                >
                  РУССКИЙ
                </button>
                <button 
                  type="button"
                  on:click={() => handleSetLang('en')}
                  class="py-1 text-center font-bold text-[9.5px] uppercase transition-all chamfer-cut-sm border {$currentLang === 'en' ? 'cyber-btn-cyan text-slate-950 font-black shadow-neon-cyan border-transparent' : 'cyber-card border-slate-800 text-slate-300 hover:text-white'}"
                >
                  ENGLISH
                </button>
              </div>
            </div>

            <!-- Shortcut to Audio & Haptic Settings -->
            <div class="pt-1.5 border-t border-slate-800">
              <button 
                type="button"
                on:click={() => setView('audio')}
                class="w-full p-2 bg-slate-900/80 border border-slate-800 hover:border-cyber-cyan/50 chamfer-cut-sm flex items-center justify-between gap-2 group transition-all"
              >
                <div class="flex items-center gap-2 min-w-0">
                  <span class="text-sm select-none">🔊</span>
                  <div class="flex flex-col min-w-0 text-left">
                    <div class="flex items-center gap-1.5">
                      <span class="text-[10px] font-bold text-white group-hover:text-cyber-cyan uppercase truncate transition-colors">
                        {$t('audio_settings') || 'Ovoz Sozlamalari'}
                      </span>
                      <span class="text-[7.5px] font-mono px-1 rounded bg-slate-800 text-slate-400 border border-slate-700">
                        📳 {$isHapticEnabled ? 'ON' : 'OFF'}
                      </span>
                    </div>
                    <span class="text-[8.5px] text-slate-400 truncate">
                      {$t('audio_settings_desc') || ($currentLang === 'ru' ? 'Музыка, звуки и вибрация' : 'Musiqa, SFX va tebranish')}
                    </span>
                  </div>
                </div>
                <span class="material-symbols-outlined text-[15px] text-slate-500 group-hover:text-cyber-cyan group-hover:translate-x-0.5 transition-all">
                  chevron_right
                </span>
              </button>
            </div>

            <!-- Notification Toggle -->
            <div class="pt-1.5 border-t border-slate-800">
              <div class="p-2 bg-slate-900/80 border border-slate-800 chamfer-cut-sm flex items-center justify-between gap-2">
                <div class="flex items-center gap-2 min-w-0">
                  <span class="text-sm">🔔</span>
                  <div class="flex flex-col min-w-0">
                    <span class="text-[10px] font-bold text-white uppercase truncate">
                      {$currentLang === 'ru' ? 'Уведомления' : $currentLang === 'en' ? 'Notifications' : 'Bildirishnomalar'}
                    </span>
                    <span class="text-[8.5px] text-slate-400 truncate">
                      {$currentLang === 'ru' ? 'Системные уведомления' : $currentLang === 'en' ? 'System & Mission alerts' : 'Tizim va missiya xabarlari'}
                    </span>
                  </div>
                </div>
                <button 
                  type="button"
                  on:click={handleToggleNotif}
                  class="relative w-9 h-5 rounded-full transition-colors p-0.5 border flex-shrink-0 {$notificationsEnabled ? 'bg-cyber-emerald/30 border-cyber-emerald shadow-[0_0_8px_rgba(0,255,157,0.4)]' : 'bg-slate-800 border-slate-700'}"
                  title={$notificationsEnabled ? 'Yoqilgan' : 'O\'chirilgan'}
                >
                  <span class="block w-3.5 h-3.5 rounded-full transition-transform {$notificationsEnabled ? 'bg-cyber-emerald translate-x-4 shadow-[0_0_6px_rgba(0,255,157,0.8)]' : 'bg-slate-400 translate-x-0'}"></span>
                </button>
              </div>
            </div>



            <!-- System & Anti-Cheat Specifications -->
            <div class="pt-1.5 border-t border-slate-800 space-y-1 text-[9px] text-slate-400 font-mono">
              <div class="flex justify-between">
                <span>{$t('client_build')}:</span>
                <span class="text-white">v4.2.0-PROD</span>
              </div>
              <div class="flex justify-between">
                <span>{$t('anticheat_status')}:</span>
                <span class="text-cyber-emerald">AI Vision v2.4 (Active)</span>
              </div>
              <div class="flex justify-between">
                <span>{$t('engine')}:</span>
                <span class="text-cyber-cyan">Three.js 3D WebGL</span>
              </div>
            </div>
          </div>
        {/if}

        <!-- Compact Drawer Footer -->
        <div class="p-1.5 border-t border-slate-800/80 bg-cyber-void/90 text-center flex-shrink-0">
          <span class="font-mono text-[8px] text-slate-500 tracking-wider">
            FX ARENA V2 • ESPORTS 2026
          </span>
        </div>
      </aside>
    </div>
  </div>
{/if}

<style>
  @keyframes fadeIn {
    from { opacity: 0; }
    to { opacity: 1; }
  }
  @keyframes scaleIn {
    from {
      opacity: 0;
      transform: scale(0.92) translateY(-10px);
    }
    to {
      opacity: 1;
      transform: scale(1) translateY(0);
    }
  }
  @keyframes slideRight {
    from {
      opacity: 0;
      transform: translateX(10px);
    }
    to {
      opacity: 1;
      transform: translateX(0);
    }
  }
  .animate-fade-in {
    animation: fadeIn 0.18s ease-out forwards;
  }
  .animate-scale-in {
    transform-origin: top right;
    animation: scaleIn 0.22s cubic-bezier(0.16, 1, 0.3, 1) forwards;
  }
  .animate-slide-view {
    animation: slideRight 0.18s cubic-bezier(0.16, 1, 0.3, 1) forwards;
  }
</style>
