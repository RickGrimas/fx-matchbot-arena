<script>
  import { createEventDispatcher, onMount, onDestroy } from 'svelte';
  import { adminFetch, isStealthPasskeyModalOpen, closeStealthPasskeyModal } from '../stores/adminAuthStore';
  import AdminIcon from './AdminIcon.svelte';

  export let isOpen = false;

  const dispatch = createEventDispatcher();

  let currStealthKey = '';
  let newStealthKey = '';
  let confirmStealthKey = '';

  let showCurr = false;
  let showNew = false;
  let showConfirm = false;

  let isLoading = false;
  let errorMessage = '';
  let successMessage = '';
  let toastMsg = '';

  // Password Complexity Evaluation
  $: pwdLengthOk = newStealthKey.length >= 8;
  $: pwdUpperOk = /[A-Z]/.test(newStealthKey);
  $: pwdLowerOk = /[a-z]/.test(newStealthKey);
  $: pwdDigitOk = /\d/.test(newStealthKey);
  $: pwdSpecialOk = /[!@#$%^&*(),.?":{}|<>\-_+=\[\]\\/`~]/.test(newStealthKey);
  $: pwdMatchOk = newStealthKey.length > 0 && newStealthKey === confirmStealthKey;
  $: pwdScore = [pwdLengthOk, pwdUpperOk, pwdLowerOk, pwdDigitOk, pwdSpecialOk].filter(Boolean).length;
  $: canSubmit = currStealthKey.trim().length > 0 && pwdScore === 5 && pwdMatchOk && !isLoading;

  function showToast(text) {
    toastMsg = text;
    setTimeout(() => {
      toastMsg = '';
    }, 2000);
  }

  async function pasteIntoInput(targetField) {
    if (typeof navigator !== 'undefined' && navigator.clipboard && navigator.clipboard.readText) {
      try {
        const text = await navigator.clipboard.readText();
        if (text && text.trim()) {
          if (targetField === 'curr') currStealthKey = text.trim();
          else if (targetField === 'new') newStealthKey = text.trim();
          else if (targetField === 'confirm') confirmStealthKey = text.trim();
          showToast("📋 Clipboarddan joylandi!");
          return;
        }
      } catch (_) {
        // clipboard access denied or not allowed
      }
    }
    showToast("⚠️ Brauzer ruxsat bermadi, qo'lda kiriting");
  }

  function resetForm() {
    currStealthKey = '';
    newStealthKey = '';
    confirmStealthKey = '';
    showCurr = false;
    showNew = false;
    showConfirm = false;
    errorMessage = '';
    successMessage = '';
    isLoading = false;
  }

  function handleClose() {
    resetForm();
    closeStealthPasskeyModal();
    dispatch('close');
  }

  function handleKeydown(e) {
    if (e.key === 'Escape' && isOpen) {
      handleClose();
    }
  }

  async function handleSubmit() {
    errorMessage = '';
    successMessage = '';

    const cleanCurr = currStealthKey.trim();
    const cleanNew = newStealthKey.trim();
    const cleanConfirm = confirmStealthKey.trim();

    if (!cleanCurr) {
      errorMessage = "Amaldagi joriy Maxfiy Xona stealth kodini kiriting";
      return;
    }

    if (pwdScore < 5) {
      errorMessage = "Yangi stealth kod xavfsizlik talablariga to'liq javob berishi kerak";
      return;
    }

    if (!pwdMatchOk) {
      errorMessage = "Yangi stealth kodlar bir-biriga mos kelmadi";
      return;
    }

    if (cleanCurr === cleanNew) {
      errorMessage = "Yangi stealth kod joriy koddan farq qilishi shart";
      return;
    }

    isLoading = true;

    try {
      const res = await adminFetch('/secret/change-stealth-passkey', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          current_passkey: cleanCurr,
          new_passkey: cleanNew,
          confirm_passkey: cleanConfirm
        })
      });

      const data = await res.json().catch(() => null);

      if (!res.ok) {
        throw new Error(data?.detail || "Maxfiy so'zni o'zgartirishda xatolik yuz berdi");
      }

      successMessage = data?.message || "Maxfiy Xona (Secret Room) stealth master kodi muvaffaqiyatli yangilandi!";
      dispatch('changed');

      setTimeout(() => {
        handleClose();
      }, 1800);

    } catch (err) {
      errorMessage = err.message || "Stealth kodni o'zgartirib bo'lmadi";
    } finally {
      isLoading = false;
    }
  }

  onMount(() => {
    if (typeof window !== 'undefined') {
      window.addEventListener('keydown', handleKeydown);
    }
  });

  onDestroy(() => {
    if (typeof window !== 'undefined') {
      window.removeEventListener('keydown', handleKeydown);
    }
  });
