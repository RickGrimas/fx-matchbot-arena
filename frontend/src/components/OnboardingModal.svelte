<script>
  import { onMount, onDestroy } from 'svelte';
  import { t } from '../stores/i18nStore';
  import { needsOnboarding, handleOnboardingComplete, userLoading, currentUser } from '../stores/userStore';
  import { soundManager } from '../lib/audio/soundManager';
  import { getPublicOnboardingQuestions } from '../api/users';

  let currentStep = 1;
  let dynamicQuestions = [
    {
      step: 1,
      title: "O'yindagi nikneymingiz (In-game name):",
      title_uz: "O'yindagi nikneymingiz (In-game name):",
      field_name: "in_game_name",
      description: "FX ARENA va turnirlardagi rasmiy nikneymingiz (kamida 2 ta belgi)",
      options: []
    },
    {
      step: 2,
      title: "PUBG Mobile ID raqamingizni kiriting:",
      title_uz: "PUBG Mobile ID raqamingizni kiriting:",
      field_name: "pubg_id",
      description: "10 xonali raqamli UID (namuna: 5192840192)",
      options: []
    }
  ];

  let form = {
    in_game_name: '',
    pubg_id: '',
    server: 'Yevropa',
    device: '90 FPS',
    fps: '90 FPS',
    play_style: 'Assaulter',
  };

  let errorMessage = '';
  let syncChannel = null;

  async function loadQuestions() {
    try {
      const data = await getPublicOnboardingQuestions();
      if (data && data.questions && data.questions.length > 0) {
        dynamicQuestions = data.questions.sort((a, b) => (a.step || 0) - (b.step || 0));
      }
    } catch (e) {
      console.warn("Public onboarding questions fallback notice:", e);
    }
  }

  $: totalSteps = Math.max(dynamicQuestions.length, 1);
  $: activeQuestion = dynamicQuestions[currentStep - 1] || dynamicQuestions[0];
  $: currentFieldName = activeQuestion?.field_name || (currentStep === 1 ? 'in_game_name' : 'pubg_id');

  onMount(() => {
    loadQuestions();

    // Pre-populate sensible nickname suggestion from Telegram profile if empty
    if (!form.in_game_name && $currentUser) {
      form.in_game_name = $currentUser.in_game_name || $currentUser.first_name || $currentUser.username || '';
    }
    if (!form.pubg_id && $currentUser?.pubg_id) {
      form.pubg_id = $currentUser.pubg_id;
    }

    // Sync when Admin updates questions in real time
    if (typeof window !== 'undefined' && 'BroadcastChannel' in window) {
      try {
        syncChannel = new BroadcastChannel('fxtdm_onboarding');
        syncChannel.onmessage = (event) => {
          if (event.data?.type === 'ONBOARDING_UPDATED') {
            loadQuestions();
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
    form.pubg_id = e.target.value.replace(/\D/g, '').slice(0, 15);
    if (errorMessage && form.pubg_id.length >= 5) {
      errorMessage = '';
    }
  }

  function handleNicknameInput(e) {
    form.in_game_name = e.target.value.slice(0, 32);
    if (errorMessage && form.in_game_name.trim().length >= 2) {
      errorMessage = '';
    }
  }

  function handleCustomInput(fieldName, e) {
    form[fieldName] = e.target.value;
    if (errorMessage && form[fieldName].trim()) {
      errorMessage = '';
    }
  }

  function validateCurrentStep() {
    errorMessage = '';
    const field = currentFieldName;

    if (field === 'in_game_name') {
      const val = (form.in_game_name || '').trim();
      if (!val || val.length < 2) {
        soundManager.play('error');
        errorMessage = "Iltimos, o'yindagi rasmiy nikneymingizni kiriting (kamida 2 ta belgi)!";
        return false;
      }
    } else if (field === 'pubg_id') {
      const val = (form.pubg_id || '').trim();
      if (!val || !/^\d{5,15}$/.test(val)) {
        soundManager.play('error');
        errorMessage = `Iltimos, haqiqiy PUBG ID raqamingizni kiriting (kamida 5 ta raqam)!`;
        return false;
      }
    } else {
      // General custom field
      const val = (form[field] || '').trim();
      if (!val) {
        soundManager.play('error');
        errorMessage = "Iltimos, ushbu maydonni to'ldiring!";
        return false;
      }
    }
    return true;
  }

  function nextStep() {
    if (!validateCurrentStep()) return;
    soundManager.play('tap');

    if (currentStep < totalSteps) {
      currentStep++;
    } else {
      submitForm();
    }
  }

  function prevStep() {
    soundManager.play('tap');
    if (currentStep > 1) {
      currentStep--;
      errorMessage = '';
    }
  }

  function handleKeydown(e) {
    if (e.key === 'Enter') {
      e.preventDefault();
      nextStep();
    }
  }

  async function submitForm() {
    errorMessage = '';
    if (!validateCurrentStep()) return;

    const res = await handleOnboardingComplete({
      pubg_id: form.pubg_id.trim(),
      in_game_name: form.in_game_name.trim(),
      server: form.server || 'Yevropa',
      device: form.device || '90 FPS',
      fps: form.fps || '90 FPS',
      play_style: form.play_style || 'Assaulter',
    });

    if (res.success) {
      soundManager.play('victory');
    } else {
      soundManager.play('error');
      errorMessage = res.error || "Profilni saqlashda xatolik yuz berdi. Qaytadan urinib ko'ring.";
    }
  }
</script>

{#if $needsOnboarding}
  <!-- Fixed Fullscreen Modal Backdrop with Cyberpunk Tactical HUD -->
  <div class="fixed inset-0 z-50 flex items-center justify-center p-3 bg-black/85 backdrop-blur-md animate-fade-in overflow-y-auto">
    <div 
      class="relative w-full max-w-md bg-cyber-dark/95 border-2 border-cyber-cyan/50 p-5 rounded-2xl shadow-[0_0_35px_rgba(0,240,255,0.25)] flex flex-col justify-between my-auto"
      style="-webkit-transform-style: preserve-3d; touch-action: manipulation;"
    >
      <!-- Glowing Tactical HUD Corner Accents -->
      <div class="absolute -top-1 -left-1 w-4 h-4 border-t-2 border-l-2 border-cyber-cyan"></div>
      <div class="absolute -top-1 -right-1 w-4 h-4 border-t-2 border-r-2 border-cyber-cyan"></div>
      <div class="absolute -bottom-1 -left-1 w-4 h-4 border-b-2 border-l-2 border-cyber-cyan"></div>
      <div class="absolute -bottom-1 -right-1 w-4 h-4 border-b-2 border-r-2 border-cyber-cyan"></div>

      <!-- Header: Title & Step Stepper Progress -->
      <div>
        <div class="flex items-center justify-between pb-3 border-b border-slate-800">
          <div class="flex items-center gap-2">
            <span class="w-2.5 h-2.5 rounded-full bg-cyber-cyan animate-pulse shadow-[0_0_8px_#00f0ff]"></span>
            <span class="font-headline text-xs font-black tracking-widest text-cyber-cyan uppercase">
              KIBER PASPORT SHAKLLANTIRISH
            </span>
          </div>
          <span class="font-mono text-xs font-bold text-slate-400 bg-slate-900/80 px-2 py-0.5 rounded-md border border-slate-800">
            {currentStep} / {totalSteps}
          </span>
        </div>

        <!-- Step Indicator Bar -->
        <div class="w-full bg-slate-800/80 h-1 rounded-full mt-3 overflow-hidden">
          <div 
            class="bg-gradient-to-r from-cyber-cyan to-emerald-400 h-full transition-all duration-300"
            style="width: {(currentStep / totalSteps) * 100}%"
          ></div>
        </div>
      </div>

      <!-- Body: Dynamic Question View -->
      <div class="py-5 min-h-[170px] flex flex-col justify-center">
        <!-- Step Badge & Question Title -->
        <div class="space-y-1 mb-4">
          <div class="flex items-center gap-1.5 text-cyber-cyan font-mono text-[11px] font-bold tracking-wider uppercase">
            <span>QADAM {currentStep < 10 ? `0${currentStep}` : currentStep}</span>
            <span>•</span>
            <span class="text-slate-400">PROFIL ANKETASI</span>
          </div>
          <h2 class="font-headline text-base font-black text-white leading-snug">
            {activeQuestion?.title || activeQuestion?.title_uz || "Savol"}
          </h2>
          {#if activeQuestion?.description}
            <p class="font-mono text-xs text-slate-400 mt-1">
              {activeQuestion.description}
            </p>
          {/if}
        </div>

        <!-- Input Field Display based on field type -->
        {#if currentFieldName === 'in_game_name'}
          <!-- Field 1: In-Game Nickname Input -->
          <div class="space-y-2">
            <div class="relative">
              <input
                type="text"
                class="w-full bg-cyber-void/90 border-2 border-slate-700 focus:border-cyber-cyan rounded-xl px-4 py-3.5 text-white font-headline font-bold text-sm outline-none transition-all placeholder:text-slate-500 shadow-inner"
                placeholder="Masalan: Vortex_Pro"
                value={form.in_game_name}
                on:input={handleNicknameInput}
                on:keydown={handleKeydown}
                maxlength="32"
              />
              <span class="absolute right-3.5 top-3.5 text-[11px] font-mono text-slate-500">
                {form.in_game_name.length}/32
              </span>
            </div>
            <p class="text-[10px] font-mono text-slate-400">
              💡 Turnirlar, liderlar jadvali va sovrinlar yuborishda shu nik ko'rsatiladi.
            </p>
          </div>

        {:else if currentFieldName === 'pubg_id'}
          <!-- Field 2: PUBG Mobile ID (Numeric only) -->
          <div class="space-y-2">
            <div class="relative">
              <input
                type="text"
                inputmode="numeric"
                class="w-full bg-cyber-void/90 border-2 border-slate-700 focus:border-cyber-cyan rounded-xl px-4 py-3.5 text-white font-mono font-bold text-base outline-none transition-all placeholder:text-slate-500 tracking-wider shadow-inner"
                placeholder="Masalan: 5192840192"
                value={form.pubg_id}
                on:input={handlePubgIdInput}
                on:keydown={handleKeydown}
                maxlength="15"
              />
              <span class="absolute right-3.5 top-3.5 text-[11px] font-mono text-cyber-cyan font-bold">
                {form.pubg_id.length > 0 ? `${form.pubg_id.length} ta raqam` : 'UID'}
              </span>
            </div>
            <p class="text-[10px] font-mono text-slate-400">
              🎯 PUBG Mobile o'yiningizdagi 10 xonali UID raqamingiz. UC va sovrinlar shu ID ga yuboriladi.
            </p>
          </div>

        {:else if activeQuestion?.options && activeQuestion.options.length > 0}
          <!-- Optional custom question with options -->
          <div class="grid grid-cols-1 gap-2 pt-1">
            {#each activeQuestion.options as opt}
              <button
                type="button"
                on:click={() => { form[currentFieldName] = opt.value || opt.label; }}
                class="w-full p-3 rounded-xl border text-left transition-all font-headline font-bold text-xs flex items-center justify-between {form[currentFieldName] === (opt.value || opt.label) ? 'bg-cyber-cyan/15 border-cyber-cyan text-white shadow-[0_0_12px_rgba(0,240,255,0.3)]' : 'bg-cyber-void/80 border-slate-800 text-slate-300 hover:border-slate-700'}"
              >
                <span>{opt.label}</span>
                {#if form[currentFieldName] === (opt.value || opt.label)}
                  <span class="text-cyber-cyan font-bold">✓</span>
                {/if}
              </button>
            {/each}
          </div>

        {:else}
          <!-- Generic fallback text input -->
          <div class="space-y-2">
            <input
              type="text"
              class="w-full bg-cyber-void/90 border-2 border-slate-700 focus:border-cyber-cyan rounded-xl px-4 py-3.5 text-white font-headline font-bold text-sm outline-none transition-all"
              value={form[currentFieldName] || ''}
              on:input={(e) => handleCustomInput(currentFieldName, e)}
              on:keydown={handleKeydown}
            />
          </div>
        {/if}

        <!-- Error Notification -->
        {#if errorMessage}
          <div class="mt-3.5 p-2.5 rounded-xl bg-rose-500/15 border border-rose-500/50 text-rose-300 text-xs font-mono flex items-center gap-2 animate-shake">
            <span class="text-rose-400 font-bold">⚠️</span>
            <span>{errorMessage}</span>
          </div>
        {/if}
      </div>

      <!-- Footer Action Buttons -->
      <div class="flex items-center justify-between gap-3 pt-3 border-t border-slate-800">
        {#if currentStep > 1}
          <button
            type="button"
            on:click={prevStep}
            class="px-4 py-3 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-300 font-headline font-bold text-xs uppercase tracking-wider transition-all active:scale-95"
          >
            &lt; ORQAGA
          </button>
        {:else}
          <div class="text-[11px] font-mono text-slate-500">
            FX ARENA V2
          </div>
        {/if}

        <button
          type="button"
          on:click={nextStep}
          disabled={$userLoading}
          class="flex-1 py-3 px-5 rounded-xl bg-gradient-to-r from-cyber-cyan via-teal-400 to-emerald-400 hover:opacity-90 text-black font-headline font-black text-xs uppercase tracking-wider shadow-[0_0_20px_rgba(0,240,255,0.35)] flex items-center justify-center gap-2 transition-transform active:scale-95 disabled:opacity-50"
        >
          {#if $userLoading}
            <span class="w-4 h-4 border-2 border-black border-t-transparent rounded-full animate-spin"></span>
            <span>SAQLANMOQDA...</span>
          {:else if currentStep === totalSteps}
            <span>PROFILNI YARATISH 🚀</span>
          {:else}
            <span>KEYINGISI &gt;</span>
          {/if}
        </button>
      </div>
    </div>
  </div>
{/if}
