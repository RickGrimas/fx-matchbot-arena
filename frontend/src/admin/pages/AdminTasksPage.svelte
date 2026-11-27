<script>
  import { onMount } from 'svelte';
  import { adminFetch, hasPermission } from '../stores/adminAuthStore';
  import AdminIcon from '../components/AdminIcon.svelte';

  let tasks = [];
  let isLoading = false;
  let isSaving = false;
  let feedbackMsg = '';
  let errorMsg = '';

  // New task modal
  let showCreateModal = false;
  let newTask = {
    title: '',
    description: '',
    task_type: 'telegram',
    action_type: 'channel_join',
    verification_method: 'telegram_bot',
    target_url: '',
    target_identifier: '',
    sponsor_name: '',
    target_limit: 0,
    reward_coins: 500,
    reward_spin_tickets: 1,
    required_watch_seconds: 30,
    timer_seconds: 25,
    icon: 'task_alt',
    status: 'active',
    is_active: true
  };

  function handleTaskTypeChange(targetObj, newType) {
    if (!targetObj) return;
    targetObj.task_type = newType;
    if (newType === 'telegram') {
      targetObj.action_type = 'channel_join';
      targetObj.verification_method = 'telegram_bot';
      targetObj.icon = 'send';
    } else if (newType === 'youtube') {
      targetObj.action_type = 'video_watch';
      targetObj.verification_method = 'youtube_inapp';
      targetObj.icon = 'smart_display';
    } else if (newType === 'instagram') {
      targetObj.action_type = 'account_follow';
      targetObj.verification_method = 'ai_screenshot';
      targetObj.icon = 'photo_camera';
    } else if (newType === 'tiktok') {
      targetObj.action_type = 'account_follow';
      targetObj.verification_method = 'ai_screenshot';
      targetObj.icon = 'music_note';
    } else if (newType === 'partner') {
      targetObj.action_type = 'account_follow';
      targetObj.verification_method = 'timer';
      targetObj.icon = 'link';
    }
  }

  onMount(async () => {
    await loadTasks();
  });

  function showToast(msg, isErr = false) {
    if (isErr) {
      errorMsg = msg;
      setTimeout(() => { errorMsg = ''; }, 3500);
    } else {
      feedbackMsg = msg;
      setTimeout(() => { feedbackMsg = ''; }, 3000);
    }
  }

  async function loadTasks() {
    isLoading = true;
    try {
      const res = await adminFetch('/admin/tasks/');
      if (res.ok) {
        const data = await res.json();
        tasks = Array.isArray(data) ? data : (data.tasks || []);
      } else {
        showToast('Vazifalarni yuklashda xatolik', true);
      }
    } catch (e) {
      console.warn('Load tasks error:', e);
      showToast('Tarmoq xatosi', true);
    } finally {
      isLoading = false;
    }
  }

  let showEditModal = false;
  let editingTask = null;

  function openEditModal(task) {
    editingTask = { ...task };
    showEditModal = true;
  }

  async function handleUpdateTask() {
    if (!editingTask || !editingTask.title.trim() || !editingTask.target_url.trim()) {
      showToast('Sarlavha va havola kiritilishi shart!', true);
      return;
    }

    isSaving = true;
    try {
      const res = await adminFetch(`/admin/tasks/${editingTask.id}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(editingTask)
      });

      if (res.ok) {
        showToast('Vazifa muvaffaqiyatli yangilandi!');
        showEditModal = false;
        editingTask = null;
        await loadTasks();
      } else {
        const err = await res.json();
        showToast(err.detail || 'Yangilashda xatolik', true);
      }
    } catch (e) {
      showToast('Serverga ulanish xatosi', true);
    } finally {
      isSaving = false;
    }
  }

  async function handleCreateTask() {
    if (!newTask.title.trim() || !newTask.target_url.trim()) {
      showToast('Sarlavha va havola kiritilishi shart!', true);
      return;
    }

    isSaving = true;
    try {
      const res = await adminFetch('/admin/tasks/', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(newTask)
      });

      if (res.ok) {
        showToast('Yangi vazifa muvaffaqiyatli yaratildi!');
        showCreateModal = false;
        newTask = {
          title: '',
          description: '',
          task_type: 'telegram',
          action_type: 'channel_join',
          verification_method: 'telegram_bot',
          target_url: '',
          target_identifier: '',
          reward_coins: 500,
          reward_spin_tickets: 1,
          required_watch_seconds: 30,
          timer_seconds: 25,
          icon: 'task_alt',
          status: 'active',
          is_active: true
        };
        await loadTasks();
      } else {
        const err = await res.json();
        showToast(err.detail || 'Xatolik yuz berdi', true);
      }
    } catch (e) {
      showToast('Serverga ulanish xatosi', true);
    } finally {
      isSaving = false;
    }
  }

  async function handleToggleStatus(task) {
    const nextStatus = task.status === 'active' ? 'paused' : 'active';
    const nextActive = nextStatus === 'active';
    try {
      const res = await adminFetch(`/admin/tasks/${task.id}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          status: nextStatus,
          is_active: nextActive
        })
      });

      if (res.ok) {
        task.status = nextStatus;
        task.is_active = nextActive;
        tasks = [...tasks];
        showToast(`Vazifa holati: ${nextStatus.toUpperCase()}`);
      } else {
        showToast('Holatni o\'zgartirib bo\'lmadi', true);
      }
    } catch (e) {
      showToast('Xatolik', true);
    }
  }

  async function handleDeleteTask(taskId) {
    if (!confirm('Haqiqatan ham bu vazifani o\'chirmoqchimisiz?')) return;

    try {
      const res = await adminFetch(`/admin/tasks/${taskId}`, {
        method: 'DELETE'
      });

      if (res.ok) {
        tasks = tasks.filter(t => t.id !== taskId);
        showToast('Vazifa o\'chirildi');
      } else {
        showToast('O\'chirishda xatolik', true);
      }
    } catch (e) {
      showToast('Tarmoq xatosi', true);
    }
  }

  async function handleSeedTasks() {
    if (!confirm('Standart vazifalarni avtomatik kiritishni tasdiqlaysizmi?')) return;

    isLoading = true;
    try {
      const res = await adminFetch('/admin/tasks/seed', {
        method: 'POST'
      });

      if (res.ok) {
        const data = await res.json();
        showToast(data.message || 'Standart vazifalar kiritildi!');
        await loadTasks();
      } else {
        showToast('Standart vazifalarni kiritishda xatolik', true);
      }
    } catch (e) {
      showToast('Xatolik', true);
    } finally {
      isLoading = false;
    }
  }