</script>

{#if isOpen}
  <!-- Backdrop -->
  <div
    class="fixed inset-0 z-50 bg-black/85 backdrop-blur-md flex items-center justify-center p-3 sm:p-4 select-none"
    role="dialog"
    aria-modal="true"
    tabindex="-1"
    on:click|self={handleClose}
    on:keydown={handleKeydown}
  >
    <!-- Modal Card -->
    <div
      class="w-full max-w-lg rounded-2xl bg-cyber-void border border-amber-500/40 shadow-[0_0_50px_rgba(245,158,11,0.2)] flex flex-col overflow-hidden animate-in fade-in zoom-in-95 duration-200"
    >
      <!-- Top Decorative Cyber Border Header -->
      <div class="h-1.5 w-full bg-gradient-to-r from-amber-400 via-rose-500 to-amber-500"></div>

      <!-- Header -->
      <div class="p-4 sm:p-5 border-b border-amber-500/20 flex items-center justify-between">
        <div class="flex items-center gap-3 min-w-0">
          <div class="w-10 h-10 rounded-xl bg-amber-500/20 border border-amber-500/50 flex items-center justify-center flex-shrink-0 shadow-neon-amber text-amber-300">
            <AdminIcon name="security" size={20} color="#fbbf24" />
          </div>
          <div class="min-w-0">
            <h3 class="font-headline font-black text-sm sm:text-base tracking-wider text-slate-100 uppercase truncate flex items-center gap-2">
              <span>Maxfiy Xona Yashirin So'zi</span>
              <span class="px-1.5 py-0.5 rounded text-[9px] font-mono font-bold bg-amber-500/20 text-amber-300 border border-amber-500/35">STEALTH</span>
            </h3>
            <p class="text-[10px] sm:text-[11px] font-mono text-amber-400/80 truncate">
              Secret Room Stealth Master kirish kodini (passkey) yangilash
            </p>
          </div>
        </div>

        <button
          type="button"
          on:click={handleClose}
          class="w-8 h-8 rounded-lg bg-slate-800/60 hover:bg-slate-700 border border-slate-700 text-slate-400 hover:text-slate-100 flex items-center justify-center transition-colors flex-shrink-0"
          title="Yopish (ESC)"
        >
          ✕
        </button>
      </div>

      <!-- Toast Feedback -->
      {#if toastMsg}
        <div class="px-4 py-1.5 bg-amber-500 text-slate-950 font-mono text-xs font-bold text-center">
          {toastMsg}
        </div>
      {/if}

      <!-- Body / Form -->
      <form on:submit|preventDefault={handleSubmit} class="p-4 sm:p-5 space-y-4 text-xs font-mono">
        <!-- Info Banner -->
        <div class="p-3 rounded-xl bg-amber-950/30 border border-amber-500/30 text-amber-200/90 text-[11px] leading-relaxed">
          🛡️ <b>DIQQAT:</b> Ushbu maxfiy so'z orqali Super Admin login oynasida paroli o'rniga kiritsa, 2FA OTP talab qilinmasdan to'g'ridan-to'g'ri <b>Maxfiy Xona (Secret Room)</b> va mutlaq boshqaruvga kiradi. Yangi so'zni xavfsiz saqlang!
        </div>

        <!-- Error Banner -->
        {#if errorMessage}
          <div class="p-3 rounded-xl bg-rose-500/15 border border-rose-500/40 text-rose-300 flex items-start gap-2 shadow-sm animate-shake">
            <span class="text-sm flex-shrink-0">⚠️</span>
            <span class="text-[11px] leading-tight font-medium">{errorMessage}</span>
          </div>
        {/if}

        <!-- Success Banner -->
        {#if successMessage}
          <div class="p-3 rounded-xl bg-emerald-500/15 border border-emerald-500/40 text-emerald-300 flex items-start gap-2 shadow-sm">
            <span class="text-sm flex-shrink-0">✅</span>
            <span class="text-[11px] leading-tight font-semibold">{successMessage}</span>
          </div>
        {/if}

        <!-- 1. Current Stealth Key -->
        <div class="space-y-1">
          <div class="flex items-center justify-between">
            <label for="stealth-current-key" class="block text-[10px] tracking-wider text-slate-300 font-bold uppercase">
              Joriy Stealth Kod <span class="text-rose-400">*</span>
            </label>
            <button
              type="button"
              on:click={() => pasteIntoInput('curr')}
              class="text-[10px] font-mono text-amber-400 hover:text-amber-200 bg-amber-900/40 hover:bg-amber-800/60 px-2 py-0.5 rounded border border-amber-500/40 transition-all flex items-center gap-1 active:scale-95"
              title="Clipboarddan joylash"
            >
              📋 Joylash
            </button>
          </div>
          <div class="relative">
            <input
              id="stealth-current-key"
              type={showCurr ? 'text' : 'password'}
              bind:value={currStealthKey}
              placeholder="Amaldagi Secret Room stealth kodi..."
              class="w-full px-3.5 py-2.5 rounded-xl bg-slate-900/90 border border-slate-700/80 focus:border-amber-400 focus:ring-1 focus:ring-amber-400 text-slate-100 placeholder-slate-500 outline-none transition-all pr-10 text-xs"
              required
              disabled={isLoading || Boolean(successMessage)}
            />
            <button
              type="button"
              on:click={() => showCurr = !showCurr}
              class="absolute right-3 top-2.5 text-slate-400 hover:text-amber-300 transition-colors"
              title={showCurr ? "Yashirish" : "Ko'rsatish"}
              tabindex="-1"
            >
              <AdminIcon name={showCurr ? 'visibility_off' : 'visibility'} size={16} />
            </button>
          </div>
        </div>

        <!-- 2. New Stealth Key -->
        <div class="space-y-1">
          <div class="flex items-center justify-between">
            <label for="stealth-new-key" class="block text-[10px] tracking-wider text-slate-300 font-bold uppercase">
              Yangi Stealth Kod <span class="text-amber-400">*</span>
            </label>
            <button
              type="button"
              on:click={() => pasteIntoInput('new')}
              class="text-[10px] font-mono text-amber-400 hover:text-amber-200 bg-amber-900/40 hover:bg-amber-800/60 px-2 py-0.5 rounded border border-amber-500/40 transition-all flex items-center gap-1 active:scale-95"
              title="Clipboarddan joylash"
            >
              📋 Joylash
            </button>
          </div>
          <div class="relative">
            <input
              id="stealth-new-key"
              type={showNew ? 'text' : 'password'}
              bind:value={newStealthKey}
              placeholder="Yangi kuchli stealth kalit..."
              class="w-full px-3.5 py-2.5 rounded-xl bg-slate-900/90 border border-slate-700/80 focus:border-amber-400 focus:ring-1 focus:ring-amber-400 text-slate-100 placeholder-slate-500 outline-none transition-all pr-10 text-xs"
              required
              disabled={isLoading || Boolean(successMessage)}
            />
            <button
              type="button"
              on:click={() => showNew = !showNew}
              class="absolute right-3 top-2.5 text-slate-400 hover:text-amber-300 transition-colors"
              title={showNew ? "Yashirish" : "Ko'rsatish"}
              tabindex="-1"
            >
              <AdminIcon name={showNew ? 'visibility_off' : 'visibility'} size={16} />
            </button>
          </div>
        </div>

        <!-- 3. Confirm New Stealth Key -->
        <div class="space-y-1">
          <div class="flex items-center justify-between">
            <label for="stealth-confirm-key" class="block text-[10px] tracking-wider text-slate-300 font-bold uppercase">
              Yangi Kodni Tasdiqlang <span class="text-amber-400">*</span>
            </label>
            <button
              type="button"
              on:click={() => pasteIntoInput('confirm')}
              class="text-[10px] font-mono text-amber-400 hover:text-amber-200 bg-amber-900/40 hover:bg-amber-800/60 px-2 py-0.5 rounded border border-amber-500/40 transition-all flex items-center gap-1 active:scale-95"
              title="Clipboarddan joylash"
            >
              📋 Joylash
            </button>
          </div>
          <div class="relative">
            <input
              id="stealth-confirm-key"
              type={showConfirm ? 'text' : 'password'}
              bind:value={confirmStealthKey}
              placeholder="Yangi kodni qayta kiriting..."
              class="w-full px-3.5 py-2.5 rounded-xl bg-slate-900/90 border border-slate-700/80 focus:border-amber-400 focus:ring-1 focus:ring-amber-400 text-slate-100 placeholder-slate-500 outline-none transition-all pr-10 text-xs"
              required
              disabled={isLoading || Boolean(successMessage)}
            />
            <button
              type="button"
              on:click={() => showConfirm = !showConfirm}
              class="absolute right-3 top-2.5 text-slate-400 hover:text-amber-300 transition-colors"
              title={showConfirm ? "Yashirish" : "Ko'rsatish"}
              tabindex="-1"
            >
              <AdminIcon name={showConfirm ? 'visibility_off' : 'visibility'} size={16} />
            </button>
          </div>
        </div>

        <!-- Password Complexity Meter -->
        <div class="p-3 rounded-xl bg-slate-900/80 border border-slate-800 text-[11px] font-mono space-y-2">
          <div class="flex justify-between items-center text-[10px]">
            <span class="text-slate-400">Stealth kod murakkabligi:</span>
            <span class="{pwdScore === 5 ? 'text-emerald-400 font-bold' : pwdScore >= 3 ? 'text-amber-400' : 'text-rose-400'}">
              {pwdScore === 5 ? 'MUKAMMAL (KUCHLI)' : pwdScore >= 3 ? 'O\'RTA' : 'ZAIF'}
            </span>
          </div>

          <div class="h-1.5 w-full bg-slate-800 rounded-full overflow-hidden flex gap-1">
            <div class="h-full flex-1 rounded-full {pwdLengthOk ? 'bg-emerald-500' : 'bg-slate-700'}"></div>
            <div class="h-full flex-1 rounded-full {pwdUpperOk ? 'bg-emerald-500' : 'bg-slate-700'}"></div>
            <div class="h-full flex-1 rounded-full {pwdLowerOk ? 'bg-emerald-500' : 'bg-slate-700'}"></div>
            <div class="h-full flex-1 rounded-full {pwdDigitOk ? 'bg-emerald-500' : 'bg-slate-700'}"></div>
            <div class="h-full flex-1 rounded-full {pwdSpecialOk ? 'bg-emerald-500' : 'bg-slate-700'}"></div>
          </div>

          <div class="grid grid-cols-2 gap-1 text-[10px] text-slate-400 pt-1">
            <span class="flex items-center gap-1 {pwdLengthOk ? 'text-emerald-400 font-bold' : ''}">
              {pwdLengthOk ? '✓' : '✗'} 8+ ta belgi
            </span>
            <span class="flex items-center gap-1 {pwdUpperOk ? 'text-emerald-400 font-bold' : ''}">
              {pwdUpperOk ? '✓' : '✗'} Katta harf (A-Z)
            </span>
            <span class="flex items-center gap-1 {pwdLowerOk ? 'text-emerald-400 font-bold' : ''}">
              {pwdLowerOk ? '✓' : '✗'} Kichik harf (a-z)
            </span>
            <span class="flex items-center gap-1 {pwdDigitOk ? 'text-emerald-400 font-bold' : ''}">
              {pwdDigitOk ? '✓' : '✗'} Raqam (0-9)
            </span>
            <span class="flex items-center gap-1 {pwdSpecialOk ? 'text-emerald-400 font-bold' : ''}">
              {pwdSpecialOk ? '✓' : '✗'} Maxsus belgi (!@#)
            </span>
            <span class="flex items-center gap-1 {pwdMatchOk ? 'text-emerald-400 font-bold' : 'text-slate-500'}">
              {pwdMatchOk ? '✓' : '✗'} Kodlar mos
            </span>
          </div>
        </div>

        <!-- Action Buttons -->
        <div class="flex items-center gap-2 pt-2">
          <button
            type="button"
            on:click={handleClose}
            disabled={isLoading}
            class="flex-1 py-2.5 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-300 font-headline font-bold text-xs transition-colors"
          >
            Bekor qilish
          </button>

          <button
            type="submit"
            disabled={!canSubmit}
            class="flex-1 py-2.5 rounded-xl bg-gradient-to-r from-amber-500 via-orange-500 to-rose-500 hover:from-amber-400 hover:to-rose-400 text-slate-950 font-headline font-black text-xs tracking-wider shadow-neon-amber transition-all flex items-center justify-center gap-1.5 disabled:opacity-40 disabled:cursor-not-allowed"
          >
            {#if isLoading}
              <div class="w-3.5 h-3.5 border-2 border-slate-950 border-t-transparent rounded-full animate-spin"></div>
              <span>Saqlanmoqda...</span>
            {:else}
              <AdminIcon name="security" size={14} color="#05080e" />
              <span>Stealth Kodni Saqlash</span>
            {/if}
          </button>
        </div>
      </form>
    </div>
  </div>
{/if}
