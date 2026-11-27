<script>
  import { onMount } from 'svelte';
  import {
    referralOverview,
    isLoadingReferrals,
    claimingMilestone,
    loadMyReferrals,
    claimMilestoneReward
  } from '../stores/referralStore';
  import { currentUser } from '../stores/userStore';
  import { currentLang } from '../stores/i18nStore';
  import { playSfx, triggerHaptic } from '../stores/audioStore';

  let toastMsg = '';
  let toastType = 'success'; // 'success' | 'error'
  let toastTimer = null;
  let showQrModal = false;
  let qrImgIndex = 0;
  let qrImgFailed = false;

  const I18N = {
    uz: {
      title: "DO'STLAR & REFERAL",
      subtitle: 'Do\'stlaringizni taklif qiling — FX Coin va Spin yuting',
      paused_notice: "Referal tizimi administrator tomonidan vaqtincha to'xtatilgan.",
      squad_rank: 'Squad Unvoni',
      per_invite: 'Har 1 do\'st uchun sizga',
      friend_bonus: 'Yangi do\'stingizga bonus',
      invite_link_label: 'Shaxsiy taklif havolangiz',
      send_btn: 'DO\'STGA YUBORISH',
      copy_btn: 'NUSXALASH',
      qr_btn: 'QR-KOD',
      copied_toast: '✅ Referal havola nusxalandi!',
      stat_confirmed: 'Tasdiqlangan',
      stat_pending: 'kutilmoqda',
      stat_coins: 'Ishlab topildi',
      stat_spins: 'Bonus Spinlar',
      milestones_title: 'BOSQICHLI SOVG\'ALAR YO\'LAGI',
      next_goal: 'Keyingi bosqich',
      all_completed: 'Barcha bosqichlar ochildi!',
      claimed_badge: 'OLINDI',
      claim_btn: 'OLISH',
      claiming_btn: 'OLINMOQDA...',
      squad_title: 'MENING KOMANDAM (SQUAD)',
      squad_empty: "Hali hech qanday do'stingiz qo'shilmagan. Birinchi taklifni yuboring va bonus oling!",
      squad_invite_cta: "Do'stlarni Taklif Qilish",
      status_qualified: 'Tasdiqlandi',
      status_pending: 'Obuna kutilmoqda',
      qr_title: 'REFERAL QR-KOD',
      qr_desc: 'Do\'stingiz telefon kamerasi orqali skanerlab to\'g\'ridan-to\'g\'ri botga kirishi mumkin',
      qr_fallback: 'QR-kod yuklanmadi, havolani nusxalab ulashing.',
      close_btn: 'Yopish',
      loading: 'Referal ma\'lumotlari yuklanmoqda...',
      friends_unit: 'ta do\'st'
    },
    ru: {
      title: 'ДРУЗЬЯ И РЕФЕРАЛЫ',
      subtitle: 'Приглашайте друзей — получайте FX Coin и Spin',
      paused_notice: 'Реферальная система временно приостановлена администратором.',
      squad_rank: 'Squad Ранг',
      per_invite: 'За 1 друга вам',
      friend_bonus: 'Бонус новому другу',
      invite_link_label: 'Ваша личная ссылка-приглашение',
      send_btn: 'ОТПРАВИТЬ ДРУГУ',
      copy_btn: 'КОПИРОВАТЬ',
      qr_btn: 'QR-КОД',
      copied_toast: '✅ Реферальная ссылка скопирована!',
      stat_confirmed: 'Подтверждено',
      stat_pending: 'ожидают',
      stat_coins: 'Заработано монет',
      stat_spins: 'Бонус Spin',
      milestones_title: 'ЭТАПЫ НАГРАД (MILESTONES)',
      next_goal: 'Следующая цель',
      all_completed: 'Все этапы открыты!',
      claimed_badge: 'ПОЛУЧЕНО',
      claim_btn: 'ЗАБРАТЬ',
      claiming_btn: 'ПОЛУЧЕНИЕ...',
      squad_title: 'МОЯ КОМАНДА (SQUAD)',
      squad_empty: 'Вы ещё не пригласили друзей. Отправьте приглашение и получите бонус!',
      squad_invite_cta: 'Пригласить Друзей',
      status_qualified: 'Подтверждён',
      status_pending: 'Ждёт подписку',
      qr_title: 'РЕФЕРАЛЬНЫЙ QR-КОД',
      qr_desc: 'Друг может отсканировать камерой телефона и сразу перейти в бота',
      qr_fallback: 'Не удалось загрузить QR-код, скопируйте ссылку.',
      close_btn: 'Закрыть',
      loading: 'Загрузка реферальных данных...',
      friends_unit: 'друзей'
    },
    en: {
      title: 'FRIENDS & REFERRALS',
      subtitle: 'Invite friends to earn FX Coins and Gacha Spins',
      paused_notice: 'The referral system is temporarily paused by the administrator.',
      squad_rank: 'Squad Rank',
      per_invite: 'Per invited friend',
      friend_bonus: 'Friend starter bonus',
      invite_link_label: 'Your personal invite link',
      send_btn: 'SEND TO FRIEND',
      copy_btn: 'COPY LINK',
      qr_btn: 'QR CODE',
      copied_toast: '✅ Referral link copied!',
      stat_confirmed: 'Confirmed',
      stat_pending: 'pending',
      stat_coins: 'Coins Earned',
      stat_spins: 'Spins Earned',
      milestones_title: 'MILESTONE REWARD TRACK',
      next_goal: 'Next milestone',
      all_completed: 'All milestones unlocked!',
      claimed_badge: 'CLAIMED',
      claim_btn: 'CLAIM',
      claiming_btn: 'CLAIMING...',
      squad_title: 'MY INVITED SQUAD',
      squad_empty: 'No friends have joined yet. Send your first invite link to earn bonuses!',
      squad_invite_cta: 'Invite Friends',
      status_qualified: 'Confirmed',
      status_pending: 'Pending join',
      qr_title: 'REFERRAL QR CODE',
      qr_desc: 'Your friend can scan this with their phone camera to join immediately',
      qr_fallback: 'QR preview unavailable, please copy the link below.',
      close_btn: 'Close',
      loading: 'Loading referral data...',
      friends_unit: 'friends'
    }
  };

  $: lang = ['uz', 'ru', 'en'].includes($currentLang) ? $currentLang : 'uz';
  $: txt = I18N[lang];
  $: overview = $referralOverview;
  $: rank = overview?.current_rank || {
    rank_id: 'bronze',
    title_uz: 'Bronze Squad',
    title_ru: 'Bronze Squad',
    title_en: 'Bronze Squad',
    badge_emoji: '🥉',
    rate_multiplier: 1.0,
    per_invite_coins: 1000,
    per_invite_spins: 0
  };
  $: milestones = overview?.milestones || [];
  $: invitedFriends = overview?.invited_friends || [];
  $: nextMilestone = milestones.find((m) => m.status !== 'claimed') || milestones[milestones.length - 1] || null;
  $: progressPct = nextMilestone
    ? Math.min(100, Math.round(((overview?.referrals_count || 0) / Math.max(1, nextMilestone.target_count)) * 100))
    : 100;
  $: botLink = overview?.bot_referral_link || '';
  $: shareText = overview?.[`share_text_${lang}`] || overview?.share_text_uz || '';
  $: qrSources = botLink
    ? [
        `https://api.qrserver.com/v1/create-qr-code/?size=240x240&margin=10&data=${encodeURIComponent(botLink)}`,
        `https://quickchart.io/qr?size=240&text=${encodeURIComponent(botLink)}`
      ]
    : [];

  let lastTgId = null;
  $: if ($currentUser?.telegram_id && $currentUser.telegram_id !== lastTgId) {
    lastTgId = $currentUser.telegram_id;
    loadMyReferrals(true);
  }

  onMount(() => {
    loadMyReferrals(true);
  });

  function showToast(msg, type = 'success') {
    toastMsg = msg;
    toastType = type;
    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = setTimeout(() => {
      toastMsg = '';
    }, 3200);
  }

  function handleRefresh() {
    playSfx('click_light');
    triggerHaptic('light');
    loadMyReferrals(true);
  }

  function handleCopyLink() {
    if (!botLink) return;
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(botLink);
      } else {
        const ta = document.createElement('textarea');
        ta.value = botLink;
        ta.style.position = 'fixed';
        ta.style.opacity = '0';
        document.body.appendChild(ta);
        ta.select();
        document.execCommand('copy');
        document.body.removeChild(ta);
      }
      playSfx('success');
      triggerHaptic('success');
      showToast(txt.copied_toast, 'success');
    } catch (_) {
      showToast(botLink, 'success');
    }
  }

  function handleShareTelegram() {
    if (!botLink) return;
    playSfx('click_light');
    triggerHaptic('medium');
    const url = `https://t.me/share/url?url=${encodeURIComponent(botLink)}&text=${encodeURIComponent(shareText)}`;
    if (typeof window !== 'undefined' && window.Telegram?.WebApp?.openTelegramLink) {
      window.Telegram.WebApp.openTelegramLink(url);
    } else if (typeof window !== 'undefined') {
      window.open(url, '_blank', 'noopener,noreferrer');
    }
  }

  function openQrModal() {
    playSfx('modal_open');
    triggerHaptic('light');
    qrImgIndex = 0;
    qrImgFailed = false;
    showQrModal = true;
  }

  function closeQrModal() {
    playSfx('modal_close');
    showQrModal = false;
  }

  function handleQrImgError() {
    if (qrImgIndex + 1 < qrSources.length) {
      qrImgIndex += 1;
    } else {
      qrImgFailed = true;
    }
  }

  async function handleClaim(milestone) {
    if ($claimingMilestone !== null) return;
    playSfx('click_light');
    triggerHaptic('medium');
    const res = await claimMilestoneReward(milestone.target_count);
    if (res.success) {
      playSfx('success');
      triggerHaptic('success');
      showToast(
        `🎉 +${Number(res.data?.reward_coins || 0).toLocaleString()} FXC` +
          ((res.data?.reward_spins || 0) > 0 ? ` + ${res.data.reward_spins} Spin!` : '!'),
        'success'
      );
    } else {
      triggerHaptic('error');
      showToast(res.error || "Xatolik yuz berdi", 'error');
    }
  }

  function formatDate(dateStr) {
    if (!dateStr) return '';
    try {
      const d = new Date(dateStr);
      return d.toLocaleDateString(lang === 'ru' ? 'ru-RU' : lang === 'en' ? 'en-US' : 'uz-UZ', {
        day: '2-digit',
        month: 'short'
      });
    } catch (_) {
      return '';
    }
  }
