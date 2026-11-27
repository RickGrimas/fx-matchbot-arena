<script>
  import { t, formatUserName, currentLang } from '../stores/i18nStore';
  import { currentUser } from '../stores/userStore';
  import { isEditProfileOpen } from '../stores/navStore';
  import { playSfx, triggerHaptic } from '../stores/audioStore';
  import ProfileCardCollection from '../components/ProfileCardCollection.svelte';
  import { unlockedCardIds, TOTAL_CARDS } from '../stores/cardStore.js';
  import { coinsBalance, currentEnergy, maxEnergyStore } from '../stores/coinStore.js';

  let copySuccess = false;

  function copyPubgId() {
    const rawId = $currentUser?.pubg_id;
    const idToCopy = rawId != null ? String(rawId).trim() : '';
    if (idToCopy) {
      if (navigator && navigator.clipboard && typeof navigator.clipboard.writeText === 'function') {
        navigator.clipboard.writeText(idToCopy);
        copySuccess = true;
        playSfx('coin');
        triggerHaptic('success');
        setTimeout(() => { copySuccess = false; }, 2000);
      }
    } else {
      openEditModal();
    }
  }

  function openEditModal() {
    playSfx('modal_open');
    isEditProfileOpen.set(true);
    triggerHaptic('light');
  }

  $: userFpsStr = String($currentUser?.fps || $currentUser?.device || '90 FPS');
  $: unlockedCount = ($unlockedCardIds || []).length;
  $: coinCount = Number($coinsBalance ?? $currentUser?.coins ?? 0);
  $: lifetimeCoins = Number($currentUser?.lifetime_coins ?? coinCount ?? 0);
  $: bonusSpins = Number($currentUser?.bonus_spins ?? 0);
  $: maxEnergyVal = Number($maxEnergyStore ?? 3000);
  $: energyVal = Math.floor(Number($currentEnergy ?? $currentUser?.energy ?? maxEnergyVal));
  $: userBioStr = $currentUser?.bio != null ? String($currentUser.bio).trim() : '';
  $: userPubgIdStr = $currentUser?.pubg_id != null ? String($currentUser.pubg_id).trim() : '';
  $: userTgIdStr = $currentUser?.telegram_id != null ? String($currentUser.telegram_id) : '012345';
</script>

