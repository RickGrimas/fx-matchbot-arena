<script>
  import { isSettingsOpen } from '../stores/navStore';
  import { currentLang, setLanguage, t, formatMatchDateTime } from '../stores/i18nStore';
  import { 
    notifications, 
    unreadCount, 
    markAsRead, 
    markAllAsRead, 
    clearNotifications,
    localizeNotification,
    notificationsEnabled,
    toggleNotifications
  } from '../stores/notificationStore';
  import { 
    userPerks, 
    activateShields, 
    deactivateShields, 
    activateBoosters, 
    deactivateBoosters, 
    activateVip, 
    useCoupon 
  } from '../stores/perksStore';
  import { spinHistory, REWARDS } from '../stores/spinStore';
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
    toggleAllAudio,
    startBgm,
    pauseBgm,
    playSfx,
    isHapticEnabled,
    toggleHaptics,
    triggerHaptic,
    testHapticPattern
  } from '../stores/audioStore';

  function getPrizeName(item, lang) {
    if (!item) return '';
    const rId = item.rewardId || (REWARDS && REWARDS.find(r => r.name === item.name || r.id === item.id)?.id);
    if (rId) {
      const key = `reward_${rId}_name`;
      const trans = $t(key);
      if (trans && trans !== key) return trans;
    }
    // Fallback dictionary by Uzbek reward name
    if (lang === 'ru') {
      const ruNames = {
        '60 UC Vauchyer': '60 UC Ваучер',
        '+1.0 Reyting Ball': '+1.0 Рейтинговый Балл',
        'Reyting Qalqoni': 'Щит Рейтинга',
        'Muzlik M416 Ramka': 'Рамка Ледник M416',
        'X3 Ball Bukeri': 'X3 Бустер Баллов',
        'X2 Ball Bukeri': 'X2 Бустер Баллов',
        '+0.5 Reyting Ball': '+0.5 Рейтинговый Балл',
        '30 UC Vauchyer': '30 UC Ваучер',
        "Titul: 'TDM Sniper'": "Титул: 'TDM Снайпер'",
        'VIP Match Chiptasi': 'VIP Билет на Матч',
        '+0.2 Bonus Ball': '+0.2 Бонусный Балл',
        'Classic Crate Kupon': 'Купон Classic Crate',
        'Premium Crate Kupon': 'Купон Premium Crate',
        'Avatar: Cyber Samurai': 'Аватар: Кибер Самурай',
        "+1 Qo'shimcha Urinish": '+1 Дополнительная Попытка',
        '+0.1 Tasalli Balli': '+0.1 Утешительный Балл',
        '+500 FX Tangasi': '+500 FX Монет',
        "Titul: 'TDM Gladiator'": "Титул: 'TDM Гладиатор'",
        "Secret Airdrop Sandig'i": "Секретный Ящик Аирдропа"
      };
      return ruNames[item.name] || item.name;
    }
    if (lang === 'en') {
      const enNames = {
        '60 UC Vauchyer': '60 UC Voucher',
        '+1.0 Reyting Ball': '+1.0 Rating PTS',
        'Reyting Qalqoni': 'Rating Shield',
        'Muzlik M416 Ramka': 'Glacier M416 Frame',
        'X3 Ball Bukeri': 'X3 PTS Booster',
        'X2 Ball Bukeri': 'X2 PTS Booster',
        '+0.5 Reyting Ball': '+0.5 Rating PTS',
        '30 UC Vauchyer': '30 UC Voucher',
        "Titul: 'TDM Sniper'": "Title: 'TDM Sniper'",
        'VIP Match Chiptasi': 'VIP Match Ticket',
        '+0.2 Bonus Ball': '+0.2 Bonus PTS',
        'Classic Crate Kupon': 'Classic Crate Coupon',
        'Premium Crate Kupon': 'Premium Crate Coupon',
        'Avatar: Cyber Samurai': 'Avatar: Cyber Samurai',
        "+1 Qo'shimcha Urinish": '+1 Extra Attempt',
        '+0.1 Tasalli Balli': '+0.1 Consolation PTS',
        '+500 FX Tangasi': '+500 FX Coins',
        "Titul: 'TDM Gladiator'": "Title: 'TDM Gladiator'",
        "Secret Airdrop Sandig'i": "Secret Airdrop Crate"
      };
      return enNames[item.name] || item.name;
    }
    return item.name;
  }

  function getPrizeStatus(statusStr, lang) {
    if (!statusStr) return lang === 'ru' ? 'Получено' : (lang === 'en' ? 'Claimed' : 'Yutib olindi');
    if (lang === 'ru') {
      if (statusStr.includes('Hisobga')) return 'Зачислено';
      if (statusStr.includes('Faol')) return 'Активировано';
      if (statusStr.includes('Kupon')) return 'Купон выдан';
      if (statusStr.includes('Zahirada')) return 'В запасе';
      if (statusStr.includes("O'rnatilgan") || statusStr.includes("Ornatilgan")) return 'Установлено';
      if (statusStr.includes('Moderator')) return 'На проверке';
      return 'Получено';
    }
    if (lang === 'en') {
      if (statusStr.includes('Hisobga')) return 'Credited';
      if (statusStr.includes('Faol')) return 'Activated';
      if (statusStr.includes('Kupon')) return 'Coupon issued';
      if (statusStr.includes('Zahirada')) return 'In Stock';
      if (statusStr.includes("O'rnatilgan") || statusStr.includes("Ornatilgan")) return 'Equipped';
      if (statusStr.includes('Moderator')) return 'In Review';
      return 'Claimed';
    }
    return statusStr;
  }

  let activeModalTab = 'settings'; // 'settings' | 'perks' | 'notifications'
  let notifFilter = 'all'; // 'all' | 'matches' | 'system'
  let perksSubTab = 'inventory'; // 'inventory' | 'active' | 'history'

  // Activation selection counts
  let shieldSelectCount = 1;
  let boosterSelectCount = 1;
  let vipSelectCount = 1;

  // Visual feedback notification
  let activationFeedback = '';
  let activationFeedbackType = 'success'; // 'success' | 'info'

  function showFeedback(msg, type = 'success') {
    activationFeedback = msg;
    activationFeedbackType = type;
    triggerHaptic(type === 'info' ? 'light' : 'success');
    setTimeout(() => { activationFeedback = ''; }, 3500);
  }

  function close() {
    playSfx('modal_close');
    isSettingsOpen.set(false);
  }

  function setModalTab(tab) {
    if (activeModalTab !== tab) {
      playSfx('tab_switch');
      triggerHaptic('light');
    }
    activeModalTab = tab;
  }

  function handleToggleNotif() {
    const next = !$notificationsEnabled;
    toggleNotifications(next);
    playSfx(next ? 'toggle_on' : 'toggle_off');
    triggerHaptic(next ? 'medium' : 'light');
    showFeedback(
      next 
        ? ($currentLang === 'ru' ? 'Уведомления включены' : 'Bildirishnomalar yoqildi')
        : ($currentLang === 'ru' ? 'Уведомления отключены' : 'Bildirishnomalar o\'chirildi'),
      'info'
    );
  }

  function handleToggleHaptics() {
    const next = toggleHaptics();
    playSfx(next ? 'toggle_on' : 'toggle_off');
    if (next) {
      triggerHaptic('medium');
    }
    showFeedback(
      next 
        ? ($currentLang === 'ru' ? 'Вибрация включена' : $currentLang === 'en' ? 'Haptics enabled' : 'Tebranish yoqildi')
        : ($currentLang === 'ru' ? 'Вибрация отключена' : $currentLang === 'en' ? 'Haptics disabled' : "Tebranish o'chirildi"),
      'info'
    );
  }

  function testHapticStyle(type = 'medium') {
    playSfx('ui_tap');
    triggerHaptic(type);
    showFeedback(
      $currentLang === 'ru' ? `Тест вибрации: ${type}` : $currentLang === 'en' ? `Haptic test: ${type}` : `Tebranish testi: ${type}`,
      'info'
    );
  }

  function testHaptic(type) {
    triggerHaptic(type === 'impact' ? 'heavy' : 'success');
  }

  $: totalInventoryCount = ($userPerks?.inventoryShields || 0) + 
                           ($userPerks?.inventoryBoosters || 0) + 
                           ($userPerks?.inventoryVips || 0) + 
                           ($userPerks?.inventoryCoupons || 0);

  $: totalActiveCount = ($userPerks?.shields || 0) + 
                        ($userPerks?.boosters || 0) + 
                        ($userPerks?.activeVip || 0);

  // Auto-clamp select counts
  $: if (shieldSelectCount > ($userPerks?.inventoryShields || 0)) {
    shieldSelectCount = Math.max(1, $userPerks?.inventoryShields || 1);
  }
  $: if (boosterSelectCount > ($userPerks?.inventoryBoosters || 0)) {
    boosterSelectCount = Math.max(1, $userPerks?.inventoryBoosters || 1);
  }
  $: if (vipSelectCount > ($userPerks?.inventoryVips || 0)) {
    vipSelectCount = Math.max(1, $userPerks?.inventoryVips || 1);
  }

  function handleActivateShields() {
    const qty = Math.min(shieldSelectCount, $userPerks?.inventoryShields || 0);
    if (qty > 0) {
      activateShields(qty);
      showFeedback(`✅ ${qty} ta Reyting Qalqoni faollashtirildi! Duelda mag'lubiyat bo'lganda reytingingizni himoya qiladi.`);
    }
  }

  function handleDeactivateShield() {
    if (($userPerks?.shields || 0) > 0) {
      deactivateShields(1);
      showFeedback(`↩️ 1 ta Reyting Qalqoni zahiraga qaytarildi.`, 'info');
    }
  }

  function handleActivateBoosters() {
    const qty = Math.min(boosterSelectCount, $userPerks?.inventoryBoosters || 0);
    if (qty > 0) {
      activateBoosters(qty);
      showFeedback(`✅ ${qty} ta X2 Ball Bukeri faollashtirildi! Keyingi g'alabada x2 ball beradi.`);
    }
  }

  function handleDeactivateBooster() {
    if (($userPerks?.boosters || 0) > 0) {
      deactivateBoosters(1);
      showFeedback(`↩️ 1 ta X2 Ball Bukeri zahiraga qaytarildi.`, 'info');
    }
  }

  function handleActivateVip() {
    const qty = Math.min(vipSelectCount, $userPerks?.inventoryVips || 0);
    if (qty > 0) {
      activateVip(qty);
      showFeedback(`✅ ${qty} ta VIP Match navbati faollashtirildi!`);
    }
  }

  function handleUseCoupon() {
    if (($userPerks?.inventoryCoupons || 0) > 0) {
      useCoupon(1);
      showFeedback(`🎁 Classic Crate kupon kodi faollashtirildi: FX-PUBG-${Math.floor(1000 + Math.random() * 9000)}`);
    }
  }

  $: filteredNotifications = $notifications.filter(n => {
    if (notifFilter === 'rewards') {
      return n.type === 'victory' || n.type === 'reward' || 
             (n.title && (n.title.includes('🎁') || n.title.includes('🃏') || n.title.includes('🎯') || n.title.includes('🪙') || n.title.includes('Sovrin')));
    }
    if (notifFilter === 'system') return n.type === 'system' && !n.title?.includes('🎁');
    return true;
  });
