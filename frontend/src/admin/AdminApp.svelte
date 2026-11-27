<script>
  import { onMount, onDestroy } from 'svelte';
  import { soundManager } from '../lib/audio/soundManager';

  onMount(() => {
    soundManager.setBgmSuppressed(true);
  });

  onDestroy(() => {
    soundManager.setBgmSuppressed(false);
  });
  import {
    adminToken,
    adminProfile,
    activeAdminTab,
    isDesktopView,
    isSubAdmin,
    isStealthMaster,
    hasPermission,
    logoutAdmin,
    isChangePasswordOpen,
    openChangePasswordModal,
    isStealthPasskeyModalOpen,
    openStealthPasskeyModal
  } from './stores/adminAuthStore';

  import AdminHeader from './components/AdminHeader.svelte';
  import AdminSidebar from './components/AdminSidebar.svelte';
  import AdminBottomNav from './components/AdminBottomNav.svelte';
  import AdminLoginModal from './components/AdminLoginModal.svelte';
  import AdminChangePasswordModal from './components/AdminChangePasswordModal.svelte';
  import SecretPasskeyModal from './components/SecretPasskeyModal.svelte';
  import AdminIcon from './components/AdminIcon.svelte';
  import AdminRbacGuard from './components/AdminRbacGuard.svelte';

  import AdminDashboardPage from './pages/AdminDashboardPage.svelte';
  import AdminTournamentsPage from './pages/AdminTournamentsPage.svelte';
  import AdminTasksPage from './pages/AdminTasksPage.svelte';
  import AdminCardsPage from './pages/AdminCardsPage.svelte';
  import AdminSpinDecoyPage from './pages/AdminSpinDecoyPage.svelte';
  import AdminBotPage from './pages/AdminBotPage.svelte';
  import SecretRoomPage from './pages/SecretRoomPage.svelte';

  // Permission mapping for core tabs
  const TAB_PERMISSIONS = {
    hq: null,
    tournaments: 'can_manage_seasons',
    tasks: 'can_manage_tasks',
    cards: 'can_manage_cards',
    spin_decoy: 'can_manage_spin_decoy',
    bot: 'can_manage_bot'
  };

  // Prominent mobile top title map
  const TAB_TITLES = {
    hq: '🏠 HQ ASOSIY BOSHQARUV',
    tournaments: '🏆 MUSOBAQALAR VA ARXIVLAR',
    tasks: '📋 TAKTIK MISSIYALAR VA VAZIFALAR',
    cards: '🎴 25-TALIK PUBG KARTALARI',
    spin_decoy: '🎁 OMAD BARABANI SOVGALARI',
    bot: '🤖 AI VA TELEGRAM BOT SOZLAMALARI',
    secret_room: '👁️ MAXFIY XONA'
  };

  const TAB_BADGES = {
    hq: 'PANEL',
    tournaments: 'TOURNAMENTS',
    tasks: 'MISSIONS',
    cards: 'CARDS',
    spin_decoy: 'REWARDS',
    bot: 'SYSTEM',
    secret_room: 'CLASSIFIED'
  };

  $: currentTabTitle = TAB_TITLES[$activeAdminTab] || '🏠 HQ ASOSIY BOSHQARUV';
  $: currentTabBadge = TAB_BADGES[$activeAdminTab] || 'ONLINE';

  // RBAC Tab Access Verification for Sub-Admins
  $: isCurrentTabAllowed = (() => {
    if (!$isSubAdmin) return true; // Super admins and stealth masters have full access
    if ($activeAdminTab === 'secret_room') return false; // Sub-admins never access secret room
    if ($activeAdminTab === 'bot') {
      return hasPermission('can_manage_bot') || hasPermission('can_broadcast') || hasPermission('can_manage_ai') || hasPermission('can_manage_referrals');
    }
    const required = TAB_PERMISSIONS[$activeAdminTab];
    if (required === undefined) return false;
    if (required === null) return true;
    return hasPermission(required);
  })();

  function handleLogout() {
    if (confirm("Admin paneldan chiqishni tasdiqlaysizmi?")) {
      logoutAdmin();
    }
  }
</script>