<div class="flex flex-col w-full px-grid-margin gap-3.5 pb-12 pt-2 max-w-md mx-auto">
  <!-- 1. ESPORTS OPERATOR PROFILE CARD -->
  <div class="flex flex-col cyber-card border-2 border-cyber-cyan/40 shadow-[0_0_16px_rgba(0,180,255,0.18)] overflow-hidden relative chamfer-cut">
    <!-- Top Cyber Accent Stripe -->
    <div class="h-1 w-full bg-gradient-to-r from-blue-600 via-cyber-cyan to-amber-400 shadow-[0_0_8px_#00f0ff]"></div>

    <div class="p-4 flex flex-col gap-3">
      <!-- Row 1: Left Avatar + Right (Name + ID on top, 4 micro-stats underneath) -->
      <div class="flex items-center gap-3">
        <!-- 1:1 Square Profile Avatar with FPS Badge -->
        <div class="relative flex-shrink-0">
          <button 
            type="button"
            on:click={openEditModal}
            class="relative block group cursor-pointer text-left focus:outline-none"
            title="Rasmni almashtirish / Tahrirlash"
          >
            <div class="w-20 h-20 sm:w-22 sm:h-22 bg-cyber-void overflow-hidden relative flex items-center justify-center chamfer-cut-sm border-2 border-cyan-400 shadow-[0_0_14px_rgba(0,240,255,0.35)]">
              {#if $currentUser?.avatar_url}
                <img src="{$currentUser.avatar_url}" alt="Profil rasmi" class="w-full h-full object-cover group-hover:scale-105 transition-transform duration-200" />
              {:else}
                <div class="w-full h-full flex flex-col items-center justify-center bg-gradient-to-br from-cyber-surface to-cyber-void text-slate-300">
                  <span class="font-headline text-2xl font-black tracking-wider text-cyber-cyan cyber-text-glow-cyan uppercase">
                    {$currentUser?.in_game_name ? String($currentUser.in_game_name).slice(0, 2).toUpperCase() : 'FX'}
                  </span>
                </div>
              {/if}
              <!-- Hover overlay icon -->
              <div class="absolute inset-0 bg-black/60 opacity-0 group-hover:opacity-100 transition-opacity flex items-center justify-center">
                <span class="material-symbols-outlined text-cyber-cyan text-[22px] drop-shadow">photo_camera</span>
              </div>
            </div>
          </button>

          <!-- Gaming FPS Badge on Avatar -->
          <div class="absolute -bottom-1 -right-1 bg-cyber-void/95 border border-cyber-cyan px-1.5 py-0.2 chamfer-cut-sm shadow-[0_0_8px_rgba(0,240,255,0.6)] z-10 flex items-center gap-0.5 pointer-events-none">
            <span class="material-symbols-outlined text-[10px] text-cyber-cyan">bolt</span>
            <span class="font-telemetry text-[9px] font-black text-cyber-cyan tracking-wider">
              {userFpsStr.replace('FPS', $t('fps_abbr') || 'FPS')}
            </span>
          </div>
        </div>

        <!-- Right: Name + ID on top, 4 micro-stats underneath -->
        <div class="flex-1 flex flex-col justify-between min-w-0">
          <!-- Name + ID -->
          <div class="flex items-baseline gap-1.5 min-w-0">
            <h1 class="font-headline text-base sm:text-lg text-white font-black tracking-wide truncate cyber-text-glow-cyan">
              {formatUserName($currentUser?.first_name || 'FX Arena Operator', $currentLang)}
            </h1>
            <span class="font-mono text-[9px] text-cyber-cyan/70 font-bold flex-shrink-0">
              #{userTgIdStr.slice(-6)}
            </span>
          </div>

          <!-- Micro-stats Deck: Tangalar | Kartalar | Spinlar | Energiya -->
          <div class="grid grid-cols-4 gap-1 text-center font-telemetry py-1.5 bg-cyber-void/90 px-1 mt-1.5 border border-cyber-cyan/30 chamfer-cut-sm shadow-inner">
            <!-- Tangalar -->
            <div class="flex flex-col items-center">
              <span class="text-xs font-black text-amber-400 cyber-text-glow-gold">
                {(coinCount || 0) > 99999 ? `${((coinCount || 0) / 1000).toFixed(1)}k` : (coinCount || 0).toLocaleString()}
              </span>
              <span class="text-[7px] text-slate-400 uppercase font-bold tracking-wider">FXC</span>
            </div>

            <!-- Kartalar -->
            <div class="flex flex-col items-center">
              <span class="text-xs font-black text-cyber-cyan cyber-text-glow-cyan">
                {unlockedCount || 0}/{TOTAL_CARDS || 25}
              </span>
              <span class="text-[7px] text-slate-400 uppercase font-bold tracking-wider">Karta</span>
            </div>

            <!-- Spinlar -->
            <div class="flex flex-col items-center">
              <span class="text-xs font-black text-purple-400">
                {bonusSpins || 0}
              </span>
              <span class="text-[7px] text-slate-400 uppercase font-bold tracking-wider">Spin</span>
            </div>

            <!-- Energiya -->
            <div class="flex flex-col items-center">
              <span class="text-xs font-black text-cyber-emerald cyber-text-glow-emerald">
                {energyVal || 0}
              </span>
              <span class="text-[7px] text-slate-400 uppercase font-bold tracking-wider">Quvvat</span>
            </div>
          </div>
        </div>
      </div>

      <!-- Row 2: Under Avatar -> Nickname + tiny PUBG ID with copy button -->
      <div class="flex items-center gap-2 pt-1 border-t border-cyber-cyan/25 flex-wrap">
        <span class="font-headline text-sm sm:text-base text-white font-bold tracking-wide">
          @{formatUserName($currentUser?.in_game_name || 'fx_player', $currentLang)}
        </span>

        <div class="inline-flex items-center gap-1 bg-cyber-void border border-cyber-cyan/40 px-1.5 py-0.5 font-telemetry text-[9px] chamfer-cut-sm">
          <span class="text-slate-400 font-bold uppercase">ID:</span>
          {#if userPubgIdStr}
            <span class="font-mono text-cyber-cyan font-bold">{userPubgIdStr}</span>
            <button 
              type="button" 
              on:click={copyPubgId} 
              class="text-slate-400 hover:text-cyber-cyan transition-colors ml-0.5 flex items-center" 
              title="PUBG ID nusxa olish"
              aria-label="PUBG ID nusxa olish"
            >
              <span class="material-symbols-outlined text-[13px]">{copySuccess ? 'check' : 'content_copy'}</span>
            </button>
          {:else}
            <button 
              type="button" 
              on:click={openEditModal}
              class="font-mono text-amber-300 font-bold underline hover:text-amber-200 transition-colors flex items-center gap-0.5"
            >
              <span>{$currentLang === 'ru' ? 'Не указан (+)' : 'Kiritilmagan (+)'}</span>
            </button>
          {/if}
        </div>
      </div>

      <!-- Row 3: Description / Bio -->
      {#if userBioStr.length > 0}
        <div class="bg-cyber-void/90 p-3 border-l-2 border-l-cyber-cyan border-y border-r border-cyber-cyan/25 text-slate-300 font-telemetry text-xs leading-relaxed chamfer-cut-sm shadow-inner">
          {userBioStr}
        </div>
      {/if}
    </div>
  </div>

  <!-- 2. Ekologik Ko'rsatkichlar Bento Grid -->
  <div class="flex flex-col gap-2.5">
    <div class="flex items-center justify-between px-1">
      <span class="font-headline text-xs text-white uppercase font-black tracking-wider cyber-text-glow-cyan">
        {$t('my_stats')}
      </span>
      <span class="font-telemetry text-[10px] text-cyan-300 bg-cyan-950/60 border border-cyan-500/50 px-2.5 py-0.5 font-black chamfer-cut-sm shadow-[0_0_8px_rgba(0,240,255,0.2)]">
        FX ARENA V2
      </span>
    </div>

    <div class="grid grid-cols-2 gap-2.5">
      <!-- Bento Card 1: FX Coins Balansi & Umrbod Natija -->
      <div class="cyber-card-gold p-3.5 flex flex-col justify-between border-2 border-cyber-gold shadow-[0_0_20px_rgba(255,184,0,0.2)] chamfer-cut">
        <div class="flex items-center justify-between">
          <span class="font-telemetry text-[10px] text-amber-200 uppercase font-bold flex items-center gap-1">
            <span>🪙</span>
            <span>MUSOBAQA BALANSI</span>
          </span>
          <span class="text-cyber-gold font-telemetry text-[10px] font-extrabold cyber-text-glow-gold">+TAP</span>
        </div>
        <div class="my-1.5">
          <div class="font-telemetry text-2xl font-black text-white cyber-text-glow-gold">
            {(coinCount || 0).toLocaleString()}
          </div>
          <div class="mt-1 flex items-center gap-1 text-[9px] text-amber-300 font-telemetry font-bold">
            <span class="material-symbols-outlined text-[12px] text-amber-400">military_tech</span>
            <span>Umumiy (Lifetime): <strong class="text-white">{(lifetimeCoins || 0).toLocaleString()}</strong> FXC</span>
          </div>
        </div>
        <span class="font-telemetry text-[8.5px] text-slate-400 uppercase font-semibold">
          Har musobaqada jamg'ariladi
        </span>
      </div>

      <!-- Bento Card 2: Kartalar To'plami -->
      <div class="cyber-card p-3.5 flex flex-col justify-between border-2 border-cyber-cyan/60 shadow-[0_0_20px_rgba(0,240,255,0.2)] chamfer-cut">
        <div class="flex items-center justify-between">
          <span class="font-telemetry text-[10px] text-slate-300 uppercase font-bold flex items-center gap-1">
            <span>🎴</span>
            <span>KOLLEKSIYA</span>
          </span>
          <span class="text-cyber-cyan font-telemetry text-[10px] font-extrabold cyber-text-glow-cyan">
            {Math.round(((unlockedCount || 0) / (TOTAL_CARDS || 25)) * 100)}%
          </span>
        </div>
        <div class="my-2">
          <div class="font-telemetry text-2xl font-black text-white cyber-text-glow-cyan">
            {unlockedCount || 0} / {TOTAL_CARDS || 25}
          </div>
          <div class="w-full h-2 bg-cyber-void mt-2 overflow-hidden chamfer-cut-sm border border-cyber-cyan/30">
            <div 
              class="h-full bg-cyber-cyan shadow-[0_0_10px_#00f0ff] transition-all duration-500"
              style="width: {Math.round(((unlockedCount || 0) / (TOTAL_CARDS || 25)) * 100)}%"
            ></div>
          </div>
        </div>
        <span class="font-telemetry text-[9px] text-slate-400 uppercase font-semibold">
          50,000 FXC Gran-Pri
        </span>
      </div>

      <!-- Bento Card 3: Omad Barabani -->
      <div class="cyber-card p-3.5 flex flex-col justify-between border-2 border-purple-500/60 shadow-[0_0_20px_rgba(168,85,247,0.2)] chamfer-cut">
        <div class="flex items-center justify-between">
          <span class="font-telemetry text-[10px] text-purple-200 uppercase font-bold flex items-center gap-1">
            <span>🎡</span>
            <span>SPINLAR</span>
          </span>
          <span class="material-symbols-outlined text-[18px] text-purple-400">casino</span>
        </div>
        <div class="my-2">
          <div class="font-telemetry text-2xl font-black text-purple-300">
            {bonusSpins || 0}
          </div>
          <span class="text-[10px] text-slate-300 block mt-1 font-telemetry">
            Bonus urinishlar
          </span>
        </div>
        <span class="font-telemetry text-[9px] text-purple-400 font-bold uppercase tracking-wider">
          Airdrop & 60 UC
        </span>
      </div>

      <!-- Bento Card 4: Tanga Quvvati / Energiya -->
      <div class="cyber-card-emerald p-3.5 flex flex-col justify-between border-2 border-cyber-emerald/60 shadow-[0_0_20px_rgba(0,255,157,0.2)] chamfer-cut">
        <div class="flex items-center justify-between">
          <span class="font-telemetry text-[10px] text-emerald-200 uppercase font-bold flex items-center gap-1">
            <span>🔋</span>
            <span>QUVVAT</span>
          </span>
          <span class="text-cyber-emerald font-telemetry text-[10px] font-extrabold cyber-text-glow-emerald">
            {Math.min(100, Math.round(((energyVal || 0) / (maxEnergyVal || 3000)) * 100))}%
          </span>
        </div>
        <div class="my-2">
          <div class="font-telemetry text-2xl font-black text-white cyber-text-glow-emerald">
            {energyVal || 0} <span class="text-xs text-slate-400 font-normal">/ {maxEnergyVal || 3000}</span>
          </div>
          <div class="w-full h-2 bg-cyber-void mt-2 overflow-hidden chamfer-cut-sm border border-cyber-emerald/30">
            <div 
              class="h-full bg-cyber-emerald shadow-[0_0_10px_#00ff9d] transition-all duration-500"
              style="width: {Math.min(100, Math.round(((energyVal || 0) / (maxEnergyVal || 3000)) * 100))}%"
            ></div>
          </div>
        </div>
        <span class="font-telemetry text-[9px] text-cyber-emerald font-semibold">
          Tiklanish: 6 soatda to'liq
        </span>
      </div>
    </div>
  </div>

  <!-- 3. Cards Collection ("Mening Kolleksiyam") -->
  <ProfileCardCollection />
</div>
