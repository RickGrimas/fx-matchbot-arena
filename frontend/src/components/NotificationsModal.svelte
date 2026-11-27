<script>
  import { isNotificationsOpen } from '../stores/navStore';
  import { currentLang, t } from '../stores/i18nStore';
  import { 
    notifications, 
    unreadCount, 
    markAsRead, 
    markAllAsRead, 
    clearNotifications,
    localizeNotification 
  } from '../stores/notificationStore';
  import { playSfx, triggerHaptic } from '../stores/audioStore';

  let notifFilter = 'all'; // 'all' | 'rewards' | 'system'

  function close() {
    playSfx('modal_close');
    isNotificationsOpen.set(false);
  }

  function handleMarkAllRead() {
    playSfx('success');
    markAllAsRead();
    triggerHaptic('success');
  }

  function handleClearAll() {
    playSfx('tap');
    clearNotifications();
    triggerHaptic('medium');
  }

  function handleNotificationClick(notif) {
    playSfx('tap');
    if (!notif.read) {
      markAsRead(notif.id);
      triggerHaptic('light');
    }
  }

  function setNotifFilter(filter) {
    if (notifFilter !== filter) {
      playSfx('tab_switch');
    }
    notifFilter = filter;
  }

  $: filteredNotifications = $notifications.filter(n => {
    if (notifFilter === 'rewards') {
      return n.type === 'victory' || n.type === 'reward' || 
             (n.title && (n.title.includes('🎁') || n.title.includes('🃏') || n.title.includes('🎯') || n.title.includes('🪙') || n.title.includes('Sovrin')));
    }
    if (notifFilter === 'system') {
      return n.type === 'system' && !n.title?.includes('🎁');
    }
    return true;
  });
</script>

