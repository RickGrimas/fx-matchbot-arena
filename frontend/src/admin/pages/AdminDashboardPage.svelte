<script>
  import { onMount, onDestroy } from 'svelte';
  import { adminFetch, hasPermission, adminProfile, isSubAdmin, isSuperAdmin, activeAdminTab } from '../stores/adminAuthStore';
  import AdminIcon from '../components/AdminIcon.svelte';

  let stats = {
    total_users: 0,
    verified_users: 0,
    active_today: 0,
    active_15m: 0,
    today_registered: 0,
    banned_users: 0,
    vip_count: 0,
    total_coins: 0,
    total_spins: 0,
    total_cards_unlocked: 0,
    gold_cards_found: 0,
    pending_tasks: 0,
    subadmins_count: 0,
    server_stats: {},
    device_stats: {},
    play_style_stats: {},
    recent_users: [],
    db_latency_ms: 0,
    uptime_formatted: "Online",
    sweeper_status: "FAOL (15-daqiqalik auto-guard)",
    maintenance_mode: false,
    system_status: "OPTIMAL",
    timestamp: ""
  };

  let isLoadingStats = false;
  let telemetryInterval;

  // Active module tab: 'stats', 'slideshow', 'rules', 'subadmins', 'audit'
  let activeSubTab = 'stats';
  let showModuleSelectorModal = false;

  // Collapsible drawers (collapsed by default to save mobile screen space)
  let isServerStatsOpen = false;
  let isRecentUsersOpen = false;

  // Guard: Sub-admin should never access subadmins or restricted tabs
  $: if ($isSubAdmin) {
    if (activeSubTab === 'subadmins' || activeSubTab === 'audit') {
      activeSubTab = 'stats';
    } else if (activeSubTab === 'slideshow' && !hasPermission('can_manage_slideshow')) {
      activeSubTab = 'stats';
    } else if (activeSubTab === 'rules' && !hasPermission('can_manage_rules')) {
      activeSubTab = 'stats';
    } else if (activeSubTab === 'onboarding' && !hasPermission('can_manage_onboarding')) {
      activeSubTab = 'stats';
    }
  }

  // ==================== 1B. SYSTEM ANALYTICS STATE ====================
  let analyticsTimeframe = 'all'; // 'all', 'year', 'month', 'week', 'day'
  let isLoadingAnalytics = false;
  let analyticsMetricTab = 'users'; // 'users' (O'yinchilar), 'coins' (FX Tanga), 'tasks' (Missiyalar)
  let hoveredBucket = null;

  let analyticsData = {
    timeframe: { id: 'all', label: "Umumiy Barcha Davr", start_date: null, end_date: null },
    player_dynamics: {
      total_registered: 0,
      new_players: 0,
      new_players_prev: 0,
      growth_pct: 0,
      active_players: 0,
      dau: 0,
      wau: 0,
      mau: 0,
      inactive_players: 0,
      churn_rate_pct: 0,
      retention_rate_pct: 0,
      verified_players: 0,
      verified_pct: 0,
      banned_players: 0,
      vip_players: 0,
      avg_coins: 0
    },
    barchart_data: [],
    tasks_analytics: {
      total_tasks: 0,
      active_tasks: 0,
      completed_tasks: 0,
      pending_tasks: 0,
      completion_rate_pct: 0
    },
    matches_analytics: {
      total_matches: 0,
      completed_matches: 0,
      disputed_matches: 0,
      dispute_rate_pct: 0,
      cancelled_matches: 0,
      active_matches: 0,
      completion_rate_pct: 0,
      server_distribution: {},
      device_distribution: {},
      play_style_distribution: {}
    },
    economy_analytics: {
      total_circulating_coins: 0,
      avg_coins_per_player: 0,
      max_coins_player: 0,
      total_spins_pool: 0,
      daily_taps_volume: 0,
      total_energy_pool: 0
    },
    cards_analytics: {
      total_unlocked_cards: 0,
      users_with_cards: 0,
      gold_cards_found: 0,
      mythic_cards_found: 0,
      epic_cards_found: 0,
      avg_cards_per_player: 0
    },
    system_health: {
      status: "OPTIMAL",
      db_latency_ms: 0,
      uptime_seconds: 0,
      uptime_formatted: "0 sek",
      sweeper_status: "FAOL (15-daqiqalik auto-guard)",
      api_health: "ONLINE (100%)"
    }
  };

  const timeframeOptions = [
    { id: 'all', label: "Umumiy", badge: "Barchasi" },
    { id: 'year', label: "Yillik", badge: "12 Oy" },
    { id: 'month', label: "Oylik", badge: "30 Kun" },
    { id: 'week', label: "Haftalik", badge: "7 Kun" },
    { id: 'day', label: "Kunlik", badge: "24 Soat" }
  ];

  async function loadAnalytics(tf = analyticsTimeframe) {
    analyticsTimeframe = tf;
    isLoadingAnalytics = true;
    try {
      const res = await adminFetch(`/admin/dashboard/analytics?timeframe=${tf}`);
      if (res.ok) {
        analyticsData = await res.json();
      }
    } catch (e) {
      console.warn("Analytics load error:", e);
    } finally {
      isLoadingAnalytics = false;
    }
  }

  $: maxBarValue = (() => {
    const list = analyticsData.barchart_data || [];
    if (!list.length) return 1;
    const key = analyticsMetricTab === 'coins' ? 'coins_volume' : (analyticsMetricTab === 'tasks' ? 'tasks' : 'new_users');
    const maxVal = Math.max(...list.map(b => (analyticsMetricTab === 'tasks' ? (b.tasks !== undefined ? b.tasks : b.active_users) : (b[key] || 0)) || 0));
    return maxVal > 0 ? maxVal : 1;
  })();

  // Modules definition for the Bo'lim Rejimi Tanlagichi (Module Selector)
  $: modules = [
    {
      id: 'stats',
      title: "Jonli Telemetriya & Iqtisodiyot",
      shortTitle: "Telemetriya",
      desc: "Real-time ping, o'yinchilar oqimi, missiyalar va tanga telemetriyasi",
      icon: 'insights',
      emoji: '⚡',
      badge: 'LIVE OPS',
      badgeColor: 'emerald'
    },
    {
      id: 'analytics',
      title: "Tizim Umumiy Statistikasi",
      shortTitle: "Statistika",
      desc: "Oylik, yillik vaqt shkalasi, o'yinchilar oqimi, iqtisodiyot va barchartlar",
      icon: 'insights',
      emoji: '📊',
      badge: 'PRO ANALYTICS',
      badgeColor: 'cyan'
    },
    ...((!$isSubAdmin || hasPermission('can_manage_slideshow')) ? [{
      id: 'slideshow',
      title: `Slideshow Bannerlar (${slides.length})`,
      shortTitle: "Slideshow",
      desc: "Mini App bosh sahifa karusel slayd va videolari",
      icon: 'widgets',
      emoji: '🖼️',
      badge: `${slides.length} ta slayd`,
      badgeColor: 'rose'
    }] : []),
    ...((!$isSubAdmin || hasPermission('can_manage_rules')) ? [{
      id: 'rules',
      title: "Tizim Qonun-Qoidalari",
      shortTitle: "Qoidalar",
      desc: "O'zbek, Rus va Ingliz tillaridagi qoidalar",
      icon: 'gavel',
      emoji: '📜',
      badge: "3 tilda",
      badgeColor: 'amber'
    }] : []),
    ...((!$isSubAdmin || hasPermission('can_manage_onboarding')) ? [{
      id: 'onboarding',
      title: `Onboarding Savollari (${onboardingQuestions.length || 5})`,
      shortTitle: "Onboarding",
      desc: "Yangi o'yinchilar anketa savollari va variantlari",
      icon: 'sliders',
      emoji: '❓',
      badge: `${onboardingQuestions.length || 5} ta savol`,
      badgeColor: 'rose'
    }] : []),
    ...((!$isSubAdmin && hasPermission('can_manage_subadmins')) ? [
      {
        id: 'subadmins',
        title: "Sub-Adminlar Boshqaruvi",
        shortTitle: "Sub-Adminlar",
        desc: "RBAC rollar va kirish huquqlari (Faqat Super Admin)",
        icon: 'badge',
        emoji: '👥',
        badge: `${stats.subadmins_count || subadmins.length} ta`,
        badgeColor: 'purple'
      },
      {
        id: 'audit',
        title: "Xavfsizlik & Anti-Fraud Audit",
        shortTitle: "Audit Loglar",
        desc: "Admin harakatlari, firibgarlik monitoringi va audit loglari",
        icon: 'shield_check',
        emoji: '🛡️',
        badge: "AUDIT",
        badgeColor: 'rose'
      }
    ] : [])
  ];

  $: currentModule = modules.find(m => m.id === activeSubTab) || modules[0];

  function cycleModule(direction) {
    const currentIndex = modules.findIndex(m => m.id === activeSubTab);
    if (currentIndex === -1) return;
    let newIndex = currentIndex + direction;
    if (newIndex < 0) newIndex = modules.length - 1;
    if (newIndex >= modules.length) newIndex = 0;
    activeSubTab = modules[newIndex].id;
  }

  $: filterOptions = [
    { id: 'all', label: 'Barchasi', count: (stats.recent_matches || []).length, dotColor: 'bg-slate-400' },
    { id: 'queued', label: 'Navbatda', count: stats.in_queue || 0, dotColor: 'bg-cyan-400' },
    { id: 'lobby', label: 'Lobby', count: stats.in_lobby || 0, dotColor: 'bg-purple-400' },
    { id: 'in_progress', label: 'Jang', count: stats.in_progress || 0, dotColor: 'bg-amber-400' },
    { id: 'disputed', label: 'Dispute', count: stats.disputed_matches || 0, dotColor: 'bg-rose-500' },
    { id: 'completed', label: 'Yakunlangan', count: stats.completed_matches || 0, dotColor: 'bg-emerald-400' }
  ];

  function getFilterLabel(id) {
    const match = filterOptions.find(f => f.id === id);
    return match ? match.label : 'Barchasi';
  }

  function getFilterCount(id) {
    const match = filterOptions.find(f => f.id === id);
    return match ? match.count : 0;
  }

  function formatTimeElapsed(dateStr) {
    if (!dateStr) return '-';
    try {
      const past = new Date(dateStr).getTime();
      const diffSec = Math.floor((Date.now() - past) / 1000);
      if (diffSec < 0 || isNaN(diffSec)) return '-';
      if (diffSec < 60) return `${diffSec}s avval`;
      const diffMin = Math.floor(diffSec / 60);
      if (diffMin < 60) return `${diffMin} daq avval`;
      const diffHr = Math.floor(diffMin / 60);
      if (diffHr < 24) return `${diffHr} soat avval`;
      return new Date(dateStr).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    } catch (e) {
      return '-';
    }
  }

  // Slideshow state & Modal management
  let slides = [];
  let isSavingSlides = false;
  let isSlideModalOpen = false;
  let editingSlideIndex = -1; // -1 = new slide, >= 0 = editing existing
  let highlightedSlideId = null;
  let isUploadingMedia = false;
  let mediaUploadProgress = '';
  let fileInputElement;

  let slideForm = {
    id: '',
    title: '',
    badge: 'TAP-TO-EARN // 60 FPS',
    reward_text: 'KUNLIK 4,000 TAP',
    description: '',
    media_type: 'image', // 'image' or 'video'
    image_url: '/images/radar_bg.jpg',
    video_url: '',
    video_duration: 8,
    button_text: "TANGA BOSISH",
    button_action: 'tap',
    is_active: true
  };

  // Rules state
  let rules = { rules_uz: '', rules_ru: '', rules_en: '' };
  let isSavingRules = false;

  // Onboarding state
  let onboardingQuestions = [];
  let isSavingQuestions = false;
  let isOnboardingLocked = true; // Locked by default (Read-only view)
  let backupOnboardingQuestions = [];

  // Subadmins state
  let subadmins = [];
  let showAddSubAdminModal = false;
  let newSubAdminId = '';
  let newSubAdminName = '';
  let newSubAdminPerms = ['can_manage_tasks', 'can_manage_cards', 'can_view_leaderboard'];
  let createdPasswordAlert = null;
  let copiedPassword = false;
  let isCreatingSubAdmin = false;

  let showEditSubAdminModal = false;
  let editingSubAdmin = null;
  let editingSubAdminPerms = [];
  let editingSubAdminIsActive = true;
  let editingSubAdminName = '';
  let isUpdatingSubAdmin = false;

  const ALL_PERMISSIONS = [
    { key: 'can_manage_seasons', label: '🏆 Musobaqalar Boshqaruvi' },
    { key: 'can_manage_tasks', label: 'Taktik Missiyalar & Vazifalar' },
    { key: 'can_manage_cards', label: '25 PUBG Kartalari & Narxlar' },
    { key: 'can_manage_slideshow', label: 'Slideshow Bannerlar Boshqaruvi' },
    { key: 'can_manage_rules', label: 'Tizim Qonun-Qoidalari' },
    { key: 'can_manage_coins', label: 'Tanga & Iqtisodiyot Boshqaruvi' },
    { key: 'can_manage_spin_decoy', label: 'Omad Barabani Sovg\'alari' },
    { key: 'can_view_leaderboard', label: 'Tanga Reytingi Telemetriyasi' },
    { key: 'can_manage_bot', label: 'Telegram Bot Sozlamalari' },
    { key: 'can_manage_referrals', label: 'Referal Tizimi & Bonuslar Boshqaruvi' },
    { key: 'can_broadcast', label: 'Xabarnoma Yuborish (Broadcast)' },
    { key: 'can_manage_ai', label: 'AI Agentlar Boshqaruvi' }
  ];

  // Security Audit & Anti-Fraud Logs State
  let auditLogs = [];
  let totalAuditLogs = 0;
  let auditPage = 1;
  let auditActionFilter = 'all';
  let auditSearch = '';
  let isLoadingAudit = false;
  let fraudLogs = [];
  let totalFraudLogs = 0;
  let fraudPage = 1;
  let fraudStatusFilter = 'all';
  let fraudAgentFilter = 'all';
  let isLoadingFraud = false;
  let auditSubView = 'admin'; // 'admin' or 'fraud'

  async function loadAuditLogs() {
    isLoadingAudit = true;
    try {
      let url = `/admin/dashboard/audit-logs?page=${auditPage}&limit=20`;
      if (auditActionFilter !== 'all') url += `&action=${auditActionFilter}`;
      if (auditSearch.trim()) url += `&search=${encodeURIComponent(auditSearch.trim())}`;
      const res = await adminFetch(url);
      if (res.ok) {
        const data = await res.json();
        auditLogs = data.items || [];
        totalAuditLogs = data.total || 0;
      }
    } catch (e) {
      console.warn("Audit logs error:", e);
    } finally {
      isLoadingAudit = false;
    }
  }

  async function loadFraudLogs() {
    isLoadingFraud = true;
    try {
      let url = `/admin/dashboard/fraud-logs?page=${fraudPage}&limit=20`;
      if (fraudAgentFilter !== 'all') url += `&agent_type=${fraudAgentFilter}`;
      if (fraudStatusFilter !== 'all') url += `&status_filter=${fraudStatusFilter}`;
      const res = await adminFetch(url);
      if (res.ok) {
        const data = await res.json();
        fraudLogs = data.items || [];
        totalFraudLogs = data.total || 0;
      }
    } catch (e) {
      console.warn("Fraud logs error:", e);
    } finally {
      isLoadingFraud = false;
    }
  }

  // Operational shift formatted date
  let todayDateFormatted = '';
  function updateDateFormatted() {
    try {
      todayDateFormatted = new Intl.DateTimeFormat('uz-UZ', {
        day: 'numeric',
        month: 'short',
        hour: '2-digit',
        minute: '2-digit'
      }).format(new Date());
    } catch (e) {
      todayDateFormatted = new Date().toLocaleDateString();
    }
  }

  onMount(async () => {
    updateDateFormatted();
    await loadStats();
    await loadAnalytics('all');
    if (!$isSubAdmin || hasPermission('can_manage_slideshow')) {
      await loadSlideshow();
    }
    if (!$isSubAdmin || hasPermission('can_manage_rules')) {
      await loadRules();
    }
    if (!$isSubAdmin || hasPermission('can_manage_onboarding')) {
      await loadOnboarding();
    }
    if (!$isSubAdmin && hasPermission('can_manage_subadmins')) {
      await loadSubadmins();
      await loadAuditLogs();
      await loadFraudLogs();
    }


    // Real-time live telemetry auto-refresh every 8 seconds
    telemetryInterval = setInterval(() => {
      updateDateFormatted();
      if (activeSubTab === 'stats') {
        loadStats();
      } else if (activeSubTab === 'analytics') {
        loadAnalytics(analyticsTimeframe);
      }
    }, 8000);
  });

  onDestroy(() => {
    if (telemetryInterval) {
      clearInterval(telemetryInterval);
    }
  });

  async function loadStats() {
    isLoadingStats = true;
    try {
      const res = await adminFetch('/admin/dashboard/stats');
      if (res.ok) {
        stats = await res.json();
      }
    } catch (e) {
      console.warn("Stats load error:", e);
    } finally {
      isLoadingStats = false;
    }
  }

  async function loadSlideshow() {
    try {
      const res = await adminFetch('/admin/dashboard/slideshow');
      if (res.ok) {
        const data = await res.json();
        slides = data.slides || [];
      }
    } catch (e) {}
  }

  async function saveSlideshow() {
    isSavingSlides = true;
    try {
      const res = await adminFetch('/admin/dashboard/slideshow', {
        method: 'PUT',
        body: JSON.stringify({ slides })
      });
      if (res.ok) {
        if (typeof window !== 'undefined' && 'BroadcastChannel' in window) {
          try {
            const bc = new BroadcastChannel('fxtdm_slideshow');
            bc.postMessage({ type: 'SLIDES_UPDATED' });
            bc.close();
          } catch (err) {}
        }
        alert("✅ Slideshow muvaffaqiyatli saqlandi!");
      }
    } catch (e) {
      alert("Xatolik: " + e.message);
    } finally {
      isSavingSlides = false;
    }
  }

  function openAddSlideModal() {
    editingSlideIndex = -1;
    slideForm = {
      id: `slide_${Date.now()}`,
      title: '',
      badge: 'MAXSUS TADBIR',
      reward_text: '5,000 TANGA',
      description: '',
      media_type: 'image',
      image_url: 'https://images.unsplash.com/photo-1542751371-adc38448a05e?q=80&w=1000',
      video_url: '',
      video_duration: 10,
      button_text: "ISHTIROK ETISH ➔",
      button_action: 'tasks',
      is_active: true
    };
    mediaUploadProgress = '';
    isSlideModalOpen = true;
  }

  function openEditSlideModal(idx) {
    editingSlideIndex = idx;
    const s = slides[idx];
    highlightedSlideId = s.id;
    slideForm = {
      id: s.id,
      title: s.title || '',
      badge: s.badge || '',
      reward_text: s.reward_text || '',
      description: s.description || '',
      media_type: s.media_type || (s.image_url?.match(/\.(mp4|webm|mov|m4v)$/i) ? 'video' : 'image'),
      image_url: s.image_url || '',
      video_url: s.video_url || s.image_url || '',
      video_duration: s.video_duration || 10,
      button_text: s.button_text || "OCHISH",
      button_action: s.button_action || 'tap',
      is_active: s.is_active !== undefined ? s.is_active : true
    };
    mediaUploadProgress = '';
    isSlideModalOpen = true;
  }

  function closeSlideModal() {
    isSlideModalOpen = false;
  }

  async function handleSaveSlideModal() {
    if (!slideForm.title || !slideForm.title.trim()) {
      alert("Iltimos, slayd sarlavhasini kiriting!");
      return;
    }

    const payload = {
      ...slideForm,
      image_url: slideForm.media_type === 'video' ? (slideForm.video_url || slideForm.image_url) : slideForm.image_url,
      video_url: slideForm.media_type === 'video' ? (slideForm.video_url || slideForm.image_url) : null
    };

    if (editingSlideIndex === -1) {
      slides = [...slides, payload];
      highlightedSlideId = payload.id;
    } else {
      slides[editingSlideIndex] = payload;
      slides = [...slides];
      highlightedSlideId = payload.id;
    }

    isSlideModalOpen = false;
    await saveSlideshow();
  }

  async function handleFileUpload(e) {
    const file = e.target.files?.[0];
    if (!file) return;

    if (file.type.startsWith('video/')) {
      slideForm.media_type = 'video';
    } else {
      slideForm.media_type = 'image';
    }

    // Instant local preview
    const previewUrl = URL.createObjectURL(file);
    if (slideForm.media_type === 'video') {
      slideForm.video_url = previewUrl;
      slideForm.image_url = previewUrl;
    } else {
      slideForm.image_url = previewUrl;
    }

    isUploadingMedia = true;
    mediaUploadProgress = "Yuklanmoqda...";
    try {
      const formData = new FormData();
      formData.append('file', file);

      const res = await adminFetch('/admin/dashboard/slideshow/upload-media', {
        method: 'POST',
        body: formData
      });

      if (res.ok) {
        const data = await res.json();
        if (data.url) {
          if (slideForm.media_type === 'video') {
            slideForm.video_url = data.url;
            slideForm.image_url = data.url;
          } else {
            slideForm.image_url = data.url;
          }
          mediaUploadProgress = "✅ Fayl muvaffaqiyatli serverga yuklandi!";
        }
      } else {
        mediaUploadProgress = "Lokal ko'rinish faol.";
      }
    } catch (err) {
      console.warn("Upload error:", err);
      mediaUploadProgress = "Lokal ko'rinish faol.";
    } finally {
      isUploadingMedia = false;
    }
  }

  function removeSlide(idx) {
    const s = slides[idx];
    if (confirm(`"${s?.title || 'Ushbu slayd'}"ni o'chirishni tasdiqlaysizmi?`)) {
      slides = slides.filter((_, i) => i !== idx);
      if (highlightedSlideId === s?.id) {
        highlightedSlideId = null;
      }
      saveSlideshow();
    }
  }

  async function loadRules() {
    try {
      const res = await adminFetch('/admin/dashboard/rules');
      if (res.ok) {
        const data = await res.json();
        rules = data.rules || rules;
      }
    } catch (e) {}
  }

  async function saveRules() {
    isSavingRules = true;
    try {
      const res = await adminFetch('/admin/dashboard/rules', {
        method: 'PUT',
        body: JSON.stringify(rules)
      });
      if (res.ok) alert("✅ Qoidalar muvaffaqiyatli yangilandi!");
    } catch (e) {
      alert("Xatolik: " + e.message);
    } finally {
      isSavingRules = false;
    }
  }

  // ==================== ONBOARDING QUESTIONS FUNCTIONS ====================
  async function loadOnboarding() {
    try {
      const res = await adminFetch('/admin/dashboard/onboarding-questions');
      if (res.ok) {
        const data = await res.json();
        onboardingQuestions = (data.questions || []).map(q => ({
          ...q,
          title: q.title || q.title_uz || '',
          title_uz: q.title || q.title_uz || '',
          description: q.description || '',
          options: q.options || []
        }));
        backupOnboardingQuestions = JSON.parse(JSON.stringify(onboardingQuestions));
      }
    } catch (e) {}
  }

  function startEditingOnboarding() {
    backupOnboardingQuestions = JSON.parse(JSON.stringify(onboardingQuestions));
    isOnboardingLocked = false;
  }

  function cancelEditingOnboarding() {
    onboardingQuestions = JSON.parse(JSON.stringify(backupOnboardingQuestions));
    isOnboardingLocked = true;
  }

  function addNewQuestion() {
    const nextStep = onboardingQuestions.length + 1;
    onboardingQuestions = [
      ...onboardingQuestions,
      {
        step: nextStep,
        title: '',
        title_uz: '',
        field_name: `custom_field_${nextStep}`,
        description: '',
        options: []
      }
    ];
  }

  function removeQuestion(index) {
    if (confirm(`Haqiqatan ham #${index + 1}-savolni o'chirmoqchimisiz?`)) {
      onboardingQuestions = onboardingQuestions.filter((_, i) => i !== index).map((q, idx) => ({
        ...q,
        step: idx + 1
      }));
    }
  }

  function addOptionToQuestion(qIndex) {
    const q = onboardingQuestions[qIndex];
    if (!q.options) q.options = [];
    const optNum = q.options.length + 1;
    q.options = [...q.options, { label: `Variant ${optNum}`, value: `Variant ${optNum}` }];
    onboardingQuestions = [...onboardingQuestions];
  }

  function removeOptionFromQuestion(qIndex, optIndex) {
    const q = onboardingQuestions[qIndex];
    q.options = q.options.filter((_, i) => i !== optIndex);
    onboardingQuestions = [...onboardingQuestions];
  }

  async function saveOnboarding() {
    for (let i = 0; i < onboardingQuestions.length; i++) {
      if (!onboardingQuestions[i].title || !onboardingQuestions[i].title.trim()) {
        alert(`Iltimos, #${i + 1}-savol matnini kiriting!`);
        return;
      }
    }

    isSavingQuestions = true;
    try {
      const payloadQuestions = onboardingQuestions.map((q, idx) => ({
        step: idx + 1,
        title: q.title.trim(),
        title_uz: q.title.trim(),
        field_name: q.field_name || `field_${idx + 1}`,
        description: q.description || '',
        options: q.options || []
      }));

      const res = await adminFetch('/admin/dashboard/onboarding-questions', {
        method: 'PUT',
        body: JSON.stringify({ questions: payloadQuestions })
      });

      if (res.ok) {
        onboardingQuestions = payloadQuestions;
        backupOnboardingQuestions = JSON.parse(JSON.stringify(payloadQuestions));
        isOnboardingLocked = true;

        if (typeof window !== 'undefined' && 'BroadcastChannel' in window) {
          try {
            const bc = new BroadcastChannel('fxtdm_onboarding');
            bc.postMessage({ type: 'ONBOARDING_UPDATED' });
            bc.close();
          } catch (err) {}
        }

        alert("✅ Onboarding savollari muvaffaqiyatli saqlandi va sozlamalar bloklandi!");
      } else {
        const err = await res.json();
        alert("Xatolik: " + (err.detail || "Saqlashda xatolik yuz berdi"));
      }
    } catch (e) {
      alert("Xatolik: " + e.message);
    } finally {
      isSavingQuestions = false;
    }
  }

  async function loadSubadmins() {
    try {
      const res = await adminFetch('/admin/dashboard/subadmins');
      if (res.ok) subadmins = await res.json();
    } catch (e) {}
  }

  function copyToClipboard(text) {
    if (!text) return;
    if (navigator?.clipboard?.writeText) {
      navigator.clipboard.writeText(text);
      copiedPassword = true;
      setTimeout(() => copiedPassword = false, 2500);
    } else {
      const el = document.createElement('textarea');
      el.value = text;
      document.body.appendChild(el);
      el.select();
      document.execCommand('copy');
      document.body.removeChild(el);
      copiedPassword = true;
      setTimeout(() => copiedPassword = false, 2500);
    }
    if (typeof window !== 'undefined' && window.Telegram?.WebApp?.HapticFeedback) {
      window.Telegram.WebApp.HapticFeedback.notificationOccurred('success');
    }
  }

  async function handleCreateSubAdmin() {
    if (!newSubAdminId) {
      alert("Telegram ID kiritilishi shart!");
      return;
    }
    isCreatingSubAdmin = true;
    try {
      const res = await adminFetch('/admin/dashboard/subadmins', {
        method: 'POST',
        body: JSON.stringify({
          telegram_id: parseInt(newSubAdminId),
          full_name: newSubAdminName,
          permissions: newSubAdminPerms
        })
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail);

      createdPasswordAlert = {
        telegram_id: data.telegram_id,
        full_name: data.full_name || newSubAdminName,
        password: data.generated_password,
        permissions: data.permissions || newSubAdminPerms,
        telegram_delivered: Boolean(data.telegram_delivered),
        delivery_note: data.delivery_note,
        is_reset: false
      };
      showAddSubAdminModal = false;
      newSubAdminId = '';
      newSubAdminName = '';
      await loadSubadmins();
      await loadStats();
      if (typeof window !== 'undefined' && window.Telegram?.WebApp?.HapticFeedback) {
        window.Telegram.WebApp.HapticFeedback.notificationOccurred('success');
      }
    } catch (e) {
      alert("Xatolik: " + e.message);
    } finally {
      isCreatingSubAdmin = false;
    }
  }

  function openEditSubAdmin(admin) {
    editingSubAdmin = admin;
    editingSubAdminName = admin.full_name || admin.username || '';
    editingSubAdminIsActive = admin.is_active;
    editingSubAdminPerms = [...(admin.permissions || [])];
    showEditSubAdminModal = true;
  }

  function toggleEditPerm(key) {
    if (editingSubAdminPerms.includes(key)) {
      editingSubAdminPerms = editingSubAdminPerms.filter(k => k !== key);
    } else {
      editingSubAdminPerms = [...editingSubAdminPerms, key];
    }
  }

  async function handleUpdateSubAdmin() {
    if (!editingSubAdmin) return;
    isUpdatingSubAdmin = true;
    try {
      const res = await adminFetch(`/admin/dashboard/subadmins/${editingSubAdmin.id}`, {
        method: 'PATCH',
        body: JSON.stringify({
          full_name: editingSubAdminName,
          is_active: editingSubAdminIsActive,
          permissions: editingSubAdminPerms
        })
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail);

      showEditSubAdminModal = false;
      editingSubAdmin = null;
      await loadSubadmins();
      if (typeof window !== 'undefined' && window.Telegram?.WebApp?.HapticFeedback) {
        window.Telegram.WebApp.HapticFeedback.notificationOccurred('success');
      }
    } catch (e) {
      alert("Xatolik: " + e.message);
    } finally {
      isUpdatingSubAdmin = false;
    }
  }

  async function deleteSubAdmin(id) {
    if (!confirm("Haqiqatan ham ushbu sub-adminni o'chirmoqchimisiz?")) return;
    try {
      const res = await adminFetch(`/admin/dashboard/subadmins/${id}`, { method: 'DELETE' });
      if (res.ok) {
        await loadSubadmins();
        await loadStats();
      }
    } catch (e) {
      alert(e.message);
    }
  }

  async function resetSubAdminPassword(id) {
    if (!confirm("Sub-admin parolini yangilashni tasdiqlaysizmi?")) return;
    try {
      const res = await adminFetch(`/admin/dashboard/subadmins/${id}`, {
        method: 'PATCH',
        body: JSON.stringify({ regenerate_password: true })
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail);

      createdPasswordAlert = {
        telegram_id: data.telegram_id,
        full_name: data.full_name,
        password: data.generated_password,
        permissions: data.permissions,
        telegram_delivered: Boolean(data.telegram_delivered),
        delivery_note: data.delivery_note,
        is_reset: true
      };
      await loadSubadmins();
      if (typeof window !== 'undefined' && window.Telegram?.WebApp?.HapticFeedback) {
        window.Telegram.WebApp.HapticFeedback.notificationOccurred('success');
      }
    } catch (e) {
      alert(e.message);
    }
  }

  function togglePerm(key) {
    if (newSubAdminPerms.includes(key)) {
      newSubAdminPerms = newSubAdminPerms.filter(k => k !== key);
    } else {
      newSubAdminPerms = [...newSubAdminPerms, key];
    }
  }
</script>

<div class="space-y-2.5 pb-6">
  <!-- Top Page Header: HQ ASOSIY BOSHQARUV -->
  <div class="p-2.5 sm:p-3 rounded-2xl bg-cyber-bunker border border-rose-500/25 flex flex-col sm:flex-row sm:items-center justify-between gap-2 shadow-sm relative overflow-hidden">
    <div class="absolute -right-6 -top-6 w-24 h-24 bg-rose-500/10 rounded-full blur-2xl pointer-events-none"></div>
    <div class="flex items-center gap-2.5 min-w-0 relative z-10">
      <div class="w-7 h-7 sm:w-8 sm:h-8 rounded-xl bg-rose-500/10 border border-rose-500/30 flex items-center justify-center flex-shrink-0 shadow-[0_0_10px_rgba(244,63,94,0.2)]">
        <AdminIcon name="dashboard" size={15} color="#f43f5e" />
      </div>
      <div class="min-w-0">
        <h2 class="font-headline font-black text-xs sm:text-sm tracking-wider text-slate-100 flex items-center gap-2 truncate">
          <span>🏠 HQ ASOSIY BOSHQARUV</span>
        </h2>
        <p class="text-[10px] sm:text-[11px] font-mono text-slate-400 truncate">
          Markaziy shtab: jonli telemetriya, o'yinlar oqimi va tizim nazorati
        </p>
      </div>
    </div>
    <div class="flex items-center gap-1.5 self-start sm:self-auto flex-shrink-0 font-mono text-[10px] relative z-10">
      <span class="px-2 py-0.5 rounded-lg bg-emerald-500/10 border border-emerald-500/25 text-emerald-400 font-bold flex items-center gap-1">
        <span class="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse"></span>
        HQ LIVE OPS
      </span>
    </div>
  </div>

  <!-- Personalized Sleek Cyber Gaming Welcome Banner -->
  <div class="p-2.5 sm:p-3 rounded-2xl bg-cyber-bunker border border-rose-500/25 shadow-[0_0_20px_rgba(244,63,94,0.08)] relative overflow-hidden">
    <!-- Ambient Cyber Glow Accents -->
    <div class="absolute -right-6 -top-6 w-28 h-28 bg-rose-500/15 rounded-full blur-2xl pointer-events-none"></div>
    <div class="absolute -left-6 -bottom-6 w-28 h-28 bg-cyan-500/10 rounded-full blur-2xl pointer-events-none"></div>

    <div class="relative z-10 flex flex-col sm:flex-row sm:items-center justify-between gap-2.5">
      <!-- Operator Greeting & Operational Motto -->
      <div class="min-w-0 flex-1">
        <div class="flex items-center gap-2 flex-wrap">
          <span class="font-headline font-black text-xs sm:text-sm text-slate-100 tracking-wide">
            👋 Xush kelibsiz, <span class="text-rose-400 font-bold">{$adminProfile?.full_name || $adminProfile?.username || 'Hakam'}</span>!
          </span>
          {#if $isSubAdmin}
            <span class="px-2 py-0.5 rounded-md text-[9px] font-mono font-bold bg-rose-500/20 text-rose-300 border border-rose-500/35 flex items-center gap-1 shadow-sm">
              🛡️ SUB-ADMIN / HAKAM
            </span>
          {:else}
            <span class="px-2 py-0.5 rounded-md text-[9px] font-mono font-bold bg-amber-500/20 text-amber-300 border border-amber-500/35 flex items-center gap-1 shadow-sm">
              👑 SUPER ADMIN
            </span>
          {/if}
        </div>
        <p class="text-[10px] sm:text-[11px] font-mono text-slate-400 mt-1 flex items-center gap-1.5 flex-wrap">
          <span class="w-1.5 h-1.5 rounded-full bg-emerald-400 flex-shrink-0 animate-pulse"></span>
          <span class="text-slate-300">FX ARENA Taktik Missiyalar, 25-talik Kartalar va Tanga iqtisodiyoti faol.</span>
          <span class="text-slate-600 hidden sm:inline">|</span>
          <span class="text-cyan-400/90 font-medium">Navbatchilik smenasi: 24/7 Monitoring</span>
        </p>
      </div>

      <!-- Shift Status & Date Indicator -->
      <div class="flex items-center gap-1.5 self-start sm:self-auto flex-shrink-0 font-mono text-[10px]">
        <div class="px-2.5 py-1 rounded-xl bg-cyber-void/90 border border-rose-500/25 text-slate-300 flex items-center gap-1.5 shadow-sm">
          <span class="w-1.5 h-1.5 rounded-full bg-emerald-400"></span>
          <span>{todayDateFormatted || 'Bugun'}</span>
        </div>
      </div>
    </div>
  </div>

  <!-- 1. Top Mini-KPI Tiles (4 cards: Users, Total Coins, Pending Tasks, 25 Cards) -->
  <div class="grid grid-cols-2 lg:grid-cols-4 gap-1.5 font-mono">
    <!-- Card 1: Foydalanuvchilar -->
    <div class="p-2 rounded-xl bg-cyber-bunker/90 border border-rose-500/20 hover:border-rose-500/40 flex items-center justify-between gap-1.5 shadow-sm transition-all">
      <div class="min-w-0 flex-1">
        <div class="text-[9px] uppercase tracking-wider text-slate-400 font-bold truncate">Foydalanuvchilar</div>
        <div class="flex items-baseline gap-1.5 mt-0.5">
          <span class="text-base sm:text-lg font-headline font-black text-slate-100 leading-none">
            {stats.total_users.toLocaleString()}
          </span>
          <span class="text-[9px] text-emerald-400 font-bold truncate">Bugun: {stats.active_today}</span>
        </div>
      </div>
      <div class="w-6 h-6 rounded-lg bg-rose-500/10 border border-rose-500/20 flex items-center justify-center flex-shrink-0">
        <AdminIcon name="group" size={13} color="#f43f5e" />
      </div>
    </div>

    <!-- Card 2: Aylanmadagi FX Tanga -->
    <div class="p-2 rounded-xl bg-cyber-bunker/90 border border-amber-500/25 hover:border-amber-500/40 flex items-center justify-between gap-1.5 shadow-sm transition-all">
      <div class="min-w-0 flex-1">
        <div class="text-[9px] uppercase tracking-wider text-amber-400 font-bold truncate">Aylanmadagi Tanga</div>
        <div class="flex items-baseline gap-1.5 mt-0.5">
          <span class="text-base sm:text-lg font-headline font-black text-amber-300 leading-none truncate">
            🪙 {(stats.total_coins || 0).toLocaleString()}
          </span>
        </div>
      </div>
      <div class="w-6 h-6 rounded-lg bg-amber-500/10 border border-amber-500/20 flex items-center justify-center flex-shrink-0">
        <span class="text-xs">🪙</span>
      </div>
    </div>

    <!-- Card 3: Kutilayotgan Missiyalar -->
    <div class="p-2 rounded-xl bg-cyber-bunker/90 border {stats.pending_tasks > 0 ? 'border-cyan-500 shadow-neon-cyan bg-cyan-950/20' : 'border-rose-500/20 hover:border-rose-500/40'} flex items-center justify-between gap-1.5 shadow-sm transition-all">
      <div class="min-w-0 flex-1">
        <div class="text-[9px] uppercase tracking-wider {stats.pending_tasks > 0 ? 'text-cyan-300 font-black' : 'text-slate-400 font-bold'} truncate">
          Missiyalar Tekshiruvi
        </div>
        <div class="flex items-baseline gap-1.5 mt-0.5">
          <span class="text-base sm:text-lg font-headline font-black {stats.pending_tasks > 0 ? 'text-cyan-300' : 'text-slate-100'} leading-none">
            {stats.pending_tasks || 0}
          </span>
          <span class="text-[9px] truncate {stats.pending_tasks > 0 ? 'text-cyan-400 font-black animate-pulse' : 'text-slate-500'}">
            {stats.pending_tasks > 0 ? `${stats.pending_tasks} kutilmoqda` : 'Ko\'rilgan'}
          </span>
        </div>
      </div>
      <div class="w-6 h-6 rounded-lg {stats.pending_tasks > 0 ? 'bg-cyan-500/20 border border-cyan-500/40' : 'bg-rose-500/10 border border-rose-500/20'} flex items-center justify-center flex-shrink-0">
        <AdminIcon name="task_alt" size={13} color={stats.pending_tasks > 0 ? '#00f0ff' : '#f43f5e'} />
      </div>
    </div>

    <!-- Card 4: 25-talik PUBG Kartalari -->
    <div class="p-2 rounded-xl bg-cyber-bunker/90 border border-purple-500/25 hover:border-purple-500/40 flex items-center justify-between gap-1.5 shadow-sm transition-all">
      <div class="min-w-0 flex-1">
        <div class="text-[9px] uppercase tracking-wider text-purple-400 font-bold truncate">25 PUBG Kartalari</div>
        <div class="flex items-baseline gap-1.5 mt-0.5">
          <span class="text-base sm:text-lg font-headline font-black text-purple-300 leading-none">
            {stats.total_cards_unlocked || 0} ta
          </span>
          <span class="text-[9px] text-amber-400 font-bold truncate">Gold: {stats.gold_cards_found || 0}</span>
        </div>
      </div>
      <div class="w-6 h-6 rounded-lg bg-purple-500/10 border border-purple-500/20 flex items-center justify-center flex-shrink-0">
        <span class="text-xs">🎴</span>
      </div>
    </div>
  </div>

  <!-- Dual Primary Mode Pill Bar: Live Telemetry vs System Analytics -->
  <div class="grid grid-cols-2 gap-1.5 font-mono">
    <button
      type="button"
      on:click={() => activeSubTab = 'stats'}
      class="p-2 sm:p-2.5 rounded-xl border flex items-center justify-center gap-2 transition-all active:scale-95 {activeSubTab === 'stats' ? 'bg-rose-500/20 border-rose-500 text-rose-300 font-bold shadow-neon-red' : 'bg-cyber-bunker/90 border-slate-800 text-slate-400 hover:text-slate-200 hover:border-slate-700'}"
    >
      <span class="w-2 h-2 rounded-full {activeSubTab === 'stats' ? 'bg-rose-500 animate-ping' : 'bg-slate-600'}"></span>
      <span class="font-headline font-bold text-xs truncate">⚡ JONLI TELEMETRIYA</span>
    </button>
    <button
      type="button"
      on:click={() => { activeSubTab = 'analytics'; if (!analyticsData.barchart_data || analyticsData.barchart_data.length === 0) loadAnalytics(); }}
      class="p-2 sm:p-2.5 rounded-xl border flex items-center justify-center gap-2 transition-all active:scale-95 {activeSubTab === 'analytics' ? 'bg-cyan-500/20 border-cyan-400 text-cyan-300 font-bold shadow-neon-cyan' : 'bg-cyber-bunker/90 border-slate-800 text-slate-400 hover:text-slate-200 hover:border-slate-700'}"
    >
      <AdminIcon name="insights" size={14} color={activeSubTab === 'analytics' ? '#00f0ff' : 'currentColor'} />
      <span class="font-headline font-bold text-xs truncate">📊 TIZIM STATISTIKASI</span>
    </button>
  </div>

  <!-- 2. Bo'lim Rejimi Tanlagichi (Module Selector Bar with Modal Drawer trigger) -->
  <div class="p-2 rounded-xl bg-cyber-bunker/95 border border-rose-500/30 flex items-center justify-between gap-2 shadow-sm relative overflow-hidden">
    <!-- Subtle Crimson Cyber Glow -->
    <div class="absolute -right-6 -top-6 w-20 h-20 bg-rose-500/10 rounded-full blur-xl pointer-events-none"></div>

    <!-- Trigger button: opens the Module Selector Drawer -->
    <button
      type="button"
      on:click={() => showModuleSelectorModal = true}
      class="flex items-center gap-2 min-w-0 flex-1 text-left group transition-all"
    >
      <div class="w-8 h-8 rounded-lg bg-rose-500/15 border border-rose-500/30 flex items-center justify-center text-rose-400 group-hover:scale-105 group-hover:border-rose-400 transition-all flex-shrink-0">
        <span class="text-sm">{currentModule.emoji}</span>
      </div>
      <div class="min-w-0">
        <div class="flex items-center gap-1.5">
          <span class="w-1.5 h-1.5 rounded-full bg-rose-500 animate-ping flex-shrink-0"></span>
          <span class="text-[9px] font-mono uppercase tracking-wider text-rose-400 font-bold truncate">BO'LIM REJIMI</span>
        </div>
        <div class="text-xs font-headline font-black text-slate-100 truncate flex items-center gap-1 group-hover:text-rose-300 transition-colors">
          <span>{currentModule.title}</span>
          <span class="text-rose-400 text-[10px]">▾</span>
        </div>
      </div>
    </button>

    <!-- Quick Switcher Controls: Prev / Change Button / Next -->
    <div class="flex items-center gap-1 flex-shrink-0 font-mono">
      <button
        type="button"
        on:click={() => cycleModule(-1)}
        class="w-7 h-7 rounded-lg bg-cyber-void border border-rose-500/30 hover:border-rose-500 text-rose-300 hover:text-white flex items-center justify-center text-[10px] transition-all active:scale-95"
        title="Oldingi bo'lim"
      >
        ◀
      </button>

      <button
        type="button"
        on:click={() => showModuleSelectorModal = true}
        class="px-2.5 py-1.5 rounded-lg bg-rose-600 hover:bg-rose-500 text-white text-[10px] font-headline font-black flex items-center gap-1 shadow-neon-red transition-all active:scale-95"
      >
        <span>Tanlash</span>
        <span class="text-[9px]">☰</span>
      </button>

      <button
        type="button"
        on:click={() => cycleModule(1)}
        class="w-7 h-7 rounded-lg bg-cyber-void border border-rose-500/30 hover:border-rose-500 text-rose-300 hover:text-white flex items-center justify-center text-[10px] transition-all active:scale-95"
        title="Keyingi bo'lim"
      >
        ▶
      </button>
    </div>
  </div>

  <!-- 3. Module Selector Modal / Drawer (Bottom Sheet on mobile, centered modal on tablet/desktop) -->
  {#if showModuleSelectorModal}
    <div class="fixed inset-0 z-50 flex items-end sm:items-center justify-center p-0 sm:p-4 bg-black/85 backdrop-blur-md">
      <!-- Backdrop click to close -->
      <button
        type="button"
        class="absolute inset-0 w-full h-full cursor-default bg-transparent"
        on:click={() => showModuleSelectorModal = false}
        aria-label="Yopish"
      ></button>

      <div class="relative w-full max-w-lg bg-cyber-bunker border border-rose-500/40 rounded-t-2xl sm:rounded-2xl p-3.5 sm:p-4 space-y-2.5 shadow-2xl z-10 max-h-[85vh] overflow-y-auto">
        <!-- Modal Header -->
        <div class="flex items-center justify-between border-b border-rose-500/20 pb-2">
          <div class="flex items-center gap-2">
            <div class="w-6 h-6 rounded-lg bg-rose-500/15 border border-rose-500/30 flex items-center justify-center text-rose-400">
              <span class="text-xs">⚡</span>
            </div>
            <div>
              <h3 class="font-headline font-black text-xs sm:text-sm text-slate-100 tracking-wider">
                BO'LIM REJIMINI TANLASH
              </h3>
              <p class="text-[10px] font-mono text-slate-400">
                Kerakli boshqaruv moduliga o'tish uchun bosing
              </p>
            </div>
          </div>

          <button
            type="button"
            on:click={() => showModuleSelectorModal = false}
            class="w-7 h-7 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-400 hover:text-white flex items-center justify-center transition-colors"
            aria-label="Yopish"
          >
            <AdminIcon name="close" size={14} />
          </button>
        </div>

        <!-- Modules List -->
        <div class="space-y-1.5 font-mono">
          {#each modules as mod}
            {@const isSelected = activeSubTab === mod.id}
            <button
              type="button"
              on:click={() => {
                activeSubTab = mod.id;
                showModuleSelectorModal = false;
              }}
              class="w-full p-2.5 rounded-xl text-left flex items-center justify-between gap-2 transition-all {isSelected ? 'bg-rose-500/15 border-2 border-rose-500 shadow-neon-red' : 'bg-cyber-void border border-slate-800 hover:border-rose-500/40 hover:bg-slate-900/60'}"
            >
              <div class="flex items-center gap-2.5 min-w-0">
                <div class="w-8 h-8 rounded-xl {isSelected ? 'bg-rose-500 text-white' : 'bg-rose-500/10 text-rose-400 border border-rose-500/20'} flex items-center justify-center text-sm flex-shrink-0 transition-colors">
                  <span>{mod.emoji}</span>
                </div>
                <div class="min-w-0">
                  <div class="flex items-center gap-1.5">
                    <span class="font-headline font-bold text-xs {isSelected ? 'text-white font-black' : 'text-slate-200'} truncate">
                      {mod.title}
                    </span>
                    {#if isSelected}
                      <span class="px-1.5 py-0.2 rounded text-[8px] font-bold bg-rose-500 text-white font-mono">
                        FAOL
                      </span>
                    {/if}
                  </div>
                  <div class="text-[10px] text-slate-400 truncate">
                    {mod.desc}
                  </div>
                </div>
              </div>

              <div class="flex items-center gap-1.5 flex-shrink-0">
                <span class="px-2 py-0.5 rounded text-[9px] font-bold font-mono {isSelected ? 'bg-rose-500/20 text-rose-300 border border-rose-500/40' : 'bg-slate-800 text-slate-400 border border-slate-700'}">
                  {mod.badge}
                </span>
                <span class="text-xs {isSelected ? 'text-rose-400 font-bold' : 'text-slate-600'}">➔</span>
              </div>
            </button>
          {/each}
        </div>

        <!-- Footer Info -->
        <div class="pt-1.5 text-center text-[10px] font-mono text-slate-500 border-t border-slate-800/80">
          Tanlangan bo'lim sahifada to'liq aks ettiriladi
        </div>
      </div>
    </div>
  {/if}

  <!-- ======================================================== -->
  <!-- 4. ACTIVE MODULE VIEW: JONLI TELEMETRIYA & IQTISODIYOT   -->
  <!-- ======================================================== -->
  {#if activeSubTab === 'stats'}
    <div class="space-y-2.5 font-mono">
      <!-- Sleek Compact Telemetry Row: Latency, Sweeper, Refresh -->
      <div class="p-2 sm:p-2.5 rounded-xl bg-cyber-bunker/90 border border-rose-500/20 flex items-center justify-between gap-2 shadow-sm">
        <div class="flex items-center gap-1.5 min-w-0">
          <span class="relative flex h-2 w-2 flex-shrink-0">
            <span class="animate-ping absolute inline-flex h-full w-full rounded-full bg-rose-500 opacity-75"></span>
            <span class="relative inline-flex rounded-full h-2 w-2 bg-rose-500"></span>
          </span>
          <span class="font-headline font-black text-xs tracking-wider text-slate-100 truncate">
            JONLI TELEMETRIYA
          </span>
          <span class="hidden xs:inline-block px-1.5 py-0.2 rounded text-[9px] font-bold bg-rose-500/15 text-rose-400 border border-rose-500/30">
            LIVE
          </span>
        </div>

        <div class="flex items-center gap-1.5 flex-shrink-0 text-[10px]">
          <!-- Uptime Chip -->
          <div class="hidden sm:flex px-2 py-0.5 rounded-lg bg-cyber-void border border-slate-800 items-center gap-1">
            <span class="text-slate-400">Uptime:</span>
            <span class="text-emerald-400 font-bold truncate max-w-[120px]">
              {stats.uptime_formatted || 'Online'}
            </span>
          </div>

          <!-- Latency Chip -->
          <div class="px-2 py-0.5 rounded-lg bg-cyber-void border border-slate-800 flex items-center gap-1">
            <span class="text-slate-400">Ping:</span>
            <span class="font-bold {stats.db_latency_ms < 100 ? 'text-emerald-400' : 'text-amber-400'}">
              {stats.db_latency_ms || 18}ms
            </span>
          </div>

          <!-- Sweeper Chip -->
          <div class="hidden md:flex px-2 py-0.5 rounded-lg bg-cyber-void border border-slate-800 items-center gap-1">
            <span class="text-slate-400">Sweeper:</span>
            <span class="text-rose-400 font-bold">15-min</span>
          </div>

          <!-- Refresh Button -->
          <button
            type="button"
            on:click={loadStats}
            disabled={isLoadingStats}
            class="px-2.5 py-0.5 rounded-lg bg-rose-500/20 hover:bg-rose-500/30 text-rose-300 border border-rose-500/40 text-[10px] font-mono font-bold flex items-center gap-1 transition-all active:scale-95 disabled:opacity-50"
            title="Yangilash"
          >
            <span class={isLoadingStats ? "animate-spin inline-block" : "inline-block"}>🔄</span>
            <span class="hidden sm:inline">{isLoadingStats ? "..." : "Yangilash"}</span>
          </button>
        </div>
      </div>

      <!-- Live Operational Pulse Bar (Real-Time Mini Telemetry) -->
      <div class="grid grid-cols-2 sm:grid-cols-4 gap-1.5 text-[10px]">
        <div class="p-2 rounded-xl bg-cyber-bunker/90 border border-slate-800 flex items-center justify-between">
          <span class="text-slate-400">15-daqiqada:</span>
          <span class="font-bold text-cyan-400">{stats.active_15m || 0} faol</span>
        </div>
        <div class="p-2 rounded-xl bg-cyber-bunker/90 border border-slate-800 flex items-center justify-between">
          <span class="text-slate-400">Bugun yangi:</span>
          <span class="font-bold text-emerald-400">+{stats.today_registered || 0} ta</span>
        </div>
        <div class="p-2 rounded-xl bg-cyber-bunker/90 border border-slate-800 flex items-center justify-between">
          <span class="text-slate-400">Bonus Spinlar:</span>
          <span class="font-bold text-purple-400">🎰 {(stats.total_spins || 0).toLocaleString()} ta</span>
        </div>
        <div class="p-2 rounded-xl bg-cyber-bunker/90 border border-slate-800 flex items-center justify-between">
          <span class="text-slate-400">VIP O'yinchilar:</span>
          <span class="font-bold text-amber-300">👑 {stats.vip_count || 0} ta</span>
        </div>
      </div>

      <!-- Quick Control Center: 4 Operational Shortcuts -->
      <div class="space-y-2">
        <div class="flex items-center justify-between px-1">
          <div class="flex items-center gap-1.5 text-slate-200 text-[11px] font-headline font-bold">
            <span class="w-2 h-2 rounded-full bg-rose-500 animate-pulse"></span>
            <span>PLATFORMA TEZKOR BOSHQARUV MARKAZI</span>
          </div>
          <span class="text-[9px] font-mono text-slate-400">FX ARENA V2</span>
        </div>

        <div class="grid grid-cols-2 sm:grid-cols-4 gap-2">
          <!-- Button 1: Taktik Missiyalar -->
          <button
            type="button"
            on:click={() => activeAdminTab.set('tasks')}
            class="p-2.5 rounded-xl bg-cyber-bunker/90 border border-cyan-500/30 hover:border-cyan-400 hover:bg-cyan-950/20 text-left transition-all group flex flex-col justify-between shadow-sm active:scale-95"
          >
            <div class="flex items-center justify-between">
              <span class="w-7 h-7 rounded-lg bg-cyan-500/15 border border-cyan-500/30 flex items-center justify-center text-xs text-cyan-400">📋</span>
              <span class="text-[9px] font-mono font-bold text-cyan-400">O'TISH ➔</span>
            </div>
            <div class="mt-2">
              <div class="font-headline font-bold text-xs text-slate-100 group-hover:text-cyan-300 transition-colors">
                Taktik Missiyalar
              </div>
              <div class="text-[9px] font-mono text-slate-400 truncate mt-0.5">
                {stats.pending_tasks > 0 ? `${stats.pending_tasks} ta kutilmoqda` : "Vazifalar & mukofotlar"}
              </div>
            </div>
          </button>

          <!-- Button 2: 25 PUBG Kartalari -->
          <button
            type="button"
            on:click={() => activeAdminTab.set('cards')}
            class="p-2.5 rounded-xl bg-cyber-bunker/90 border border-purple-500/30 hover:border-purple-400 hover:bg-purple-950/20 text-left transition-all group flex flex-col justify-between shadow-sm active:scale-95"
          >
            <div class="flex items-center justify-between">
              <span class="w-7 h-7 rounded-lg bg-purple-500/15 border border-purple-500/30 flex items-center justify-center text-xs text-purple-400">🎴</span>
              <span class="text-[9px] font-mono font-bold text-purple-400">O'TISH ➔</span>
            </div>
            <div class="mt-2">
              <div class="font-headline font-bold text-xs text-slate-100 group-hover:text-purple-300 transition-colors">
                25 PUBG Kartalari
              </div>
              <div class="text-[9px] font-mono text-slate-400 truncate mt-0.5">
                Katalog & daraja narxlari
              </div>
            </div>
          </button>

          <!-- Button 3: Omad Barabani -->
          <button
            type="button"
            on:click={() => activeAdminTab.set('spin_decoy')}
            class="p-2.5 rounded-xl bg-cyber-bunker/90 border border-amber-500/30 hover:border-amber-400 hover:bg-amber-950/20 text-left transition-all group flex flex-col justify-between shadow-sm active:scale-95"
          >
            <div class="flex items-center justify-between">
              <span class="w-7 h-7 rounded-lg bg-amber-500/15 border border-amber-500/30 flex items-center justify-center text-xs text-amber-400">🎁</span>
              <span class="text-[9px] font-mono font-bold text-amber-400">O'TISH ➔</span>
            </div>
            <div class="mt-2">
              <div class="font-headline font-bold text-xs text-slate-100 group-hover:text-amber-300 transition-colors">
                Omad Barabani
              </div>
              <div class="text-[9px] font-mono text-slate-400 truncate mt-0.5">
                Sovg'alar & decoy foizlari
              </div>
            </div>
          </button>

          <!-- Button 4: Bot & AI -->
          <button
            type="button"
            on:click={() => activeAdminTab.set('bot')}
            class="p-2.5 rounded-xl bg-cyber-bunker/90 border border-rose-500/30 hover:border-rose-400 hover:bg-rose-950/20 text-left transition-all group flex flex-col justify-between shadow-sm active:scale-95"
          >
            <div class="flex items-center justify-between">
              <span class="w-7 h-7 rounded-lg bg-rose-500/15 border border-rose-500/30 flex items-center justify-center text-xs text-rose-400">🤖</span>
              <span class="text-[9px] font-mono font-bold text-rose-400">O'TISH ➔</span>
            </div>
            <div class="mt-2">
              <div class="font-headline font-bold text-xs text-slate-100 group-hover:text-rose-300 transition-colors">
                Bot & AI
              </div>
              <div class="text-[9px] font-mono text-slate-400 truncate mt-0.5">
                Telegram xabarnoma & AI
              </div>
            </div>
          </button>
        </div>
      </div>

      <!-- Live Platform Economy & Tap-to-Earn Status Card -->
      <div class="p-3 rounded-xl bg-cyber-bunker/90 border border-rose-500/20 space-y-2">
        <div class="flex items-center justify-between border-b border-slate-800/80 pb-2">
          <div class="flex items-center gap-1.5 text-slate-200 text-xs font-headline font-bold">
            <span class="text-amber-400">🪙</span>
            <span>PLATFORMA IQTISODIYOTI VA TAP-TO-EARN KO'RSATKICHLARI</span>
          </div>
          <span class="px-2 py-0.5 rounded bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 text-[9px] font-bold">
            60 FPS 3D ENGINE
          </span>
        </div>

        <div class="grid grid-cols-1 sm:grid-cols-3 gap-2 text-xs">
          <div class="p-2 rounded-lg bg-cyber-void border border-slate-800/80 flex items-center justify-between">
            <span class="text-slate-400 text-[10px]">Aylanmadagi FX Tanga:</span>
            <span class="font-bold text-amber-300 font-mono">🪙 {(stats.total_coins || 0).toLocaleString()}</span>
          </div>
          <div class="p-2 rounded-lg bg-cyber-void border border-slate-800/80 flex items-center justify-between">
            <span class="text-slate-400 text-[10px]">Bonus Spinlar Jamg'armasi:</span>
            <span class="font-bold text-purple-300 font-mono">🎰 {(stats.total_spins || 0).toLocaleString()} ta</span>
          </div>
          <div class="p-2 rounded-lg bg-cyber-void border border-slate-800/80 flex items-center justify-between">
            <span class="text-slate-400 text-[10px]">Kutilayotgan Tekshiruvlar:</span>
            <span class="font-bold font-mono {stats.pending_tasks > 0 ? 'text-cyan-400 animate-pulse' : 'text-slate-400'}">
              📋 {stats.pending_tasks || 0} ta
            </span>
          </div>
        </div>
      </div>

      <!-- Collapsible Drawers: Server Stats & Recent Registered Users -->
      <div class="space-y-2 font-mono pt-1">
        <!-- 1. Collapsible Drawer: Serverlar va Qurilmalar -->
        <div class="rounded-xl bg-cyber-bunker/90 border border-rose-500/20 overflow-hidden transition-all">
          <button
            type="button"
            on:click={() => isServerStatsOpen = !isServerStatsOpen}
            class="w-full p-2.5 flex items-center justify-between text-left hover:bg-slate-800/30 transition-colors"
          >
            <div class="flex items-center gap-1.5 min-w-0">
              <AdminIcon name="insights" size={13} color="#f43f5e" />
              <span class="font-headline font-bold text-xs tracking-wider text-slate-100 truncate">
                SERVERLAR & QURILMALAR
              </span>
              <span class="px-1.5 py-0.2 rounded bg-rose-500/10 text-rose-300 border border-rose-500/20 text-[9px] flex-shrink-0">
                {Object.keys(stats.server_stats || {}).length} hudud
              </span>
            </div>
            <div class="flex items-center gap-1 text-[10px] text-rose-400 font-bold flex-shrink-0">
              <span>{isServerStatsOpen ? "Yopish ▴" : "Ochish ▾"}</span>
            </div>
          </button>

          {#if isServerStatsOpen}
            <div class="p-2.5 pt-0 border-t border-slate-800/80 space-y-2.5">
              <!-- Server Bars -->
              <div class="space-y-1.5 pt-2">
                <span class="text-[9px] text-slate-400 font-bold uppercase">Hududiy Taqsimot:</span>
                {#each Object.entries(stats.server_stats || {}) as [serverName, count]}
                  {@const pct = stats.total_users > 0 ? Math.round((count / stats.total_users) * 100) : 0}
                  <div class="space-y-0.5">
                    <div class="flex items-center justify-between text-[10px]">
                      <span class="text-slate-200 font-bold">{serverName}</span>
                      <span class="text-slate-400">{count} ta ({pct}%)</span>
                    </div>
                    <div class="w-full h-1.5 rounded-full bg-cyber-void overflow-hidden">
                      <div class="h-full bg-gradient-to-r from-rose-500 to-amber-500 rounded-full transition-all duration-500" style="width: {pct}%"></div>
                    </div>
                  </div>
                {/each}
              </div>

              <!-- Device Distribution Chips -->
              <div class="pt-2 border-t border-slate-800 space-y-1">
                <span class="text-[9px] text-slate-400 font-bold uppercase">Qurilmalar:</span>
                <div class="flex flex-wrap gap-1">
                  {#each Object.entries(stats.device_stats || {}) as [devName, count]}
                    <div class="px-2 py-0.5 rounded-lg bg-cyber-void border border-slate-800 text-[9px] flex items-center gap-1">
                      <span class="text-slate-400">{devName}:</span>
                      <span class="font-bold text-rose-400">{count}</span>
                    </div>
                  {/each}
                </div>
              </div>
            </div>
          {/if}
        </div>

        <!-- 2. Collapsible Drawer: So'nggi Ro'yxatdan O'tganlar -->
        <div class="rounded-xl bg-cyber-bunker/90 border border-rose-500/20 overflow-hidden transition-all">
          <button
            type="button"
            on:click={() => isRecentUsersOpen = !isRecentUsersOpen}
            class="w-full p-2.5 flex items-center justify-between text-left hover:bg-slate-800/30 transition-colors"
          >
            <div class="flex items-center gap-1.5 min-w-0">
              <AdminIcon name="group" size={13} color="#f43f5e" />
              <span class="font-headline font-bold text-xs tracking-wider text-slate-100 truncate">
                SO'NGGI QO'SHILGANLAR
              </span>
              <span class="px-1.5 py-0.2 rounded bg-rose-500/10 text-rose-300 border border-rose-500/20 text-[9px] flex-shrink-0">
                {(stats.recent_users || []).length} ta
              </span>
            </div>
            <div class="flex items-center gap-1 text-[10px] text-rose-400 font-bold flex-shrink-0">
              <span>{isRecentUsersOpen ? "Yopish ▴" : "Ochish ▾"}</span>
            </div>
          </button>

          {#if isRecentUsersOpen}
            <div class="p-2.5 pt-0 border-t border-slate-800/80 space-y-1.5">
              {#if !stats.recent_users || stats.recent_users.length === 0}
                <div class="p-3 text-center text-[10px] text-slate-500 bg-cyber-void/50 rounded-lg">
                  Foydalanuvchilar topilmadi.
                </div>
              {:else}
                <div class="space-y-1 pt-1.5">
                  {#each stats.recent_users as u}
                    <div class="p-1.5 rounded-lg bg-cyber-void border border-slate-800/80 flex items-center justify-between hover:border-rose-500/30 transition-colors">
                      <div class="flex items-center gap-1.5 min-w-0">
                        <div class="w-6 h-6 rounded bg-slate-800 flex items-center justify-center text-[10px] font-bold text-rose-400 font-headline flex-shrink-0">
                          {u.in_game_name ? u.in_game_name.charAt(0).toUpperCase() : 'U'}
                        </div>
                        <div class="min-w-0">
                          <div class="text-[10px] font-bold text-slate-100 flex items-center gap-1 truncate">
                            <span class="truncate">{u.in_game_name}</span>
                            {#if u.pubg_id && u.pubg_id !== '-'}
                              <span class="text-[8px] text-emerald-400 bg-emerald-500/10 px-1 py-0.2 rounded border border-emerald-500/20">ID</span>
                            {/if}
                          </div>
                          <div class="text-[8px] text-slate-500 truncate">
                            {u.server} • {u.device}
                          </div>
                        </div>
                      </div>
                      <div class="text-right flex-shrink-0 pl-1.5">
                        <div class="text-[10px] font-bold text-amber-400">🪙 {(u.coins || 0).toLocaleString()}</div>
                        <div class="text-[8px] text-slate-500">
                          {formatTimeElapsed(u.created_at)}
                        </div>
                      </div>
                    </div>
                  {/each}
                </div>
              {/if}
            </div>
          {/if}
        </div>
      </div>
    </div>

  <!-- ======================================================== -->
  <!-- 4B. ACTIVE MODULE VIEW: TIZIM UMUMIY STATISTIKASI        -->
  <!-- ======================================================== -->
  {:else if activeSubTab === 'analytics'}
    <div class="space-y-3 font-mono">
      <!-- 1. Top Timeframe Selector Bar -->
      <div class="p-2 sm:p-2.5 rounded-xl bg-cyber-bunker/90 border border-cyan-500/30 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-2 shadow-sm">
        <div class="flex items-center gap-2 min-w-0">
          <div class="w-8 h-8 rounded-lg bg-cyan-500/15 border border-cyan-500/30 flex items-center justify-center text-cyan-400 flex-shrink-0">
            <AdminIcon name="insights" size={15} color="#00f0ff" />
          </div>
          <div>
            <div class="flex items-center gap-1.5">
              <span class="font-headline font-black text-xs sm:text-sm tracking-wider text-slate-100 truncate">
                TIZIM UMUMIY STATISTIKASI
              </span>
              <span class="px-1.5 py-0.2 rounded text-[8px] font-bold bg-cyan-500/20 text-cyan-300 border border-cyan-500/40 font-mono">
                {analyticsData.timeframe?.label || 'Umumiy'}
              </span>
            </div>
            <p class="text-[10px] text-slate-400">
              O'yinchilar oqimi, churn dinamikasi, missiyalar, iqtisodiyot va barchartlar
            </p>
          </div>
        </div>

        <!-- Timeframe Pills Switcher -->
        <div class="flex items-center gap-1 flex-wrap self-stretch sm:self-auto justify-end">
          <div class="flex items-center gap-1 p-1 bg-cyber-void rounded-xl border border-slate-800">
            {#each timeframeOptions as opt}
              <button
                type="button"
                on:click={() => loadAnalytics(opt.id)}
                class="px-2.5 py-1 rounded-lg text-[10px] font-headline font-bold transition-all active:scale-95 {analyticsTimeframe === opt.id ? 'bg-cyan-500 text-black font-black shadow-[0_0_10px_rgba(0,240,255,0.4)]' : 'text-slate-400 hover:text-slate-200 hover:bg-slate-800/60'}"
              >
                <span>{opt.label}</span>
              </button>
            {/each}
          </div>

          <button
            type="button"
            on:click={() => loadAnalytics(analyticsTimeframe)}
            disabled={isLoadingAnalytics}
            class="px-2.5 py-1 rounded-xl bg-cyan-500/15 hover:bg-cyan-500/25 text-cyan-300 border border-cyan-500/30 text-[10px] font-bold flex items-center gap-1 transition-all active:scale-95 disabled:opacity-50"
            title="Yangilash"
          >
            <span class={isLoadingAnalytics ? "animate-spin inline-block" : "inline-block"}>🔄</span>
            <span class="hidden sm:inline">{isLoadingAnalytics ? "Yuklanmoqda..." : "Yangilash"}</span>
          </button>
        </div>
      </div>

      <!-- 2. Hero Interactive Cyber Bar Chart Section -->
      <div class="p-3 sm:p-4 rounded-xl bg-cyber-bunker/90 border border-cyan-500/30 space-y-3 shadow-lg relative overflow-hidden">
        <!-- Ambient Cyber Glow -->
        <div class="absolute -right-10 -bottom-10 w-44 h-44 bg-cyan-500/10 rounded-full blur-3xl pointer-events-none"></div>

        <!-- Chart Header & Metric Switcher -->
        <div class="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-2 border-b border-slate-800/80 pb-2.5">
          <div class="flex items-center gap-2">
            <span class="w-2 h-2 rounded-full bg-cyan-400 animate-pulse"></span>
            <span class="font-headline font-bold text-xs text-slate-200 uppercase tracking-wider">
              VAQT TRENDI VA BARCHART GRAFIK
            </span>
          </div>

          <!-- Metric Tab Pills -->
          <div class="flex items-center gap-1 p-0.5 bg-cyber-void rounded-lg border border-slate-800 text-[10px]">
            <button
              type="button"
              on:click={() => analyticsMetricTab = 'users'}
              class="px-2 py-1 rounded-md transition-all {analyticsMetricTab === 'users' ? 'bg-cyan-500/20 text-cyan-300 font-bold border border-cyan-500/40' : 'text-slate-400 hover:text-slate-200'}"
            >
              👥 O'yinchilar
            </button>
            <button
              type="button"
              on:click={() => analyticsMetricTab = 'tasks'}
              class="px-2 py-1 rounded-md transition-all {analyticsMetricTab === 'tasks' ? 'bg-emerald-500/20 text-emerald-300 font-bold border border-emerald-500/40' : 'text-slate-400 hover:text-slate-200'}"
            >
              📋 Missiyalar
            </button>
            <button
              type="button"
              on:click={() => analyticsMetricTab = 'coins'}
              class="px-2 py-1 rounded-md transition-all {analyticsMetricTab === 'coins' ? 'bg-amber-500/20 text-amber-300 font-bold border border-amber-500/40' : 'text-slate-400 hover:text-slate-200'}"
            >
              🪙 Tangalar
            </button>
          </div>
        </div>

        <!-- Dynamic Chart Container -->
        <div class="space-y-2">
          <!-- Barchart Canvas Area -->
          <div class="h-44 sm:h-52 w-full pt-4 pb-2 px-1 bg-cyber-void/80 rounded-xl border border-slate-800/90 flex items-end gap-1 sm:gap-2 relative overflow-x-auto">
            <!-- Guideline horizontal gridlines -->
            <div class="absolute inset-0 flex flex-col justify-between pointer-events-none p-2 opacity-15">
              <div class="border-b border-dashed border-cyan-400 w-full"></div>
              <div class="border-b border-dashed border-cyan-400 w-full"></div>
              <div class="border-b border-dashed border-cyan-400 w-full"></div>
              <div class="border-b border-dashed border-cyan-400 w-full"></div>
            </div>

            {#if !analyticsData.barchart_data || analyticsData.barchart_data.length === 0}
              <div class="w-full h-full flex items-center justify-center text-xs text-slate-500">
                Ma'lumotlar mavjud emas
              </div>
            {:else}
              {#each analyticsData.barchart_data as b}
                {@const val = analyticsMetricTab === 'coins' ? (b.coins_volume || 0) : (analyticsMetricTab === 'tasks' ? ((b.tasks !== undefined ? b.tasks : b.active_users) || 0) : (b.new_users || 0))}
                {@const hPct = Math.max(Math.round((val / maxBarValue) * 100), 5)}
                {@const isHovered = hoveredBucket && hoveredBucket.key === b.key}

                <!-- Single Bar Column Button -->
                <button
                  type="button"
                  class="flex-1 min-w-[14px] sm:min-w-[20px] h-full flex flex-col justify-end items-center group relative cursor-pointer bg-transparent border-0 p-0"
                  on:mouseenter={() => hoveredBucket = b}
                  on:mouseleave={() => hoveredBucket = null}
                  on:click={() => hoveredBucket = b}
                  on:keydown={(e) => { if (e.key === 'Enter' || e.key === ' ') hoveredBucket = b; }}
                  aria-label="{b.label}: {val}"
                >
                  <!-- Bar Value Label (on hover or if notable) -->
                  {#if val > 0}
                    <span class="text-[8px] font-mono font-bold mb-1 opacity-0 group-hover:opacity-100 transition-opacity whitespace-nowrap {analyticsMetricTab === 'coins' ? 'text-amber-300' : (analyticsMetricTab === 'tasks' ? 'text-emerald-400' : 'text-cyan-300')}">
                      {val > 999 ? (val / 1000).toFixed(1) + 'k' : val}
                    </span>
                  {/if}

                  <!-- Bar Graphic Pillar -->
                  <div
                    class="w-full rounded-t-md transition-all duration-300 relative {isHovered ? 'brightness-125 ring-2 ring-white/40' : ''}"
                    style="height: {hPct}%; background: {analyticsMetricTab === 'coins' ? 'linear-gradient(to top, rgba(245,158,11,0.3), #f59e0b)' : (analyticsMetricTab === 'tasks' ? 'linear-gradient(to top, rgba(16,185,129,0.3), #10b981)' : 'linear-gradient(to top, rgba(0,240,255,0.3), #00f0ff)')}; box-shadow: {isHovered ? (analyticsMetricTab === 'coins' ? '0 0 12px #f59e0b' : (analyticsMetricTab === 'tasks' ? '0 0 12px #10b981' : '0 0 12px #00f0ff')) : 'none'};"
                  >
                  </div>

                  <!-- X-Axis Label -->
                  <div class="mt-1.5 text-[8px] sm:text-[9px] font-mono text-slate-400 group-hover:text-white transition-colors truncate max-w-[28px] sm:max-w-[40px] text-center">
                    {b.label}
                  </div>
                </button>
              {/each}
            {/if}
          </div>

          <!-- Tooltip / Hover Detail Strip -->
          <div class="p-2 sm:p-2.5 rounded-xl bg-cyber-void border border-slate-800 text-[10px] flex items-center justify-between flex-wrap gap-2">
            {#if hoveredBucket}
              <div class="flex items-center gap-2">
                <span class="px-2 py-0.5 rounded bg-cyan-500/20 text-cyan-300 font-bold border border-cyan-500/40">
                  📅 {hoveredBucket.label}
                </span>
                <span class="text-slate-300">
                  Yangi o'yinchilar: <strong class="text-emerald-400">+{hoveredBucket.new_users}</strong>
                </span>
                <span class="text-slate-500">|</span>
                <span class="text-slate-300">
                  Faollar: <strong class="text-cyan-400">{hoveredBucket.active_users}</strong>
                </span>
                <span class="text-slate-500">|</span>
                <span class="text-slate-300">
                  Missiyalar: <strong class="text-emerald-400">✅ {hoveredBucket.tasks !== undefined ? hoveredBucket.tasks : (hoveredBucket.active_users || 0)}</strong>
                </span>
                <span class="text-slate-500">|</span>
                <span class="text-slate-300">
                  Tanga: <strong class="text-amber-400">🪙 {hoveredBucket.coins_volume?.toLocaleString() || 0}</strong>
                </span>
              </div>
            {:else}
              <div class="text-slate-400 flex items-center gap-1.5">
                <span>💡 Aniq ko'rsatkichlarni ko'rish uchun yuqoridagi barchart ustunlari ustiga kursorni olib boring yoki bosing.</span>
              </div>
            {/if}

            <div class="text-[9px] text-slate-500 ml-auto">
              Shkala: <span class="text-slate-300 font-bold">{analyticsData.timeframe?.label}</span>
            </div>
          </div>
        </div>
      </div>

      <!-- 3. Beshta Alohida Tartiblangan Tizim Statistikasi Bo'limlari -->

      <!-- BO'LIM 1: O'YINCHILAR OQIMI VA RETENSIYA (PLAYER DYNAMICS & RETENTION) -->
      <div class="space-y-2">
        <div class="flex items-center gap-2 px-1">
          <div class="w-5 h-5 rounded-md bg-cyan-500/15 border border-cyan-500/30 flex items-center justify-center text-cyan-400 text-xs">
            👥
          </div>
          <h4 class="font-headline font-bold text-xs text-slate-200 uppercase tracking-wider">
            1. O'YINCHILAR OQIMI VA RETENSIYA DINAMIKASI
          </h4>
        </div>

        <div class="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-2">
          <!-- Tile 1: Jami Ro'yxatdan O'tganlar -->
          <div class="p-2.5 rounded-xl bg-cyber-bunker/90 border border-slate-800 hover:border-cyan-500/40 transition-all flex flex-col justify-between">
            <div class="text-[9px] text-slate-400 uppercase font-bold tracking-wider">Jami O'yinchilar</div>
            <div class="text-base sm:text-lg font-headline font-black text-slate-100 my-1">
              {(analyticsData.player_dynamics?.total_registered || 0).toLocaleString()}
            </div>
            <div class="text-[9px] text-emerald-400 flex items-center gap-1">
              <span>PUBG ID: {analyticsData.player_dynamics?.verified_players || 0}</span>
              <span class="text-slate-500">({analyticsData.player_dynamics?.verified_pct || 0}%)</span>
            </div>
          </div>

          <!-- Tile 2: Yangi Kelganlar (Inflow) -->
          <div class="p-2.5 rounded-xl bg-cyber-bunker/90 border border-slate-800 hover:border-emerald-500/40 transition-all flex flex-col justify-between">
            <div class="text-[9px] text-slate-400 uppercase font-bold tracking-wider">Yangi Kelganlar</div>
            <div class="text-base sm:text-lg font-headline font-black text-emerald-400 my-1">
              +{(analyticsData.player_dynamics?.new_players || 0).toLocaleString()}
            </div>
            <div class="text-[9px] font-bold {analyticsData.player_dynamics?.growth_pct >= 0 ? 'text-emerald-400' : 'text-rose-400'}">
              {analyticsData.player_dynamics?.growth_pct >= 0 ? '▲ +' : '▼ '}{analyticsData.player_dynamics?.growth_pct || 0}% o'sish
            </div>
          </div>

          <!-- Tile 3: Ketgan / Nofaol (Churn) -->
          <div class="p-2.5 rounded-xl bg-cyber-bunker/90 border border-slate-800 hover:border-rose-500/40 transition-all flex flex-col justify-between">
            <div class="text-[9px] text-slate-400 uppercase font-bold tracking-wider">Nofaol / Ketganlar</div>
            <div class="text-base sm:text-lg font-headline font-black text-rose-400 my-1">
              {(analyticsData.player_dynamics?.inactive_players || 0).toLocaleString()}
            </div>
            <div class="text-[9px] text-slate-400">
              Nofaollik: <strong class="text-rose-400">{analyticsData.player_dynamics?.churn_rate_pct || 0}%</strong>
            </div>
          </div>

          <!-- Tile 4: Faol O'yinchilar (DAU / WAU) -->
          <div class="p-2.5 rounded-xl bg-cyber-bunker/90 border border-slate-800 hover:border-cyan-500/40 transition-all flex flex-col justify-between">
            <div class="text-[9px] text-slate-400 uppercase font-bold tracking-wider">Faol O'yinchilar</div>
            <div class="text-base sm:text-lg font-headline font-black text-cyan-300 my-1">
              {analyticsData.player_dynamics?.wau || 0} <span class="text-[10px] text-slate-400 font-mono font-normal">WAU</span>
            </div>
            <div class="text-[9px] text-slate-400 flex items-center justify-between">
              <span>DAU: <strong class="text-white">{analyticsData.player_dynamics?.dau || 0}</strong></span>
              <span>MAU: <strong class="text-white">{analyticsData.player_dynamics?.mau || 0}</strong></span>
            </div>
          </div>

          <!-- Tile 5: Retensiya Koeffitsienti -->
          <div class="p-2.5 rounded-xl bg-cyber-bunker/90 border border-slate-800 hover:border-purple-500/40 transition-all flex flex-col justify-between">
            <div class="text-[9px] text-slate-400 uppercase font-bold tracking-wider">Retensiya Koeffitsienti</div>
            <div class="text-base sm:text-lg font-headline font-black text-purple-400 my-1">
              {analyticsData.player_dynamics?.retention_rate_pct || 0}%
            </div>
            <div class="text-[9px] text-slate-400">
              O'yinchilar saqlanishi
            </div>
          </div>

          <!-- Tile 6: VIP & Banned -->
          <div class="p-2.5 rounded-xl bg-cyber-bunker/90 border border-slate-800 hover:border-amber-500/40 transition-all flex flex-col justify-between">
            <div class="text-[9px] text-slate-400 uppercase font-bold tracking-wider">VIP O'yinchilar</div>
            <div class="text-base sm:text-lg font-headline font-black text-amber-300 my-1">
              👑 {analyticsData.player_dynamics?.vip_players || 0} <span class="text-[10px] text-slate-400 font-normal">ta</span>
            </div>
            <div class="text-[9px] text-slate-400">
              Bloklangan: <strong class="text-rose-400">{analyticsData.player_dynamics?.banned_players || 0}</strong> ta
            </div>
          </div>
        </div>
      </div>

      <!-- BO'LIM 2: TAKTIK MISSIYALAR VA VAZIFALAR STATISTIKASI -->
      <div class="space-y-2">
        <div class="flex items-center gap-2 px-1">
          <div class="w-5 h-5 rounded-md bg-cyan-500/15 border border-cyan-500/30 flex items-center justify-center text-cyan-400 text-xs">
            📋
          </div>
          <h4 class="font-headline font-bold text-xs text-slate-200 uppercase tracking-wider">
            2. TAKTIK MISSIYALAR VA VAZIFALAR STATISTIKASI
          </h4>
        </div>

        <div class="grid grid-cols-2 md:grid-cols-4 gap-2">
          <!-- Jami Vazifalar -->
          <div class="p-2.5 rounded-xl bg-cyber-bunker/90 border border-slate-800 hover:border-cyan-500/40 transition-all flex flex-col justify-between">
            <div class="text-[9px] text-slate-400 uppercase font-bold tracking-wider">Jami Vazifalar</div>
            <div class="text-base sm:text-lg font-headline font-black text-slate-100 my-1">
              {(analyticsData.tasks_analytics?.total_tasks || 0).toLocaleString()} ta
            </div>
            <div class="text-[9px] text-slate-400">
              Hozir faol: <strong class="text-cyan-400">{analyticsData.tasks_analytics?.active_tasks || 0}</strong> ta
            </div>
          </div>

          <!-- Tugallangan -->
          <div class="p-2.5 rounded-xl bg-cyber-bunker/90 border border-slate-800 hover:border-emerald-500/40 transition-all flex flex-col justify-between">
            <div class="text-[9px] text-slate-400 uppercase font-bold tracking-wider">Bajarilgan Vazifalar</div>
            <div class="text-base sm:text-lg font-headline font-black text-emerald-400 my-1">
              {(analyticsData.tasks_analytics?.completed_tasks || 0).toLocaleString()} ta
            </div>
            <div class="text-[9px] text-emerald-400">
              Muvaffaqiyat: <strong class="text-white">{analyticsData.tasks_analytics?.completion_rate_pct || 0}%</strong>
            </div>
          </div>

          <!-- Pending Review -->
          <div class="p-2.5 rounded-xl bg-cyber-bunker/90 border {analyticsData.tasks_analytics?.pending_tasks > 0 ? 'border-cyan-500 shadow-neon-cyan bg-cyan-950/20' : 'border-slate-800 hover:border-cyan-500/40'} transition-all flex flex-col justify-between">
            <div class="text-[9px] text-slate-400 uppercase font-bold tracking-wider">Ko'rib Chiqilmoqda</div>
            <div class="text-base sm:text-lg font-headline font-black text-cyan-300 my-1">
              {analyticsData.tasks_analytics?.pending_tasks || 0} ta
            </div>
            <div class="text-[9px] text-slate-400">
              {analyticsData.tasks_analytics?.pending_tasks > 0 ? "Tekshirish kutilmoqda" : "Barchasi ko'rib chiqilgan"}
            </div>
          </div>

          <!-- Tezkor O'tish -->
          <div class="p-2.5 rounded-xl bg-cyber-bunker/90 border border-slate-800 hover:border-slate-700 transition-all flex flex-col justify-between">
            <div class="text-[9px] text-slate-400 uppercase font-bold tracking-wider">Vazifalar Paneli</div>
            <button
              type="button"
              on:click={() => activeAdminTab.set('tasks')}
              class="w-full mt-1 py-1.5 rounded-lg bg-cyan-500/20 hover:bg-cyan-500/30 text-cyan-300 border border-cyan-500/40 text-[10px] font-headline font-bold transition-all text-center"
            >
              Missiyalarni Boshqarish ➔
            </button>
            <div class="text-[9px] text-slate-500 mt-1">
              Tahrirlash va yangi qo'shish
            </div>
          </div>
        </div>
      </div>

      <!-- BO'LIM 3: TANGA (COIN) VA IQTISODIYOT BALANSI -->
      <div class="space-y-2">
        <div class="flex items-center gap-2 px-1">
          <div class="w-5 h-5 rounded-md bg-amber-500/15 border border-amber-500/30 flex items-center justify-center text-amber-400 text-xs">
            🪙
          </div>
          <h4 class="font-headline font-bold text-xs text-slate-200 uppercase tracking-wider">
            3. TANGA (COIN) VA IQTISODIYOT BALANSI
          </h4>
        </div>

        <div class="grid grid-cols-2 md:grid-cols-4 gap-2">
          <!-- Aylanmadagi Tanga -->
          <div class="p-2.5 rounded-xl bg-cyber-bunker/90 border border-slate-800 hover:border-amber-500/40 transition-all flex flex-col justify-between">
            <div class="text-[9px] text-slate-400 uppercase font-bold tracking-wider">Aylanmadagi FX Tanga</div>
            <div class="text-base sm:text-lg font-headline font-black text-amber-300 my-1">
              🪙 {(analyticsData.economy_analytics?.total_circulating_coins || 0).toLocaleString()}
            </div>
            <div class="text-[9px] text-slate-400">
              O'rtacha: <strong class="text-amber-200">{(analyticsData.economy_analytics?.avg_coins_per_player || 0).toLocaleString()}</strong>
            </div>
          </div>

          <!-- Eng Boy O'yinchi -->
          <div class="p-2.5 rounded-xl bg-cyber-bunker/90 border border-slate-800 hover:border-amber-500/40 transition-all flex flex-col justify-between">
            <div class="text-[9px] text-slate-400 uppercase font-bold tracking-wider">Eng Boy O'yinchi Balansi</div>
            <div class="text-base sm:text-lg font-headline font-black text-amber-400 my-1">
              🪙 {(analyticsData.economy_analytics?.max_coins_player || 0).toLocaleString()}
            </div>
            <div class="text-[9px] text-slate-400">
              Maksimal jamg'arma
            </div>
          </div>

          <!-- Bonus Spinlar -->
          <div class="p-2.5 rounded-xl bg-cyber-bunker/90 border border-slate-800 hover:border-purple-500/40 transition-all flex flex-col justify-between">
            <div class="text-[9px] text-slate-400 uppercase font-bold tracking-wider">Baraban Spinlari Pool</div>
            <div class="text-base sm:text-lg font-headline font-black text-purple-300 my-1">
              🎰 {(analyticsData.economy_analytics?.total_spins_pool || 0).toLocaleString()} ta
            </div>
            <div class="text-[9px] text-slate-400">
              Aylanmadagi bonus spinlar
            </div>
          </div>

          <!-- Kunlik Tapping & Energiya -->
          <div class="p-2.5 rounded-xl bg-cyber-bunker/90 border border-slate-800 hover:border-cyan-500/40 transition-all flex flex-col justify-between">
            <div class="text-[9px] text-slate-400 uppercase font-bold tracking-wider">Tapping Hajmi</div>
            <div class="text-base sm:text-lg font-headline font-black text-cyan-300 my-1">
              ⚡ {(analyticsData.economy_analytics?.daily_taps_volume || 0).toLocaleString()} tap
            </div>
            <div class="text-[9px] text-slate-400">
              Energiya: <strong class="text-cyan-400">{(analyticsData.economy_analytics?.total_energy_pool || 0).toLocaleString()}</strong> EP
            </div>
          </div>
        </div>
      </div>

      <!-- BO'LIM 4: KARTALAR VA VAULT KOLLEKSIYASI STATISTIKASI -->
      <div class="space-y-2">
        <div class="flex items-center gap-2 px-1">
          <div class="w-5 h-5 rounded-md bg-purple-500/15 border border-purple-500/30 flex items-center justify-center text-purple-400 text-xs">
            🃏
          </div>
          <h4 class="font-headline font-bold text-xs text-slate-200 uppercase tracking-wider">
            4. KARTALAR VA VAULT KOLLEKSIYASI STATISTIKASI
          </h4>
        </div>

        <div class="grid grid-cols-2 md:grid-cols-4 gap-2">
          <!-- Jami Ochilgan Kartalar -->
          <div class="p-2.5 rounded-xl bg-cyber-bunker/90 border border-slate-800 hover:border-purple-500/40 transition-all flex flex-col justify-between">
            <div class="text-[9px] text-slate-400 uppercase font-bold tracking-wider">Jami Ochilgan Kartalar</div>
            <div class="text-base sm:text-lg font-headline font-black text-purple-300 my-1">
              {(analyticsData.cards_analytics?.total_unlocked_cards || 0).toLocaleString()} ta
            </div>
            <div class="text-[9px] text-slate-400">
              Egalari: <strong class="text-white">{analyticsData.cards_analytics?.users_with_cards || 0}</strong> o'yinchi
            </div>
          </div>

          <!-- Gold Karta #20 Egalari -->
          <div class="p-2.5 rounded-xl bg-cyber-bunker/90 border border-amber-500/40 hover:border-amber-400 transition-all flex flex-col justify-between shadow-[0_0_12px_rgba(250,204,21,0.15)]">
            <div class="text-[9px] text-amber-400 uppercase font-bold tracking-wider">Gold Karta #20 (Jackpot)</div>
            <div class="text-base sm:text-lg font-headline font-black text-amber-300 my-1 flex items-center gap-1.5">
              <span>👑 {analyticsData.cards_analytics?.gold_cards_found || 0}</span>
              <span class="text-xs text-amber-400 font-normal">o'yinchida</span>
            </div>
            <div class="text-[9px] text-amber-300/80">
              Shadow AHR1 (Gold Jackpot)
            </div>
          </div>

          <!-- Mifik & Epik Kartalar -->
          <div class="p-2.5 rounded-xl bg-cyber-bunker/90 border border-slate-800 hover:border-purple-500/40 transition-all flex flex-col justify-between">
            <div class="text-[9px] text-slate-400 uppercase font-bold tracking-wider">Mifik & Epik Kartalar</div>
            <div class="text-base sm:text-lg font-headline font-black text-slate-100 my-1 flex items-center gap-2">
              <span class="text-purple-400">🟣 {analyticsData.cards_analytics?.mythic_cards_found || 0}</span>
              <span class="text-slate-600">/</span>
              <span class="text-rose-400">🔴 {analyticsData.cards_analytics?.epic_cards_found || 0}</span>
            </div>
            <div class="text-[9px] text-slate-400">
              Yuqori kamyoblikdagi kartalar
            </div>
          </div>

          <!-- O'rtacha Karta Darajasi -->
          <div class="p-2.5 rounded-xl bg-cyber-bunker/90 border border-slate-800 hover:border-slate-700 transition-all flex flex-col justify-between">
            <div class="text-[9px] text-slate-400 uppercase font-bold tracking-wider">O'rtacha Kolleksiya</div>
            <div class="text-base sm:text-lg font-headline font-black text-slate-200 my-1">
              {analyticsData.cards_analytics?.avg_cards_per_player || 0} <span class="text-xs text-slate-500 font-normal">/ 25 ta</span>
            </div>
            <div class="text-[9px] text-slate-400">
              O'rtacha ochilgan kartalar
            </div>
          </div>
        </div>
      </div>

      <!-- BO'LIM 5: TEXNIK TELEMETRIYA VA ISHONCHLILIK -->
      <div class="space-y-2">
        <div class="flex items-center gap-2 px-1">
          <div class="w-5 h-5 rounded-md bg-emerald-500/15 border border-emerald-500/30 flex items-center justify-center text-emerald-400 text-xs">
            ⚙️
          </div>
          <h4 class="font-headline font-bold text-xs text-slate-200 uppercase tracking-wider">
            5. TEXNIK TELEMETRIYA VA SERVER ISHONCHLILIGI
          </h4>
        </div>

        <div class="grid grid-cols-2 md:grid-cols-4 gap-2">
          <!-- Server Uptime -->
          <div class="p-2.5 rounded-xl bg-cyber-bunker/90 border border-slate-800 hover:border-emerald-500/40 transition-all flex flex-col justify-between">
            <div class="text-[9px] text-slate-400 uppercase font-bold tracking-wider">Server Uptime</div>
            <div class="text-sm sm:text-base font-headline font-bold text-emerald-400 my-1 truncate">
              ⏱️ {analyticsData.system_health?.uptime_formatted || 'Online'}
            </div>
            <div class="text-[9px] text-slate-400">
              Uzluksiz server faoliyati
            </div>
          </div>

          <!-- DB Latency -->
          <div class="p-2.5 rounded-xl bg-cyber-bunker/90 border border-slate-800 hover:border-cyan-500/40 transition-all flex flex-col justify-between">
            <div class="text-[9px] text-slate-400 uppercase font-bold tracking-wider">DB Kechikishi (Ping)</div>
            <div class="text-base sm:text-lg font-headline font-black {analyticsData.system_health?.db_latency_ms < 100 ? 'text-emerald-400' : 'text-amber-400'} my-1">
              {analyticsData.system_health?.db_latency_ms || 18} ms
            </div>
            <div class="text-[9px] text-slate-400">
              Ma'lumotlar bazasi so'rov vaqti
            </div>
          </div>

          <!-- Sweeper Auto-Guard -->
          <div class="p-2.5 rounded-xl bg-cyber-bunker/90 border border-slate-800 hover:border-slate-700 transition-all flex flex-col justify-between">
            <div class="text-[9px] text-slate-400 uppercase font-bold tracking-wider">15-Daqiqalik Auto-Guard</div>
            <div class="text-base sm:text-lg font-headline font-bold text-rose-400 my-1 truncate">
              🛡️ FAOL
            </div>
            <div class="text-[9px] text-slate-500">
              Kesh va seanslarni tozalash auto-guard
            </div>
          </div>

          <!-- Tizim Salomatligi -->
          <div class="p-2.5 rounded-xl bg-cyber-bunker/90 border border-slate-800 hover:border-emerald-500/40 transition-all flex flex-col justify-between">
            <div class="text-[9px] text-slate-400 uppercase font-bold tracking-wider">Tizim Salomatligi</div>
            <div class="text-base sm:text-lg font-headline font-black text-emerald-400 my-1">
              ONLINE 100%
            </div>
            <div class="text-[9px] text-slate-400">
              REST API & SSE kanallari
            </div>
          </div>
        </div>
      </div>
    </div>

  <!-- ======================================================== -->
  <!-- 5. ACTIVE MODULE VIEW: SLIDESHOW BANNERLAR               -->
  <!-- ======================================================== -->
  {:else if activeSubTab === 'slideshow' && (!$isSubAdmin || hasPermission('can_manage_slideshow'))}
    <div class="space-y-2.5 font-mono">
      <!-- Top Action Bar -->
      <div class="p-2.5 rounded-xl bg-cyber-bunker/90 border border-rose-500/20 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-2 shadow-sm">
        <div>
          <h3 class="font-headline font-black text-xs sm:text-sm tracking-wider text-slate-100 flex items-center gap-1.5">
            <AdminIcon name="widgets" size={14} color="#f43f5e" />
            <span>SLIDESHOW BANNERLAR ({slides.length})</span>
          </h3>
          <p class="text-[10px] text-slate-400 mt-0.5">
            Mini App bosh sahifasidagi slayd va videolarni to'liq boshqarish.
          </p>
        </div>

        <div class="flex items-center gap-1.5 flex-shrink-0 w-full sm:w-auto justify-end">
          <button
            type="button"
            on:click={openAddSlideModal}
            class="px-2.5 py-1.5 rounded-lg bg-rose-600 hover:bg-rose-500 text-white text-[10px] font-headline font-black flex items-center gap-1 shadow-neon-red transition-all active:scale-95"
          >
            <AdminIcon name="add" size={12} color="#fff" />
            <span>+ Slayd Qo'shish</span>
          </button>
          <button
            type="button"
            on:click={saveSlideshow}
            disabled={isSavingSlides}
            class="px-2.5 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 text-[10px] border border-slate-700 transition-colors"
          >
            {#if isSavingSlides} Saqlanmoqda... {:else} Saqlash {/if}
          </button>
        </div>
      </div>

      <!-- Slides Presentation Cards Grid -->
      <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-2.5">
        {#each slides as slide, idx}
          {@const isHighlighted = highlightedSlideId === slide.id}
          {@const isVideo = slide.media_type === 'video' || (slide.image_url && slide.image_url.match(/\.(mp4|webm|mov|m4v)$/i))}
          <div class="rounded-xl transition-all relative overflow-hidden flex flex-col justify-between {isHighlighted ? 'ring-2 ring-rose-500 border-2 border-rose-500 shadow-neon-red scale-[1.01] bg-cyber-bunker' : 'border border-rose-500/20 bg-cyber-bunker/90 hover:border-rose-500/40'}">
            <!-- Card Header -->
            <div class="p-2 border-b border-slate-800/80 flex items-center justify-between gap-1.5">
              <div class="flex items-center gap-1.5">
                <span class="px-1.5 py-0.2 rounded text-[9px] font-mono font-bold {isHighlighted ? 'bg-rose-600 text-white' : 'bg-slate-800 text-slate-300'}">
                  SLAYD #{idx + 1}
                </span>
                {#if slide.is_active}
                  <span class="px-1.5 py-0.2 rounded text-[9px] font-mono font-bold bg-emerald-500/20 text-emerald-400 border border-emerald-500/30">
                    FAOL
                  </span>
                {:else}
                  <span class="px-1.5 py-0.2 rounded text-[9px] font-mono font-bold bg-slate-800 text-slate-500">
                    NOFAOL
                  </span>
                {/if}
              </div>

              <!-- Card Action Buttons -->
              <div class="flex items-center gap-1">
                <button
                  type="button"
                  on:click={() => openEditSlideModal(idx)}
                  class="px-2 py-0.5 rounded-lg bg-rose-500/15 hover:bg-rose-500/30 text-rose-300 text-[10px] font-mono font-bold border border-rose-500/30 flex items-center gap-1 transition-all active:scale-95"
                  title="Slaydni tahrirlash"
                >
                  <span>✏️</span>
                  <span>Tahrirlash</span>
                </button>
                <button
                  type="button"
                  on:click={() => removeSlide(idx)}
                  class="p-1 rounded-lg text-rose-400 hover:text-rose-300 hover:bg-rose-500/10 text-xs font-mono transition-colors"
                  title="O'chirish"
                >
                  <AdminIcon name="delete" size={13} color="#f43f5e" />
                </button>
              </div>
            </div>

            <!-- Media Preview Thumbnail (Image or Video) -->
            <div class="relative w-full h-32 bg-black/60 overflow-hidden group">
              {#if isVideo}
                <video
                  src={slide.video_url || slide.image_url}
                  autoplay
                  loop
                  muted
                  playsinline
                  class="w-full h-full object-cover pointer-events-none"
                ></video>
                <div class="absolute top-2 left-2 px-1.5 py-0.2 rounded bg-black/75 backdrop-blur-sm border border-purple-500/40 text-[8px] font-mono text-purple-300 font-bold flex items-center gap-1">
                  <span>🎥 Qisqa Video</span>
                  <span>({slide.video_duration || 10}s)</span>
                </div>
              {:else if slide.image_url}
                <img
                  src={slide.image_url}
                  alt={slide.title}
                  class="w-full h-full object-cover transition-transform duration-500 group-hover:scale-105"
                  loading="lazy"
                />
                <div class="absolute top-2 left-2 px-1.5 py-0.2 rounded bg-black/75 backdrop-blur-sm border border-slate-700 text-[8px] font-mono text-slate-300 font-bold flex items-center gap-1">
                  <span>🖼️ Rasm</span>
                </div>
              {:else}
                <div class="w-full h-full flex items-center justify-center text-[10px] font-mono text-slate-500">
                  Media fayl yo'q
                </div>
              {/if}

              <div class="absolute inset-0 bg-gradient-to-t from-cyber-bunker via-transparent to-transparent pointer-events-none"></div>
            </div>

            <!-- Card Content Body -->
            <div class="p-2.5 space-y-1.5 font-mono text-xs flex-1">
              <div class="flex items-center justify-between gap-1.5">
                <span class="px-1.5 py-0.2 rounded text-[9px] font-bold bg-amber-500/20 text-amber-300 border border-amber-500/30 truncate max-w-[120px]">
                  {slide.badge || 'TURNIR'}
                </span>
                <span class="px-1.5 py-0.2 rounded text-[9px] font-bold bg-emerald-500/20 text-emerald-300 border border-emerald-500/30 truncate max-w-[120px]">
                  {slide.reward_text || 'MUKOFOT'}
                </span>
              </div>

              <h4 class="font-headline font-black text-xs text-slate-100 tracking-wide line-clamp-1">
                {slide.title}
              </h4>

              <p class="text-[10px] text-slate-400 line-clamp-2 leading-relaxed font-sans">
                {slide.description || "Tavsif kiritilmagan."}
              </p>

              <div class="pt-1 border-t border-slate-800/80 flex items-center justify-between text-[9px] text-slate-500">
                <span>Tugma: <b class="text-slate-300">{slide.button_text || "JANGGA O'TISH ➔"}</b></span>
                <span class="text-rose-400 font-bold">Faol ✅</span>
              </div>
            </div>
          </div>
        {/each}
      </div>
    </div>

    <!-- Slideshow Add/Edit Modal Popup -->
    {#if isSlideModalOpen}
      <div class="fixed inset-0 z-50 flex items-center justify-center p-3 sm:p-4 bg-black/85 backdrop-blur-md overflow-y-auto">
        <div class="max-w-lg w-full bg-cyber-bunker border-2 border-rose-500/70 rounded-2xl shadow-neon-red p-3.5 sm:p-4 space-y-3 my-auto relative animate-in fade-in zoom-in-95 duration-200">
          <!-- Modal Header -->
          <div class="flex items-center justify-between border-b border-rose-500/20 pb-2">
            <div>
              <h3 class="font-headline font-black text-xs sm:text-sm text-slate-100 flex items-center gap-1.5">
                <span>✏️</span>
                <span>{editingSlideIndex === -1 ? "YANGI SLAYD QO'SHISH" : `SLAYDNI TAHRIRLASH #${editingSlideIndex + 1}`}</span>
              </h3>
              <p class="text-[10px] font-mono text-slate-400 mt-0.5">
                Mini App ilovasidagi slayd bannerini sozlash.
              </p>
            </div>
            <button
              type="button"
              on:click={closeSlideModal}
              class="w-7 h-7 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-400 hover:text-white flex items-center justify-center transition-colors"
              aria-label="Yopish"
            >
              <AdminIcon name="close" size={14} />
            </button>
          </div>

          <!-- Modal Body Form -->
          <div class="space-y-2.5 font-mono text-xs max-h-[70vh] overflow-y-auto pr-1">
            <!-- Media Type & Upload Section -->
            <div class="p-2.5 rounded-xl bg-cyber-void border border-slate-700 space-y-2">
              <div class="flex items-center justify-between">
                <span class="text-[10px] font-bold text-slate-300">MEDIA TURI:</span>
                <div class="flex items-center gap-1 bg-slate-800 p-0.5 rounded-lg border border-slate-700">
                  <button
                    type="button"
                    on:click={() => slideForm.media_type = 'image'}
                    class="px-2 py-0.5 rounded text-[10px] transition-colors {slideForm.media_type === 'image' ? 'bg-rose-600 text-white font-bold' : 'text-slate-400 hover:text-white'}"
                  >
                    🖼️ Rasm
                  </button>
                  <button
                    type="button"
                    on:click={() => slideForm.media_type = 'video'}
                    class="px-2 py-0.5 rounded text-[10px] transition-colors {slideForm.media_type === 'video' ? 'bg-rose-600 text-white font-bold' : 'text-slate-400 hover:text-white'}"
                  >
                    🎥 Video
                  </button>
                </div>
              </div>

              {#if slideForm.media_type === 'video'}
                <div class="flex items-center justify-between gap-2 p-1.5 bg-slate-800/60 rounded-lg border border-purple-500/30">
                  <label for="slide-modal-duration" class="text-[10px] text-purple-300 font-bold">
                    VIDEO DAVOMIYLIGI (S):
                  </label>
                  <input
                    id="slide-modal-duration"
                    type="number"
                    min="3"
                    max="60"
                    bind:value={slideForm.video_duration}
                    class="w-16 px-2 py-0.5 bg-cyber-void border border-purple-500/50 rounded text-center text-xs font-bold text-purple-300"
                  />
                </div>
              {/if}

              <!-- Upload Button -->
              <div>
                <span class="block text-[10px] text-slate-400 mb-1">QURILMADAN YUKLASH:</span>
                <input
                  type="file"
                  bind:this={fileInputElement}
                  on:change={handleFileUpload}
                  accept="image/*,video/mp4,video/webm,video/mov"
                  class="hidden"
                />
                <button
                  type="button"
                  on:click={() => fileInputElement?.click()}
                  disabled={isUploadingMedia}
                  class="w-full py-2 px-3 rounded-xl border-2 border-dashed border-rose-500/40 hover:border-rose-500 bg-cyber-void hover:bg-slate-900 text-slate-300 flex flex-col items-center justify-center gap-0.5 transition-all cursor-pointer group"
                >
                  <div class="flex items-center gap-1.5 font-bold text-rose-400 text-[10px]">
                    <span>📁</span>
                    <span>Qurilmadan faylni tanlang</span>
                  </div>
                  <span class="text-[9px] text-slate-500">
                    PNG, JPG, WEBP yoki MP4 (max 30MB)
                  </span>
                </button>

                {#if mediaUploadProgress}
                  <div class="mt-1 text-[10px] {mediaUploadProgress.includes('muvaffaqiyatli') ? 'text-emerald-400' : 'text-rose-400'} flex items-center gap-1">
                    {#if isUploadingMedia}
                      <span class="animate-spin">⏳</span>
                    {/if}
                    <span>{mediaUploadProgress}</span>
                  </div>
                {/if}
              </div>

              <!-- Media URL Input -->
              <div>
                <label for="slide-modal-url" class="block text-[10px] text-slate-400 mb-0.5">
                  {slideForm.media_type === 'video' ? 'YOKI VIDEO URL (.mp4/.webm):' : 'YOKI RASM URL:'}
                </label>
                <input
                  id="slide-modal-url"
                  type="text"
                  bind:value={slideForm.image_url}
                  placeholder={slideForm.media_type === 'video' ? 'https://example.com/video.mp4' : 'https://images.unsplash.com/...'}
                  class="w-full px-2 py-1 bg-cyber-void border border-slate-700 rounded-lg text-xs text-slate-200 focus:border-rose-500 focus:outline-none"
                />
              </div>

              <!-- Preview -->
              {#if slideForm.image_url}
                <div class="pt-1.5 border-t border-slate-800">
                  <span class="block text-[10px] text-slate-400 mb-1">OLDINDAN KO'RISH:</span>
                  <div class="w-full h-32 rounded-xl overflow-hidden bg-black/80 border border-slate-700 relative">
                    {#if slideForm.media_type === 'video' || slideForm.image_url.match(/\.(mp4|webm|mov)$/i)}
                      <video
                        src={slideForm.video_url || slideForm.image_url}
                        autoplay
                        loop
                        muted
                        playsinline
                        class="w-full h-full object-cover"
                      ></video>
                    {:else}
                      <img
                        src={slideForm.image_url}
                        alt="Preview"
                        class="w-full h-full object-cover"
                      />
                    {/if}
                  </div>
                </div>
              {/if}
            </div>

            <!-- Text Details -->
            <div>
              <label for="slide-modal-title" class="block text-[10px] text-slate-400 mb-0.5">SARLAVHA *</label>
              <input
                id="slide-modal-title"
                type="text"
                bind:value={slideForm.title}
                placeholder="3D Oltin Tanga & Daromad"
                class="w-full px-2 py-1 bg-cyber-void border border-slate-700 rounded-lg text-xs text-slate-100 font-bold focus:border-rose-500 focus:outline-none"
                required
              />
            </div>

            <div class="grid grid-cols-2 gap-2">
              <div>
                <label for="slide-modal-badge" class="block text-[10px] text-slate-400 mb-0.5">BADGE YORLIQ</label>
                <input
                  id="slide-modal-badge"
                  type="text"
                  bind:value={slideForm.badge}
                  placeholder="TAP-TO-EARN // 60 FPS"
                  class="w-full px-2 py-1 bg-cyber-void border border-slate-700 rounded-lg text-xs text-amber-400 font-bold focus:border-amber-400 focus:outline-none"
                />
              </div>
              <div>
                <label for="slide-modal-reward" class="block text-[10px] text-slate-400 mb-0.5">MUKOFOT MATNI</label>
                <input
                  id="slide-modal-reward"
                  type="text"
                  bind:value={slideForm.reward_text}
                  placeholder="KUNLIK 4,000 TAP"
                  class="w-full px-2 py-1 bg-cyber-void border border-slate-700 rounded-lg text-xs text-emerald-400 font-bold focus:border-emerald-400 focus:outline-none"
                />
              </div>
            </div>

            <div>
              <label for="slide-modal-desc" class="block text-[10px] text-slate-400 mb-0.5">TAVSIF</label>
              <textarea
                id="slide-modal-desc"
                rows="2"
                bind:value={slideForm.description}
                placeholder="Aylanuvchi 3D tangani bosing, energiyangizni to'ldiring va hisobingizdagi balansni oshiring!"
                class="w-full px-2 py-1 bg-cyber-void border border-slate-700 rounded-lg text-xs text-slate-200 focus:border-rose-500 focus:outline-none"
              ></textarea>
            </div>

            <div class="grid grid-cols-2 gap-2">
              <div>
                <label for="slide-modal-btn" class="block text-[10px] text-slate-400 mb-0.5">TUGMA MATNI</label>
                <input
                  id="slide-modal-btn"
                  type="text"
                  bind:value={slideForm.button_text}
                  placeholder="TANGA BOSISH"
                  class="w-full px-2 py-1 bg-cyber-void border border-slate-700 rounded-lg text-xs text-slate-200 focus:border-rose-500 focus:outline-none"
                />
              </div>
              <div>
                <label for="slide-modal-action" class="block text-[10px] text-slate-400 mb-0.5">TUGMA HARAKATI</label>
                <select
                  id="slide-modal-action"
                  bind:value={slideForm.button_action}
                  class="w-full px-2 py-1 bg-cyber-void border border-slate-700 rounded-lg text-xs text-cyan-400 font-bold focus:border-cyan-400 focus:outline-none"
                >
                  <option value="tap">🪙 3D Tanga (Tap-to-Earn)</option>
                  <option value="cards">🎴 25 PUBG Kartalari (Gacha)</option>
                  <option value="tasks">✅ Taktik Missiyalar</option>
                  <option value="wheel">🎲 Omad Barabani</option>
                  <option value="ranks">🏆 Reyting Jadvali</option>
                  <option value="rules">📜 Tizim Qoidalari</option>
                </select>
              </div>
            </div>

            <div class="pt-1 border-t border-slate-800 flex items-center justify-between">
              <label for="slide-modal-active" class="flex items-center gap-1.5 cursor-pointer">
                <input
                  id="slide-modal-active"
                  type="checkbox"
                  bind:checked={slideForm.is_active}
                  class="accent-rose-500 w-3.5 h-3.5 rounded"
                />
                <span class="text-[10px] text-slate-200 font-bold">Ushbu slayd ilovada faol bo'lsin</span>
              </label>
            </div>
          </div>

          <!-- Modal Footer Actions -->
          <div class="flex items-center justify-end gap-1.5 pt-2 border-t border-slate-800">
            <button
              type="button"
              on:click={closeSlideModal}
              class="px-2.5 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 font-mono text-xs transition-colors"
            >
              Bekor Qilish
            </button>
            <button
              type="button"
              on:click={handleSaveSlideModal}
              class="px-3.5 py-1.5 rounded-lg bg-rose-600 hover:bg-rose-500 text-white font-headline font-black text-xs shadow-neon-red transition-transform active:scale-95"
            >
              💾 Saqlash
            </button>
          </div>
        </div>
      </div>
    {/if}

  <!-- ======================================================== -->
  <!-- 6. ACTIVE MODULE VIEW: TIZIM QONUN-QOIDALARI              -->
  <!-- ======================================================== -->
  {:else if activeSubTab === 'rules' && (!$isSubAdmin || hasPermission('can_manage_rules'))}
    <div class="p-3 rounded-xl bg-cyber-bunker/90 border border-rose-500/20 space-y-2.5 font-mono shadow-sm">
      <div class="flex items-center justify-between">
        <h3 class="font-headline font-bold text-xs sm:text-sm tracking-wider text-slate-100 flex items-center gap-1.5">
          <AdminIcon name="gavel" size={14} color="#f43f5e" />
          <span>TIZIM QONUN-QOIDALARI (3 TILDA)</span>
        </h3>
        <button
          type="button"
          on:click={saveRules}
          disabled={isSavingRules}
          class="px-3 py-1.5 rounded-lg bg-rose-600 hover:bg-rose-500 text-white text-[10px] font-headline font-black shadow-neon-red transition-all active:scale-95"
        >
          {#if isSavingRules} Saqlanmoqda... {:else} Saqlash {/if}
        </button>
      </div>

      <div class="space-y-2.5">
        <div>
          <label for="rules-uz-text" class="block text-[10px] font-mono text-rose-400 font-bold mb-1">🇺🇿 O'ZBEKCHA QOIDALAR</label>
          <textarea id="rules-uz-text" rows="4" bind:value={rules.rules_uz} class="w-full p-2 bg-cyber-void border border-slate-700 rounded-lg text-xs font-mono text-slate-200 focus:border-rose-500 focus:outline-none"></textarea>
        </div>
        <div>
          <label for="rules-ru-text" class="block text-[10px] font-mono text-rose-400 font-bold mb-1">🇷🇺 РУССКИЙ РЕГЛАМЕНТ</label>
          <textarea id="rules-ru-text" rows="4" bind:value={rules.rules_ru} class="w-full p-2 bg-cyber-void border border-slate-700 rounded-lg text-xs font-mono text-slate-200 focus:border-rose-500 focus:outline-none"></textarea>
        </div>
        <div>
          <label for="rules-en-text" class="block text-[10px] font-mono text-rose-400 font-bold mb-1">🇬🇧 ENGLISH RULES</label>
          <textarea id="rules-en-text" rows="4" bind:value={rules.rules_en} class="w-full p-2 bg-cyber-void border border-slate-700 rounded-lg text-xs font-mono text-slate-200 focus:border-rose-500 focus:outline-none"></textarea>
        </div>
      </div>
    </div>

  <!-- ======================================================== -->
  <!-- 7. ACTIVE MODULE VIEW: ONBOARDING SAVOLLARI              -->
  <!-- ======================================================== -->
  {:else if activeSubTab === 'onboarding' && (!$isSubAdmin || hasPermission('can_manage_onboarding'))}
    <div class="p-3 rounded-xl bg-cyber-bunker/90 border border-rose-500/20 space-y-2.5 font-mono shadow-sm">
      <!-- Section Header -->
      <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-2 border-b border-slate-800">
        <div>
          <div class="flex items-center gap-1.5 flex-wrap">
            <h3 class="font-headline font-bold text-xs sm:text-sm tracking-wider text-slate-100 flex items-center gap-1.5">
              <AdminIcon name="sliders" size={14} color="#f43f5e" />
              <span>ONBOARDING SAVOLLARI ({onboardingQuestions.length || 5})</span>
            </h3>
            {#if isOnboardingLocked}
              <span class="px-1.5 py-0.2 rounded bg-amber-500/10 text-amber-400 border border-amber-500/30 text-[9px] font-mono font-bold">
                🔒 QULFLANGAN
              </span>
            {:else}
              <span class="px-1.5 py-0.2 rounded bg-rose-500/15 text-rose-400 border border-rose-500/30 text-[9px] font-mono font-bold animate-pulse">
                ✏️ TAHRIRLASH REJIMI
              </span>
            {/if}
          </div>
          <p class="text-[9px] font-mono text-slate-400 mt-0.5">
            Yangi o'yinchilar Mini App ga birinchi kirganda beriladigan anketa savollari
          </p>
        </div>

        <div class="flex items-center gap-1.5 flex-wrap">
          {#if isOnboardingLocked}
            <button
              type="button"
              on:click={startEditingOnboarding}
              class="px-2.5 py-1.5 rounded-lg bg-rose-600 hover:bg-rose-500 text-white text-[10px] font-headline font-black transition-all active:scale-95 shadow-neon-red flex items-center gap-1 cursor-pointer"
            >
              <span>✏️ Tahrirlash</span>
            </button>
          {:else}
            <button
              type="button"
              on:click={addNewQuestion}
              class="px-2.5 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-rose-300 text-[10px] font-headline font-bold border border-slate-700 transition-all active:scale-95 flex items-center gap-1 cursor-pointer"
            >
              <span>➕ Yangi Savol</span>
            </button>
            <button
              type="button"
              on:click={saveOnboarding}
              disabled={isSavingQuestions}
              class="px-2.5 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-[10px] font-headline font-black transition-all active:scale-95 flex items-center gap-1 cursor-pointer disabled:opacity-50"
            >
              {#if isSavingQuestions}
                <span class="w-2.5 h-2.5 border-2 border-white border-t-transparent rounded-full animate-spin"></span>
                <span>Saqlanmoqda...</span>
              {:else}
                <span>💾 Saqlash & Bloklash</span>
              {/if}
            </button>
            <button
              type="button"
              on:click={cancelEditingOnboarding}
              class="px-2 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 text-[10px] font-mono font-bold transition-all cursor-pointer"
            >
              Bekor qilish
            </button>
          {/if}
        </div>
      </div>

      <!-- Question Cards List -->
      <div class="space-y-2">
        {#if onboardingQuestions.length === 0}
          <div class="text-center py-5 text-slate-500 font-mono text-xs">
            Hozircha savollar mavjud emas.
          </div>
        {/if}

        {#each onboardingQuestions as q, idx}
          {#if isOnboardingLocked}
            <!-- LOCKED (Read-Only) VIEW CARD -->
            <div class="p-2.5 rounded-xl bg-cyber-void border border-slate-800 hover:border-slate-700 transition-colors space-y-1.5">
              <div class="flex items-center justify-between">
                <div class="flex items-center gap-2">
                  <span class="w-5 h-5 rounded bg-rose-500/20 text-rose-400 border border-rose-500/40 text-[10px] font-bold flex items-center justify-center">
                    #{idx + 1}
                  </span>
                  <span class="font-headline text-xs font-bold text-white">
                    {q.title}
                  </span>
                </div>
                <span class="text-[9px] font-mono px-1.5 py-0.5 rounded bg-slate-800/80 text-slate-400 border border-slate-700/60">
                  {q.field_name}
                </span>
              </div>

              {#if q.description}
                <p class="text-[10px] font-mono text-slate-400 pl-7">
                  {q.description}
                </p>
              {/if}

              {#if q.options && q.options.length > 0}
                <div class="pl-7 pt-1 flex items-center gap-1.5 flex-wrap">
                  {#each q.options as opt}
                    <span class="px-2 py-0.5 rounded bg-slate-900 border border-slate-800 text-[9.5px] font-mono text-slate-300">
                      {opt.label}
                    </span>
                  {/each}
                </div>
              {:else}
                <div class="pl-7 text-[9px] font-mono text-slate-500 italic">
                  Erkin matn kiritish (input)
                </div>
              {/if}
            </div>
          {:else}
            <!-- EDITABLE VIEW CARD -->
            <div class="p-3 rounded-xl bg-cyber-void border border-rose-500/40 space-y-2 relative shadow-md">
              <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-1.5 border-b border-slate-800">
                <div class="flex items-center gap-2">
                  <span class="w-5 h-5 rounded bg-rose-600 text-white text-[10px] font-headline font-bold flex items-center justify-center">
                    #{idx + 1}
                  </span>
                  <div class="flex items-center gap-1.5 text-xs font-mono">
                    <span class="text-slate-400 font-bold">Field:</span>
                    <input
                      type="text"
                      bind:value={q.field_name}
                      placeholder="masalan: pubg_id"
                      class="px-1.5 py-0.5 bg-slate-900 border border-slate-700 rounded text-xs font-mono text-rose-400 font-bold focus:border-rose-500 focus:outline-none"
                    />
                  </div>
                </div>

                <button
                  type="button"
                  on:click={() => removeQuestion(idx)}
                  class="px-2 py-0.5 rounded-lg bg-red-500/10 hover:bg-red-500/20 text-red-400 border border-red-500/30 text-[9px] font-mono font-bold flex items-center gap-1 transition-colors self-start sm:self-auto cursor-pointer"
                >
                  <span>🗑️ O'chirish</span>
                </button>
              </div>

              <!-- Question Text Input -->
              <div>
                <label for="onb-title-{idx}" class="block text-[10px] font-headline font-bold text-rose-400 mb-0.5">
                  Savol matni:
                </label>
                <input
                  id="onb-title-{idx}"
                  type="text"
                  bind:value={q.title}
                  placeholder="Savol matnini kiriting..."
                  class="w-full px-2.5 py-1.5 bg-slate-900 text-white font-bold text-xs rounded-lg border border-rose-500/50 focus:border-rose-500 focus:outline-none"
                />
              </div>

              <!-- Question Description -->
              <div>
                <label for="onb-desc-{idx}" class="block text-[9px] font-mono text-slate-400 mb-0.5">
                  Qisqa izoh (ixtiyoriy):
                </label>
                <input
                  id="onb-desc-{idx}"
                  type="text"
                  bind:value={q.description}
                  placeholder="Masalan: 10 xonali UID..."
                  class="w-full px-2 py-1 bg-slate-900 border border-slate-700 text-slate-200 text-xs font-mono rounded-lg focus:border-rose-500 focus:outline-none"
                />
              </div>

              <!-- Question Options Editor -->
              <div class="pt-1 border-t border-slate-800/80">
                <div class="flex items-center justify-between mb-1">
                  <span class="text-[10px] font-mono text-slate-400 font-bold">
                    Variantlar ({q.options?.length || 0}):
                  </span>
                  <button
                    type="button"
                    on:click={() => addOptionToQuestion(idx)}
                    class="px-1.5 py-0.2 rounded bg-slate-800 hover:bg-slate-700 text-rose-300 text-[9px] font-mono font-bold border border-slate-700 flex items-center gap-0.5 transition-colors cursor-pointer"
                  >
                    <span>➕ Variant</span>
                  </button>
                </div>

                {#if q.options && q.options.length > 0}
                  <div class="space-y-1">
                    {#each q.options as opt, optIdx}
                      <div class="flex items-center gap-1.5">
                        <input
                          type="text"
                          bind:value={opt.label}
                          placeholder="Variant nomi"
                          class="flex-1 px-2 py-0.5 bg-slate-900 border border-slate-700 rounded text-xs font-mono text-slate-200 focus:border-rose-500 focus:outline-none"
                        />
                        <input
                          type="text"
                          bind:value={opt.value}
                          placeholder="Qiymati"
                          class="w-24 px-2 py-0.5 bg-slate-900 border border-slate-700 rounded text-xs font-mono text-slate-400 focus:border-rose-500 focus:outline-none"
                        />
                        <button
                          type="button"
                          on:click={() => removeOptionFromQuestion(idx, optIdx)}
                          class="p-1 rounded bg-red-500/10 hover:bg-red-500/20 text-red-400 border border-red-500/30 text-[9px] transition-colors cursor-pointer"
                          title="Variantni o'chirish"
                        >
                          ❌
                        </button>
                      </div>
                    {/each}
                  </div>
                {:else}
                  <span class="text-[9px] font-mono text-slate-500 italic">
                    Variantlar yo'q (erkin matn kiritish).
                  </span>
                {/if}
              </div>
            </div>
          {/if}
        {/each}
      </div>
    </div>

  <!-- ======================================================== -->
  <!-- 8. ACTIVE MODULE VIEW: SUB-ADMINLAR (Super Admin Only)   -->
  <!-- ======================================================== -->
  {:else if activeSubTab === 'subadmins' && !$isSubAdmin && hasPermission('can_manage_subadmins')}
    <div class="space-y-2.5 font-mono">
      <div class="flex items-center justify-between p-2.5 rounded-xl bg-cyber-bunker/90 border border-rose-500/20 shadow-sm">
        <h3 class="font-headline font-bold text-xs sm:text-sm tracking-wider text-slate-100 flex items-center gap-1.5">
          <AdminIcon name="badge" size={14} color="#f43f5e" />
          <span>SUB-ADMINLAR BOSHQARUVI (RBAC)</span>
        </h3>
        <button
          type="button"
          on:click={() => showAddSubAdminModal = true}
          class="px-2.5 py-1.5 rounded-lg bg-rose-600 hover:bg-rose-500 text-white text-[10px] font-headline font-black flex items-center gap-1 shadow-neon-red transition-colors active:scale-95"
        >
          <AdminIcon name="person_add" size={13} color="#fff" />
          <span>+ Sub-Admin</span>
        </button>
      </div>

      <!-- Created/Reset Password Prominent Banner -->
      {#if createdPasswordAlert}
        <div class="p-3.5 rounded-2xl bg-cyber-bunker border border-amber-500/50 shadow-neon-gold space-y-2.5 text-xs animate-fadeIn relative overflow-hidden">
          <div class="absolute -right-10 -top-10 w-28 h-28 bg-amber-500/10 rounded-full blur-2xl pointer-events-none"></div>

          <div class="flex items-center justify-between gap-2 border-b border-slate-800/80 pb-2">
            <div class="flex items-center gap-2">
              <span class="w-2 h-2 rounded-full bg-amber-400 animate-ping"></span>
              <h4 class="font-headline font-black text-amber-300 text-xs sm:text-sm tracking-wider flex items-center gap-1.5">
                <AdminIcon name="badge" size={15} color="#fbbf24" />
                <span>{createdPasswordAlert.is_reset ? "🔑 SUB-ADMIN PAROLI YANGILANDI!" : "🎉 YANGI SUB-ADMIN QO'SHILDI!"}</span>
              </h4>
            </div>
            <button
              type="button"
              on:click={() => createdPasswordAlert = null}
              class="px-2 py-0.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-400 hover:text-white text-[10px] font-mono transition-colors"
            >
              Yopish ✕
            </button>
          </div>

          <div class="grid grid-cols-1 sm:grid-cols-2 gap-2 text-[11px] font-mono text-slate-300">
            <div>
              <span class="text-slate-500">ID / Profil:</span>
              <span class="text-white font-bold ml-1">{createdPasswordAlert.telegram_id}</span>
              {#if createdPasswordAlert.full_name}
                <span class="text-slate-400 ml-1">({createdPasswordAlert.full_name})</span>
              {/if}
            </div>
            <div class="flex items-center gap-1.5">
              <span class="text-slate-500">Holat:</span>
              {#if createdPasswordAlert.telegram_delivered}
                <span class="text-emerald-400 font-bold flex items-center gap-1">
                  <span class="w-1.5 h-1.5 rounded-full bg-emerald-400"></span>
                  Telegram orqali yuborildi
                </span>
              {:else}
                <span class="text-rose-400 font-bold flex items-center gap-1">
                  <span>⚠️</span>
                  Bot orqali yetkazilmadi (Qo'lda bering)
                </span>
              {/if}
            </div>
          </div>

          <!-- Password Display with One-Click Copy -->
          <div class="flex items-center gap-2 bg-cyber-void p-2 rounded-xl border border-amber-500/40">
            <div class="flex-1 font-mono text-xs sm:text-sm font-black text-amber-300 tracking-wider truncate select-all px-2">
              {createdPasswordAlert.password}
            </div>
            <button
              type="button"
              on:click={() => copyToClipboard(createdPasswordAlert.password)}
              class="px-3 py-1.5 rounded-lg {copiedPassword ? 'bg-emerald-600 text-white' : 'bg-amber-500 hover:bg-amber-400 text-slate-950'} font-headline font-black text-[10px] flex items-center gap-1.5 transition-all active:scale-95 flex-shrink-0 shadow-md"
            >
              <span>{copiedPassword ? '✅ Nusxalandi!' : '📋 Nusxalash'}</span>
            </button>
          </div>

          {#if !createdPasswordAlert.telegram_delivered}
            <div class="p-2 rounded-lg bg-rose-500/10 border border-rose-500/25 text-[10px] text-rose-300 font-mono flex items-start gap-1.5">
              <span>⚠️</span>
              <div>
                <b>Ogohlantirish:</b> {createdPasswordAlert.delivery_note || "Foydalanuvchi botni /start qilmagan bo'lishi mumkin. Parolni yuqoridagi 'Nusxalash' tugmasi orqali oling va xodimga yetkazing!"}
              </div>
            </div>
          {/if}
        </div>
      {/if}

      <!-- Subadmins Mobile Cards View ('tagmatag') -->
      <div class="block md:hidden space-y-1.5">
        {#each subadmins as admin}
          <div class="p-2.5 rounded-xl bg-cyber-bunker/90 border border-rose-500/20 space-y-1.5">
            <div class="flex items-center justify-between">
              <span class="font-bold text-rose-400 text-xs">ID: {admin.telegram_id}</span>
              <div class="flex items-center gap-1">
                <span class="px-1.5 py-0.2 rounded text-[8px] font-bold {admin.is_active ? 'bg-emerald-500/20 text-emerald-400 border border-emerald-500/30' : 'bg-rose-500/20 text-rose-400 border border-rose-500/30'}">
                  {admin.is_active ? 'FAOL' : 'MUZLATILGAN'}
                </span>
                <span class="px-1.5 py-0.2 rounded text-[8px] font-bold {admin.role === 'super_admin' ? 'bg-rose-500/20 text-rose-300 border border-rose-500/30' : 'bg-cyan-500/20 text-cyan-300 border border-cyan-500/30'}">
                  {admin.role.toUpperCase()}
                </span>
              </div>
            </div>
            <div class="text-xs font-bold text-slate-100">
              {admin.full_name || admin.username || 'Noma\'lum'}
            </div>
            <div class="flex flex-wrap gap-1">
              {#each admin.permissions as p}
                <span class="px-1.5 py-0.2 rounded text-[8px] bg-slate-800 text-slate-300 border border-slate-700">{p}</span>
              {/each}
            </div>
            {#if admin.role !== 'super_admin'}
              <div class="flex items-center justify-end gap-1.5 pt-1.5 border-t border-slate-800/80">
                <button
                  type="button"
                  on:click={() => openEditSubAdmin(admin)}
                  class="px-2 py-0.5 rounded bg-cyan-500/20 hover:bg-cyan-500/30 text-cyan-300 text-[9px] font-bold transition-colors"
                >
                  ✏️ Ruxsatlar
                </button>
                <button
                  type="button"
                  on:click={() => resetSubAdminPassword(admin.id)}
                  class="px-2 py-0.5 rounded bg-amber-500/20 hover:bg-amber-500/30 text-amber-400 text-[9px] font-bold transition-colors"
                >
                  🔑 Parol
                </button>
                <button
                  type="button"
                  on:click={() => deleteSubAdmin(admin.id)}
                  class="px-2 py-0.5 rounded bg-rose-500/20 hover:bg-rose-500/30 text-rose-400 text-[9px] font-bold transition-colors"
                >
                  🗑️ O'chirish
                </button>
              </div>
            {/if}
          </div>
        {/each}
      </div>

      <!-- Subadmins Desktop Table View -->
      <div class="hidden md:block rounded-xl bg-cyber-bunker border border-rose-500/20 overflow-hidden">
        <table class="w-full text-left text-xs font-mono">
          <thead class="bg-cyber-void border-b border-slate-800 text-slate-400 text-[10px]">
            <tr>
              <th class="p-2">TELEGRAM ID</th>
              <th class="p-2">ISM / NIK</th>
              <th class="p-2">HOLATI</th>
              <th class="p-2">ROLI</th>
              <th class="p-2">RUXSATLAR</th>
              <th class="p-2 text-right">AMALLAR</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-800 text-slate-200">
            {#each subadmins as admin}
              <tr class="hover:bg-slate-800/40">
                <td class="p-2 font-bold text-rose-400">{admin.telegram_id}</td>
                <td class="p-2">{admin.full_name || admin.username || '-'}</td>
                <td class="p-2">
                  <span class="px-1.5 py-0.2 rounded text-[8px] font-bold {admin.is_active ? 'bg-emerald-500/20 text-emerald-400 border border-emerald-500/30' : 'bg-rose-500/20 text-rose-400 border border-rose-500/30'}">
                    {admin.is_active ? 'FAOL' : 'MUZLATILGAN'}
                  </span>
                </td>
                <td class="p-2">
                  <span class="px-2 py-0.5 rounded text-[9px] font-bold {admin.role === 'super_admin' ? 'bg-rose-500/20 text-rose-300 border border-rose-500/30' : 'bg-cyan-500/20 text-cyan-300 border border-cyan-500/30'}">
                    {admin.role.toUpperCase()}
                  </span>
                </td>
                <td class="p-2">
                  <div class="flex flex-wrap gap-1 max-w-xs">
                    {#each admin.permissions as p}
                      <span class="px-1.5 py-0.2 rounded text-[8px] bg-slate-800 text-slate-300 border border-slate-700">{p}</span>
                    {/each}
                  </div>
                </td>
                <td class="p-2 text-right space-x-1">
                  {#if admin.role !== 'super_admin'}
                    <button
                      type="button"
                      on:click={() => openEditSubAdmin(admin)}
                      class="px-2 py-0.5 rounded bg-cyan-500/20 hover:bg-cyan-500/30 text-cyan-300 text-[9px] font-bold transition-colors"
                      title="Ruxsatnomalarni tahrirlash"
                    >
                      ✏️ Ruxsatlar
                    </button>
                    <button
                      type="button"
                      on:click={() => resetSubAdminPassword(admin.id)}
                      class="px-2 py-0.5 rounded bg-amber-500/20 hover:bg-amber-500/30 text-amber-400 text-[9px] font-bold transition-colors"
                      title="Parolni qayta yaratish"
                    >
                      🔑 Parol
                    </button>
                    <button
                      type="button"
                      on:click={() => deleteSubAdmin(admin.id)}
                      class="px-2 py-0.5 rounded bg-rose-500/20 hover:bg-rose-500/30 text-rose-400 text-[9px] font-bold transition-colors"
                      title="O'chirish"
                    >
                      🗑️ O'chirish
                    </button>
                  {/if}
                </td>
              </tr>
            {/each}
          </tbody>
        </table>
      </div>
    </div>
  {:else if activeSubTab === 'audit' && !$isSubAdmin && hasPermission('can_manage_subadmins')}
    <div class="space-y-3 font-mono">
      <!-- Top Sub-toggle & Action Bar -->
      <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-2 p-2.5 rounded-xl bg-cyber-bunker/90 border border-rose-500/20 shadow-sm">
        <div class="flex items-center gap-2">
          <button
            type="button"
            on:click={() => { auditSubView = 'admin'; loadAuditLogs(); }}
            class="px-3 py-1.5 rounded-lg text-xs font-bold font-headline transition-all {auditSubView === 'admin' ? 'bg-rose-500 text-white shadow-neon-red' : 'bg-slate-800 text-slate-300 hover:text-white'}"
          >
            🛡️ ADMIN AUDIT ({totalAuditLogs})
          </button>
          <button
            type="button"
            on:click={() => { auditSubView = 'fraud'; loadFraudLogs(); }}
            class="px-3 py-1.5 rounded-lg text-xs font-bold font-headline transition-all {auditSubView === 'fraud' ? 'bg-cyan-500 text-slate-900 shadow-neon-cyan' : 'bg-slate-800 text-slate-300 hover:text-white'}"
          >
            🚨 ANTI-CHEAT ALARMLAR ({totalFraudLogs})
          </button>
        </div>

        <!-- Refresh button -->
        <button
          type="button"
          on:click={() => { if (auditSubView === 'admin') loadAuditLogs(); else loadFraudLogs(); }}
          class="px-2.5 py-1 rounded-lg bg-cyber-surface border border-slate-700 text-[10px] text-slate-300 hover:text-white hover:border-slate-500 transition-colors flex items-center gap-1 self-end sm:self-auto"
        >
          <AdminIcon name="refresh" size={12} color="currentColor" />
          <span>Yangilash</span>
        </button>
      </div>

      {#if auditSubView === 'admin'}
        <!-- Search & Filter Controls -->
        <div class="p-2.5 rounded-xl bg-cyber-bunker/90 border border-slate-800 flex flex-col sm:flex-row gap-2">
          <input
            type="text"
            bind:value={auditSearch}
            placeholder="Target, izoh yoki admin niki bo'yicha qidirish..."
            on:keydown={(e) => e.key === 'Enter' && loadAuditLogs()}
            class="flex-1 px-2.5 py-1.5 bg-cyber-surface border border-slate-700 rounded-lg text-xs text-slate-100 placeholder:text-slate-500 focus:border-rose-500 focus:outline-none"
          />
          <select
            bind:value={auditActionFilter}
            on:change={() => { auditPage = 1; loadAuditLogs(); }}
            class="px-2.5 py-1.5 bg-cyber-surface border border-slate-700 rounded-lg text-xs text-slate-200 focus:border-rose-500 focus:outline-none"
          >
            <option value="all">Barcha harakatlar</option>
            <option value="VERIFY_TASK">Missiyani tasdiqlash</option>
            <option value="CREATE_TASK">Yangi vazifa yaratish</option>
            <option value="UPDATE_CARDS_CONFIG">Karta narxlarini sozlash</option>
            <option value="CREATE_SUBADMIN">Sub-Admin yaratish</option>
            <option value="UPDATE_SUBADMIN">Sub-Admin o'zgartirish</option>
            <option value="DELETE_SUBADMIN">Sub-Admin o'chirish</option>
            <option value="SECRET_ROOM_LOGIN">Secret Room kirish</option>
            <option value="MANUAL_REWARD_ADD">Qo'lda Tanga/Spin berish</option>
          </select>
          <button
            type="button"
            on:click={() => { auditPage = 1; loadAuditLogs(); }}
            class="px-3 py-1.5 rounded-lg bg-rose-600 hover:bg-rose-500 text-white text-xs font-bold transition-all"
          >
            Filtrlash
          </button>
        </div>

        <!-- Audit Log Cards / Table -->
        {#if isLoadingAudit}
          <div class="p-6 text-center text-xs text-slate-400">
            <div class="w-6 h-6 border-2 border-rose-500 border-t-transparent rounded-full animate-spin mx-auto mb-2"></div>
            <span>Audit loglari yuklanmoqda...</span>
          </div>
        {:else if auditLogs.length === 0}
          <div class="p-8 text-center text-xs text-slate-500 rounded-xl bg-cyber-bunker/90 border border-slate-800">
            <span>Audit loglar mavjud emas yoki qidiruv bo'yicha topilmadi</span>
          </div>
        {:else}
          <div class="space-y-1.5">
            {#each auditLogs as log}
              <div class="p-2.5 rounded-xl bg-cyber-bunker/90 border border-slate-800/80 hover:border-slate-700 transition-colors flex flex-col sm:flex-row items-start sm:items-center justify-between gap-2 text-xs">
                <div class="space-y-0.5 min-w-0 flex-1">
                  <div class="flex items-center gap-2 flex-wrap">
                    <span class="px-1.5 py-0.5 rounded text-[9px] font-bold uppercase tracking-wider {log.action.includes('DISPUTE') ? 'bg-cyan-500/20 text-cyan-300 border border-cyan-500/30' : log.action.includes('SECRET') ? 'bg-purple-500/20 text-purple-300 border border-purple-500/30' : 'bg-rose-500/20 text-rose-300 border border-rose-500/30'}">
                      {log.action}
                    </span>
                    <span class="text-white font-bold">{log.admin_name || 'Admin'}</span>
                    {#if log.target}
                      <span class="text-slate-400">➔ <b class="text-slate-200">{log.target}</b></span>
                    {/if}
                  </div>
                  {#if log.details}
                    <div class="text-[11px] text-slate-300 break-words">{log.details}</div>
                  {/if}
                </div>
                <div class="text-[10px] text-slate-500 flex sm:flex-col items-center sm:items-end gap-2 sm:gap-0.5 flex-shrink-0">
                  <span>{log.created_at ? new Date(log.created_at).toLocaleString('uz-UZ') : ''}</span>
                  <span class="font-mono text-slate-600">IP: {log.ip_address || 'unknown'}</span>
                </div>
              </div>
            {/each}
          </div>

          <!-- Pagination -->
          <div class="flex items-center justify-between text-xs text-slate-400 pt-2 border-t border-slate-800">
            <span>Jami: {totalAuditLogs} ta yozuv</span>
            <div class="flex items-center gap-1.5">
              <button
                type="button"
                disabled={auditPage <= 1}
                on:click={() => { auditPage--; loadAuditLogs(); }}
                class="px-2 py-1 rounded bg-slate-800 text-slate-300 hover:text-white disabled:opacity-30"
              >
                ◀ Oldingi
              </button>
              <span class="px-2 font-bold text-slate-200">{auditPage}</span>
              <button
                type="button"
                disabled={auditLogs.length < 20}
                on:click={() => { auditPage++; loadAuditLogs(); }}
                class="px-2 py-1 rounded bg-slate-800 text-slate-300 hover:text-white disabled:opacity-30"
              >
                Keyingi ▶
              </button>
            </div>
          </div>
        {/if}

      {:else}
        <!-- Anti-Cheat AI Log View -->
        {#if isLoadingFraud}
          <div class="p-6 text-center text-xs text-slate-400">
            <div class="w-6 h-6 border-2 border-cyan-500 border-t-transparent rounded-full animate-spin mx-auto mb-2"></div>
            <span>Anti-Cheat loglari yuklanmoqda...</span>
          </div>
        {:else if fraudLogs.length === 0}
          <div class="p-8 text-center text-xs text-slate-500 rounded-xl bg-cyber-bunker/90 border border-slate-800">
            <span>Hech qanday Anti-Cheat hodisalari qayd etilmagan</span>
          </div>
        {:else}
          <div class="space-y-1.5">
            {#each fraudLogs as flog}
              <div class="p-2.5 rounded-xl bg-cyber-bunker/90 border border-slate-800/80 hover:border-slate-700 transition-colors flex flex-col sm:flex-row items-start sm:items-center justify-between gap-2 text-xs">
                <div class="space-y-0.5 min-w-0 flex-1">
                  <div class="flex items-center gap-2 flex-wrap">
                    <span class="px-1.5 py-0.5 rounded text-[9px] font-bold uppercase tracking-wider {flog.status === 'success' ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/30' : 'bg-rose-500/20 text-rose-300 border border-rose-500/30'}">
                      {flog.agent_type}
                    </span>
                    {#if flog.match_id || flog.user_id}
                      <span class="text-cyan-400 font-bold">Hodisa #{flog.match_id || flog.user_id}</span>
                    {/if}
                    <span class="px-1.5 py-0.2 rounded text-[9px] {flog.status === 'success' ? 'text-emerald-400' : 'text-rose-400 font-bold'}">
                      {flog.status}
                    </span>
                  </div>
                  {#if flog.prompt_summary}
                    <div class="text-[10px] text-slate-400 truncate max-w-xl">{flog.prompt_summary}</div>
                  {/if}
                  {#if flog.response_summary}
                    <div class="text-[11px] text-slate-200 break-words">{flog.response_summary}</div>
                  {/if}
                </div>
                <div class="text-[10px] text-slate-500 flex-shrink-0">
                  {flog.created_at ? new Date(flog.created_at).toLocaleString('uz-UZ') : ''}
                </div>
              </div>
            {/each}
          </div>
        {/if}
      {/if}
    </div>
  {/if}
</div>

<!-- Add Sub-Admin Modal -->
{#if showAddSubAdminModal && !$isSubAdmin && hasPermission('can_manage_subadmins')}
  <div class="fixed inset-0 z-50 flex items-center justify-center p-3 sm:p-4 bg-black/85 backdrop-blur-md">
    <div class="w-full max-w-md bg-cyber-void border border-rose-500/50 rounded-2xl p-3.5 sm:p-4 space-y-3 shadow-2xl">
      <div class="flex items-center justify-between border-b border-rose-500/20 pb-2">
        <h3 class="font-headline font-bold text-xs sm:text-sm tracking-wider text-slate-100 flex items-center gap-1.5">
          <AdminIcon name="person_add" size={15} color="#f43f5e" />
          <span>YANGI SUB-ADMIN QO'SHISH</span>
        </h3>
        <button type="button" on:click={() => showAddSubAdminModal = false} class="text-slate-400 hover:text-white transition-colors">
          <AdminIcon name="close" size={15} />
        </button>
      </div>

      <div class="space-y-2.5 font-mono text-xs">
        <div>
          <label for="new-subadmin-id" class="block text-[10px] text-slate-300 mb-0.5">TELEGRAM ID (Majburiy)</label>
          <input
            id="new-subadmin-id"
            type="number"
            bind:value={newSubAdminId}
            placeholder="Masalan: 987654321"
            class="w-full px-2.5 py-1.5 bg-cyber-surface border border-slate-700 rounded-lg text-xs font-mono text-slate-100 focus:border-rose-500 focus:outline-none"
          />
        </div>

        <div>
          <label for="new-subadmin-name" class="block text-[10px] text-slate-300 mb-0.5">SUB-ADMIN ISMI YOKI NIKI</label>
          <input
            id="new-subadmin-name"
            type="text"
            bind:value={newSubAdminName}
            placeholder="Masalan: Ali Yordamchi"
            class="w-full px-2.5 py-1.5 bg-cyber-surface border border-slate-700 rounded-lg text-xs font-mono text-slate-100 focus:border-rose-500 focus:outline-none"
          />
        </div>

        <div>
          <span class="block text-[10px] text-slate-300 mb-1 font-bold">RUXSATLAR</span>
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-1 max-h-36 overflow-y-auto p-1.5 bg-cyber-surface rounded-lg border border-slate-800">
            {#each ALL_PERMISSIONS as perm}
              <label class="flex items-center gap-1.5 text-[10px] text-slate-300 cursor-pointer p-1 rounded hover:bg-slate-800/60">
                <input
                  type="checkbox"
                  checked={newSubAdminPerms.includes(perm.key)}
                  on:change={() => togglePerm(perm.key)}
                  class="accent-rose-500 w-3 h-3 rounded"
                />
                <span class="truncate">{perm.label}</span>
              </label>
            {/each}
          </div>
        </div>
      </div>

      <div class="flex justify-end gap-1.5 pt-2 border-t border-slate-800 font-mono text-xs">
        <button
          type="button"
          on:click={() => showAddSubAdminModal = false}
          class="px-2.5 py-1 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 transition-colors text-[10px]"
        >
          Bekor Qilish
        </button>
        <button
          type="button"
          on:click={handleCreateSubAdmin}
          disabled={isCreatingSubAdmin}
          class="px-3 py-1 rounded-lg bg-rose-600 hover:bg-rose-500 text-white font-headline font-black flex items-center gap-1 shadow-neon-red disabled:opacity-50 transition-all text-[10px]"
        >
          {#if isCreatingSubAdmin}
            <div class="w-3 h-3 border-2 border-white border-t-transparent rounded-full animate-spin"></div>
            <span>Yaratilmoqda...</span>
          {:else}
            <AdminIcon name="check_circle" size={13} color="#fff" />
            <span>Yaratish</span>
          {/if}
        </button>
      </div>
    </div>
  </div>
{/if}

{#if showEditSubAdminModal && editingSubAdmin}
  <div class="fixed inset-0 z-50 bg-black/80 backdrop-blur-sm flex items-center justify-center p-3 animate-fadeIn">
    <div class="bg-cyber-bunker border border-cyan-500/40 rounded-2xl w-full max-w-md p-4 space-y-3 shadow-2xl relative">
      <div class="flex items-center justify-between border-b border-slate-800 pb-2">
        <h3 class="font-headline font-black text-sm text-cyan-300 flex items-center gap-1.5">
          <AdminIcon name="badge" size={15} color="#00f0ff" />
          <span>SUB-ADMIN RUXSATLARINI TAHRIRLASH</span>
        </h3>
        <button
          type="button"
          on:click={() => { showEditSubAdminModal = false; editingSubAdmin = null; }}
          class="text-slate-400 hover:text-white text-xs font-mono"
        >
          ✕
        </button>
      </div>

      <div class="space-y-2.5 font-mono">
        <div class="p-2 rounded-xl bg-cyber-void border border-slate-800 text-[11px] text-slate-300 flex items-center justify-between">
          <span>Telegram ID: <b class="text-cyan-300 font-mono">{editingSubAdmin.telegram_id}</b></span>
          <span class="px-1.5 py-0.2 rounded text-[8px] font-bold bg-cyan-500/20 text-cyan-300 border border-cyan-500/30">
            {editingSubAdmin.role.toUpperCase()}
          </span>
        </div>

        <div>
          <label for="edit-subadmin-name" class="block text-[10px] text-slate-300 mb-0.5 font-bold">ISMI / NIKI</label>
          <input
            id="edit-subadmin-name"
            type="text"
            bind:value={editingSubAdminName}
            placeholder="Sub-Admin ismi"
            class="w-full px-2.5 py-1.5 bg-cyber-surface border border-slate-700 rounded-lg text-xs font-mono text-slate-100 focus:border-cyan-400 focus:outline-none"
          />
        </div>

        <!-- Status Toggle -->
        <div class="p-2 rounded-xl bg-cyber-surface border border-slate-800 flex items-center justify-between">
          <div>
            <div class="text-[11px] font-bold text-slate-200">Hisob Holati</div>
            <div class="text-[9px] text-slate-400">Muzlatilgan hisoblar tizimga kira olmaydi</div>
          </div>
          <button
            type="button"
            on:click={() => editingSubAdminIsActive = !editingSubAdminIsActive}
            class="px-2.5 py-1 rounded-lg text-[10px] font-bold transition-all {editingSubAdminIsActive ? 'bg-emerald-500/20 text-emerald-400 border border-emerald-500/40 shadow-sm' : 'bg-rose-500/20 text-rose-400 border border-rose-500/40'}"
          >
            {editingSubAdminIsActive ? '✅ FAOL' : '🚫 MUZLATILGAN'}
          </button>
        </div>

        <div>
          <span class="block text-[10px] text-slate-300 mb-1 font-bold">RUXSATLAR (13 TA MODUL)</span>
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-1 max-h-48 overflow-y-auto p-1.5 bg-cyber-surface rounded-lg border border-slate-800">
            {#each ALL_PERMISSIONS as perm}
              <label class="flex items-center gap-1.5 text-[10px] text-slate-300 cursor-pointer p-1 rounded hover:bg-slate-800/60 {editingSubAdminPerms.includes(perm.key) ? 'bg-cyan-500/10 text-cyan-200' : ''}">
                <input
                  type="checkbox"
                  checked={editingSubAdminPerms.includes(perm.key)}
                  on:change={() => toggleEditPerm(perm.key)}
                  class="accent-cyan-400 w-3 h-3 rounded"
                />
                <span class="truncate">{perm.label}</span>
              </label>
            {/each}
          </div>
        </div>
      </div>

      <div class="flex justify-end gap-1.5 pt-2 border-t border-slate-800 font-mono text-xs">
        <button
          type="button"
          on:click={() => { showEditSubAdminModal = false; editingSubAdmin = null; }}
          class="px-2.5 py-1 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 transition-colors text-[10px]"
        >
          Bekor Qilish
        </button>
        <button
          type="button"
          on:click={handleUpdateSubAdmin}
          disabled={isUpdatingSubAdmin}
          class="px-3 py-1 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-slate-950 font-headline font-black flex items-center gap-1 shadow-neon-cyan disabled:opacity-50 transition-all text-[10px]"
        >
          {#if isUpdatingSubAdmin}
            <div class="w-3 h-3 border-2 border-slate-950 border-t-transparent rounded-full animate-spin"></div>
            <span>Saqlanmoqda...</span>
          {:else}
            <AdminIcon name="check_circle" size={13} color="#07090e" />
            <span>Saqlash</span>
          {/if}
        </button>
      </div>
    </div>
  </div>
{/if}
