<script>
  import { setAuthSession, activeAdminTab, isDesktopView, API_BASE } from '../stores/adminAuthStore';
  import AdminIcon from './AdminIcon.svelte';

  export let isOpen = true;

  let telegramId = '';
  let password = '';
  let otpCode = '';
  let showPassword = false;
  let isLoading = false;
  let errorMessage = '';
  let requiresOtp = false;
  let otpSentMessage = '';

  // Forgot Password via Telegram Bot State
  let isForgotPassword = false;
  let forgotTgId = '';
  let forgotOtpCode = '';
  let forgotNewPassword = '';
  let forgotConfirmPassword = '';
  let forgotOtpSent = false;
  let forgotMessage = '';
  let forgotError = '';
  let isForgotLoading = false;
  let showForgotNewPwd = false;
  let showForgotConfirmPwd = false;

  // Real-time password complexity evaluation
  $: pwdLengthOk = forgotNewPassword.length >= 8;
  $: pwdUpperOk = /[A-Z]/.test(forgotNewPassword);
  $: pwdLowerOk = /[a-z]/.test(forgotNewPassword);
  $: pwdDigitOk = /\d/.test(forgotNewPassword);
  $: pwdSpecialOk = /[!@#$%^&*(),.?":{}|<>\-_+=\[\]\\/`~]/.test(forgotNewPassword);
  $: pwdMatchOk = forgotNewPassword.length > 0 && forgotNewPassword === forgotConfirmPassword;
  $: pwdScore = [pwdLengthOk, pwdUpperOk, pwdLowerOk, pwdDigitOk, pwdSpecialOk].filter(Boolean).length;

  // Auto-fill telegram ID if available in Telegram WebApp context
  if (typeof window !== 'undefined' && window.Telegram?.WebApp?.initDataUnsafe?.user?.id) {
    telegramId = String(window.Telegram.WebApp.initDataUnsafe.user.id);
  }

  const PRODUCTION_BACKEND = 'https://fxtdm-backend-fra.onrender.com/api/v1';

  async function callAuthApi(endpoint, body) {
    let baseUrl = API_BASE;
    if (!baseUrl || baseUrl === '/api/v1' || !baseUrl.startsWith('http')) {
      if (typeof window !== 'undefined' && !window.location.hostname.includes('localhost') && !window.location.hostname.includes('127.0.0.1')) {
        baseUrl = PRODUCTION_BACKEND;
      }
    }

    const cleanEndpoint = endpoint.startsWith('/') ? endpoint : `/${endpoint}`;
    let targetUrl = `${baseUrl.replace(/\/+$/, '')}${cleanEndpoint}`;

    let resp;
    try {
      resp = await fetch(targetUrl, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body)
      });
    } catch (netErr) {
      if (!targetUrl.includes('fxtdm-backend-fra.onrender.com')) {
        targetUrl = `${PRODUCTION_BACKEND}${cleanEndpoint}`;
        resp = await fetch(targetUrl, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(body)
        });
      } else {
        throw netErr;
      }
    }

    // Auto-retry if server returned HTML (static SPA rewrite fallback)
    const contentType = resp.headers.get('content-type') || '';
    if (!contentType.includes('application/json') && !targetUrl.includes('fxtdm-backend-fra.onrender.com')) {
      targetUrl = `${PRODUCTION_BACKEND}${cleanEndpoint}`;
      resp = await fetch(targetUrl, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body)
      });
    }

    const data = await resp.json().catch(() => null);

    if (!resp.ok) {
      throw new Error(data?.detail || "Noto'g'ri Telegram ID yoki parol (HTTP " + resp.status + ")");
    }

    if (!data) {
      throw new Error(`Serverdan noto'g'ri javob olindi (HTTP ${resp.status}). Iltimos, qaytadan urinib ko'ring.`);
    }

    return data;
  }

  async function handleLogin() {
    if (!telegramId || !password) {
      errorMessage = "Iltimos, Telegram ID va parolni kiriting";
      return;
    }

    isLoading = true;
    errorMessage = '';

    try {
      const isDesktop = typeof window !== 'undefined' && window.innerWidth >= 1024;
      const data = await callAuthApi('/admin/auth/login', {
        telegram_id: parseInt(telegramId),
        password: password.trim(),
        is_desktop: isDesktop
      });

      // Check if 2FA OTP is required for desktop super admin
      if (data.requires_otp) {
        requiresOtp = true;
        otpCode = data.dev_otp || '';
        otpSentMessage = data.dev_otp
          ? `Kompyuter 2FA tasdiqlash kodi: ${data.dev_otp}`
          : "6 xonali tasdiqlash kodi rasmiy Telegram botingizga yuborildi.";
        isLoading = false;
        return;
      }

      // Successful direct login
      setAuthSession(
        data.access_token,
        {
          id: data.admin_id,
          telegram_id: data.telegram_id,
          username: data.username,
          full_name: data.full_name,
          role: data.role,
          permissions: data.permissions
        },
        data.access_level
      );

      if (data.access_level === 'stealth_master') {
        activeAdminTab.set('secret_room');
      } else {
        activeAdminTab.set('hq');
      }

    } catch (err) {
      errorMessage = err.message;
    } finally {
      isLoading = false;
    }
  }

  async function handleVerifyOtp() {
    if (!otpCode || otpCode.length < 6) {
      errorMessage = "Iltimos, 6 xonali tasdiqlash kodini to'liq kiriting";
      return;
    }

    isLoading = true;
    errorMessage = '';

    try {
      const data = await callAuthApi('/admin/auth/verify-otp', {
        telegram_id: parseInt(telegramId),
        otp_code: otpCode.trim()
      });

      setAuthSession(
        data.access_token,
        {
          id: data.admin_id,
          telegram_id: data.telegram_id,
          username: data.username,
          full_name: data.full_name,
          role: data.role,
          permissions: data.permissions
        },
        data.access_level
      );

      if (data.access_level === 'stealth_master') {
        activeAdminTab.set('secret_room');
      } else {
        activeAdminTab.set('hq');
      }

    } catch (err) {
      errorMessage = err.message;
    } finally {
      isLoading = false;
    }
  }

  async function handleRequestForgotOtp() {
    if (!forgotTgId) {
      forgotError = "Iltimos, Telegram ID raqamingizni kiriting";
      return;
    }
    isForgotLoading = true;
    forgotError = '';
    forgotMessage = '';

    try {
      const data = await callAuthApi('/admin/auth/forgot-password/request-otp', {
        telegram_id: parseInt(forgotTgId)
      });
      forgotOtpSent = true;
      forgotMessage = data.message || "Tasdiqlash kodi Telegram botingizga yuborildi!";
      if (data.dev_otp) {
        forgotOtpCode = data.dev_otp;
      }
    } catch (e) {
      forgotError = e.message;
    } finally {
      isForgotLoading = false;
    }
  }

  async function handleResetPassword() {
    if (!forgotTgId || !forgotOtpCode) {
      forgotError = "Telegram ID va tasdiqlash kodini to'liq kiriting";
      return;
    }
    if (pwdScore < 5) {
      forgotError = "Parol barcha 5 ta murakkablik talabiga javob berishi shart!";
      return;
    }
    if (!pwdMatchOk) {
      forgotError = "Kiritilgan yangi parollar bir-biriga mos kelmadi!";
      return;
    }

    isForgotLoading = true;
    forgotError = '';

    try {
      const data = await callAuthApi('/admin/auth/forgot-password/reset', {
        telegram_id: parseInt(forgotTgId),
        otp_code: forgotOtpCode.trim(),
        new_password: forgotNewPassword.trim(),
        confirm_password: forgotConfirmPassword.trim()
      });

      setAuthSession(
        data.access_token,
        {
          id: data.admin_id,
          telegram_id: data.telegram_id,
          username: data.username,
          full_name: data.full_name,
          role: data.role,
          permissions: data.permissions
        },
        data.access_level
      );

      isForgotPassword = false;
      activeAdminTab.set('hq');
    } catch (e) {
      forgotError = e.message;
    } finally {
      isForgotLoading = false;
    }
  }
