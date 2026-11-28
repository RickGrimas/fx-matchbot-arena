<script>
  import { onMount, onDestroy } from 'svelte';
  import { t } from '../stores/i18nStore';
  import { needsOnboarding, handleOnboardingComplete, userLoading } from '../stores/userStore';
  import { playSfx, triggerHaptic } from '../stores/audioStore';

  let currentStep = 1;
  const totalSteps = 5;

  let form = {
    pubg_id: '',
    in_game_name: '',
    server: 'Yevropa',
    device: '90 FPS',
    fps: '90 FPS',
    play_style: 'Assaulter',
  };

  let errorMessage = '';
  let dynamicQuestions = [];
  let syncChannel = null;

  const serverOptions = [
    { id: 'Yevropa', label: '🇪🇺 YEVROPA (Europe)', desc: 'Frankfurt / Past ping' },
    { id: 'Yaqin Sharq', label: '🇦🇪 YAQIN SHARQ (Middle East)', desc: 'Dubai / O\'rta ping' },
    { id: 'Osiyo', label: '🇸🇬 OSIYO (Asia)', desc: 'Singapore / Sharqiy server' },
  ];

  const fpsOptions = [
    { id: '45 FPS', label: '⚡ 45 FPS (Kam quvvatli / Barqaror)', desc: 'Budjet smartfonlar va barqaror kadrlar' },
    { id: '60 FPS', label: '🎮 60 FPS (Standart / Smooth)', desc: 'O\'rtacha kuchli qurilmalar standarti' },
    { id: '90 FPS', label: '🔥 90 FPS (Ultra Smooth / Esports)', desc: 'Kibersport flagman smartfonlari' },
    { id: '120 FPS', label: '🚀 120 FPS (Extreme / Flagship)', desc: 'iPad Pro va eng yuqori toifadagi flagmanlar' },
  ];

  const roleOptions = [
    { id: 'Assaulter', label: '⚡ ASSAULTER (Shturm)', desc: 'M416, Beryl, yaqin masofadagi tajovuzkor jang' },
    { id: 'Sniper', label: '🎯 SNIPER (Snayper)', desc: 'AWM, Kar98k, M24, aniq va uzoq masofali o\'qlar' },
    { id: 'Support', label: '🛡️ SUPPORT (Taktik)', desc: 'Pozitsiya, timing va taktik yordam' },
  ];

  async function loadDynamicQuestions() {
    try {
      const res = await fetch('/api/v1/users/onboarding-questions');
      if (res.ok) {
        const data = await res.json();
        if (data && data.questions && data.questions.length > 0) {
          dynamicQuestions = data.questions;
        }
      }
    } catch (e) {
      console.warn("Dynamic onboarding questions error:", e);
    }
  }

  $: q1 = dynamicQuestions.find(q => q.step === 1 || q.field_name === 'pubg_id');
  $: q2 = dynamicQuestions.find(q => q.step === 2 || q.field_name === 'in_game_name');
  $: q3 = dynamicQuestions.find(q => q.step === 3 || q.field_name === 'server');
  $: q4 = dynamicQuestions.find(q => q.step === 4 || q.field_name === 'device');
  $: q5 = dynamicQuestions.find(q => q.step === 5 || q.field_name === 'play_style');

  $: activeServerOptions = (q3?.options && q3.options.length > 0)
    ? q3.options.map(o => ({ id: o.value || o.label, label: o.label, desc: o.value !== o.label ? o.value : '' }))
    : serverOptions;

  $: activeFpsOptions = (q4?.options && q4.options.length > 0)
    ? q4.options.map(o => ({ id: o.value || o.label, label: o.label, desc: o.value !== o.label ? o.value : '' }))
    : fpsOptions;

  $: activeRoleOptions = (q5?.options && q5.options.length > 0)
    ? q5.options.map(o => ({ id: o.value || o.label, label: o.label, desc: o.value !== o.label ? o.value : '' }))
    : roleOptions;

  onMount(() => {
    loadDynamicQuestions();

    if (typeof window !== 'undefined' && 'BroadcastChannel' in window) {
      try {
        syncChannel = new BroadcastChannel('fxtdm_onboarding');
        syncChannel.onmessage = (event) => {
          if (event.data?.type === 'ONBOARDING_UPDATED') {
            loadDynamicQuestions();
          }
        };
      } catch (e) {}
    }
  });

  onDestroy(() => {
    if (syncChannel) {
      try { syncChannel.close(); } catch (e) {}
    }
  });

  function handlePubgIdInput(e) {
    form.pubg_id = e.target.value.replace(/\D/g, '').slice(0, 10);
    if (errorMessage && /^\d{10}$/.test(form.pubg_id)) {
      errorMessage = '';
    }
  }

  function validateStep() {
    errorMessage = '';
    if (currentStep === 1) {
      const cleanId = form.pubg_id.trim();
      if (!/^\d{10}$/.test(cleanId)) {
        playSfx('error');
        errorMessage = $t('pubg_id_error') || `Iltimos, aynan 10 xonali PUBG ID raqamingizni kiriting! (Kiritilgan: ${cleanId.length} ta)`;
        return false;
      }
    } else if (currentStep === 2) {
      if (!form.in_game_name.trim() || form.in_game_name.trim().length < 2) {
        playSfx('error');
        errorMessage = 'Iltimos, o\'yindagi nikneymingizni kiriting (kamida 2 ta belgi)!';
        return false;
      }
    }
    return true;
  }

  function nextStep() {
    if (!validateStep()) return;
    playSfx('tap');
    triggerHaptic('light');
    if (currentStep < totalSteps) {
      currentStep++;
    } else {
      submitForm();
    }
  }

  function prevStep() {
    playSfx('tap');
    if (currentStep > 1) {
      currentStep--;
    }
  }

  async function submitForm() {
    errorMessage = '';
    const res = await handleOnboardingComplete(form);
    if (!res.success) {
      playSfx('error');
      errorMessage = res.error || 'Profilni saqlashda xatolik yuz berdi.';
    } else {
      playSfx('success');
      triggerHaptic('success');
    }
  }
