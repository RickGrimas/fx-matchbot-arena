<script>
  import { onMount } from 'svelte';
  import { initTheme } from './stores/themeStore';
  import { initUser, userLoading, currentUser, mandatorySubRequired } from './stores/userStore';
  import { initCoinStore } from './stores/coinStore';
  import { initCardStore } from './stores/cardStore';
  import { initTaskStore } from './stores/taskStore';
  import { loadMyReferrals } from './stores/referralStore';
  import { initMatchState } from './stores/matchStore';
  import { activeTab, isAnyModalOpen, closeTopModal, navigateTo } from './stores/navStore';
  import { activeSpinSubView } from './stores/spinStore';
  import { soundManager } from './lib/audio/soundManager';

  import Header from './components/Header.svelte';
  import BottomNav from './components/BottomNav.svelte';
  import SidebarDrawer from './components/SidebarDrawer.svelte';
  import NotificationsModal from './components/NotificationsModal.svelte';
  import SettingsModal from './components/SettingsModal.svelte';
  import EditProfileModal from './components/EditProfileModal.svelte';
  import DailyMissionsPopupModal from './components/DailyMissionsPopupModal.svelte';
  import OnboardingModal from './components/OnboardingModal.svelte';
  import MandatorySubModal from './components/MandatorySubModal.svelte';
  import AiCoachModal from './components/AiCoachModal.svelte';
  import { apiClient } from './api/client';

  let isMaintenanceMode = false;
  let maintenanceReason = '';

  async function checkSystemStatus() {
    try {
      const res = await apiClient.get('/slideshow/system-status');
      if (res.data?.maintenance?.enabled) {
        isMaintenanceMode = true;
        maintenanceReason = res.data.maintenance.reason || "Platformada texnik profilaktika ishlari olib borilmoqda.";
      } else {
        isMaintenanceMode = false;
      }
    } catch (_) {}
  }

  import DashboardPage from './pages/DashboardPage.svelte';
  import DuelPage from './pages/DuelPage.svelte';
  import TasksPage from './pages/TasksPage.svelte';
  import SpinPage from './pages/SpinPage.svelte';
  import LeaderboardPage from './pages/LeaderboardPage.svelte';
  import ProfilePage from './pages/ProfilePage.svelte';

  function getIsAdmin() {
    if (typeof window === 'undefined') return false;
    const hash = window.location.hash || '';
    const path = window.location.pathname || '';
    return hash.startsWith('#admin') || path.startsWith('/admin') || hash === '#secret';
  }

  let isAdminMode = getIsAdmin();

  function checkRoute() {
    isAdminMode = getIsAdmin();
    if (!isAdminMode && typeof window !== 'undefined') {
      const hash = (window.location.hash || '').toLowerCase();
      const startParam = (window.Telegram?.WebApp?.initDataUnsafe?.start_param || '').toLowerCase();
      if (hash.startsWith('#duel') || hash.startsWith('#arena') || startParam === 'duel' || startParam === 'arena') {
        navigateTo('duel');
      } else if (hash.startsWith('#spin') || startParam === 'spin') {
        navigateTo('spin');
      } else if (hash.startsWith('#tasks') || startParam === 'tasks') {
        navigateTo('tasks');
      } else if (hash.startsWith('#ranks') || hash.startsWith('#leaderboard') || startParam === 'ranks') {
        navigateTo('ranks');
      } else if (hash.startsWith('#intel') || hash.startsWith('#profile') || startParam === 'intel') {
        navigateTo('intel');
      }
    }
  }

  onMount(async () => {
    checkRoute();
    if (!isAdminMode) {
      checkSystemStatus();
    }
    soundManager.setBgmSuppressed(isAdminMode);

    // Notify Telegram Mini App ready & configure iOS / Android viewport stability
    if (typeof window !== 'undefined' && window.Telegram?.WebApp) {
      try {
        const tg = window.Telegram.WebApp;
        tg.ready();
        tg.expand();

        // 1. Sync native Header and Background colors to match our dark cyberpunk UI (#05080e)
        if (typeof tg.setHeaderColor === 'function') {
          tg.setHeaderColor('#05080e');
        }
        if (typeof tg.setBackgroundColor === 'function') {
          tg.setBackgroundColor('#05080e');
        }

        // 2. Disable vertical swipe to close on iOS so scrolling never accidentally dismisses TMA
        if (typeof tg.disableVerticalSwipes === 'function') {
          tg.disableVerticalSwipes();
        }

        // 3. Prevent accidental closure during active gameplay / matches
        if (typeof tg.enableClosingConfirmation === 'function') {
          tg.enableClosingConfirmation();
        }

        // 4. Ensure standard, clean Telegram Mini App layout (disable fullscreen to prevent phone status bar collision)
        if (typeof tg.exitFullscreen === 'function') {
          try {
            if (tg.isFullscreen) {
              tg.exitFullscreen();
            }
          } catch (_) {}
        }

        // 5. Synchronize dynamic Telegram safe area insets (Telegram 8.0+ safeAreaInset / contentSafeAreaInset)
        const updateTgSafeAreas = () => {
          if (typeof document === 'undefined') return;
          const top = tg.contentSafeAreaInset?.top ?? tg.safeAreaInset?.top ?? 0;
          const bottom = tg.contentSafeAreaInset?.bottom ?? tg.safeAreaInset?.bottom ?? 0;
          document.documentElement.style.setProperty('--tg-safe-top', `${top}px`);
          document.documentElement.style.setProperty('--tg-safe-bottom', `${bottom}px`);
        };
        updateTgSafeAreas();
        if (typeof tg.onEvent === 'function') {
          try {
            tg.onEvent('safeAreaChanged', updateTgSafeAreas);
            tg.onEvent('contentSafeAreaChanged', updateTgSafeAreas);
          } catch (_) {}
        }

        // 6. Lock orientation to portrait if supported on mobile
        if (typeof tg.lockOrientation === 'function') {
          try { tg.lockOrientation('portrait'); } catch (_) {}
        }
      } catch (err) {
        console.warn('Telegram WebApp setup notice:', err);
      }
    }

    if (typeof window !== 'undefined') {
      const handleRouteChange = () => {
        isAdminMode = getIsAdmin();
        soundManager.setBgmSuppressed(isAdminMode);
        if (!isAdminMode && !$currentUser) {
          initUser().then(() => {
            initCoinStore();
            initCardStore();
            initTaskStore();
            initMatchState();
            loadMyReferrals(true);
          });
        }
      };

      const handlePopState = (e) => {
        if ($isAnyModalOpen) {
          closeTopModal();
          modalHistoryPushed = false;
          return;
        }
        handleRouteChange();
        if ($activeTab !== 'hq' && !isAdminMode) {
          navigateTo('hq');
          return;
        }
      };

      window.addEventListener('hashchange', handleRouteChange);
      window.addEventListener('popstate', handlePopState);
    }

    initTheme();

    // Immediately attempt background music autoplay when TMA loads (only in main user app, never in Admin Panel)
    if (!isAdminMode && soundManager.isBgmAllowed()) {
      soundManager.playBgm();
    } else {
      soundManager.setBgmSuppressed(true);
    }

    // Only run TMA player initialization if not in Admin Mode
    if (!isAdminMode) {
      await initUser();
      // Hydrate independent stores in parallel to eliminate startup waterfall delays (saves 2-3 seconds)
      Promise.allSettled([
        initCoinStore(),
        initCardStore(),
        initTaskStore(),
        initMatchState(),
        loadMyReferrals(true),
      ]);
    }

    // Auto-unlock Web Audio & BGM on user interaction (Mobile / iOS WebKit / Android Chromium)
    if (typeof window !== 'undefined') {
      const unlockAudio = () => {
        soundManager.unlock();
      };

      // Use persistent touch and click capture so iOS never loses audio permission
      window.addEventListener('touchstart', unlockAudio, { capture: true, passive: true });
      window.addEventListener('touchend', unlockAudio, { capture: true, passive: true });
      window.addEventListener('click', unlockAudio, { capture: true, passive: true });

      // iOS app foreground recovery (resumes AudioContext when returning from lockscreen or another app)
      window.addEventListener('pageshow', () => {
        soundManager.handleForegroundResume();
      });
      window.addEventListener('focus', () => {
        soundManager.handleForegroundResume();
      });
    }
  });

  let mainScrollContainer;

  $: if ($activeTab) {
    if (typeof window !== 'undefined') {
      window.scrollTo(0, 0);
      document.body.scrollTop = 0;
      document.documentElement.scrollTop = 0;
    }
    if (mainScrollContainer) {
      mainScrollContainer.scrollTop = 0;
    }
  }

  let modalHistoryPushed = false;

  // Intercept Android hardware back gesture by managing browser history states
  $: if (typeof window !== 'undefined') {
    if ($isAnyModalOpen && !modalHistoryPushed) {
      window.history.pushState({ modalOpen: true }, '');
      modalHistoryPushed = true;
    } else if (!$isAnyModalOpen && modalHistoryPushed) {
      modalHistoryPushed = false;
    }
  }

  // Telegram Native BackButton reactive synchronizer (iOS & Android)
  $: if (typeof window !== 'undefined' && window.Telegram?.WebApp?.BackButton) {
    const bb = window.Telegram.WebApp.BackButton;
    if ($isAnyModalOpen) {
      bb.show();
      bb.onClick(handleNativeBackClick);
    } else if (isAdminMode) {
      bb.show();
      bb.onClick(handleNativeAdminExit);
    } else if ($activeTab !== 'hq') {
      bb.show();
      bb.onClick(handleNativeTabBack);
    } else {
      bb.hide();
    }
  }

  function handleNativeBackClick() {
    closeTopModal();
  }

  function handleNativeAdminExit() {
    window.location.hash = '';
    isAdminMode = false;
  }

  function handleNativeTabBack() {
    navigateTo('hq');
  }
