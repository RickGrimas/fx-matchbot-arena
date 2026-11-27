<script>
  import { activeAdminTab, adminProfile, hasPermission } from '../stores/adminAuthStore';
  import AdminIcon from './AdminIcon.svelte';

  const TAB_META = {
    hq: { label: 'HQ Asosiy', perm: null },
    tasks: { label: 'Taktik Missiyalar', perm: 'can_manage_tasks' },
    cards: { label: '25-talik Kartalar', perm: 'can_manage_cards' },
    spin_decoy: { label: 'Omad Barabani', perm: 'can_manage_spin_decoy' },
    bot: { label: 'AI & Bot', perm: 'can_manage_bot' }
  };

  export function getFirstPermittedTab() {
    const tabKeys = ['hq', 'tasks', 'cards', 'spin_decoy', 'bot'];
    for (const key of tabKeys) {
      if (key === 'bot') {
        if (hasPermission('can_manage_bot') || hasPermission('can_broadcast') || hasPermission('can_manage_ai')) {
          return key;
        }
        continue;
      }
      const perm = TAB_META[key]?.perm;
      if (!perm || hasPermission(perm)) {
        return key;
      }
    }
    return 'hq';
  }

  $: targetTab = $activeAdminTab;
  $: firstPermitted = getFirstPermittedTab();
  $: firstPermittedLabel = TAB_META[firstPermitted]?.label || 'HQ Asosiy';

  function handleSwitch() {
    activeAdminTab.set(firstPermitted);
    if (typeof window !== 'undefined' && window.Telegram?.WebApp?.HapticFeedback) {
      window.Telegram.WebApp.HapticFeedback.impactOccurred('medium');
    }
  }
</script>

<div class="my-auto py-12 px-4 flex flex-col items-center justify-center text-center animate-fadeIn select-none">
  <!-- Glowing Lock Shield -->
  <div class="relative mb-5">
    <div class="w-16 h-16 rounded-2xl bg-cyber-surface border border-rose-500/50 flex items-center justify-center shadow-[0_0_30px_rgba(244,63,94,0.3)]">
      <AdminIcon name="lock" size={32} color="#f43f5e" />
    </div>
    <div class="absolute -top-1 -right-1 w-4 h-4 rounded-full bg-rose-500 flex items-center justify-center text-[10px] font-bold text-white shadow-sm">
      ✕
    </div>
  </div>

  <!-- Badge -->
  <div class="mb-3 px-3 py-1 rounded-full bg-rose-500/15 border border-rose-500/35 text-rose-400 text-xs font-mono font-bold tracking-wider flex items-center gap-1.5 shadow-sm">
    <span>🚫</span>
    <span>Ruxsat Cheklangan</span>
  </div>

  <!-- Heading -->
  <h3 class="text-xl font-headline font-black text-white mb-2 tracking-wide">
    Kirish Huquqi Yo'q
  </h3>

  <!-- Explanatory text -->
  <p class="text-xs font-mono text-slate-400 max-w-sm mb-6 leading-relaxed">
    Sizning Sub-Admin hisobingizda <span class="text-rose-300 font-bold">"{targetTab}"</span> bo'limiga kirish ruxsati berilmagan.
    Siz faqat ruxsat etilgan vazifalar doirasida ish olib borishingiz mumkin.
  </p>

  <!-- Permissions overview for transparency -->
  <div class="w-full max-w-xs mb-6 p-3 rounded-xl bg-slate-900/80 border border-slate-800 text-[11px] font-mono text-left space-y-1.5">
    <div class="text-slate-400 flex items-center justify-between pb-1 border-b border-slate-800">
      <span>Operator:</span>
      <span class="text-slate-200 font-bold truncate max-w-[150px]">
        {$adminProfile?.full_name || $adminProfile?.username || 'Sub-Admin'}
      </span>
    </div>
    <div class="text-slate-400 flex items-center justify-between">
      <span>Rol:</span>
      <span class="text-cyber-cyan font-bold">SUB-ADMIN</span>
    </div>
    <div class="text-slate-400 flex items-center justify-between">
      <span>Faol Ruxsatlar:</span>
      <span class="text-emerald-400 font-bold">{$adminProfile?.permissions?.length || 0} ta</span>
    </div>
  </div>

  <!-- Action CTA -->
  <button
    type="button"
    on:click={handleSwitch}
    class="px-5 py-2.5 rounded-xl bg-gradient-to-r from-cyber-cyan/20 to-cyber-blue/20 hover:from-cyber-cyan/30 hover:to-cyber-blue/30 border border-cyber-cyan/50 text-cyber-cyan text-xs font-mono font-bold flex items-center gap-2 shadow-neon-cyan transition-all duration-200 active:scale-95 group"
  >
    <AdminIcon name="arrow_back" size={16} color="#00f0ff" />
    <span>Ruxsat etilgan bo'limga o'tish ({firstPermittedLabel})</span>
  </button>
</div>
