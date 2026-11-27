<script>
  import { onMount, onDestroy } from 'svelte';
  import { adminFetch, hasPermission, adminProfile, isSubAdmin } from '../stores/adminAuthStore';
  import AdminIcon from '../components/AdminIcon.svelte';

  let activeTournament = null;
  let archives = [];
  let isLoading = true;
  let isActionLoading = false;
  let timerInterval = null;
  let timeRemainingFormatted = '--:--:--';

  // Modals state
  let showEditSettingsModal = false;
  let showStartModal = false;
  let showFinalizeModal = false;
  let showDetailsModal = false;
  let selectedArchive = null;
  let archiveLeaderboard = [];
  let isLoadingLeaderboard = false;

  // Edit Settings form inputs
  let editName = '';
  let editStartDate = '';
  let editEndDate = '';
  let editPrize1st = '1800 UC';
  let editPrize2nd = '660 UC';
  let editPrize3rd = '325 UC';

  // Start Tournament form inputs
  let startName = '';
  let startStartDate = '';
  let startEndDate = '';
  let startPrize1st = '1800 UC';
  let startPrize2nd = '660 UC';
  let startPrize3rd = '325 UC';
  let startResetCoins = true;

  // Finalize form inputs
  let finAutoStartNext = false;
  let finNextDays = 14;
  let finNextPrize1st = '1800 UC';
  let finNextPrize2nd = '660 UC';
  let finNextPrize3rd = '325 UC';

  // Toast / notification
  let alertMessage = null;
  let alertType = 'success';

  function showAlert(msg, type = 'success') {
    alertMessage = msg;
    alertType = type;
    setTimeout(() => {
      if (alertMessage === msg) alertMessage = null;
    }, 4500);
  }

  onMount(async () => {
    await loadData();
    timerInterval = setInterval(updateTimer, 1000);
  });

  onDestroy(() => {
    if (timerInterval) clearInterval(timerInterval);
  });

  async function loadData() {
    isLoading = true;
    try {
      // 1. Load active tournament
      const activeRes = await adminFetch('/admin/tournaments/active');
      if (activeRes.ok) {
        activeTournament = await activeRes.json();
        if (activeTournament) {
          updateTimer();
        }
      } else {
        activeTournament = null;
      }

      // 2. Load historical archives
      const archivesRes = await adminFetch('/admin/tournaments/archives');
      if (archivesRes.ok) {
        archives = await archivesRes.json();
      }
    } catch (err) {
      console.error('Error loading tournament data:', err);
      showAlert("Ma'lumotlarni yuklashda xatolik yuz berdi", 'error');
    } finally {
      isLoading = false;
    }
  }

  function updateTimer() {
    if (!activeTournament || !activeTournament.end_date || !activeTournament.is_active) {
      timeRemainingFormatted = activeTournament && !activeTournament.is_active ? 'PAUZA' : '00k 00:00:00';
      return;
    }

    const end = new Date(activeTournament.end_date).getTime();
    const now = Date.now();
    const diff = Math.max(0, Math.floor((end - now) / 1000));

    const days = Math.floor(diff / 86400);
    const hours = Math.floor((diff % 86400) / 3600);
    const minutes = Math.floor((diff % 3600) / 60);
    const seconds = diff % 60;

    const pad = (n) => String(n).padStart(2, '0');
    timeRemainingFormatted = `${days}k ${pad(hours)}:${pad(minutes)}:${pad(seconds)}`;
  }

  function formatDate(isoStr) {
    if (!isoStr) return '-';
    try {
      const d = new Date(isoStr);
      return d.toLocaleDateString('uz-UZ', {
        year: 'numeric',
        month: 'short',
        day: 'numeric',
        hour: '2-digit',
        minute: '2-digit'
      });
    } catch {
      return isoStr;
    }
  }

  function toLocalInputString(isoStr) {
    if (!isoStr) return '';
    try {
      const d = new Date(isoStr);
      if (isNaN(d.getTime())) return '';
      const pad = (n) => String(n).padStart(2, '0');
      const YYYY = d.getFullYear();
      const MM = pad(d.getMonth() + 1);
      const DD = pad(d.getDate());
      const HH = pad(d.getHours());
      const mm = pad(d.getMinutes());
      return `${YYYY}-${MM}-${DD}T${HH}:${mm}`;
    } catch {
      return '';
    }
  }

  // --- MODAL CONTROLS ---

  function openEditModal() {
    if (!activeTournament) return;
    editName = activeTournament.name || '';
    editStartDate = toLocalInputString(activeTournament.start_date);
    editEndDate = toLocalInputString(activeTournament.end_date);
    editPrize1st = activeTournament.prize_1st || '1800 UC';
    editPrize2nd = activeTournament.prize_2nd || '660 UC';
    editPrize3rd = activeTournament.prize_3rd || '325 UC';
    showEditSettingsModal = true;
  }

  function adjustEditEndDateDays(days) {
    const base = editEndDate ? new Date(editEndDate) : new Date();
    base.setDate(base.getDate() + days);
    editEndDate = toLocalInputString(base.toISOString());
  }

  function openStartModal() {
    const nextNum = (archives?.length || 0) + (activeTournament ? 2 : 1);
    startName = `Musobaqa #${nextNum}`;
    const now = new Date();
    startStartDate = toLocalInputString(now.toISOString());
    const end = new Date(now.getTime() + 14 * 86400 * 1000);
    startEndDate = toLocalInputString(end.toISOString());
    startPrize1st = '1800 UC';
    startPrize2nd = '660 UC';
    startPrize3rd = '325 UC';
    startResetCoins = true;
    showStartModal = true;
  }

  function setStartPresetDays(days) {
    const base = startStartDate ? new Date(startStartDate) : new Date();
    const end = new Date(base.getTime() + days * 86400 * 1000);
    startEndDate = toLocalInputString(end.toISOString());
  }

  // --- ACTIONS ---

  async function handleSaveSettings() {
    if (!activeTournament) return;
    if (!editStartDate || !editEndDate) {
      showAlert("Boshlanish va tugash sanalarini to'liq kiriting!", 'error');
      return;
    }
    const startMs = new Date(editStartDate).getTime();
    const endMs = new Date(editEndDate).getTime();
    if (isNaN(startMs) || isNaN(endMs)) {
      showAlert("Kiritilgan sana formati noto'g'ri!", 'error');
      return;
    }
    if (endMs <= startMs) {
      showAlert("Tugash sanasi boshlanish sanasidan keyin bo'lishi shart!", 'error');
      return;
    }

    isActionLoading = true;
    try {
      const res = await adminFetch(`/admin/tournaments/${activeTournament.id}/settings`, {
        method: 'PATCH',
        body: JSON.stringify({
          name: editName,
          start_date: new Date(editStartDate).toISOString(),
          end_date: new Date(editEndDate).toISOString(),
          prize_1st: editPrize1st,
          prize_2nd: editPrize2nd,
          prize_3rd: editPrize3rd
        })
      });

      if (res.ok) {
        activeTournament = await res.json();
        showEditSettingsModal = false;
        showAlert("Musobaqa vaqti va sozlamalari muvaffaqiyatli saqlandi! ✅");
        updateTimer();
      } else {
        const err = await res.json();
        showAlert(err.detail || "Saqlashda xatolik yuz berdi", 'error');
      }
    } catch (err) {
      showAlert("Tarmoq xatosi", 'error');
    } finally {
      isActionLoading = false;
    }
  }

  async function handleStartTournament() {
    if (!startName || !startStartDate || !startEndDate) {
      showAlert("Iltimos, barcha maydonlarni to'ldiring!", 'error');
      return;
    }
    const startMs = new Date(startStartDate).getTime();
    const endMs = new Date(startEndDate).getTime();
    if (isNaN(startMs) || isNaN(endMs)) {
      showAlert("Kiritilgan sana formati noto'g'ri!", 'error');
      return;
    }
    if (endMs <= startMs) {
      showAlert("Tugash sanasi boshlanish sanasidan keyin bo'lishi shart!", 'error');
      return;
    }

    isActionLoading = true;
    try {
      const res = await adminFetch('/admin/tournaments/start', {
        method: 'POST',
        body: JSON.stringify({
          name: startName,
          start_date: new Date(startStartDate).toISOString(),
          end_date: new Date(startEndDate).toISOString(),
          prize_1st: startPrize1st,
          prize_2nd: startPrize2nd,
          prize_3rd: startPrize3rd,
          reset_coins: startResetCoins
        })
      });

      if (res.ok) {
        activeTournament = await res.json();
        showStartModal = false;
        showAlert(`'${activeTournament.name}' muvaffaqiyatli boshlandi! 🚀`);
        await loadData();
      } else {
        const err = await res.json();
        showAlert(err.detail || "Musobaqani boshlashda xatolik yuz berdi", 'error');
      }
    } catch (err) {
      showAlert("Tarmoq xatosi", 'error');
    } finally {
      isActionLoading = false;
    }
  }

  async function handleTogglePause() {
    if (!activeTournament) return;
    isActionLoading = true;
    try {
      const endpoint = activeTournament.is_active
        ? `/admin/tournaments/${activeTournament.id}/pause`
        : `/admin/tournaments/${activeTournament.id}/resume`;
      const res = await adminFetch(endpoint, { method: 'POST' });
      if (res.ok) {
        const result = await res.json();
        showAlert(result.message || "Holat muvaffaqiyatli yangilandi!");
        await loadData();
      } else {
        const err = await res.json();
        showAlert(err.detail || "Xatolik yuz berdi", 'error');
      }
    } catch (err) {
      showAlert("Tarmoq xatosi", 'error');
    } finally {
      isActionLoading = false;
    }
  }

  async function handleFinalizeTournament() {
    if (!activeTournament) return;
    isActionLoading = true;
    try {
      const res = await adminFetch(`/admin/tournaments/${activeTournament.id}/finalize`, {
        method: 'POST',
        body: JSON.stringify({
          auto_start_next: finAutoStartNext,
          next_duration_days: finNextDays,
          next_prize_1st: finNextPrize1st,
          next_prize_2nd: finNextPrize2nd,
          next_prize_3rd: finNextPrize3rd
        })
      });

      if (res.ok) {
        const result = await res.json();
        showFinalizeModal = false;
        showAlert(result.message || "Musobaqa yakunlandi va arxivlandi!");
        await loadData();
      } else {
        const err = await res.json();
        showAlert(err.detail || "Musobaqani yakunlashda xatolik yuz berdi", 'error');
      }
    } catch (err) {
      showAlert("Tarmoq xatosi", 'error');
    } finally {
      isActionLoading = false;
    }
  }

  async function handleDownloadExcel(tournamentId, tournamentNumber) {
    try {
      showAlert("Excel fayli tayyorlanmoqda...", "info");
      const res = await adminFetch(`/admin/tournaments/archives/${tournamentId}/export-excel`);
      if (!res.ok) {
        showAlert("Excel faylini yuklashda xatolik yuz berdi", "error");
        return;
      }

      const blob = await res.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `FX_Arena_Musobaqa_${tournamentNumber}_Natijalari_${new Date().toISOString().slice(0, 10)}.xlsx`;
      document.body.appendChild(a);
      a.click();
      window.URL.revokeObjectURL(url);
      document.body.removeChild(a);

      showAlert("Excel hisobot muvaffaqiyatli yuklab olindi! ✅");
    } catch (err) {
      console.error(err);
      showAlert("Yuklab olishda xatolik", "error");
    }
  }

  async function handleSendTelegram(tournamentId, tournamentNumber) {
    try {
      showAlert("Excel hisobot Telegram botingizga yuborilmoqda... ⏳", "info");
      const res = await adminFetch(`/admin/tournaments/archives/${tournamentId}/send-telegram`, {
        method: 'POST'
      });
      const data = await res.json();
      if (res.ok && data.success) {
        showAlert(data.message || "Excel hisobot Telegram botingizga yuborildi! 📲", "success");
      } else {
        showAlert(data.detail || "Telegramga yuborishda xatolik yuz berdi", "error");
      }
    } catch (err) {
      console.error(err);
      showAlert("Tarmoq xatosi", "error");
    }
  }

  async function handleOpenDetails(archive) {
    selectedArchive = archive;
    showDetailsModal = true;
    isLoadingLeaderboard = true;
    archiveLeaderboard = [];

    try {
      const res = await adminFetch(`/admin/tournaments/archives/${archive.id}/leaderboard?limit=100`);
      if (res.ok) {
        const data = await res.json();
        archiveLeaderboard = data.leaderboard || [];
      }
    } catch (err) {
      console.error(err);
    } finally {
      isLoadingLeaderboard = false;
    }
  }
