<script>
  import { onMount } from 'svelte';
  import { activeTab, navigateTo } from '../stores/navStore';
  import { tasksSummary, tasksList, loadTasks } from '../stores/taskStore';
  import { currentUser } from '../stores/userStore';
  import { t } from '../stores/i18nStore';
  import { playSfx, triggerHaptic } from '../stores/audioStore';

  export let forceOpen = false;

  let isOpen = false;

  $: if (forceOpen) {
    isOpen = true;
  }

  const SESSION_KEY = 'fx_missions_popup_session_shown';

  onMount(() => {
    // Har gal o'yinchi ilovaga kirganda (yangi sessiya) kirgan zahoti bir marta ko'rsatiladi
    let alreadyShownThisSession = false;
    try {
      alreadyShownThisSession = sessionStorage.getItem(SESSION_KEY) === 'true';
    } catch (e) {
      alreadyShownThisSession = false;
    }

    if (!alreadyShownThisSession) {
      // Kirgan zahoti tezkor va silliq ochilish (250ms delay)
      setTimeout(() => {
        isOpen = true;
        playSfx('modal_open');
        try {
          sessionStorage.setItem(SESSION_KEY, 'true');
        } catch (e) {}

        triggerHaptic('warning');
      }, 250);
    }
  });

  function closePopup() {
    playSfx('modal_close');
    isOpen = false;
    triggerHaptic('light');
  }

  function handleGoToMissions() {
    playSfx('click_heavy');
    isOpen = false;
    navigateTo('tasks');
    triggerHaptic('medium');
  }
</script>

