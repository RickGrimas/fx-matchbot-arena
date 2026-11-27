<script>
  import { onMount, onDestroy } from 'svelte';
  import { t, formatUserName, currentLang } from '../stores/i18nStore';
  import { currentUser } from '../stores/userStore';
  import { coinsBalance } from '../stores/coinStore';
  import { playSfx, triggerHaptic as audioTriggerHaptic } from '../stores/audioStore';
  import {
    leaderboardPlayers,
    isLoadingLeaderboard,
    lastUpdatedLeaderboard,
    activeLeaderboardMode,
    setLeaderboardMode,
    fetchLeaderboard,
    startLeaderboardAutoRefresh,
    stopLeaderboardAutoRefresh
  } from '../stores/leaderboardStore';
  import {
    activeTournament,
    tournamentCountdown,
    fetchActiveTournament
  } from '../stores/tournamentStore';

  // Pagination state (100 players per chunk)
  let visibleCount = 100;
  let selectedWeapon = 'all';

  function triggerHaptic(type = 'light') {
    audioTriggerHaptic(type);
  }

  function handleLoadMore() {
    playSfx('tap');
    visibleCount += 100;
    triggerHaptic('medium');
  }

  function handleManualRefresh() {
    playSfx('click_light');
    triggerHaptic('light');
    fetchLeaderboard(100, $activeLeaderboardMode, selectedWeapon);
  }

  function switchMode(mode) {
    if ($activeLeaderboardMode === mode) return;
    playSfx('click_light');
    triggerHaptic('light');
    setLeaderboardMode(mode, selectedWeapon);
  }

  function switchWeapon(wpn) {
    if (selectedWeapon === wpn) return;
    selectedWeapon = wpn;
    playSfx('click_light');
    triggerHaptic('light');
    setLeaderboardMode($activeLeaderboardMode, wpn);
  }

  // Tactical avatars fallback
  const avatarList = [
    '/images/avatars/avatar_1.svg',
    '/images/avatars/avatar_2.svg',
    '/images/avatars/avatar_3.svg',
    '/images/avatars/avatar_4.svg',
    '/images/avatars/avatar_5.svg',
    '/images/avatars/avatar_6.svg',
    '/images/avatars/avatar_7.svg',
    '/images/avatars/avatar_8.svg'
  ];

  onMount(() => {
    // Start real-time auto-refresh polling (every 15s) while viewing Ranks
    startLeaderboardAutoRefresh(15000);
    fetchActiveTournament();
  });

  onDestroy(() => {
    // Cease background polling on tab exit to save battery and network
    stopLeaderboardAutoRefresh();
  });

  // Dynamic real-time ranking merged with live user coins balance
  let displayPlayers = [];
  let currentUserCard = null;

  $: {
    const rawList = Array.isArray($leaderboardPlayers) ? $leaderboardPlayers : [];
    const myTgId = $currentUser?.telegram_id;
    const myId = $currentUser?.id;
    const liveMyCoins = Number($coinsBalance !== undefined ? $coinsBalance : ($currentUser?.coins || 0));
    const isEloMode = $activeLeaderboardMode === 'elo';

    let list = rawList.map((u, idx) => {
      const pName = u.in_game_name || u.username || u.first_name || `Player_${String(u.telegram_id || u.id).slice(-4)}`;
      const isMe = Boolean(
        (myTgId && u.telegram_id && String(u.telegram_id) === String(myTgId)) ||
        (myId && u.id && String(u.id) === String(myId))
      );
      const pCoins = isMe ? Math.max(Number(u.coins || 0), liveMyCoins) : Number(u.coins || 0);
      const pElo = isMe ? Number($currentUser?.elo_rating || u.elo_rating || 1000.0) : Number(u.elo_rating || 1000.0);
      const score = isEloMode ? pElo : pCoins;

      return {
        id: u.id,
        telegram_id: u.telegram_id,
        in_game_name: pName,
        username: u.username,
        avatar: u.avatar_url || avatarList[idx % avatarList.length],
        coins: pCoins,
        elo_rating: pElo,
        score: score,
        is_current_user: isMe
      };
    });

    // Inject current user dynamically if not in list yet
    if ($currentUser) {
      const alreadyInList = list.some(p => p.is_current_user);
      if (!alreadyInList) {
        const uName = $currentUser.in_game_name || $currentUser.username || $currentUser.first_name || 'MyOperator';
        const myElo = Number($currentUser?.elo_rating || 1000.0);
        list.push({
          id: 'current_user_me',
          telegram_id: myTgId,
          in_game_name: uName,
          username: $currentUser.username,
          avatar: $currentUser?.avatar_url || '/images/avatars/avatar_1.svg',
          coins: liveMyCoins,
          elo_rating: myElo,
          score: isEloMode ? myElo : liveMyCoins,
          is_current_user: true
        });
      }
    }

    // Sort descending by active score
    list.sort((a, b) => b.score - a.score);

    // Assign dynamic rank position (#1, #2, #3...)
    displayPlayers = list.map((p, idx) => ({ ...p, rank: idx + 1 }));

    // Extract current user's entry
    currentUserCard = displayPlayers.find(p => p.is_current_user) || null;
  }

  $: hasPodium = displayPlayers.length >= 3;
  $: top1 = hasPodium ? displayPlayers[0] : null;
  $: top2 = hasPodium ? displayPlayers[1] : null;
  $: top3 = hasPodium ? displayPlayers[2] : null;
  $: otherPlayersFromRank4 = hasPodium ? displayPlayers.filter(p => p.rank >= 4) : displayPlayers;
  $: paginatedRestPlayers = otherPlayersFromRank4.slice(0, visibleCount);