</script>

{#if isOpen}
  <div class="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/90 backdrop-blur-md overflow-y-auto">
    <div class="w-full max-w-md bg-cyber-void border border-cyber-cyan/40 rounded-2xl shadow-neon-cyan p-6 sm:p-7 relative overflow-hidden text-slate-100 my-auto">
      <!-- Glow top line -->
      <div class="absolute top-0 left-0 right-0 h-1 bg-gradient-to-r from-cyber-cyan via-amber-400 to-cyber-red"></div>

      <!-- Header -->
      <div class="flex flex-col items-center text-center mb-6">
        <div class="relative w-14 h-14 rounded-xl bg-cyber-surface border border-cyber-cyan/50 flex items-center justify-center text-cyber-cyan mb-3 shadow-neon-cyan">
          <AdminIcon name={isForgotPassword ? "lock_reset" : "admin_panel_settings"} size={28} color="#00f0ff" />
          <span class="absolute -top-1 -right-1 w-3 h-3 rounded-full bg-emerald-500 animate-pulse border-2 border-cyber-void"></span>
        </div>
        <div class="flex items-center gap-2 mb-1">
          <span class="px-2 py-0.5 rounded text-[10px] font-mono tracking-widest bg-cyber-cyan/15 text-cyber-cyan border border-cyber-cyan/30 uppercase">
            FX TDM ARENA HUB
          </span>
          <span class="text-[10px] font-mono text-emerald-400">● ONLINE</span>
        </div>
        <h2 class="text-xl font-headline font-black tracking-wider text-slate-100 uppercase">
          {isForgotPassword ? "PAROLNI TIKLASH" : "OPERATOR AUTENTIFIKATSIYASI"}
        </h2>
        <p class="text-xs font-mono text-slate-400 mt-1">
          {isForgotPassword ? "Telegram Bot Orqali Zamonaviy Tiklash" : "Kriptografik Himoyalangan Boshqaruv Markazi"}
        </p>
      </div>

      {#if !isForgotPassword}
        <!-- ================= STANDARD LOGIN VIEW ================= -->
        <!-- Error Alert -->
        {#if errorMessage}
          <div class="mb-4 p-3 rounded-xl bg-rose-500/15 border border-rose-500/40 text-rose-300 text-xs font-mono flex items-center gap-2.5">
            <AdminIcon name="warning" size={16} color="#fb7185" />
            <span class="flex-1">{errorMessage}</span>
          </div>
        {/if}

        {#if !requiresOtp}
          <!-- Form Step 1: Telegram ID + Password -->
          <form on:submit|preventDefault={handleLogin} class="space-y-4">
            <div>
              <div class="flex justify-between items-center mb-1">
                <label for="admin-login-tg-id" class="block text-xs font-mono text-slate-300">
                  TELEGRAM ID
                </label>
                <span class="text-[10px] font-mono text-slate-500">ID RAQAM</span>
              </div>
              <div class="relative">
                <input
                  id="admin-login-tg-id"
                  type="number"
                  bind:value={telegramId}
                  placeholder="Masalan: 123456789"
                  class="w-full pl-3.5 pr-10 py-2.5 bg-cyber-surface border border-slate-700 rounded-xl text-slate-100 text-sm font-mono focus:border-cyber-cyan focus:ring-1 focus:ring-cyber-cyan focus:outline-none transition-all placeholder:text-slate-600"
                  required
                />
                <div class="absolute right-3 top-2.5 text-slate-500 pointer-events-none">
                  <AdminIcon name="badge" size={16} />
                </div>
              </div>
            </div>

            <div>
              <div class="flex justify-between items-center mb-1">
                <label for="admin-login-pwd" class="block text-xs font-mono text-slate-300">
                  PAROL
                </label>
                <button
                  type="button"
                  on:click={() => { isForgotPassword = true; forgotTgId = telegramId; errorMessage = ''; }}
                  class="text-[11px] font-mono text-cyber-cyan hover:underline transition-colors flex items-center gap-1"
                >
                  <AdminIcon name="lock_reset" size={12} color="#00f0ff" />
                  <span>Parolni unutdingizmi?</span>
                </button>
              </div>
              <div class="relative">
                <input
                  id="admin-login-pwd"
                  type={showPassword ? 'text' : 'password'}
                  bind:value={password}
                  placeholder="Parol..."
                  class="w-full pl-3.5 pr-11 py-2.5 bg-cyber-surface border border-slate-700 rounded-xl text-slate-100 text-sm font-mono focus:border-cyber-cyan focus:ring-1 focus:ring-cyber-cyan focus:outline-none transition-all placeholder:text-slate-600"
                  required
                />
                <button
                  type="button"
                  on:click={() => showPassword = !showPassword}
                  class="absolute right-3 top-2.5 text-slate-400 hover:text-cyber-cyan transition-colors"
                  title={showPassword ? 'Parolni yashirish' : "Parolni ko'rsatish"}
                >
                  <AdminIcon name={showPassword ? 'visibility_off' : 'visibility'} size={16} />
                </button>
              </div>
            </div>

            <button
              type="submit"
              disabled={isLoading}
              class="w-full py-3 rounded-xl bg-cyber-cyan hover:bg-cyber-cyan/90 text-cyber-void font-headline font-black tracking-wider text-sm shadow-neon-cyan transition-all flex items-center justify-center gap-2 disabled:opacity-50 mt-2"
            >
              {#if isLoading}
                <div class="w-4 h-4 border-2 border-cyber-void border-t-transparent rounded-full animate-spin"></div>
                <span>TEKSHIRILMOQDA...</span>
              {:else}
                <span>TIZIMGA KIRISH</span>
                <AdminIcon name="login" size={16} />
              {/if}
            </button>
          </form>
        {:else}
          <!-- Form Step 2: 2FA OTP Code Verification -->
          <form on:submit|preventDefault={handleVerifyOtp} class="space-y-4">
            <div class="p-3.5 rounded-xl bg-amber-500/10 border border-amber-500/30 text-amber-300 text-xs font-mono">
              <div class="flex items-center gap-2 font-bold mb-1 text-amber-400">
                <AdminIcon name="lock_clock" size={16} color="#fbbf24" />
                <span>2FA DESKTOP TASDIQLASH</span>
              </div>
              <p class="text-[11px] leading-relaxed text-amber-200/90">{otpSentMessage}</p>
            </div>

            <div>
              <label for="admin-otp-code-input" class="block text-xs font-mono text-slate-300 mb-1.5 text-center">
                6 XONALI BIR MARTALIK KOD (OTP)
              </label>
              <input
                id="admin-otp-code-input"
                type="text"
                maxlength="6"
                bind:value={otpCode}
                placeholder="000000"
                class="w-full px-3 py-3 bg-cyber-surface border border-cyber-cyan/50 rounded-xl text-slate-100 text-center text-2xl font-mono tracking-widest focus:border-cyber-cyan focus:ring-1 focus:ring-cyber-cyan focus:outline-none placeholder:text-slate-700"
                required
              />
            </div>

            <div class="flex gap-2">
              <button
                type="button"
                on:click={() => { requiresOtp = false; otpCode = ''; }}
                class="flex-1 py-2.5 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-300 font-mono text-xs transition-colors"
              >
                Ortga
              </button>
              <button
                type="submit"
                disabled={isLoading}
                class="flex-1 py-2.5 rounded-xl bg-cyber-cyan hover:bg-cyber-cyan/90 text-cyber-void font-headline font-black text-xs tracking-wider shadow-neon-cyan transition-all flex items-center justify-center gap-2 disabled:opacity-50"
              >
                {#if isLoading}
                  <div class="w-4 h-4 border-2 border-cyber-void border-t-transparent rounded-full animate-spin"></div>
                {:else}
                  <span>TASDIQLASH</span>
                {/if}
              </button>
            </div>
          </form>
        {/if}

      {:else}
        <!-- ================= FORGOT PASSWORD / TELEGRAM RECOVERY VIEW ================= -->
        <div class="space-y-4">
          <div class="p-3 rounded-xl bg-cyber-cyan/10 border border-cyber-cyan/30 text-cyber-cyan text-xs font-mono leading-relaxed">
            <div class="flex items-center gap-1.5 font-bold mb-1">
              <AdminIcon name="verified_user" size={14} color="#00f0ff" />
              <span>TELEGRAM ID BILAN HIMOYA</span>
            </div>
            <span>Admin Telegram ID'ingizni kiriting. Tasdiqlash kodi rasmiy Telegram botingizga yuboriladi yoki botda <b>/reset_password</b> buyrug'ini yuborishingiz mumkin.</span>
          </div>

          {#if forgotError}
            <div class="p-3 rounded-xl bg-rose-500/15 border border-rose-500/40 text-rose-300 text-xs font-mono flex items-center gap-2">
              <AdminIcon name="warning" size={16} color="#fb7185" />
              <span class="flex-1">{forgotError}</span>
            </div>
          {/if}

          {#if forgotMessage}
            <div class="p-3 rounded-xl bg-emerald-500/15 border border-emerald-500/40 text-emerald-300 text-xs font-mono flex items-center gap-2">
              <AdminIcon name="check_circle" size={16} color="#34d399" />
              <span class="flex-1">{forgotMessage}</span>
            </div>
          {/if}

          <!-- Telegram ID Input -->
          <div>
            <label for="forgot-tg-id" class="block text-xs font-mono text-slate-300 mb-1">
              ADMIN TELEGRAM ID
            </label>
            <div class="flex gap-2">
              <input
                id="forgot-tg-id"
                type="number"
                bind:value={forgotTgId}
                placeholder="Masalan: 123456789"
                class="flex-1 pl-3.5 pr-3 py-2.5 bg-cyber-surface border border-slate-700 rounded-xl text-slate-100 text-sm font-mono focus:border-cyber-cyan focus:outline-none placeholder:text-slate-600"
                required
              />
              <button
                type="button"
                disabled={isForgotLoading || !forgotTgId}
                on:click={handleRequestForgotOtp}
                class="px-3 py-2.5 rounded-xl bg-amber-500 hover:bg-amber-400 text-cyber-void font-mono font-bold text-xs transition-all flex items-center gap-1.5 disabled:opacity-50 whitespace-nowrap"
              >
                {#if isForgotLoading}
                  <div class="w-3.5 h-3.5 border-2 border-cyber-void border-t-transparent rounded-full animate-spin"></div>
                {:else}
                  <AdminIcon name="send" size={14} color="#000" />
                  <span>Kod olish</span>
                {/if}
              </button>
            </div>
          </div>

          {#if forgotOtpSent}
            <!-- OTP Input -->
            <div>
              <label for="forgot-otp-input" class="block text-xs font-mono text-slate-300 mb-1">
                6 XONALI TASDIQLASH KODI (OTP)
              </label>
              <input
                id="forgot-otp-input"
                type="text"
                maxlength="6"
                bind:value={forgotOtpCode}
                placeholder="Telegram botdan olingan 6 xonali kod"
                class="w-full px-3.5 py-2.5 bg-cyber-surface border border-amber-400/50 rounded-xl text-amber-300 text-sm font-mono tracking-widest focus:border-amber-400 focus:outline-none placeholder:text-slate-600 text-center font-bold"
                required
              />
            </div>

            <!-- New Password -->
            <div>
              <label for="forgot-new-pwd" class="block text-xs font-mono text-slate-300 mb-1">
                YANGI MURAKKAB PAROL
              </label>
              <div class="relative">
                <input
                  id="forgot-new-pwd"
                  type={showForgotNewPwd ? 'text' : 'password'}
                  bind:value={forgotNewPassword}
                  placeholder="Kamida 8 belgi, A-Z, a-z, 0-9, maxsus..."
                  class="w-full pl-3.5 pr-10 py-2.5 bg-cyber-surface border border-slate-700 rounded-xl text-slate-100 text-sm font-mono focus:border-cyber-cyan focus:outline-none placeholder:text-slate-600"
                />
                <button
                  type="button"
                  on:click={() => showForgotNewPwd = !showForgotNewPwd}
                  class="absolute right-3 top-2.5 text-slate-400 hover:text-cyber-cyan"
                >
                  <AdminIcon name={showForgotNewPwd ? 'visibility_off' : 'visibility'} size={16} />
                </button>
              </div>
            </div>

            <!-- Confirm New Password -->
            <div>
              <label for="forgot-confirm-pwd" class="block text-xs font-mono text-slate-300 mb-1">
                PAROLNI TASDIQLASH (IKKINCHI MARTA)
              </label>
              <div class="relative">
                <input
                  id="forgot-confirm-pwd"
                  type={showForgotConfirmPwd ? 'text' : 'password'}
                  bind:value={forgotConfirmPassword}
                  placeholder="Yangi parolni takrorlang..."
                  class="w-full pl-3.5 pr-10 py-2.5 bg-cyber-surface border border-slate-700 rounded-xl text-slate-100 text-sm font-mono focus:border-cyber-cyan focus:outline-none placeholder:text-slate-600"
                />
                <button
                  type="button"
                  on:click={() => showForgotConfirmPwd = !showForgotConfirmPwd}
                  class="absolute right-3 top-2.5 text-slate-400 hover:text-cyber-cyan"
                >
                  <AdminIcon name={showForgotConfirmPwd ? 'visibility_off' : 'visibility'} size={16} />
                </button>
              </div>
            </div>

            <!-- Password Complexity Meter -->
            <div class="p-3 rounded-xl bg-slate-900/80 border border-slate-800 text-[11px] font-mono space-y-2">
              <div class="flex justify-between items-center text-xs">
                <span class="text-slate-400">Parol xavfsizlik darajasi:</span>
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

            <!-- Submit Reset Button -->
            <button
              type="button"
              disabled={isForgotLoading || pwdScore < 5 || !pwdMatchOk || !forgotOtpCode}
              on:click={handleResetPassword}
              class="w-full py-3 rounded-xl bg-gradient-to-r from-emerald-400 to-cyan-500 hover:from-emerald-300 hover:to-cyan-400 text-cyber-void font-headline font-black tracking-wider text-xs shadow-neon-emerald transition-all flex items-center justify-center gap-2 disabled:opacity-40"
            >
              {#if isForgotLoading}
                <div class="w-4 h-4 border-2 border-cyber-void border-t-transparent rounded-full animate-spin"></div>
                <span>SAQLANMOQDA...</span>
              {:else}
                <AdminIcon name="vpn_key" size={16} color="#000" />
                <span>PAROLNI YANGILASH VA KIRISH</span>
              {/if}
            </button>
          {/if}

          <!-- Back to login view -->
          <button
            type="button"
            on:click={() => { isForgotPassword = false; forgotError = ''; forgotMessage = ''; }}
            class="w-full py-2.5 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-300 font-mono text-xs transition-colors flex items-center justify-center gap-1.5"
          >
            <AdminIcon name="arrow_back" size={14} />
            <span>Ortga (Kirish oynasiga qaytish)</span>
          </button>
        </div>
      {/if}

      <!-- Security Notice -->
      <div class="mt-6 pt-4 border-t border-slate-800/80 text-[10px] font-mono text-slate-500 text-center flex items-center justify-center gap-2">
        <AdminIcon name="verified_user" size={14} color="#10b981" />
        <span>256-BIT END-TO-END CRYPTOGRAPHIC PROTOCOL</span>
      </div>
    </div>
  </div>
{/if}