{#if isOpen}
  <div 
    class="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/85 backdrop-blur-md animate-fade-in"
    on:click|self={closePopup}
    on:keydown={(e) => e.key === 'Escape' && closePopup()}
    role="dialog"
    aria-modal="true"
    tabindex="-1"
  >
    <!-- Modal Card Container with Tactical Esports HUD -->
    <div 
      class="relative w-full max-w-[350px] sm:max-w-[380px] rounded-2xl overflow-hidden border-2 border-cyber-cyan/70 shadow-[0_0_45px_rgba(0,240,255,0.4)] flex flex-col animate-scale-up group select-none bg-[#070d17]"
      style="min-height: 480px;"
    >
      <!-- Background Image Covering the Entire Card -->
      <div class="absolute inset-0 z-0">
        <img 
          src="/images/tactical_missions_banner.jpg" 
          alt="Tactical Missions" 
          class="w-full h-full object-cover object-center transition-transform duration-700 ease-out group-hover:scale-105"
          loading="lazy"
          decoding="async"
        />
        <!-- Atmospheric Cyber Overlays for High Contrast Text Legibility -->
        <div class="absolute inset-0 bg-gradient-to-b from-black/90 via-black/55 to-black/90"></div>
        <!-- Scanlines and Ambient Glow -->
        <div class="absolute inset-0 opacity-15 pointer-events-none bg-[radial-gradient(ellipse_at_center,_var(--tw-gradient-stops))] from-cyan-500/25 via-transparent to-transparent"></div>
        <!-- Grid pattern overlay -->
        <div class="absolute inset-0 bg-[linear-gradient(rgba(0,240,255,0.03)_1px,transparent_1px),linear-gradient(90deg,rgba(0,240,255,0.03)_1px,transparent_1px)] bg-[size:24px_24px] pointer-events-none"></div>
      </div>

      <!-- Top Neon Highlight Line -->
      <div class="absolute top-0 inset-x-0 h-[2.5px] bg-gradient-to-r from-transparent via-cyan-400 to-transparent shadow-[0_0_12px_#00f0ff] z-20"></div>

      <!-- Tactical Corner HUD Brackets -->
      <div class="absolute top-2.5 left-2.5 w-3 h-3 border-t-2 border-l-2 border-cyan-400/80 pointer-events-none z-20"></div>
      <div class="absolute bottom-2.5 left-2.5 w-3 h-3 border-b-2 border-l-2 border-cyan-400/80 pointer-events-none z-20"></div>
      <div class="absolute bottom-2.5 right-2.5 w-3 h-3 border-b-2 border-r-2 border-cyan-400/80 pointer-events-none z-20"></div>

      <!-- Close Button (X) -->
      <button 
        type="button"
        on:click={closePopup}
        class="absolute top-3 right-3 z-30 w-8 h-8 rounded-full bg-black/60 border border-slate-700/80 hover:border-cyan-400/80 flex items-center justify-center text-slate-300 hover:text-white transition-all cursor-pointer backdrop-blur-sm active:scale-95 shadow-md"
        aria-label="Close"
      >
        <span class="material-symbols-outlined text-[19px]">close</span>
      </button>

      <!-- Content Layer: All Text Overlaid Inside the Image -->
      <div class="relative z-10 flex flex-col justify-between h-full p-5 sm:p-6 text-center flex-1">
        
        <!-- Upper Section: Badge, Title & Description -->
        <div class="flex flex-col items-center pt-1">
          <!-- Event Badge with Pulse Indicator -->
          <div class="inline-flex items-center gap-1.5 px-3 py-1 text-[9px] font-mono font-black uppercase tracking-widest text-amber-300 bg-amber-500/20 backdrop-blur-md rounded-full border border-amber-500/50 shadow-[0_0_12px_rgba(245,158,11,0.3)] mb-2.5">
            <span class="w-1.5 h-1.5 rounded-full bg-amber-400 animate-ping"></span>
            <span>{$t('special_daily_event') || 'MAXSUS KUNLIK VOQEA'}</span>
          </div>

          <!-- Main Title -->
          <h2 class="font-headline text-xl sm:text-2xl font-black text-white uppercase tracking-wider cyber-text-glow-gold drop-shadow-[0_2px_8px_rgba(0,0,0,0.9)]">
            {$t('missions_title') || 'TAKTIK MISSIYALAR'}
          </h2>

          <!-- Glowing divider -->
          <div class="w-14 h-[2px] bg-gradient-to-r from-transparent via-cyan-400 to-transparent my-2 shadow-[0_0_8px_#00e5ff]"></div>

          <!-- Description Text inside a frosted cyber glass capsule -->
          <div class="mt-1 px-3.5 py-2.5 rounded-xl bg-black/50 backdrop-blur-md border border-cyan-500/30 shadow-[0_4px_20px_rgba(0,0,0,0.6)]">
            <p class="font-mono text-xs text-slate-200 leading-relaxed drop-shadow-md">
              {@html $t('popup_missions_desc') || "Vazifalarni bajaring va har kuni <span class='text-cyan-300 font-bold'>+Coins</span> hamda Omad Barabaniga <span class='text-amber-300 font-bold'>+Spin Urinishlarini</span> qo'lga kiriting!"}
            </p>
          </div>
        </div>

        <!-- Center Space: Visual breathing room revealing the 3D glowing tactical crate and light beams -->
        <div class="my-auto py-6 sm:py-8 flex items-center justify-center pointer-events-none">
          <div class="w-11 h-11 rounded-full border border-cyan-400/40 animate-pulse flex items-center justify-center opacity-75 shadow-[0_0_15px_rgba(0,240,255,0.3)]">
            <span class="material-symbols-outlined text-cyan-300 text-lg">military_tech</span>
          </div>
        </div>

        <!-- Lower Section: Action Buttons (Kept and Refined) -->
        <div class="flex flex-col items-center w-full gap-2.5">
          <!-- Primary CTA Button -->
          <button 
            type="button"
            on:click={handleGoToMissions}
            class="w-full py-3 px-5 rounded-xl bg-gradient-to-r from-[#0284c7] via-[#00f0ff] to-[#0284c7] hover:brightness-110 text-slate-950 font-headline text-xs sm:text-sm font-black uppercase tracking-wider flex items-center justify-center gap-2 shadow-[0_0_25px_rgba(0,240,255,0.6)] cursor-pointer hover:scale-[1.02] active:scale-95 transition-all duration-200 border border-cyan-200/50"
          >
            <span>{$t('go_to_missions_btn') || "MISSIYALARGA O'TISH"}</span>
            <span class="material-symbols-outlined text-[18px]">arrow_forward</span>
          </button>

          <!-- Secondary Dismiss Link -->
          <button 
            type="button"
            on:click={closePopup}
            class="text-[11px] font-mono text-slate-400 hover:text-white transition-colors cursor-pointer py-1 px-3 rounded hover:bg-white/5 active:scale-95"
          >
            {$t('dismiss_later') || 'Keyinroq bajaraman'}
          </button>
        </div>

      </div>
    </div>
  </div>
{/if}
