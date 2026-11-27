<script>
  import { onMount, onDestroy } from 'svelte';
  import { t, currentLang, formatUserName } from '../stores/i18nStore';
  import { currentUser } from '../stores/userStore';
  import { navigateTo } from '../stores/navStore';
  import { activeSpinSubView } from '../stores/spinStore';
  import { playSfx , triggerHaptic as audioTriggerHaptic } from '../stores/audioStore';
  import { apiClient, API_BASE } from '../api/client';
  // Slider State
  let currentSlide = 0;
  let isPaused = false;
  let slideProgress = 0;
  let progressInterval = null;

  let slides = [
    {
      id: 'slide_1',
      badgeKey: 'slide_tap_badge',
      titleKey: 'slide_tap_title',
      descKey: 'slide_tap_desc',
      rewardKey: 'slide_tap_reward',
      btnKey: 'slide_tap_btn',
      badge: 'TAP-TO-EARN // 60 FPS',
      title: '3D Oltin Tanga & Daromad',
      description: "Aylanuvchi 3D tangani bosing, energiyangizni to'ldiring va hisobingizdagi balansni oshiring!",
      image_url: '/images/radar_bg.jpg',
      badgeBg: 'bg-amber-500 text-black font-black',
      reward_text: 'KUNLIK 4,000 TAP',
      button_action: 'tap',
      button_text: "TANGA BOSISH",
      btnIcon: 'toll',
      btnClass: 'bg-gradient-to-r from-amber-500 to-yellow-400 hover:from-amber-400 hover:to-yellow-300 text-slate-950 font-black shadow-[0_0_15px_rgba(251,191,36,0.6)]',
      media_type: 'image',
      video_duration: 8
    },
    {
      id: 'slide_2',
      badgeKey: 'slide_cards_badge',
      titleKey: 'slide_cards_title',
      descKey: 'slide_cards_desc',
      rewardKey: 'slide_cards_reward',
      btnKey: 'slide_cards_btn',
      badge: 'GACHA // 25 CARDS',
      title: '25-talik Maxfiy PUBG Kartalari',
      description: "5x5 Mystery Grid katakchalaridan 5-darajali noyob PUBG kartalarini oching va 50,000 FXC Gran-Pri yuting!",
      image_url: '/images/slide_warehouse.jpg',
      badgeBg: 'bg-cyan-500 text-black font-black',
      reward_text: '50,000 FXC GRAN-PRI',
      button_action: 'cards',
      button_text: "KARTALARNI OCHISH",
      btnIcon: 'grid_view',
      btnClass: 'cyber-btn-primary text-white shadow-[0_0_12px_rgba(56,189,248,0.4)]',
      media_type: 'image',
      video_duration: 8
    },
    {
      id: 'slide_3',
      badgeKey: 'slide_tasks_badge',
      titleKey: 'slide_tasks_title',
      descKey: 'slide_tasks_desc',
      rewardKey: 'slide_tasks_reward',
      btnKey: 'slide_tasks_btn',
      badge: 'AI VERIFY // REWARDS',
      title: 'Taktik Missiyalar & Bepul Sovrinlar',
      description: "Ijtimoiy tarmoq vazifalarini bajaring, AI skrinshot tekshiruvi orqali bepul tanga va spinlarga ega bo'ling!",
      image_url: '/images/slide_anticheat.jpg',
      badgeBg: 'bg-emerald-500 text-black font-black',
      reward_text: '+COINS & +SPINS',
      button_action: 'tasks',
      button_text: "MISSIYALARGA O'TISH",
      btnIcon: 'task_alt',
      btnClass: 'cyber-btn-primary text-white shadow-[0_0_12px_rgba(56,189,248,0.4)]',
      media_type: 'image',
      video_duration: 8
    },
    {
      id: 'slide_4',
      badgeKey: 'slide_spin_badge',
      titleKey: 'slide_spin_title',
      descKey: 'slide_spin_desc',
      rewardKey: 'slide_spin_reward',
      btnKey: 'slide_spin_btn',
      badge: 'AIRDROP // HAR 24 SOAT',
      title: "Omad Barabani & Airdrop",
      description: "G'ildirakni aylantiring, PUBG 60 UC, FX Coins va airdrop sandiqlarini yutib oling!",
      image_url: '/images/radar_bg.jpg',
      badgeBg: 'bg-amber-500 text-black font-black',
      reward_text: 'KUNLIK BEPUL URINISH',
      button_action: 'wheel',
      button_text: "BARABANNI AYLANTIRISH",
      btnIcon: 'casino',
      btnClass: 'bg-gradient-to-r from-amber-500 to-yellow-400 hover:from-amber-400 hover:to-yellow-300 text-slate-950 font-black shadow-[0_0_15px_rgba(251,191,36,0.6)]',
      media_type: 'image',
      video_duration: 8
    },
    {
      id: 'slide_5',
      badgeKey: 'slide_ranks_badge',
      titleKey: 'slide_ranks_title',
      descKey: 'slide_ranks_desc',
      rewardKey: 'slide_ranks_reward',
      btnKey: 'slide_ranks_btn',
      badge: 'LEADERBOARD // TOP-100',
      title: "FX Coins & Kartalar Reytingi",
      description: "Eng ko'p tanga to'plagan va 25 ta PUBG kartasini to'liq yig'gan o'yinchilar qatoriga qo'shiling!",
      image_url: '/images/slide_tournament.jpg',
      badgeBg: 'bg-gradient-to-r from-emerald-500 to-cyan-500 text-slate-950 font-black',
      reward_text: 'TOP REYTING',
      button_action: 'ranks',
      button_text: "REYTINGNI KO'RISH",
      btnIcon: 'leaderboard',
      btnClass: 'bg-gradient-to-r from-emerald-500 to-cyan-500 hover:from-emerald-400 hover:to-cyan-400 text-slate-950 font-black shadow-[0_0_15px_rgba(0,255,157,0.4)]',
      media_type: 'image',
      video_duration: 8
    }
  ];

  let syncChannel = null;

  let dynamicRulesText = null;

  async function loadDynamicSlides() {
    try {
      const res = await apiClient.get('/slideshow');
      const data = res.data;
      if (data && data.slides && data.slides.length > 0) {
        const backendOrigin = API_BASE.replace(/\/api\/v1\/?$/, '');
        slides = data.slides.map(s => {
          let imageUrl = s.image_url;
          if (imageUrl && imageUrl.startsWith('/static/')) {
            imageUrl = `${backendOrigin}${imageUrl}`;
          }
          let videoUrl = s.video_url;
          if (videoUrl && videoUrl.startsWith('/static/')) {
            videoUrl = `${backendOrigin}${videoUrl}`;
          }

          let badgeBg = s.badgeBg;
          let btnClass = s.btnClass;
          let btnIcon = s.btnIcon;

          if (!btnIcon) {
            if (s.button_action === 'tap') btnIcon = 'toll';
            else if (s.button_action === 'cards') btnIcon = 'grid_view';
            else if (s.button_action === 'wheel' || s.button_action === 'spin') btnIcon = 'casino';
            else if (s.button_action === 'tasks' || s.button_action === 'missions') btnIcon = 'task_alt';
            else if (s.button_action === 'ranks') btnIcon = 'leaderboard';
            else btnIcon = 'arrow_forward';
          }
          if (!badgeBg) {
            if (s.button_action === 'tap') badgeBg = 'bg-amber-500 text-black font-black';
            else if (s.button_action === 'cards') badgeBg = 'bg-cyan-500 text-black font-black';
            else if (s.button_action === 'tasks') badgeBg = 'bg-emerald-500 text-black font-black';
            else if (s.button_action === 'wheel' || s.button_action === 'spin') badgeBg = 'bg-amber-500 text-black font-black';
            else if (s.button_action === 'ranks') badgeBg = 'bg-gradient-to-r from-emerald-500 to-cyan-500 text-slate-950 font-black';
            else badgeBg = 'bg-amber-500 text-black font-black';
          }
          if (!btnClass) {
            if (s.button_action === 'tap' || s.button_action === 'wheel' || s.button_action === 'spin') {
              btnClass = 'bg-gradient-to-r from-amber-500 to-yellow-400 hover:from-amber-400 hover:to-yellow-300 text-slate-950 font-black shadow-[0_0_15px_rgba(251,191,36,0.6)]';
            } else if (s.button_action === 'ranks') {
              btnClass = 'bg-gradient-to-r from-emerald-500 to-cyan-500 hover:from-emerald-400 hover:to-cyan-400 text-slate-950 font-black shadow-[0_0_15px_rgba(0,255,157,0.4)]';
            } else {
              btnClass = 'cyber-btn-primary text-white shadow-[0_0_12px_rgba(56,189,248,0.4)]';
            }
          }

          const cleanId = (s.id || '').replace('_', '');
          let badgeKey = s.badgeKey || `${cleanId}_badge`;
          let titleKey = s.titleKey || `${cleanId}_title`;
          let descKey = s.descKey || `${cleanId}_desc`;
          let rewardKey = s.rewardKey || `${cleanId}_reward`;
          let btnKey = s.btnKey || `${cleanId}_btn`;

          return {
            ...s,
            is_from_admin: true,
            image_url: imageUrl || '/images/radar_bg.jpg',
            video_url: videoUrl,
            badgeBg,
            btnClass,
            btnIcon,
            badgeKey,
            titleKey,
            descKey,
            rewardKey,
            btnKey,
            button_text: (s.button_text || '').replace(/➔/g, '').trim()
          };
        });

        if (currentSlide >= slides.length) {
          currentSlide = 0;
        }
        slideProgress = 0;
        startAutoplay();
      }
    } catch (err) {
      console.warn('Dynamic slideshow loading error (using defaults):', err);
    }
  }

  function triggerHaptic(type = 'light') {
    audioTriggerHaptic(type);
  }

  function nextSlide() {
    if (!slides || slides.length === 0) return;
    currentSlide = (currentSlide + 1) % slides.length;
    slideProgress = 0;
    startAutoplay();
    triggerHaptic('selection');
  }

  function prevSlide() {
    if (!slides || slides.length === 0) return;
    currentSlide = (currentSlide - 1 + slides.length) % slides.length;
    slideProgress = 0;
    startAutoplay();
    triggerHaptic('selection');
  }

  function setSlide(index) {
    if (!slides || slides.length === 0) return;
    currentSlide = index;
    slideProgress = 0;
    startAutoplay();
    triggerHaptic('selection');
  }

  function startAutoplay() {
    if (progressInterval) clearInterval(progressInterval);
    if (!slides || slides.length <= 1) return;

    const activeSlide = slides[currentSlide];
    const durationSec = activeSlide?.video_duration || (activeSlide?.media_type === 'video' ? 10 : 6);
    const totalDuration = Math.max(durationSec * 1000, 3000);
    const step = 100;

    progressInterval = setInterval(() => {
      if (!isPaused) {
        slideProgress += (step / totalDuration) * 100;
        if (slideProgress >= 100) {
          nextSlide();
        }
      }
    }, step);
  }

  function pauseAutoplay() {
    isPaused = true;
  }

  function resumeAutoplay() {
    isPaused = false;
  }

  function handleSlideAction(slide) {
    playSfx('click_heavy');
    triggerHaptic('light');
    const action = slide?.button_action || slide?.target || 'tasks';
    if (action === 'rules') {
      const el = document.getElementById('rules-section');
      if (el) {
        el.scrollIntoView({ behavior: 'smooth' });
        return;
      }
    }
    if (action === 'tap' || action === 'tapper') {
      navigateTo('spin');
      activeSpinSubView.set('tapper');
      return;
    }
    if (action === 'cards') {
      navigateTo('spin');
      activeSpinSubView.set('cards');
      return;
    }
    if (action === 'wheel' || action === 'spin') {
      navigateTo('spin');
      activeSpinSubView.set('spin');
      return;
    }
    if (action === 'missions' || action === 'tasks' || action === 'spin_missions') {
      navigateTo('tasks');
      return;
    }
    if (action === 'ranks' || action === 'leaderboard') {
      navigateTo('ranks');
      return;
    }
    navigateTo(action);
  }

  // Interactive Rules Accordion & Filter
  let activeCategory = 'all'; // 'all' | 'gameplay' | 'security'
  let expandedRule = null; // ID of expanded card

  function toggleRule(id) {
    playSfx('tap');
    expandedRule = expandedRule === id ? null : id;
    triggerHaptic('light');
  }

  function setCategory(cat) {
    if (activeCategory !== cat) playSfx('tab_switch');
    activeCategory = cat;
    triggerHaptic('selection');
  }

  const rules = [
    {
      id: 1,
      category: 'gameplay',
      titleKey: 'rule_coins_title',
      descKey: 'rule_coins_desc',
      image: '/images/rule_balance.jpg',
      tag: 'TAP-TO-EARN // 3000 MAX',
      badgeColor: 'border-amber-500/60 text-amber-500 bg-amber-500/10',
      allowedKey: 'rule_coins_allowed',
      forbiddenKey: 'rule_coins_forbidden',
    },
    {
      id: 2,
      category: 'gameplay',
      titleKey: 'rule_cards_title',
      descKey: 'rule_cards_desc',
      image: '/images/rule_warehouse.jpg',
      tag: '5-TIER // 25 CARDS GACHA',
      badgeColor: 'border-cyan-500/60 text-cyan-500 bg-cyan-500/10',
      allowedKey: 'rule_cards_allowed',
      forbiddenKey: 'rule_cards_forbidden',
    },
    {
      id: 3,
      category: 'security',
      titleKey: 'rule_tasks_title',
      descKey: 'rule_tasks_desc',
      image: '/images/rule_ai.jpg',
      tag: 'AI VERIFY // SCREENSHOT',
      badgeColor: 'border-emerald-500/60 text-emerald-500 bg-emerald-500/10',
      allowedKey: 'rule_tasks_allowed',
      forbiddenKey: 'rule_tasks_forbidden',
    },
    {
      id: 4,
      category: 'gameplay',
      titleKey: 'rule_spin_title',
      descKey: 'rule_spin_desc',
      image: '/images/rule_discipline.jpg',
      tag: 'TRUE RNG // FAIR REWARDS',
      badgeColor: 'border-purple-500/60 text-purple-400 bg-purple-500/10',
      allowedKey: 'rule_spin_allowed',
      forbiddenKey: 'rule_spin_forbidden',
    },
    {
      id: 5,
      category: 'security',
      titleKey: 'rule_security_title',
      descKey: 'rule_security_desc',
      image: '/images/slide_anticheat.jpg',
      tag: 'ANTI-CHEAT // ZERO TOLERANCE',
      badgeColor: 'border-red-500/60 text-red-500 bg-red-500/10',
      allowedKey: 'rule_security_allowed',
      forbiddenKey: 'rule_security_forbidden',
    },
  ];

  $: filteredRules = activeCategory === 'all' 
    ? rules 
    : rules.filter(r => r.category === activeCategory);

  let dynamicRules = null;

  async function loadDynamicRules() {
    try {
      const res = await apiClient.get('/slideshow/rules');
      if (res.data?.rules) {
        dynamicRules = res.data.rules;
      }
    } catch (e) {
      console.warn('Could not load dynamic rules:', e);
    }
  }

  onMount(() => {
    loadDynamicSlides();
    loadDynamicRules();
    startAutoplay();

    if (typeof window !== 'undefined' && 'BroadcastChannel' in window) {
      try {
        syncChannel = new BroadcastChannel('fxtdm_slideshow');
        syncChannel.onmessage = (event) => {
          if (event.data?.type === 'SLIDES_UPDATED') {
            loadDynamicSlides();
            loadDynamicRules();
          }
        };
      } catch (e) {}
    }
  });

  onDestroy(() => {
    if (progressInterval) clearInterval(progressInterval);
    if (syncChannel) {
      try { syncChannel.close(); } catch (e) {}
    }
  });

  function getSlideText(key, fallback, slide) {
    // If the slide has custom text from Admin or backend, prioritize admin's text
    if (slide?.is_from_admin && fallback) {
      return fallback;
    }
    // In Uzbek (primary interface language and admin language), custom fallback is authoritative
    if ($currentLang === 'uz' && fallback) {
      return fallback;
    }
    // For other languages (e.g. ru, en), try translation first if available
    if (key) {
      const val = $t(key);
      if (val && val !== key) return val;
    }
    return fallback || '';
  }

  $: userName = $currentUser?.in_game_name || $currentUser?.username || 'Operator';
