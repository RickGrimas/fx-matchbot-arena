<script>
  import { createEventDispatcher, onMount, onDestroy } from 'svelte';
  import { adminFetch, isChangePasswordOpen, closeChangePasswordModal } from '../stores/adminAuthStore';
  import AdminIcon from './AdminIcon.svelte';

  export let isOpen = false;

  const dispatch = createEventDispatcher();

  let currentPassword = '';
  let newPassword = '';
  let confirmPassword = '';

  let showCurrent = false;
  let showNew = false;
  let showConfirm = false;

  let isLoading = false;
  let errorMessage = '';
  let successMessage = '';

  // Password Complexity Evaluation
  $: pwdLengthOk = newPassword.length >= 8;
  $: pwdUpperOk = /[A-Z]/.test(newPassword);
  $: pwdLowerOk = /[a-z]/.test(newPassword);
  $: pwdDigitOk = /\d/.test(newPassword);
  $: pwdSpecialOk = /[!@#$%^&*(),.?":{}|<>\-_+=\[\]\\/`~]/.test(newPassword);
  $: pwdMatchOk = newPassword.length > 0 && newPassword === confirmPassword;
  $: pwdScore = [pwdLengthOk, pwdUpperOk, pwdLowerOk, pwdDigitOk, pwdSpecialOk].filter(Boolean).length;
  $: canSubmit = currentPassword.trim().length > 0 && pwdScore === 5 && pwdMatchOk && !isLoading;

  function resetForm() {
    currentPassword = '';
    newPassword = '';
    confirmPassword = '';
    showCurrent = false;
    showNew = false;
    showConfirm = false;
    errorMessage = '';
    successMessage = '';
    isLoading = false;
  }

  function handleClose() {
    resetForm();
    closeChangePasswordModal();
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

    if (!currentPassword.trim()) {
      errorMessage = "Amaldagi joriy parolingizni kiriting";
      return;
    }

    if (pwdScore < 5) {
      errorMessage = "Yangi parol xavfsizlik talablariga to'liq javob berishi kerak";
      return;
    }

    if (!pwdMatchOk) {
      errorMessage = "Yangi parollar bir-biriga mos kelmadi";
      return;
    }

    if (currentPassword.trim() === newPassword.trim()) {
      errorMessage = "Yangi parol joriy paroldan farq qilishi shart";
      return;
    }

    isLoading = true;

    try {
      const res = await adminFetch('/admin/auth/change-password', {
        method: 'POST',
        body: JSON.stringify({
          current_password: currentPassword.trim(),
          new_password: newPassword.trim(),
          confirm_password: confirmPassword.trim()
        })
      });

      const data = await res.json().catch(() => null);

      if (!res.ok) {
        throw new Error(data?.detail || "Parolni o'zgartirishda xatolik yuz berdi");
      }

      successMessage = "Parolingiz muvaffaqiyatli yangilandi! Yangi parolingiz tizimda saqlandi.";
      setTimeout(() => {
        handleClose();
      }, 1600);

    } catch (err) {
      errorMessage = err.message || "Parolni o'zgartirib bo'lmadi";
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
      class="w-full max-w-md rounded-2xl bg-cyber-void border border-cyber-cyan/35 shadow-[0_0_50px_rgba(0,240,255,0.15)] flex flex-col overflow-hidden animate-in fade-in zoom-in-95 duration-200"
    >
      <!-- Top Decorative Cyber Border Header -->
      <div class="h-1 w-full bg-gradient-to-r from-cyber-cyan via-amber-400 to-rose-500"></div>

      <!-- Header -->
      <div class="p-4 sm:p-5 border-b border-cyber-cyan/20 flex items-center justify-between">
        <div class="flex items-center gap-3 min-w-0">
          <div class="w-10 h-10 rounded-xl bg-cyber-cyan/10 border border-cyber-cyan/40 flex items-center justify-center flex-shrink-0 shadow-neon-cyan">
            <AdminIcon name="key" size={20} color="#00f0ff" />
          </div>
          <div class="min-w-0">
            <h3 class="font-headline font-black text-sm sm:text-base tracking-wider text-slate-100 uppercase truncate">
              Parolni O'zgartirish
            </h3>
            <p class="text-[10px] sm:text-[11px] font-mono text-slate-400 truncate">
              Shaxsiy hisobingiz uchun yangi xavfsiz parol o'rnating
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

      <!-- Body / Form -->
      <form on:submit|preventDefault={handleSubmit} class="p-4 sm:p-5 space-y-3.5 text-xs font-mono">
        <!-- Error Banner -->
        {#if errorMessage}
          <div class="p-3 rounded-xl bg-rose-500/15 border border-rose-500/40 text-rose-300 flex items-start gap-2 shadow-sm animate-shake">
            <span class="text-sm flex-shrink-0">⚠️</span>
            <span class="text-[11px] leading-tight">{errorMessage}</span>
          </div>
        {/if}

        <!-- Success Banner -->
        {#if successMessage}
          <div class="p-3 rounded-xl bg-emerald-500/15 border border-emerald-500/40 text-emerald-300 flex items-start gap-2 shadow-sm">
            <span class="text-sm flex-shrink-0">✅</span>
            <span class="text-[11px] leading-tight font-semibold">{successMessage}</span>
          </div>
        {/if}

        <!-- 1. Current Password -->
        <div class="space-y-1">
          <label for="admin-current-pwd" class="block text-[10px] tracking-wider text-slate-300 font-bold uppercase">
            Joriy Parol <span class="text-rose-400">*</span>
          </label>
          <div class="relative">
            <input
              id="admin-current-pwd"
              type={showCurrent ? 'text' : 'password'}
              bind:value={currentPassword}
              placeholder="Amaldagi parolingizni kiriting..."
              class="w-full px-3.5 py-2.5 rounded-xl bg-slate-900/90 border border-slate-700/80 focus:border-cyber-cyan focus:ring-1 focus:ring-cyber-cyan text-slate-100 placeholder-slate-500 outline-none transition-all pr-10 text-xs"
              required
              disabled={isLoading || Boolean(successMessage)}
            />
            <button
              type="button"
              on:click={() => showCurrent = !showCurrent}
              class="absolute right-3 top-2.5 text-slate-400 hover:text-cyber-cyan transition-colors"
              title={showCurrent ? "Parolni yashirish" : "Parolni ko'rsatish"}
              tabindex="-1"
            >
              <AdminIcon name={showCurrent ? 'visibility_off' : 'visibility'} size={16} />
            </button>
          </div>
        </div>

        <!-- 2. New Password -->
        <div class="space-y-1">
          <label for="admin-new-pwd" class="block text-[10px] tracking-wider text-slate-300 font-bold uppercase">
            Yangi Parol <span class="text-cyber-cyan">*</span>
          </label>
          <div class="relative">
            <input
              id="admin-new-pwd"
              type={showNew ? 'text' : 'password'}
              bind:value={newPassword}
              placeholder="Yangi kuchli parolni kiriting..."
              class="w-full px-3.5 py-2.5 rounded-xl bg-slate-900/90 border border-slate-700/80 focus:border-cyber-cyan focus:ring-1 focus:ring-cyber-cyan text-slate-100 placeholder-slate-500 outline-none transition-all pr-10 text-xs"
              required
              disabled={isLoading || Boolean(successMessage)}
            />
            <button
              type="button"
              on:click={() => showNew = !showNew}
              class="absolute right-3 top-2.5 text-slate-400 hover:text-cyber-cyan transition-colors"
              title={showNew ? "Parolni yashirish" : "Parolni ko'rsatish"}
              tabindex="-1"
            >
              <AdminIcon name={showNew ? 'visibility_off' : 'visibility'} size={16} />
            </button>
          </div>
        </div>

        <!-- 3. Confirm New Password -->
        <div class="space-y-1">
          <label for="admin-confirm-pwd" class="block text-[10px] tracking-wider text-slate-300 font-bold uppercase">
            Yangi Parolni Tasdiqlang <span class="text-cyber-cyan">*</span>
          </label>
          <div class="relative">
            <input
              id="admin-confirm-pwd"
              type={showConfirm ? 'text' : 'password'}
              bind:value={confirmPassword}
              placeholder="Yangi parolni qayta kiriting..."
              class="w-full px-3.5 py-2.5 rounded-xl bg-slate-900/90 border border-slate-700/80 focus:border-cyber-cyan focus:ring-1 focus:ring-cyber-cyan text-slate-100 placeholder-slate-500 outline-none transition-all pr-10 text-xs"
              required
              disabled={isLoading || Boolean(successMessage)}
            />
            <button
              type="button"
              on:click={() => showConfirm = !showConfirm}
              class="absolute right-3 top-2.5 text-slate-400 hover:text-cyber-cyan transition-colors"
              title={showConfirm ? "Parolni yashirish" : "Parolni ko'rsatish"}
              tabindex="-1"
            >
              <AdminIcon name={showConfirm ? 'visibility_off' : 'visibility'} size={16} />
            </button>
          </div>
        </div>

        <!-- Password Complexity Meter -->
        <div class="p-3 rounded-xl bg-slate-900/80 border border-slate-800 text-[11px] font-mono space-y-2">
          <div class="flex justify-between items-center text-[10px]">
            <span class="text-slate-400">Xavfsizlik darajasi:</span>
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
              {pwdMatchOk ? '✓' : '✗'} Parollar mos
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
            class="flex-1 py-2.5 rounded-xl bg-gradient-to-r from-cyber-cyan to-blue-500 hover:from-cyan-400 hover:to-blue-400 text-cyber-void font-headline font-black text-xs tracking-wider shadow-neon-cyan transition-all flex items-center justify-center gap-1.5 disabled:opacity-40 disabled:cursor-not-allowed"
          >
            {#if isLoading}
              <div class="w-3.5 h-3.5 border-2 border-cyber-void border-t-transparent rounded-full animate-spin"></div>
              <span>Saqlanmoqda...</span>
            {:else}
              <AdminIcon name="key" size={14} color="#05080e" />
              <span>Parolni Saqlash</span>
            {/if}
          </button>
        </div>
      </form>
    </div>
  </div>
{/if}