</script>

{#if $needsOnboarding}
  <div class="fixed inset-0 z-50 flex items-center justify-center p-4 bg-cyber-void/90 backdrop-blur-md">
    <div class="relative w-full max-w-sm cyber-card shadow-neon-card p-5 overflow-hidden border border-cyber-red/50">
      <!-- Top Decorative Scanline & Progress Indicator -->
      <div class="absolute top-0 inset-x-0 h-1 bg-slate-800">
        <div 
          class="h-full bg-cyber-red shadow-neon-red transition-all duration-300"
          style="width: {(currentStep / totalSteps) * 100}%"
        ></div>
      </div>

      <!-- Header: Dossier Stencil -->
      <div class="flex items-center justify-between pb-3 pt-1 border-b border-slate-800 mb-4">
        <div class="flex items-center gap-2">
          <span class="w-2 h-2 bg-cyber-red shadow-neon-red"></span>
          <span class="font-headline text-xs uppercase tracking-wider text-white font-black cyber-text-glow-red">
            {$t('onboarding_title') || 'OPERATOR DOSYESI (PROFIL SOZLASH)'}
          </span>
        </div>
        <span class="font-mono text-xs font-bold text-cyber-cyan bg-cyber-void border border-cyber-cyan/40 px-2 py-0.5 chamfer-cut-sm">
          {currentStep} / {totalSteps}
        </span>
      </div>

      <!-- Dynamic Question Slides -->
      <div class="min-h-[220px] flex flex-col justify-between">
        {#if currentStep === 1}
          <!-- Slide 1: PUBG Mobile ID -->
          <div class="space-y-3 animate-fade-in">
            <div class="flex items-center gap-2 text-cyber-cyan">
              <span class="material-symbols-outlined text-[20px]">fingerprint</span>
              <span class="font-mono text-[11px] uppercase tracking-wider">{$t('step')} 01</span>
            </div>
            <h2 class="font-headline text-base text-white font-bold leading-snug">
              {q1?.title || q1?.title_uz || $t('q1_title') || "PUBG Mobile ID raqamingizni kiriting:"}
            </h2>
            <p class="font-telemetry text-xs text-slate-400">
              {q1?.description || $t('q1_sub') || "10 xonali raqamli UID"}
            </p>
            <div class="pt-2 space-y-1.5">
              <div class="flex items-center justify-between font-telemetry text-xs">
                <span class="text-slate-400 font-medium">10 xonali UID</span>
                <span class="text-cyber-cyan font-bold bg-cyber-void px-2 py-0.5 border border-cyber-cyan/40 chamfer-cut-sm">
                  {$t('namuna_label') || 'Namuna'}: 5192840192
                </span>
              </div>
              <input 
                type="text"
                inputmode="numeric"
                maxlength="10"
                value={form.pubg_id}
                on:input={handlePubgIdInput}
                placeholder="5192840192"
                class="w-full bg-cyber-void border border-slate-700 focus:border-cyber-cyan focus:shadow-neon-cyan/20 px-3 py-2.5 text-white font-telemetry text-[16px] sm:text-sm tracking-widest outline-none transition-colors chamfer-cut-sm"
                on:keydown={(e) => e.key === 'Enter' && nextStep()}
              />
            </div>
          </div>

        {:else if currentStep === 2}
          <!-- Slide 2: In-Game Nickname -->
          <div class="space-y-3 animate-fade-in">
            <div class="flex items-center gap-2 text-cyber-cyan">
              <span class="material-symbols-outlined text-[20px]">badge</span>
              <span class="font-mono text-[11px] uppercase tracking-wider">{$t('step')} 02</span>
            </div>
            <h2 class="font-headline text-base text-white font-bold leading-snug">
              {q2?.title || q2?.title_uz || $t('q2_title') || "O'yindagi nikneymingiz (In-game name):"}
            </h2>
            <p class="font-telemetry text-xs text-slate-400">
              {q2?.description || $t('q2_sub') || "O'yindagi rasmiy nikneymingiz (kamida 2 ta belgi)"}
            </p>
            <div class="pt-2">
              <input 
                type="text"
                bind:value={form.in_game_name}
                placeholder="Masalan: VORTEX_UZ"
                class="w-full bg-cyber-void border border-slate-700 focus:border-cyber-cyan focus:shadow-neon-cyan/20 px-3 py-2.5 text-white font-telemetry text-[16px] sm:text-sm tracking-wide outline-none transition-colors chamfer-cut-sm"
                on:keydown={(e) => e.key === 'Enter' && nextStep()}
              />
            </div>
          </div>

        {:else if currentStep === 3}
          <!-- Slide 3: Server Selection -->
          <div class="space-y-3 animate-fade-in">
            <div class="flex items-center gap-2 text-cyber-cyan">
              <span class="material-symbols-outlined text-[20px]">public</span>
              <span class="font-mono text-[11px] uppercase tracking-wider">{$t('step')} 03</span>
            </div>
            <h2 class="font-headline text-base text-white font-bold leading-snug">
              {q3?.title || q3?.title_uz || $t('q3_title') || "Qaysi serverda o'ynaysiz?"}
            </h2>
            {#if q3?.description}
              <p class="font-telemetry text-xs text-slate-400">{q3.description}</p>
            {/if}
            <div class="space-y-2 pt-1">
              {#each activeServerOptions as opt}
                <button 
                  class="w-full p-2.5 text-left border transition-all flex flex-col justify-center chamfer-cut-sm {form.server === opt.id ? 'bg-cyber-void border-2 border-cyber-red text-white shadow-neon-red/30' : 'bg-cyber-void/80 border border-slate-800 text-slate-300 hover:border-slate-700'}"
                  on:click={() => form.server = opt.id}
                  type="button"
                >
                  <span class="font-headline text-xs font-bold">{opt.label}</span>
                  {#if opt.desc}<span class="font-telemetry text-[10px] text-slate-400">{opt.desc}</span>{/if}
                </button>
              {/each}
            </div>
          </div>

        {:else if currentStep === 4}
          <!-- Slide 4: FPS Selection (45, 60, 90, 120 FPS) -->
          <div class="space-y-3 animate-fade-in">
            <div class="flex items-center gap-2 text-cyber-cyan">
              <span class="material-symbols-outlined text-[20px]">bolt</span>
              <span class="font-mono text-[11px] uppercase tracking-wider">{$t('step')} 04</span>
            </div>
            <h2 class="font-headline text-base text-white font-bold leading-snug">
              {q4?.title || q4?.title_uz || $t('q4_title') || "Asosiy qurilmangiz / FPS imkoniyati?"}
            </h2>
            {#if q4?.description}
              <p class="font-telemetry text-xs text-slate-400">{q4.description}</p>
            {/if}
            <div class="space-y-2 pt-1">
              {#each activeFpsOptions as opt}
                <button 
                  class="w-full p-2.5 text-left border transition-all flex flex-col justify-center chamfer-cut-sm {(form.fps === opt.id || form.device === opt.id) ? 'bg-cyber-void border-2 border-cyber-cyan text-white shadow-[0_0_12px_rgba(0,240,255,0.35)]' : 'bg-cyber-void/80 border border-slate-800 text-slate-300 hover:border-slate-700'}"
                  on:click={() => { form.device = opt.id; form.fps = opt.id; }}
                  type="button"
                >
                  <span class="font-headline text-xs font-bold">{opt.label}</span>
                  {#if opt.desc}<span class="font-telemetry text-[10px] text-slate-400">{opt.desc}</span>{/if}
                </button>
              {/each}
            </div>
          </div>

        {:else if currentStep === 5}
          <!-- Slide 5: Play Style / Role Selection -->
          <div class="space-y-3 animate-fade-in">
            <div class="flex items-center gap-2 text-cyber-cyan">
              <span class="material-symbols-outlined text-[20px]">swords</span>
              <span class="font-mono text-[11px] uppercase tracking-wider">{$t('step')} 05</span>
            </div>
            <h2 class="font-headline text-base text-white font-bold leading-snug">
              {q5?.title || q5?.title_uz || $t('q5_title') || "Jangovar uslubingiz va asosiy rolingiz?"}
            </h2>
            {#if q5?.description}
              <p class="font-telemetry text-xs text-slate-400">{q5.description}</p>
            {/if}
            <div class="space-y-2 pt-1">
              {#each activeRoleOptions as opt}
                <button 
                  class="w-full p-2.5 text-left border transition-all flex flex-col justify-center chamfer-cut-sm {form.play_style === opt.id ? 'bg-cyber-void border-2 border-cyber-red text-white shadow-neon-red/30' : 'bg-cyber-void/80 border border-slate-800 text-slate-300 hover:border-slate-700'}"
                  on:click={() => form.play_style = opt.id}
                  type="button"
                >
                  <span class="font-headline text-xs font-bold">{opt.label}</span>
                  {#if opt.desc}<span class="font-telemetry text-[10px] text-slate-400">{opt.desc}</span>{/if}
                </button>
              {/each}
            </div>
          </div>
        {/if}
      </div>

      <!-- Error alert -->
      {#if errorMessage}
        <div class="mt-3 p-2 bg-cyber-red/10 border border-cyber-red/60 text-cyber-red text-xs font-telemetry chamfer-cut-sm shadow-neon-red/20">
          {errorMessage}
        </div>
      {/if}

      <!-- Bottom Control Buttons -->
      <div class="flex items-center justify-between gap-2 mt-5 pt-3 border-t border-slate-800">
        {#if currentStep > 1}
          <button 
            class="px-3 py-2 bg-slate-800 hover:bg-slate-700 text-slate-300 font-mono text-[11px] uppercase transition-colors chamfer-cut-sm cursor-pointer"
            on:click={prevStep}
            type="button"
          >
            &lt; ORQAGA
          </button>
        {:else}
          <div></div>
        {/if}

        <button 
          class="cyber-btn-red flex-1 py-3 px-4 font-headline text-xs uppercase tracking-wider font-black chamfer-cut-sm shadow-neon-red flex items-center justify-center gap-1.5 cursor-pointer"
          on:click={nextStep}
          disabled={$userLoading}
          type="button"
        >
          {#if $userLoading}
            <span class="w-3 h-3 border-2 border-white border-t-transparent rounded-full animate-spin"></span>
            <span>SAQLANMOQDA...</span>
          {:else if currentStep === totalSteps}
            <span>{$t('finish_onboarding') || 'YAKUNLASH VA PROFILNI SAQLASH'}</span>
          {:else}
            <span>{$t('next_step') || 'KEYINGISI >'}</span>
          {/if}
        </button>
      </div>
    </div>
  </div>
{/if}
