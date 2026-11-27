<script>
  import { onMount } from 'svelte';
  import { 
    tasksList, 
    filteredTasks, 
    tasksSummary, 
    activeCategory, 
    isLoadingTasks, 
    loadTasks, 
    openTaskModal,
    getTaskLocalizedTitle,
    getTaskLocalizedDesc
  } from '../stores/taskStore';
  import { currentUser } from '../stores/userStore';
  import { t, currentLang } from '../stores/i18nStore';
  import { playSfx , triggerHaptic } from '../stores/audioStore';
  import {
    activeMissionsSubTab,
    claimableReferralsCount,
    referralOverview,
    loadMyReferrals
  } from '../stores/referralStore';
  import TaskVerificationModal from './TaskVerificationModal.svelte';
  import ReferralView from './ReferralView.svelte';

  let lastLoadedTgId = null;
  let hasMounted = false;

  // Reactively fetch tasks whenever currentUser becomes available or changes (vital for iOS WebKit!)
  $: if ($currentUser?.telegram_id && $currentUser.telegram_id !== lastLoadedTgId) {
    lastLoadedTgId = $currentUser.telegram_id;
    loadTasks($currentUser.telegram_id);
    loadMyReferrals();
  }

  onMount(() => {
    if (!hasMounted) {
      hasMounted = true;
      if ($currentUser?.telegram_id) {
        lastLoadedTgId = $currentUser.telegram_id;
        loadTasks($currentUser.telegram_id);
      } else {
        loadTasks(null);
      }
      loadMyReferrals();
    }
  });

  function setSubTab(tab) {
    if ($activeMissionsSubTab !== tab) playSfx('tab_switch');
    activeMissionsSubTab.set(tab);
    triggerHaptic('light');
  }

  function handleManualRefresh() {
    playSfx('click_light');
    loadTasks($currentUser?.telegram_id, true);
    triggerHaptic('light');
  }

  function setCategory(cat) {
    if ($activeCategory !== cat) playSfx('tab_switch');
    activeCategory.set(cat);
    triggerHaptic('light');
  }

  function handleOpenTask(task) {
    playSfx('modal_open');
    openTaskModal(task);
  }

  function getPlatformColor(type) {
    switch (type) {
      case 'telegram': return '#00f0ff';
      case 'youtube': return '#ef4444';
      case 'instagram': return '#e1306c';
      case 'tiktok': return '#00f2fe';
      default: return '#fbbf24';
    }
  }

  function getBadgeColor(text) {
    if (text === 'OFFICIAL') return 'bg-cyan-500/20 text-cyan-300 border-cyan-500/50';
    if (text === 'HOT') return 'bg-rose-500/20 text-rose-300 border-rose-500/50';
    if (text === 'VIP') return 'bg-amber-500/20 text-amber-300 border-amber-500/50';
    return 'bg-purple-500/20 text-purple-300 border-purple-500/50';
  }
</script>