</script>

<div class="flex flex-col w-full px-grid-margin gap-3 pb-12 pt-2 max-w-md mx-auto select-none">
  <!-- 0. Live Competitive Tournament Countdown & Prize Pool Card -->
  {#if $activeTournament && $activeTournament.is_active}
    <div class="cyber-card p-3 border-2 border-amber-500/50 bg-gradient-to-r from-amber-950/40 via-cyber-surface/90 to-cyber-surface shadow-[0_0_15px_rgba(255,184,0,0.2)] chamfer-cut animate-fade-in space-y-2">
      <!-- Title & Countdown Row -->
      <div class="flex items-center justify-between gap-2 border-b border-amber-500/20 pb-2">
        <div class="flex items-center gap-1.5 min-w-0">
          <span class="text-base">🏆</span>
          <div class="truncate">
            <span class="text-[11px] font-headline font-black text-amber-300 uppercase tracking-wider block truncate">
              {$activeTournament.name}
            </span>
          </div>
        </div>

        <div class="flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-amber-500/20 border border-amber-500/40 flex-shrink-0">
          <span class="material-symbols-outlined text-amber-400 text-xs animate-spin-slow">schedule</span>
          <span class="font-mono text-[10px] font-black text-amber-300 tracking-wider">
            {$tournamentCountdown}
          </span>
        </div>
      </div>

      <!-- Prize Pool Mini Strip -->
      <div class="grid grid-cols-3 gap-1.5 text-center font-telemetry text-[9.5px]">
        <div class="bg-amber-500/10 border border-amber-500/30 rounded py-1 px-1">
          <span class="text-amber-400 font-bold block">🥇 1-O'RIN</span>
          <span class="text-slate-100 font-mono font-black text-[10px]">{$activeTournament.prize_1st || '1800 UC'}</span>
        </div>
        <div class="bg-slate-400/10 border border-slate-400/30 rounded py-1 px-1">
          <span class="text-slate-300 font-bold block">🥈 2-O'RIN</span>
          <span class="text-slate-100 font-mono font-black text-[10px]">{$activeTournament.prize_2nd || '660 UC'}</span>
        </div>
        <div class="bg-amber-700/10 border border-amber-700/30 rounded py-1 px-1">
          <span class="text-amber-500 font-bold block">🥉 3-O'RIN</span>
          <span class="text-slate-100 font-mono font-black text-[10px]">{$activeTournament.prize_3rd || '325 UC'}</span>
        </div>
      </div>
    </div>
  {:else}
    <div class="cyber-card px-3 py-2.5 border border-slate-700/60 bg-cyber-surface/60 shadow-sm chamfer-cut animate-fade-in flex items-center justify-between gap-2">
      <div class="flex items-center gap-2 min-w-0">
        <span class="text-base flex-shrink-0">⏸️</span>
        <div class="min-w-0">
          <span class="text-[10px] font-headline font-bold text-slate-300 block uppercase tracking-wider truncate">
            Musobaqalar Tanaffusda
          </span>
          <span class="text-[9px] font-telemetry text-slate-400 block truncate">
            Yangi musobaqa boshlanishini kuting!
          </span>
        </div>
      </div>
      <span class="px-2 py-0.5 rounded bg-slate-800 text-[8.5px] font-mono font-bold text-amber-400/90 border border-slate-700 flex-shrink-0">
        KUTILMOQDA
      </span>
    </div>
  {/if}

  <!-- 1. Header Status Bar with Real-Time Indicator & Manual Refresh Button -->
  <div class="flex items-center justify-between cyber-card px-3 py-2 border-2 {$activeLeaderboardMode === 'elo' ? 'border-cyber-cyan/50 shadow-[0_0_12px_rgba(0,240,255,0.2)]' : 'border-amber-500/40 shadow-[0_0_12px_rgba(255,184,0,0.15)]'} chamfer-cut">
    <div class="flex items-center gap-2 min-w-0">
      <span class="w-2.5 h-2.5 {$activeLeaderboardMode === 'elo' ? 'bg-cyan-400 shadow-[0_0_8px_rgba(0,240,255,0.9)]' : 'bg-amber-400 shadow-[0_0_8px_rgba(255,184,0,0.9)]'} rounded-full animate-pulse flex-shrink-0"></span>
      <div class="truncate">
        <span class="font-headline text-[11px] text-white uppercase font-black tracking-wider {$activeLeaderboardMode === 'elo' ? 'cyber-text-glow-cyan' : 'cyber-text-glow-gold'} block truncate">
          {$activeLeaderboardMode === 'elo' ? '1v1 TDM ARENA // GLOBAL ELO' : 'TOP COIN MINERS // TANGA REYTINGI'}
        </span>
      </div>
    </div>

    <div class="flex items-center gap-2 flex-shrink-0">
      <button
        type="button"
        on:click={handleManualRefresh}
        disabled={$isLoadingLeaderboard}
        class="flex items-center gap-1 px-2 py-0.5 rounded bg-slate-900/90 border border-slate-700 hover:border-amber-400 text-slate-300 hover:text-amber-300 text-[9.5px] font-mono font-bold transition-all active:scale-95 cursor-pointer disabled:opacity-50"
        title="Reytingni yangilash"
      >
        <span class="material-symbols-outlined text-[13px] {$isLoadingLeaderboard ? 'animate-spin text-amber-400' : 'text-slate-400'}">refresh</span>
        <span>{$isLoadingLeaderboard ? 'Yuklanmoqda...' : 'Yangilash'}</span>
      </button>

      <div class="flex items-center gap-1 text-slate-300 font-telemetry text-[10px]">
        <span class="material-symbols-outlined text-[14px] {$activeLeaderboardMode === 'elo' ? 'text-cyan-400' : 'text-amber-400'}">group</span>
        <span class="font-bold">{displayPlayers.length} {$t('participants_count') || 'ishtirokchi'}</span>
      </div>
    </div>
  </div>

  <!-- Dual Mode Selector: Coin Tycoons vs 1v1 Arena ELO -->
  <div class="grid grid-cols-2 gap-1.5 p-1 bg-cyber-void/80 border border-slate-700/80 rounded chamfer-cut-sm font-headline text-[10.5px] font-bold">
    <button
      type="button"
      on:click={() => switchMode('coins')}
      class="py-1.5 px-2 rounded-xs flex items-center justify-center gap-1.5 transition-all cursor-pointer {$activeLeaderboardMode === 'coins' ? 'bg-amber-500 text-slate-950 font-black shadow-[0_0_10px_rgba(255,184,0,0.4)]' : 'text-slate-400 hover:text-slate-200'}"
    >
      <span>🪙</span>
      <span>COIN MINERS</span>
    </button>
    <button
      type="button"
      on:click={() => switchMode('elo')}
      class="py-1.5 px-2 rounded-xs flex items-center justify-center gap-1.5 transition-all cursor-pointer {$activeLeaderboardMode === 'elo' ? 'bg-cyber-cyan text-slate-950 font-black shadow-[0_0_10px_rgba(0,240,255,0.4)]' : 'text-slate-400 hover:text-slate-200'}"
    >
      <span>⚔️</span>
      <span>1v1 ARENA ELO</span>
    </button>
  </div>

  {#if $activeLeaderboardMode === 'elo'}
    <!-- Weapon Sub-filter for Arena ELO -->
    <div class="flex items-center justify-center gap-2 py-1 px-2 bg-slate-900/60 border border-slate-800 rounded font-telemetry text-[9.5px]">
      <span class="text-slate-400 font-bold uppercase">Qurol:</span>
      <button
        type="button"
        on:click={() => switchWeapon('all')}
        class="px-2 py-0.5 rounded transition-all cursor-pointer {selectedWeapon === 'all' ? 'bg-cyan-500/20 text-cyan-300 font-bold border border-cyan-500/50' : 'text-slate-400 hover:text-slate-200'}"
      >
        UMUMIY
      </button>
      <button
        type="button"
        on:click={() => switchWeapon('m416')}
        class="px-2 py-0.5 rounded transition-all cursor-pointer {selectedWeapon === 'm416' ? 'bg-cyan-500/20 text-cyan-300 font-bold border border-cyan-500/50' : 'text-slate-400 hover:text-slate-200'}"
      >
        M416
      </button>
      <button
        type="button"
        on:click={() => switchWeapon('m24')}
        class="px-2 py-0.5 rounded transition-all cursor-pointer {selectedWeapon === 'm24' ? 'bg-cyan-500/20 text-cyan-300 font-bold border border-cyan-500/50' : 'text-slate-400 hover:text-slate-200'}"
      >
        M24
      </button>
    </div>
  {/if}

  <!-- Loading Skeleton State (Only shown if initial load has no cached players) -->
  {#if $isLoadingLeaderboard && displayPlayers.length === 0}
    <div class="space-y-2 animate-pulse my-2">
      <div class="grid grid-cols-3 gap-2 items-end h-36">
        <div class="h-28 bg-slate-800/60 rounded border border-slate-700/60"></div>
        <div class="h-36 bg-amber-950/40 rounded border border-amber-500/40"></div>
        <div class="h-24 bg-slate-800/60 rounded border border-slate-700/60"></div>
      </div>
      <div class="space-y-1.5 pt-2">
        {#each Array(5) as _}
          <div class="h-12 bg-slate-900/70 border border-slate-800 rounded"></div>
        {/each}
      </div>
    </div>
  {/if}

  <!-- Empty State (Only if completely loaded and 0 players) -->
  {#if !$isLoadingLeaderboard && displayPlayers.length === 0}
    <div class="cyber-card p-8 text-center flex flex-col items-center justify-center gap-3 border-2 border-amber-500/30 shadow-[0_0_15px_rgba(255,184,0,0.1)] chamfer-cut my-3 animate-fade-in">
      <div class="w-14 h-14 rounded-full bg-cyber-void border-2 border-amber-500/50 flex items-center justify-center shadow-[0_0_12px_rgba(255,184,0,0.2)]">
        <span class="material-symbols-outlined text-amber-400 text-3xl">toll</span>
      </div>
      <span class="font-headline text-sm font-black text-white uppercase tracking-wider cyber-text-glow-gold">
        REYTING JADVALI OCHIQ
      </span>
      <p class="font-telemetry text-xs text-slate-400 max-w-xs leading-relaxed">
        Hozircha reyting jadvalida tangalar qayd etilmagan. Oltin tangani bosing, missiyalarni bajaring va 1-o'rinni zabt eting!
      </p>
      <button
        type="button"
        on:click={handleManualRefresh}
        class="mt-2 px-4 py-1.5 rounded bg-amber-500 text-slate-950 font-headline text-xs font-black uppercase tracking-wider hover:bg-amber-400 cursor-pointer shadow-md"
      >
        QAYTA YUKLASH
      </button>
    </div>
  {/if}

  <!-- 2. TOP 3 PODIUM (Shown when 3+ players exist) -->
  {#if top1 && top2 && top3}
    <div class="pt-1 animate-fade-in w-full">
      <div class="grid grid-cols-3 gap-2 items-end w-full">
        <!-- Rank 2: Silver (Left) -->
        <div class="w-full min-w-0 flex flex-col items-center">
          <div class="flex items-center gap-1 mb-1 max-w-full overflow-hidden">
            <span class="font-telemetry text-[9px] text-cyber-cyan font-bold tracking-wider cyber-text-glow-cyan">#2</span>
            <span class="font-telemetry text-[9px] text-slate-300 font-bold uppercase truncate">{$t('rank_silver') || '2-O\'RIN'}</span>
          </div>
          <div class="w-full min-w-0 cyber-card-glow p-2 flex flex-col items-center relative border-2 border-cyber-cyan/70 shadow-[0_0_20px_rgba(0,240,255,0.35)] chamfer-cut text-center">
            <div class="absolute top-0 inset-x-0 h-[2px] bg-cyber-cyan shadow-[0_0_8px_#00f0ff]"></div>
            <div class="w-10 h-10 rounded-none bg-[#181f2c] overflow-hidden border-2 border-cyber-cyan my-1 chamfer-cut-sm shadow-[0_0_10px_rgba(0,240,255,0.4)] flex-shrink-0">
              <img src="{top2.avatar}" alt="{top2.in_game_name}" class="w-full h-full object-cover" loading="lazy" decoding="async" />
            </div>
            <div class="w-full min-w-0 px-0.5 text-center flex items-center justify-center gap-1">
              <span class="font-headline text-[10.5px] sm:text-[11px] text-white truncate font-bold block max-w-full">
                {formatUserName(top2.in_game_name || top2.username, $currentLang)}
              </span>
              {#if top2.is_current_user}
                <span class="bg-cyber-cyan text-black font-telemetry text-[7px] font-black px-1 rounded-xs uppercase shadow flex-shrink-0">
                  {$t('you_indicator') || 'SIZ'}
                </span>
              {/if}
            </div>
            <span class="font-telemetry text-[11px] text-cyber-cyan font-black mt-0.5 cyber-text-glow-cyan tracking-tight flex items-center gap-0.5">
              <span>{$activeLeaderboardMode === 'elo' ? '⚔️' : '🪙'}</span>
              <span>{$activeLeaderboardMode === 'elo' ? `${top2.score.toFixed(1)} PTS` : top2.coins.toLocaleString()}</span>
            </span>
            <div class="flex items-center justify-center gap-1 font-telemetry text-[8px] text-slate-300 uppercase mt-0.5 whitespace-nowrap max-w-full overflow-hidden">
              <span class="text-cyber-cyan font-bold">{$activeLeaderboardMode === 'elo' ? '1v1 MASTER' : 'FX COINS'}</span>
            </div>
          </div>
        </div>

        <!-- Rank 1: Gold (Center - Elevated) -->
        <div class="w-full min-w-0 flex flex-col items-center -mt-2.5 z-10">
          <div class="flex items-center gap-1 mb-1 max-w-full overflow-hidden">
            <span class="text-[14px] leading-none flex-shrink-0">👑</span>
            <span class="font-telemetry text-[10px] text-cyber-gold font-black uppercase tracking-wider cyber-text-glow-gold truncate">{$t('rank_gold') || '1-O\'RIN'}</span>
          </div>
          <div class="w-full min-w-0 cyber-card-gold p-2 sm:p-2.5 flex flex-col items-center relative border-2 border-cyber-gold shadow-[0_0_30px_rgba(255,184,0,0.5)] chamfer-cut text-center">
            <div class="absolute top-0 inset-x-0 h-[2px] bg-cyber-gold shadow-[0_0_12px_#ffb800]"></div>
            <div class="w-11 h-11 rounded-none bg-[#1c2434] overflow-hidden border-2 border-cyber-gold my-1 chamfer-cut-sm shadow-[0_0_15px_rgba(255,184,0,0.6)] flex-shrink-0">
              <img src="{top1.avatar}" alt="{top1.in_game_name}" class="w-full h-full object-cover" loading="lazy" decoding="async" />
            </div>
            <div class="w-full min-w-0 px-0.5 text-center flex items-center justify-center gap-1">
              <span class="font-headline text-[11px] sm:text-xs text-cyber-gold truncate font-black cyber-text-glow-gold block max-w-full">
                {formatUserName(top1.in_game_name || top1.username, $currentLang)}
              </span>
              {#if top1.is_current_user}
                <span class="bg-cyber-cyan text-black font-telemetry text-[7px] font-black px-1 rounded-xs uppercase shadow flex-shrink-0">
                  {$t('you_indicator') || 'SIZ'}
                </span>
              {/if}
            </div>
            <span class="font-telemetry text-[11px] sm:text-xs text-cyber-gold font-black mt-0.5 cyber-text-glow-gold tracking-tight flex items-center gap-0.5">
              <span>{$activeLeaderboardMode === 'elo' ? '⚔️' : '🪙'}</span>
              <span>{$activeLeaderboardMode === 'elo' ? `${top1.score.toFixed(1)} PTS` : top1.coins.toLocaleString()}</span>
            </span>
            <div class="flex items-center justify-center gap-1 font-telemetry text-[8px] text-slate-200 uppercase mt-0.5 whitespace-nowrap max-w-full overflow-hidden">
              <span class="text-amber-300 font-bold">{$activeLeaderboardMode === 'elo' ? 'ARENA CHAMPION' : 'FX TYCOON'}</span>
            </div>
          </div>
        </div>

        <!-- Rank 3: Bronze (Right) -->
        <div class="w-full min-w-0 flex flex-col items-center">
          <div class="flex items-center gap-1 mb-1 max-w-full overflow-hidden">
            <span class="font-telemetry text-[9px] text-amber-500 font-bold tracking-wider">#3</span>
            <span class="font-telemetry text-[9px] text-amber-500 font-bold uppercase truncate">{$t('rank_bronze') || '3-O\'RIN'}</span>
          </div>
          <div class="w-full min-w-0 cyber-card p-2 flex flex-col items-center relative border-2 border-amber-600 shadow-[0_0_20px_rgba(217,119,6,0.3)] chamfer-cut text-center">
            <div class="absolute top-0 inset-x-0 h-[2px] bg-amber-500 shadow-[0_0_8px_#f59e0b]"></div>
            <div class="w-10 h-10 rounded-none bg-[#181f2c] overflow-hidden border-2 border-amber-600 my-1 chamfer-cut-sm shadow-[0_0_10px_rgba(217,119,6,0.4)] flex-shrink-0">
              <img src="{top3.avatar}" alt="{top3.in_game_name}" class="w-full h-full object-cover" loading="lazy" decoding="async" />
            </div>
            <div class="w-full min-w-0 px-0.5 text-center flex items-center justify-center gap-1">
              <span class="font-headline text-[10.5px] sm:text-[11px] text-white truncate font-bold block max-w-full">
                {formatUserName(top3.in_game_name || top3.username, $currentLang)}
              </span>
              {#if top3.is_current_user}
                <span class="bg-cyber-cyan text-black font-telemetry text-[7px] font-black px-1 rounded-xs uppercase shadow flex-shrink-0">
                  {$t('you_indicator') || 'SIZ'}
                </span>
              {/if}
            </div>
            <span class="font-telemetry text-[11px] text-amber-400 font-bold mt-0.5 tracking-tight flex items-center gap-0.5">
              <span>{$activeLeaderboardMode === 'elo' ? '⚔️' : '🪙'}</span>
              <span>{$activeLeaderboardMode === 'elo' ? `${top3.score.toFixed(1)} PTS` : top3.coins.toLocaleString()}</span>
            </span>
            <div class="flex items-center justify-center gap-1 font-telemetry text-[8px] text-slate-300 uppercase mt-0.5 whitespace-nowrap max-w-full overflow-hidden">
              <span class="text-amber-400 font-bold">{$activeLeaderboardMode === 'elo' ? 'GLADIATOR' : 'FX COINS'}</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  {/if}

  <!-- 3. USER'S DEDICATED RANK POSITION (SHOWN AT TOP IF USER IS OUTSIDE TOP 20) -->
  {#if currentUserCard && currentUserCard.rank > 20}
    <div class="relative cyber-card-glow border-2 border-cyber-cyan p-3 flex items-center justify-between shadow-[0_0_20px_rgba(0,240,255,0.25)] animate-fade-in chamfer-cut">
      <div class="flex items-center gap-2.5 min-w-0">
        <!-- Rank Position Badge -->
        <div class="w-8 h-8 rounded-none cyber-card border-2 border-cyber-cyan text-cyber-cyan flex items-center justify-center font-black text-xs shadow-neon-cyan flex-shrink-0 chamfer-cut-sm cyber-text-glow-cyan">
          #{currentUserCard.rank}
        </div>

        <!-- User Profile Avatar -->
        <div class="w-10 h-10 rounded-none bg-[#1a2230] overflow-hidden border-2 border-cyber-cyan flex-shrink-0 chamfer-cut-sm shadow-[0_0_12px_rgba(0,240,255,0.4)]">
          <img src="{currentUserCard.avatar}" alt="User Avatar" class="w-full h-full object-cover" loading="lazy" decoding="async" />
        </div>

        <!-- User Credentials -->
        <div class="flex flex-col min-w-0">
          <div class="flex items-center gap-1.5">
            <span class="font-headline text-xs text-white font-bold truncate">
              {formatUserName(currentUserCard.in_game_name || currentUserCard.username, $currentLang)}
            </span>
            <span class="bg-cyber-cyan text-black font-telemetry text-[7px] font-black px-1 rounded-xs uppercase shadow">
              {$t('you_indicator') || 'SIZ'}
            </span>
          </div>
          <div class="flex items-center gap-1 font-telemetry text-[9px] text-slate-300 mt-0.5">
            <span class="text-amber-400 font-bold">FX ARENA OPERATOR</span>
          </div>
        </div>
      </div>

      <!-- Right Side: Coins -->
      <div class="flex flex-col items-end flex-shrink-0">
        <span class="font-telemetry text-xs font-black text-amber-400 tracking-wider cyber-text-glow-gold flex items-center gap-1">
          <span>🪙</span>
          <span>{currentUserCard.coins.toLocaleString()}</span>
        </span>
        <span class="font-telemetry text-[9px] text-cyber-cyan bg-cyan-950/40 border border-cyber-cyan/40 px-1.5 py-0.2 font-bold mt-0.5 chamfer-cut-sm">
          FX COINS
        </span>
      </div>
    </div>
  {/if}

  <!-- 4. LEADERBOARD TABLE -->
  {#if paginatedRestPlayers.length > 0}
  <div class="space-y-1.5 animate-fade-in">
    <!-- Table Column Headers -->
    <div class="flex items-center justify-between px-2 text-[10px] font-telemetry text-slate-400 uppercase font-bold tracking-wider">
      <span># {$t('player') || 'O\'YINCHI'}</span>
      <span>{$activeLeaderboardMode === 'elo' ? 'ARENA ELO (BALL)' : 'BALANS (FXC)'}</span>
    </div>

    <!-- Rows -->
    <div class="space-y-1">
      {#each paginatedRestPlayers as player (player.id)}
        <div 
          class="p-2 flex items-center justify-between border transition-all chamfer-cut-sm {player.is_current_user ? 'border-2 border-cyber-cyan bg-cyan-950/30 shadow-[0_0_12px_rgba(0,240,255,0.2)]' : 'border-slate-800/80 cyber-card hover:border-amber-500/40'}"
        >
          <div class="flex items-center gap-2.5 min-w-0">
            <!-- Rank Number -->
            <span class="font-telemetry text-xs font-bold w-5 text-center flex-shrink-0 {player.is_current_user ? 'text-cyber-cyan font-black' : 'text-slate-400'}">
              #{player.rank}
            </span>

            <!-- Compact Profile Avatar -->
            <div class="w-8 h-8 rounded-none bg-[#161d28] overflow-hidden flex-shrink-0 chamfer-cut-sm {player.is_current_user ? 'border-2 border-cyber-cyan shadow-[0_0_8px_rgba(0,240,255,0.3)]' : 'border border-slate-700'}">
              <img src="{player.avatar}" alt="{player.in_game_name}" class="w-full h-full object-cover" loading="lazy" decoding="async" />
            </div>

            <!-- Player Credentials -->
            <div class="flex flex-col min-w-0">
              <div class="flex items-center gap-1.5">
                <span class="font-headline text-[11px] font-bold truncate {player.is_current_user ? 'text-cyan-300 font-black' : 'text-white'}">
                  {formatUserName(player.in_game_name || player.username, $currentLang)}
                </span>
                {#if player.is_current_user}
                  <span class="bg-cyber-cyan text-black font-telemetry text-[7px] font-black px-1 rounded-xs uppercase shadow flex-shrink-0">
                    {$t('you_indicator') || 'SIZ'}
                  </span>
                {/if}
              </div>
              <span class="font-telemetry text-[8.5px] text-slate-500">
                #ID: {String(player.telegram_id || player.id).slice(-6)}
              </span>
            </div>
          </div>

          <!-- Right: Score (Coins or ELO) -->
          <div class="flex flex-col items-end flex-shrink-0">
            <span class="font-telemetry text-[11px] font-bold tracking-wide {player.is_current_user ? 'text-cyan-300 font-black cyber-text-glow-cyan' : ($activeLeaderboardMode === 'elo' ? 'text-cyan-200' : 'text-amber-300')} flex items-center gap-1">
              <span>{$activeLeaderboardMode === 'elo' ? '⚔️' : '🪙'}</span>
              <span>{$activeLeaderboardMode === 'elo' ? player.score.toFixed(1) : player.coins.toLocaleString()}</span>
            </span>
            <span class="font-telemetry text-[8px] text-slate-400 font-medium mt-0.5">
              {$activeLeaderboardMode === 'elo' ? 'PTS' : 'FXC'}
            </span>
          </div>
        </div>
      {/each}
    </div>

    <!-- 5. Pagination "Load More" Button -->
    {#if otherPlayersFromRank4.length > visibleCount}
      <div class="pt-2 pb-1 flex flex-col items-center gap-1 font-telemetry">
        <button 
          type="button" 
          on:click={handleLoadMore}
          class="w-full py-2 cyber-card hover:border-amber-500/50 text-slate-300 hover:text-white font-telemetry text-[11px] uppercase font-bold tracking-wider transition-all active:scale-[0.99] flex items-center justify-center gap-1.5 chamfer-cut-sm cursor-pointer"
        >
          <span>{$t('load_more_players') || 'YANA 100 TA O\'YINCHI KO\'RISH ▾'}</span>
          <span class="material-symbols-outlined text-[14px] text-slate-400">expand_more</span>
        </button>

        <span class="text-[9px] text-slate-500">
          1-{Math.min(otherPlayersFromRank4.length + 3, visibleCount + 3)} / {displayPlayers.length} {$t('showing_count_of') || 'ko\'rsatilmoqda'}
        </span>
      </div>
    {/if}
  </div>
  {/if}
</div>
