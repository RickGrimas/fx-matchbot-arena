<script>
  import { activeAdminTab, hasPermission, isStealthMaster } from '../stores/adminAuthStore';
  import AdminIcon from './AdminIcon.svelte';

  const navItems = [
    {
      id: 'hq',
      label: 'Asosiy HQ & Boshqaruv',
      sublabel: 'Statistika, Bannerlar, Qoidalar, Sub-Adminlar',
      icon: 'dashboard',
      badge: 'HQ',
      perm: null // accessible to all authenticated admins
    },
    {
      id: 'tournaments',
      label: 'Musobaqalar & Arxiv',
      sublabel: 'Vaqt nazorati, Sovrinlar fondi va Excel',
      icon: 'trophy',
      badge: 'CUP',
      perm: 'can_manage_seasons'
    },
    {
      id: 'tasks',
      label: 'Taktik Missiyalar',
      sublabel: 'Vazifalar yaratish, Skrinshotlar va Bonuslar',
      icon: 'target',
      badge: 'TASKS',
      perm: 'can_manage_tasks'
    },
    {
      id: 'cards',
      label: '25 PUBG Kartochkalari',
      sublabel: 'Ochilish narxlari, Limitlar va Ehtimolliklar',
      icon: 'widgets',
      badge: 'CARDS',
      perm: 'can_manage_cards'
    },
    {
      id: 'spin_decoy',
      label: 'Omad Barabani',
      sublabel: "Sovg'alar katalogi va ehtimolliklar",
      icon: 'wheel',
      badge: 'WHEEL',
      perm: 'can_manage_spin_decoy'
    },
    {
      id: 'bot',
      label: 'AI & Telegram Bot',
      sublabel: 'Master kalitlar, Menyu, Referal, Xabar',
      icon: 'bot',
      badge: 'AI BOT',
      perm: 'can_manage_bot'
    },
    {
      id: 'secret_room',
      label: 'Maxfiy Xona (Secret Room)',
      sublabel: 'RNG Matritsa, VIP, Super Admin & Kripto',
      icon: 'security',
      badge: 'STEALTH',
      perm: null,
      stealthOnly: true
    }
  ];

  function selectTab(id) {
    activeAdminTab.set(id);
  }

  function isItemVisible(item) {
    if (item.stealthOnly) {
      return $isStealthMaster;
    }
    if (item.id === 'bot') {
      return hasPermission('can_manage_bot') || hasPermission('can_broadcast') || hasPermission('can_manage_ai') || hasPermission('can_manage_referrals');
    }
    if (item.id === 'tournaments') {
      return !item.perm || hasPermission(item.perm) || hasPermission('can_manage_tournaments') || hasPermission('*');
    }
    if (item.id === 'tasks') {
      return !item.perm || hasPermission(item.perm) || hasPermission('*');
    }
    if (item.id === 'cards') {
      return !item.perm || hasPermission(item.perm) || hasPermission('*');
    }
    if (!item.perm) return true;
    return hasPermission(item.perm);
  }
</script>

<aside class="w-72 lg:w-80 bg-cyber-void/95 backdrop-blur-md border-r border-cyber-cyan/20 flex flex-col justify-between p-3.5 select-none h-full overflow-y-auto flex-shrink-0 sticky top-0 z-20">
  <!-- Nav links -->
  <div class="space-y-2">
    <div class="px-3 py-1.5 flex items-center justify-between text-[10px] font-mono tracking-widest text-slate-400 uppercase">
      <span>Tizim Bo'limlari</span>
      <span class="text-cyber-cyan/70 font-bold">NAV v2.6</span>
    </div>

    <div class="space-y-1.5">
      {#each navItems as item}
        {#if isItemVisible(item)}
          <button
            type="button"
            on:click={() => selectTab(item.id)}
            class="w-full text-left p-3 rounded-xl flex items-center gap-3 transition-all relative overflow-hidden group {$activeAdminTab === item.id ? 'bg-cyber-surface border border-cyber-cyan/50 shadow-neon-cyan text-cyber-cyan' : 'text-slate-300 hover:bg-slate-800/50 hover:text-white border border-transparent'}"
          >
            {#if $activeAdminTab === item.id}
              <div class="absolute left-0 top-0 bottom-0 w-1.5 bg-cyber-cyan shadow-[0_0_8px_#00f0ff]"></div>
            {/if}

            <div class="w-9 h-9 rounded-lg flex items-center justify-center flex-shrink-0 transition-colors {$activeAdminTab === item.id ? 'bg-cyber-cyan/20 text-cyber-cyan' : 'bg-slate-800/60 text-slate-400 group-hover:text-slate-200'}">
              <AdminIcon name={item.icon} size={19} color={$activeAdminTab === item.id ? '#00f0ff' : 'currentColor'} />
            </div>

            <div class="flex flex-col min-w-0 flex-1">
              <div class="flex items-center justify-between gap-1">
                <span class="text-xs font-bold font-headline tracking-wide truncate {$activeAdminTab === item.id ? 'text-white' : 'text-slate-200'}">
                  {item.label}
                </span>
                <span class="text-[9px] font-mono px-1.5 py-0.2 rounded {$activeAdminTab === item.id ? 'bg-cyber-cyan/20 text-cyber-cyan border border-cyber-cyan/30' : 'bg-slate-800 text-slate-400'}">
                  {item.badge}
                </span>
              </div>
              <span class="text-[10px] font-mono text-slate-400 truncate mt-0.5">
                {item.sublabel}
              </span>
            </div>
          </button>
        {/if}
      {/each}
    </div>


  </div>

  <!-- Footer Info -->
  <div class="p-3 rounded-xl bg-cyber-surface/70 border border-slate-800 text-[10px] font-mono text-slate-400 flex flex-col gap-1.5">
    <div class="flex items-center justify-between">
      <span class="text-slate-400 flex items-center gap-1.5">
        <span class="w-2 h-2 rounded-full bg-emerald-400 animate-pulse"></span>
        SERVER STATUS:
      </span>
      <span class="text-emerald-400 font-bold">ONLINE</span>
    </div>
    <div class="flex items-center justify-between text-slate-400">
      <span>PING:</span>
      <span class="text-cyber-cyan font-mono">18 ms</span>
    </div>
    <div class="flex items-center justify-between text-slate-400 pt-1 border-t border-slate-800">
      <span>VERSIYA:</span>
      <span class="text-slate-300">v2.6 FX-CYBER-CORE</span>
    </div>
  </div>
</aside>