</script>

<div class="space-y-4">
  <!-- Top Action & Info Bar -->
  <div class="p-4 rounded-2xl bg-cyber-surface/90 border border-cyber-cyan/30 shadow-[0_0_20px_rgba(0,240,255,0.08)] flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3">
    <div>
      <div class="flex items-center gap-2">
        <span class="w-2.5 h-2.5 rounded-full bg-emerald-400 animate-pulse shadow-[0_0_8px_#10b981]"></span>
        <h2 class="text-base sm:text-lg font-headline font-black text-white tracking-wide">
          TAKTIK MISSIYALAR VA VAZIFALAR BOSHQARUVI
        </h2>
      </div>
      <p class="text-xs text-slate-400 font-mono mt-0.5">
        Foydalanuvchilar uchun ijtimoiy tarmoq vazifalari, bonus tanga va spin mukofotlari
      </p>
    </div>

    <div class="flex items-center gap-2 w-full sm:w-auto">
      {#if tasks.length === 0}
        <button
          type="button"
          on:click={handleSeedTasks}
          class="px-3 py-2 rounded-xl bg-purple-500/20 hover:bg-purple-500/30 border border-purple-500/40 text-purple-300 text-xs font-mono font-bold flex items-center gap-1.5 transition-all active:scale-95"
        >
          <AdminIcon name="add" size={14} color="#c084fc" />
          <span>STANDART SEED</span>
        </button>
      {/if}

      <button
        type="button"
        on:click={() => { showCreateModal = true; }}
        class="flex-1 sm:flex-none px-3.5 py-2 rounded-xl bg-emerald-500/20 hover:bg-emerald-500/30 border border-emerald-500/40 text-emerald-300 text-xs font-headline font-black flex items-center justify-center gap-1.5 shadow-[0_0_12px_rgba(16,185,129,0.2)] transition-all active:scale-95"
      >
        <AdminIcon name="plus" size={15} color="#6ee7b7" />
        <span>YANGI VAZIFA</span>
      </button>

      <button
        type="button"
        on:click={loadTasks}
        class="p-2 rounded-xl bg-slate-800/80 hover:bg-slate-700/80 border border-slate-700 text-slate-300 transition-all active:scale-95"
        title="Yangilash"
        aria-label="Yangilash"
      >
        <AdminIcon name="refresh" size={16} />
      </button>
    </div>
  </div>

  <!-- Toast Notices -->
  {#if feedbackMsg}
    <div class="p-3 rounded-xl bg-emerald-500/20 border border-emerald-500/40 text-emerald-300 text-xs font-mono flex items-center gap-2">
      <AdminIcon name="check_circle" size={16} color="#6ee7b7" />
      <span>{feedbackMsg}</span>
    </div>
  {/if}

  {#if errorMsg}
    <div class="p-3 rounded-xl bg-rose-500/20 border border-rose-500/40 text-rose-300 text-xs font-mono flex items-center gap-2">
      <AdminIcon name="warning" size={16} color="#f43f5e" />
      <span>{errorMsg}</span>
    </div>
  {/if}

  <!-- Task Cards Grid -->
  {#if isLoading}
    <div class="p-8 text-center text-slate-400 font-mono text-xs flex flex-col items-center justify-center gap-2">
      <div class="w-6 h-6 border-2 border-cyber-cyan border-t-transparent rounded-full animate-spin"></div>
      <span>Vazifalar ro'yxati yuklanmoqda...</span>
    </div>
  {:else if tasks.length === 0}
    <div class="p-8 text-center rounded-2xl bg-cyber-surface/40 border border-slate-800 flex flex-col items-center justify-center gap-3">
      <AdminIcon name="target" size={32} color="#64748b" />
      <span class="text-sm font-headline font-bold text-slate-300">Hozircha vazifalar mavjud emas</span>
      <p class="text-xs text-slate-500 font-mono max-w-sm">
        "Standart Seed" tugmasi orqali PUBG rasmiy kanallari vazifalarini avtomatik kiritishingiz yoki yangi vazifa ochishingiz mumkin.
      </p>
      <button
        type="button"
        on:click={handleSeedTasks}
        class="px-4 py-2 rounded-xl bg-cyber-cyan/20 border border-cyber-cyan/40 text-cyber-cyan text-xs font-mono font-bold hover:bg-cyber-cyan/30 transition-all"
      >
        Standart Vazifalarni Kiritish
      </button>
    </div>
  {:else}
    <div class="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-3">
      {#each tasks as task (task.id)}
        <div class="p-3.5 rounded-2xl bg-cyber-surface/90 border {task.status === 'active' ? 'border-cyber-cyan/40 shadow-[0_0_15px_rgba(0,240,255,0.06)]' : 'border-slate-800 opacity-60'} flex flex-col justify-between gap-3 relative transition-all">
          <div>
            <!-- Top Badges -->
            <div class="flex items-center justify-between gap-2">
              <span class="px-2 py-0.5 rounded text-[9px] font-mono font-bold uppercase {task.task_type === 'telegram' ? 'bg-sky-500/20 text-sky-300 border border-sky-500/40' : task.task_type === 'youtube' ? 'bg-red-500/20 text-red-300 border border-red-500/40' : 'bg-purple-500/20 text-purple-300 border border-purple-500/40'}">
                {task.task_type}
              </span>

              <span class="px-2 py-0.5 rounded text-[9px] font-mono font-bold uppercase {task.status === 'active' ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/40' : 'bg-slate-700 text-slate-400 border border-slate-600'}">
                {task.status}
              </span>
            </div>

            <!-- Title & Description -->
            <h3 class="text-sm font-headline font-black text-white mt-2 line-clamp-1">
              {task.title}
            </h3>
            {#if task.description}
              <p class="text-xs text-slate-400 font-mono mt-1 line-clamp-2">
                {task.description}
              </p>
            {/if}

            <!-- Target URL -->
            <div class="mt-2 text-[10px] font-mono text-slate-400 truncate bg-black/40 px-2 py-1 rounded-lg border border-slate-800">
              🔗 {task.target_url}
            </div>
          </div>

          <!-- Rewards & Controls -->
          <div class="pt-2 border-t border-slate-800 flex items-center justify-between gap-2">
            <div class="flex items-center gap-2 text-xs font-mono">
              <span class="text-amber-400 font-bold flex items-center gap-0.5">
                <span>🪙</span>
                <span>+{task.reward_coins}</span>
              </span>
              {#if task.reward_spin_tickets > 0}
                <span class="text-purple-400 font-bold flex items-center gap-0.5">
                  <span>🎡</span>
                  <span>+{task.reward_spin_tickets}</span>
                </span>
              {/if}
            </div>

            <div class="flex items-center gap-1.5">
              <button
                type="button"
                on:click={() => handleToggleStatus(task)}
                class="px-2 py-1 rounded-lg text-[10px] font-mono font-bold {task.status === 'active' ? 'bg-amber-500/20 text-amber-300 border border-amber-500/40 hover:bg-amber-500/30' : 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/40 hover:bg-emerald-500/30'} transition-all active:scale-95"
              >
                {task.status === 'active' ? 'Pauza' : 'Faollashtirish'}
              </button>

              <button
                type="button"
                on:click={() => openEditModal(task)}
                class="p-1.5 rounded-lg bg-cyber-cyan/15 hover:bg-cyber-cyan/25 border border-cyber-cyan/35 text-cyber-cyan transition-all active:scale-95"
                title="Tahrirlash"
                aria-label="Tahrirlash"
              >
                <AdminIcon name="edit" size={13} color="#00f0ff" />
              </button>

              <button
                type="button"
                on:click={() => handleDeleteTask(task.id)}
                class="p-1.5 rounded-lg bg-rose-500/15 hover:bg-rose-500/25 border border-rose-500/35 text-rose-400 transition-all active:scale-95"
                title="O'chirish"
                aria-label="O'chirish"
              >
                <AdminIcon name="trash" size={13} color="#f43f5e" />
              </button>
            </div>
          </div>
        </div>
      {/each}
    </div>
  {/if}
</div>

<!-- Create Task Modal -->
{#if showCreateModal}
  <div class="fixed inset-0 z-50 flex items-center justify-center p-3 bg-black/80 backdrop-blur-sm animate-fade-in">
    <div class="max-w-md w-full bg-cyber-void border-2 border-cyber-cyan/50 rounded-3xl p-5 shadow-[0_0_40px_rgba(0,240,255,0.2)] space-y-4 max-h-[90vh] overflow-y-auto">
      <div class="flex items-center justify-between border-b border-cyber-cyan/20 pb-2">
        <h3 class="text-sm font-headline font-black text-white">YANGI TAKTIK VAZIFA</h3>
        <button
          type="button"
          on:click={() => { showCreateModal = false; }}
          class="text-slate-400 hover:text-white"
          aria-label="Yopish"
        >
          <AdminIcon name="close" size={18} />
        </button>
      </div>

      <div class="space-y-3 font-mono text-xs">
        <div>
          <label for="task-title-input" class="block text-slate-400 text-[10px] uppercase font-bold mb-1">Vazifa Nomi *</label>
          <input
            id="task-title-input"
            type="text"
            bind:value={newTask.title}
            placeholder="Masalan: Telegram kanalimizga a'zo bo'ling"
            class="w-full bg-cyber-surface border border-slate-700 rounded-xl px-3 py-2 text-white focus:outline-none focus:border-cyber-cyan"
          />
        </div>

        <div>
          <label for="task-desc-input" class="block text-slate-400 text-[10px] uppercase font-bold mb-1">Tavsif</label>
          <input
            id="task-desc-input"
            type="text"
            bind:value={newTask.description}
            placeholder="Kanalga obuna bo'ling va bonus oling"
            class="w-full bg-cyber-surface border border-slate-700 rounded-xl px-3 py-2 text-white focus:outline-none focus:border-cyber-cyan"
          />
        </div>

        <div class="grid grid-cols-2 gap-2">
          <div>
            <label for="task-type-select" class="block text-slate-400 text-[10px] uppercase font-bold mb-1">Platforma</label>
            <select
              id="task-type-select"
              bind:value={newTask.task_type}
              on:change={(e) => handleTaskTypeChange(newTask, e.target.value)}
              class="w-full bg-cyber-surface border border-slate-700 rounded-xl px-2.5 py-2 text-white focus:outline-none focus:border-cyber-cyan"
            >
              <option value="telegram">Telegram</option>
              <option value="youtube">YouTube</option>
              <option value="instagram">Instagram</option>
              <option value="tiktok">TikTok</option>
              <option value="partner">Hamkorlik / Link</option>
            </select>
          </div>

          <div>
            <label for="task-action-select" class="block text-slate-400 text-[10px] uppercase font-bold mb-1">Harakat Turi</label>
            <select
              id="task-action-select"
              bind:value={newTask.action_type}
              class="w-full bg-cyber-surface border border-slate-700 rounded-xl px-2.5 py-2 text-white focus:outline-none focus:border-cyber-cyan"
            >
              <option value="channel_join">Kanalga a'zo bo'lish</option>
              <option value="account_follow">Profilga obuna (Follow)</option>
              <option value="post_like">Postga Like bosish</option>
              <option value="video_watch">Video ko'rish (In-App)</option>
            </select>
          </div>
        </div>

        <div class="grid grid-cols-2 gap-2">
          <div>
            <label for="task-verify-select" class="block text-slate-400 text-[10px] uppercase font-bold mb-1">Tekshirish Usuli</label>
            <select
              id="task-verify-select"
              bind:value={newTask.verification_method}
              class="w-full bg-cyber-surface border border-slate-700 rounded-xl px-2.5 py-2 text-white focus:outline-none focus:border-cyber-cyan"
            >
              <option value="telegram_bot">Telegram Bot (API)</option>
              <option value="timer">Kutish Taymeri</option>
              <option value="ai_screenshot">Skrinshot (AI Vision)</option>
              <option value="youtube_inapp">YouTube Taymer</option>
            </select>
          </div>

          <div>
            <label for="task-ident-input" class="block text-slate-400 text-[10px] uppercase font-bold mb-1">Nishon (@username / ID)</label>
            <input
              id="task-ident-input"
              type="text"
              bind:value={newTask.target_identifier}
              placeholder="@kanal yoki profil"
              class="w-full bg-cyber-surface border border-slate-700 rounded-xl px-3 py-2 text-white focus:outline-none focus:border-cyber-cyan"
            />
          </div>
        </div>

        <div class="grid grid-cols-2 gap-2">
          <div>
            <label for="task-url-input" class="block text-slate-400 text-[10px] uppercase font-bold mb-1">Havola (Target URL) *</label>
            <input
              id="task-url-input"
              type="url"
              bind:value={newTask.target_url}
              placeholder="https://t.me/kanal yoki https://instagram.com/..."
              class="w-full bg-cyber-surface border border-slate-700 rounded-xl px-3 py-2 text-white focus:outline-none focus:border-cyber-cyan"
            />
          </div>

          <div>
            <label for="task-sponsor-input" class="block text-slate-400 text-[10px] uppercase font-bold mb-1">Homiy Nomi (ixtiyoriy)</label>
            <input
              id="task-sponsor-input"
              type="text"
              bind:value={newTask.sponsor_name}
              placeholder="Masalan: FX ARENA"
              class="w-full bg-cyber-surface border border-slate-700 rounded-xl px-3 py-2 text-white focus:outline-none focus:border-cyber-cyan"
            />
          </div>
        </div>

        <div class="grid grid-cols-3 gap-2">
          <div>
            <label for="task-coins-input" class="block text-slate-400 text-[10px] uppercase font-bold mb-1">Mukofot FXC</label>
            <input
              id="task-coins-input"
              type="number"
              bind:value={newTask.reward_coins}
              min="0"
              class="w-full bg-cyber-surface border border-slate-700 rounded-xl px-3 py-2 text-white focus:outline-none focus:border-cyber-cyan"
            />
          </div>

          <div>
            <label for="task-spins-input" class="block text-slate-400 text-[10px] uppercase font-bold mb-1">Bonus Spin</label>
            <input
              id="task-spins-input"
              type="number"
              bind:value={newTask.reward_spin_tickets}
              min="0"
              class="w-full bg-cyber-surface border border-slate-700 rounded-xl px-3 py-2 text-white focus:outline-none focus:border-cyber-cyan"
            />
          </div>

          <div>
            <label for="task-timer-input" class="block text-slate-400 text-[10px] uppercase font-bold mb-1">Taymer (soniya)</label>
            <input
              id="task-timer-input"
              type="number"
              bind:value={newTask.timer_seconds}
              min="5"
              class="w-full bg-cyber-surface border border-slate-700 rounded-xl px-3 py-2 text-white focus:outline-none focus:border-cyber-cyan"
            />
          </div>
        </div>
      </div>

      <div class="flex items-center justify-end gap-2 pt-2 border-t border-slate-800">
        <button
          type="button"
          on:click={() => { showCreateModal = false; }}
          class="px-4 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs font-mono"
        >
          Bekor Qilish
        </button>
        <button
          type="button"
          on:click={handleCreateTask}
          disabled={isSaving}
          class="px-4 py-2 rounded-xl bg-emerald-500 hover:bg-emerald-600 text-black text-xs font-headline font-black shadow-[0_0_12px_rgba(16,185,129,0.3)] transition-all"
        >
          {isSaving ? 'Saqlanmoqda...' : 'YARATISH'}
        </button>
      </div>
    </div>
  </div>
{/if}

<!-- Edit Task Modal -->
{#if showEditModal && editingTask}
  <div class="fixed inset-0 z-50 flex items-center justify-center p-3 bg-black/80 backdrop-blur-sm animate-fade-in">
    <div class="max-w-md w-full bg-cyber-void border-2 border-cyber-cyan/50 rounded-3xl p-5 shadow-[0_0_40px_rgba(0,240,255,0.2)] space-y-4 max-h-[90vh] overflow-y-auto">
      <div class="flex items-center justify-between border-b border-cyber-cyan/20 pb-2">
        <h3 class="text-sm font-headline font-black text-white">VAZIYATNI TAHRIRLASH (#{editingTask.id})</h3>
        <button
          type="button"
          on:click={() => { showEditModal = false; editingTask = null; }}
          class="text-slate-400 hover:text-white"
          aria-label="Yopish"
        >
          <AdminIcon name="close" size={18} />
        </button>
      </div>

      <div class="space-y-3 font-mono text-xs">
        <div>
          <label for="edit-task-title" class="block text-slate-400 text-[10px] uppercase font-bold mb-1">Vazifa Sarlavhasi</label>
          <input
            id="edit-task-title"
            type="text"
            bind:value={editingTask.title}
            class="w-full bg-cyber-surface border border-slate-700 rounded-xl px-3 py-2 text-white focus:outline-none focus:border-cyber-cyan"
          />
        </div>

        <div>
          <label for="edit-task-desc" class="block text-slate-400 text-[10px] uppercase font-bold mb-1">Tavsif (ixtiyoriy)</label>
          <textarea
            id="edit-task-desc"
            bind:value={editingTask.description}
            rows="2"
            class="w-full bg-cyber-surface border border-slate-700 rounded-xl px-3 py-2 text-white focus:outline-none focus:border-cyber-cyan"
          ></textarea>
        </div>

        <div class="grid grid-cols-3 gap-2">
          <div>
            <label for="edit-task-type" class="block text-slate-400 text-[10px] uppercase font-bold mb-1">Platforma</label>
            <select
              id="edit-task-type"
              bind:value={editingTask.task_type}
              on:change={(e) => handleTaskTypeChange(editingTask, e.target.value)}
              class="w-full bg-cyber-surface border border-slate-700 rounded-xl px-2.5 py-2 text-white focus:outline-none focus:border-cyber-cyan"
            >
              <option value="telegram">Telegram</option>
              <option value="youtube">YouTube</option>
              <option value="instagram">Instagram</option>
              <option value="tiktok">TikTok</option>
              <option value="partner">Hamkorlik / Link</option>
            </select>
          </div>

          <div>
            <label for="edit-task-action" class="block text-slate-400 text-[10px] uppercase font-bold mb-1">Harakat Turi</label>
            <select
              id="edit-task-action"
              bind:value={editingTask.action_type}
              class="w-full bg-cyber-surface border border-slate-700 rounded-xl px-2.5 py-2 text-white focus:outline-none focus:border-cyber-cyan"
            >
              <option value="channel_join">Kanalga a'zo bo'lish</option>
              <option value="account_follow">Obuna bo'lish (Follow)</option>
              <option value="post_like">Postga Like bosish</option>
              <option value="video_watch">Video ko'rish (In-App)</option>
            </select>
          </div>

          <div>
            <label for="edit-task-status" class="block text-slate-400 text-[10px] uppercase font-bold mb-1">Holati</label>
            <select
              id="edit-task-status"
              bind:value={editingTask.status}
              class="w-full bg-cyber-surface border border-slate-700 rounded-xl px-3 py-2 text-white focus:outline-none focus:border-cyber-cyan"
            >
              <option value="active">Faol (Active)</option>
              <option value="paused">Pauzada (Paused)</option>
            </select>
          </div>
        </div>

        <div class="grid grid-cols-2 gap-2">
          <div>
            <label for="edit-task-verify" class="block text-slate-400 text-[10px] uppercase font-bold mb-1">Tekshirish Usuli</label>
            <select
              id="edit-task-verify"
              bind:value={editingTask.verification_method}
              class="w-full bg-cyber-surface border border-slate-700 rounded-xl px-2.5 py-2 text-white focus:outline-none focus:border-cyber-cyan"
            >
              <option value="telegram_bot">Telegram Bot (API)</option>
              <option value="timer">Kutish Taymeri</option>
              <option value="ai_screenshot">Skrinshot (AI Vision)</option>
              <option value="youtube_inapp">YouTube Taymer</option>
            </select>
          </div>

          <div>
            <label for="edit-task-ident" class="block text-slate-400 text-[10px] uppercase font-bold mb-1">Nishon (@username / ID)</label>
            <input
              id="edit-task-ident"
              type="text"
              bind:value={editingTask.target_identifier}
              placeholder="@kanal yoki profil"
              class="w-full bg-cyber-surface border border-slate-700 rounded-xl px-3 py-2 text-white focus:outline-none focus:border-cyber-cyan"
            />
          </div>
        </div>

        <div class="grid grid-cols-2 gap-2">
          <div>
            <label for="edit-task-url" class="block text-slate-400 text-[10px] uppercase font-bold mb-1">Havola (Target URL)</label>
            <input
              id="edit-task-url"
              type="text"
              bind:value={editingTask.target_url}
              class="w-full bg-cyber-surface border border-slate-700 rounded-xl px-3 py-2 text-white focus:outline-none focus:border-cyber-cyan"
            />
          </div>

          <div>
            <label for="edit-task-sponsor" class="block text-slate-400 text-[10px] uppercase font-bold mb-1">Homiy Nomi (ixtiyoriy)</label>
            <input
              id="edit-task-sponsor"
              type="text"
              bind:value={editingTask.sponsor_name}
              placeholder="Masalan: FX ARENA"
              class="w-full bg-cyber-surface border border-slate-700 rounded-xl px-3 py-2 text-white focus:outline-none focus:border-cyber-cyan"
            />
          </div>
        </div>

        <div class="grid grid-cols-3 gap-2">
          <div>
            <label for="edit-task-coins" class="block text-slate-400 text-[10px] uppercase font-bold mb-1">Mukofot FXC</label>
            <input
              id="edit-task-coins"
              type="number"
              bind:value={editingTask.reward_coins}
              min="0"
              class="w-full bg-cyber-surface border border-slate-700 rounded-xl px-3 py-2 text-white focus:outline-none focus:border-cyber-cyan"
            />
          </div>

          <div>
            <label for="edit-task-spins" class="block text-slate-400 text-[10px] uppercase font-bold mb-1">Bonus Spin</label>
            <input
              id="edit-task-spins"
              type="number"
              bind:value={editingTask.reward_spin_tickets}
              min="0"
              class="w-full bg-cyber-surface border border-slate-700 rounded-xl px-3 py-2 text-white focus:outline-none focus:border-cyber-cyan"
            />
          </div>

          <div>
            <label for="edit-task-timer" class="block text-slate-400 text-[10px] uppercase font-bold mb-1">Taymer (soniya)</label>
            <input
              id="edit-task-timer"
              type="number"
              bind:value={editingTask.timer_seconds}
              min="5"
              class="w-full bg-cyber-surface border border-slate-700 rounded-xl px-3 py-2 text-white focus:outline-none focus:border-cyber-cyan"
            />
          </div>
        </div>
      </div>

      <div class="flex items-center justify-end gap-2 pt-2 border-t border-slate-800">
        <button
          type="button"
          on:click={() => { showEditModal = false; editingTask = null; }}
          class="px-4 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs font-mono"
        >
          Bekor Qilish
        </button>
        <button
          type="button"
          on:click={handleUpdateTask}
          disabled={isSaving}
          class="px-4 py-2 rounded-xl bg-cyber-cyan hover:bg-cyber-cyan/80 text-black text-xs font-headline font-black shadow-[0_0_12px_rgba(0,240,255,0.4)] transition-all"
        >
          {isSaving ? 'Saqlanmoqda...' : 'SAQLASH'}
        </button>
      </div>
    </div>
  </div>
{/if}
