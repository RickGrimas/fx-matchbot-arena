<script>
  import { activeTab, navigateTo, isAnyModalOpen } from '../stores/navStore';
  import { t } from '../stores/i18nStore';
  import { inQueue, activeMatch } from '../stores/matchStore';
  import { tasksSummary } from '../stores/taskStore';
  import { claimableReferralsCount } from '../stores/referralStore';
  import { spinsRemaining } from '../stores/spinStore';
  import { playSfx } from '../stores/audioStore';

  function handleNav(tab) {
    if ($activeTab !== tab) {
      playSfx('tab_switch');
    } else {
      playSfx('tap');
    }
    navigateTo(tab);
  }
</script>

<nav class="fixed bottom-0 inset-x-0 z-40 pb-safe bg-[#05080e]/95 backdrop-blur-xl border-t border-cyber-cyan/40 shadow-[0_-4px_20px_rgba(0,180,255,0.18)] transition-all duration-200 {$isAnyModalOpen ? 'opacity-0 pointer-events-none translate-y-full' : 'opacity-100 translate-y-0'}">
  <div class="flex justify-around items-center h-16 px-1 max-w-md mx-auto">
    <!-- 1. HQ (Dashboard) -->
    <button 
      class="relative flex flex-col items-center justify-center gap-0.5 flex-1 min-w-0 h-12 transition-all {$activeTab === 'hq' ? 'text-cyber-cyan font-black' : 'text-slate-400 hover:text-slate-200'}"
      on:click={() => handleNav('hq')}
      type="button"
    >
      <span class="material-symbols-outlined text-[19px] {$activeTab === 'hq' ? 'text-cyber-cyan drop-shadow-[0_0_4px_rgba(0,240,255,0.5)]' : ''}">radar</span>
      <span class="font-badge-stencil text-[8px] uppercase tracking-wider z-10 transition-colors truncate {$activeTab === 'hq' ? 'text-cyan-300 font-black' : 'text-slate-400'}">{$t('hq')}</span>
      {#if $activeTab === 'hq'}
        <span class="w-4 h-0.5 bg-gradient-to-r from-blue-500 to-cyan-400 shadow-[0_0_6px_rgba(0,240,255,0.4)] mt-0.5 rounded-full z-10"></span>
      {/if}
    </button>

    <!-- 2. ARENA / DUEL (1v1 Matchmaking) -->
    <button 
      class="relative flex flex-col items-center justify-center gap-0.5 flex-1 min-w-0 h-12 transition-all {$activeTab === 'duel' || $activeTab === 'arena' ? 'text-cyber-cyan font-black' : 'text-slate-400 hover:text-slate-200'}"
      on:click={() => handleNav('duel')}
      type="button"
    >
      <span class="material-symbols-outlined text-[19px] {$activeTab === 'duel' || $activeTab === 'arena' ? 'text-cyber-cyan drop-shadow-[0_0_4px_rgba(0,240,255,0.5)]' : ''} {$inQueue ? 'animate-pulse text-cyber-cyan' : ''}">swords</span>
      <span class="font-badge-stencil text-[8px] uppercase tracking-wider z-10 transition-colors truncate {$activeTab === 'duel' || $activeTab === 'arena' ? 'text-cyan-300 font-black' : 'text-slate-400'}">{$t('duel') || 'ARENA'}</span>
      
      {#if $inQueue}
        <span class="absolute top-1 right-2 w-2 h-2 bg-cyber-cyan rounded-full animate-ping shadow-[0_0_8px_#00f0ff]"></span>
      {:else if $activeMatch}
        <span class="absolute top-1 right-2 w-2 h-2 bg-cyber-red rounded-full shadow-[0_0_6px_#ff0055] animate-pulse"></span>
      {/if}

      {#if $activeTab === 'duel' || $activeTab === 'arena'}
        <span class="w-4 h-0.5 bg-gradient-to-r from-blue-500 to-cyan-400 shadow-[0_0_6px_rgba(0,240,255,0.4)] mt-0.5 rounded-full z-10"></span>
      {/if}
    </button>

    <!-- 3. SPIN (Omad Barabani & 3D Coin) -->
    <button 
      class="relative flex flex-col items-center justify-center gap-0.5 flex-1 min-w-0 h-12 transition-all {$activeTab === 'spin' ? 'text-amber-400 font-black' : 'text-slate-400 hover:text-slate-200'}"
      on:click={() => handleNav('spin')}
      type="button"
    >
      <span class="material-symbols-outlined text-[20px] {$activeTab === 'spin' ? 'text-amber-400 drop-shadow-[0_0_8px_rgba(251,191,36,0.7)]' : 'text-amber-400/75'}">casino</span>
      <span class="font-badge-stencil text-[8px] uppercase tracking-wider z-10 transition-colors truncate {$activeTab === 'spin' ? 'text-amber-300 font-black' : 'text-slate-400'}">{$t('spin')}</span>
      
      {#if $spinsRemaining > 0}
        <span class="absolute -top-0.5 right-1 min-w-[13px] h-[13px] px-0.5 bg-gradient-to-r from-amber-500 to-yellow-400 text-slate-950 font-mono text-[7px] font-black rounded-full flex items-center justify-center shadow-[0_0_8px_rgba(251,191,36,0.6)] animate-pulse">
          {$spinsRemaining}
        </span>
      {/if}

      {#if $activeTab === 'spin'}
        <span class="w-4 h-0.5 bg-gradient-to-r from-amber-500 to-yellow-300 shadow-[0_0_6px_rgba(251,191,36,0.5)] mt-0.5 rounded-full z-10"></span>
      {/if}
    </button>

    <!-- 4. MISSIYALAR (Tasks & Quests) -->
    <button 
      class="relative flex flex-col items-center justify-center gap-0.5 flex-1 min-w-0 h-12 transition-all {$activeTab === 'tasks' ? 'text-cyber-cyan font-black' : 'text-slate-400 hover:text-slate-200'}"
      on:click={() => handleNav('tasks')}
      type="button"
    >
      <span class="material-symbols-outlined text-[19px] {$activeTab === 'tasks' ? 'text-cyber-cyan drop-shadow-[0_0_4px_rgba(0,240,255,0.5)]' : ''}">task_alt</span>
      <span class="font-badge-stencil text-[8px] uppercase tracking-wider z-10 transition-colors truncate {$activeTab === 'tasks' ? 'text-cyan-300 font-black' : 'text-slate-400'}">{$t('tab_missions') || 'VAZIFA'}</span>
      
      {#if (($tasksSummary?.total || 0) > ($tasksSummary?.completed || 0)) || $claimableReferralsCount > 0}
        <span class="absolute top-1 right-2 w-2 h-2 bg-cyber-cyan rounded-full animate-ping shadow-[0_0_8px_#00f0ff]"></span>
      {/if}

      {#if $activeTab === 'tasks'}
        <span class="w-4 h-0.5 bg-gradient-to-r from-blue-500 to-cyan-400 shadow-[0_0_6px_rgba(0,240,255,0.4)] mt-0.5 rounded-full z-10"></span>
      {/if}
    </button>

    <!-- 5. RANKS (Leaderboard) -->
    <button 
      class="relative flex flex-col items-center justify-center gap-0.5 flex-1 min-w-0 h-12 transition-all {$activeTab === 'ranks' ? 'text-cyber-cyan font-black' : 'text-slate-400 hover:text-slate-200'}"
      on:click={() => handleNav('ranks')}
      type="button"
    >
      <span class="material-symbols-outlined text-[19px] {$activeTab === 'ranks' ? 'text-cyber-cyan drop-shadow-[0_0_4px_rgba(0,240,255,0.5)]' : ''}">military_tech</span>
      <span class="font-badge-stencil text-[8px] uppercase tracking-wider z-10 transition-colors truncate {$activeTab === 'ranks' ? 'text-cyan-300 font-black' : 'text-slate-400'}">{$t('ranks')}</span>
      {#if $activeTab === 'ranks'}
        <span class="w-4 h-0.5 bg-gradient-to-r from-blue-500 to-cyan-400 shadow-[0_0_6px_rgba(0,240,255,0.4)] mt-0.5 rounded-full z-10"></span>
      {/if}
    </button>

    <!-- 6. INTEL (Profile) -->
    <button 
      class="relative flex flex-col items-center justify-center gap-0.5 flex-1 min-w-0 h-12 transition-all {$activeTab === 'intel' || $activeTab === 'profile' ? 'text-cyber-cyan font-black' : 'text-slate-400 hover:text-slate-200'}"
      on:click={() => handleNav('intel')}
      type="button"
    >
      <span class="material-symbols-outlined text-[19px] {$activeTab === 'intel' || $activeTab === 'profile' ? 'text-cyber-cyan drop-shadow-[0_0_4px_rgba(0,240,255,0.5)]' : ''}">badge</span>
      <span class="font-badge-stencil text-[8px] uppercase tracking-wider z-10 transition-colors truncate {$activeTab === 'intel' || $activeTab === 'profile' ? 'text-cyan-300 font-black' : 'text-slate-400'}">{$t('intel')}</span>
      {#if $activeTab === 'intel' || $activeTab === 'profile'}
        <span class="w-4 h-0.5 bg-gradient-to-r from-blue-500 to-cyan-400 shadow-[0_0_6px_rgba(0,240,255,0.4)] mt-0.5 rounded-full z-10"></span>
      {/if}
    </button>
  </div>
</nav>