<div class="flex flex-col w-full gap-3 animate-fade-in text-left">
  <!-- 2 Tactical Sub-Tabs: Vazifalar | Do'stlar & Referal -->
  <div class="grid grid-cols-2 gap-2 p-1 bg-[#090e18] border border-slate-800 chamfer-cut-sm">
    <button
      type="button"
      on:click={() => setSubTab('tasks')}
      class="py-2 px-2 rounded font-headline text-[10.5px] font-black uppercase tracking-wider flex items-center justify-center gap-1.5 transition-all cursor-pointer {$activeMissionsSubTab === 'tasks' ? 'bg-cyber-cyan text-slate-950 shadow-[0_0_12px_rgba(0,240,255,0.35)]' : 'text-slate-400 hover:text-white'}"
    >
      <span class="material-symbols-outlined text-[15px]">task_alt</span>
      <span class="truncate">
        {$currentLang === 'ru' ? 'ЗАДАНИЯ' : $currentLang === 'en' ? 'MISSIONS' : 'VAZIFALAR'} ({$tasksSummary.completed}/{$tasksSummary.total})
      </span>
    </button>

    <button
      type="button"
      on:click={() => setSubTab('referrals')}
      class="relative py-2 px-2 rounded font-headline text-[10.5px] font-black uppercase tracking-wider flex items-center justify-center gap-1.5 transition-all cursor-pointer {$activeMissionsSubTab === 'referrals' ? 'bg-gradient-to-r from-amber-400 to-yellow-300 text-slate-950 shadow-[0_0_12px_rgba(251,191,36,0.4)]' : 'text-slate-400 hover:text-amber-300'}"
    >
      <span class="material-symbols-outlined text-[15px]">group_add</span>
      <span class="truncate">
        {$currentLang === 'ru' ? 'ДРУЗЬЯ & РЕФ' : $currentLang === 'en' ? 'FRIENDS & REF' : "DO'STLAR & REF"}
      </span>
      {#if $claimableReferralsCount > 0}
        <span class="px-1.5 py-0.2 rounded-full text-[8.5px] font-mono font-black bg-rose-500 text-white animate-pulse">
          {$claimableReferralsCount}
        </span>
      {:else if ($referralOverview?.referrals_count || 0) > 0}
        <span class="px-1.5 py-0.2 rounded-full text-[8.5px] font-mono font-black {$activeMissionsSubTab === 'referrals' ? 'bg-slate-950/20 text-slate-950' : 'bg-amber-500/20 text-amber-300'}">
          {$referralOverview.referrals_count}
        </span>
      {/if}
    </button>
  </div>

  {#if $activeMissionsSubTab === 'referrals'}
    <ReferralView />
  {:else}
  <!-- Compact Referral Promo Banner -->
  <button
    type="button"
    on:click={() => setSubTab('referrals')}
    class="w-full text-left p-2.5 bg-gradient-to-r from-amber-500/15 via-[#090e18] to-cyan-500/10 border border-amber-400/45 hover:border-amber-300 chamfer-cut-sm flex items-center justify-between gap-2 transition-all active:scale-[0.99] cursor-pointer"
  >
    <div class="flex items-center gap-2.5 min-w-0">
      <div class="w-8 h-8 rounded bg-amber-500/20 border border-amber-400/60 text-amber-300 flex items-center justify-center flex-shrink-0">
        <span class="material-symbols-outlined text-[18px]">group_add</span>
      </div>
      <div class="min-w-0">
        <div class="font-headline text-[11px] font-black uppercase text-amber-300 truncate">
          {$currentLang === 'ru' ? 'Пригласите друзей — получите FXC & Spin!' : $currentLang === 'en' ? 'Invite Friends — Earn FXC & Spins!' : "Do'stlarni taklif qiling — FXC & Spin yuting!"}
        </div>
        <div class="font-mono text-[9px] text-slate-300 truncate">
          {$currentLang === 'ru'
            ? `За каждого друга: +${Number($referralOverview?.current_rank?.per_invite_coins || 1000).toLocaleString()} FXC`
            : $currentLang === 'en'
              ? `Per friend: +${Number($referralOverview?.current_rank?.per_invite_coins || 1000).toLocaleString()} FXC`
              : `Har bir do'st uchun: +${Number($referralOverview?.current_rank?.per_invite_coins || 1000).toLocaleString()} FXC`}
        </div>
      </div>
    </div>
    <span class="material-symbols-outlined text-[18px] text-amber-300 flex-shrink-0">chevron_right</span>
  </button>

  <!-- Top Tactical Banner -->
  <div class="relative bg-[#090e18] border border-cyber-cyan/40 chamfer-cut p-3.5 shadow-[0_0_20px_rgba(0,240,255,0.12)] overflow-hidden">
    <div class="absolute -right-6 -bottom-6 w-28 h-28 bg-cyber-cyan/10 rounded-full blur-2xl pointer-events-none"></div>

    <div class="flex items-center justify-between pb-2.5 border-b border-slate-800">
      <div class="flex items-center gap-2">
        <div class="w-7 h-7 rounded bg-cyber-cyan/20 border border-cyber-cyan/50 text-cyber-cyan flex items-center justify-center">
          <span class="material-symbols-outlined text-[17px]">task_alt</span>
        </div>
        <div>
          <h2 class="font-headline text-xs font-black uppercase tracking-wider text-white">
            {$t('missions_title') || 'TAKTIK MISSIYALAR'}
          </h2>
          <span class="font-mono text-[9px] text-cyber-cyan font-bold tracking-wide">
            {$t('missions_subtitle') || 'Vazifalarni bajaring, tanga va spin yutib oling'}
          </span>
        </div>
      </div>

      <!-- Quick Progress Pill & Refresh button -->
      <div class="flex items-center gap-1.5">
        <button
          type="button"
          on:click={handleManualRefresh}
          class="w-6 h-6 rounded bg-slate-900 border border-slate-700 text-slate-400 hover:text-cyber-cyan flex items-center justify-center transition-all cursor-pointer"
          title="Vazifalarni yangilash"
        >
          <span class="material-symbols-outlined text-[14px] {$isLoadingTasks ? 'animate-spin text-cyber-cyan' : ''}">refresh</span>
        </button>
        <div class="flex items-center gap-1 font-mono text-[10px] bg-slate-900/90 px-2 py-0.5 rounded border border-slate-700">
          <span class="text-slate-400">{$t('done') || 'Bajarildi'}:</span>
          <strong class="text-cyber-cyan font-black">{$tasksSummary.completed} / {$tasksSummary.total}</strong>
        </div>
      </div>
    </div>

    <!-- Progress Bar -->
    <div class="mt-2.5 space-y-1">
      <div class="flex items-center justify-between font-mono text-[9px] text-slate-400">
        <span>{$t('overall_progress') || 'Umumiy jarayon'}</span>
        <span class="text-amber-400 font-bold">{$tasksSummary.percent}%</span>
      </div>
      <div class="w-full h-1.5 bg-slate-900 rounded-full overflow-hidden border border-slate-800">
        <div 
          class="h-full bg-gradient-to-r from-blue-500 via-cyan-400 to-amber-400 transition-all duration-500"
          style="width: {$tasksSummary.percent}%;"
        ></div>
      </div>
    </div>

    <!-- Rewards Pool Highlights -->
    <div class="mt-3 grid grid-cols-2 gap-2 pt-2 border-t border-slate-800/80 font-mono text-[10px]">
      <div class="flex items-center gap-1.5 bg-slate-900/60 p-1.5 rounded border border-slate-800">
        <span class="material-symbols-outlined text-cyber-cyan text-[14px]">toll</span>
        <span class="text-slate-400">{$t('missions_available') || 'Mavjud:'}</span>
        <strong class="text-cyber-cyan font-bold">+{$tasksSummary.availableCoins} FXC</strong>
      </div>
      <div class="flex items-center gap-1.5 bg-slate-900/60 p-1.5 rounded border border-slate-800">
        <span class="material-symbols-outlined text-amber-400 text-[14px]">casino</span>
        <span class="text-slate-400">{$t('missions_available') || 'Mavjud:'}</span>
        <strong class="text-amber-400 font-bold">+{$tasksSummary.availableSpins} SPIN</strong>
      </div>
    </div>
  </div>

  <!-- Filter Categories -->
  <div class="flex items-center gap-1.5 overflow-x-auto pb-1 text-[10px] font-mono no-scrollbar">
    <button 
      type="button"
      on:click={() => setCategory('all')}
      class="px-2.5 py-1 rounded font-bold uppercase tracking-wider transition-all cursor-pointer whitespace-nowrap {$activeCategory === 'all' ? 'bg-cyber-cyan text-slate-950 shadow-[0_0_8px_rgba(0,240,255,0.4)]' : 'bg-slate-900 text-slate-400 border border-slate-800 hover:text-white'}"
    >
      {$t('mission_filter_all') || 'Barchasi'} ({$tasksList.length})
    </button>
    <button 
      type="button"
      on:click={() => setCategory('telegram')}
      class="px-2.5 py-1 rounded font-bold uppercase tracking-wider transition-all cursor-pointer whitespace-nowrap {$activeCategory === 'telegram' ? 'bg-cyber-cyan text-slate-950 shadow-[0_0_8px_rgba(0,240,255,0.4)]' : 'bg-slate-900 text-slate-400 border border-slate-800 hover:text-white'}"
    >
      Telegram
    </button>
    <button 
      type="button"
      on:click={() => setCategory('youtube')}
      class="px-2.5 py-1 rounded font-bold uppercase tracking-wider transition-all cursor-pointer whitespace-nowrap {$activeCategory === 'youtube' ? 'bg-cyber-cyan text-slate-950 shadow-[0_0_8px_rgba(0,240,255,0.4)]' : 'bg-slate-900 text-slate-400 border border-slate-800 hover:text-white'}"
    >
      YouTube
    </button>
    <button 
      type="button"
      on:click={() => setCategory('social')}
      class="px-2.5 py-1 rounded font-bold uppercase tracking-wider transition-all cursor-pointer whitespace-nowrap {$activeCategory === 'social' ? 'bg-cyber-cyan text-slate-950 shadow-[0_0_8px_rgba(0,240,255,0.4)]' : 'bg-slate-900 text-slate-400 border border-slate-800 hover:text-white'}"
    >
      Instagram / TikTok
    </button>
  </div>

  <!-- Tasks List: Stale-While-Revalidate (iOS WebKit & Android Instant UI) -->
  {#if $isLoadingTasks && $tasksList.length === 0}
    <div class="py-12 flex flex-col items-center justify-center gap-2 text-cyber-cyan font-mono text-xs">
      <span class="material-symbols-outlined text-3xl animate-spin">refresh</span>
      <span>{$t('loading_missions') === 'loading_missions' ? 'Vazifalar yuklanmoqda...' : $t('loading_missions')}</span>
    </div>
  {:else if $filteredTasks.length === 0}
    <div class="py-12 flex flex-col items-center justify-center gap-2 text-slate-500 font-mono text-xs text-center p-4 bg-slate-950/40 rounded border border-slate-800">
      <span class="material-symbols-outlined text-3xl text-slate-600">task</span>
      <span>{$t('no_missions_available') === 'no_missions_available' ? "Ushbu bo'limda hozircha vazifalar mavjud emas." : $t('no_missions_available')}</span>
    </div>
  {:else}
    <div class="space-y-2.5">
      {#each $filteredTasks as task (task.id)}
        <div 
          class="relative p-3 bg-cyber-void/90 border chamfer-cut-sm transition-all {task.status === 'completed' ? 'border-slate-800/80 opacity-75' : 'border-cyber-cyan/35 hover:border-cyber-cyan/60 shadow-[0_0_12px_rgba(0,0,0,0.4)]'}"
        >
          <!-- Left color accent bar -->
          <div 
            class="absolute left-0 top-0 bottom-0 w-1"
            style="background: {task.status === 'completed' ? '#10b981' : getPlatformColor(task.task_type)};"
          ></div>

          <div class="flex items-start justify-between gap-2 pl-1.5">
            <!-- Icon & Details -->
            <div class="flex items-start gap-2.5 min-w-0">
              <div 
                class="w-9 h-9 rounded flex items-center justify-center flex-shrink-0 mt-0.5"
                style="background: {getPlatformColor(task.task_type)}18; border: 1px solid {getPlatformColor(task.task_type)}45; color: {getPlatformColor(task.task_type)};"
              >
                <span class="material-symbols-outlined text-[19px]">{task.icon}</span>
              </div>

              <div class="flex flex-col min-w-0">
                <div class="flex items-center gap-1.5 flex-wrap">
                  <h3 class="font-headline text-xs font-bold text-white truncate">
                    {getTaskLocalizedTitle(task, $currentLang)}
                  </h3>
                  {#if task.badge_text}
                    <span class="px-1 py-0.2 text-[7.5px] font-mono font-black uppercase rounded border {getBadgeColor(task.badge_text)}">
                      {task.badge_text}
                    </span>
                  {/if}
                </div>

                <p class="font-mono text-[9.5px] text-slate-400 line-clamp-1 mt-0.5">
                  {getTaskLocalizedDesc(task, $currentLang)}
                </p>

                <!-- Rewards Tag -->
                <div class="flex items-center gap-2 mt-1.5 font-mono text-[9px]">
                  <span class="text-cyber-cyan font-bold flex items-center gap-0.5">
                    <span class="material-symbols-outlined text-[11px]">toll</span>
                    +{task.reward_coins} FXC
                  </span>
                  {#if task.reward_spin_tickets > 0}
                    <span class="text-amber-400 font-bold flex items-center gap-0.5">
                      <span class="material-symbols-outlined text-[11px]">casino</span>
                      +{task.reward_spin_tickets} Spin
                    </span>
                  {/if}
                </div>
              </div>
            </div>

            <!-- Action Button -->
            <div class="flex-shrink-0 self-center">
              {#if task.status === 'completed'}
                <div class="flex items-center gap-1 text-[10px] font-mono text-emerald-400 bg-emerald-500/10 px-2 py-1 rounded border border-emerald-500/30">
                  <span class="material-symbols-outlined text-[13px]">check_circle</span>
                  <span>{$t('mission_completed_btn') || 'Bajarildi'}</span>
                </div>
              {:else if task.status === 'in_progress'}
                <button 
                  type="button"
                  on:click={() => handleOpenTask(task)}
                  class="px-2.5 py-1.5 bg-cyan-500/20 hover:bg-cyan-500/30 border border-cyber-cyan text-cyber-cyan font-mono text-[10px] font-black uppercase tracking-wider rounded flex items-center gap-1 animate-pulse cursor-pointer shadow-[0_0_8px_rgba(0,240,255,0.3)]"
                >
                  <span class="material-symbols-outlined text-[12px]">timer</span>
                  <span>{$t('mission_verify_btn') || 'Tekshirish'}</span>
                </button>
              {:else}
                <button 
                  type="button"
                  on:click={() => handleOpenTask(task)}
                  class="px-3 py-1.5 cyber-btn-primary text-white font-mono text-[10px] font-black uppercase tracking-wider rounded flex items-center gap-1 cursor-pointer shadow-[0_0_8px_rgba(0,240,255,0.3)]"
                >
                  <span>{$t('mission_start_btn') || 'Boshlash'}</span>
                  <span class="material-symbols-outlined text-[12px]">arrow_forward</span>
                </button>
              {/if}
            </div>
          </div>
        </div>
      {/each}
    </div>
  {/if}
  {/if}
</div>

<!-- Mission Verification Modal -->
<TaskVerificationModal />
