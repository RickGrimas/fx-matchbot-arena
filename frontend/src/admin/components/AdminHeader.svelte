<script>
  import {
    adminProfile,
    accessLevel,
    isStealthMaster,
    isSubAdmin,
    isDesktopView,
    logoutAdmin,
    openChangePasswordModal,
    openStealthPasskeyModal
  } from '../stores/adminAuthStore';
  import AdminIcon from './AdminIcon.svelte';

  export let isCompact = false;

  function handleLogout() {
    if (confirm("Admin paneldan chiqishni tasdiqlaysizmi?")) {
      logoutAdmin();
    }
  }
</script>

<header
  class="{isCompact ? 'h-12 px-3' : 'h-14 sm:h-16 px-3 sm:px-5 lg:px-6'} bg-cyber-void/95 backdrop-blur-xl border-b border-cyber-cyan/25 flex items-center justify-between sticky top-0 z-40 select-none shadow-[0_4px_20px_rgba(0,0,0,0.4)]"
>
  <!-- Brand & Status -->
  <div class="flex items-center gap-2.5 sm:gap-3 min-w-0">
    <div
      class="relative {isCompact ? 'w-8 h-8 text-xs' : 'w-9 h-9 sm:w-10 sm:h-10 text-xs sm:text-sm'} rounded-xl bg-cyber-surface border border-cyber-cyan/50 flex items-center justify-center font-headline font-black text-cyber-cyan shadow-neon-cyan flex-shrink-0"
    >
      FX
      <span class="absolute -top-1 -right-1 w-2.5 h-2.5 rounded-full bg-emerald-400 animate-pulse border-2 border-cyber-void"></span>
    </div>

    <div class="flex flex-col min-w-0">
      <div class="flex items-center gap-1.5 sm:gap-2 flex-wrap">
        <span class="font-headline font-black text-xs sm:text-sm lg:text-base tracking-wider text-slate-100 truncate">
          {#if $isSubAdmin}
            FX TDM <span class="text-cyber-cyan">APP</span>
          {:else}
            FX TDM <span class="text-cyber-cyan">HUB</span>
          {/if}
        </span>

        {#if $isStealthMaster}
          <span class="px-1.5 sm:px-2 py-0.5 rounded text-[9px] sm:text-[10px] font-mono font-bold bg-amber-500/20 text-amber-300 border border-cyber-cyan/40 shadow-neon-amber flex items-center gap-1">
            <AdminIcon name="shield" size={11} color="#fcd34d" />
            <span class="hidden xs:inline">BOSH ADMIN</span>
          </span>
        {:else if $adminProfile?.role === 'super_admin'}
          <span class="px-1.5 sm:px-2 py-0.5 rounded text-[9px] sm:text-[10px] font-mono font-bold bg-cyber-red/20 text-cyber-red border border-cyber-red/40 flex items-center gap-1">
            <AdminIcon name="shield" size={11} color="#ff0055" />
            <span class="hidden xs:inline">SUPER ADMIN</span>
          </span>
        {:else}
          <span class="px-1.5 sm:px-2 py-0.5 rounded text-[9px] sm:text-[10px] font-mono font-bold bg-cyber-cyan/20 text-cyber-cyan border border-cyber-cyan/40 flex items-center gap-1">
            <AdminIcon name="badge" size={11} color="#00f0ff" />
            <span>SUB-ADMIN</span>
          </span>
        {/if}

        {#if $isSubAdmin && $isDesktopView}
          <span class="hidden md:inline-flex items-center gap-1 px-2 py-0.5 rounded text-[10px] font-mono bg-cyber-surface border border-cyber-cyan/30 text-cyber-cyan/90">
            <AdminIcon name="smartphone" size={12} color="#00f0ff" />
            <span>Mobil Rejim</span>
          </span>
        {/if}
      </div>

      <span class="text-[10px] font-mono text-slate-400 truncate max-w-[180px] sm:max-w-xs">
        Operator: <span class="text-slate-200 font-semibold">{$adminProfile?.full_name || $adminProfile?.username || $adminProfile?.telegram_id || 'Autentifikatsiya qilingan'}</span>
      </span>
    </div>
  </div>

  <!-- Right Actions -->
  <div class="flex items-center gap-2 sm:gap-3 flex-shrink-0">
    <!-- TMA User App Link -->
    <a
      href="/"
      target="_blank"
      class="px-2.5 py-1.5 rounded-xl bg-cyber-cyan/10 hover:bg-cyber-cyan/20 border border-cyber-cyan/30 text-xs font-mono text-cyber-cyan hidden sm:flex items-center gap-1.5 transition-colors"
      title="O'yinchi Mini Appini yangi oynada ochish"
    >
      <AdminIcon name="sports_esports" size={14} color="#00f0ff" />
      <span>TMA O'yin</span>
    </a>

    <!-- Change Password Button -->
    <button type="button"
      on:click={openChangePasswordModal}
      class="px-2.5 sm:px-3 py-1.5 rounded-xl bg-cyber-cyan/10 hover:bg-cyber-cyan/20 border border-cyber-cyan/35 text-xs font-mono text-cyber-cyan flex items-center gap-1.5 transition-all shadow-sm active:scale-95"
      title="Shaxsiy hisob parolini o'zgartirish"
    >
      <AdminIcon name="key" size={14} color="#00f0ff" />
      <span class="hidden sm:inline">Parol</span>
    </button>

    <!-- Secret Room Stealth Key Button (Stealth Master only) -->
    {#if $isStealthMaster}
      <button type="button"
        on:click={openStealthPasskeyModal}
        class="px-2.5 sm:px-3 py-1.5 rounded-xl bg-amber-500/15 hover:bg-amber-500/25 border border-amber-500/40 text-xs font-mono text-amber-300 flex items-center gap-1.5 transition-all shadow-sm active:scale-95 shadow-neon-amber"
        title="Maxfiy Xona (Secret Room) yashirin so'zini o'zgartirish"
      >
        <AdminIcon name="security" size={14} color="#fcd34d" />
        <span class="hidden sm:inline">Stealth So'z</span>
      </button>
    {/if}

    <!-- Logout Button -->
    <button type="button"
      on:click={handleLogout}
      class="px-2.5 sm:px-3 py-1.5 rounded-xl bg-rose-500/15 hover:bg-rose-500/25 border border-rose-500/40 text-xs font-mono text-rose-400 flex items-center gap-1.5 transition-all shadow-sm active:scale-95"
      title="Tizimdan chiqish"
    >
      <AdminIcon name="logout" size={14} color="#fb7185" />
      <span class="hidden sm:inline">Chiqish</span>
    </button>
  </div>
</header>
