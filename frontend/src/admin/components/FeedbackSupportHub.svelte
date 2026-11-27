<script>
  import { onMount, onDestroy } from 'svelte';
  import { adminFetch } from '../stores/adminAuthStore';
  import AdminIcon from './AdminIcon.svelte';

  export let onNotify = null; // optional toast callback from parent

  let reports = [];
  let isLoading = false;
  let activeTypeFilter = 'all'; // 'all', 'suggestion', 'complaint', 'bug'
  let activeStatusFilter = 'all'; // 'all', 'pending', 'in_review', 'plan_approved', 'resolved', 'rejected'
  let searchQuery = '';

  // Modals state
  let selectedReportForReply = null;
  let replyText = '';
  let replyNextStatus = 'in_review';
  let isSendingReply = false;

  let selectedReportForReward = null;
  let rewardType = 'idea_bounty'; // 'idea_bounty', 'bug_bounty', 'custom'
  let rewardCoins = 50;
  let rewardSpins = 0;
  let rewardNotes = '';
  let isGrantingReward = false;

  // Rejection Modal state
  let selectedReportForReject = null;
  let rejectPreset = '';
  let rejectReason = '';
  let notifyUserOnReject = true;
  let isSubmittingReject = false;

  const REJECT_PRESETS = [
    { id: 'not_reproducible', text: "Xatolik tasdiqlanmadi yoki qaytarib bo'lmadi" },
    { id: 'already_exists', text: "Taklif tizimda allaqachon mavjud yoki amalga oshirilgan" },
    { id: 'inappropriate', text: "Nomaqbul, tushunarsiz yoki spam murojaat" },
    { id: 'insufficient_info', text: "Yetarlicha ma'lumot yoki dalillar (skrinshot) taqdim etilmagan" }
  ];

  // Media preview states (Authenticated Blob)
  let selectedScreenshotBlobUrl = null;
  let loadingScreenshotId = null;

  // Voice player states
  let activeAudioReportId = null;
  let activeAudioBlobUrl = null;
  let isPlayingAudio = false;
  let loadingAudioId = null;
  let audioDuration = 0;
  let audioCurrentTime = 0;
  let audioElement = null;

  let toastMessage = null;

  function showToast(msg) {
    if (onNotify) {
      onNotify(msg);
    } else {
      toastMessage = msg;
      setTimeout(() => {
        if (toastMessage === msg) toastMessage = null;
      }, 4500);
    }
  }

  export async function loadReports() {
    isLoading = true;
    try {
      let url = '/system/bug-reports?limit=100';
      if (activeTypeFilter !== 'all') {
        url += `&type=${activeTypeFilter}`;
      }
      if (activeStatusFilter !== 'all') {
        url += `&status=${activeStatusFilter}`;
      }
      const res = await adminFetch(url);
      if (res.ok) {
        const data = await res.json();
        reports = data.items || [];
      } else {
        console.warn("Failed to fetch reports:", res.status);
      }
    } catch (e) {
      console.error("Error loading feedback reports:", e);
    } finally {
      isLoading = false;
    }
  }

  onMount(() => {
    loadReports();
  });

  onDestroy(() => {
    stopAudio();
    if (activeAudioBlobUrl) {
      URL.revokeObjectURL(activeAudioBlobUrl);
      activeAudioBlobUrl = null;
    }
    if (selectedScreenshotBlobUrl) {
      URL.revokeObjectURL(selectedScreenshotBlobUrl);
      selectedScreenshotBlobUrl = null;
    }
  });

  // Filter change triggers re-fetch
  $: {
    if (activeTypeFilter || activeStatusFilter) {
      loadReports();
    }
  }

  // Client-side search filtering
  $: filteredReports = reports.filter(r => {
    if (!searchQuery.trim()) return true;
    const q = searchQuery.toLowerCase();
    const desc = (r.description || '').toLowerCase();
    const uname = (r.username || '').toLowerCase();
    const fname = (r.first_name || '').toLowerCase();
    const tgid = String(r.telegram_id || '');
    const cat = (r.category || '').toLowerCase();
    return desc.includes(q) || uname.includes(q) || fname.includes(q) || tgid.includes(q) || cat.includes(q);
  });

  // KPI counters
  $: countTotal = reports.length;
  $: countSuggestions = reports.filter(r => r.report_type === 'suggestion').length;
  $: countComplaints = reports.filter(r => r.report_type === 'complaint').length;
  $: countBugs = reports.filter(r => r.report_type === 'bug').length;
  $: countPending = reports.filter(r => r.status === 'pending').length;

  function openReplyModal(report) {
    selectedReportForReply = report;
    replyText = '';
    replyNextStatus = report.status === 'pending' ? 'in_review' : report.status;
  }

  async function handleSendReply() {
    if (!selectedReportForReply || !replyText.trim()) return;
    isSendingReply = true;
    try {
      const res = await adminFetch(`/system/bug-reports/${selectedReportForReply.id}/reply`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          reply_text: replyText.trim(),
          status: replyNextStatus
        })
      });
      if (res.ok) {
        const data = await res.json();
        if (data.dm_sent === false) {
          showToast("⚠️ Javob saqlandi, lekin foydalanuvchi botni bloklagani sababli Telegramga yetkazilmadi.");
        } else {
          showToast(data.message || "✅ Javob yuborildi va foydalanuvchiga Telegram orqali yetkazildi!");
        }
        selectedReportForReply = null;
        await loadReports();
      } else {
        const err = await res.json();
        alert(err.detail || "Javob yuborishda xatolik yuz berdi");
      }
    } catch (e) {
      alert("Aloqa xatosi: " + e.message);
    } finally {
      isSendingReply = false;
    }
  }

  function openRewardModal(report) {
    selectedReportForReward = report;
    rewardNotes = '';
    if (report.report_type === 'suggestion') {
      rewardType = 'idea_bounty';
      rewardCoins = 50;
      rewardSpins = 0;
    } else {
      rewardType = 'bug_bounty';
      rewardCoins = 100;
      rewardSpins = 1;
    }
  }

  function setRewardPreset(type) {
    rewardType = type;
    if (type === 'idea_bounty') {
      rewardCoins = 50;
      rewardSpins = 0;
    } else if (type === 'bug_bounty') {
      rewardCoins = 100;
      rewardSpins = 1;
    } else if (type === 'custom') {
      rewardCoins = 200;
      rewardSpins = 2;
    }
  }

  async function handleGrantReward() {
    if (!selectedReportForReward) return;
    isGrantingReward = true;
    try {
      const res = await adminFetch(`/system/bug-reports/${selectedReportForReward.id}/reward`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          reward_type: rewardType,
          reward_coins: rewardCoins,
          reward_spins: rewardSpins,
          admin_notes: rewardNotes.trim() || undefined
        })
      });
      if (res.ok) {
        const data = await res.json();
        showToast(data.message || "🎁 Mukofot muvaffaqiyatli topshirildi!");
        selectedReportForReward = null;
        await loadReports();
      } else {
        const err = await res.json();
        alert(err.detail || "Mukofotlashda xatolik yuz berdi");
      }
    } catch (e) {
      alert("Aloqa xatosi: " + e.message);
    } finally {
      isGrantingReward = false;
    }
  }

  function openRejectModal(report) {
    selectedReportForReject = report;
    rejectPreset = '';
    rejectReason = '';
    notifyUserOnReject = true;
  }

  function selectRejectPreset(p) {
    rejectPreset = p.id;
    rejectReason = p.text;
  }

  async function handleConfirmReject() {
    if (!selectedReportForReject) return;
    isSubmittingReject = true;
    try {
      const res = await adminFetch(`/system/bug-reports/${selectedReportForReject.id}/status`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          status: 'rejected',
          admin_notes: rejectReason.trim() || undefined,
          notify_user: notifyUserOnReject
        })
      });
      if (res.ok) {
        const data = await res.json();
        if (notifyUserOnReject && data.dm_sent === false) {
          showToast("⚠️ Murojaat rad etildi, lekin foydalanuvchi botni bloklagani sababli Telegramga xabar bormadi.");
        } else {
          showToast(data.message || "Murojaat rad etildi");
        }
        selectedReportForReject = null;
        await loadReports();
      } else {
        const err = await res.json();
        alert(err.detail || "Rad etishda xatolik yuz berdi");
      }
    } catch (e) {
      alert("Aloqa xatosi: " + e.message);
    } finally {
      isSubmittingReject = false;
    }
  }

  async function handleQuickStatusChange(reportId, newStatus) {
    try {
      const res = await adminFetch(`/system/bug-reports/${reportId}/status`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          status: newStatus,
          notify_user: true
        })
      });
      if (res.ok) {
        const data = await res.json();
        if (data.dm_sent === false) {
          showToast(`⚠️ Holat '${newStatus}' ga o'zgardi, lekin foydalanuvchiga Telegram xabari yetkazilmadi.`);
        } else {
          showToast(data.message || `Holat '${newStatus}' ga o'zgartirildi`);
        }
        await loadReports();
      } else {
        const err = await res.json();
        alert(err.detail || "Holatni yangilashda xatolik");
      }
    } catch (e) {
      alert("Aloqa xatosi: " + e.message);
    }
  }

  // --- Authenticated Media Loader ---
  async function viewScreenshot(rep) {
    if (loadingScreenshotId) return;
    loadingScreenshotId = rep.id;
    try {
      const res = await adminFetch(`/system/bug-reports/${rep.id}/media/screenshot`);
      if (!res.ok) {
        throw new Error("Skrinshotni yuklab bo'lmadi (" + res.status + ")");
      }
      const blob = await res.blob();
      if (selectedScreenshotBlobUrl) {
        URL.revokeObjectURL(selectedScreenshotBlobUrl);
      }
      selectedScreenshotBlobUrl = URL.createObjectURL(blob);
    } catch (e) {
      alert("Skrinshotni ochishda xatolik: " + e.message);
    } finally {
      loadingScreenshotId = null;
    }
  }

  function closeScreenshotModal() {
    if (selectedScreenshotBlobUrl) {
      URL.revokeObjectURL(selectedScreenshotBlobUrl);
      selectedScreenshotBlobUrl = null;
    }
  }

  function stopAudio() {
    if (audioElement) {
      try {
        audioElement.pause();
        audioElement.currentTime = 0;
      } catch (e) {
        console.warn("Error pausing audio:", e);
      }
      audioElement = null;
    }
    isPlayingAudio = false;
    activeAudioReportId = null;
    audioCurrentTime = 0;
    audioDuration = 0;
  }

  async function toggleVoicePlay(rep) {
    if (activeAudioReportId === rep.id && audioElement) {
      if (isPlayingAudio) {
        audioElement.pause();
        isPlayingAudio = false;
      } else {
        audioElement.play();
        isPlayingAudio = true;
      }
      return;
    }

    // New audio
    stopAudio();
    loadingAudioId = rep.id;
    try {
      const res = await adminFetch(`/system/bug-reports/${rep.id}/media/voice`);
      if (!res.ok) {
        throw new Error("Ovozli xabarni yuklab bo'lmadi (" + res.status + ")");
      }
      const blob = await res.blob();
      if (activeAudioBlobUrl) {
        URL.revokeObjectURL(activeAudioBlobUrl);
      }
      activeAudioBlobUrl = URL.createObjectURL(blob);
      audioElement = new Audio(activeAudioBlobUrl);
      activeAudioReportId = rep.id;

      audioElement.addEventListener('loadedmetadata', () => {
        audioDuration = audioElement.duration || 0;
      });
      audioElement.addEventListener('timeupdate', () => {
        audioCurrentTime = audioElement.currentTime || 0;
      });
      audioElement.addEventListener('ended', () => {
        isPlayingAudio = false;
        audioCurrentTime = 0;
      });
      audioElement.addEventListener('error', (err) => {
        console.error("Audio playback error:", err);
        alert("Brauzer ushbu ovoz formatini to'g'ridan-to'g'ri ijro eta olmadi. Iltimos, faylni yuklab olib eshiting.");
        stopAudio();
      });

      await audioElement.play();
      isPlayingAudio = true;
    } catch (e) {
      alert("Ovozni ijro etishda xatolik: " + e.message);
      stopAudio();
    } finally {
      loadingAudioId = null;
    }
  }

  function formatAudioTime(seconds) {
    if (!seconds || isNaN(seconds)) return "0:00";
    const mins = Math.floor(seconds / 60);
    const secs = Math.floor(seconds % 60);
    return `${mins}:${secs < 10 ? '0' : ''}${secs}`;
  }

  function getStatusBadge(st) {
    switch (st) {
      case 'pending':
        return { label: 'Kutilmoqda', cls: 'bg-amber-950 text-amber-300 border border-amber-500/40 animate-pulse' };
      case 'in_review':
        return { label: 'Ko\'rib chiqilmoqda', cls: 'bg-cyan-950 text-cyan-300 border border-cyan-500/40' };
      case 'plan_approved':
        return { label: 'Rejaga kiritildi 🚀', cls: 'bg-indigo-950 text-indigo-300 border border-indigo-500/40' };
      case 'resolved':
        return { label: 'Hal qilindi ✓', cls: 'bg-emerald-950 text-emerald-300 border border-emerald-500/40' };
      case 'rejected':
        return { label: 'Rad etildi ✕', cls: 'bg-slate-800 text-slate-400 border border-slate-700' };
      case 'duplicate':
        return { label: 'Dublikat 👥', cls: 'bg-zinc-800 text-zinc-300 border border-zinc-700' };
      default:
        return { label: st, cls: 'bg-slate-800 text-slate-300' };
    }
  }

  function getTypeBadge(type) {
    switch (type) {
      case 'suggestion':
        return { label: '💡 TAKLIF', cls: 'bg-amber-500/20 text-amber-300 border-amber-500/40' };
      case 'complaint':
        return { label: '⚠️ SHIKOYAT', cls: 'bg-rose-500/20 text-rose-300 border-rose-500/40' };
      case 'bug':
        return { label: '🛠️ XATOLIK', cls: 'bg-purple-500/20 text-purple-300 border-purple-500/40' };
      default:
        return { label: '📨 MUROJAAT', cls: 'bg-cyan-500/20 text-cyan-300 border-cyan-500/40' };
    }
  }
