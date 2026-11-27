<script>
  import { t, currentLang } from '../stores/i18nStore';
  import { activeTab, isSidebarOpen, isNotificationsOpen, isEditProfileOpen } from '../stores/navStore';
  import { currentUser } from '../stores/userStore';
  import { coinsBalance } from '../stores/coinStore';
  import { unreadCount } from '../stores/notificationStore';
  import { playSfx, triggerHaptic } from '../stores/audioStore';

  $: title = $activeTab === 'hq' ? ($t('hq') || 'ASOSIY').toUpperCase()
           : $activeTab === 'tasks' ? ($t('tab_missions') || 'MISSIYALAR').toUpperCase()
           : $activeTab === 'spin' ? $t('lucky_spin_title')
           : $activeTab === 'ranks' ? ($t('ranks') || 'REYTING').toUpperCase()
           : ($t('intel') || 'PROFIL').toUpperCase();

  function openNotifications() {
    playSfx('modal_open');
    isNotificationsOpen.set(true);
    triggerHaptic('light');
  }

  function openSidebar() {
    playSfx('modal_open');
    isSidebarOpen.set(true);
    triggerHaptic('medium');
  }

  function openEditProfile() {
    playSfx('modal_open');
    isEditProfileOpen.set(true);
    triggerHaptic('light');
  }
</script>

<header class="fixed top-0 inset-x-0 z-40 bg-[#05080e]/92 backdrop-blur-xl pt-safe shadow-[0_2px_16px_rgba(0,240,255,0.18)] border-b border-cyber-cyan/50">
  <div class="h-16 px-grid-margin flex items-center justify-between gap-gutter-sm max-w-md mx-auto">
    <!-- Left: Logo & Status -->
    <div class="flex items-center gap-gutter-sm min-w-0">
      {#if $activeTab !== 'intel' && $activeTab !== 'profile'}
        <div class="w-8 h-8 cyber-card border-2 border-cyber-cyan flex items-center justify-center chamfer-cut-sm shadow-[0_0_10px_rgba(0,240,255,0.3)] flex-shrink-0">
          <span class="text-cyber-cyan font-black text-sm cyber-text-glow-cyan">{$currentLang === 'ru' ? 'ФХ' : 'FX'}</span>
        </div>
      {/if}
      
      <div class="flex flex-col min-w-0">
        <div class="flex items-center gap-gutter-xs">
          <span class="font-headline tracking-wide uppercase truncate font-black text-white text-base sm:text-lg tracking-wider drop-shadow-sm">
            {title}
          </span>
        </div>
        {#if $activeTab !== 'intel' && $activeTab !== 'profile'}
          <div class="flex items-center pt-0.5">
            <span class="w-1.5 h-1.5 bg-cyber-emerald rounded-full inline-block animate-pulse shadow-[0_0_8px_rgba(0,255,157,0.9)]"></span>
          </div>
        {/if}
      </div>
    </div>

    <!-- Right: Coins & Actions (Tahrirlash + 🔔 Notification + ☰ Sidebar) -->
    <div class="flex items-center gap-2 flex-shrink-0">
      {#if $currentUser && $activeTab !== 'intel' && $activeTab !== 'profile'}
        <div class="hidden xs:flex flex-col items-end">
          <span class="font-badge-stencil text-[8px] text-amber-400 uppercase tracking-wider">FX COINS</span>
          <span class="font-telemetry text-telemetry-data text-cyber-gold font-bold cyber-card border border-amber-500/35 chamfer-cut-sm px-2 py-0.5 cyber-text-glow-gold shadow-sm flex items-center gap-1">
            <span>🪙</span>
            <span>{($coinsBalance ?? $currentUser?.coins ?? 0).toLocaleString()}</span>
          </span>
        </div>
      {/if}

      <!-- Edit Profile Icon Button on Profile Tab -->
      {#if $activeTab === 'intel' || $activeTab === 'profile'}
        <button 
          aria-label={$t('edit_profile')}
          class="w-9 h-9 sm:w-10 sm:h-10 flex items-center justify-center cyber-card border border-cyber-cyan/50 hover:border-cyber-cyan text-cyber-cyan hover:shadow-neon-cyan/40 chamfer-cut-sm transition-all active:scale-95 shadow-sm"
          on:click={openEditProfile}
          type="button"
          title="{$t('edit_profile')}"
        >
          <span class="material-symbols-outlined text-[20px] text-cyber-cyan">edit_square</span>
        </button>
      {/if}

      <!-- Notification Bell Button (qo'ng'iroq emojisida) -->
      <button 
        type="button"
        aria-label={$t('notifications_tab') || 'Bildirishnomalar'}
        title={$t('notifications_tab') || 'Bildirishnomalar'}
        class="relative w-9 h-9 sm:w-10 sm:h-10 flex items-center justify-center cyber-card border border-slate-700/80 hover:border-cyber-cyan/60 text-slate-300 hover:text-white hover:shadow-neon-cyan chamfer-cut-sm transition-all active:scale-95 shadow-sm"
        on:click={openNotifications}
      >
        <span class="text-base sm:text-lg select-none">🔔</span>
        {#if $unreadCount > 0}
          <span class="absolute -top-1 -right-1 min-w-[16px] h-4 px-1 bg-cyber-red text-white text-[9px] font-black rounded-full flex items-center justify-center animate-pulse shadow-[0_0_8px_#ff0055]">
            {$unreadCount > 9 ? '9+' : $unreadCount}
          </span>
        {/if}
      </button>

      <!-- Sidebar Menu Button (Image 2 style) -->
      <button 
        type="button"
        aria-label="Menyu"
        title="Menyu"
        class="w-9 h-9 sm:w-10 sm:h-10 flex flex-col items-center justify-center gap-1 cyber-card border border-slate-700/80 hover:border-cyber-cyan/80 text-slate-300 hover:text-white hover:shadow-neon-cyan chamfer-cut-sm transition-all active:scale-95 shadow-sm"
        on:click={openSidebar}
      >
        <span class="w-4 h-[2px] bg-slate-300 rounded-full block transition-colors"></span>
        <span class="w-4 h-[2px] bg-slate-300 rounded-full block transition-colors"></span>
        <span class="w-4 h-[2px] bg-slate-300 rounded-full block transition-colors"></span>
      </button>
    </div>
  </div>
</header>