</script>

{#if isAdminMode}
  <!-- Universal Admin Panel & Secret Room (Dynamically Code-Split Chunk) -->
  {#await import('./admin/AdminApp.svelte')}
    <div class="fixed inset-0 z-50 flex flex-col items-center justify-center bg-cyber-void text-cyber-cyan font-mono text-sm gap-3">
      <div class="w-10 h-10 border-2 border-cyber-red border-t-transparent rounded-full animate-spin"></div>
      <span class="tracking-widest">INITIALIZING SECURE ADMIN INTERFACE...</span>
    </div>
  {:then { default: AdminApp }}
    <AdminApp />
  {:catch err}
    <div class="fixed inset-0 z-50 flex flex-col items-center justify-center bg-cyber-void text-cyber-red p-6 text-center gap-3">
      <p class="font-bold font-mono">Admin panelini yuklashda xatolik yuz berdi.</p>
      <button class="px-4 py-2 bg-cyber-red text-white rounded font-mono text-xs uppercase tracking-wider" on:click={() => window.location.reload()}>Qayta yuklash</button>
    </div>
  {/await}
{:else if isMaintenanceMode}
  <!-- Emergency Maintenance Screen -->
  <div class="fixed inset-0 z-50 flex flex-col items-center justify-center bg-cyber-void text-slate-100 p-6 text-center gap-4 animate-fade-in">
    <div class="w-16 h-16 rounded-2xl bg-amber-500/10 border-2 border-amber-500/50 flex items-center justify-center text-amber-400 text-3xl shadow-[0_0_30px_rgba(245,158,11,0.2)]">
      🛠️
    </div>
    <div class="space-y-1.5">
      <h2 class="font-headline font-black text-lg text-white uppercase tracking-wider">PLATFORMA TEXNIK ISHLARDA</h2>
      <p class="font-mono text-xs text-amber-400/90 max-w-sm">
        {maintenanceReason || "Tizimda texnik profilaktika ishlari olib borilmoqda. Tez orada qaytamiz!"}
      </p>
    </div>
    <button
      type="button"
      on:click={checkSystemStatus}
      class="px-5 py-2 rounded-xl bg-amber-500 text-black font-headline font-black text-xs uppercase shadow-[0_0_15px_rgba(245,158,11,0.4)] active:scale-95 transition-all"
    >
      Qayta Tekshirish
    </button>
  </div>
{:else}
  <main class="h-[100dvh] max-h-[100dvh] bg-transparent text-slate-100 flex flex-col antialiased selection:bg-cyber-red selection:text-white overflow-hidden">
    {#if $userLoading}
      <!-- Tactical Loader HUD -->
      <div class="fixed inset-0 z-50 flex flex-col items-center justify-center bg-cyber-void gap-4">
        <div class="relative w-16 h-16 flex items-center justify-center">
          <div class="absolute inset-0 border-2 border-cyber-cyan/30 rounded-full animate-ping"></div>
          <div class="w-12 h-12 border-2 border-cyber-red border-t-transparent rounded-full animate-spin shadow-neon-red"></div>
        </div>
        <div class="flex flex-col items-center gap-1.5 font-telemetry">
          <span class="font-headline text-base font-black tracking-widest text-cyber-red cyber-text-glow-red">
            FX ARENA
          </span>
          <span class="font-mono text-[10px] text-cyber-cyan tracking-widest animate-pulse">
            INITIALIZING CYBERSPACE HUD...
          </span>
        </div>
      </div>
    {:else}
      <!-- Main Shell with dynamic iOS Notch & Home Bar Safe-Area Insets -->
      <Header />

      <div 
        bind:this={mainScrollContainer} 
        class="flex-1 min-h-0 w-full pt-[calc(4rem+var(--safe-top,0px))] pb-[calc(4.5rem+var(--safe-bottom,16px))] {($activeTab === 'spin' || $activeTab === 'omad') && $activeSpinSubView === 'tapper' ? 'overflow-hidden flex flex-col' : 'overflow-y-auto'} {$isAnyModalOpen ? 'relative z-50' : ''}"
      >
        {#if $activeTab === 'hq' || $activeTab === 'home' || $activeTab === 'asosiy'}
          <DashboardPage />
        {:else if $activeTab === 'duel' || $activeTab === 'arena' || $activeTab === 'match'}
          <DuelPage />
        {:else if $activeTab === 'tasks' || $activeTab === 'missions'}
          <TasksPage />
        {:else if $activeTab === 'spin' || $activeTab === 'omad'}
          <SpinPage />
        {:else if $activeTab === 'ranks' || $activeTab === 'leaderboard'}
          <LeaderboardPage />
        {:else if $activeTab === 'intel' || $activeTab === 'profile'}
          <ProfilePage />
        {/if}
      </div>

      <BottomNav />

      <!-- Modals and Drawers -->
      <SidebarDrawer />
      <NotificationsModal />
      <SettingsModal />
      <EditProfileModal />
      <DailyMissionsPopupModal />
      <OnboardingModal />
      <AiCoachModal />

      {#if $mandatorySubRequired}
        <MandatorySubModal subData={$mandatorySubRequired} on:retry={() => initUser(true)} />
      {/if}
    {/if}
  </main>
{/if}