<div class="h-screen h-[100dvh] max-h-screen max-h-[100dvh] bg-cyber-void text-slate-100 flex flex-col antialiased selection:bg-rose-500 selection:text-white overflow-hidden">
  {#if !$adminToken}
    <!-- Login Modal -->
    <AdminLoginModal isOpen={true} />

  {:else if $isSubAdmin && $isDesktopView}
    <!-- =============================================================== -->
    <!-- SUB-ADMIN ON DESKTOP: CENTERED MOBILE APPLICATION FRAME         -->
    <!-- =============================================================== -->
    <div class="flex-1 flex flex-col items-center justify-center p-3 sm:p-5 relative overflow-hidden bg-[radial-gradient(circle_at_50%_35%,rgba(244,63,94,0.08)_0%,transparent_70%)]">
      <!-- Ambient cyberpunk background grid lines with subtle crimson glow -->
      <div class="absolute inset-0 bg-[linear-gradient(to_right,#f43f5e0a_1px,transparent_1px),linear-gradient(to_bottom,#f43f5e0a_1px,transparent_1px)] bg-[size:32px_32px] pointer-events-none"></div>

      <!-- Centered Mobile Application Frame with Crimson Cyber Border -->
      <div class="max-w-[460px] w-full h-[92vh] max-h-[960px] rounded-3xl border border-rose-500/30 shadow-[0_0_50px_rgba(244,63,94,0.1)] bg-cyber-void flex flex-col relative overflow-hidden my-auto z-10">
        
        <!-- Clean Compact Mobile Top Header (Height ~52px) -->
        <header class="h-[52px] min-h-[52px] px-3.5 bg-cyber-void/95 backdrop-blur-md border-b border-rose-500/20 flex items-center justify-between select-none flex-shrink-0 z-20">
          <!-- Left: FX logo badge + 'FX TDM' + 'SUB-ADMIN' badge -->
          <div class="flex items-center gap-2 min-w-0">
            <div class="w-7 h-7 rounded-lg bg-cyber-surface border border-rose-500/50 flex items-center justify-center font-headline font-black text-xs text-rose-400 shadow-[0_0_10px_rgba(244,63,94,0.3)] flex-shrink-0 relative">
              FX
              <span class="absolute -top-0.5 -right-0.5 w-2 h-2 rounded-full bg-emerald-400 animate-pulse border border-cyber-void"></span>
            </div>
            <span class="font-headline font-black text-xs tracking-wider text-slate-100 flex-shrink-0">
              FX TDM
            </span>
            <span class="px-1.5 py-0.5 rounded text-[8px] font-mono font-bold bg-rose-500/20 text-rose-400 border border-rose-500/35 tracking-wider flex-shrink-0">
              SUB-ADMIN
            </span>
          </div>

          <!-- Right: Operator name ('Ali Hakam') + Password button + compact Logout button -->
          <div class="flex items-center gap-1.5 sm:gap-2 flex-shrink-0">
            <span class="text-[11px] font-mono text-slate-300 font-medium truncate max-w-[110px]" title={$adminProfile?.full_name || $adminProfile?.username || 'Ali Hakam'}>
              {$adminProfile?.full_name || $adminProfile?.username || 'Ali Hakam'}
            </span>
            <button
              type="button"
              on:click={openChangePasswordModal}
              class="px-2 py-1 rounded-lg bg-cyber-cyan/15 hover:bg-cyber-cyan/25 border border-cyber-cyan/35 text-cyber-cyan text-xs font-mono flex items-center gap-1 transition-all active:scale-95"
              title="Parolni o'zgartirish"
              aria-label="Parol"
            >
              <AdminIcon name="key" size={12} color="#00f0ff" />
              <span class="text-[10px]">Parol</span>
            </button>
            <button
              type="button"
              on:click={handleLogout}
              class="px-2 py-1 rounded-lg bg-rose-500/15 hover:bg-rose-500/25 border border-rose-500/35 text-rose-400 text-xs font-mono flex items-center gap-1 transition-all active:scale-95"
              title="Tizimdan chiqish"
              aria-label="Chiqish"
            >
              <AdminIcon name="logout" size={13} color="#fb7185" />
              <span class="text-[10px]">Chiqish</span>
            </button>
          </div>
        </header>

        <!-- Dedicated Compact Top Title Ribbon -->
        <div class="h-8 min-h-[32px] px-3.5 bg-cyber-void/90 border-b border-rose-500/20 flex items-center justify-between text-[11px] font-mono select-none flex-shrink-0 z-20">
          <div class="flex items-center gap-2 min-w-0">
            <span class="w-2 h-2 rounded-full bg-rose-500 animate-pulse shadow-[0_0_8px_#f43f5e] flex-shrink-0"></span>
            <span class="text-rose-400 font-headline font-black tracking-wide truncate">
              {currentTabTitle}
            </span>
          </div>
          <span class="text-[9px] text-slate-400 font-mono tracking-wider flex-shrink-0">
            {currentTabBadge}
          </span>
        </div>

        <!-- Middle: Scrollable page content area -->
        <div class="flex-1 overflow-y-auto px-3 pt-3 pb-16 [scrollbar-width:none] [-ms-overflow-style:none] [&::-webkit-scrollbar]:hidden relative">
          {#if !isCurrentTabAllowed}
            <!-- RBAC Guard for Unauthorized Tab -->
            <AdminRbacGuard />
          {:else}
            {#if $activeAdminTab === 'hq'}
              <AdminDashboardPage />
            {:else if $activeAdminTab === 'tournaments'}
              <AdminTournamentsPage />
            {:else if $activeAdminTab === 'tasks'}
              <AdminTasksPage />
            {:else if $activeAdminTab === 'cards'}
              <AdminCardsPage />
            {:else if $activeAdminTab === 'spin_decoy'}
              <AdminSpinDecoyPage />
            {:else if $activeAdminTab === 'bot'}
              <AdminBotPage />
            {/if}
          {/if}
        </div>

        <!-- Bottom: AdminBottomNav pinned at bottom inside the frame -->
        <AdminBottomNav positionMode="absolute" />
      </div>
    </div>

  {:else if !$isDesktopView}
    <!-- =============================================================== -->
    <!-- NATIVE MOBILE LAYOUT (FULL-WIDTH ON MOBILE DEVICES)             -->
    <!-- =============================================================== -->
    <div class="flex-1 w-full flex flex-col relative min-h-0 bg-cyber-void">
      <!-- Clean Compact Mobile Top Header (Height ~52px) -->
      <header class="h-[52px] min-h-[52px] px-3.5 bg-cyber-void/95 backdrop-blur-md border-b border-rose-500/20 flex items-center justify-between sticky top-0 z-30 select-none flex-shrink-0">
        <!-- Left: FX logo badge + 'FX TDM' + 'SUB-ADMIN' badge -->
        <div class="flex items-center gap-2 min-w-0">
          <div class="w-7 h-7 rounded-lg bg-cyber-surface border border-rose-500/50 flex items-center justify-center font-headline font-black text-xs text-rose-400 shadow-[0_0_10px_rgba(244,63,94,0.3)] flex-shrink-0 relative">
            FX
            <span class="absolute -top-0.5 -right-0.5 w-2 h-2 rounded-full bg-emerald-400 animate-pulse border border-cyber-void"></span>
          </div>
          <span class="font-headline font-black text-xs tracking-wider text-slate-100 flex-shrink-0">
            FX TDM
          </span>
          {#if $isSubAdmin}
            <span class="px-1.5 py-0.5 rounded text-[8px] font-mono font-bold bg-rose-500/20 text-rose-400 border border-rose-500/35 tracking-wider flex-shrink-0">
              SUB-ADMIN
            </span>
          {:else if $isStealthMaster}
            <span class="px-1.5 py-0.5 rounded text-[8px] font-mono font-bold bg-amber-500/20 text-amber-300 border border-amber-500/35 tracking-wider flex-shrink-0">
              MASTER
            </span>
          {:else}
            <span class="px-1.5 py-0.5 rounded text-[8px] font-mono font-bold bg-rose-500/20 text-rose-400 border border-rose-500/35 tracking-wider flex-shrink-0">
              SUPER
            </span>
          {/if}
        </div>

        <!-- Right: Operator name ('Ali Hakam') + Password button + compact Logout button -->
        <div class="flex items-center gap-1.5 sm:gap-2 flex-shrink-0">
          <span class="text-[11px] font-mono text-slate-300 font-medium truncate max-w-[110px]" title={$adminProfile?.full_name || $adminProfile?.username || 'Ali Hakam'}>
            {$adminProfile?.full_name || $adminProfile?.username || 'Ali Hakam'}
          </span>
          <button
            type="button"
            on:click={openChangePasswordModal}
            class="px-2 py-1 rounded-lg bg-cyber-cyan/15 hover:bg-cyber-cyan/25 border border-cyber-cyan/35 text-cyber-cyan text-xs font-mono flex items-center gap-1 transition-all active:scale-95"
            title="Parolni o'zgartirish"
            aria-label="Parol"
          >
            <AdminIcon name="key" size={12} color="#00f0ff" />
            <span class="text-[10px]">Parol</span>
          </button>
          {#if $isStealthMaster}
            <button
              type="button"
              on:click={openStealthPasskeyModal}
              class="px-2 py-1 rounded-lg bg-amber-500/15 hover:bg-amber-500/25 border border-amber-500/35 text-amber-300 text-xs font-mono flex items-center gap-1 transition-all active:scale-95 shadow-neon-amber"
              title="Maxfiy Xona stealth kodini o'zgartirish"
              aria-label="Stealth Kod"
            >
              <AdminIcon name="security" size={12} color="#fbbf24" />
              <span class="text-[10px]">Stealth</span>
            </button>
          {/if}
          <button
            type="button"
            on:click={handleLogout}
            class="px-2 py-1 rounded-lg bg-rose-500/15 hover:bg-rose-500/25 border border-rose-500/35 text-rose-400 text-xs font-mono flex items-center gap-1 transition-all active:scale-95"
            title="Tizimdan chiqish"
            aria-label="Chiqish"
          >
            <AdminIcon name="logout" size={13} color="#fb7185" />
            <span class="text-[10px]">Chiqish</span>
          </button>
        </div>
      </header>

      <!-- Dedicated Compact Top Title Ribbon (Sticky right below header) -->
      <div class="h-8 min-h-[32px] px-3.5 bg-cyber-void/90 backdrop-blur-md border-b border-rose-500/20 flex items-center justify-between text-[11px] font-mono sticky top-[52px] z-20 select-none flex-shrink-0">
        <div class="flex items-center gap-2 min-w-0">
          <span class="w-2 h-2 rounded-full bg-rose-500 animate-pulse shadow-[0_0_8px_#f43f5e] flex-shrink-0"></span>
          <span class="text-rose-400 font-headline font-black tracking-wide truncate">
            {currentTabTitle}
          </span>
        </div>
        <span class="text-[9px] text-slate-400 font-mono tracking-wider flex-shrink-0">
          {currentTabBadge}
        </span>
      </div>

      <!-- Middle: Scrollable page content area -->
      <main class="flex-1 overflow-y-auto px-3 pt-3 pb-16 [scrollbar-width:none] [-ms-overflow-style:none] [&::-webkit-scrollbar]:hidden relative">
        {#if $isSubAdmin && !isCurrentTabAllowed}
          <!-- RBAC Guard for Unauthorized Tab -->
          <AdminRbacGuard />
        {:else}
          {#if $activeAdminTab === 'hq'}
            <AdminDashboardPage />
          {:else if $activeAdminTab === 'tournaments'}
            <AdminTournamentsPage />
          {:else if $activeAdminTab === 'tasks'}
            <AdminTasksPage />
          {:else if $activeAdminTab === 'cards'}
            <AdminCardsPage />
          {:else if $activeAdminTab === 'spin_decoy'}
            <AdminSpinDecoyPage />
          {:else if $activeAdminTab === 'bot'}
            <AdminBotPage />
          {:else if $activeAdminTab === 'secret_room' && $isStealthMaster}
            <SecretRoomPage />
          {/if}
        {/if}
      </main>

      <!-- Fixed Bottom Navigation for Mobile -->
      <AdminBottomNav positionMode="fixed" />
    </div>

  {:else}
    <!-- =============================================================== -->
    <!-- FULL DESKTOP MASTER LAYOUT WITH SIDEBAR (SUPER ADMIN / MASTER)  -->
    <!-- =============================================================== -->
    <!-- Top System Header Bar -->
    <AdminHeader />

    <div class="flex-1 flex overflow-hidden min-h-0 w-full relative">
      <AdminSidebar />
      <main class="flex-1 overflow-y-auto p-4 sm:p-6 max-w-7xl mx-auto w-full min-h-0 relative">
        {#if $activeAdminTab === 'hq'}
          <AdminDashboardPage />
        {:else if $activeAdminTab === 'tournaments'}
          <AdminTournamentsPage />
        {:else if $activeAdminTab === 'tasks'}
          <AdminTasksPage />
        {:else if $activeAdminTab === 'cards'}
          <AdminCardsPage />
        {:else if $activeAdminTab === 'spin_decoy'}
          <AdminSpinDecoyPage />
        {:else if $activeAdminTab === 'bot'}
          <AdminBotPage />
        {:else if $activeAdminTab === 'secret_room' && $isStealthMaster}
          <SecretRoomPage />
        {/if}
      </main>
    </div>
  {/if}

  {#if $adminToken}
    <!-- Global Self-Service Password Change Modal -->
    <AdminChangePasswordModal isOpen={$isChangePasswordOpen} />

    {#if $isStealthMaster}
      <!-- Classified Secret Room Stealth Passkey Modal -->
      <SecretPasskeyModal isOpen={$isStealthPasskeyModalOpen} />
    {/if}
  {/if}
</div>