</script>

<div class="flex flex-col w-full px-grid-margin gap-4 pb-12 pt-2 max-w-md mx-auto">
  <!-- 1. Kutib Oluvchi Shaxsiy Tabrik Bloki (High-Tech Gaming HUD) -->
  <div class="cyber-card-glow p-4 border-2 border-cyber-cyan/50 shadow-[0_0_16px_rgba(0,240,255,0.18)] relative overflow-hidden chamfer-cut">
    <div class="absolute top-0 inset-x-0 h-[2px] bg-gradient-to-r from-blue-500 via-cyber-cyan to-blue-500 shadow-[0_0_8px_#00f0ff]"></div>
    <div class="flex items-center justify-between gap-3">
      <div class="flex flex-col min-w-0 flex-1">
        <div class="flex items-center gap-1.5 mb-0.5">
          <span class="w-2 h-2 rounded-full bg-cyber-emerald animate-ping shadow-[0_0_6px_rgba(0,255,157,0.8)]"></span>
          <span class="font-telemetry text-[10px] text-cyber-emerald uppercase font-black tracking-widest cyber-text-glow-emerald">
            {$t('arena_live_badge') || 'FX ARENA JONLI'}
          </span>
        </div>
        <h1 class="font-headline text-sm sm:text-base text-white font-black truncate tracking-tight leading-snug drop-shadow-md" title="{formatUserName(userName, $currentLang)}, {$t('welcome_prefix')}! 👋">
          {formatUserName(userName, $currentLang)}, {$t('welcome_prefix')}! 👋
        </h1>
        <p class="font-telemetry text-xs text-slate-300 mt-1 leading-relaxed">
          {$t('welcome_sub')}
        </p>
      </div>

      <div class="flex-shrink-0 relative">
        <div class="w-12 h-12 cyber-card border-2 border-cyber-cyan flex items-center justify-center text-cyber-cyan font-black text-sm shadow-[0_0_10px_rgba(0,240,255,0.3)] overflow-hidden chamfer-cut-sm">
          {#if $currentUser?.avatar_url}
            <img src="{$currentUser.avatar_url}" alt="{userName}" class="w-full h-full object-cover" loading="lazy" decoding="async" />
          {:else}
            {userName.slice(0, 2).toUpperCase()}
          {/if}
        </div>
        <div class="absolute -bottom-1 -right-1 bg-cyber-void px-1 py-0.2 border border-cyber-cyan chamfer-cut-sm shadow-[0_0_6px_rgba(0,240,255,0.4)]">
          <span class="font-telemetry text-[8px] text-cyber-cyan font-bold cyber-text-glow-cyan">FXC</span>
        </div>
      </div>
    </div>
  </div>

  <!-- 2. Professional Rasm & Matnli Avtomatik Marketing Slayderi (Cinematic PUBG Visuals) -->
  <div 
    class="relative cyber-card border-2 border-cyber-cyan/40 shadow-[0_0_20px_rgba(0,240,255,0.18)] overflow-hidden group select-none chamfer-cut"
    on:mouseenter={pauseAutoplay}
    on:mouseleave={resumeAutoplay}
    on:touchstart={pauseAutoplay}
    on:touchend={resumeAutoplay}
    role="region"
    aria-label="Marketing Carousel"
  >
    <!-- Dynamic Slide Progress Bar (Timer Indicator) -->
    <div class="absolute top-0 inset-x-0 h-1 bg-black/50 z-30">
      <div 
        class="h-full bg-gradient-to-r from-blue-600 via-cyber-cyan to-blue-600 shadow-[0_0_8px_#00f0ff] transition-transform duration-100 ease-linear"
        style="width: 100%; transform: scaleX({Math.min(1, Math.max(0, slideProgress / 100))}); transform-origin: left center; will-change: transform;"
      ></div>
    </div>

    <!-- Active Slide Container with Real Photo Background -->
    <div 
      class="relative min-h-[250px] flex flex-col justify-between p-5 overflow-hidden transition-all duration-500"
    >
      <!-- Background Image or Video with Cinematic Dark Vignette Overlay -->
      {#if slides[currentSlide]?.media_type === 'video' || (slides[currentSlide]?.video_url) || (slides[currentSlide]?.image_url && slides[currentSlide]?.image_url.match(/\.(mp4|webm|mov)$/i)) || (slides[currentSlide]?.image && slides[currentSlide]?.image.match(/\.(mp4|webm|mov)$/i))}
        <video 
          src={slides[currentSlide]?.video_url || slides[currentSlide]?.image_url || slides[currentSlide]?.image} 
          class="absolute inset-0 w-full h-full object-cover object-center transform scale-105 pointer-events-none"
          autoplay
          loop
          muted
          playsinline
        ></video>
      {:else}
        <img 
          src={slides[currentSlide]?.image_url || slides[currentSlide]?.image} 
          alt={getSlideText(slides[currentSlide]?.titleKey, slides[currentSlide]?.title || 'Slide', slides[currentSlide])}
          class="absolute inset-0 w-full h-full object-cover object-center transform scale-105 group-hover:scale-110 transition-transform duration-700 pointer-events-none"
          loading="eager"
          decoding="async"
        />
      {/if}
      
      <!-- Deep Contrast Gradient Overlays (ensures 100% readable text over action photos) -->
      <div class="absolute inset-0 bg-gradient-to-t from-[#07090e] via-[#07090e]/85 to-[#07090e]/40 pointer-events-none"></div>
      <div class="absolute inset-0 bg-gradient-to-r from-[#07090e]/95 via-[#07090e]/60 to-transparent pointer-events-none"></div>

      <!-- Slide Top Badge & Tag -->
      <div class="relative z-10 flex items-center justify-between gap-2">
        <span class="inline-flex items-center gap-1.5 px-2.5 py-1 font-telemetry text-[10px] font-black uppercase tracking-wider shadow-md {slides[currentSlide]?.badgeBg || 'bg-amber-500 text-black'} chamfer-cut-sm">
          <span class="material-symbols-outlined text-[14px]">bolt</span>
          <span>{getSlideText(slides[currentSlide]?.badgeKey, slides[currentSlide]?.badge || 'MAXSUS', slides[currentSlide])}</span>
        </span>

        <span class="bg-black/70 backdrop-blur-md px-2 py-0.5 font-telemetry text-[9px] text-white/90 border border-white/10 font-bold uppercase chamfer-cut-sm">
          {getSlideText(slides[currentSlide]?.rewardKey, slides[currentSlide]?.reward_text || slides[currentSlide]?.tag || '', slides[currentSlide])}
        </span>
      </div>

      <!-- Slide Main Typography with Safe Horizontal Padding -->
      <div class="relative z-10 space-y-1.5 my-3 px-8">
        <h2 class="font-headline text-lg sm:text-xl text-white font-black tracking-tight leading-snug drop-shadow-lg">
          {getSlideText(slides[currentSlide]?.titleKey, slides[currentSlide]?.title || '', slides[currentSlide])}
        </h2>

        <p class="font-telemetry text-xs text-slate-200 leading-relaxed max-w-[270px] drop-shadow">
          {getSlideText(slides[currentSlide]?.descKey, slides[currentSlide]?.description || '', slides[currentSlide])}
        </p>
      </div>

      <!-- Slide Bottom Action Row -->
      <div class="relative z-10 pt-2 flex items-center justify-between gap-2.5 sm:gap-3 border-t border-white/10">
        <button 
          class="py-1.5 px-3 sm:px-3.5 {slides[currentSlide]?.btnClass || 'cyber-btn-primary text-white shadow-[0_0_12px_rgba(56,189,248,0.4)]'} font-headline text-[11px] sm:text-xs uppercase font-black tracking-wider transition-all active:scale-95 flex items-center gap-1.5 chamfer-cut-sm flex-shrink-0"
          on:click={() => handleSlideAction(slides[currentSlide])}
          type="button"
        >
          <span>{getSlideText(slides[currentSlide]?.btnKey, (slides[currentSlide]?.button_text || "OCHISH").replace(/➔/g, '').trim(), slides[currentSlide])}</span>
          <span class="material-symbols-outlined text-[15px]">{slides[currentSlide]?.btnIcon || 'arrow_forward'}</span>
        </button>

        <!-- Slide Index Counter & Status Indicator -->
        <div class="flex items-center gap-1.5 font-telemetry text-[11px] text-white/90 bg-black/75 px-2.5 py-1 backdrop-blur-md border border-white/15 chamfer-cut-sm flex-shrink-0 whitespace-nowrap shadow-sm">
          {#if isPaused}
            <span class="w-1.5 h-1.5 bg-amber-400 rounded-full animate-ping"></span>
            <span class="text-amber-400 text-[9px] font-black tracking-wider">PAUSED</span>
          {:else}
            <span class="w-1.5 h-1.5 bg-cyber-emerald rounded-full animate-pulse shadow-[0_0_6px_rgba(0,255,157,0.8)]"></span>
          {/if}
          <span class="font-bold font-mono tracking-tight text-white">{currentSlide + 1} / {slides.length}</span>
        </div>
      </div>
    </div>

    <!-- Manual Control Buttons (< and >) - Compact and clear of text -->
    <button 
      class="absolute left-1.5 top-1/2 -translate-y-1/2 w-7 h-7 bg-black/80 hover:bg-black text-white flex items-center justify-center transition-all z-20 backdrop-blur-md border border-white/20 active:scale-90 shadow-md chamfer-cut-sm"
      on:click={prevSlide}
      type="button"
      aria-label="Previous slide"
    >
      <span class="material-symbols-outlined text-[18px]">chevron_left</span>
    </button>

    <button 
      class="absolute right-1.5 top-1/2 -translate-y-1/2 w-7 h-7 bg-black/80 hover:bg-black text-white flex items-center justify-center transition-all z-20 backdrop-blur-md border border-white/20 active:scale-90 shadow-md chamfer-cut-sm"
      on:click={nextSlide}
      type="button"
      aria-label="Next slide"
    >
      <span class="material-symbols-outlined text-[18px]">chevron_right</span>
    </button>

    <!-- Pagination Dots Indicator -->
    <div class="absolute bottom-2.5 inset-x-0 flex items-center justify-center gap-1.5 z-20 pointer-events-none">
      {#each slides as _, idx}
        <button 
          class="h-1.5 rounded-full pointer-events-auto transition-all duration-300 {currentSlide === idx ? 'w-7 bg-cyber-cyan shadow-[0_0_8px_#00f0ff]' : 'w-2 bg-white/40'}"
          on:click={() => setSlide(idx)}
          type="button"
          aria-label="Go to slide {idx + 1}"
        ></button>
      {/each}
    </div>
  </div>

  <!-- 3. Tizim Protokoli va Qoidalari (Kengaytirilgan Masofa va Rasmiy Qizil Sarlavha) -->
  <div id="rules-section" class="flex flex-col gap-3.5 mt-5 pt-1">
    <!-- Header with Subtitle -->
    <div class="flex flex-col px-1">
      <div class="flex items-center justify-between">
        <h3 class="font-headline text-base sm:text-lg text-red-500 uppercase font-black tracking-wider flex items-center gap-2 drop-shadow-[0_2px_4px_rgba(0,0,0,0.85)]">
          <span class="material-symbols-outlined text-red-500 text-[22px]">gavel</span>
          <span>{$t('system_rules_title')}</span>
        </h3>
        <span class="font-telemetry text-[10px] cyber-badge-red font-extrabold uppercase px-2.5 py-0.5 tracking-wider chamfer-cut-sm">
          {$t('official_badge') || 'OFFICIAL'}
        </span>
      </div>
      <p class="font-telemetry text-xs text-slate-400 mt-1">
        {$t('system_rules_sub')}
      </p>
    </div>

    <!-- Admin Dynamic Protocol Notice (if configured) -->
    {#if dynamicRules && (dynamicRules[`rules_${$currentLang}`] || dynamicRules.rules_uz)}
      {@const customRuleText = dynamicRules[`rules_${$currentLang}`] || dynamicRules.rules_uz || dynamicRules.rules_ru}
      {#if customRuleText && customRuleText.trim()}
        <div class="p-3.5 rounded-2xl bg-cyber-void border border-cyber-cyan/40 shadow-[0_0_15px_rgba(0,240,255,0.08)] space-y-2">
          <div class="flex items-center gap-2">
            <span class="w-2 h-2 rounded-full bg-cyber-cyan animate-pulse"></span>
            <span class="font-headline font-black text-xs text-cyber-cyan uppercase tracking-wider">RASMIY ARENA PROTOKOLI (ADMIN)</span>
          </div>
          <p class="text-xs font-mono text-slate-300 whitespace-pre-line leading-relaxed">
            {customRuleText}
          </p>
        </div>
      {/if}
    {/if}

    <!-- Interactive Category Filter Tabs -->
    <div class="grid grid-cols-3 gap-1.5 font-telemetry text-xs">
      <button 
        class="py-1.5 px-2 text-center font-bold uppercase transition-all border chamfer-cut-sm {activeCategory === 'all' ? 'cyber-btn-primary text-white shadow-[0_0_10px_rgba(56,189,248,0.4)] font-black border-transparent' : 'cyber-card text-slate-400 border-slate-800 hover:text-white'}"
        on:click={() => setCategory('all')}
        type="button"
      >
        {$t('tab_all')}
      </button>

      <button 
        class="py-1.5 px-2 text-center font-bold uppercase transition-all border chamfer-cut-sm {activeCategory === 'gameplay' ? 'cyber-btn-primary text-white shadow-[0_0_10px_rgba(56,189,248,0.4)] font-black border-transparent' : 'cyber-card text-slate-400 border-slate-800 hover:text-white'}"
        on:click={() => setCategory('gameplay')}
        type="button"
      >
        {$t('tab_gameplay')}
      </button>

      <button 
        class="py-1.5 px-2 text-center font-bold uppercase transition-all border chamfer-cut-sm {activeCategory === 'security' ? 'cyber-btn-primary text-white shadow-[0_0_10px_rgba(56,189,248,0.4)] font-black border-transparent' : 'cyber-card text-slate-400 border-slate-800 hover:text-white'}"
        on:click={() => setCategory('security')}
        type="button"
      >
        {$t('tab_security')}
      </button>
    </div>

    <!-- Rule Cards Grid with Real Thematic 3D Game Art -->
    <div class="grid grid-cols-1 gap-3">
      {#each filteredRules as rule (rule.id)}
        <div 
          class="cyber-card border border-slate-800/90 shadow-md overflow-hidden transition-all duration-300 hover:border-cyber-cyan/40 hover:shadow-[0_0_15px_rgba(0,240,255,0.12)] chamfer-cut-sm"
        >
          <!-- Main Card Content (Clickable to Expand in Place) -->
          <div 
            class="w-full text-left p-3.5 flex items-start gap-3 transition-colors active:bg-white/5 cursor-pointer select-none"
            on:click={() => toggleRule(rule.id)}
            on:keydown={(e) => e.key === 'Enter' && toggleRule(rule.id)}
            role="button"
            tabindex="0"
          >
            <!-- 3D Rendered Gaming Thumbnail -->
            <div class="relative w-16 h-16 sm:w-20 sm:h-20 flex-shrink-0 bg-black/60 border border-slate-700/80 overflow-hidden shadow-inner group-hover:scale-105 transition-transform chamfer-cut-sm">
              <img 
                src={rule.image} 
                alt={$t(rule.titleKey)}
                class="w-full h-full object-cover"
                loading="lazy"
                decoding="async"
              />
              <div class="absolute inset-0 bg-gradient-to-t from-black/70 to-transparent"></div>
            </div>

            <!-- Content Area -->
            <div class="flex flex-col min-w-0 flex-1">
              <div class="flex items-center justify-between gap-1">
                <span class="font-telemetry text-[9px] font-black uppercase px-1.5 py-0.2 border {rule.badgeColor} chamfer-cut-sm">
                  {rule.tag}
                </span>

                <span class="material-symbols-outlined text-[18px] text-slate-400 transition-transform duration-300 {expandedRule === rule.id ? 'rotate-180 text-cyber-red' : ''}">
                  keyboard_arrow_down
                </span>
              </div>

              <h4 class="font-headline text-xs sm:text-sm text-white uppercase font-black mt-1 tracking-wide">
                {$t(rule.titleKey)}
              </h4>

              <!-- Qonun ma'lumoti: yopiq holatda qisman (line-clamp-2), batafsil bosilganda shu oynaning o'zi kengayadi -->
              <div class="mt-1 font-telemetry text-xs leading-relaxed">
                {#if expandedRule === rule.id}
                  <!-- Kengaygan to'liq ma'lumot (takrorlanishsiz va alohida qutilarsiz) -->
                  <div class="space-y-2 text-slate-200 animate-fade-in">
                    <p class="leading-relaxed">
                      {$t(rule.descKey)}
                    </p>

                    <div class="space-y-1.5 pt-1 text-[11px] border-t border-slate-800">
                      <div class="flex items-start gap-1.5 text-cyber-emerald leading-snug">
                        <span class="material-symbols-outlined text-[15px] flex-shrink-0 mt-0.5">check_circle</span>
                        <span>
                          <strong class="font-bold uppercase tracking-wider text-cyber-emerald cyber-text-glow-emerald">{$t('allowed_tag')}:</strong>
                          <span class="text-emerald-300"> {$t(rule.allowedKey)}</span>
                        </span>
                      </div>

                      <div class="flex items-start gap-1.5 text-cyber-red leading-snug">
                        <span class="material-symbols-outlined text-[15px] flex-shrink-0 mt-0.5">cancel</span>
                        <span>
                          <strong class="font-bold uppercase tracking-wider text-cyber-red cyber-text-glow-red">{$t('forbidden_tag')}:</strong>
                          <span class="text-rose-300"> {$t(rule.forbiddenKey)}</span>
                        </span>
                      </div>
                    </div>
                  </div>
                {:else}
                  <!-- Qisman yopiq holat (faqat 2 qator) -->
                  <p class="text-slate-400 line-clamp-2">
                    {$t(rule.descKey)}
                  </p>
                {/if}
              </div>

              <!-- Batafsil / Yopish tugmasi -->
              <div class="mt-2.5 flex items-center gap-1 text-[10px] font-telemetry font-bold {expandedRule === rule.id ? 'text-cyber-red' : 'text-cyber-cyan'}">
                <span>{expandedRule === rule.id ? $t('collapse') : $t('click_for_details')}</span>
                <span class="material-symbols-outlined text-[14px] transition-transform duration-300 {expandedRule === rule.id ? 'rotate-180' : ''}">
                  {expandedRule === rule.id ? 'expand_less' : 'read_more'}
                </span>
              </div>
            </div>
          </div>
        </div>
      {/each}
    </div>
  </div>
</div>

<style>
  @keyframes fadeIn {
    from { opacity: 0; transform: translateY(-4px); }
    to { opacity: 1; transform: translateY(0); }
  }
  .animate-fade-in {
    animation: fadeIn 0.2s ease-out forwards;
  }
</style>