</script>

<div class="space-y-6 pb-12">
  <!-- Toast Notification -->
  {#if alertMessage}
    <div
      class="fixed top-4 right-4 z-50 px-4 py-3 rounded-xl border font-mono text-xs flex items-center gap-2 shadow-2xl transition-all duration-300 animate-slide-in
      {alertType === 'error' ? 'bg-rose-950/90 border-rose-500/50 text-rose-200 shadow-rose-950/50' : 'bg-emerald-950/90 border-emerald-500/50 text-emerald-200 shadow-emerald-950/50'}"
    >
      <AdminIcon name={alertType === 'error' ? 'warning' : 'check_circle'} size={16} />
      <span>{alertMessage}</span>
    </div>
  {/if}

  <!-- Header Section with Actions -->
  <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 bg-cyber-surface/60 border border-cyber-cyan/30 rounded-2xl p-4 backdrop-blur-md">
    <div class="flex items-center gap-3">
      <div class="w-10 h-10 rounded-xl bg-amber-500/15 border border-amber-500/40 flex items-center justify-center text-amber-400 shadow-[0_0_15px_rgba(245,158,11,0.25)]">
        <AdminIcon name="trophy" size={22} color="#fbbf24" />
      </div>
      <div>
        <h1 class="text-base sm:text-lg font-headline font-black text-slate-100 flex items-center gap-2">
          🏆 MUSOBAQALAR VA ARXIVLAR HUD
        </h1>
        <p class="text-xs font-mono text-slate-400">
          Vaqtli raqobat oynasi, sovrinlar jamg'armasi va Excel hisobotlar
        </p>
      </div>
    </div>

    <div class="flex items-center gap-2 self-start sm:self-auto">
      <button
        type="button"
        on:click={openStartModal}
        class="px-3.5 py-1.5 rounded-xl bg-amber-500 hover:bg-amber-400 text-slate-950 text-xs font-mono font-bold flex items-center gap-1.5 transition-all active:scale-95 shadow-[0_0_15px_rgba(245,158,11,0.3)]"
      >
        <AdminIcon name="trophy" size={14} color="#020617" />
        <span>Yangi Musobaqa Boshlash</span>
      </button>

      <button
        type="button"
        on:click={loadData}
        disabled={isLoading}
        class="px-3 py-1.5 rounded-lg bg-cyber-surface hover:bg-slate-800 border border-slate-700 hover:border-cyber-cyan/50 text-xs font-mono text-slate-300 flex items-center gap-1.5 transition-all active:scale-95 disabled:opacity-50"
      >
        <AdminIcon name="refresh" size={14} className={isLoading ? 'animate-spin' : ''} />
        <span>Yangilash</span>
      </button>
    </div>
  </div>

  {#if isLoading}
    <div class="flex flex-col items-center justify-center py-20 gap-3">
      <div class="w-10 h-10 rounded-full border-2 border-amber-400/20 border-t-amber-400 animate-spin"></div>
      <span class="text-xs font-mono text-slate-400">Musobaqa ma'lumotlari yuklanmoqda...</span>
    </div>
  {:else}
    <!-- =============================================================== -->
    <!-- SECTION 1: LIVE ACTIVE TOURNAMENT COCKPIT / PAUSE STATUS       -->
    <!-- =============================================================== -->
    {#if activeTournament}
      <div class="bg-gradient-to-br from-cyber-surface via-cyber-surface/90 to-amber-950/20 border border-amber-500/40 rounded-2xl p-4 sm:p-6 relative overflow-hidden shadow-[0_0_30px_rgba(245,158,11,0.12)]">
        <!-- Top Status Bar -->
        <div class="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-amber-500/20">
          <div class="flex items-center gap-2">
            {#if activeTournament.is_active}
              <span class="relative flex h-3 w-3">
                <span class="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75"></span>
                <span class="relative inline-flex rounded-full h-3 w-3 bg-emerald-500"></span>
              </span>
              <span class="text-xs font-mono font-bold text-emerald-400 tracking-wider">
                FAOL MUSOBAQA
              </span>
            {:else}
              <span class="relative flex h-3 w-3">
                <span class="relative inline-flex rounded-full h-3 w-3 bg-amber-500"></span>
              </span>
              <span class="text-xs font-mono font-bold text-amber-400 tracking-wider">
                TO'XTATILGAN (PAUZA)
              </span>
            {/if}
            <span class="text-xs font-mono text-slate-400">|</span>
            <span class="text-sm font-headline font-black text-amber-300 tracking-wide">
              {activeTournament.name} (#{activeTournament.number})
            </span>
          </div>

          <!-- Countdown Pill -->
          <div class="flex items-center gap-2 px-3 py-1.5 rounded-xl bg-amber-500/15 border border-amber-500/40 shadow-[0_0_15px_rgba(245,158,11,0.2)]">
            <AdminIcon name="clock" size={15} color="#fbbf24" />
            <span class="text-xs font-mono text-amber-200/80">Qolgan vaqt:</span>
            <span class="text-xs font-mono font-black text-amber-400 tracking-wider">
              {timeRemainingFormatted}
            </span>
          </div>
        </div>

        <!-- Telemetry Stats Cards -->
        <div class="grid grid-cols-2 lg:grid-cols-4 gap-3 my-4">
          <!-- Start Date -->
          <div class="bg-cyber-void/80 border border-slate-800 rounded-xl p-3 flex flex-col justify-between">
            <div class="flex items-center gap-1.5 text-[11px] font-mono text-slate-400">
              <AdminIcon name="calendar" size={13} color="#94a3b8" />
              <span>Boshlangan sana:</span>
            </div>
            <div class="text-xs font-mono font-bold text-slate-200 mt-1">
              {formatDate(activeTournament.start_date)}
            </div>
          </div>

          <!-- End Date -->
          <div class="bg-cyber-void/80 border border-slate-800 rounded-xl p-3 flex flex-col justify-between">
            <div class="flex items-center gap-1.5 text-[11px] font-mono text-slate-400">
              <AdminIcon name="calendar" size={13} color="#f59e0b" />
              <span>Tugash muddati:</span>
            </div>
            <div class="text-xs font-mono font-bold text-amber-400 mt-1">
              {formatDate(activeTournament.end_date)}
            </div>
          </div>

          <!-- Participants -->
          <div class="bg-cyber-void/80 border border-slate-800 rounded-xl p-3 flex flex-col justify-between">
            <div class="flex items-center gap-1.5 text-[11px] font-mono text-slate-400">
              <AdminIcon name="badge" size={13} color="#38bdf8" />
              <span>Faol O'yinchilar:</span>
            </div>
            <div class="text-sm font-mono font-black text-sky-400 mt-1">
              {activeTournament.total_participants} nafar
            </div>
          </div>

          <!-- Total Coins -->
          <div class="bg-cyber-void/80 border border-slate-800 rounded-xl p-3 flex flex-col justify-between">
            <div class="flex items-center gap-1.5 text-[11px] font-mono text-slate-400">
              <AdminIcon name="award" size={13} color="#facc15" />
              <span>Jami Yig'ilgan:</span>
            </div>
            <div class="text-sm font-mono font-black text-yellow-400 mt-1">
              {activeTournament.total_coins_collected?.toLocaleString()} FXC
            </div>
          </div>
        </div>

        <!-- Prize Pool Banner -->
        <div class="bg-cyber-void/90 border border-amber-500/30 rounded-xl p-3.5 mb-4">
          <div class="text-[11px] font-mono uppercase tracking-wider text-amber-400/80 mb-2.5 flex items-center justify-between">
            <span class="flex items-center gap-1.5 font-bold">
              🎁 Sovrinlar Jamg'armasi (Top 3):
            </span>
            <button
              type="button"
              on:click={openEditModal}
              class="text-[10px] text-amber-300 hover:text-amber-100 flex items-center gap-1 hover:underline"
            >
              <AdminIcon name="edit" size={11} />
              <span>Sozlash</span>
            </button>
          </div>
          <div class="grid grid-cols-1 sm:grid-cols-3 gap-2">
            <div class="bg-amber-500/10 border border-amber-500/30 rounded-lg p-2.5 flex items-center gap-2.5">
              <span class="text-lg">🥇</span>
              <div>
                <div class="text-[10px] font-mono text-amber-300 font-bold">1-O'RIN SOVRINI</div>
                <div class="text-xs font-mono font-black text-amber-400">{activeTournament.prize_1st}</div>
              </div>
            </div>
            <div class="bg-slate-400/10 border border-slate-400/30 rounded-lg p-2.5 flex items-center gap-2.5">
              <span class="text-lg">🥈</span>
              <div>
                <div class="text-[10px] font-mono text-slate-300 font-bold">2-O'RIN SOVRINI</div>
                <div class="text-xs font-mono font-black text-slate-200">{activeTournament.prize_2nd}</div>
              </div>
            </div>
            <div class="bg-amber-700/10 border border-amber-700/30 rounded-lg p-2.5 flex items-center gap-2.5">
              <span class="text-lg">🥉</span>
              <div>
                <div class="text-[10px] font-mono text-amber-600 font-bold">3-O'RIN SOVRINI</div>
                <div class="text-xs font-mono font-black text-amber-500">{activeTournament.prize_3rd}</div>
              </div>
            </div>
          </div>
        </div>

        <!-- Action Buttons -->
        <div class="flex flex-wrap items-center gap-2.5 pt-1">
          <button
            type="button"
            on:click={openEditModal}
            class="px-3.5 py-2 rounded-xl bg-amber-500/15 hover:bg-amber-500/25 border border-amber-500/40 text-amber-300 text-xs font-mono font-bold flex items-center gap-2 transition-all active:scale-95 shadow-[0_0_15px_rgba(245,158,11,0.15)]"
          >
            <AdminIcon name="clock" size={14} color="#f59e0b" />
            <span>⚙️ Vaqt va Sozlamalarni Tahrirlash</span>
          </button>

          <button
            type="button"
            on:click={handleTogglePause}
            disabled={isActionLoading}
            class="px-3.5 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-200 text-xs font-mono font-bold flex items-center gap-2 transition-all active:scale-95"
          >
            <span>{activeTournament.is_active ? '⏸️ To\'xtatish (Pauza)' : '▶️ Qayta Faollashtirish'}</span>
          </button>

          <div class="flex-1"></div>

          <button
            type="button"
            on:click={() => showFinalizeModal = true}
            class="px-4 py-2 rounded-xl bg-rose-600/20 hover:bg-rose-600/30 border border-rose-500/50 text-rose-300 hover:text-white text-xs font-mono font-black flex items-center gap-2 transition-all active:scale-95 shadow-[0_0_15px_rgba(244,63,94,0.2)]"
          >
            <AdminIcon name="trophy" size={15} color="#fb7185" />
            <span>🏁 Musobaqani Yakunlash & Arxivlash</span>
          </button>
        </div>
      </div>
    {:else}
      <!-- OFF-SEASON / NO ACTIVE TOURNAMENT STATE -->
      <div class="bg-gradient-to-br from-cyber-surface via-cyber-surface/90 to-slate-900 border border-slate-700/60 rounded-2xl p-6 text-center space-y-3">
        <div class="w-14 h-14 rounded-2xl bg-amber-500/10 border border-amber-500/30 flex items-center justify-center mx-auto text-amber-400">
          <span class="text-3xl">⏸️</span>
        </div>
        <div>
          <h3 class="text-base font-headline font-bold text-slate-100">
            Hozirda musobaqalar tanaffusda (Faol musobaqa mavjud emas)
          </h3>
          <p class="text-xs font-mono text-slate-400 mt-1 max-w-md mx-auto">
            Tizimda musobaqa vaqti ketmayapti. Foydalanuvchilar Mini App va Botda musobaqa tanaffusda ekanligini ko'rmoqda. Istalgan vaqtda yangi muddat va sovrinlar bilan yangi musobaqa start qilishingiz mumkin.
          </p>
        </div>
        <div class="pt-2">
          <button
            type="button"
            on:click={openStartModal}
            class="px-5 py-2.5 rounded-xl bg-amber-500 hover:bg-amber-400 text-slate-950 font-headline font-bold text-xs flex items-center gap-2 mx-auto transition-all active:scale-95 shadow-[0_0_20px_rgba(245,158,11,0.25)]"
          >
            <AdminIcon name="trophy" size={16} color="#020617" />
            <span>➕ Yangi Musobaqa Boshlash</span>
          </button>
        </div>
      </div>
    {/if}

    <!-- =============================================================== -->
    <!-- SECTION 2: HISTORICAL TOURNAMENT ARCHIVES & EXCEL EXPORTS       -->
    <!-- =============================================================== -->
    <div class="space-y-4 pt-2">
      <div class="flex items-center justify-between">
        <div class="flex items-center gap-2">
          <span class="text-sm font-headline font-black text-slate-200 flex items-center gap-2">
            📚 TARIXIY MUSOBAQALAR ARXIVI ({archives.length})
          </span>
          <span class="text-[10px] font-mono px-2 py-0.5 rounded-full bg-slate-800 text-slate-400 border border-slate-700">
            EXCEL & TELEMETRIYA
          </span>
        </div>
      </div>

      {#if archives.length === 0}
        <div class="bg-cyber-surface/40 border border-slate-800/80 rounded-2xl p-8 text-center">
          <p class="text-xs font-mono text-slate-400">
            Hozircha arxivlangan musobaqalar mavjud emas. Musobaqa yakunlangach, uning to'liq natijalari shu yerda saqlanadi.
          </p>
        </div>
      {:else}
        <div class="space-y-3">
          {#each archives as arc}
            <div class="bg-cyber-surface/80 border border-slate-800 hover:border-slate-700 rounded-2xl p-4 transition-all">
              <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-3 border-b border-slate-800">
                <div class="flex items-center gap-3">
                  <div class="w-9 h-9 rounded-xl bg-slate-800 border border-slate-700 flex items-center justify-center font-headline font-bold text-amber-400 text-xs">
                    #{arc.number}
                  </div>
                  <div>
                    <h3 class="text-sm font-headline font-black text-slate-100">
                      {arc.name}
                    </h3>
                    <div class="text-[11px] font-mono text-slate-400 flex items-center gap-2 mt-0.5">
                      <span>{formatDate(arc.start_date)} — {formatDate(arc.end_date)}</span>
                      <span>•</span>
                      <span class="text-sky-400">{arc.total_participants} ishtirokchi</span>
                      <span>•</span>
                      <span class="text-yellow-400">{arc.total_coins_collected?.toLocaleString()} FXC</span>
                    </div>
                  </div>
                </div>

                <!-- Export & Details Actions -->
                <div class="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    on:click={() => handleSendTelegram(arc.id, arc.number)}
                    class="px-3 py-1.5 rounded-xl bg-sky-500/15 hover:bg-sky-500/25 border border-sky-500/40 text-sky-300 text-xs font-mono font-bold flex items-center gap-1.5 transition-all active:scale-95 shadow-[0_0_12px_rgba(56,189,248,0.2)]"
                    title="Excel hisobotni Telegram botingizga yuborish (mobile va desktop uchun qulay)"
                  >
                    <span class="text-sm">📲</span>
                    <span>Telegramga Yuborish (.xlsx)</span>
                  </button>

                  <button
                    type="button"
                    on:click={() => handleDownloadExcel(arc.id, arc.number)}
                    class="px-2.5 py-1.5 rounded-xl bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-300 hover:text-white text-xs font-mono flex items-center gap-1.5 transition-all active:scale-95"
                    title="Faylni brauzer orqali yuklab olish (kompyuter uchun)"
                  >
                    <AdminIcon name="download" size={13} color="#94a3b8" />
                    <span>Yuklash</span>
                  </button>

                  <button
                    type="button"
                    on:click={() => handleOpenDetails(arc)}
                    class="px-3 py-1.5 rounded-xl bg-cyber-void hover:bg-slate-800 border border-slate-700 text-slate-300 text-xs font-mono flex items-center gap-1.5 transition-all active:scale-95"
                  >
                    <AdminIcon name="eye" size={14} />
                    <span>Batafsil</span>
                  </button>
                </div>
              </div>

              <!-- Top 3 Podium Winners Preview -->
              {#if arc.top_winners && arc.top_winners.length > 0}
                <div class="grid grid-cols-1 sm:grid-cols-3 gap-2.5 mt-3 pt-1">
                  {#each arc.top_winners as winner}
                    <div class="bg-cyber-void/80 border rounded-xl p-2.5 flex items-center gap-2.5
                      {winner.rank === 1 ? 'border-amber-500/40 bg-amber-500/5' : winner.rank === 2 ? 'border-slate-500/40' : 'border-amber-700/40'}">
                      <span class="text-lg">
                        {winner.rank === 1 ? '🥇' : winner.rank === 2 ? '🥈' : '🥉'}
                      </span>
                      <div class="min-w-0 flex-1">
                        <div class="text-xs font-headline font-bold text-slate-100 truncate">
                          {winner.username ? `@${winner.username}` : (winner.first_name || `User #${winner.user_id}`)}
                        </div>
                        <div class="text-[10px] font-mono text-slate-400 flex items-center gap-2 truncate">
                          <span>PUBG: {winner.pubg_id || '-'}</span>
                          <span>•</span>
                          <span class="text-yellow-400">{winner.coins_collected?.toLocaleString()} FXC</span>
                        </div>
                        {#if winner.prize_won}
                          <div class="text-[10px] font-mono font-bold text-amber-400 mt-0.5">
                            Sovrin: {winner.prize_won}
                          </div>
                        {/if}
                      </div>
                    </div>
                  {/each}
                </div>
              {/if}
            </div>
          {/each}
        </div>
      {/if}
    </div>
  {/if}
</div>

<!-- =============================================================== -->
<!-- MODAL: EDIT TOURNAMENT DATES & SETTINGS                         -->
<!-- =============================================================== -->
{#if showEditSettingsModal}
  <div class="fixed inset-0 z-50 bg-black/80 backdrop-blur-sm flex items-center justify-center p-4">
    <div class="bg-cyber-void border border-amber-500/40 rounded-2xl max-w-lg w-full p-5 space-y-4 shadow-2xl relative max-h-[90vh] overflow-y-auto">
      <div class="flex items-center justify-between pb-3 border-b border-slate-800">
        <h3 class="text-sm font-headline font-black text-amber-300 flex items-center gap-2">
          ⚙️ MUSOBAQA VAQTI VA SOZLAMALARINI TAHRIRLASH
        </h3>
        <button type="button" on:click={() => showEditSettingsModal = false} class="text-slate-400 hover:text-white">
          <AdminIcon name="close" size={16} />
        </button>
      </div>

      <div class="space-y-4 text-xs font-mono">
        <!-- Tournament Name -->
        <label class="block">
          <span class="text-slate-300 font-bold block mb-1">Musobaqa Nomi:</span>
          <input
            type="text"
            bind:value={editName}
            class="w-full bg-cyber-surface border border-slate-700 rounded-xl px-3 py-2 text-slate-100 font-mono text-xs focus:border-amber-400 outline-none"
          />
        </label>

        <!-- Date Inputs Grid -->
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <label class="block">
            <span class="text-slate-300 font-bold block mb-1">📅 Boshlanish Sanasi & Vaqti:</span>
            <input
              type="datetime-local"
              bind:value={editStartDate}
              class="w-full bg-cyber-surface border border-slate-700 rounded-xl px-3 py-2 text-slate-100 font-mono text-xs focus:border-amber-400 outline-none"
            />
          </label>

          <label class="block">
            <span class="text-amber-400 font-bold block mb-1">⏰ Tugash Sanasi & Vaqti:</span>
            <input
              type="datetime-local"
              bind:value={editEndDate}
              class="w-full bg-cyber-surface border border-amber-500/50 rounded-xl px-3 py-2 text-slate-100 font-mono text-xs focus:border-amber-400 outline-none"
            />
          </label>
        </div>

        <!-- Quick End Date Adjusters -->
        <div class="bg-slate-900/80 border border-slate-800 rounded-xl p-3 space-y-2">
          <span class="text-slate-400 text-[11px] font-bold block">Tugash muddatini tezkor o'zgartirish (Tugash sanasiga qo'shish/ayirish):</span>
          <div class="grid grid-cols-5 gap-1.5">
            <button
              type="button"
              on:click={() => adjustEditEndDateDays(-1)}
              class="py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-rose-300 text-[10px] font-bold active:scale-95"
            >
              -1 Kun
            </button>
            <button
              type="button"
              on:click={() => adjustEditEndDateDays(1)}
              class="py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-emerald-300 text-[10px] font-bold active:scale-95"
            >
              +1 Kun
            </button>
            <button
              type="button"
              on:click={() => adjustEditEndDateDays(3)}
              class="py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-amber-300 text-[10px] font-bold active:scale-95"
            >
              +3 Kun
            </button>
            <button
              type="button"
              on:click={() => adjustEditEndDateDays(7)}
              class="py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-amber-300 text-[10px] font-bold active:scale-95"
            >
              +7 Kun
            </button>
            <button
              type="button"
              on:click={() => adjustEditEndDateDays(14)}
              class="py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-amber-300 text-[10px] font-bold active:scale-95"
            >
              +14 Kun
            </button>
          </div>
        </div>

        <!-- Prizes Section -->
        <div class="pt-2 border-t border-slate-800 space-y-2.5">
          <span class="text-slate-300 font-bold block">🎁 Sovrinlar Jamg'armasi (Top-3):</span>
          <div class="grid grid-cols-1 sm:grid-cols-3 gap-2">
            <label class="block">
              <span class="text-amber-400 text-[10px] font-bold block mb-1">🥇 1-O'rin:</span>
              <input
                type="text"
                bind:value={editPrize1st}
                class="w-full bg-cyber-surface border border-slate-700 rounded-xl px-3 py-1.5 text-slate-100 font-mono text-xs focus:border-amber-400 outline-none"
              />
            </label>
            <label class="block">
              <span class="text-slate-300 text-[10px] font-bold block mb-1">🥈 2-O'rin:</span>
              <input
                type="text"
                bind:value={editPrize2nd}
                class="w-full bg-cyber-surface border border-slate-700 rounded-xl px-3 py-1.5 text-slate-100 font-mono text-xs focus:border-amber-400 outline-none"
              />
            </label>
            <label class="block">
              <span class="text-amber-600 text-[10px] font-bold block mb-1">🥉 3-O'rin:</span>
              <input
                type="text"
                bind:value={editPrize3rd}
                class="w-full bg-cyber-surface border border-slate-700 rounded-xl px-3 py-1.5 text-slate-100 font-mono text-xs focus:border-amber-400 outline-none"
              />
            </label>
          </div>
        </div>
      </div>

      <div class="flex items-center justify-end gap-2 pt-3 border-t border-slate-800">
        <button
          type="button"
          on:click={() => showEditSettingsModal = false}
          class="px-4 py-2 rounded-xl bg-slate-800 text-slate-300 text-xs font-mono"
        >
          Bekor qilish
        </button>
        <button
          type="button"
          on:click={handleSaveSettings}
          disabled={isActionLoading}
          class="px-5 py-2 rounded-xl bg-amber-500 hover:bg-amber-400 text-slate-950 font-bold text-xs font-mono disabled:opacity-50 shadow-[0_0_15px_rgba(245,158,11,0.3)]"
        >
          {isActionLoading ? 'Saqlanmoqda...' : '💾 Sozlamalarni Saqlash'}
        </button>
      </div>
    </div>
  </div>
{/if}

<!-- =============================================================== -->
<!-- MODAL: START NEW TOURNAMENT                                     -->
<!-- =============================================================== -->
{#if showStartModal}
  <div class="fixed inset-0 z-50 bg-black/80 backdrop-blur-sm flex items-center justify-center p-4">
    <div class="bg-cyber-void border border-amber-500/50 rounded-2xl max-w-lg w-full p-5 space-y-4 shadow-2xl relative max-h-[90vh] overflow-y-auto">
      <div class="flex items-center justify-between pb-3 border-b border-slate-800">
        <h3 class="text-sm font-headline font-black text-amber-300 flex items-center gap-2">
          🚀 YANGI MUSOBAQA BOSHLASH
        </h3>
        <button type="button" on:click={() => showStartModal = false} class="text-slate-400 hover:text-white">
          <AdminIcon name="close" size={16} />
        </button>
      </div>

      <div class="space-y-4 text-xs font-mono">
        <label class="block">
          <span class="text-slate-300 font-bold block mb-1">Musobaqa Nomi:</span>
          <input
            type="text"
            bind:value={startName}
            placeholder="masalan: Musobaqa #3"
            class="w-full bg-cyber-surface border border-slate-700 rounded-xl px-3 py-2 text-slate-100 font-mono text-xs focus:border-amber-400 outline-none"
          />
        </label>

        <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <label class="block">
            <span class="text-slate-300 font-bold block mb-1">📅 Boshlanish Vaqti:</span>
            <input
              type="datetime-local"
              bind:value={startStartDate}
              class="w-full bg-cyber-surface border border-slate-700 rounded-xl px-3 py-2 text-slate-100 font-mono text-xs focus:border-amber-400 outline-none"
            />
          </label>

          <label class="block">
            <span class="text-amber-400 font-bold block mb-1">⏰ Tugash Vaqti:</span>
            <input
              type="datetime-local"
              bind:value={startEndDate}
              class="w-full bg-cyber-surface border border-amber-500/50 rounded-xl px-3 py-2 text-slate-100 font-mono text-xs focus:border-amber-400 outline-none"
            />
          </label>
        </div>

        <!-- Duration presets -->
        <div class="bg-slate-900/80 border border-slate-800 rounded-xl p-3 space-y-1.5">
          <span class="text-slate-400 text-[11px] font-bold block">Tezkor davomiylik tanlash:</span>
          <div class="grid grid-cols-3 gap-2">
            <button
              type="button"
              on:click={() => setStartPresetDays(7)}
              class="py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-200 text-xs font-bold active:scale-95"
            >
              7 Kun
            </button>
            <button
              type="button"
              on:click={() => setStartPresetDays(14)}
              class="py-1.5 rounded-lg bg-amber-500/20 hover:bg-amber-500/30 border border-amber-500/40 text-amber-300 text-xs font-bold active:scale-95"
            >
              14 Kun (Standart)
            </button>
            <button
              type="button"
              on:click={() => setStartPresetDays(30)}
              class="py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-200 text-xs font-bold active:scale-95"
            >
              30 Kun
            </button>
          </div>
        </div>

        <!-- Prizes -->
        <div class="pt-2 border-t border-slate-800 space-y-2.5">
          <span class="text-slate-300 font-bold block">🎁 Top 3 Sovrinlar Fondi:</span>
          <div class="grid grid-cols-1 sm:grid-cols-3 gap-2">
            <label class="block">
              <span class="text-amber-400 text-[10px] font-bold block mb-1">🥇 1-O'rin:</span>
              <input
                type="text"
                bind:value={startPrize1st}
                class="w-full bg-cyber-surface border border-slate-700 rounded-xl px-3 py-1.5 text-slate-100 font-mono text-xs focus:border-amber-400 outline-none"
              />
            </label>
            <label class="block">
              <span class="text-slate-300 text-[10px] font-bold block mb-1">🥈 2-O'rin:</span>
              <input
                type="text"
                bind:value={startPrize2nd}
                class="w-full bg-cyber-surface border border-slate-700 rounded-xl px-3 py-1.5 text-slate-100 font-mono text-xs focus:border-amber-400 outline-none"
              />
            </label>
            <label class="block">
              <span class="text-amber-600 text-[10px] font-bold block mb-1">🥉 3-O'rin:</span>
              <input
                type="text"
                bind:value={startPrize3rd}
                class="w-full bg-cyber-surface border border-slate-700 rounded-xl px-3 py-1.5 text-slate-100 font-mono text-xs focus:border-amber-400 outline-none"
              />
            </label>
          </div>
        </div>

        <!-- Reset Coins Checkbox -->
        <label class="flex items-center gap-2.5 bg-slate-900/90 border border-slate-800 rounded-xl p-3 cursor-pointer">
          <input
            type="checkbox"
            bind:checked={startResetCoins}
            class="rounded bg-slate-800 border-slate-700 text-amber-500 focus:ring-amber-500 w-4 h-4"
          />
          <span class="text-slate-200 text-xs">
            Ishtirokchilar musobaqa tangalarini 0 ga tushirish (yangi musobaqani toza start qilish uchun)
          </span>
        </label>
      </div>

      <div class="flex items-center justify-end gap-2 pt-3 border-t border-slate-800">
        <button
          type="button"
          on:click={() => showStartModal = false}
          class="px-4 py-2 rounded-xl bg-slate-800 text-slate-300 text-xs font-mono"
        >
          Bekor qilish
        </button>
        <button
          type="button"
          on:click={handleStartTournament}
          disabled={isActionLoading}
          class="px-5 py-2 rounded-xl bg-amber-500 hover:bg-amber-400 text-slate-950 font-bold text-xs font-mono disabled:opacity-50 shadow-[0_0_15px_rgba(245,158,11,0.3)]"
        >
          {isActionLoading ? 'Boshlanmoqda...' : '🚀 Musobaqani Boshlash'}
        </button>
      </div>
    </div>
  </div>
{/if}

<!-- =============================================================== -->
<!-- MODAL: FINALIZE & ARCHIVE TOURNAMENT                            -->
<!-- =============================================================== -->
{#if showFinalizeModal}
  <div class="fixed inset-0 z-50 bg-black/85 backdrop-blur-sm flex items-center justify-center p-4">
    <div class="bg-cyber-void border border-rose-500/50 rounded-2xl max-w-lg w-full p-5 space-y-4 shadow-2xl relative">
      <div class="flex items-center justify-between pb-3 border-b border-rose-500/20">
        <h3 class="text-sm font-headline font-black text-rose-400 flex items-center gap-2">
          ⚠️ MUSOBAQANI YAKUNLASH VA ARXIVLASH
        </h3>
        <button type="button" on:click={() => showFinalizeModal = false} class="text-slate-400 hover:text-white">
          <AdminIcon name="close" size={16} />
        </button>
      </div>

      <div class="space-y-3 text-xs font-mono text-slate-300">
        <p class="text-slate-300">
          Ushbu amalni tasdiqlasangiz:
        </p>
        <ul class="list-disc list-inside space-y-1 text-slate-400 bg-slate-900/60 p-3 rounded-xl border border-slate-800">
          <li>Mavjud peshqadamlar jadvali o'zgarmas holatda arxivga olinadi.</li>
          <li>Top-3 g'oliblarga belgilangan sovrinlar biriktiriladi.</li>
          <li>O'yinchilarning musobaqa tangalari keyingi musobaqa uchun <strong class="text-rose-400">0 ga</strong> tushiriladi (umrbod to'plangan <em>lifetime_coins</em> saqlanadi).</li>
        </ul>

        <div class="pt-2 border-t border-slate-800 space-y-3">
          <label class="flex items-center gap-2 cursor-pointer">
            <input
              type="checkbox"
              bind:checked={finAutoStartNext}
              class="rounded bg-slate-800 border-slate-700 text-amber-500 focus:ring-amber-500 w-4 h-4"
            />
            <span class="text-slate-200 font-bold">Darhol yangi keyingi musobaqani avtomatik ochish</span>
          </label>

          {#if finAutoStartNext}
            <div class="space-y-2.5 p-3 rounded-xl bg-slate-900/80 border border-slate-800">
              <label class="block">
                <span class="text-slate-400 text-[11px] block mb-1">Keyingi musobaqa davomiyligi (kun):</span>
                <input
                  type="number"
                  bind:value={finNextDays}
                  min="1"
                  max="90"
                  class="w-full bg-cyber-surface border border-slate-700 rounded-xl px-3 py-1.5 text-slate-100 font-mono text-xs focus:border-amber-400 outline-none"
                />
              </label>

              <div class="grid grid-cols-3 gap-2">
                <label class="block">
                  <span class="text-amber-400 text-[10px] block mb-1">1-o'rin:</span>
                  <input
                    type="text"
                    bind:value={finNextPrize1st}
                    class="w-full bg-cyber-surface border border-slate-700 rounded-xl px-2 py-1 text-slate-100 text-[11px]"
                  />
                </label>
                <label class="block">
                  <span class="text-slate-300 text-[10px] block mb-1">2-o'rin:</span>
                  <input
                    type="text"
                    bind:value={finNextPrize2nd}
                    class="w-full bg-cyber-surface border border-slate-700 rounded-xl px-2 py-1 text-slate-100 text-[11px]"
                  />
                </label>
                <label class="block">
                  <span class="text-amber-600 text-[10px] block mb-1">3-o'rin:</span>
                  <input
                    type="text"
                    bind:value={finNextPrize3rd}
                    class="w-full bg-cyber-surface border border-slate-700 rounded-xl px-2 py-1 text-slate-100 text-[11px]"
                  />
                </label>
              </div>
            </div>
          {/if}
        </div>
      </div>

      <div class="flex items-center justify-end gap-2 pt-3 border-t border-slate-800">
        <button
          type="button"
          on:click={() => showFinalizeModal = false}
          class="px-4 py-2 rounded-xl bg-slate-800 text-slate-300 text-xs font-mono"
        >
          Bekor qilish
        </button>
        <button
          type="button"
          on:click={handleFinalizeTournament}
          disabled={isActionLoading}
          class="px-5 py-2 rounded-xl bg-rose-600 hover:bg-rose-500 text-white font-bold text-xs font-mono disabled:opacity-50 shadow-[0_0_15px_rgba(244,63,94,0.3)]"
        >
          {isActionLoading ? 'Yakunlanmoqda...' : 'Tasdiqlash & Yakunlash'}
        </button>
      </div>
    </div>
  </div>
{/if}

<!-- =============================================================== -->
<!-- MODAL: ARCHIVE LEADERBOARD DETAILS                              -->
<!-- =============================================================== -->
{#if showDetailsModal && selectedArchive}
  <div class="fixed inset-0 z-50 bg-black/85 backdrop-blur-sm flex items-center justify-center p-4">
    <div class="bg-cyber-void border border-slate-700 rounded-2xl max-w-2xl w-full p-5 space-y-4 shadow-2xl relative max-h-[90vh] flex flex-col">
      <div class="flex items-center justify-between pb-3 border-b border-slate-800 flex-shrink-0">
        <div>
          <h3 class="text-sm font-headline font-black text-amber-300 flex items-center gap-2">
            🏆 #{selectedArchive.number} — {selectedArchive.name}
          </h3>
          <p class="text-[11px] font-mono text-slate-400 mt-0.5">
            {formatDate(selectedArchive.start_date)} — {formatDate(selectedArchive.end_date)}
          </p>
        </div>
        <button type="button" on:click={() => showDetailsModal = false} class="text-slate-400 hover:text-white">
          <AdminIcon name="close" size={16} />
        </button>
      </div>

      <div class="flex-1 overflow-y-auto space-y-3">
        {#if isLoadingLeaderboard}
          <div class="py-12 text-center text-xs font-mono text-slate-400">
            Jadval yuklanmoqda...
          </div>
        {:else if archiveLeaderboard.length === 0}
          <div class="py-12 text-center text-xs font-mono text-slate-400">
            Ushbu musobaqa uchun snapshot ma'lumotlari topilmadi.
          </div>
        {:else}
          <div class="border border-slate-800 rounded-xl overflow-hidden">
            <table class="w-full text-left text-xs font-mono">
              <thead class="bg-slate-900/90 text-slate-400 text-[10px] border-b border-slate-800">
                <tr>
                  <th class="py-2 px-3">O'rin</th>
                  <th class="py-2 px-3">O'yinchi</th>
                  <th class="py-2 px-3">PUBG ID</th>
                  <th class="py-2 px-3">Tangalar</th>
                  <th class="py-2 px-3">Sovrin</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-slate-800/60">
                {#each archiveLeaderboard as player}
                  <tr class="hover:bg-slate-800/40">
                    <td class="py-2 px-3 font-bold">
                      {#if player.final_rank === 1}
                        <span class="text-amber-400">🥇 1</span>
                      {:else if player.final_rank === 2}
                        <span class="text-slate-300">🥈 2</span>
                      {:else if player.final_rank === 3}
                        <span class="text-amber-600">🥉 3</span>
                      {:else}
                        <span class="text-slate-400">#{player.final_rank}</span>
                      {/if}
                    </td>
                    <td class="py-2 px-3">
                      <div class="text-slate-200 font-bold">{player.username ? `@${player.username}` : (player.first_name || `User #${player.user_id}`)}</div>
                      <div class="text-[10px] text-slate-500">TG: {player.telegram_id}</div>
                    </td>
                    <td class="py-2 px-3 text-slate-300">{player.pubg_id || '-'}</td>
                    <td class="py-2 px-3 text-yellow-400 font-bold">{player.coins_collected?.toLocaleString()} FXC</td>
                    <td class="py-2 px-3 font-bold text-amber-400">{player.prize_won || '-'}</td>
                  </tr>
                {/each}
              </tbody>
            </table>
          </div>
        {/if}
      </div>

      <div class="flex flex-wrap items-center justify-between gap-2 pt-3 border-t border-slate-800 flex-shrink-0">
        <div class="flex flex-wrap items-center gap-2">
          <button
            type="button"
            on:click={() => handleSendTelegram(selectedArchive.id, selectedArchive.number)}
            class="px-3 py-1.5 rounded-xl bg-sky-500/15 hover:bg-sky-500/25 border border-sky-500/40 text-sky-300 text-xs font-mono font-bold flex items-center gap-1.5 active:scale-95 shadow-[0_0_12px_rgba(56,189,248,0.2)]"
          >
            <span class="text-sm">📲</span>
            <span>Telegram Botga Yuborish</span>
          </button>

          <button
            type="button"
            on:click={() => handleDownloadExcel(selectedArchive.id, selectedArchive.number)}
            class="px-3 py-1.5 rounded-xl bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-300 text-xs font-mono flex items-center gap-1.5 active:scale-95"
          >
            <AdminIcon name="download" size={13} color="#94a3b8" />
            <span>Faylni Yuklab Olish</span>
          </button>
        </div>

        <button
          type="button"
          on:click={() => showDetailsModal = false}
          class="px-4 py-2 rounded-xl bg-slate-800 text-slate-300 text-xs font-mono"
        >
          Yopish
        </button>
      </div>
    </div>
  </div>
{/if}