</script>

<div class="flex flex-col w-full gap-3 animate-fade-in text-left">
  {#if toastMsg}
    <div
      class="p-2.5 rounded border font-mono text-[11px] font-bold text-center animate-fade-in {toastType === 'error'
        ? 'bg-rose-950/90 border-rose-500/70 text-rose-200'
        : 'bg-emerald-950/90 border-emerald-400/70 text-emerald-200 shadow-[0_0_15px_rgba(16,185,129,0.25)]'}"
    >
      {toastMsg}
    </div>
  {/if}

  {#if $isLoadingReferrals && !overview}
    <div class="py-12 flex flex-col items-center justify-center gap-2 text-cyber-cyan font-mono text-xs">
      <span class="material-symbols-outlined text-3xl animate-spin">refresh</span>
      <span>{txt.loading}</span>
    </div>
  {:else if overview}
    {#if !overview.is_enabled}
      <div class="p-2.5 bg-amber-950/60 border border-amber-500/50 chamfer-cut-sm font-mono text-[10px] text-amber-200 flex items-center gap-2">
        <span class="material-symbols-outlined text-[16px] text-amber-400">pause_circle</span>
        <span>{txt.paused_notice}</span>
      </div>
    {/if}

    <!-- 1. Top Squad Rank & Invite Bonus Banner -->
    <div class="relative bg-[#090e18] border border-amber-400/45 chamfer-cut p-3.5 shadow-[0_0_20px_rgba(251,191,36,0.12)] overflow-hidden">
      <div class="absolute -right-8 -top-8 w-28 h-28 bg-amber-500/10 rounded-full blur-2xl pointer-events-none"></div>

      <div class="flex items-center justify-between pb-2.5 border-b border-slate-800">
        <div class="flex items-center gap-2 min-w-0">
          <div class="w-8 h-8 rounded bg-amber-500/15 border border-amber-400/50 text-lg flex items-center justify-center flex-shrink-0">
            {rank.badge_emoji}
          </div>
          <div class="min-w-0">
            <h2 class="font-headline text-xs font-black uppercase tracking-wider text-white truncate">
              {txt.title}
            </h2>
            <span class="font-mono text-[9.5px] text-amber-300 font-bold block truncate">
              {txt.squad_rank}: {rank[`title_${lang}`] || rank.title_uz} ({rank.rate_multiplier}x)
            </span>
          </div>
        </div>

        <button
          type="button"
          on:click={handleRefresh}
          class="w-7 h-7 rounded bg-slate-900 border border-slate-700 text-slate-400 hover:text-cyber-cyan flex items-center justify-center transition-all cursor-pointer flex-shrink-0"
          title="Yangilash"
        >
          <span class="material-symbols-outlined text-[15px] {$isLoadingReferrals ? 'animate-spin text-cyber-cyan' : ''}">refresh</span>
        </button>
      </div>

      <p class="mt-2 font-mono text-[9.5px] text-slate-400">{txt.subtitle}</p>

      <!-- Per-invite & Welcome Bonus Highlights -->
      <div class="mt-2.5 grid grid-cols-2 gap-2 font-mono text-[10px]">
        <div class="bg-slate-900/80 p-2 rounded border border-cyber-cyan/35">
          <span class="block text-[8.5px] text-slate-400 uppercase">{txt.per_invite}</span>
          <div class="flex items-center gap-1.5 mt-0.5 flex-wrap">
            <strong class="text-cyber-cyan font-black">+{Number(rank.per_invite_coins || 0).toLocaleString()} FXC</strong>
            {#if (rank.per_invite_spins || 0) > 0}
              <strong class="text-amber-400 font-black">+{rank.per_invite_spins} SPIN</strong>
            {/if}
          </div>
        </div>
        <div class="bg-slate-900/80 p-2 rounded border border-emerald-500/35">
          <span class="block text-[8.5px] text-slate-400 uppercase">{txt.friend_bonus}</span>
          <div class="flex items-center gap-1.5 mt-0.5 flex-wrap">
            <strong class="text-emerald-400 font-black">+{Number(overview.welcome_bonus_coins || 0).toLocaleString()} FXC</strong>
            {#if (overview.welcome_bonus_spins || 0) > 0}
              <strong class="text-amber-400 font-black">+{overview.welcome_bonus_spins} SPIN</strong>
            {/if}
          </div>
        </div>
      </div>
    </div>

    <!-- 2. Personal Invite Link & 3 Action Buttons -->
    <div class="bg-[#090e18] border border-cyber-cyan/35 chamfer-cut-sm p-3 space-y-2.5">
      <span class="block font-mono text-[9.5px] text-slate-400 uppercase tracking-wider">
        {txt.invite_link_label}
      </span>

      <div class="flex items-center gap-1.5 bg-slate-950/90 border border-slate-800 rounded px-2.5 py-2">
        <span class="font-mono text-[10.5px] text-cyan-300 truncate flex-1 select-all">{botLink}</span>
        <button
          type="button"
          on:click={handleCopyLink}
          class="w-7 h-7 rounded bg-slate-900 border border-slate-700 hover:border-cyber-cyan text-cyber-cyan flex items-center justify-center cursor-pointer flex-shrink-0"
          title={txt.copy_btn}
        >
          <span class="material-symbols-outlined text-[15px]">content_copy</span>
        </button>
      </div>

      <div class="grid grid-cols-3 gap-1.5 font-mono text-[10px] font-black">
        <button
          type="button"
          on:click={handleShareTelegram}
          class="col-span-1 py-2 px-1.5 bg-gradient-to-r from-cyan-500 to-blue-600 hover:from-cyan-400 hover:to-blue-500 text-slate-950 rounded flex items-center justify-center gap-1 cursor-pointer active:scale-95 transition-all shadow-[0_0_12px_rgba(0,240,255,0.28)]"
        >
          <span class="material-symbols-outlined text-[14px]">send</span>
          <span class="truncate text-[9px]">{txt.send_btn}</span>
        </button>

        <button
          type="button"
          on:click={handleCopyLink}
          class="col-span-1 py-2 px-1.5 bg-slate-900 hover:bg-slate-800 border border-cyber-cyan/50 text-cyber-cyan rounded flex items-center justify-center gap-1 cursor-pointer active:scale-95 transition-all"
        >
          <span class="material-symbols-outlined text-[14px]">link</span>
          <span class="truncate text-[9px]">{txt.copy_btn}</span>
        </button>

        <button
          type="button"
          on:click={openQrModal}
          class="col-span-1 py-2 px-1.5 bg-slate-900 hover:bg-slate-800 border border-amber-400/50 text-amber-300 rounded flex items-center justify-center gap-1 cursor-pointer active:scale-95 transition-all"
        >
          <span class="material-symbols-outlined text-[14px]">qr_code_2</span>
          <span class="truncate text-[9px]">{txt.qr_btn}</span>
        </button>
      </div>
    </div>

    <!-- 3. 3-Column Referral KPI Stats -->
    <div class="grid grid-cols-3 gap-2 font-mono">
      <div class="bg-[#090e18] border border-slate-800 p-2.5 rounded text-center">
        <span class="block text-[8.5px] text-slate-400 uppercase truncate">{txt.stat_confirmed}</span>
        <strong class="block text-sm font-black text-white mt-0.5">{overview.referrals_count || 0}</strong>
        {#if (overview.pending_referrals_count || 0) > 0}
          <span class="block text-[8px] text-amber-400 mt-0.5">+{overview.pending_referrals_count} {txt.stat_pending}</span>
        {/if}
      </div>

      <div class="bg-[#090e18] border border-slate-800 p-2.5 rounded text-center">
        <span class="block text-[8.5px] text-slate-400 uppercase truncate">{txt.stat_coins}</span>
        <strong class="block text-xs font-black text-cyber-cyan mt-1">
          +{Number(overview.referral_coins_earned || 0).toLocaleString()}
        </strong>
        <span class="block text-[8px] text-slate-500">FXC</span>
      </div>

      <div class="bg-[#090e18] border border-slate-800 p-2.5 rounded text-center">
        <span class="block text-[8.5px] text-slate-400 uppercase truncate">{txt.stat_spins}</span>
        <strong class="block text-sm font-black text-amber-400 mt-0.5">+{overview.referral_spins_earned || 0}</strong>
        <span class="block text-[8px] text-slate-500">SPIN</span>
      </div>
    </div>

    <!-- 4. Milestones Progress & Claim Track -->
    <div class="bg-[#090e18] border border-slate-800 chamfer-cut-sm p-3 space-y-2.5">
      <div class="flex items-center justify-between">
        <h3 class="font-headline text-[11px] font-black uppercase tracking-wider text-white flex items-center gap-1.5">
          <span class="material-symbols-outlined text-[15px] text-amber-400">workspace_premium</span>
          <span>{txt.milestones_title}</span>
        </h3>
        {#if nextMilestone && nextMilestone.status !== 'claimed'}
          <span class="font-mono text-[9px] text-cyber-cyan font-bold">
            {txt.next_goal}: {overview.referrals_count || 0}/{nextMilestone.target_count}
          </span>
        {:else if milestones.length > 0}
          <span class="font-mono text-[9px] text-emerald-400 font-bold">{txt.all_completed}</span>
        {/if}
      </div>

      <div class="w-full h-1.5 bg-slate-900 rounded-full overflow-hidden border border-slate-800">
        <div
          class="h-full bg-gradient-to-r from-amber-500 via-yellow-400 to-cyber-cyan transition-all duration-500"
          style="width: {progressPct}%;"
        ></div>
      </div>

      <div class="space-y-2 pt-1">
        {#each milestones as m (m.target_count)}
          <div
            class="p-2.5 rounded border flex items-center justify-between gap-2 transition-all {m.status === 'claimable'
              ? 'bg-amber-500/10 border-amber-400/70 shadow-[0_0_14px_rgba(251,191,36,0.16)]'
              : m.status === 'claimed'
                ? 'bg-emerald-950/25 border-emerald-500/35 opacity-80'
                : 'bg-slate-900/70 border-slate-800'}"
          >
            <div class="flex items-center gap-2.5 min-w-0">
              <div
                class="w-8 h-8 rounded flex items-center justify-center font-mono text-xs font-black flex-shrink-0 border {m.status === 'claimed'
                  ? 'bg-emerald-500/20 border-emerald-500/50 text-emerald-300'
                  : m.status === 'claimable'
                    ? 'bg-amber-500/20 border-amber-400 text-amber-300 animate-pulse'
                    : 'bg-slate-950 border-slate-700 text-slate-400'}"
              >
                {m.target_count}
              </div>

              <div class="min-w-0">
                <div class="font-headline text-[11px] font-bold text-white truncate">
                  {m[`title_${lang}`] || m.title_uz}
                </div>
                <div class="flex items-center gap-2 font-mono text-[9.5px] mt-0.5 flex-wrap">
                  <span class="text-cyber-cyan font-bold">+{Number(m.reward_coins || 0).toLocaleString()} FXC</span>
                  {#if (m.reward_spins || 0) > 0}
                    <span class="text-amber-400 font-bold">+{m.reward_spins} SPIN</span>
                  {/if}
                </div>
              </div>
            </div>

            <div class="flex-shrink-0">
              {#if m.status === 'claimed'}
                <span class="px-2 py-1 rounded bg-emerald-500/15 border border-emerald-500/40 text-emerald-300 font-mono text-[9px] font-black flex items-center gap-1">
                  <span class="material-symbols-outlined text-[12px]">check_circle</span>
                  <span>{txt.claimed_badge}</span>
                </span>
              {:else if m.status === 'claimable'}
                <button
                  type="button"
                  disabled={$claimingMilestone === m.target_count}
                  on:click={() => handleClaim(m)}
                  class="px-2.5 py-1.5 rounded bg-gradient-to-r from-amber-400 to-yellow-300 hover:from-amber-300 hover:to-yellow-200 text-slate-950 font-mono text-[9.5px] font-black uppercase tracking-wider flex items-center gap-1 cursor-pointer active:scale-95 transition-all shadow-[0_0_12px_rgba(251,191,36,0.45)] disabled:opacity-60"
                >
                  <span class="material-symbols-outlined text-[13px]">redeem</span>
                  <span>{$claimingMilestone === m.target_count ? txt.claiming_btn : txt.claim_btn}</span>
                </button>
              {:else}
                <span class="px-2 py-1 rounded bg-slate-950 border border-slate-800 text-slate-400 font-mono text-[9px] font-bold flex items-center gap-1">
                  <span class="material-symbols-outlined text-[12px]">lock</span>
                  <span>{overview.referrals_count || 0}/{m.target_count}</span>
                </span>
              {/if}
            </div>
          </div>
        {/each}
      </div>
    </div>

    <!-- 5. My Invited Squad List -->
    <div class="bg-[#090e18] border border-slate-800 chamfer-cut-sm p-3 space-y-2.5">
      <div class="flex items-center justify-between">
        <h3 class="font-headline text-[11px] font-black uppercase tracking-wider text-white flex items-center gap-1.5">
          <span class="material-symbols-outlined text-[15px] text-cyber-cyan">groups</span>
          <span>{txt.squad_title}</span>
        </h3>
        <span class="font-mono text-[9.5px] text-slate-400 font-bold">
          {invitedFriends.length} {txt.friends_unit}
        </span>
      </div>

      {#if invitedFriends.length === 0}
        <div class="py-6 px-3 text-center bg-slate-950/60 border border-slate-800/80 rounded space-y-2.5">
          <span class="material-symbols-outlined text-3xl text-slate-600">group_add</span>
          <p class="font-mono text-[10px] text-slate-400 leading-relaxed">{txt.squad_empty}</p>
          <button
            type="button"
            on:click={handleShareTelegram}
            class="px-3 py-1.5 cyber-btn-primary text-white font-mono text-[10px] font-black uppercase rounded inline-flex items-center gap-1.5 cursor-pointer"
          >
            <span class="material-symbols-outlined text-[14px]">share</span>
            <span>{txt.squad_invite_cta}</span>
          </button>
        </div>
      {:else}
        <div class="space-y-1.5 max-h-72 overflow-y-auto pr-0.5">
          {#each invitedFriends as friend (friend.id)}
            <div class="p-2 bg-slate-900/75 border border-slate-800 rounded flex items-center justify-between gap-2">
              <div class="flex items-center gap-2 min-w-0">
                <div class="w-8 h-8 rounded bg-slate-950 border border-cyber-cyan/40 flex items-center justify-center overflow-hidden flex-shrink-0">
                  {#if friend.avatar_url}
                    <img src={friend.avatar_url} alt={friend.display_name} class="w-full h-full object-cover" loading="lazy" />
                  {:else}
                    <span class="font-headline text-[10px] font-black text-cyber-cyan">
                      {(friend.display_name || 'FX').slice(0, 2).toUpperCase()}
                    </span>
                  {/if}
                </div>

                <div class="min-w-0">
                  <div class="font-headline text-[11px] font-bold text-white truncate">{friend.display_name}</div>
                  <div class="font-mono text-[8.5px] text-slate-400 truncate">
                    {#if friend.username}@{friend.username}{/if}
                    {#if friend.username && friend.joined_at} • {/if}
                    {formatDate(friend.joined_at)}
                  </div>
                </div>
              </div>

              <span
                class="px-2 py-0.5 rounded font-mono text-[8.5px] font-bold flex-shrink-0 border {friend.status === 'qualified'
                  ? 'bg-emerald-500/15 border-emerald-500/40 text-emerald-300'
                  : 'bg-amber-500/15 border-amber-500/40 text-amber-300'}"
              >
                {friend.status === 'qualified' ? `✅ ${txt.status_qualified}` : `⏳ ${txt.status_pending}`}
              </span>
            </div>
          {/each}
        </div>
      {/if}
    </div>
  {/if}
</div>

<!-- QR Code Modal -->
{#if showQrModal}
  <div
    class="fixed inset-0 z-50 bg-black/75 backdrop-blur-sm flex items-center justify-center p-4 animate-fade-in"
    on:click={closeQrModal}
    on:keydown={(e) => e.key === 'Escape' && closeQrModal()}
    role="button"
    tabindex="0"
    aria-label={txt.close_btn}
  >
    <div
      class="w-full max-w-xs bg-[#090e18] border border-amber-400/60 chamfer-cut p-4 space-y-3 text-center shadow-[0_0_30px_rgba(251,191,36,0.25)]"
      on:click|stopPropagation
      on:keydown|stopPropagation
      role="dialog"
      aria-modal="true"
      tabindex="-1"
    >
      <div class="flex items-center justify-between border-b border-slate-800 pb-2">
        <span class="font-headline text-xs font-black uppercase tracking-wider text-amber-300 flex items-center gap-1.5">
          <span class="material-symbols-outlined text-[16px]">qr_code_2</span>
          <span>{txt.qr_title}</span>
        </span>
        <button
          type="button"
          on:click={closeQrModal}
          class="w-6 h-6 rounded bg-slate-900 border border-slate-700 text-slate-300 hover:text-rose-400 flex items-center justify-center cursor-pointer"
        >
          <span class="material-symbols-outlined text-[14px]">close</span>
        </button>
      </div>

      <p class="font-mono text-[9.5px] text-slate-400 leading-relaxed">{txt.qr_desc}</p>

      <div class="bg-white p-3 rounded-xl inline-flex items-center justify-center mx-auto shadow-inner">
        {#if !qrImgFailed && qrSources[qrImgIndex]}
          <img
            src={qrSources[qrImgIndex]}
            alt="Referral QR Code"
            class="w-48 h-48 object-contain"
            on:error={handleQrImgError}
          />
        {:else}
          <div class="w-48 h-48 flex flex-col items-center justify-center text-slate-700 font-mono text-[10px] p-2 gap-2">
            <span class="material-symbols-outlined text-3xl text-slate-500">qr_code_2</span>
            <span>{txt.qr_fallback}</span>
          </div>
        {/if}
      </div>

      <div class="bg-slate-950 border border-slate-800 rounded px-2 py-1.5 font-mono text-[9px] text-cyan-300 truncate">
        {botLink}
      </div>

      <div class="grid grid-cols-2 gap-2 font-mono text-[10px] font-bold">
        <button
          type="button"
          on:click={handleCopyLink}
          class="py-2 bg-cyber-cyan/20 border border-cyber-cyan/60 text-cyber-cyan rounded cursor-pointer"
        >
          {txt.copy_btn}
        </button>
        <button
          type="button"
          on:click={closeQrModal}
          class="py-2 bg-slate-900 border border-slate-700 text-slate-300 rounded cursor-pointer"
        >
          {txt.close_btn}
        </button>
      </div>
    </div>
  </div>
{/if}
