<script>
  import {
    activeAdminTab,
    adminProfile,
    hasPermission,
    isSubAdmin,
    isStealthMaster,
    isDesktopView
  } from '../stores/adminAuthStore';

  export let positionMode = 'auto'; // 'auto', 'absolute', 'fixed'
  export let customClass = '';

  const mobileTabs = [
    { id: 'hq', emoji: '🏠', label: 'HQ Asosiy', perm: null },
    { id: 'tournaments', emoji: '🏆', label: 'Musobaqa', perm: 'can_manage_seasons' },
    { id: 'tasks', emoji: '📋', label: 'Missiyalar', perm: 'can_manage_tasks' },
    { id: 'cards', emoji: '🎴', label: 'Kartalar', perm: 'can_manage_cards' },
    { id: 'spin_decoy', emoji: '🎁', label: 'Omad', perm: 'can_manage_spin_decoy' },
    { id: 'bot', emoji: '🤖', label: 'AI & Bot', perm: 'can_manage_bot' }
  ];

  function isTabPermitted(tab) {
    if (tab.id === 'tournaments') {
      return !tab.perm || hasPermission(tab.perm) || hasPermission('can_manage_tournaments') || hasPermission('*');
    }
    if (tab.id === 'bot') {
      return hasPermission('can_manage_bot') || hasPermission('can_broadcast') || hasPermission('can_manage_ai') || hasPermission('can_manage_referrals');
    }
    if (tab.id === 'tasks') {
      return !tab.perm || hasPermission(tab.perm) || hasPermission('*');
    }
    if (tab.id === 'cards') {
      return !tab.perm || hasPermission(tab.perm) || hasPermission('*');
    }
    if (!tab.perm) return true;
    if (!$adminProfile) return false;
    return hasPermission(tab.perm);
  }

  // Filter tabs strictly by permission
  // Include stealth master secret room if permitted
  $: visibleTabs = [
    ...mobileTabs.filter(tab => isTabPermitted(tab)),
    ...($isStealthMaster ? [{ id: 'secret_room', emoji: '👁️', label: 'Maxfiy Xona', perm: null }] : [])
  ];

  // Determine positioning class:
  // Inside the desktop smartphone frame simulator, it is pinned inside the frame via 'absolute'.
  // On native mobile devices, it is fixed to the bottom of the viewport with safe area padding.
  $: resolvedPositionClass = (() => {
    if (positionMode === 'absolute') {
      return 'absolute bottom-0 left-0 right-0 z-30';
    }
    if (positionMode === 'fixed') {
      return 'fixed bottom-0 left-0 right-0 z-40 pb-safe';
    }
    // 'auto' mode
    if ($isSubAdmin && $isDesktopView) {
      return 'absolute bottom-0 left-0 right-0 z-30';
    }
    return 'fixed bottom-0 left-0 right-0 z-40 pb-safe';
  })();

  function setTab(tab) {
    const tabObj = typeof tab === 'string'
      ? [...mobileTabs, { id: 'secret_room', perm: null }].find(t => t.id === tab)
      : tab;
    if (tabObj && !isTabPermitted(tabObj)) {
      return;
    }
    activeAdminTab.set(tabObj ? tabObj.id : tab);
    if (typeof window !== 'undefined' && window.Telegram?.WebApp?.HapticFeedback) {
      window.Telegram.WebApp.HapticFeedback.impactOccurred('light');
    }
  }
</script>

{#if $isSubAdmin || !$isDesktopView}
  <nav
    class="{resolvedPositionClass} h-[50px] bg-cyber-void/95 backdrop-blur-xl border-t border-rose-500/30 flex items-center justify-around px-2 select-none shadow-[0_-4px_20px_rgba(244,63,94,0.15)] {customClass}"
    aria-label="Sub-Admin Mobile Navigation"
  >
    {#each visibleTabs as tab}
      {@const isActive = $activeAdminTab === tab.id}
      <button
        type="button"
        on:click={() => setTab(tab)}
        class="flex items-center justify-center flex-1 h-full py-1 transition-all duration-200 relative group active:scale-95"
        aria-current={isActive ? 'page' : undefined}
        aria-label={tab.label}
        title={tab.label}
      >
        {#if isActive}
          <!-- Active Crimson Neon Glow Indicator -->
          <div class="absolute -top-[1px] w-9 h-[3px] bg-rose-500 rounded-full shadow-[0_0_12px_#f43f5e] animate-pulse"></div>
          <div class="absolute inset-x-2 inset-y-1.5 bg-rose-500/15 border border-rose-500/30 rounded-xl pointer-events-none"></div>
        {/if}

        <div class="relative flex items-center justify-center transition-transform duration-200 {isActive ? 'scale-110 drop-shadow-[0_0_8px_rgba(244,63,94,0.8)]' : 'opacity-70 group-hover:opacity-100 group-hover:scale-105'}">
          <span class="text-[20px] leading-none select-none">
            {tab.emoji}
          </span>
        </div>
      </button>
    {/each}
  </nav>
{/if}