</script>

{#if $isSettingsOpen}
  <div class="fixed inset-0 z-50 flex items-center justify-center p-3 sm:p-4 bg-cyber-void/85 backdrop-blur-md animate-fade-in">
    <div class="relative w-full max-w-sm cyber-card-glow shadow-neon-card p-4 sm:p-5 overflow-hidden border border-cyber-cyan/40 max-h-[92vh] flex flex-col">
      <!-- Top Tactical Header -->
      <div class="flex items-center justify-between pb-3 mb-3 border-b border-cyber-cyan/30 flex-shrink-0">
        <div class="flex items-center gap-2">
          <span class="text-xl">
            {activeModalTab === 'settings' ? '⚙️' : activeModalTab === 'perks' ? '🎁' : '🔔'}
          </span>
          <span class="font-headline text-sm uppercase tracking-wider text-white font-black cyber-text-glow-cyan">
            {activeModalTab === 'settings' ? `${$t('settings').toUpperCase()} // SYSTEM` : activeModalTab === 'perks' ? `${$t('rewards_tab').toUpperCase()} // SYSTEM` : `${$t('notifications_tab').toUpperCase()} // SYSTEM`}
          </span>
        </div>
        <button 
          class="w-8 h-8 flex items-center justify-center bg-cyber-void border border-slate-700 hover:border-cyber-red text-slate-300 hover:text-cyber-red transition-colors chamfer-cut-sm"
          on:click={close}
          type="button"
          title="{$t('close')}"
        >
          <span class="material-symbols-outlined text-[18px]">close</span>
        </button>
      </div>

      <!-- Navigation Tabs: Sozlamalar vs Sovg'alar vs Xabarlar -->
      <div class="grid grid-cols-3 gap-1 p-1 bg-cyber-void/90 border border-slate-800 chamfer-cut-sm mb-3 flex-shrink-0 text-[10px]">
        <button 
          type="button"
          on:click={() => setModalTab('settings')}
          class="py-1.5 text-center font-headline uppercase font-black transition-all chamfer-cut-sm flex items-center justify-center gap-1 {activeModalTab === 'settings' ? 'cyber-btn-cyan text-slate-950 font-black shadow-sm' : 'text-slate-400 hover:text-white'}"
        >
          <span>⚙️</span>
          <span>{$t('settings_tab')}</span>
        </button>

        <button 
          type="button"
          on:click={() => setModalTab('perks')}
          class="relative py-1.5 text-center font-headline uppercase font-black transition-all chamfer-cut-sm flex items-center justify-center gap-1 {activeModalTab === 'perks' ? 'cyber-btn-cyan text-slate-950 font-black shadow-sm' : 'text-slate-400 hover:text-white'}"
        >
          <span>🎁</span>
          <span>{$t('rewards_tab')}</span>
          {#if totalInventoryCount > 0}
            <span class="w-1.5 h-1.5 bg-amber-400 rounded-full inline-block animate-pulse"></span>
          {/if}
        </button>

        <button 
          type="button"
          on:click={() => setModalTab('notifications')}
          class="relative py-1.5 text-center font-headline uppercase font-black transition-all chamfer-cut-sm flex items-center justify-center gap-1 {activeModalTab === 'notifications' ? 'cyber-btn-cyan text-slate-950 font-black shadow-sm' : 'text-slate-400 hover:text-white'}"
        >
          <span>🔔</span>
          <span>{$t('notifications_tab')}</span>
          {#if $unreadCount > 0}
            <span class="px-1.5 py-0.2 bg-cyber-red text-white text-[9px] font-black rounded-full shadow-[0_0_6px_#ff0055] animate-pulse">
              {$unreadCount}
            </span>
          {/if}
        </button>
      </div>

      <!-- Scrollable Tab Content Body -->
      <div class="overflow-y-auto flex-1 pr-0.5 space-y-3">
        {#if activeModalTab === 'settings'}
          <!-- Quick Banner to Perks & Inventory -->
          <button 
            type="button" 
            on:click={() => activeModalTab = 'perks'}
            class="w-full bg-gradient-to-r from-amber-500/15 via-yellow-500/10 to-amber-500/15 border border-amber-500/40 hover:border-amber-400 p-2.5 flex items-center justify-between chamfer-cut-sm transition-all text-left shadow-sm active:scale-[0.99]"
          >
            <div class="flex items-center gap-2.5">
              <div class="w-8 h-8 rounded bg-amber-500/20 border border-amber-400 flex items-center justify-center text-amber-300">
                <span class="material-symbols-outlined text-[18px]">inventory_2</span>
              </div>
              <div>
                <span class="font-headline text-[11px] font-bold text-white block uppercase tracking-wide">
                  {$t('inventory_quick_banner')}
                </span>
                <span class="font-mono text-[9px] text-amber-300 block">
                  {totalInventoryCount} {$t('in_stock_suffix')} • {totalActiveCount} {$t('active_perks_suffix')}
                </span>
              </div>
            </div>
            <span class="material-symbols-outlined text-amber-400 text-[18px]">chevron_right</span>
          </button>

          <!-- 1. Language Selector (UZ / RU / EN) -->
          <div class="bg-cyber-void/90 border border-slate-800 p-3 space-y-2 chamfer-cut-sm">
            <span class="font-mono text-[11px] text-white uppercase font-bold block">
              {$t('language')}
            </span>
            <div class="grid grid-cols-3 gap-1.5">
              <button 
                class="py-2 text-center font-mono text-[11px] uppercase transition-all chamfer-cut-sm {$currentLang === 'uz' ? 'cyber-btn-primary text-white font-black shadow-[0_0_10px_rgba(56,189,248,0.4)] border border-cyan-400' : 'bg-cyber-void border border-slate-800 text-slate-400 hover:text-white'}"
                on:click={() => { playSfx('tap'); setLanguage('uz'); }}
                type="button"
              >
                🇺🇿 O'ZBEK
              </button>
              <button 
                class="py-2 text-center font-mono text-[11px] uppercase transition-all chamfer-cut-sm {$currentLang === 'ru' ? 'cyber-btn-primary text-white font-black shadow-[0_0_10px_rgba(56,189,248,0.4)] border border-cyan-400' : 'bg-cyber-void border border-slate-800 text-slate-400 hover:text-white'}"
                on:click={() => { playSfx('tap'); setLanguage('ru'); }}
                type="button"
              >
                🇷🇺 РУССКИЙ
              </button>
              <button 
                class="py-2 text-center font-mono text-[11px] uppercase transition-all chamfer-cut-sm {$currentLang === 'en' ? 'cyber-btn-primary text-white font-black shadow-[0_0_10px_rgba(56,189,248,0.4)] border border-cyan-400' : 'bg-cyber-void border border-slate-800 text-slate-400 hover:text-white'}"
                on:click={() => { playSfx('tap'); setLanguage('en'); }}
                type="button"
              >
                🇬🇧 ENGLISH
              </button>
            </div>
          </div>

          <!-- NOTIFICATIONS SETTINGS -->
          <div class="bg-cyber-void/90 border border-slate-800 p-3 flex items-center justify-between chamfer-cut-sm">
            <div class="flex items-center gap-2.5">
              <span class="text-base select-none">🔔</span>
              <div class="flex flex-col">
                <div class="flex items-center gap-1.5">
                  <span class="font-mono text-[11px] text-white uppercase font-bold">
                    {$currentLang === 'ru' ? 'Уведомления' : $currentLang === 'en' ? 'Notifications' : 'Bildirishnomalar'}
                  </span>
                  <span class="text-[7.5px] font-mono px-1 py-0.2 rounded font-bold {$notificationsEnabled ? 'bg-cyber-emerald/20 text-cyber-emerald border border-cyber-emerald/50' : 'bg-slate-800 text-slate-400 border border-slate-700'}">
                    {$notificationsEnabled ? 'ON' : 'OFF'}
                  </span>
                </div>
                <span class="font-telemetry text-[10px] text-slate-400">
                  {$currentLang === 'ru' ? 'Системные оповещения и уведомления о матчах' : 'Tizim va match bildirishnomalari'}
                </span>
              </div>
            </div>

            <button 
              type="button"
              on:click={handleToggleNotif}
              class="relative w-9 h-5 rounded-full transition-all p-0.5 border flex-shrink-0 {$notificationsEnabled ? 'bg-cyber-emerald/30 border-cyber-emerald shadow-[0_0_8px_rgba(0,255,157,0.4)]' : 'bg-slate-800 border-slate-700'}"
              title={$notificationsEnabled ? 'Yoqilgan' : "O'chirilgan"}
            >
              <span class="block w-3.5 h-3.5 rounded-full transition-transform {$notificationsEnabled ? 'bg-cyber-emerald translate-x-4 shadow-[0_0_6px_rgba(0,255,157,0.8)]' : 'bg-slate-400 translate-x-0'}"></span>
            </button>
          </div>

          <!-- TACTICAL AUDIO & MUSIC SETTINGS -->
          <div class="bg-cyber-void/90 border border-cyber-cyan/30 p-3 space-y-3.5 chamfer-cut-sm shadow-[0_0_15px_rgba(0,240,255,0.08)]">
            <!-- Header bar with Master toggle -->
            <div class="flex items-center justify-between border-b border-slate-800 pb-2">
              <div class="flex items-center gap-2">
                <span class="w-2 h-2 rounded-full {$isBgmMuted && $isAudioMuted ? 'bg-cyber-red animate-none' : 'bg-cyber-cyan animate-pulse shadow-[0_0_8px_#00f0ff]'}"></span>
                <span class="font-mono text-[11px] text-white uppercase font-black tracking-wider">
                  {$t('quick_audio_title') || 'TAKTIK OVOZ BOSHQARUVI'}
                </span>
              </div>
              <button 
                class="px-2 py-1 bg-cyber-void border text-[9px] font-mono uppercase transition-all chamfer-cut-sm flex items-center gap-1.5 {$isBgmMuted && $isAudioMuted ? 'border-cyber-red text-cyber-red shadow-[0_0_6px_rgba(255,0,85,0.3)]' : 'border-slate-700 hover:border-cyber-cyan/60 text-slate-300'}"
                on:click={toggleAllAudio}
                type="button"
                title="Barcha audio va musiqani o'chirish / yoqish"
              >
                <span>{$isBgmMuted && $isAudioMuted ? '🔇' : '🔊'}</span>
                <span>{$isBgmMuted && $isAudioMuted ? ($t('unmute_all') || 'Hammasini Yoqish') : ($t('mute_all') || "Hammasini O'chirish")}</span>
              </button>
            </div>

            <!-- 1. PUBG Classic BGM Background Music Card -->
            <div class="bg-black/40 border border-cyber-yellow/20 p-2.5 rounded space-y-2">
              <div class="flex items-center justify-between">
                <div class="flex items-center gap-2">
                  <div class="w-7 h-7 rounded bg-cyber-yellow/10 border border-cyber-yellow/40 flex items-center justify-center text-cyber-yellow text-xs">
                    🎵
                  </div>
                  <div class="flex flex-col">
                    <div class="flex items-center gap-1.5">
                      <span class="font-mono text-[11px] text-cyber-yellow font-bold uppercase">
                        {$t('bgm_title') || 'PUBG Classic Saundtrek'}
                      </span>
                      {#if $isBgmPlaying && !$isBgmMuted}
                        <span class="inline-flex items-end gap-0.5 h-3 ml-1">
                          <span class="w-0.5 bg-cyber-yellow animate-pulse h-2"></span>
                          <span class="w-0.5 bg-cyber-yellow animate-pulse h-3 [animation-delay:0.2s]"></span>
                          <span class="w-0.5 bg-cyber-yellow animate-pulse h-1.5 [animation-delay:0.4s]"></span>
                          <span class="w-0.5 bg-cyber-yellow animate-pulse h-2.5 [animation-delay:0.1s]"></span>
                        </span>
                      {/if}
                    </div>
                    <span class="font-telemetry text-[9px] text-slate-400">
                      {$t('bgm_desc') || 'PUBG Mobile rasmiy klassik fon musiqasi'}
                    </span>
                  </div>
                </div>

                <!-- BGM Mute/Unmute Button -->
                <button 
                  class="px-2 py-1 bg-cyber-void border chamfer-cut-sm font-mono text-[9px] uppercase transition-all flex items-center gap-1 {$isBgmMuted ? 'border-slate-800 text-slate-500' : 'border-cyber-yellow text-cyber-yellow shadow-[0_0_8px_rgba(255,184,0,0.3)]'}"
                  on:click={toggleBgmMute}
                  type="button"
                >
                  <span>{$isBgmMuted ? '🔇' : '🔊'}</span>
                  <span>{$isBgmMuted ? ($t('sound_mute_on') || "O'chiq") : ($t('sound_mute_off') || "Yoqiq")}</span>
                </button>
              </div>

              <!-- BGM Volume Slider & Presets -->
              <div class="space-y-1.5 pt-1">
                <div class="flex items-center justify-between text-[10px] font-telemetry">
                  <span class="text-slate-400">{$t('bgm_volume') || 'Musiqa Balandligi'}:</span>
                  <span class="font-mono font-bold text-cyber-yellow">{Math.round($bgmVolume * 100)}%</span>
                </div>
                <div class="flex items-center gap-2">
                  <button 
                    type="button" 
                    class="text-xs text-slate-400 hover:text-white"
                    on:click={() => setBgmVolume(Math.max(0, $bgmVolume - 0.1))}
                    title="Pasaytirish"
                  >🔉</button>
                  <input 
                    type="range" 
                    min="0" 
                    max="1" 
                    step="0.05" 
                    value={$bgmVolume} 
                    on:input={(e) => setBgmVolume(parseFloat(e.target.value))}
                    class="w-full accent-cyber-yellow h-1.5 bg-slate-800 rounded-lg cursor-pointer"
                  />
                  <button 
                    type="button" 
                    class="text-xs text-slate-400 hover:text-white"
                    on:click={() => setBgmVolume(Math.min(1, $bgmVolume + 0.1))}
                    title="Ko'tarish"
                  >🔊</button>
                </div>
                <!-- Volume presets & Play/Pause -->
                <div class="flex items-center justify-between gap-1 pt-0.5">
                  <button 
                    type="button"
                    class="flex-1 py-0.5 bg-slate-900 hover:bg-slate-800 text-[8px] font-mono text-slate-400 hover:text-cyber-yellow rounded border border-slate-800 transition-colors"
                    on:click={() => setBgmVolume(0)}
                  >0%</button>
                  <button 
                    type="button"
                    class="flex-1 py-0.5 bg-slate-900 hover:bg-slate-800 text-[8px] font-mono text-slate-400 hover:text-cyber-yellow rounded border border-slate-800 transition-colors"
                    on:click={() => setBgmVolume(0.25)}
                  >25%</button>
                  <button 
                    type="button"
                    class="flex-1 py-0.5 bg-slate-900 hover:bg-slate-800 text-[8px] font-mono text-slate-400 hover:text-cyber-yellow rounded border border-slate-800 transition-colors"
                    on:click={() => setBgmVolume(0.50)}
                  >50%</button>
                  <button 
                    type="button"
                    class="flex-1 py-0.5 bg-slate-900 hover:bg-slate-800 text-[8px] font-mono text-slate-400 hover:text-cyber-yellow rounded border border-slate-800 transition-colors"
                    on:click={() => setBgmVolume(1.0)}
                  >100%</button>
                  {#if $isBgmPlaying && !$isBgmMuted}
                    <button 
                      type="button"
                      class="px-2 py-0.5 bg-cyber-void border border-cyber-yellow/40 hover:border-cyber-yellow text-[8px] font-mono text-cyber-yellow rounded transition-colors"
                      on:click={pauseBgm}
                    >⏸ PAUZA</button>
                  {:else}
                    <button 
                      type="button"
                      class="px-2 py-0.5 bg-cyber-void border border-cyber-emerald/50 hover:border-cyber-emerald text-[8px] font-mono text-cyber-emerald rounded transition-colors"
                      on:click={startBgm}
                    >▶ IJRO</button>
                  {/if}
                </div>
              </div>
            </div>

            <!-- 2. Tactical SFX Card -->
            <div class="bg-black/40 border border-cyber-cyan/20 p-2.5 rounded space-y-2">
              <div class="flex items-center justify-between">
                <div class="flex items-center gap-2">
                  <div class="w-7 h-7 rounded bg-cyber-cyan/10 border border-cyber-cyan/40 flex items-center justify-center text-cyber-cyan text-xs">
                    ⚡
                  </div>
                  <div class="flex flex-col">
                    <span class="font-mono text-[11px] text-cyber-cyan font-bold uppercase">
                      {$t('sfx_title') || 'Ovoz Effektlari (SFX)'}
                    </span>
                    <span class="font-telemetry text-[9px] text-slate-400">
                      {$t('sfx_desc') || 'Radar, revolver barabani, jang signallari va tugmalar'}
                    </span>
                  </div>
                </div>

                <!-- SFX Mute/Unmute Button -->
                <button 
                  class="px-2 py-1 bg-cyber-void border chamfer-cut-sm font-mono text-[9px] uppercase transition-all flex items-center gap-1 {$isAudioMuted ? 'border-slate-800 text-slate-500' : 'border-cyber-cyan text-cyber-cyan shadow-[0_0_8px_rgba(0,240,255,0.3)]'}"
                  on:click={toggleAudioMute}
                  type="button"
                >
                  <span>{$isAudioMuted ? '🔇' : '🔊'}</span>
                  <span>{$isAudioMuted ? ($t('sound_mute_on') || "O'chiq") : ($t('sound_mute_off') || "Yoqiq")}</span>
                </button>
              </div>

              <!-- SFX Volume Slider & Controls -->
              <div class="space-y-1.5 pt-1">
                <div class="flex items-center justify-between text-[10px] font-telemetry">
                  <span class="text-slate-400">{$t('sound_volume') || 'SFX Balandligi'}:</span>
                  <span class="font-mono font-bold text-cyber-cyan">{Math.round($audioVolume * 100)}%</span>
                </div>
                <div class="flex items-center gap-2">
                  <button 
                    type="button" 
                    class="text-xs text-slate-400 hover:text-white"
                    on:click={() => setAudioVolume(Math.max(0, $audioVolume - 0.1))}
                    title="Pasaytirish"
                  >🔉</button>
                  <input 
                    type="range" 
                    min="0" 
                    max="1" 
                    step="0.05" 
                    value={$audioVolume} 
                    on:input={(e) => setAudioVolume(parseFloat(e.target.value))}
                    class="w-full accent-cyber-cyan h-1.5 bg-slate-800 rounded-lg cursor-pointer"
                  />
                  <button 
                    type="button" 
                    class="text-xs text-slate-400 hover:text-white"
                    on:click={() => setAudioVolume(Math.min(1, $audioVolume + 0.1))}
                    title="Ko'tarish"
                  >🔊</button>
                </div>
                <!-- SFX Presets and Sound Test -->
                <div class="flex items-center justify-between gap-1 pt-0.5">
                  <button 
                    type="button"
                    class="flex-1 py-0.5 bg-slate-900 hover:bg-slate-800 text-[8px] font-mono text-slate-400 hover:text-cyber-cyan rounded border border-slate-800 transition-colors"
                    on:click={() => setAudioVolume(0)}
                  >0%</button>
                  <button 
                    type="button"
                    class="flex-1 py-0.5 bg-slate-900 hover:bg-slate-800 text-[8px] font-mono text-slate-400 hover:text-cyber-cyan rounded border border-slate-800 transition-colors"
                    on:click={() => setAudioVolume(0.5)}
                  >50%</button>
                  <button 
                    type="button"
                    class="flex-1 py-0.5 bg-slate-900 hover:bg-slate-800 text-[8px] font-mono text-slate-400 hover:text-cyber-cyan rounded border border-slate-800 transition-colors"
                    on:click={() => setAudioVolume(1.0)}
                  >100%</button>
                  <button 
                    class="px-2 py-0.5 bg-cyber-void border border-cyber-cyan/40 hover:border-cyber-cyan text-cyber-cyan font-mono text-[8px] uppercase transition-colors rounded whitespace-nowrap flex-shrink-0"
                    on:click={() => playSfx('coin')}
                    type="button"
                    title="Tangalar effektini test qilish"
                  >
                    🪙 Tanga SFX
                  </button>
                  <button 
                    class="px-2 py-0.5 bg-cyber-void border border-cyber-cyan/40 hover:border-cyber-cyan text-cyber-cyan font-mono text-[8px] uppercase transition-colors rounded whitespace-nowrap flex-shrink-0"
                    on:click={() => playSfx('match_found')}
                    type="button"
                    title="Radar signali effektini test qilish"
                  >
                    🎯 Radar SFX
                  </button>
                </div>
              </div>
            </div>

            <!-- 3. Tactical Haptic Feedback Card (Tebranish va Taktik Sezgi) -->
            <div class="bg-black/40 border border-cyber-emerald/30 p-2.5 rounded space-y-2">
              <div class="flex items-center justify-between">
                <div class="flex items-center gap-2">
                  <div class="w-7 h-7 rounded bg-cyber-emerald/10 border border-cyber-emerald/40 flex items-center justify-center text-cyber-emerald text-xs">
                    📳
                  </div>
                  <div class="flex flex-col">
                    <div class="flex items-center gap-1.5">
                      <span class="font-mono text-[11px] text-cyber-emerald font-bold uppercase">
                        {$t('haptic_feedback') || 'Tebranish (Vibratsiya)'}
                      </span>
                      <span class="text-[7.5px] font-mono px-1 py-0.2 rounded font-bold {$isHapticEnabled ? 'bg-cyber-emerald/20 text-cyber-emerald border border-cyber-emerald/50' : 'bg-slate-800 text-slate-400 border border-slate-700'}">
                        {$isHapticEnabled ? 'ON' : 'OFF'}
                      </span>
                    </div>
                    <span class="font-telemetry text-[9px] text-slate-400">
                      {$t('haptic_desc') || ($currentLang === 'ru' ? 'Тактильный отклик кнопок, радара и наград' : 'Tugmalar, radar va sovrinlar tebranishi')}
                    </span>
                  </div>
                </div>

                <!-- Haptic ON/OFF Toggle Switch -->
                <button 
                  type="button"
                  on:click={handleToggleHaptics}
                  class="relative w-9 h-5 rounded-full transition-all p-0.5 border flex-shrink-0 {$isHapticEnabled ? 'bg-cyber-emerald/30 border-cyber-emerald shadow-[0_0_8px_rgba(0,255,157,0.4)]' : 'bg-slate-800 border-slate-700'}"
                  title={$isHapticEnabled ? "Tebranishni o'chirish" : "Tebranishni yoqish"}
                >
                  <span class="block w-3.5 h-3.5 rounded-full transition-transform {$isHapticEnabled ? 'bg-cyber-emerald translate-x-4 shadow-[0_0_6px_rgba(0,255,157,0.8)]' : 'bg-slate-400 translate-x-0'}"></span>
                </button>
              </div>

              <!-- Haptic Presets & Live Tests -->
              {#if $isHapticEnabled}
                <div class="pt-1.5 border-t border-slate-800/80 space-y-1">
                  <div class="flex items-center justify-between text-[9px] text-slate-400 font-telemetry">
                    <span>{$currentLang === 'ru' ? 'Проверка тактильного отклика:' : 'Tebranish kuchini sinash:'}</span>
                    <span class="font-mono text-cyber-emerald text-[8px]">iOS WebKit & Android</span>
                  </div>
                  <div class="grid grid-cols-3 gap-1.5">
                    <button 
                      type="button"
                      on:click={() => testHapticStyle('light')}
                      class="py-1 text-center font-mono text-[9px] uppercase bg-slate-900 hover:bg-slate-800 text-slate-300 hover:text-white border border-slate-800 hover:border-cyber-emerald/40 rounded transition-all active:scale-95"
                    >
                      {$currentLang === 'ru' ? 'Легкая' : 'Yengil'}
                    </button>
                    <button 
                      type="button"
                      on:click={() => testHapticStyle('medium')}
                      class="py-1 text-center font-mono text-[9px] uppercase bg-slate-900 hover:bg-slate-800 text-cyber-cyan border border-cyber-cyan/30 rounded transition-all active:scale-95"
                    >
                      {$currentLang === 'ru' ? 'Средняя' : "O'rta"}
                    </button>
                    <button 
                      type="button"
                      on:click={() => testHapticStyle('heavy')}
                      class="py-1 text-center font-mono text-[9px] uppercase bg-cyber-emerald/15 hover:bg-cyber-emerald/25 text-cyber-emerald border border-cyber-emerald/40 rounded transition-all active:scale-95 shadow-[0_0_6px_rgba(0,255,157,0.2)]"
                    >
                      {$currentLang === 'ru' ? 'Сильная 📳' : 'Kuchli 📳'}
                    </button>
                  </div>
                </div>
              {/if}
            </div>
          </div>

          <!-- 4. System Info -->
          <div class="bg-cyber-void/80 border border-slate-800 p-2.5 space-y-1.5 chamfer-cut-sm font-telemetry text-[10px]">
            <div class="flex items-center justify-between pb-1 border-b border-slate-800/80">
              <span class="text-slate-400 uppercase font-bold">{$t('app_version_title')}</span>
              <span class="text-cyber-cyan font-bold cyber-text-glow-cyan">v2.4 HUD // CYBER 2077</span>
            </div>
            <div class="space-y-1 text-slate-400">
              <div class="flex justify-between">
                <span>{$t('client_build')}</span>
                <span class="text-white font-mono">v2.4.2-prod</span>
              </div>
              <div class="flex justify-between">
                <span>{$t('engine')}</span>
                <span class="text-white font-mono">Svelte + Vite</span>
              </div>
              <div class="flex justify-between">
                <span>{$t('architecture')}</span>
                <span class="text-white font-mono">SPA / WebGL</span>
              </div>
              <div class="flex justify-between">
                <span>{$t('anticheat_status')}</span>
                <span class="text-cyber-emerald font-bold font-mono">{$t('active_protocol')}</span>
              </div>
            </div>
          </div>

        {:else if activeModalTab === 'perks'}
          <!-- SOVG'ALAR, PERKLAR VA AKTIVATSIYA BO'LIMI -->
          <div class="space-y-2.5">
            <!-- Sub-Tabs: Zahira (Inventar) | Faol | Tarix -->
            <div class="grid grid-cols-3 gap-1 p-1 bg-cyber-void/90 border border-slate-800 chamfer-cut-sm text-[10px] font-mono">
              <button
                type="button"
                on:click={() => perksSubTab = 'inventory'}
                class="py-1.5 px-1 text-center font-bold uppercase transition-all chamfer-cut-sm flex items-center justify-center gap-1 {perksSubTab === 'inventory' ? 'bg-amber-500/20 text-amber-300 border border-amber-500/50 shadow-sm' : 'text-slate-400 hover:text-white'}"
              >
                <span>📦 {$t('subtab_inventory')}</span>
                <span class="px-1 py-0.2 rounded-xs bg-slate-800 text-[8px]">{totalInventoryCount}</span>
              </button>

              <button
                type="button"
                on:click={() => perksSubTab = 'active'}
                class="py-1.5 px-1 text-center font-bold uppercase transition-all chamfer-cut-sm flex items-center justify-center gap-1 {perksSubTab === 'active' ? 'bg-cyan-500/20 text-cyan-300 border border-cyan-500/50 shadow-sm' : 'text-slate-400 hover:text-white'}"
              >
                <span>⚡ {$t('subtab_active')}</span>
                <span class="px-1 py-0.2 rounded-xs bg-slate-800 text-[8px]">{totalActiveCount}</span>
              </button>

              <button
                type="button"
                on:click={() => perksSubTab = 'history'}
                class="py-1.5 px-1 text-center font-bold uppercase transition-all chamfer-cut-sm flex items-center justify-center gap-1 {perksSubTab === 'history' ? 'bg-indigo-500/20 text-indigo-300 border border-indigo-500/50 shadow-sm' : 'text-slate-400 hover:text-white'}"
              >
                <span>📜 {$t('subtab_history')}</span>
                <span class="px-1 py-0.2 rounded-xs bg-slate-800 text-[8px]">{$spinHistory?.length || 0}</span>
              </button>
            </div>

            <!-- Feedback Notification Banner -->
            {#if activationFeedback}
              <div class="p-2.5 {activationFeedbackType === 'success' ? 'bg-emerald-950/80 border-emerald-500/60 text-emerald-300' : 'bg-cyan-950/80 border-cyan-500/60 text-cyan-300'} border text-[11px] font-mono chamfer-cut-sm animate-fade-in flex items-start gap-1.5 shadow-sm">
                <span class="material-symbols-outlined text-[16px] flex-shrink-0 mt-0.5">
                  {activationFeedbackType === 'success' ? 'check_circle' : 'info'}
                </span>
                <span>{activationFeedback}</span>
              </div>
            {/if}

            <!-- 1. INVENTORY SUB-TAB (Yig'ilgan va aktivatsiya qilinadigan sovg'alar) -->
            {#if perksSubTab === 'inventory'}
              <div class="space-y-2">
                <!-- Info Header -->
                <div class="p-2 bg-slate-900/60 border border-slate-800/80 chamfer-cut-sm text-[10px] font-mono text-slate-400 flex items-center gap-1.5">
                  <span class="material-symbols-outlined text-[15px] text-amber-400">info</span>
                  <span>{$t('inventory_info_hint')}</span>
                </div>

                <!-- 1. Reyting Qalqoni Card -->
                <div class="cyber-card p-3 border border-indigo-500/50 chamfer-cut-sm space-y-2 shadow-[0_0_12px_rgba(99,102,241,0.15)]">
                  <div class="flex items-start justify-between gap-2">
                    <div class="flex items-center gap-2">
                      <div class="w-8 h-8 rounded bg-indigo-500/20 border border-indigo-400 flex items-center justify-center text-indigo-300 flex-shrink-0">
                        <span class="material-symbols-outlined text-[18px]">shield</span>
                      </div>
                      <div>
                        <span class="font-headline text-xs text-white font-bold block uppercase">{$t('shield_title')}</span>
                        <span class="text-[9px] text-slate-400 font-mono">{$t('shield_desc')}</span>
                      </div>
                    </div>
                    <span class="px-2 py-0.5 bg-indigo-950/80 border border-indigo-500/50 text-indigo-300 font-telemetry text-[10px] font-bold chamfer-cut-sm flex-shrink-0">
                      {$userPerks?.inventoryShields || 0} {$t('available_suffix')}
                    </span>
                  </div>

                  <!-- Activation Stepper & Button -->
                  {#if ($userPerks?.inventoryShields || 0) > 0}
                    <div class="pt-1 border-t border-slate-800/80 flex items-center justify-between gap-2">
                      <!-- Stepper -->
                      <div class="flex items-center gap-1 bg-cyber-void border border-slate-800 p-0.5 chamfer-cut-sm">
                        <button 
                          type="button"
                          on:click={() => { if (shieldSelectCount > 1) shieldSelectCount--; }}
                          class="w-6 h-6 flex items-center justify-center text-slate-400 hover:text-white bg-slate-900 chamfer-cut-sm"
                        >-</button>
                        <span class="w-8 text-center font-mono font-bold text-xs text-white">{shieldSelectCount}</span>
                        <button 
                          type="button"
                          on:click={() => { if (shieldSelectCount < ($userPerks?.inventoryShields || 1)) shieldSelectCount++; }}
                          class="w-6 h-6 flex items-center justify-center text-slate-400 hover:text-white bg-slate-900 chamfer-cut-sm"
                        >+</button>
                      </div>

                      <!-- Action Button -->
                      <button 
                        type="button"
                        on:click={handleActivateShields}
                        class="flex-1 py-1.5 px-2 bg-gradient-to-r from-indigo-600 to-indigo-500 hover:from-indigo-500 hover:to-indigo-400 text-white font-headline text-[10px] font-black uppercase tracking-wider chamfer-cut-sm transition-all active:scale-[0.98] shadow-sm flex items-center justify-center gap-1"
                      >
                        <span class="material-symbols-outlined text-[13px]">bolt</span>
                        <span>{shieldSelectCount} {$t('activate_count_btn')}</span>
                      </button>
                    </div>
                  {:else}
                    <div class="text-[9px] text-slate-500 font-mono italic pt-0.5">
                      {$t('no_shields_in_stock')}
                    </div>
                  {/if}
                </div>

                <!-- 2. X2 Ball Bukeri Card -->
                <div class="cyber-card p-3 border border-cyan-500/50 chamfer-cut-sm space-y-2 shadow-[0_0_12px_rgba(0,240,255,0.15)]">
                  <div class="flex items-start justify-between gap-2">
                    <div class="flex items-center gap-2">
                      <div class="w-8 h-8 rounded bg-cyan-500/20 border border-cyan-400 flex items-center justify-center text-cyan-300 flex-shrink-0">
                        <span class="material-symbols-outlined text-[18px]">rocket_launch</span>
                      </div>
                      <div>
                        <span class="font-headline text-xs text-white font-bold block uppercase">{$t('booster_title')}</span>
                        <span class="text-[9px] text-slate-400 font-mono">{$t('booster_desc')}</span>
                      </div>
                    </div>
                    <span class="px-2 py-0.5 bg-cyan-950/80 border border-cyan-500/50 text-cyan-300 font-telemetry text-[10px] font-bold chamfer-cut-sm flex-shrink-0">
                      {$userPerks?.inventoryBoosters || 0} {$t('available_suffix')}
                    </span>
                  </div>

                  <!-- Activation Stepper & Button -->
                  {#if ($userPerks?.inventoryBoosters || 0) > 0}
                    <div class="pt-1 border-t border-slate-800/80 flex items-center justify-between gap-2">
                      <!-- Stepper -->
                      <div class="flex items-center gap-1 bg-cyber-void border border-slate-800 p-0.5 chamfer-cut-sm">
                        <button 
                          type="button"
                          on:click={() => { if (boosterSelectCount > 1) boosterSelectCount--; }}
                          class="w-6 h-6 flex items-center justify-center text-slate-400 hover:text-white bg-slate-900 chamfer-cut-sm"
                        >-</button>
                        <span class="w-8 text-center font-mono font-bold text-xs text-white">{boosterSelectCount}</span>
                        <button 
                          type="button"
                          on:click={() => { if (boosterSelectCount < ($userPerks?.inventoryBoosters || 1)) boosterSelectCount++; }}
                          class="w-6 h-6 flex items-center justify-center text-slate-400 hover:text-white bg-slate-900 chamfer-cut-sm"
                        >+</button>
                      </div>

                      <!-- Action Button -->
                      <button 
                        type="button"
                        on:click={handleActivateBoosters}
                        class="flex-1 py-1.5 px-2 bg-gradient-to-r from-cyan-600 to-cyan-500 hover:from-cyan-500 hover:to-cyan-400 text-slate-950 font-headline text-[10px] font-black uppercase tracking-wider chamfer-cut-sm transition-all active:scale-[0.98] shadow-sm flex items-center justify-center gap-1"
                      >
                        <span class="material-symbols-outlined text-[13px]">bolt</span>
                        <span>{boosterSelectCount} {$t('activate_count_btn')}</span>
                      </button>
                    </div>
                  {:else}
                    <div class="text-[9px] text-slate-500 font-mono italic pt-0.5">
                      {$t('no_boosters_in_stock')}
                    </div>
                  {/if}
                </div>

                <!-- 3. VIP Match Chiptasi -->
                <div class="cyber-card p-3 border border-teal-500/50 chamfer-cut-sm space-y-2 shadow-[0_0_12px_rgba(20,184,166,0.15)]">
                  <div class="flex items-start justify-between gap-2">
                    <div class="flex items-center gap-2">
                      <div class="w-8 h-8 rounded bg-teal-500/20 border border-teal-400 flex items-center justify-center text-teal-300 flex-shrink-0">
                        <span class="material-symbols-outlined text-[18px]">confirmation_number</span>
                      </div>
                      <div>
                        <span class="font-headline text-xs text-white font-bold block uppercase">{$t('vip_ticket_title')}</span>
                        <span class="text-[9px] text-slate-400 font-mono">{$t('vip_ticket_desc')}</span>
                      </div>
                    </div>
                    <span class="px-2 py-0.5 bg-teal-950/80 border border-teal-500/50 text-teal-300 font-telemetry text-[10px] font-bold chamfer-cut-sm flex-shrink-0">
                      {$userPerks?.inventoryVips || 0} {$t('available_suffix')}
                    </span>
                  </div>

                  {#if ($userPerks?.inventoryVips || 0) > 0}
                    <div class="pt-1 border-t border-slate-800/80 flex items-center justify-end">
                      <button 
                        type="button"
                        on:click={handleActivateVip}
                        class="py-1 px-3 bg-teal-600 hover:bg-teal-500 text-white font-headline text-[10px] font-black uppercase tracking-wider chamfer-cut-sm transition-all active:scale-[0.98]"
                      >
                        {$t('activate_btn')}
                      </button>
                    </div>
                  {/if}
                </div>

                <!-- 4. Classic Crate Kupon -->
                <div class="cyber-card p-3 border border-orange-500/50 chamfer-cut-sm space-y-2 shadow-[0_0_12px_rgba(249,115,22,0.15)]">
                  <div class="flex items-start justify-between gap-2">
                    <div class="flex items-center gap-2">
                      <div class="w-8 h-8 rounded bg-orange-500/20 border border-orange-400 flex items-center justify-center text-orange-300 flex-shrink-0">
                        <span class="material-symbols-outlined text-[18px]">inventory_2</span>
                      </div>
                      <div>
                        <span class="font-headline text-xs text-white font-bold block uppercase">{$t('crate_coupon_title')}</span>
                        <span class="text-[9px] text-slate-400 font-mono">{$t('crate_coupon_desc')}</span>
                      </div>
                    </div>
                    <span class="px-2 py-0.5 bg-orange-950/80 border border-orange-500/50 text-orange-300 font-telemetry text-[10px] font-bold chamfer-cut-sm flex-shrink-0">
                      {$userPerks?.inventoryCoupons || 0} {$t('available_suffix')}
                    </span>
                  </div>

                  {#if ($userPerks?.inventoryCoupons || 0) > 0}
                    <div class="pt-1 border-t border-slate-800/80 flex items-center justify-end">
                      <button 
                        type="button"
                        on:click={handleUseCoupon}
                        class="py-1 px-3 bg-orange-600 hover:bg-orange-500 text-white font-headline text-[10px] font-black uppercase tracking-wider chamfer-cut-sm transition-all active:scale-[0.98]"
                      >
                        {$t('get_code_btn')}
                      </button>
                    </div>
                  {/if}
                </div>

                <!-- 5. Boshqa Sovg'alar (UC va Vauchyerlar) -->
                {#if $userPerks?.inventory && $userPerks.inventory.length > 0}
                  <div class="p-2.5 bg-cyber-void/90 border border-slate-800 space-y-1.5 chamfer-cut-sm">
                    <span class="text-[9px] text-slate-400 font-headline uppercase font-bold block pb-1 border-b border-slate-800">
                      {$t('vouchers_title')} ({$userPerks.inventory.length})
                    </span>
                    {#each $userPerks.inventory as item}
                      <div class="flex items-center justify-between p-1.5 bg-slate-900/60 border border-slate-800/60 chamfer-cut-sm">
                        <div class="flex items-center gap-1.5 min-w-0">
                          <span class="material-symbols-outlined text-[16px]" style="color: {item.color || '#ffd700'}">{item.icon || 'card_giftcard'}</span>
                          <span class="text-[10px] text-white font-mono truncate">{item.name}</span>
                        </div>
                        <span class="text-[8px] font-telemetry text-amber-300 bg-amber-950/60 border border-amber-500/40 px-1.5 py-0.2 rounded-xs">
                          {item.status || $t('in_stock_suffix')}
                        </span>
                      </div>
                    {/each}
                  </div>
                {/if}
              </div>

            <!-- 2. ACTIVE PERKS SUB-TAB (Hozirda janglarda amalda bo'lganlar) -->
            {:else if perksSubTab === 'active'}
              <div class="space-y-2">
                <!-- Info Header -->
                <div class="p-2 bg-slate-900/60 border border-slate-800/80 chamfer-cut-sm text-[10px] font-mono text-slate-400 flex items-center gap-1.5">
                  <span class="material-symbols-outlined text-[15px] text-cyber-cyan">verified</span>
                  <span>{$t('active_perks_info_hint')}</span>
                </div>

                <!-- Faol Qalqonlar -->
                <div class="p-3 bg-indigo-950/30 border border-indigo-500/50 chamfer-cut-sm flex items-center justify-between">
                  <div class="flex items-center gap-2">
                    <span class="material-symbols-outlined text-indigo-400 text-2xl">shield</span>
                    <div>
                      <span class="font-headline text-xs font-bold text-white block uppercase">{$t('active_shield_title')}</span>
                      <span class="text-[9px] text-indigo-300 font-mono">
                        {$userPerks?.shields || 0} {$t('active_shield_desc')}
                      </span>
                    </div>
                  </div>
                  <div class="flex items-center gap-2">
                    <span class="font-headline text-sm font-black text-indigo-300">
                      {$userPerks?.shields || 0}
                    </span>
                    {#if ($userPerks?.shields || 0) > 0}
                      <button 
                        type="button"
                        on:click={handleDeactivateShield}
                        class="p-1 bg-slate-900 hover:bg-slate-800 border border-indigo-500/40 text-indigo-300 text-[9px] font-mono chamfer-cut-sm"
                        title={$t('to_inventory_btn')}
                      >
                        {$t('to_inventory_btn')}
                      </button>
                    {/if}
                  </div>
                </div>

                <!-- Faol Bukerlar -->
                <div class="p-3 bg-cyan-950/30 border border-cyan-500/50 chamfer-cut-sm flex items-center justify-between">
                  <div class="flex items-center gap-2">
                    <span class="material-symbols-outlined text-cyan-400 text-2xl">rocket_launch</span>
                    <div>
                      <span class="font-headline text-xs font-bold text-white block uppercase">{$t('active_booster_title')}</span>
                      <span class="text-[9px] text-cyan-300 font-mono">
                        {$userPerks?.boosters || 0} {$t('active_booster_desc')}
                      </span>
                    </div>
                  </div>
                  <div class="flex items-center gap-2">
                    <span class="font-headline text-sm font-black text-cyan-300">
                      {$userPerks?.boosters || 0}
                    </span>
                    {#if ($userPerks?.boosters || 0) > 0}
                      <button 
                        type="button"
                        on:click={handleDeactivateBooster}
                        class="p-1 bg-slate-900 hover:bg-slate-800 border border-cyan-500/40 text-cyan-300 text-[9px] font-mono chamfer-cut-sm"
                        title={$t('to_inventory_btn')}
                      >
                        {$t('to_inventory_btn')}
                      </button>
                    {/if}
                  </div>
                </div>

                <!-- Faol VIP -->
                <div class="p-3 bg-teal-950/30 border border-teal-500/50 chamfer-cut-sm flex items-center justify-between">
                  <div class="flex items-center gap-2">
                    <span class="material-symbols-outlined text-teal-400 text-2xl">confirmation_number</span>
                    <div>
                      <span class="font-headline text-xs font-bold text-white block uppercase">{$t('active_vip_title')}</span>
                      <span class="text-[9px] text-teal-300 font-mono">
                        {$t('active_vip_desc')}
                      </span>
                    </div>
                  </div>
                  <span class="font-headline text-sm font-black text-teal-300">
                    {$userPerks?.activeVip || 0}
                  </span>
                </div>

              </div>

            <!-- 3. SPIN HISTORY SUB-TAB (Omad barabani sovg'alari to'liq tarixi) -->
            {:else if perksSubTab === 'history'}
              <div class="space-y-1.5">
                <div class="p-2 bg-slate-900/60 border border-slate-800/80 chamfer-cut-sm text-[10px] font-mono text-slate-400 flex items-center justify-between">
                  <span>{$t('history_total_title')}</span>
                  <span class="text-amber-400 font-bold">{$spinHistory?.length || 0}</span>
                </div>

                {#if !$spinHistory || $spinHistory.length === 0}
                  <div class="p-6 text-center bg-cyber-void/80 border border-slate-800 chamfer-cut-sm text-slate-400 font-mono text-xs">
                    {$t('history_empty')}
                  </div>
                {:else}
                  <div class="space-y-1.5 max-h-[50vh] overflow-y-auto pr-0.5">
                    {#each $spinHistory as item (item.id)}
                      <div class="p-2 bg-cyber-void/90 border border-slate-800/80 chamfer-cut-sm flex items-center justify-between gap-2">
                        <div class="flex items-center gap-2 min-w-0">
                          <span 
                            class="material-symbols-outlined text-[18px] flex-shrink-0"
                            style="color: {item.color || '#38bdf8'}"
                          >
                            {item.icon || 'star'}
                          </span>
                          <div class="min-w-0">
                            <span class="font-headline text-[11px] font-bold text-white block truncate">
                              {getPrizeName(item, $currentLang)}
                            </span>
                            <span class="font-mono text-[9px] text-slate-400 block">
                              {formatMatchDateTime(item.timestamp, $currentLang)}
                            </span>
                          </div>
                        </div>

                        <div class="flex flex-col items-end flex-shrink-0 gap-0.5">
                          {#if item.rarityLabel}
                            <span 
                              class="px-1.5 py-0.2 text-[8px] font-black uppercase rounded-xs"
                              style="background: {item.color}20; color: {item.color}; border: 1px solid {item.color}50;"
                            >
                              {$t('rarity_' + item.rarity) || item.rarityLabel}
                            </span>
                          {/if}
                          <span class="text-[8px] font-mono text-slate-400">
                            {getPrizeStatus(item.status, $currentLang)}
                          </span>
                        </div>
                      </div>
                    {/each}
                  </div>
                {/if}
              </div>
            {/if}
          </div>

        {:else}
          <!-- BILDIRISHNOMALAR (NOTIFICATIONS CENTER) TAB -->
          <div class="space-y-2.5">
            <!-- Filter Pills & Action Row -->
            <div class="flex items-center justify-between gap-1 text-[10px] font-mono">
              <div class="flex items-center gap-1">
                <button 
                  type="button"
                  on:click={() => notifFilter = 'all'}
                  class="px-2 py-0.8 chamfer-cut-sm {notifFilter === 'all' ? 'bg-cyan-500/20 text-cyan-300 border border-cyan-500/50 font-bold' : 'bg-slate-900 text-slate-400 border border-slate-800'}"
                >
                  {$t('tab_all')}
                </button>
                <button 
                  type="button"
                  on:click={() => notifFilter = 'rewards'}
                  class="px-2 py-0.8 chamfer-cut-sm {notifFilter === 'rewards' ? 'bg-cyan-500/20 text-cyan-300 border border-cyan-500/50 font-bold' : 'bg-slate-900 text-slate-400 border border-slate-800'}"
                >
                  {$currentLang === 'ru' ? 'Призы' : $currentLang === 'en' ? 'Rewards' : 'Sovrinlar'}
                </button>
                <button 
                  type="button"
                  on:click={() => notifFilter = 'system'}
                  class="px-2 py-0.8 chamfer-cut-sm {notifFilter === 'system' ? 'bg-cyan-500/20 text-cyan-300 border border-cyan-500/50 font-bold' : 'bg-slate-900 text-slate-400 border border-slate-800'}"
                >
                  {$t('filter_system')}
                </button>
              </div>

              {#if $unreadCount > 0}
                <button 
                  type="button"
                  on:click={markAllAsRead}
                  class="text-cyan-400 hover:text-cyan-300 underline text-[9px]"
                >
                  {$t('mark_all_read')}
                </button>
              {/if}
            </div>

            <!-- Notification Items List -->
            {#if filteredNotifications.length === 0}
              <div class="p-6 text-center bg-cyber-void/80 border border-slate-800/80 chamfer-cut-sm flex flex-col items-center justify-center gap-2 text-slate-400">
                <span class="material-symbols-outlined text-[32px] text-slate-600">notifications_off</span>
                <span class="font-telemetry text-xs">{$t('no_notifications')}</span>
              </div>
            {:else}
              <div class="space-y-2">
                {#each filteredNotifications as notif (notif.id)}
                  {@const loc = localizeNotification(notif, $currentLang)}
                  <!-- svelte-ignore a11y-click-events-have-key-events a11y_no_static_element_interactions -->
                  <div 
                    role="button"
                    tabindex="0"
                    class="p-2.5 bg-cyber-void/90 border {notif.read ? 'border-slate-800/80 opacity-80' : 'border-cyber-cyan/50 shadow-[0_0_10px_rgba(0,240,255,0.15)]'} hover:border-cyber-cyan transition-all chamfer-cut-sm cursor-pointer flex flex-col gap-1.5"
                    on:click={() => markAsRead(notif.id)}
                    on:keydown={(e) => { if (e.key === 'Enter' || e.key === ' ') markAsRead(notif.id); }}
                  >
                    <!-- Header Row: Type Badge, Match ID & Time -->
                    <div class="flex items-center justify-between">
                      <div class="flex items-center gap-1.5">
                        {#if notif.type === 'victory'}
                          <span class="px-1.5 py-0.2 text-[8px] font-black uppercase bg-emerald-500/20 text-emerald-400 border border-emerald-500/50 chamfer-cut-sm">
                            {$t('victory').toUpperCase()}
                          </span>
                        {:else if notif.type === 'penalty' || notif.type === 'defeat'}
                          <span class="px-1.5 py-0.2 text-[8px] font-black uppercase bg-red-500/20 text-red-400 border border-red-500/50 chamfer-cut-sm">
                            {$t('defeat').toUpperCase()}
                          </span>
                        {:else if notif.type === 'appeal'}
                          <span class="px-1.5 py-0.2 text-[8px] font-black uppercase bg-amber-500/20 text-amber-400 border border-amber-500/50 chamfer-cut-sm">
                            {$t('appeal_filter') || 'АПЕЛЛЯЦИЯ'}
                          </span>
                        {:else}
                          <span class="px-1.5 py-0.2 text-[8px] font-black uppercase bg-cyan-500/20 text-cyan-400 border border-cyan-500/50 chamfer-cut-sm">
                            {$t('filter_system').toUpperCase()}
                          </span>
                        {/if}

                        {#if notif.matchId}
                          <span class="font-mono text-[9px] text-slate-400 font-bold">
                            #{notif.matchId}
                          </span>
                        {/if}

                        {#if !notif.read}
                          <span class="w-1.5 h-1.5 bg-cyber-red rounded-full inline-block animate-pulse"></span>
                        {/if}
                      </div>

                      <div class="flex items-center gap-1.5">
                        {#if loc.ballDelta}
                          <span class="font-mono text-[10px] font-black {loc.ballDelta.startsWith('+') ? 'text-cyber-emerald' : 'text-cyber-red'}">
                            {loc.ballDelta}
                          </span>
                        {/if}
                        <span class="font-telemetry text-[9px] text-slate-400">
                          {loc.timestamp}
                        </span>
                      </div>
                    </div>

                    <!-- Title -->
                    <h4 class="font-headline text-xs font-bold text-white leading-snug">
                      {loc.title}
                    </h4>

                    <!-- Message Body -->
                    <p class="font-telemetry text-[11px] text-slate-300 leading-relaxed">
                      {loc.message}
                    </p>
                  </div>
                {/each}
              </div>
            {/if}

            <!-- Clear button -->
            {#if $notifications.length > 0}
              <div class="text-center pt-1">
                <button 
                  type="button"
                  on:click={clearNotifications}
                  class="text-slate-500 hover:text-slate-300 text-[10px] font-mono transition-colors"
                >
                  {$t('clear_all_notifications') || 'Очистить все уведомления'}
                </button>
              </div>
            {/if}
          </div>
        {/if}
      </div>

      <!-- Footer Button -->
      <button 
        class="cyber-btn-cyan w-full mt-3 py-2 font-headline text-xs uppercase tracking-wider font-black chamfer-cut-sm flex-shrink-0"
        on:click={close}
        type="button"
      >
        OK
      </button>
    </div>
  </div>
{/if}