</script>

<div class="space-y-5">
  <!-- Local Toast -->
  {#if toastMessage}
    <div class="p-3.5 rounded-xl bg-emerald-500/20 border border-emerald-500/50 text-emerald-300 font-mono text-xs flex items-center justify-between shadow-lg animate-fadeIn">
      <span>{toastMessage}</span>
      <button type="button" on:click={() => toastMessage = null} class="text-emerald-400 hover:text-white cursor-pointer">✕</button>
    </div>
  {/if}

  <!-- Header & Telemetry Cards -->
  <div class="p-5 rounded-2xl bg-cyber-bunker border border-indigo-500/40 relative overflow-hidden shadow-2xl">
    <div class="absolute -top-20 -right-20 w-72 h-72 rounded-full bg-indigo-500/10 blur-3xl pointer-events-none"></div>

    <div class="flex flex-col lg:flex-row lg:items-center justify-between gap-4 border-b border-slate-800 pb-4">
      <div>
        <div class="flex items-center gap-2 mb-1">
          <span class="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[10px] font-mono font-bold bg-indigo-950 text-indigo-300 border border-indigo-500/40">
            <span class="w-2 h-2 rounded-full bg-indigo-400 animate-pulse"></span>
            LIVE SUPPORT HUB
          </span>
          <span class="text-slate-500 text-xs font-mono">• Telegram Bot FSM Stream</span>
        </div>
        <h3 class="font-headline font-black text-lg text-slate-100 flex items-center gap-2">
          <span>📨</span> FOYDALANUVCHILAR MUROJAATLARI & TAKLIFLAR HUBI
        </h3>
        <p class="text-xs font-mono text-slate-400 mt-1">
          Foydalanuvchilar tomonidan bot orqali yuborilgan takliflar (💡), shikoyatlar (⚠️) va texnik xatoliklar (🛠️) monitoringi, bevosita DM javob yozish va Bounty mukofotlash.
        </p>

        <!-- Live Alert Routing Telemetry -->
        <div class="flex flex-wrap items-center gap-2 mt-2.5 text-[10px] font-mono">
          <span class="px-2 py-0.5 rounded-md bg-emerald-950/70 border border-emerald-500/40 text-emerald-300 flex items-center gap-1.5" title="Kritik texnik xatoliklar bosh adminga to'g'ridan-to'g'ri Telegram DM orqali yetkaziladi">
            <span class="w-1.5 h-1.5 rounded-full bg-emerald-400"></span>
            🛠️ Xatoliklar: Bosh Admin DM
          </span>
          <span class="px-2 py-0.5 rounded-md bg-indigo-950/70 border border-indigo-500/40 text-indigo-300 flex items-center gap-1.5" title="Taklif va shikoyatlar adminni chalg'itmasdan Maxfiy Xona Hubida to'planadi">
            <span class="w-1.5 h-1.5 rounded-full bg-indigo-400"></span>
            💡 Takliflar & ⚠️ Shikoyatlar: Faqat Web Hub
          </span>
        </div>
      </div>

      <!-- Refresh Button -->
      <div class="flex items-center gap-2">
        <button
          type="button"
          on:click={loadReports}
          disabled={isLoading}
          class="px-3.5 py-2 rounded-xl bg-slate-900 border border-slate-700 hover:border-slate-500 text-slate-300 hover:text-white text-xs font-mono font-bold flex items-center gap-1.5 transition-all active:scale-95 cursor-pointer"
        >
          <AdminIcon name="refresh" size={14} color="#818cf8" />
          <span>{isLoading ? 'Yuklanmoqda...' : 'Yangilash'}</span>
        </button>
      </div>
    </div>

    <!-- 4 Counters KPI Grid -->
    <div class="grid grid-cols-2 sm:grid-cols-4 gap-3 mt-4">
      <div class="p-3 rounded-xl bg-cyber-void/80 border border-slate-800 space-y-1">
        <span class="text-[10px] font-mono text-slate-400 block">JAMI MUROJAATLAR</span>
        <div class="text-xl font-headline font-black text-slate-100">{countTotal} ta</div>
      </div>
      <div class="p-3 rounded-xl bg-cyber-void/80 border border-amber-500/30 space-y-1">
        <span class="text-[10px] font-mono text-amber-400 block">💡 TAKLIFLAR</span>
        <div class="text-xl font-headline font-black text-amber-300">{countSuggestions} ta</div>
      </div>
      <div class="p-3 rounded-xl bg-cyber-void/80 border border-rose-500/30 space-y-1">
        <span class="text-[10px] font-mono text-rose-400 block">⚠️ SHIKOYATLAR</span>
        <div class="text-xl font-headline font-black text-rose-300">{countComplaints} ta</div>
      </div>
      <div class="p-3 rounded-xl bg-cyber-void/80 border border-purple-500/30 space-y-1">
        <span class="text-[10px] font-mono text-purple-400 block">🛠️ XATOLIKLAR</span>
        <div class="text-xl font-headline font-black text-purple-300">{countBugs} ta</div>
      </div>
    </div>
  </div>

  <!-- Filter & Search Controls Bar -->
  <div class="p-4 rounded-xl bg-cyber-bunker border border-slate-800 flex flex-col md:flex-row md:items-center justify-between gap-3">
    <!-- Stream Filter Chips -->
    <div class="flex flex-wrap items-center gap-1.5">
      <span class="text-xs font-mono text-slate-500 mr-1">Turi:</span>
      {#each [
        { id: 'all', label: 'Barchasi' },
        { id: 'suggestion', label: '💡 Takliflar' },
        { id: 'complaint', label: '⚠️ Shikoyatlar' },
        { id: 'bug', label: '🛠️ Xatolar' }
      ] as f}
        <button
          type="button"
          on:click={() => activeTypeFilter = f.id}
          class="px-2.5 py-1 rounded-lg text-xs font-mono transition-all cursor-pointer {activeTypeFilter === f.id ? 'bg-indigo-500 text-white font-bold shadow-sm' : 'bg-slate-900 border border-slate-800 text-slate-400 hover:text-slate-200'}"
        >
          {f.label}
        </button>
      {/each}
    </div>

    <!-- Status Filter Chips -->
    <div class="flex flex-wrap items-center gap-1.5">
      <span class="text-xs font-mono text-slate-500 mr-1">Holati:</span>
      {#each [
        { id: 'all', label: 'Hammasi' },
        { id: 'pending', label: 'Kutilmoqda' },
        { id: 'in_review', label: 'Jarayonda' },
        { id: 'plan_approved', label: 'Rejada' },
        { id: 'duplicate', label: '👥 Dublikat' },
        { id: 'resolved', label: 'Bajarildi' },
        { id: 'rejected', label: 'Rad etildi' }
      ] as sf}
        <button
          type="button"
          on:click={() => activeStatusFilter = sf.id}
          class="px-2 py-0.5 rounded text-[11px] font-mono transition-all cursor-pointer {activeStatusFilter === sf.id ? 'bg-slate-700 text-white font-bold' : 'text-slate-400 hover:text-slate-200'}"
        >
          {sf.label}
        </button>
      {/each}
    </div>

    <!-- Search Input -->
    <div class="w-full md:w-60">
      <input
        type="text"
        bind:value={searchQuery}
        placeholder="Qidiruv (matn, @user, id)..."
        class="w-full bg-cyber-void border border-slate-700 rounded-lg px-3 py-1.5 text-slate-100 text-xs font-mono placeholder-slate-600 focus:outline-none focus:border-indigo-500"
      />
    </div>
  </div>

  <!-- Feedback Cards List -->
  {#if isLoading}
    <div class="p-12 text-center text-slate-500 font-mono text-xs">
      Murojaatlar yuklanmoqda...
    </div>
  {:else if filteredReports.length === 0}
    <div class="p-10 text-center border border-dashed border-slate-800 rounded-2xl space-y-2">
      <span class="text-3xl">📭</span>
      <h5 class="font-headline font-bold text-sm text-slate-300">Hech qanday murojaat topilmadi</h5>
      <p class="text-xs font-mono text-slate-500">Ushbu parametrlar bo'yicha yozuvlar mavjud emas.</p>
    </div>
  {:else}
    <div class="space-y-3">
      {#each filteredReports as rep (rep.id)}
        {@const typeB = getTypeBadge(rep.report_type)}
        {@const statusB = getStatusBadge(rep.status)}

        <div class="p-4 rounded-2xl bg-cyber-bunker border border-slate-800 hover:border-slate-700 transition-all space-y-3 shadow-lg">
          <!-- Card Top Bar: Type, Category, Status, ID -->
          <div class="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800/80 pb-2.5">
            <div class="flex flex-wrap items-center gap-2">
              <span class="px-2.5 py-0.5 rounded-full text-[10px] font-mono font-black border {typeB.cls}">
                {typeB.label}
              </span>

              {#if rep.category}
                <span class="px-2 py-0.5 rounded text-[10px] font-mono bg-slate-900 border border-slate-700 text-slate-300">
                  {rep.category}
                </span>
              {/if}

              <span class="text-xs font-mono text-slate-500">#{rep.id}</span>

              {#if rep.created_at}
                <span class="text-[11px] font-mono text-slate-500">
                  {new Date(rep.created_at).toLocaleDateString()} {new Date(rep.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                </span>
              {/if}
            </div>

            <!-- Status Badge -->
            <div>
              <span class="px-2.5 py-0.5 rounded text-[10px] font-mono font-bold {statusB.cls}">
                {statusB.label}
              </span>
            </div>
          </div>

          <!-- User Info Banner -->
          <div class="flex items-center gap-2 text-xs font-mono text-slate-400">
            <span class="text-slate-500">Yuboruvchi:</span>
            {#if rep.username}
              <span class="text-cyan-400 font-bold">@{rep.username}</span>
            {/if}
            {#if rep.first_name}
              <span class="text-slate-300 font-semibold">({rep.first_name})</span>
            {/if}
            <span class="text-[11px] text-slate-500">TG: {rep.telegram_id}</span>
          </div>

          <!-- Description -->
          <div class="p-3 bg-cyber-void/80 rounded-xl border border-slate-800 text-xs font-mono text-slate-200 whitespace-pre-wrap leading-relaxed">
            {rep.description}
          </div>

          <!-- Media Section: Voice Note & Screenshot with Authenticated Loader -->
          {#if (rep.has_voice || rep.voice_file_id) || (rep.has_screenshot || rep.screenshot_file_id || rep.screenshot_url)}
            <div class="flex flex-wrap items-center gap-2 pt-1">
              <!-- Voice Note Interactive Player -->
              {#if rep.has_voice || rep.voice_file_id}
                <div class="inline-flex items-center gap-2 px-3 py-1.5 rounded-xl bg-indigo-950/60 border border-indigo-500/40">
                  <button
                    type="button"
                    on:click={() => toggleVoicePlay(rep)}
                    disabled={loadingAudioId === rep.id}
                    class="flex items-center gap-1.5 text-xs font-mono font-bold text-indigo-300 hover:text-white cursor-pointer disabled:opacity-50"
                  >
                    {#if loadingAudioId === rep.id}
                      <span>⏳ Yuklanmoqda...</span>
                    {:else if activeAudioReportId === rep.id && isPlayingAudio}
                      <span>⏸️ To'xtatish</span>
                    {:else}
                      <span>🎙️ Ovozli xabarni eshitish</span>
                    {/if}
                  </button>

                  {#if activeAudioReportId === rep.id}
                    <div class="flex items-center gap-2 text-[10px] font-mono text-cyan-300">
                      <span>{formatAudioTime(audioCurrentTime)} / {formatAudioTime(audioDuration)}</span>
                      <div class="w-16 h-1.5 bg-slate-800 rounded-full overflow-hidden">
                        <div
                          class="h-full bg-cyan-400 transition-all"
                          style="width: {audioDuration > 0 ? (audioCurrentTime / audioDuration) * 100 : 0}%"
                        ></div>
                      </div>
                      {#if activeAudioBlobUrl}
                        <a
                          href={activeAudioBlobUrl}
                          download="voice_note_{rep.id}.ogg"
                          class="text-indigo-400 hover:text-white text-xs"
                          title="Faylni yuklab olish"
                        >💾</a>
                      {/if}
                      <button
                        type="button"
                        on:click={stopAudio}
                        class="text-slate-400 hover:text-white text-xs cursor-pointer"
                        title="Yopish"
                      >✕</button>
                    </div>
                  {/if}
                </div>
              {/if}

              <!-- Screenshot Viewer Button -->
              {#if rep.has_screenshot || rep.screenshot_file_id || rep.screenshot_url}
                <button
                  type="button"
                  on:click={() => viewScreenshot(rep)}
                  disabled={loadingScreenshotId === rep.id}
                  class="px-3 py-1.5 rounded-xl bg-slate-900 border border-cyan-500/40 hover:border-cyan-400 text-xs font-mono text-cyan-300 hover:text-white flex items-center gap-1.5 transition-all cursor-pointer disabled:opacity-50"
                >
                  <span>🖼️</span>
                  <span>{loadingScreenshotId === rep.id ? 'Yuklanmoqda...' : 'Skrinshotni Ko\'rish'}</span>
                </button>
              {/if}
            </div>
          {/if}

          <!-- Admin Notes / Rejection Reason Banner (if exists) -->
          {#if rep.admin_notes && !rep.admin_reply_text}
            <div class="p-2.5 rounded-xl bg-slate-900/90 border border-slate-700/80 text-xs font-mono space-y-0.5">
              <div class="text-[10px] text-slate-400 font-bold uppercase tracking-wider flex items-center gap-1">
                <span>📝</span> MA'MURIYAT QAYDI / SABAB:
              </div>
              <p class="text-slate-300 italic">"{rep.admin_notes}"</p>
            </div>
          {/if}

          <!-- Admin Reply Banner (if exists) -->
          {#if rep.admin_reply_text}
            <div class="p-3 rounded-xl bg-emerald-950/40 border border-emerald-500/30 text-xs font-mono space-y-1">
              <div class="flex items-center justify-between text-emerald-400 font-bold text-[11px]">
                <span>✍️ MA'MURIYAT JAVOBI:</span>
                {#if rep.replied_at}
                  <span class="text-slate-500 font-normal">{new Date(rep.replied_at).toLocaleDateString()}</span>
                {/if}
              </div>
              <p class="text-slate-200 italic">"{rep.admin_reply_text}"</p>
            </div>
          {/if}

          <!-- Reward Banner (if awarded) -->
          {#if rep.reward_granted}
            <div class="p-2.5 rounded-xl bg-amber-500/10 border border-amber-500/40 text-xs font-mono flex items-center justify-between">
              <div class="flex items-center gap-2">
                <span class="text-base">🎁</span>
                <span class="text-amber-300 font-bold">MUKOFOT TOPSHIRILGAN:</span>
                <span class="text-slate-200">+{rep.reward_coins} FXC {#if rep.reward_spins > 0}, +{rep.reward_spins} Spin{/if}</span>
              </div>
              <span class="text-[10px] uppercase font-bold text-amber-400 border border-amber-500/40 px-2 py-0.5 rounded">
                {rep.reward_type || 'Bounty'}
              </span>
            </div>
          {/if}

          <!-- Actions Toolbar -->
          <div class="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-slate-800/80">
            <!-- Left: Fast Status Switches -->
            <div class="flex items-center gap-1.5">
              <span class="text-[11px] font-mono text-slate-500">Tezkor:</span>
              {#if rep.status !== 'resolved'}
                <button
                  type="button"
                  on:click={() => handleQuickStatusChange(rep.id, 'resolved')}
                  class="px-2 py-1 rounded text-[11px] font-mono bg-emerald-500/10 hover:bg-emerald-500/20 border border-emerald-500/30 text-emerald-300 hover:text-white cursor-pointer"
                >
                  ✓ Hal qilindi
                </button>
              {/if}
              {#if rep.status !== 'plan_approved'}
                <button
                  type="button"
                  on:click={() => handleQuickStatusChange(rep.id, 'plan_approved')}
                  class="px-2 py-1 rounded text-[11px] font-mono bg-indigo-500/10 hover:bg-indigo-500/20 border border-indigo-500/30 text-indigo-300 hover:text-white cursor-pointer"
                >
                  🚀 Rejaga
                </button>
              {/if}
              {#if rep.status !== 'duplicate'}
                <button
                  type="button"
                  on:click={() => handleQuickStatusChange(rep.id, 'duplicate')}
                  class="px-2 py-1 rounded text-[11px] font-mono bg-zinc-800/80 hover:bg-zinc-700/80 border border-zinc-600/40 text-zinc-300 hover:text-white cursor-pointer"
                  title="Ushbu murojaat allaqachon ma'lum ekanligini belgilash"
                >
                  👥 Dublikat
                </button>
              {/if}
              {#if rep.status !== 'rejected'}
                <button
                  type="button"
                  on:click={() => openRejectModal(rep)}
                  class="px-2 py-1 rounded text-[11px] font-mono bg-rose-950/40 hover:bg-rose-900/60 border border-rose-500/30 text-rose-300 hover:text-white cursor-pointer"
                >
                  ✕ Rad etish
                </button>
              {/if}
            </div>

            <!-- Right: Reply & Bounty Modals -->
            <div class="flex items-center gap-2">
              <!-- Reward Button: Only available for bug and suggestion. Complaints are issues/disputes. -->
              {#if !rep.reward_granted && rep.report_type !== 'complaint'}
                <button
                  type="button"
                  on:click={() => openRewardModal(rep)}
                  class="px-3 py-1.5 rounded-xl bg-gradient-to-r from-amber-500 to-yellow-500 text-black font-black text-xs font-headline flex items-center gap-1 shadow-neon-amber transition-all active:scale-95 cursor-pointer"
                >
                  <span>🎁</span> Mukofotlash
                </button>
              {/if}

              <!-- Two-Way Reply Button -->
              <button
                type="button"
                on:click={() => openReplyModal(rep)}
                class="px-3.5 py-1.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-bold text-xs font-mono flex items-center gap-1.5 transition-all active:scale-95 cursor-pointer shadow-sm"
              >
                <span>✍️</span> Javob Yozish
              </button>
            </div>
          </div>
        </div>
      {/each}
    </div>
  {/if}
</div>

<!-- Modal 1: Two-Way Reply Modal -->
{#if selectedReportForReply}
  <div class="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm">
    <div class="w-full max-w-lg bg-cyber-bunker border border-indigo-500/50 rounded-2xl p-6 space-y-4 shadow-2xl animate-fadeIn">
      <div class="flex items-center justify-between border-b border-slate-800 pb-3">
        <h4 class="font-headline font-bold text-sm text-indigo-300 flex items-center gap-2">
          <span>✍️</span> FOYDALANUVCHIGA JAVOB YOZISH (#{selectedReportForReply.id})
        </h4>
        <button type="button" on:click={() => selectedReportForReply = null} class="text-slate-400 hover:text-white cursor-pointer">✕</button>
      </div>

      <!-- Player & Summary -->
      <div class="p-3 bg-cyber-void rounded-xl border border-slate-800 space-y-1 text-xs font-mono">
        <div class="text-slate-400">
          O'yinchi: <b class="text-slate-200">@{selectedReportForReply.username || 'noma\'lum'} (TG: {selectedReportForReply.telegram_id})</b>
        </div>
        <div class="text-slate-400 truncate">
          Murojaat: <span class="text-slate-300 italic">"{selectedReportForReply.description}"</span>
        </div>
      </div>

      <!-- Reply Textarea -->
      <div class="space-y-1">
        <label for="admin-reply-textarea" class="text-xs font-mono text-slate-400 block">Javob matni (O'yinchiga Telegram orqali bot nomidan yuboriladi):</label>
        <textarea
          id="admin-reply-textarea"
          bind:value={replyText}
          rows="4"
          placeholder="Hurmatli o'yinchi, taklifingiz / shikoyatingiz ko'rib chiqildi..."
          class="w-full bg-cyber-void border border-slate-700 rounded-xl p-3 text-slate-100 text-xs font-mono focus:outline-none focus:border-indigo-500 placeholder-slate-600"
        ></textarea>
      </div>

      <!-- Next Status Selector -->
      <div class="flex items-center gap-3 text-xs font-mono">
        <span class="text-slate-400">Javobdan so'ng holat:</span>
        <select
          bind:value={replyNextStatus}
          class="bg-cyber-void border border-slate-700 rounded-lg px-2.5 py-1.5 text-slate-200 text-xs font-mono"
        >
          <option value="in_review">Ko'rib chiqilmoqda (in_review)</option>
          <option value="plan_approved">Rejaga kiritildi (plan_approved)</option>
          <option value="duplicate">Dublikat / Allaqachon ma'lum (duplicate)</option>
          <option value="resolved">Hal qilindi (resolved)</option>
          <option value="rejected">Rad etildi (rejected)</option>
        </select>
      </div>

      <!-- Action Buttons -->
      <div class="flex items-center justify-end gap-2 pt-3 border-t border-slate-800">
        <button
          type="button"
          on:click={() => selectedReportForReply = null}
          class="px-4 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs font-mono cursor-pointer"
        >
          Bekor qilish
        </button>
        <button
          type="button"
          on:click={handleSendReply}
          disabled={isSendingReply || !replyText.trim()}
          class="px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-bold text-xs font-mono flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
        >
          <span>{isSendingReply ? 'Yuborilmoqda...' : '📨 Yuborish (DM)'}</span>
        </button>
      </div>
    </div>
  </div>
{/if}

<!-- Modal 2: Bounty Reward Modal -->
{#if selectedReportForReward}
  <div class="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm">
    <div class="w-full max-w-md bg-cyber-bunker border border-amber-500/50 rounded-2xl p-6 space-y-4 shadow-2xl animate-fadeIn">
      <div class="flex items-center justify-between border-b border-slate-800 pb-3">
        <h4 class="font-headline font-bold text-sm text-amber-300 flex items-center gap-2">
          <span>🎁</span> BOUNTY MUKOFOTI TAQDIM ETISH (#{selectedReportForReward.id})
        </h4>
        <button type="button" on:click={() => selectedReportForReward = null} class="text-slate-400 hover:text-white cursor-pointer">✕</button>
      </div>

      <!-- Presets -->
      <div class="space-y-2">
        <span class="text-xs font-mono text-slate-400 block">Mukofot turini tanlang:</span>
        <div class="grid grid-cols-2 gap-2">
          {#if selectedReportForReward.report_type === 'suggestion'}
            <button
              type="button"
              on:click={() => setRewardPreset('idea_bounty')}
              class="p-2.5 rounded-xl border text-center transition-all cursor-pointer {rewardType === 'idea_bounty' ? 'bg-amber-500/20 border-amber-400 text-amber-300 font-bold' : 'bg-slate-900 border-slate-800 text-slate-400'}"
            >
              <span class="block text-sm">💡</span>
              <span class="text-[11px] block font-headline font-bold">Idea Bounty</span>
              <span class="text-[10px] text-slate-400">+50 FXC</span>
            </button>
          {:else}
            <button
              type="button"
              on:click={() => setRewardPreset('bug_bounty')}
              class="p-2.5 rounded-xl border text-center transition-all cursor-pointer {rewardType === 'bug_bounty' ? 'bg-purple-500/20 border-purple-400 text-purple-300 font-bold' : 'bg-slate-900 border-slate-800 text-slate-400'}"
            >
              <span class="block text-sm">🐞</span>
              <span class="text-[11px] block font-headline font-bold">Bug Bounty</span>
              <span class="text-[10px] text-slate-400">+100 FXC / +1 Spin</span>
            </button>
          {/if}

          <button
            type="button"
            on:click={() => setRewardPreset('custom')}
            class="p-2.5 rounded-xl border text-center transition-all cursor-pointer {rewardType === 'custom' ? 'bg-emerald-500/20 border-emerald-400 text-emerald-300 font-bold' : 'bg-slate-900 border-slate-800 text-slate-400'}"
          >
            <span class="block text-sm">🏆</span>
            <span class="text-[11px] block font-headline font-bold">Maxsus / Katta</span>
            <span class="text-[10px] text-slate-400">+200 FXC / +2 Spin</span>
          </button>
        </div>
      </div>

      <!-- Values inputs -->
      <div class="grid grid-cols-2 gap-3 text-xs font-mono">
        <div>
          <label for="reward-coins-input" class="text-slate-400 block mb-1">Tangalar (FX Coins):</label>
          <input
            id="reward-coins-input"
            type="number"
            bind:value={rewardCoins}
            min="0"
            class="w-full bg-cyber-void border border-slate-700 rounded-lg px-3 py-2 text-amber-300 font-bold"
          />
        </div>
        <div>
          <label for="reward-spins-input" class="text-slate-400 block mb-1">Bonus Omad Spinlari:</label>
          <input
            id="reward-spins-input"
            type="number"
            bind:value={rewardSpins}
            min="0"
            class="w-full bg-cyber-void border border-slate-700 rounded-lg px-3 py-2 text-cyan-300 font-bold"
          />
        </div>
      </div>

      <!-- Notes input -->
      <div>
        <label for="reward-notes-input" class="text-xs font-mono text-slate-400 block mb-1">Qaydlar / Sabab (ixtiyoriy):</label>
        <input
          id="reward-notes-input"
          type="text"
          bind:value={rewardNotes}
          placeholder="Masalan: Tizimga kiritilgan g'oya uchun"
          class="w-full bg-cyber-void border border-slate-700 rounded-lg px-3 py-2 text-slate-200 text-xs font-mono"
        />
      </div>

      <!-- Action Buttons -->
      <div class="flex items-center justify-end gap-2 pt-3 border-t border-slate-800">
        <button
          type="button"
          on:click={() => selectedReportForReward = null}
          class="px-4 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs font-mono cursor-pointer"
        >
          Bekor qilish
        </button>
        <button
          type="button"
          on:click={handleGrantReward}
          disabled={isGrantingReward}
          class="px-4 py-2 rounded-xl bg-gradient-to-r from-amber-500 to-yellow-500 text-black font-black text-xs font-headline shadow-neon-amber cursor-pointer disabled:opacity-50"
        >
          <span>{isGrantingReward ? 'Topshirilmoqda...' : '🎁 Mukofotni Berish'}</span>
        </button>
      </div>
    </div>
  </div>
{/if}

<!-- Modal 3: Screenshot Lightbox Modal (Authenticated Blob) -->
{#if selectedScreenshotBlobUrl}
  <div class="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/90 backdrop-blur-md">
    <div class="relative max-w-4xl max-h-[90vh] bg-cyber-bunker border border-indigo-500/40 rounded-2xl p-4 overflow-hidden shadow-2xl flex flex-col items-center">
      <div class="w-full flex items-center justify-between pb-2 mb-2 border-b border-slate-800 text-xs font-mono text-slate-400">
        <span class="flex items-center gap-1.5 text-cyan-300 font-bold">
          <span>🖼️</span> Murojaat Skrinshoti
        </span>
        <div class="flex items-center gap-3">
          <a
            href={selectedScreenshotBlobUrl}
            download="screenshot.jpg"
            class="text-xs text-indigo-400 hover:text-indigo-300 underline font-mono cursor-pointer"
          >
            Yuklab olish
          </a>
          <button
            type="button"
            on:click={closeScreenshotModal}
            class="text-slate-300 hover:text-white bg-slate-800 hover:bg-slate-700 rounded-lg px-2.5 py-1 text-xs cursor-pointer"
          >
            ✕ Yopish
          </button>
        </div>
      </div>
      <img
        src={selectedScreenshotBlobUrl}
        alt="User feedback screenshot"
        class="max-w-full max-h-[75vh] object-contain rounded-xl shadow-lg border border-slate-800"
      />
    </div>
  </div>
{/if}

<!-- Modal 4: Rejection Reason Modal -->
{#if selectedReportForReject}
  <div class="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm">
    <div class="w-full max-w-lg bg-cyber-bunker border border-rose-500/40 rounded-2xl p-6 space-y-4 shadow-2xl animate-fadeIn">
      <div class="flex items-center justify-between border-b border-slate-800 pb-3">
        <h4 class="font-headline font-bold text-sm text-rose-300 flex items-center gap-2">
          <span>✕</span> MUROJAATNI RAD ETISH (#{selectedReportForReject.id})
        </h4>
        <button type="button" on:click={() => selectedReportForReject = null} class="text-slate-400 hover:text-white cursor-pointer">✕</button>
      </div>

      <!-- Player summary -->
      <div class="p-3 bg-cyber-void rounded-xl border border-slate-800 space-y-1 text-xs font-mono">
        <div class="text-slate-400">
          O'yinchi: <b class="text-slate-200">@{selectedReportForReject.username || 'noma\'lum'} (TG: {selectedReportForReject.telegram_id})</b>
        </div>
        <div class="text-slate-400 truncate">
          Murojaat: <span class="text-slate-300 italic">"{selectedReportForReject.description}"</span>
        </div>
      </div>

      <!-- Presets -->
      <div class="space-y-1.5">
        <span class="text-xs font-mono text-slate-400 block">Rad etish sababi shabloni:</span>
        <div class="space-y-1">
          {#each REJECT_PRESETS as p}
            <button
              type="button"
              on:click={() => selectRejectPreset(p)}
              class="w-full text-left px-3 py-2 rounded-lg text-xs font-mono transition-all cursor-pointer border {rejectPreset === p.id ? 'bg-rose-950/60 border-rose-500/60 text-rose-200 font-bold' : 'bg-slate-900/60 border-slate-800 text-slate-400 hover:text-slate-200 hover:border-slate-700'}"
            >
              • {p.text}
            </button>
          {/each}
        </div>
      </div>

      <!-- Detailed explanation textarea -->
      <div class="space-y-1">
        <label for="reject-reason-textarea" class="text-xs font-mono text-slate-400 block">Qo'shimcha izoh / sabab (O'yinchiga yetkaziladi):</label>
        <textarea
          id="reject-reason-textarea"
          bind:value={rejectReason}
          rows="3"
          placeholder="Rad etish sababini batafsil yozishingiz mumkin..."
          class="w-full bg-cyber-void border border-slate-700 rounded-xl p-3 text-slate-100 text-xs font-mono focus:outline-none focus:border-rose-500 placeholder-slate-600"
        ></textarea>
      </div>

      <!-- Notify checkbox -->
      <label class="flex items-center gap-2 cursor-pointer text-xs font-mono text-slate-300">
        <input
          type="checkbox"
          bind:checked={notifyUserOnReject}
          class="rounded bg-slate-800 border-slate-700 text-rose-500 focus:ring-rose-500"
        />
        <span>Telegram bot orqali o'yinchiga rad etish bildirishnomasini yuborish</span>
      </label>

      <!-- Action buttons -->
      <div class="flex items-center justify-end gap-2 pt-3 border-t border-slate-800">
        <button
          type="button"
          on:click={() => selectedReportForReject = null}
          class="px-4 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs font-mono cursor-pointer"
        >
          Bekor qilish
        </button>
        <button
          type="button"
          on:click={handleConfirmReject}
          disabled={isSubmittingReject}
          class="px-4 py-2 rounded-xl bg-rose-600 hover:bg-rose-500 text-white font-bold text-xs font-mono flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
        >
          <span>{isSubmittingReject ? 'Saqlanmoqda...' : '✕ Rad etishni tasdiqlash'}</span>
        </button>
      </div>
    </div>
  </div>
{/if}