{#if $isNotificationsOpen}
  <!-- Modal Overlay -->
  <div 
    class="fixed inset-0 z-50 flex items-center justify-center p-3 sm:p-4 bg-cyber-void/85 backdrop-blur-md animate-fade-in select-none"
    on:click|self={close}
    on:keydown={(e) => (e.key === 'Escape' || e.key === 'Enter') && close()}
    role="button"
    tabindex="0"
    aria-label="Yopish"
  >
    <div class="relative w-full max-w-sm cyber-card-glow shadow-neon-card p-4 sm:p-5 overflow-hidden border border-cyber-cyan/40 max-h-[92vh] flex flex-col chamfer-cut bg-cyber-surface/95">
      <!-- Top Tactical Header -->
      <div class="flex items-center justify-between pb-3 mb-3 border-b border-cyber-cyan/30 flex-shrink-0">
        <div class="flex items-center gap-2">
          <span class="text-xl">🔔</span>
          <span class="font-headline text-xs sm:text-sm uppercase tracking-wider text-white font-black cyber-text-glow-cyan">
            {$t('notifications_tab').toUpperCase()} // SYSTEM
          </span>
        </div>
        <button 
          class="w-8 h-8 flex items-center justify-center bg-cyber-void border border-slate-700 hover:border-cyber-red text-slate-300 hover:text-cyber-red transition-colors chamfer-cut-sm active:scale-95"
          on:click={close}
          type="button"
          title="{$t('close')}"
        >
          <span class="material-symbols-outlined text-[18px]">close</span>
        </button>
      </div>

      <!-- Filter Tabs: Barchasi | Sovrinlar | Tizim -->
      <div class="flex items-center justify-between gap-1 mb-3 flex-shrink-0 font-telemetry">
        <div class="flex items-center gap-1 bg-cyber-void/90 p-0.5 border border-slate-800 chamfer-cut-sm text-[10px]">
          <button 
            type="button"
            on:click={() => setNotifFilter('all')}
            class="px-2 py-1 uppercase font-bold chamfer-cut-sm transition-colors {notifFilter === 'all' ? 'cyber-btn-cyan text-slate-950 font-black' : 'text-slate-400 hover:text-white'}"
          >
            {$t('tab_all')}
          </button>
          <button 
            type="button"
            on:click={() => setNotifFilter('rewards')}
            class="px-2 py-1 uppercase font-bold chamfer-cut-sm transition-colors {notifFilter === 'rewards' ? 'cyber-btn-cyan text-slate-950 font-black' : 'text-slate-400 hover:text-white'}"
          >
            {$currentLang === 'ru' ? 'Призы' : $currentLang === 'en' ? 'Rewards' : 'Sovrinlar'}
          </button>
          <button 
            type="button"
            on:click={() => setNotifFilter('system')}
            class="px-2 py-1 uppercase font-bold chamfer-cut-sm transition-colors {notifFilter === 'system' ? 'cyber-btn-cyan text-slate-950 font-black' : 'text-slate-400 hover:text-white'}"
          >
            {$t('filter_system')}
          </button>
        </div>

        {#if $unreadCount > 0}
          <button 
            type="button"
            on:click={handleMarkAllRead}
            class="text-[9.5px] font-bold text-cyber-cyan hover:underline uppercase whitespace-nowrap"
          >
            {$t('mark_all_read')}
          </button>
        {/if}
      </div>

      <!-- Notifications List -->
      <div class="flex-1 overflow-y-auto space-y-2 pr-0.5 text-xs font-telemetry">
        {#if filteredNotifications.length === 0}
          <div class="py-12 text-center text-slate-500 font-telemetry text-xs space-y-2">
            <span class="material-symbols-outlined text-[36px] text-slate-600 block">notifications_off</span>
            <p>{$t('no_notifications')}</p>
          </div>
        {:else}
          {#each filteredNotifications as notif (notif.id)}
            {@const loc = localizeNotification(notif, $currentLang)}
            <div 
              class="cyber-card p-3 border transition-all chamfer-cut-sm cursor-pointer {notif.read ? 'border-slate-800/80 bg-cyber-void/60 text-slate-300' : 'border-cyber-cyan/50 bg-cyber-void text-white shadow-[0_0_10px_rgba(0,240,255,0.08)]'}"
              on:click={() => handleNotificationClick(notif)}
              on:keydown={(e) => e.key === 'Enter' && handleNotificationClick(notif)}
              role="button"
              tabindex="0"
            >
              <div class="flex items-start justify-between gap-2">
                <div class="flex items-center gap-2">
                  <div class="w-7 h-7 flex items-center justify-center chamfer-cut-sm flex-shrink-0 {notif.type === 'victory' || notif.title?.includes('🎁') || notif.title?.includes('🃏') || notif.title?.includes('🎯') ? 'bg-amber-500/15 border border-amber-400/50 text-amber-300' : notif.type === 'system' ? 'bg-cyan-950/80 border border-cyber-cyan/50 text-cyber-cyan' : 'bg-slate-900 border border-slate-700 text-amber-300'}">
                    {#if notif.title?.includes('🎁')}
                      <span class="material-symbols-outlined text-[15px]">casino</span>
                    {:else if notif.title?.includes('🃏')}
                      <span class="material-symbols-outlined text-[15px]">style</span>
                    {:else if notif.title?.includes('🎯')}
                      <span class="material-symbols-outlined text-[15px]">task_alt</span>
                    {:else if notif.type === 'system'}
                      <span class="material-symbols-outlined text-[15px]">campaign</span>
                    {:else}
                      <span class="material-symbols-outlined text-[15px]">card_giftcard</span>
                    {/if}
                  </div>
                  <div class="min-w-0">
                    <span class="font-headline text-[11px] font-bold block truncate {notif.read ? 'text-slate-300' : 'text-white'}">
                      {loc.title}
                    </span>
                    <span class="text-[9px] text-slate-500 font-mono block">
                      {loc.timestamp}
                    </span>
                  </div>
                </div>

                {#if loc.ballDelta}
                  <span class="font-mono text-[9px] font-black px-1.5 py-0.2 border chamfer-cut-sm whitespace-nowrap {loc.ballDelta.startsWith('+') ? 'bg-emerald-950/80 border-cyber-emerald/60 text-cyber-emerald' : 'bg-red-950/80 border-cyber-red/60 text-cyber-red'}">
                    {loc.ballDelta}
                  </span>
                {/if}
              </div>

              <p class="text-[10.5px] mt-1.5 leading-relaxed {notif.read ? 'text-slate-400' : 'text-slate-200'}">
                {loc.message}
              </p>
            </div>
          {/each}
        {/if}
      </div>

      <!-- Bottom Clear Button -->
      {#if filteredNotifications.length > 0}
        <div class="pt-3 mt-2 border-t border-slate-800 flex items-center justify-between flex-shrink-0 text-[10px]">
          <button 
            type="button"
            on:click={handleClearAll}
            class="text-slate-500 hover:text-cyber-red transition-colors font-mono uppercase"
          >
            {$t('clear_all_notifications') || 'Barcha bildirishnomalarni o\'chirish'}
          </button>
          <span class="text-slate-500 font-mono">
            {filteredNotifications.length} {$currentLang === 'ru' ? 'уведомлений' : 'ta'}
          </span>
        </div>
      {/if}
    </div>
  </div>
{/if}
