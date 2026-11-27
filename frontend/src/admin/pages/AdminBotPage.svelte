<script>
  import { onMount } from 'svelte';
  import { adminFetch, hasPermission, isSubAdmin } from '../stores/adminAuthStore';
  import AdminIcon from '../components/AdminIcon.svelte';

  let activeSubTab = 'ai'; // 'ai', 'menu', 'channels', 'referrals', 'broadcast'

  // Reactive allowed subtabs based on RBAC permissions
  $: allowedSubTabs = [
    ...((!$isSubAdmin || hasPermission('can_manage_ai')) ? ['ai'] : []),
    ...((!$isSubAdmin || hasPermission('can_manage_bot')) ? ['menu', 'channels'] : []),
    ...((!$isSubAdmin || hasPermission('can_manage_referrals')) ? ['referrals'] : []),
    ...((!$isSubAdmin || hasPermission('can_broadcast')) ? ['broadcast'] : [])
  ];

  $: if (allowedSubTabs.length > 0 && !allowedSubTabs.includes(activeSubTab)) {
    activeSubTab = allowedSubTabs[0];
  }

  // AI settings
  let aiSettings = {
    deepseek_enabled: true,
    vision_enabled: true,
    deepseek_prompt_mode: 'text', // 'text' or 'file'
    deepseek_prompt_text: '',
    deepseek_file_path: null,
    deepseek_file_name: null,
    deepseek_file_size: 0,
    deepseek_file_content: null,
    deepseek_is_locked: true,

    vision_prompt_mode: 'text', // 'text' or 'file'
    vision_prompt_text: '',
    vision_file_path: null,
    vision_file_name: null,
    vision_file_size: 0,
    vision_file_content: null,
    vision_is_locked: true
  };

  let drafts = {
    deepseek: null,
    vision: null
  };

  let isSavingAI = false;
  let isUploadingDeepSeek = false;
  let isUploadingVision = false;
  let dragOverDeepSeek = false;
  let dragOverVision = false;

  let deepseekFileInput;
  let visionFileInput;

  // Menu buttons
  let botButtons = [];
  let isSavingMenu = false;
  let isResettingMenu = false;
  let serverDefaultUrl = 'https://fxtdm-frontend.onrender.com';
  let availableActions = [
    { value: 'ai_assistant', label: '🤖 AI Yordamchi' },
    { value: 'referrals', label: "👥 Do'stlarni Taklif Qilish (Referal)" },
    { value: 'settings', label: '⚙️ Sozlamalar va Til' },
    { value: 'rules', label: '📖 Qoidalar va Qo\'llanma' },
    { value: 'profile', label: '👤 Foydalanuvchi Profili' },
    { value: 'leaderboard', label: '🏆 Global Reyting' },
    { value: 'play', label: '🎮 1v1 Arena O\'ynash' }
  ];

  // Broadcast
  let broadcastText = '';
  let broadcastImage = '';
  let broadcastBtnText = '';
  let broadcastBtnUrl = '';
  let broadcastTarget = 'all';
  let isSendingBroadcast = false;

  // Mandatory Subscription (Kanallar & Tashqi Havolalar) State
  let subConfig = {
    is_enabled: false,
    instruction_text_uz: '',
    instruction_text_ru: '',
    instruction_text_en: '',
    not_joined_alert_uz: '',
    not_joined_alert_ru: '',
    not_joined_alert_en: '',
    waiting_timer_seconds: 10,
    waiting_alert_uz: '',
    waiting_alert_ru: '',
    waiting_alert_en: '',
    channels: []
  };
  let isLoadingSub = false;
  let isSavingSub = false;
  let subMessageTab = 'instructions'; // 'instructions', 'not_joined', 'waiting'
  let subLangTab = 'uz'; // 'uz', 'ru', 'en'
  let testingChannelId = null;
  let testResults = {};
  let editingChannelId = null; // Channel currently open in edit mode (null if all cards are locked)

  // Referral System Management State
  let referralConfig = {
    is_enabled: true,
    base_reward_coins: 1000,
    base_reward_spins: 0,
    welcome_bonus_coins: 500,
    welcome_bonus_spins: 0,
    math_mode: 'linear',
    milestones: [3, 5, 10, 25, 50, 100],
    share_text_uz: '',
    share_text_ru: '',
    share_text_en: '',
    bot_username: ''
  };
  let referralTelemetry = {
    total_qualified_referrals: 0,
    total_pending_referrals: 0,
    total_coins_distributed: 0,
    total_spins_distributed: 0,
    total_milestone_claims: 0
  };
  let referralTopList = [];
  let referralShareLangTab = 'uz'; // 'uz' | 'ru' | 'en'
  let isLoadingReferrals = false;
  let isSavingReferrals = false;

  const REFERRAL_RANK_TIERS = [
    { rank_id: 'bronze', title: 'Bronze Squad', range: '1–4 do\'st', badge_emoji: '🥉', min_referrals: 0, rate_multiplier: 1.0 },
    { rank_id: 'silver', title: 'Silver Squad', range: '5–14 do\'st', badge_emoji: '🥈', min_referrals: 5, rate_multiplier: 1.2 },
    { rank_id: 'gold', title: 'Gold Squad', range: '15–29 do\'st', badge_emoji: '🥇', min_referrals: 15, rate_multiplier: 1.5 },
    { rank_id: 'ace', title: 'Ace Squad', range: '30–49 do\'st', badge_emoji: '💎', min_referrals: 30, rate_multiplier: 1.8 },
    { rank_id: 'conqueror', title: 'Conqueror Squad', range: '50+ do\'st', badge_emoji: '👑', min_referrals: 50, rate_multiplier: 2.0 }
  ];
  const PROGRESSIVE_SPIN_TIERS = [1, 2, 3, 6, 10, 15];

  $: liveCalculatedMilestones = (() => {
    const baseCoins = Math.max(0, Number(referralConfig.base_reward_coins) || 0);
    const baseSpins = Math.max(0, Number(referralConfig.base_reward_spins) || 0);
    const spinUnit = (baseCoins === 0 && baseSpins === 0) ? 0 : Math.max(1, baseSpins);
    const mode = referralConfig.math_mode || 'linear';
    const targets = (referralConfig.milestones && referralConfig.milestones.length)
      ? referralConfig.milestones
      : [3, 5, 10, 25, 50, 100];

    return targets.map((target, idx) => {
      const t = Math.max(1, Number(target) || 1);
      if (mode === 'progressive') {
        const mult = Math.round((0.4 + 0.2 * (idx + 1)) * 100) / 100;
        const rewardCoins = Math.round(t * baseCoins * mult);
        const tierSpin = idx < PROGRESSIVE_SPIN_TIERS.length
          ? PROGRESSIVE_SPIN_TIERS[idx]
          : Math.max(1, Math.round(t * 0.15));
        return {
          step_index: idx + 1,
          target_count: t,
          multiplier: mult,
          reward_coins: rewardCoins,
          reward_spins: tierSpin * spinUnit
        };
      }
      return {
        step_index: idx + 1,
        target_count: t,
        multiplier: 0.5,
        reward_coins: Math.round(t * baseCoins * 0.5),
        reward_spins: Math.max(1, Math.floor(t / 5)) * spinUnit
      };
    });
  })();

  $: liveRankRates = REFERRAL_RANK_TIERS.map((tier) => {
    const baseCoins = Math.max(0, Number(referralConfig.base_reward_coins) || 0);
    const baseSpins = Math.max(0, Number(referralConfig.base_reward_spins) || 0);
    const effectiveMult = referralConfig.math_mode === 'tiered_rank' ? tier.rate_multiplier : 1.0;
    return {
      ...tier,
      effective_multiplier: effectiveMult,
      per_invite_coins: Math.round(baseCoins * effectiveMult),
      per_invite_spins: baseSpins
    };
  });

  async function loadReferralSettings() {
    isLoadingReferrals = true;
    try {
      const res = await adminFetch('/admin/bot/referrals');
      if (res.ok) {
        const data = await res.json();
        if (data.settings) referralConfig = { ...referralConfig, ...data.settings };
        if (data.telemetry) referralTelemetry = { ...referralTelemetry, ...data.telemetry };
        referralTopList = data.top_referrers || [];
      }
    } catch (e) {
      console.error("Referal sozlamalarini yuklashda xatolik:", e);
    } finally {
      isLoadingReferrals = false;
    }
  }

  async function saveReferralSettings() {
    isSavingReferrals = true;
    try {
      const payload = {
        ...referralConfig,
        base_reward_coins: Math.max(0, parseInt(referralConfig.base_reward_coins, 10) || 0),
        base_reward_spins: Math.max(0, parseInt(referralConfig.base_reward_spins, 10) || 0),
        welcome_bonus_coins: Math.max(0, parseInt(referralConfig.welcome_bonus_coins, 10) || 0),
        welcome_bonus_spins: Math.max(0, parseInt(referralConfig.welcome_bonus_spins, 10) || 0)
      };
      const res = await adminFetch('/admin/bot/referrals', {
        method: 'PUT',
        body: JSON.stringify(payload)
      });
      const data = await res.json();
      if (res.ok) {
        if (data.settings) referralConfig = { ...referralConfig, ...data.settings };
        if (data.telemetry) referralTelemetry = { ...referralTelemetry, ...data.telemetry };
        referralTopList = data.top_referrers || [];
        alert("✅ Referal tizimi sozlamalari muvaffaqiyatli saqlandi va darhol qo'llandi!");
      } else {
        throw new Error(data.detail || "Saqlashda xatolik yuz berdi");
      }
    } catch (e) {
      alert("Xatolik: " + e.message);
    } finally {
      isSavingReferrals = false;
    }
  }

  onMount(async () => {
    if (!$isSubAdmin || hasPermission('can_manage_ai')) {
      await loadAISettings();
    }
    if (!$isSubAdmin || hasPermission('can_manage_bot')) {
      await loadBotMenu();
      await loadSubConfig();
    }
    if (!$isSubAdmin || hasPermission('can_manage_referrals')) {
      await loadReferralSettings();
    }
  });

  async function loadAISettings() {
    try {
      const res = await adminFetch('/admin/bot/ai-settings');
      if (res.ok) {
        const data = await res.json();
        aiSettings = {
          ...aiSettings,
          ...data,
          deepseek_is_locked: true,
          vision_is_locked: true
        };
      }
    } catch (e) {
      console.error("AI sozlamalarini yuklashda xatolik:", e);
    }
  }

  async function saveAISettings() {
    isSavingAI = true;
    try {
      const res = await adminFetch('/admin/bot/ai-settings', {
        method: 'PUT',
        body: JSON.stringify(aiSettings)
      });
      if (res.ok) {
        const data = await res.json();
        if (data.ai_settings) {
          aiSettings = {
            ...aiSettings,
            ...data.ai_settings,
            deepseek_is_locked: true,
            vision_is_locked: true
          };
        } else {
          aiSettings.deepseek_is_locked = true;
          aiSettings.vision_is_locked = true;
        }
        alert("✅ AI sozlamalari va promptlar muvaffaqiyatli saqlandi!");
      } else {
        const err = await res.json();
        throw new Error(err.detail || "Saqlashda xatolik");
      }
    } catch (e) {
      alert("Xatolik: " + e.message);
    } finally {
      isSavingAI = false;
    }
  }

  function unlockAgent(agentKey) {
    if (agentKey === 'deepseek') {
      drafts.deepseek = {
        deepseek_enabled: aiSettings.deepseek_enabled,
        deepseek_prompt_mode: aiSettings.deepseek_prompt_mode,
        deepseek_prompt_text: aiSettings.deepseek_prompt_text,
        deepseek_file_path: aiSettings.deepseek_file_path,
        deepseek_file_name: aiSettings.deepseek_file_name,
        deepseek_file_size: aiSettings.deepseek_file_size,
        deepseek_file_content: aiSettings.deepseek_file_content
      };
      aiSettings.deepseek_is_locked = false;
    } else {
      drafts.vision = {
        vision_enabled: aiSettings.vision_enabled,
        vision_prompt_mode: aiSettings.vision_prompt_mode,
        vision_prompt_text: aiSettings.vision_prompt_text,
        vision_file_path: aiSettings.vision_file_path,
        vision_file_name: aiSettings.vision_file_name,
        vision_file_size: aiSettings.vision_file_size,
        vision_file_content: aiSettings.vision_file_content
      };
      aiSettings.vision_is_locked = false;
    }
  }

  async function saveAgent(agentKey) {
    if (agentKey === 'deepseek') {
      aiSettings.deepseek_is_locked = true;
    } else {
      aiSettings.vision_is_locked = true;
    }
    await saveAISettings();
  }

  function cancelEdit(agentKey) {
    if (agentKey === 'deepseek') {
      if (drafts.deepseek) {
        aiSettings.deepseek_enabled = drafts.deepseek.deepseek_enabled;
        aiSettings.deepseek_prompt_mode = drafts.deepseek.deepseek_prompt_mode;
        aiSettings.deepseek_prompt_text = drafts.deepseek.deepseek_prompt_text;
        aiSettings.deepseek_file_path = drafts.deepseek.deepseek_file_path;
        aiSettings.deepseek_file_name = drafts.deepseek.deepseek_file_name;
        aiSettings.deepseek_file_size = drafts.deepseek.deepseek_file_size;
        aiSettings.deepseek_file_content = drafts.deepseek.deepseek_file_content;
      }
      aiSettings.deepseek_is_locked = true;
    } else {
      if (drafts.vision) {
        aiSettings.vision_enabled = drafts.vision.vision_enabled;
        aiSettings.vision_prompt_mode = drafts.vision.vision_prompt_mode;
        aiSettings.vision_prompt_text = drafts.vision.vision_prompt_text;
        aiSettings.vision_file_path = drafts.vision.vision_file_path;
        aiSettings.vision_file_name = drafts.vision.vision_file_name;
        aiSettings.vision_file_size = drafts.vision.vision_file_size;
        aiSettings.vision_file_content = drafts.vision.vision_file_content;
      }
      aiSettings.vision_is_locked = true;
    }
  }

  async function handleFileUpload(file, agentType) {
    if (!file) return;

    const allowed = ['.txt', '.md', '.pdf', '.docx'];
    const ext = '.' + file.name.split('.').pop().toLowerCase();
    if (!allowed.includes(ext)) {
      alert("Faqat .txt, .md, .pdf, .docx fayllarini yuklashingiz mumkin!");
      return;
    }

    const formData = new FormData();
    formData.append('file', file);
    formData.append('agent_type', agentType);

    if (agentType === 'deepseek') isUploadingDeepSeek = true;
    else isUploadingVision = true;

    try {
      const res = await adminFetch('/admin/bot/upload-prompt-file', {
        method: 'POST',
        body: formData
      });
      const data = await res.json();
      if (res.ok) {
        if (agentType === 'deepseek') {
          aiSettings.deepseek_file_name = data.file_name;
          aiSettings.deepseek_file_size = data.file_size;
          aiSettings.deepseek_file_path = data.file_path;
          aiSettings.deepseek_file_content = data.extracted_text;
        } else {
          aiSettings.vision_file_name = data.file_name;
          aiSettings.vision_file_size = data.file_size;
          aiSettings.vision_file_path = data.file_path;
          aiSettings.vision_file_content = data.extracted_text;
        }
      } else {
        alert("Fayl yuklashda xatolik: " + (data.detail || "Noma'lum xatolik"));
      }
    } catch (e) {
      alert("Xatolik: " + e.message);
    } finally {
      if (agentType === 'deepseek') isUploadingDeepSeek = false;
      else isUploadingVision = false;
    }
  }

  function deleteUploadedFile(agentType) {
    if (!confirm("Yuklangan faylni o'chirishni tasdiqlaysizmi?")) return;
    if (agentType === 'deepseek') {
      aiSettings.deepseek_file_name = null;
      aiSettings.deepseek_file_size = 0;
      aiSettings.deepseek_file_path = null;
      aiSettings.deepseek_file_content = null;
    } else {
      aiSettings.vision_file_name = null;
      aiSettings.vision_file_size = 0;
      aiSettings.vision_file_path = null;
      aiSettings.vision_file_content = null;
    }
  }

  function formatFileSize(bytes) {
    if (!bytes) return '0 B';
    if (bytes < 1024) return bytes + ' B';
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
    return (bytes / (1024 * 1024)).toFixed(2) + ' MB';
  }

  function getLineCount(str) {
    if (!str) return 0;
    return str.split('\n').length;
  }

  async function loadBotMenu() {
    try {
      const res = await adminFetch('/admin/bot/menu');
      if (res.ok) {
        const data = await res.json();
        botButtons = data.buttons || [];
        if (data.server_default_url) serverDefaultUrl = data.server_default_url;
        if (data.available_actions) availableActions = data.available_actions;
      }
    } catch (e) {
      console.error("Bot menyusini yuklashda xatolik:", e);
    }
  }

  async function resetBotMenu() {
    if (!confirm("Barcha bot menyu tugmalarini to'liq standart (original ishlaydigan) holatga qaytarishni tasdiqlaysizmi?")) return;
    isResettingMenu = true;
    try {
      const res = await adminFetch('/admin/bot/menu/reset', { method: 'POST' });
      if (res.ok) {
        const data = await res.json();
        botButtons = data.buttons || [];
        alert("✅ Telegram bot menyusi standart ishchi holatga tiklandi!");
      } else {
        const err = await res.json();
        throw new Error(err.detail || "Xatolik yuz berdi");
      }
    } catch (e) {
      alert("Xatolik: " + e.message);
    } finally {
      isResettingMenu = false;
    }
  }

  async function saveBotMenu() {
    isSavingMenu = true;
    // Auto-fix .ap typos and missing schemes before saving
    botButtons = botButtons.map(b => {
      let payload = (b.payload || '').trim();
      if (b.button_type === 'webapp') {
        if (payload.endsWith('.ap')) payload += 'p';
        if (!payload.startsWith('http://') && !payload.startsWith('https://')) {
          payload = 'https://' + payload;
        }
      } else if (b.button_type === 'action' && !payload) {
        payload = 'play';
      }
      return { ...b, payload };
    });

    try {
      const res = await adminFetch('/admin/bot/menu', {
        method: 'PUT',
        body: JSON.stringify({ buttons: botButtons })
      });
      if (res.ok) {
        const data = await res.json();
        if (data.buttons) botButtons = data.buttons;
        alert("✅ Telegram bot menyusi saqlandi va barcha tugmalar botga darhol muvaffaqiyatli qo'llandi!");
      } else {
        const err = await res.json();
        throw new Error(err.detail || "Saqlashda xatolik");
      }
    } catch (e) {
      alert("Xatolik: " + e.message);
    } finally {
      isSavingMenu = false;
    }
  }

  function addBotButton() {
    botButtons = [
      ...botButtons,
      {
        id: `btn_${Date.now()}`,
        text_uz: "Yangi Tugma",
        text_ru: "Новая Кнопка",
        text_en: "New Button",
        button_type: "action",
        payload: "rules",
        row: botButtons.length,
        is_active: true
      }
    ];
  }

  function removeBotButton(idx) {
    botButtons = botButtons.filter((_, i) => i !== idx);
  }

  async function handleSendBroadcast() {
    if (!broadcastText.trim()) {
      alert("Xabar matnini kiriting!");
      return;
    }

    if (!confirm("Ushbu xabarnomani butun o'yinchilarga tarqatishni tasdiqlaysizmi?")) return;

    isSendingBroadcast = true;
    try {
      const res = await adminFetch('/admin/bot/broadcast', {
        method: 'POST',
        body: JSON.stringify({
          text: broadcastText,
          image_url: broadcastImage || null,
          button_text: broadcastBtnText || null,
          button_url: broadcastBtnUrl || null,
          target_filter: broadcastTarget
        })
      });
      const data = await res.json();
      if (res.ok) {
        alert("✅ Xabarnoma fonga joylashtirildi va Telegram orqali yuborilmoqda!");
        broadcastText = '';
        broadcastImage = '';
        broadcastBtnText = '';
        broadcastBtnUrl = '';
      } else {
        throw new Error(data.detail);
      }
    } catch (e) {
      alert("Xatolik: " + e.message);
    } finally {
      isSendingBroadcast = false;
    }
  }

  // --- Mandatory Subscription Functions ---
  async function loadSubConfig() {
    isLoadingSub = true;
    try {
      const res = await adminFetch('/admin/bot/channels');
      if (res.ok) {
        const data = await res.json();
        subConfig = {
          is_enabled: Boolean(data.is_enabled),
          instruction_text_uz: data.instruction_text_uz || '',
          instruction_text_ru: data.instruction_text_ru || '',
          instruction_text_en: data.instruction_text_en || '',
          not_joined_alert_uz: data.not_joined_alert_uz || '',
          not_joined_alert_ru: data.not_joined_alert_ru || '',
          not_joined_alert_en: data.not_joined_alert_en || '',
          waiting_timer_seconds: data.waiting_timer_seconds || 10,
          waiting_alert_uz: data.waiting_alert_uz || '',
          waiting_alert_ru: data.waiting_alert_ru || '',
          waiting_alert_en: data.waiting_alert_en || '',
          channels: (data.channels || []).map(ch => ({
            ...ch,
            channel_type: ch.channel_type || (ch.url && (ch.url.includes('t.me') || ch.url.startsWith('@')) ? 'telegram' : 'external')
          }))
        };
      }
    } catch (e) {
      console.error("Majburiy obuna sozlamalarini yuklashda xatolik:", e);
    } finally {
      isLoadingSub = false;
    }
  }

  async function saveSubConfig() {
    isSavingSub = true;
    try {
      // Auto-extract chat_ids for telegram channels if missing
      subConfig.channels.forEach(ch => {
        if (ch.channel_type === 'telegram' && !ch.chat_id && ch.url) {
          autoExtractChatId(ch);
        }
      });

      // Ensure that if active channels exist and is_enabled was left false, ask admin
      const hasActiveChannels = subConfig.channels.some(c => c.is_active && (c.url || c.chat_id));
      if (hasActiveChannels && !subConfig.is_enabled) {
        if (confirm("Kanal(lar) kiritilgan, lekin 'Majburiy Obuna' o'chiq holatda. Tizimni faollashtirib (YOQIB) saqlashni xohlaysizmi?")) {
          subConfig.is_enabled = true;
        }
      }

      const res = await adminFetch('/admin/bot/channels', {
        method: 'PUT',
        body: JSON.stringify(subConfig)
      });
      const data = await res.json();
      if (res.ok) {
        if (data.config) {
          subConfig = {
            ...data.config,
            channels: (data.config.channels || []).map(ch => ({
              ...ch,
              channel_type: ch.channel_type || (ch.url && (ch.url.includes('t.me') || ch.url.startsWith('@')) ? 'telegram' : 'external')
            }))
          };
        }
        alert("✅ Majburiy obuna sozlamalari muvaffaqiyatli saqlandi va Telegram botga qo'llandi!");
      } else {
        alert("Xatolik: " + (data.detail || "Saqlab bo'lmadi"));
      }
    } catch (e) {
      alert("Xatolik yuz berdi: " + e.message);
    } finally {
      isSavingSub = false;
    }
  }

  function addChannel(type = 'telegram') {
    const newChan = {
      id: 'chan_' + Date.now(),
      title: type === 'telegram' ? '1-Kanalga a\'zo bo\'lish' : '2-Sahifaga a\'zo bo\'lish',
      url: '',
      channel_type: type,
      chat_id: '',
      is_active: true
    };
    subConfig.channels = [...subConfig.channels, newChan];
    subConfig.is_enabled = true;
    editingChannelId = newChan.id; // Automatically open new channel in edit mode
  }

  function startEditChannel(ch) {
    editingChannelId = ch.id;
  }

  function saveChannelLock(ch) {
    if (ch.channel_type === 'telegram' && !ch.chat_id && ch.url) {
      autoExtractChatId(ch);
    }
    if (ch.url && !ch.url.startsWith('http://') && !ch.url.startsWith('https://')) {
      if (ch.url.startsWith('@')) {
        ch.url = 'https://t.me/' + ch.url.replace(/^@/, '');
      } else {
        ch.url = 'https://' + ch.url;
      }
    }
    subConfig = { ...subConfig };
    editingChannelId = null; // Lock the card back into clean view mode!
  }

  function cancelEditChannel(ch) {
    if (!ch.url && !ch.chat_id) {
      subConfig.channels = subConfig.channels.filter(c => c.id !== ch.id);
    }
    editingChannelId = null;
  }

  function removeChannel(id) {
    if (!confirm("Ushbu kanalni majburiy a'zolik ro'yxatidan o'chirishni tasdiqlaysizmi?")) return;
    subConfig.channels = subConfig.channels.filter(ch => ch.id !== id);
    delete testResults[id];
    testResults = { ...testResults };
  }

  function autoExtractChatId(channel) {
    if (!channel.url) return;
    const val = channel.url.trim();
    if (!channel.chat_id) {
      const match = val.match(/(?:t|telegram)\.me\/([^/?#]+)/i);
      if (match && !match[1].startsWith('+') && match[1].toLowerCase() !== 'joinchat') {
        channel.chat_id = '@' + match[1].replace(/^@/, '');
        subConfig = { ...subConfig };
      } else if (val.startsWith('@')) {
        channel.chat_id = val;
        subConfig = { ...subConfig };
      }
    }
  }

  async function testChannel(channel) {
    if (!channel.url && !channel.chat_id) {
      alert("Iltimos, avval kanal silkasi yoki chat_id sini kiriting!");
      return;
    }
    testingChannelId = channel.id;
    try {
      const res = await adminFetch('/admin/bot/channels/test', {
        method: 'POST',
        body: JSON.stringify({
          chat_id: channel.chat_id || '',
          url: channel.url || ''
        })
      });
      const data = await res.json();
      testResults[channel.id] = data;
      testResults = { ...testResults };
      if (data.ok) {
        if (data.chat_id && !channel.chat_id) {
          channel.chat_id = data.chat_id;
        }
        if (data.title && (!channel.title || channel.title.startsWith('1-Kanal'))) {
          channel.title = data.title;
        }
        subConfig = { ...subConfig };
      }
    } catch (e) {
      testResults[channel.id] = { ok: false, error: e.message };
      testResults = { ...testResults };
    } finally {
      testingChannelId = null;
    }
  }
</script>

<div class="space-y-3 sm:space-y-4">
  <!-- Top Page Header: 🤖 AI VA TELEGRAM BOT BOSHQARUVI -->
  <div class="p-2.5 sm:p-3 rounded-2xl bg-cyber-bunker border border-rose-500/25 flex flex-col sm:flex-row sm:items-center justify-between gap-2 shadow-sm relative overflow-hidden">
    <div class="absolute -right-6 -top-6 w-24 h-24 bg-cyan-500/10 rounded-full blur-2xl pointer-events-none"></div>
    <div class="flex items-center gap-2.5 min-w-0 relative z-10">
      <div class="w-7 h-7 sm:w-8 sm:h-8 rounded-xl bg-cyan-500/10 border border-cyan-500/30 flex items-center justify-center flex-shrink-0 shadow-[0_0_10px_rgba(6,182,212,0.2)]">
        <AdminIcon name="bot" size={15} color="#06b6d4" />
      </div>
      <div class="min-w-0">
        <h2 class="font-headline font-black text-xs sm:text-sm tracking-wider text-slate-100 flex items-center gap-2 truncate">
          <span>🤖 AI VA TELEGRAM BOT BOSHQARUVI</span>
        </h2>
        <p class="text-[10px] sm:text-[11px] font-mono text-slate-400 truncate">
          DeepSeek & Vision promptlari, menyu tugmalari va ommaviy xabarnomalar
        </p>
      </div>
    </div>
    <div class="flex items-center gap-1.5 self-start sm:self-auto flex-shrink-0 font-mono text-[10px] relative z-10">
      <span class="px-2 py-0.5 rounded-lg bg-emerald-500/10 border border-emerald-500/25 text-emerald-400 font-bold flex items-center gap-1">
        <span class="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse"></span>
        AI SYSTEM ONLINE
      </span>
    </div>
  </div>

  <!-- Sub-Tabs Navigation (Smooth Horizontally Scrollable Pills) -->
  <div class="flex items-center gap-1.5 overflow-x-auto no-scrollbar py-1 px-0.5 border-b border-slate-800">
    {#if !$isSubAdmin || hasPermission('can_manage_ai')}
      <button
        type="button"
        on:click={() => activeSubTab = 'ai'}
        class="px-3 py-1.5 rounded-xl text-[11px] font-mono font-bold whitespace-nowrap transition-all flex items-center gap-1.5 {activeSubTab === 'ai' ? 'bg-cyber-cyan text-cyber-void shadow-neon-cyan' : 'text-slate-400 hover:text-slate-200 bg-cyber-bunker/60 border border-slate-800 hover:border-slate-700'}"
      >
        <AdminIcon name="bot" size={14} color={activeSubTab === 'ai' ? '#07090e' : 'currentColor'} />
        <span>AI MASTER KONTROL</span>
      </button>
    {/if}
    {#if !$isSubAdmin || hasPermission('can_manage_bot')}
      <button
        type="button"
        on:click={() => activeSubTab = 'menu'}
        class="px-3 py-1.5 rounded-xl text-[11px] font-mono font-bold whitespace-nowrap transition-all flex items-center gap-1.5 {activeSubTab === 'menu' ? 'bg-cyber-cyan text-cyber-void shadow-neon-cyan' : 'text-slate-400 hover:text-slate-200 bg-cyber-bunker/60 border border-slate-800 hover:border-slate-700'}"
      >
        <AdminIcon name="widgets" size={14} color={activeSubTab === 'menu' ? '#07090e' : 'currentColor'} />
        <span>BOT MENYU TUGMALARI</span>
      </button>
      <button
        type="button"
        on:click={() => activeSubTab = 'channels'}
        class="px-3 py-1.5 rounded-xl text-[11px] font-mono font-bold whitespace-nowrap transition-all flex items-center gap-1.5 {activeSubTab === 'channels' ? 'bg-cyber-cyan text-cyber-void shadow-neon-cyan' : 'text-slate-400 hover:text-slate-200 bg-cyber-bunker/60 border border-slate-800 hover:border-slate-700'}"
      >
        <AdminIcon name="verified_user" size={14} color={activeSubTab === 'channels' ? '#07090e' : 'currentColor'} />
        <span>MAJBURIY OBUNA</span>
        {#if subConfig.is_enabled}
          <span class="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse ml-0.5"></span>
        {/if}
      </button>
    {/if}
    {#if !$isSubAdmin || hasPermission('can_manage_referrals')}
      <button
        type="button"
        on:click={() => activeSubTab = 'referrals'}
        class="px-3 py-1.5 rounded-xl text-[11px] font-mono font-bold whitespace-nowrap transition-all flex items-center gap-1.5 {activeSubTab === 'referrals' ? 'bg-cyber-cyan text-cyber-void shadow-neon-cyan' : 'text-slate-400 hover:text-slate-200 bg-cyber-bunker/60 border border-slate-800 hover:border-slate-700'}"
      >
        <span>👥 REFERAL TIZIMI</span>
        {#if referralConfig.is_enabled}
          <span class="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse ml-0.5"></span>
        {/if}
      </button>
    {/if}
    {#if !$isSubAdmin || hasPermission('can_broadcast')}
      <button
        type="button"
        on:click={() => activeSubTab = 'broadcast'}
        class="px-3 py-1.5 rounded-xl text-[11px] font-mono font-bold whitespace-nowrap transition-all flex items-center gap-1.5 {activeSubTab === 'broadcast' ? 'bg-cyber-cyan text-cyber-void shadow-neon-cyan' : 'text-slate-400 hover:text-slate-200 bg-cyber-bunker/60 border border-slate-800 hover:border-slate-700'}"
      >
        <AdminIcon name="campaign" size={14} color={activeSubTab === 'broadcast' ? '#07090e' : 'currentColor'} />
        <span>OMMAVIY XABARNOMA</span>
      </button>
    {/if}
  </div>

  <!-- TAB 1: AI Master Controls -->
  {#if activeSubTab === 'ai' && (!$isSubAdmin || hasPermission('can_manage_ai'))}
    <div class="p-4 sm:p-5 rounded-2xl bg-cyber-bunker border border-slate-800 space-y-4 sm:space-y-5">
      <!-- Top Save Action Header -->
      <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-800/80 pb-3">
        <div>
          <h3 class="font-headline font-bold text-xs sm:text-sm tracking-wider text-slate-100 flex items-center gap-2">
            <span>AI AGENTLAR MASTER NAZORATI VA PROMPTLAR</span>
          </h3>
          <p class="text-[11px] font-mono text-slate-400 mt-0.5">
            DeepSeek Bosh Hakam va Vision Anti-Cheat AI agentlarining promptlari hamda master kalitlarini boshqaring.
          </p>
        </div>
        <button
          type="button"
          on:click={saveAISettings}
          disabled={isSavingAI}
          class="px-3.5 py-1.5 rounded-xl bg-cyber-cyan hover:bg-cyber-cyan/90 text-cyber-void text-[11px] font-mono font-bold shadow-neon-cyan transition-all flex items-center justify-center gap-1.5 self-start sm:self-auto flex-shrink-0"
        >
          {#if isSavingAI}
            <div class="w-3 h-3 border-2 border-cyber-void border-t-transparent rounded-full animate-spin"></div>
            <span>Saqlanmoqda...</span>
          {:else}
            <span>💾 Saqlash</span>
          {/if}
        </button>
      </div>

      <!-- Agent Cards Stacked Vertically ('Tagmatag') in Mobile/Sub-Admin -->
      <div class="grid {$isSubAdmin ? 'grid-cols-1' : 'grid-cols-1 lg:grid-cols-2'} gap-4 sm:gap-6">
        <!-- AGENT 1: DeepSeek Bosh Hakam AI Card -->
        <div class="p-3.5 sm:p-5 rounded-2xl bg-cyber-void border border-slate-800 space-y-4 shadow-xl relative flex flex-col justify-between">
          <div class="space-y-4">
            <!-- Card Header -->
            <div class="flex flex-wrap items-center justify-between gap-2.5 border-b border-slate-800/80 pb-3">
              <div class="flex items-center gap-2.5">
                <div class="w-9 h-9 rounded-xl bg-cyan-500/10 border border-cyan-500/30 flex items-center justify-center text-cyan-400 font-bold text-base flex-shrink-0">
                  🤖
                </div>
                <div>
                  <div class="flex items-center gap-2 flex-wrap">
                    <h4 class="font-headline font-bold text-xs sm:text-sm text-slate-100">DeepSeek Bosh Hakam AI</h4>
                    {#if aiSettings.deepseek_enabled}
                      <span class="px-2 py-0.5 rounded-full text-[9px] font-mono font-bold bg-emerald-500/20 text-emerald-400 border border-emerald-500/30">FAOL</span>
                    {:else}
                      <span class="px-2 py-0.5 rounded-full text-[9px] font-mono font-bold bg-rose-500/20 text-rose-400 border border-rose-500/30">O'CHIRILGAN</span>
                    {/if}
                  </div>
                  <p class="text-[10px] font-mono text-slate-400 mt-0.5">Telegram botdagi 1v1 TDM qoidalar maslahatchisi</p>
                </div>
              </div>

              <!-- Status Badge & Editing Controls -->
              <div class="flex items-center gap-1.5 flex-wrap">
                {#if aiSettings.deepseek_is_locked}
                  <span class="px-2 py-1 rounded-lg text-[10px] font-mono font-bold bg-amber-500/10 text-amber-400 border border-amber-500/30 flex items-center gap-1">
                    🔒 QULFLANGAN
                  </span>
                  <button
                    type="button"
                    on:click={() => unlockAgent('deepseek')}
                    class="px-2.5 py-1 rounded-lg bg-cyber-cyan/10 hover:bg-cyber-cyan/20 text-cyber-cyan border border-cyber-cyan/40 text-[11px] font-mono font-bold transition-all flex items-center gap-1"
                  >
                    ✏️ Tahrirlash
                  </button>
                {:else}
                  <span class="px-2 py-1 rounded-lg text-[10px] font-mono font-bold bg-emerald-500/10 text-emerald-400 border border-emerald-500/30 flex items-center gap-1">
                    🔓 TAHRIRLASHDA
                  </span>
                  <button
                    type="button"
                    on:click={() => saveAgent('deepseek')}
                    class="px-2.5 py-1 rounded-lg bg-emerald-500 hover:bg-emerald-600 text-slate-950 font-mono font-bold text-[11px] transition-all flex items-center gap-1 shadow-md shadow-emerald-500/20"
                  >
                    💾 Saqlash
                  </button>
                  <button
                    type="button"
                    on:click={() => cancelEdit('deepseek')}
                    class="px-2.5 py-1 rounded-lg bg-rose-500/20 hover:bg-rose-500/30 text-rose-300 border border-rose-500/40 text-[11px] font-mono font-bold transition-all flex items-center gap-1"
                  >
                    ❌ Bekor qilish
                  </button>
                {/if}
              </div>
            </div>

            <!-- Master Switch Inline Checkbox -->
            <div class="flex items-center justify-between p-2.5 rounded-xl bg-cyber-bunker border border-slate-800">
              <span class="text-xs font-mono text-slate-200">Agent Master yoqish / o'chirish:</span>
              <label class="relative inline-flex items-center cursor-pointer gap-2">
                <input
                  type="checkbox"
                  bind:checked={aiSettings.deepseek_enabled}
                  disabled={aiSettings.deepseek_is_locked}
                  class="w-4 h-4 accent-cyber-cyan cursor-pointer disabled:opacity-50"
                />
                <span class="text-[11px] font-mono font-bold {aiSettings.deepseek_enabled ? 'text-emerald-400' : 'text-slate-400'}">
                  {aiSettings.deepseek_enabled ? "FAOL" : "O'CHIRILGAN"}
                </span>
              </label>
            </div>

            <!-- Mode Selector (2 variants) -->
            <div class="space-y-1.5">
              <span class="block text-[10px] font-mono text-slate-400 font-bold uppercase tracking-wider">Prompt Rejimi:</span>
              <div class="grid grid-cols-2 gap-1.5 p-1 rounded-xl bg-cyber-bunker border border-slate-800">
                <button
                  type="button"
                  on:click={() => !aiSettings.deepseek_is_locked && (aiSettings.deepseek_prompt_mode = 'text')}
                  disabled={aiSettings.deepseek_is_locked}
                  class="py-1.5 px-2.5 rounded-lg text-[11px] font-mono font-bold transition-all flex items-center justify-center gap-1.5 {aiSettings.deepseek_prompt_mode === 'text' ? 'bg-cyber-cyan text-cyber-void shadow-neon-cyan' : 'text-slate-400 hover:text-white'} disabled:opacity-60"
                >
                  <span>📝 Matn kiritish</span>
                </button>
                <button
                  type="button"
                  on:click={() => !aiSettings.deepseek_is_locked && (aiSettings.deepseek_prompt_mode = 'file')}
                  disabled={aiSettings.deepseek_is_locked}
                  class="py-1.5 px-2.5 rounded-lg text-[11px] font-mono font-bold transition-all flex items-center justify-center gap-1.5 {aiSettings.deepseek_prompt_mode === 'file' ? 'bg-cyber-cyan text-cyber-void shadow-neon-cyan' : 'text-slate-400 hover:text-white'} disabled:opacity-60"
                >
                  <span>📄 Fayl biriktirish</span>
                </button>
              </div>
            </div>

            <!-- Mode 1: Text Mode Editor -->
            {#if aiSettings.deepseek_prompt_mode === 'text'}
              <div class="space-y-1.5">
                <div class="flex items-center justify-between">
                  <label for="deepseek-text-area" class="text-[10px] font-mono text-slate-300 font-bold tracking-wider">SYSTEM PROMPT MATNI:</label>
                  <span class="text-[9px] font-mono text-emerald-400 font-bold">High-Contrast Text</span>
                </div>
                <textarea
                  id="deepseek-text-area"
                  rows="9"
                  bind:value={aiSettings.deepseek_prompt_text}
                  disabled={aiSettings.deepseek_is_locked}
                  placeholder="DeepSeek system promptini shu yerga kiriting..."
                  class="w-full p-3 bg-slate-950 text-slate-100 border border-slate-700 rounded-xl text-xs font-mono leading-relaxed focus:border-cyber-cyan focus:ring-1 focus:ring-cyber-cyan focus:outline-none disabled:bg-slate-900/90 disabled:text-slate-300 shadow-inner resize-y transition-colors"
                ></textarea>

                <!-- Character & Line Count Footer -->
                <div class="flex items-center justify-between px-1 text-[10px] font-mono text-slate-400">
                  <span>Belgilar soni: <strong class="text-cyber-cyan">{(aiSettings.deepseek_prompt_text || '').length.toLocaleString()}</strong></span>
                  <span>Qatorlar: <strong class="text-slate-200">{getLineCount(aiSettings.deepseek_prompt_text)}</strong></span>
                </div>
              </div>

            <!-- Mode 2: File Mode Uploader -->
            {:else}
              <div class="space-y-2.5">
                <label for="deepseek-file-input" class="block text-[10px] font-mono text-slate-300 font-bold tracking-wider">PROMPT FAYLI YUKLASH (.txt, .md, .pdf, .docx):</label>

                <input
                  id="deepseek-file-input"
                  type="file"
                  accept=".txt,.md,.pdf,.docx"
                  bind:this={deepseekFileInput}
                  on:change={(e) => handleFileUpload(e.target.files[0], 'deepseek')}
                  class="hidden"
                />

                <div
                  role="button"
                  tabindex="0"
                  on:dragover|preventDefault={() => dragOverDeepSeek = true}
                  on:dragleave|preventDefault={() => dragOverDeepSeek = false}
                  on:drop|preventDefault={(e) => { dragOverDeepSeek = false; handleFileUpload(e.dataTransfer.files[0], 'deepseek'); }}
                  on:keydown={(e) => (e.key === 'Enter' || e.key === ' ') && !aiSettings.deepseek_is_locked && deepseekFileInput.click()}
                  class="border-2 border-dashed rounded-xl p-4 text-center transition-all {dragOverDeepSeek ? 'border-cyber-cyan bg-cyber-cyan/10' : 'border-slate-700 bg-cyber-bunker hover:border-slate-600'} {aiSettings.deepseek_is_locked ? 'opacity-60 cursor-not-allowed' : 'cursor-pointer'}"
                  on:click={() => !aiSettings.deepseek_is_locked && deepseekFileInput.click()}
                >
                  {#if isUploadingDeepSeek}
                    <div class="flex flex-col items-center gap-1.5 py-2">
                      <div class="w-4 h-4 border-2 border-cyber-cyan border-t-transparent rounded-full animate-spin"></div>
                      <span class="text-[11px] font-mono text-cyber-cyan">Fayl yuklanmoqda...</span>
                    </div>
                  {:else}
                    <div class="space-y-1 py-1">
                      <div class="text-xl">📄</div>
                      <div class="text-xs font-mono font-bold text-slate-200">Faylni tanlang yoki sudrab kelib tashlang</div>
                      <div class="text-[10px] font-mono text-slate-400">Ruxsat: <span class="text-cyber-cyan">.txt, .md, .pdf, .docx</span></div>
                    </div>
                  {/if}
                </div>

                {#if aiSettings.deepseek_file_name}
                  <div class="p-3 rounded-xl bg-cyber-bunker border border-slate-800 space-y-2">
                    <div class="flex items-center justify-between gap-2 flex-wrap">
                      <div>
                        <div class="text-xs font-mono font-bold text-slate-100 flex items-center gap-1.5 truncate">
                          <span>📎</span>
                          <span class="truncate">{aiSettings.deepseek_file_name}</span>
                        </div>
                        <div class="text-[10px] font-mono text-slate-400 mt-0.5">
                          Hajmi: <span class="text-slate-200 font-bold">{formatFileSize(aiSettings.deepseek_file_size)}</span> | 
                          Belgilar: <span class="text-cyber-cyan font-bold">{(aiSettings.deepseek_file_content || '').length.toLocaleString()}</span>
                        </div>
                      </div>
                      {#if !aiSettings.deepseek_is_locked}
                        <div class="flex gap-1.5">
                          <button
                            type="button"
                            on:click={() => deepseekFileInput.click()}
                            class="px-2 py-1 rounded bg-slate-800 hover:bg-slate-700 text-[10px] font-mono text-slate-300 border border-slate-700"
                          >
                            🔄 Almashtirish
                          </button>
                          <button
                            type="button"
                            on:click={() => deleteUploadedFile('deepseek')}
                            class="px-2 py-1 rounded bg-rose-500/20 hover:bg-rose-500/30 text-[10px] font-mono text-rose-300 border border-rose-500/40"
                          >
                            🗑️ O'chirish
                          </button>
                        </div>
                      {/if}
                    </div>

                    <div>
                      <div class="text-[10px] font-mono text-slate-400 mb-1 font-bold">FAYLDAN OLINGAN SHABLON (PREVIEW):</div>
                      <div class="p-2.5 bg-slate-950 text-emerald-400 border border-slate-800 rounded-lg text-[11px] font-mono max-h-32 overflow-y-auto whitespace-pre-line shadow-inner">
                        {aiSettings.deepseek_file_content || "Fayl matni yuklanmagan."}
                      </div>
                    </div>
                  </div>
                {/if}
              </div>
            {/if}
          </div>
        </div>

        <!-- AGENT 2: OpenAI GPT-4o Vision Anti-Cheat Card -->
        <div class="p-3.5 sm:p-5 rounded-2xl bg-cyber-void border border-slate-800 space-y-4 shadow-xl relative flex flex-col justify-between">
          <div class="space-y-4">
            <!-- Card Header -->
            <div class="flex flex-wrap items-center justify-between gap-2.5 border-b border-slate-800/80 pb-3">
              <div class="flex items-center gap-2.5">
                <div class="w-9 h-9 rounded-xl bg-purple-500/10 border border-purple-500/30 flex items-center justify-center text-purple-400 font-bold text-base flex-shrink-0">
                  👁️
                </div>
                <div>
                  <div class="flex items-center gap-2 flex-wrap">
                    <h4 class="font-headline font-bold text-xs sm:text-sm text-slate-100">OpenAI GPT-4o Vision Anti-Cheat</h4>
                    {#if aiSettings.vision_enabled}
                      <span class="px-2 py-0.5 rounded-full text-[9px] font-mono font-bold bg-emerald-500/20 text-emerald-400 border border-emerald-500/30">FAOL</span>
                    {:else}
                      <span class="px-2 py-0.5 rounded-full text-[9px] font-mono font-bold bg-rose-500/20 text-rose-400 border border-rose-500/30">O'CHIRILGAN</span>
                    {/if}
                  </div>
                  <p class="text-[10px] font-mono text-slate-400 mt-0.5">Skrinshotlar va 4 xonali kodlarni tekshirish</p>
                </div>
              </div>

              <!-- Status Badge & Editing Controls -->
              <div class="flex items-center gap-1.5 flex-wrap">
                {#if aiSettings.vision_is_locked}
                  <span class="px-2 py-1 rounded-lg text-[10px] font-mono font-bold bg-amber-500/10 text-amber-400 border border-amber-500/30 flex items-center gap-1">
                    🔒 QULFLANGAN
                  </span>
                  <button
                    type="button"
                    on:click={() => unlockAgent('vision')}
                    class="px-2.5 py-1 rounded-lg bg-cyber-cyan/10 hover:bg-cyber-cyan/20 text-cyber-cyan border border-cyber-cyan/40 text-[11px] font-mono font-bold transition-all flex items-center gap-1"
                  >
                    ✏️ Tahrirlash
                  </button>
                {:else}
                  <span class="px-2 py-1 rounded-lg text-[10px] font-mono font-bold bg-emerald-500/10 text-emerald-400 border border-emerald-500/30 flex items-center gap-1">
                    🔓 TAHRIRLASHDA
                  </span>
                  <button
                    type="button"
                    on:click={() => saveAgent('vision')}
                    class="px-2.5 py-1 rounded-lg bg-emerald-500 hover:bg-emerald-600 text-slate-950 font-mono font-bold text-[11px] transition-all flex items-center gap-1 shadow-md shadow-emerald-500/20"
                  >
                    💾 Saqlash
                  </button>
                  <button
                    type="button"
                    on:click={() => cancelEdit('vision')}
                    class="px-2.5 py-1 rounded-lg bg-rose-500/20 hover:bg-rose-500/30 text-rose-300 border border-rose-500/40 text-[11px] font-mono font-bold transition-all flex items-center gap-1"
                  >
                    ❌ Bekor qilish
                  </button>
                {/if}
              </div>
            </div>

            <!-- Master Switch Inline Checkbox -->
            <div class="flex items-center justify-between p-2.5 rounded-xl bg-cyber-bunker border border-slate-800">
              <span class="text-xs font-mono text-slate-200">Agent Master yoqish / o'chirish:</span>
              <label class="relative inline-flex items-center cursor-pointer gap-2">
                <input
                  type="checkbox"
                  bind:checked={aiSettings.vision_enabled}
                  disabled={aiSettings.vision_is_locked}
                  class="w-4 h-4 accent-cyber-cyan cursor-pointer disabled:opacity-50"
                />
                <span class="text-[11px] font-mono font-bold {aiSettings.vision_enabled ? 'text-emerald-400' : 'text-slate-400'}">
                  {aiSettings.vision_enabled ? "FAOL" : "O'CHIRILGAN"}
                </span>
              </label>
            </div>

            <!-- Mode Selector (2 variants) -->
            <div class="space-y-1.5">
              <span class="block text-[10px] font-mono text-slate-400 font-bold uppercase tracking-wider">Prompt Rejimi:</span>
              <div class="grid grid-cols-2 gap-1.5 p-1 rounded-xl bg-cyber-bunker border border-slate-800">
                <button
                  type="button"
                  on:click={() => !aiSettings.vision_is_locked && (aiSettings.vision_prompt_mode = 'text')}
                  disabled={aiSettings.vision_is_locked}
                  class="py-1.5 px-2.5 rounded-lg text-[11px] font-mono font-bold transition-all flex items-center justify-center gap-1.5 {aiSettings.vision_prompt_mode === 'text' ? 'bg-cyber-cyan text-cyber-void shadow-neon-cyan' : 'text-slate-400 hover:text-white'} disabled:opacity-60"
                >
                  <span>📝 Matn kiritish</span>
                </button>
                <button
                  type="button"
                  on:click={() => !aiSettings.vision_is_locked && (aiSettings.vision_prompt_mode = 'file')}
                  disabled={aiSettings.vision_is_locked}
                  class="py-1.5 px-2.5 rounded-lg text-[11px] font-mono font-bold transition-all flex items-center justify-center gap-1.5 {aiSettings.vision_prompt_mode === 'file' ? 'bg-cyber-cyan text-cyber-void shadow-neon-cyan' : 'text-slate-400 hover:text-white'} disabled:opacity-60"
                >
                  <span>📄 Fayl biriktirish</span>
                </button>
              </div>
            </div>

            <!-- Mode 1: Text Mode Editor -->
            {#if aiSettings.vision_prompt_mode === 'text'}
              <div class="space-y-1.5">
                <div class="flex items-center justify-between">
                  <label for="vision-text-area" class="text-[10px] font-mono text-slate-300 font-bold tracking-wider">SYSTEM PROMPT MATNI:</label>
                  <span class="text-[9px] font-mono text-emerald-400 font-bold">High-Contrast Text</span>
                </div>
                <textarea
                  id="vision-text-area"
                  rows="9"
                  bind:value={aiSettings.vision_prompt_text}
                  disabled={aiSettings.vision_is_locked}
                  placeholder="GPT-4o Vision system promptini shu yerga kiriting..."
                  class="w-full p-3 bg-slate-950 text-slate-100 border border-slate-700 rounded-xl text-xs font-mono leading-relaxed focus:border-cyber-cyan focus:ring-1 focus:ring-cyber-cyan focus:outline-none disabled:bg-slate-900/90 disabled:text-slate-300 shadow-inner resize-y transition-colors"
                ></textarea>

                <!-- Character & Line Count Footer -->
                <div class="flex items-center justify-between px-1 text-[10px] font-mono text-slate-400">
                  <span>Belgilar soni: <strong class="text-cyber-cyan">{(aiSettings.vision_prompt_text || '').length.toLocaleString()}</strong></span>
                  <span>Qatorlar: <strong class="text-slate-200">{getLineCount(aiSettings.vision_prompt_text)}</strong></span>
                </div>
              </div>

            <!-- Mode 2: File Mode Uploader -->
            {:else}
              <div class="space-y-2.5">
                <label for="vision-file-input" class="block text-[10px] font-mono text-slate-300 font-bold tracking-wider">PROMPT FAYLI YUKLASH (.txt, .md, .pdf, .docx):</label>

                <input
                  id="vision-file-input"
                  type="file"
                  accept=".txt,.md,.pdf,.docx"
                  bind:this={visionFileInput}
                  on:change={(e) => handleFileUpload(e.target.files[0], 'vision')}
                  class="hidden"
                />

                <div
                  role="button"
                  tabindex="0"
                  on:dragover|preventDefault={() => dragOverVision = true}
                  on:dragleave|preventDefault={() => dragOverVision = false}
                  on:drop|preventDefault={(e) => { dragOverVision = false; handleFileUpload(e.dataTransfer.files[0], 'vision'); }}
                  on:keydown={(e) => (e.key === 'Enter' || e.key === ' ') && !aiSettings.vision_is_locked && visionFileInput.click()}
                  class="border-2 border-dashed rounded-xl p-4 text-center transition-all {dragOverVision ? 'border-cyber-cyan bg-cyber-cyan/10' : 'border-slate-700 bg-cyber-bunker hover:border-slate-600'} {aiSettings.vision_is_locked ? 'opacity-60 cursor-not-allowed' : 'cursor-pointer'}"
                  on:click={() => !aiSettings.vision_is_locked && visionFileInput.click()}
                >
                  {#if isUploadingVision}
                    <div class="flex flex-col items-center gap-1.5 py-2">
                      <div class="w-4 h-4 border-2 border-cyber-cyan border-t-transparent rounded-full animate-spin"></div>
                      <span class="text-[11px] font-mono text-cyber-cyan">Fayl yuklanmoqda...</span>
                    </div>
                  {:else}
                    <div class="space-y-1 py-1">
                      <div class="text-xl">📄</div>
                      <div class="text-xs font-mono font-bold text-slate-200">Faylni tanlang yoki sudrab kelib tashlang</div>
                      <div class="text-[10px] font-mono text-slate-400">Ruxsat: <span class="text-cyber-cyan">.txt, .md, .pdf, .docx</span></div>
                    </div>
                  {/if}
                </div>

                {#if aiSettings.vision_file_name}
                  <div class="p-3 rounded-xl bg-cyber-bunker border border-slate-800 space-y-2">
                    <div class="flex items-center justify-between gap-2 flex-wrap">
                      <div>
                        <div class="text-xs font-mono font-bold text-slate-100 flex items-center gap-1.5 truncate">
                          <span>📎</span>
                          <span class="truncate">{aiSettings.vision_file_name}</span>
                        </div>
                        <div class="text-[10px] font-mono text-slate-400 mt-0.5">
                          Hajmi: <span class="text-slate-200 font-bold">{formatFileSize(aiSettings.vision_file_size)}</span> | 
                          Belgilar: <span class="text-cyber-cyan font-bold">{(aiSettings.vision_file_content || '').length.toLocaleString()}</span>
                        </div>
                      </div>
                      {#if !aiSettings.vision_is_locked}
                        <div class="flex gap-1.5">
                          <button
                            type="button"
                            on:click={() => visionFileInput.click()}
                            class="px-2 py-1 rounded bg-slate-800 hover:bg-slate-700 text-[10px] font-mono text-slate-300 border border-slate-700"
                          >
                            🔄 Almashtirish
                          </button>
                          <button
                            type="button"
                            on:click={() => deleteUploadedFile('vision')}
                            class="px-2 py-1 rounded bg-rose-500/20 hover:bg-rose-500/30 text-[10px] font-mono text-rose-300 border border-rose-500/40"
                          >
                            🗑️ O'chirish
                          </button>
                        </div>
                      {/if}
                    </div>

                    <div>
                      <div class="text-[10px] font-mono text-slate-400 mb-1 font-bold">FAYLDAN OLINGAN SHABLON (PREVIEW):</div>
                      <div class="p-2.5 bg-slate-950 text-emerald-400 border border-slate-800 rounded-lg text-[11px] font-mono max-h-32 overflow-y-auto whitespace-pre-line shadow-inner">
                        {aiSettings.vision_file_content || "Fayl matni yuklanmagan."}
                      </div>
                    </div>
                  </div>
                {/if}
              </div>
            {/if}
          </div>
        </div>
      </div>
    </div>

  <!-- TAB 2: Bot Menu Buttons -->
  {:else if activeSubTab === 'menu' && (!$isSubAdmin || hasPermission('can_manage_bot'))}
    <div class="space-y-4">
      <!-- Top Action Bar -->
      <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-2.5 pb-2 border-b border-slate-800">
        <div>
          <h3 class="font-headline font-bold text-xs sm:text-sm tracking-wider text-slate-100 flex items-center gap-2">
            <span>TELEGRAM BOT ASOSIY MENYU TUGMALARI</span>
            <span class="px-2 py-0.5 rounded-full text-[9px] font-mono bg-cyan-500/20 text-cyan-300 border border-cyan-500/30">REAL-TIME SYNC</span>
          </h3>
          <p class="text-[10px] font-mono text-slate-400 mt-0.5">
            Bot chatida foydalanuvchilarga ko'rinadigan Reply Keyboard tugmalari va ularning harakatlari
          </p>
        </div>
        <div class="flex items-center gap-2 self-start sm:self-auto flex-wrap">
          <button
            type="button"
            on:click={resetBotMenu}
            disabled={isResettingMenu}
            class="px-2.5 py-1.5 rounded-xl bg-amber-500/10 hover:bg-amber-500/20 text-amber-300 border border-amber-500/30 text-[11px] font-mono font-bold flex items-center gap-1.5 transition-colors"
            title="Barcha tugmalarni original ishlaydigan standart holatga qaytarish"
          >
            <span>🔄 Standartga Qaytarish</span>
          </button>
          <button
            type="button"
            on:click={addBotButton}
            class="px-3 py-1.5 rounded-xl bg-cyber-armor hover:bg-slate-700 text-[11px] font-mono font-bold text-cyber-cyan border border-cyber-cyan/30 flex items-center gap-1.5 transition-colors"
          >
            <AdminIcon name="add" size={13} color="#00f0ff" />
            <span>Tugma Qo'shish</span>
          </button>
          <button
            type="button"
            on:click={saveBotMenu}
            disabled={isSavingMenu}
            class="px-3.5 py-1.5 rounded-xl bg-cyber-cyan hover:bg-cyber-cyan/90 text-cyber-void text-[11px] font-mono font-bold transition-colors shadow-neon-cyan flex items-center gap-1.5"
          >
            {#if isSavingMenu}
              <div class="w-3 h-3 border-2 border-cyber-void border-t-transparent rounded-full animate-spin"></div>
              <span>Saqlanmoqda...</span>
            {:else}
              <span>💾 Saqlash va Qo'llash</span>
            {/if}
          </button>
        </div>
      </div>

      <!-- Quick Guidance Banner -->
      <div class="p-3 rounded-xl bg-cyber-void border border-slate-800 text-[11px] font-mono space-y-1 text-slate-300">
        <div class="text-cyber-cyan font-bold flex items-center gap-1.5">
          <span>💡 QO'LLANMA VA TUGMALAR ISHLASH PRINSIPi:</span>
        </div>
        <div class="grid grid-cols-1 md:grid-cols-3 gap-2 pt-1 text-[10px]">
          <div class="p-2 rounded-lg bg-cyber-bunker border border-slate-800/80">
            <span class="text-emerald-400 font-bold">1. WebApp URL:</span>
            <p class="text-slate-400 mt-0.5">Telegram ichida Mini App-ni ochadi. URL to'liq bo'lishi shart (<code class="text-slate-200">https://...</code>). Domen xatosiga (.ap) yo'l qo'ymang.</p>
          </div>
          <div class="p-2 rounded-lg bg-cyber-bunker border border-slate-800/80">
            <span class="text-cyan-400 font-bold">2. Bot Action:</span>
            <p class="text-slate-400 mt-0.5">Chat ichida funksiyalarni chaqiradi: <code class="text-slate-200">profile</code>, <code class="text-slate-200">leaderboard</code>, <code class="text-slate-200">rules</code>, <code class="text-slate-200">settings</code>, <code class="text-slate-200">ai_assistant</code>.</p>
          </div>
          <div class="p-2 rounded-lg bg-cyber-bunker border border-slate-800/80">
            <span class="text-purple-400 font-bold">3. External Link:</span>
            <p class="text-slate-400 mt-0.5">Tashqi havolalar (Telegram kanal, qo'llab-quvvatlash guruhi). Foydalanuvchiga bitta bosishda inline havola taqdim etiladi.</p>
          </div>
        </div>
      </div>

      <!-- Buttons Grid -->
      <div class="grid {$isSubAdmin ? 'grid-cols-1' : 'grid-cols-1 md:grid-cols-2'} gap-3">
        {#each botButtons as btn, idx}
          <div class="p-3.5 rounded-xl bg-cyber-bunker border border-slate-800 space-y-3 relative overflow-hidden transition-all hover:border-slate-700">
            <!-- Header -->
            <div class="flex items-center justify-between border-b border-slate-800 pb-2">
              <div class="flex items-center gap-2">
                <span class="text-[10px] font-mono text-cyber-cyan font-bold">TUGMA #{idx + 1}</span>
                <span class="px-1.5 py-0.5 rounded text-[9px] font-mono font-bold {btn.button_type === 'webapp' ? 'bg-emerald-500/20 text-emerald-400 border border-emerald-500/30' : btn.button_type === 'action' ? 'bg-cyan-500/20 text-cyan-400 border border-cyan-500/30' : 'bg-purple-500/20 text-purple-400 border border-purple-500/30'}">
                  {btn.button_type.toUpperCase()}
                </span>
                <span class="text-[9px] font-mono text-slate-500 truncate max-w-[120px]">({btn.id})</span>
              </div>
              <button
                type="button"
                on:click={() => removeBotButton(idx)}
                class="text-rose-400 hover:text-rose-300 p-1 rounded hover:bg-rose-500/10 transition-colors"
                title="Tugmani o'chirish"
              >
                <AdminIcon name="delete" size={13} color="#f43f5e" />
              </button>
            </div>

            <!-- Multilingual Labels -->
            <div class="grid grid-cols-3 gap-2">
              <div>
                <label for="btn-uz-{idx}" class="block text-[9px] font-mono text-slate-400 mb-0.5">Matn (UZ)</label>
                <input id="btn-uz-{idx}" type="text" bind:value={btn.text_uz} class="w-full px-2 py-1.5 bg-cyber-void border border-slate-700 rounded-lg text-xs font-mono text-slate-200 focus:border-cyber-cyan focus:outline-none" />
              </div>
              <div>
                <label for="btn-ru-{idx}" class="block text-[9px] font-mono text-slate-400 mb-0.5">Matn (RU)</label>
                <input id="btn-ru-{idx}" type="text" bind:value={btn.text_ru} class="w-full px-2 py-1.5 bg-cyber-void border border-slate-700 rounded-lg text-xs font-mono text-slate-200 focus:border-cyber-cyan focus:outline-none" />
              </div>
              <div>
                <label for="btn-en-{idx}" class="block text-[9px] font-mono text-slate-400 mb-0.5">Matn (EN)</label>
                <input id="btn-en-{idx}" type="text" bind:value={btn.text_en} class="w-full px-2 py-1.5 bg-cyber-void border border-slate-700 rounded-lg text-xs font-mono text-slate-200 focus:border-cyber-cyan focus:outline-none" />
              </div>
            </div>

            <!-- Type and Payload Controls -->
            <div class="grid grid-cols-1 sm:grid-cols-2 gap-2.5 pt-1">
              <div>
                <label for="btn-type-{idx}" class="block text-[9px] font-mono text-slate-400 mb-0.5">Tugma Turi</label>
                <select id="btn-type-{idx}" bind:value={btn.button_type} class="w-full px-2 py-1.5 bg-cyber-void border border-slate-700 rounded-lg text-xs font-mono text-slate-200 focus:border-cyber-cyan focus:outline-none">
                  <option value="webapp">WebApp URL (Mini App ochish)</option>
                  <option value="action">Bot Action (Chatda buyruq)</option>
                  <option value="url">External Link (Tashqi havola)</option>
                </select>
              </div>

              <div>
                {#if btn.button_type === 'action'}
                  <label for="btn-action-{idx}" class="block text-[9px] font-mono text-slate-400 mb-0.5">Bajariladigan Harakat (Action)</label>
                  <select
                    id="btn-action-{idx}"
                    bind:value={btn.payload}
                    class="w-full px-2 py-1.5 bg-cyber-void border border-cyan-500/40 rounded-lg text-xs font-mono text-cyan-300 focus:border-cyber-cyan focus:outline-none"
                  >
                    {#each availableActions as act}
                      <option value={act.value}>{act.label} ({act.value})</option>
                    {/each}
                    <option value="custom">✏️ Boshqa maxsus...</option>
                  </select>
                {:else if btn.button_type === 'webapp'}
                  <div class="flex items-center justify-between mb-0.5">
                    <label for="btn-payload-{idx}" class="block text-[9px] font-mono text-slate-400">WebApp URL</label>
                    <button
                      type="button"
                      on:click={() => btn.payload = serverDefaultUrl}
                      class="text-[9px] font-mono text-cyber-cyan hover:underline"
                      title="Hozirgi server manzilini qo'yish"
                    >
                      🌐 Server URL
                    </button>
                  </div>
                  <input
                    id="btn-payload-{idx}"
                    type="text"
                    bind:value={btn.payload}
                    placeholder="https://..."
                    class="w-full px-2 py-1.5 bg-cyber-void border {btn.payload && (btn.payload.endsWith('.ap') || !btn.payload.startsWith('http')) ? 'border-amber-500 text-amber-200' : 'border-slate-700 text-slate-200'} rounded-lg text-xs font-mono focus:border-cyber-cyan focus:outline-none"
                  />
                  {#if btn.payload && btn.payload.endsWith('.ap')}
                    <p class="text-[9px] font-mono text-amber-400 mt-1">⚠️ '.ap' xato! Saqlanganda avtomatik '.app' qilinadi.</p>
                  {/if}
                {:else}
                  <label for="btn-payload-url-{idx}" class="block text-[9px] font-mono text-slate-400 mb-0.5">Tashqi Havola (URL)</label>
                  <input
                    id="btn-payload-url-{idx}"
                    type="text"
                    bind:value={btn.payload}
                    placeholder="https://t.me/..."
                    class="w-full px-2 py-1.5 bg-cyber-void border border-slate-700 rounded-lg text-xs font-mono text-slate-200 focus:border-cyber-cyan focus:outline-none"
                  />
                {/if}
              </div>
            </div>
          </div>
        {/each}
      </div>

      <!-- Telegram Live Keyboard Preview -->
      <div class="p-4 rounded-2xl bg-cyber-void border border-slate-800 space-y-3">
        <div class="flex items-center justify-between">
          <span class="text-[11px] font-mono text-slate-300 font-bold flex items-center gap-1.5">
            <span>📱</span>
            <span>TELEGRAM CHAT KLAVIATURASI (LIVE PREVIEW)</span>
          </span>
          <span class="text-[10px] font-mono text-slate-500">Foydalanuvchi ekrani ko'rinishi</span>
        </div>

        <div class="max-w-md mx-auto p-3.5 rounded-2xl bg-[#17212b] border border-[#242f3d] space-y-2 shadow-2xl">
          <!-- Mock chat message -->
          <div class="p-2.5 rounded-xl bg-[#182533] text-[11px] font-sans text-slate-200 border border-slate-700/40">
            👋 <strong>PUBG Mobile 1v1 Arena Bot</strong>
            <p class="text-[10px] text-slate-400 mt-0.5">Kerakli bo'limni tanlang:</p>
          </div>

          <!-- Mock Telegram Keyboard Buttons -->
          <div class="space-y-1.5 pt-1">
            {#if botButtons.length > 0}
              <!-- 1st button (usually play full width) -->
              <div class="w-full py-2 px-3 rounded-lg bg-[#2b5278] hover:bg-[#325d88] text-white text-xs font-medium text-center shadow flex items-center justify-center gap-1.5">
                <span>{botButtons[0].text_uz || botButtons[0].text_en}</span>
                {#if botButtons[0].button_type === 'webapp'}
                  <span class="text-[9px] px-1 bg-white/20 rounded font-mono">WEBAPP</span>
                {/if}
              </div>

              <!-- Remaining buttons in pairs of 2 -->
              <div class="grid grid-cols-2 gap-1.5">
                {#each botButtons.slice(1) as btn}
                  <div class="py-2 px-2.5 rounded-lg bg-[#242f3d] hover:bg-[#2b394a] text-slate-100 text-[11px] font-medium text-center truncate shadow flex items-center justify-center gap-1">
                    <span class="truncate">{btn.text_uz || btn.text_en}</span>
                    {#if btn.button_type === 'webapp'}
                      <span class="text-[8px] px-1 bg-emerald-500/30 text-emerald-300 rounded font-mono">APP</span>
                    {/if}
                  </div>
                {/each}
              </div>
            {/if}
          </div>
        </div>
      </div>
    </div>

  <!-- TAB 2.5: Majburiy Obuna (Channels & External Links) -->
  {:else if activeSubTab === 'channels' && (!$isSubAdmin || hasPermission('can_manage_bot'))}
    <div class="space-y-4 sm:space-y-5">
      <!-- 1. Header & Master Controls -->
      <div class="p-4 sm:p-5 rounded-2xl bg-cyber-bunker border border-slate-800">
        <div class="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <div class="flex items-center gap-2 mb-1">
              <h3 class="font-headline font-bold text-xs sm:text-sm tracking-wider text-slate-100 flex items-center gap-2">
                <span>📢 TELEGRAM VA IJTIMOIY TARMOQLAR MAJBURIY OBUNA TIZIMI</span>
              </h3>
              <span class="px-2 py-0.5 rounded text-[9px] font-mono font-bold {subConfig.is_enabled ? 'bg-emerald-500/20 text-emerald-400 border border-emerald-500/40' : 'bg-slate-700/50 text-slate-400 border border-slate-700'}">
                {subConfig.is_enabled ? 'FAOL (YOQILGAN)' : "O'CHIRILGAN"}
              </span>
            </div>
            <p class="text-[11px] font-mono text-slate-400">
              Telegram kanallari hamda tashqi havolalar (Instagram, TikTok, YouTube) bo'yicha majburiy a'zolikni boshqarish.
            </p>
          </div>

          <!-- Controls: Switch, Add Buttons, Save -->
          <div class="flex flex-wrap items-center gap-2">
            <!-- Master Toggle Button -->
            <button
              type="button"
              on:click={() => subConfig.is_enabled = !subConfig.is_enabled}
              class="flex items-center gap-2 px-3 py-2 rounded-xl border transition-all select-none {subConfig.is_enabled ? 'bg-emerald-500/15 border-emerald-500/50 shadow-[0_0_12px_rgba(16,185,129,0.25)]' : 'bg-cyber-surface border-slate-800 hover:border-slate-700'}"
            >
              <div class="w-8 h-4 rounded-full relative transition-colors {subConfig.is_enabled ? 'bg-emerald-500' : 'bg-slate-700'}">
                <div class="w-3 h-3 bg-white rounded-full absolute top-0.5 transition-all {subConfig.is_enabled ? 'left-4.5' : 'left-0.5'}"></div>
              </div>
              <span class="text-[11px] font-mono font-bold {subConfig.is_enabled ? 'text-emerald-400' : 'text-slate-400'}">
                {subConfig.is_enabled ? 'MAJBURIY OBUNA: FAOL' : "MAJBURIY OBUNA: O'CHIQ"}
              </span>
            </button>

            <!-- Add Telegram Channel -->
            <button
              type="button"
              on:click={() => addChannel('telegram')}
              class="px-3 py-2 rounded-xl bg-sky-500/15 hover:bg-sky-500/25 border border-sky-500/40 text-sky-400 font-headline font-bold text-xs tracking-wider transition-all flex items-center gap-1.5"
            >
              <AdminIcon name="add" size={14} />
              <span>+ TELEGRAM KANAL</span>
            </button>

            <!-- Add External Link (Instagram/YouTube/TikTok) -->
            <button
              type="button"
              on:click={() => addChannel('external')}
              class="px-3 py-2 rounded-xl bg-purple-500/15 hover:bg-purple-500/25 border border-purple-500/40 text-purple-400 font-headline font-bold text-xs tracking-wider transition-all flex items-center gap-1.5"
            >
              <AdminIcon name="add" size={14} />
              <span>+ TASHQI HAVOLA (INSTAGRAM/YOUTUBE)</span>
            </button>

            <!-- Save Button -->
            <button
              type="button"
              on:click={saveSubConfig}
              disabled={isSavingSub}
              class="px-4 py-2 rounded-xl bg-cyber-cyan hover:bg-cyber-cyan/90 text-cyber-void font-headline font-black text-xs tracking-wider shadow-neon-cyan transition-all flex items-center gap-1.5 disabled:opacity-50"
            >
              {#if isSavingSub}
                <div class="w-3.5 h-3.5 border-2 border-cyber-void border-t-transparent rounded-full animate-spin"></div>
                <span>SAQLANMOQDA...</span>
              {:else}
                <AdminIcon name="save" size={14} />
                <span>SAQLASH</span>
              {/if}
            </button>
          </div>
        </div>
      </div>

      <!-- 2. Notification & Message Editor (3 Categories + 3 Languages) -->
      <div class="p-4 sm:p-5 rounded-2xl bg-cyber-bunker border border-slate-800 space-y-3.5">
        <!-- Message Category Tabs -->
        <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-slate-800 pb-3">
          <div class="flex items-center gap-1.5 overflow-x-auto">
            <button
              type="button"
              on:click={() => subMessageTab = 'instructions'}
              class="px-3 py-1.5 rounded-xl text-xs font-mono font-bold transition-all flex items-center gap-1.5 {subMessageTab === 'instructions' ? 'bg-cyber-cyan text-cyber-void shadow-neon-cyan font-black' : 'text-slate-400 bg-cyber-surface hover:text-slate-200'}"
            >
              <span>💬</span>
              <span>1. KO'RSATMA XABARI</span>
            </button>
            <button
              type="button"
              on:click={() => subMessageTab = 'not_joined'}
              class="px-3 py-1.5 rounded-xl text-xs font-mono font-bold transition-all flex items-center gap-1.5 {subMessageTab === 'not_joined' ? 'bg-rose-500 text-white font-black' : 'text-slate-400 bg-cyber-surface hover:text-slate-200'}"
            >
              <span>❌</span>
              <span>2. RAD ETISH OGOHLANTIRISHI</span>
            </button>
            <button
              type="button"
              on:click={() => subMessageTab = 'waiting'}
              class="px-3 py-1.5 rounded-xl text-xs font-mono font-bold transition-all flex items-center gap-1.5 {subMessageTab === 'waiting' ? 'bg-amber-500 text-slate-900 font-black' : 'text-slate-400 bg-cyber-surface hover:text-slate-200'}"
            >
              <span>⏳</span>
              <span>3. AQLI KUTISH TAYMERI</span>
            </button>
          </div>

          <!-- Language Selector -->
          <div class="flex items-center gap-1 self-end sm:self-auto">
            <button
              type="button"
              on:click={() => subLangTab = 'uz'}
              class="px-2.5 py-1 rounded-lg text-[10px] font-mono font-bold transition-all {subLangTab === 'uz' ? 'bg-cyber-cyan text-cyber-void font-black' : 'text-slate-400 bg-cyber-surface hover:text-slate-200'}"
            >
              🇺🇿 UZ
            </button>
            <button
              type="button"
              on:click={() => subLangTab = 'ru'}
              class="px-2.5 py-1 rounded-lg text-[10px] font-mono font-bold transition-all {subLangTab === 'ru' ? 'bg-cyber-cyan text-cyber-void font-black' : 'text-slate-400 bg-cyber-surface hover:text-slate-200'}"
            >
              🇷🇺 RU
            </button>
            <button
              type="button"
              on:click={() => subLangTab = 'en'}
              class="px-2.5 py-1 rounded-lg text-[10px] font-mono font-bold transition-all {subLangTab === 'en' ? 'bg-cyber-cyan text-cyber-void font-black' : 'text-slate-400 bg-cyber-surface hover:text-slate-200'}"
            >
              🇬🇧 EN
            </button>
          </div>
        </div>

        <!-- 1. Instruction Text -->
        {#if subMessageTab === 'instructions'}
          <div>
            <div class="text-[11px] font-mono text-slate-400 mb-1.5">
              Foydalanuvchi botga start berganida yoki xabar yozganida chatda chiqadigan asosiy ko'rsatma matni:
            </div>
            {#if subLangTab === 'uz'}
              <textarea
                bind:value={subConfig.instruction_text_uz}
                rows="3"
                placeholder="O'zbekcha ko'rsatma matni..."
                class="w-full px-3.5 py-2.5 rounded-xl bg-cyber-void border border-slate-700 focus:border-cyber-cyan text-slate-100 text-xs font-mono resize-none focus:outline-none transition-colors"
              ></textarea>
            {:else if subLangTab === 'ru'}
              <textarea
                bind:value={subConfig.instruction_text_ru}
                rows="3"
                placeholder="Русский текст инструкции..."
                class="w-full px-3.5 py-2.5 rounded-xl bg-cyber-void border border-slate-700 focus:border-cyber-cyan text-slate-100 text-xs font-mono resize-none focus:outline-none transition-colors"
              ></textarea>
            {:else if subLangTab === 'en'}
              <textarea
                bind:value={subConfig.instruction_text_en}
                rows="3"
                placeholder="English instruction text..."
                class="w-full px-3.5 py-2.5 rounded-xl bg-cyber-void border border-slate-700 focus:border-cyber-cyan text-slate-100 text-xs font-mono resize-none focus:outline-none transition-colors"
              ></textarea>
            {/if}
          </div>

        <!-- 2. Not Joined Alert Text -->
        {:else if subMessageTab === 'not_joined'}
          <div>
            <div class="text-[11px] font-mono text-slate-400 mb-1.5">
              Foydalanuvchi to'liq a'zo bo'lmasdan «✅ A'zolikni tekshirish» tugmasini bosganida chiqadigan popup ogohlantirish:
            </div>
            {#if subLangTab === 'uz'}
              <textarea
                bind:value={subConfig.not_joined_alert_uz}
                rows="3"
                placeholder="❌ Siz hali barcha ko'rsatilgan havolalarga a'zo bo'lmadingiz!..."
                class="w-full px-3.5 py-2.5 rounded-xl bg-cyber-void border border-slate-700 focus:border-cyber-cyan text-slate-100 text-xs font-mono resize-none focus:outline-none transition-colors"
              ></textarea>
            {:else if subLangTab === 'ru'}
              <textarea
                bind:value={subConfig.not_joined_alert_ru}
                rows="3"
                placeholder="❌ Вы еще не подписались на все указанные каналы!..."
                class="w-full px-3.5 py-2.5 rounded-xl bg-cyber-void border border-slate-700 focus:border-cyber-cyan text-slate-100 text-xs font-mono resize-none focus:outline-none transition-colors"
              ></textarea>
            {:else if subLangTab === 'en'}
              <textarea
                bind:value={subConfig.not_joined_alert_en}
                rows="3"
                placeholder="❌ You haven't subscribed to all required channels yet!..."
                class="w-full px-3.5 py-2.5 rounded-xl bg-cyber-void border border-slate-700 focus:border-cyber-cyan text-slate-100 text-xs font-mono resize-none focus:outline-none transition-colors"
              ></textarea>
            {/if}
          </div>

        <!-- 3. Smart Waiting Timer & Alert -->
        {:else if subMessageTab === 'waiting'}
          <div class="space-y-3">
            <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-2 p-3 rounded-xl bg-cyber-void border border-slate-800">
              <div>
                <span class="text-xs font-mono font-bold text-slate-200 block">KUTISH TAYMERI DAVOMIYLIGI (SONIYALARDA)</span>
                <span class="text-[10px] font-mono text-slate-400">Tashqi havolalar (Instagram, YouTube) tekshiruvi uchun foydalanuvchiga beriladigan tekshiruv vaqti</span>
              </div>
              <div class="flex items-center gap-2">
                <input
                  type="number"
                  min="3"
                  max="60"
                  bind:value={subConfig.waiting_timer_seconds}
                  class="w-20 px-3 py-1.5 rounded-lg bg-cyber-surface border border-slate-700 focus:border-amber-400 text-amber-400 text-center font-mono font-bold text-xs focus:outline-none"
                />
                <span class="text-xs font-mono text-slate-400">soniya</span>
              </div>
            </div>

            <div>
              <div class="text-[11px] font-mono text-slate-400 mb-1.5">
                Kutish vaqtida «Tekshirish» bosilganda chiqadigan xabar (<b>&#123;seconds&#125;</b> avtomatik qolgan soniyani ko'rsatadi):
              </div>
              {#if subLangTab === 'uz'}
                <textarea
                  bind:value={subConfig.waiting_alert_uz}
                  rows="2"
                  placeholder="⏳ Obunalar tekshirilmoqda... Iltimos havolalarga obuna bo'ling va {seconds} soniyadan so'ng qayta bosing."
                  class="w-full px-3.5 py-2.5 rounded-xl bg-cyber-void border border-slate-700 focus:border-amber-400 text-slate-100 text-xs font-mono resize-none focus:outline-none transition-colors"
                ></textarea>
              {:else if subLangTab === 'ru'}
                <textarea
                  bind:value={subConfig.waiting_alert_ru}
                  rows="2"
                  placeholder="⏳ Проверка подписок... Пожалуйста, убедитесь в подписке и повторите через {seconds} сек."
                  class="w-full px-3.5 py-2.5 rounded-xl bg-cyber-void border border-slate-700 focus:border-amber-400 text-slate-100 text-xs font-mono resize-none focus:outline-none transition-colors"
                ></textarea>
              {:else if subLangTab === 'en'}
                <textarea
                  bind:value={subConfig.waiting_alert_en}
                  rows="2"
                  placeholder="⏳ Verifying subscriptions... Please join and try again in {seconds} seconds."
                  class="w-full px-3.5 py-2.5 rounded-xl bg-cyber-void border border-slate-700 focus:border-amber-400 text-slate-100 text-xs font-mono resize-none focus:outline-none transition-colors"
                ></textarea>
              {/if}
            </div>
          </div>
        {/if}

        <div class="text-[10px] font-mono text-slate-500">
          * Telegram Markdown teglari (qalin **matn**, kursiv *matn*) qo'llab-quvvatlanadi
        </div>
      </div>

      <!-- 3. Majburiy Kanallar Mini-Qismi (View & Edit Modes) -->
      <div class="p-4 sm:p-5 rounded-2xl bg-cyber-void border border-slate-800 space-y-4">
        <!-- Section Header -->
        <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-800/80 pb-3">
          <div>
            <div class="flex items-center gap-2">
              <span class="text-base text-amber-400">📢</span>
              <h3 class="text-xs sm:text-sm font-headline font-black text-slate-100 tracking-wider uppercase">
                MAJBURIY KANALLAR ({subConfig.channels.length})
              </h3>
            </div>
            <p class="text-[11px] font-mono text-slate-400 mt-0.5">
              Foydalanuvchi barcha faol kanallarga obuna bo'lishi shart. Agar kanaldan chiqib ketsa, bot va Mini App darhol bloklanadi.
            </p>
          </div>

          <!-- Quick Add Buttons -->
          <div class="flex items-center gap-2 flex-wrap">
            <button
              type="button"
              on:click={() => addChannel('telegram')}
              class="px-3 py-1.5 rounded-xl bg-sky-500/15 hover:bg-sky-500/25 border border-sky-500/40 text-sky-400 font-headline font-bold text-xs tracking-wider transition-all flex items-center gap-1 active:scale-95"
            >
              <AdminIcon name="add" size={13} />
              <span>+ TELEGRAM KANAL</span>
            </button>
            <button
              type="button"
              on:click={() => addChannel('external')}
              class="px-3 py-1.5 rounded-xl bg-purple-500/15 hover:bg-purple-500/25 border border-purple-500/40 text-purple-400 font-headline font-bold text-xs tracking-wider transition-all flex items-center gap-1 active:scale-95"
            >
              <AdminIcon name="add" size={13} />
              <span>+ TASHQI HAVOLA</span>
            </button>
          </div>
        </div>

        {#if subConfig.channels.length === 0}
          <div class="p-8 rounded-2xl bg-cyber-bunker border border-dashed border-slate-800 text-center flex flex-col items-center justify-center gap-3">
            <div class="w-12 h-12 rounded-xl bg-cyber-surface border border-slate-700 flex items-center justify-center text-slate-500">
              <AdminIcon name="verified_user" size={24} />
            </div>
            <div>
              <p class="font-headline font-bold text-slate-300 text-xs sm:text-sm">Hozircha majburiy kanallar kiritilmagan</p>
              <p class="text-[11px] font-mono text-slate-500 mt-1">Telegram kanal yoki tashqi ijtimoiy tarmoq qo'shish uchun yuqoridagi tugmalarni bosing</p>
            </div>
            <div class="flex items-center gap-2">
              <button
                type="button"
                on:click={() => addChannel('telegram')}
                class="px-3.5 py-2 rounded-xl bg-sky-500/15 hover:bg-sky-500/25 border border-sky-500/40 text-sky-400 font-headline font-bold text-xs tracking-wider transition-all flex items-center gap-1.5"
              >
                <AdminIcon name="add" size={14} />
                <span>+ TELEGRAM KANAL</span>
              </button>
              <button
                type="button"
                on:click={() => addChannel('external')}
                class="px-3.5 py-2 rounded-xl bg-purple-500/15 hover:bg-purple-500/25 border border-purple-500/40 text-purple-400 font-headline font-bold text-xs tracking-wider transition-all flex items-center gap-1.5"
              >
                <AdminIcon name="add" size={14} />
                <span>+ TASHQI HAVOLA</span>
              </button>
            </div>
          </div>
        {:else}
          <div class="space-y-3">
            {#each subConfig.channels as ch, index (ch.id)}
              {#if editingChannelId === ch.id}
                <!-- ==================== EDIT MODE (Tahrirlash Oynasi) ==================== -->
                <div class="p-4 sm:p-5 rounded-2xl bg-cyber-bunker border-2 border-cyber-cyan/70 shadow-xl shadow-cyber-cyan/10 space-y-3.5 relative transition-all animate-fadeIn">
                  <!-- Header in Edit Mode -->
                  <div class="flex items-center justify-between border-b border-slate-800 pb-2.5">
                    <div class="flex items-center gap-2">
                      <span class="w-6 h-6 rounded-lg bg-cyber-cyan/20 border border-cyber-cyan/50 text-cyber-cyan font-mono font-bold text-[11px] flex items-center justify-center">
                        #{index + 1}
                      </span>
                      <span class="text-xs font-headline font-bold text-cyber-cyan tracking-wider uppercase">
                        ✏️ Kanal Sozlamalarini Tahrirlash
                      </span>
                    </div>

                    <div class="flex items-center gap-2">
                      <!-- Active Toggle -->
                      <label class="flex items-center gap-1.5 cursor-pointer select-none">
                        <input
                          type="checkbox"
                          bind:checked={ch.is_active}
                          class="sr-only peer"
                        />
                        <div class="w-7 h-3.5 bg-slate-700 peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[1px] after:left-[1px] after:bg-white after:border-gray-300 after:border after:rounded-full after:h-3 after:w-3 after:transition-all peer-checked:bg-cyber-cyan relative"></div>
                        <span class="text-[10px] font-mono {ch.is_active ? 'text-cyber-cyan font-bold' : 'text-slate-500'}">
                          {ch.is_active ? 'Faol' : 'Nofaol'}
                        </span>
                      </label>
                    </div>
                  </div>

                  <!-- Form Fields -->
                  <div class="grid grid-cols-1 md:grid-cols-3 gap-3">
                    <div>
                      <span class="block text-[10px] font-mono text-slate-400 mb-1">
                        KANAL TURI
                      </span>
                      <select
                        bind:value={ch.channel_type}
                        class="w-full px-3 py-2 rounded-xl bg-cyber-void border border-slate-700 text-xs font-mono text-slate-200 focus:outline-none focus:border-cyber-cyan"
                      >
                        <option value="telegram">✈️ Telegram Kanal / Guruh</option>
                        <option value="external">🌐 Tashqi (Instagram / YouTube / TikTok)</option>
                      </select>
                    </div>

                    <div>
                      <span class="block text-[10px] font-mono text-slate-400 mb-1">
                        TUGMA NOMI (BOT CHATIDA KO'RINADI)
                      </span>
                      <input
                        type="text"
                        bind:value={ch.title}
                        placeholder="Masalan: 1-Kanalga a'zo bo'lish"
                        class="w-full px-3 py-2 rounded-xl bg-cyber-void border border-slate-700 focus:border-cyber-cyan text-slate-100 text-xs font-mono focus:outline-none transition-colors"
                      />
                    </div>

                    <div>
                      <span class="block text-[10px] font-mono text-slate-400 mb-1">
                        HAVOLA (URL / SILKA)
                      </span>
                      <input
                        type="text"
                        bind:value={ch.url}
                        on:blur={() => autoExtractChatId(ch)}
                        placeholder={ch.channel_type === 'external' ? 'https://instagram.com/...' : 'https://t.me/kanal_nomi'}
                        class="w-full px-3 py-2 rounded-xl bg-cyber-void border border-slate-700 focus:border-cyber-cyan text-slate-100 text-xs font-mono focus:outline-none transition-colors"
                      />
                    </div>
                  </div>

                  {#if ch.channel_type === 'telegram'}
                    <div class="flex flex-col sm:flex-row sm:items-center gap-2 pt-1">
                      <div class="flex-1">
                        <span class="block text-[10px] font-mono text-slate-400 mb-1">
                          KANAL ID YOKI USERNAME (@kanal yoki -100...)
                        </span>
                        <input
                          type="text"
                          bind:value={ch.chat_id}
                          placeholder="@kanal_nomi yoki -100123456789"
                          class="w-full px-3 py-2 rounded-xl bg-cyber-void border border-slate-700 focus:border-cyber-cyan text-slate-100 text-xs font-mono focus:outline-none transition-colors"
                        />
                      </div>
                      <div class="sm:pt-5">
                        <button
                          type="button"
                          on:click={() => testChannel(ch)}
                          disabled={testingChannelId === ch.id}
                          class="px-3.5 py-2 rounded-xl bg-cyber-surface hover:bg-slate-700 border border-slate-600 text-slate-200 font-mono text-xs font-bold flex items-center gap-1.5 transition-colors disabled:opacity-50"
                          title="Kanal va Bot Adminlik holatini tekshirish"
                        >
                          {#if testingChannelId === ch.id}
                            <div class="w-3.5 h-3.5 border-2 border-cyber-cyan border-t-transparent rounded-full animate-spin"></div>
                          {:else}
                            <AdminIcon name="refresh" size={13} />
                          {/if}
                          <span>TEKSHIRISH</span>
                        </button>
                      </div>
                    </div>
                  {/if}

                  <!-- Real-time Test Diagnostic Badge for Telegram channels -->
                  {#if ch.channel_type === 'telegram' && testResults[ch.id]}
                    <div class="pt-1">
                      {#if testResults[ch.id].ok}
                        <div class="p-2.5 rounded-xl bg-emerald-500/10 border border-emerald-500/30 text-emerald-300 text-[11px] font-mono flex items-start gap-2">
                          <span class="text-emerald-400 font-bold">✅</span>
                          <div class="flex-1 min-w-0">
                            <div class="font-bold text-emerald-400">
                              Ulandi: {testResults[ch.id].title} ({testResults[ch.id].username ? '@' + testResults[ch.id].username : testResults[ch.id].chat_id})
                            </div>
                            <div class="text-[10px] text-emerald-300/80 mt-0.5">
                              {testResults[ch.id].member_count ? testResults[ch.id].member_count + " a'zo | " : ""}
                              {#if testResults[ch.id].is_bot_admin}
                                <span class="text-emerald-400 font-bold">Bot ushbu kanalda ADMIN ({testResults[ch.id].bot_status}) - A'zolik tekshiruvi xatosiz ishlaydi!</span>
                              {:else}
                                <span class="text-amber-400 font-bold">⚠️ DIQQAT: Bot ushbu kanalda admin emas! Telegram API a'zolikni to'liq tekshira olishi uchun botni kanalga admin qiling.</span>
                              {/if}
                            </div>
                          </div>
                        </div>
                      {:else}
                        <div class="p-2.5 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-300 text-[11px] font-mono flex items-start gap-2">
                          <span class="text-rose-400 font-bold">❌</span>
                          <div class="flex-1 min-w-0">
                            <span class="font-bold text-rose-400">Kanalga ulanishda xatolik:</span> {testResults[ch.id].error}
                          </div>
                        </div>
                      {/if}
                    </div>
                  {/if}

                  <!-- Edit Actions: Save (Lock) & Cancel -->
                  <div class="flex items-center justify-end gap-2 pt-2 border-t border-slate-800">
                    <button
                      type="button"
                      on:click={() => cancelEditChannel(ch)}
                      class="px-3.5 py-1.5 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-300 font-mono text-xs font-bold transition-all"
                    >
                      Bekor Qilish
                    </button>
                    <button
                      type="button"
                      on:click={() => saveChannelLock(ch)}
                      class="px-4 py-1.5 rounded-xl bg-cyber-cyan hover:bg-cyber-cyan/90 text-slate-950 font-headline font-bold text-xs tracking-wider transition-all flex items-center gap-1.5 shadow-md shadow-cyber-cyan/20 active:scale-95"
                    >
                      <AdminIcon name="check" size={13} />
                      <span>SAQLASH (QULFLASH)</span>
                    </button>
                  </div>
                </div>
              {:else}
                <!-- ==================== VIEW MODE (Qulflangan / Saqlangan Ko'rinish) ==================== -->
                <div class="p-3.5 sm:p-4 rounded-2xl bg-cyber-bunker border border-slate-800 hover:border-slate-700 transition-all flex flex-col sm:flex-row sm:items-center justify-between gap-3 relative">
                  <!-- Left: Channel Info -->
                  <div class="flex items-center gap-3 min-w-0">
                    <span class="w-8 h-8 rounded-xl bg-cyber-surface border border-slate-700 text-slate-300 font-mono font-bold text-xs flex items-center justify-center flex-shrink-0">
                      #{index + 1}
                    </span>
                    <div class="min-w-0 space-y-1">
                      <div class="flex items-center gap-2 flex-wrap">
                        <span class="font-headline font-bold text-xs sm:text-sm text-slate-100 truncate">
                          {ch.title || "Nomsiz Havola"}
                        </span>
                        <span class="px-2 py-0.5 rounded text-[9px] font-mono font-bold {ch.channel_type === 'external' ? 'bg-purple-500/20 text-purple-300 border border-purple-500/40' : 'bg-sky-500/20 text-sky-300 border border-sky-500/40'}">
                          {ch.channel_type === 'external' ? '🌐 TASHQI' : '✈️ TELEGRAM'}
                        </span>
                        {#if ch.is_active}
                          <span class="px-1.5 py-0.5 rounded bg-emerald-500/15 border border-emerald-500/30 text-emerald-400 text-[9px] font-mono font-bold">FAOL</span>
                        {:else}
                          <span class="px-1.5 py-0.5 rounded bg-slate-700 border border-slate-600 text-slate-400 text-[9px] font-mono">NOFAOL</span>
                        {/if}
                      </div>

                      <div class="flex items-center gap-2 text-[11px] font-mono text-slate-400 flex-wrap">
                        {#if ch.url}
                          <a href={ch.url} target="_blank" rel="noopener noreferrer" class="text-sky-400 hover:underline flex items-center gap-1 truncate max-w-[200px] sm:max-w-[320px]">
                            <span>🔗 {ch.url}</span>
                          </a>
                        {/if}
                        {#if ch.chat_id}
                          <span class="text-slate-500">•</span>
                          <span class="text-slate-300 bg-cyber-void px-2 py-0.5 rounded border border-slate-700/60 text-[10px]">
                            ID: {ch.chat_id}
                          </span>
                        {/if}
                      </div>
                    </div>
                  </div>

                  <!-- Right: Action Buttons (Tahrirlash, Tekshirish, O'chirish) -->
                  <div class="flex items-center gap-1.5 self-end sm:self-center flex-shrink-0">
                    {#if ch.channel_type === 'telegram'}
                      <button
                        type="button"
                        on:click={() => testChannel(ch)}
                        disabled={testingChannelId === ch.id}
                        class="px-2.5 py-1.5 rounded-xl bg-cyber-surface hover:bg-slate-700 border border-slate-600 text-slate-200 font-mono text-[10px] font-bold flex items-center gap-1 transition-colors disabled:opacity-50"
                        title="Bot Adminlik holatini tekshirish"
                      >
                        {#if testingChannelId === ch.id}
                          <div class="w-3 h-3 border-2 border-cyber-cyan border-t-transparent rounded-full animate-spin"></div>
                        {:else}
                          <AdminIcon name="refresh" size={12} />
                        {/if}
                        <span>TEKSHIRISH</span>
                      </button>
                    {/if}

                    <button
                      type="button"
                      on:click={() => startEditChannel(ch)}
                      class="px-3 py-1.5 rounded-xl bg-amber-500/15 hover:bg-amber-500/25 border border-amber-500/40 text-amber-400 font-mono text-[10px] font-bold flex items-center gap-1 transition-all active:scale-95"
                      title="Kanal sozlamalarini tahrirlash"
                    >
                      <AdminIcon name="edit" size={12} />
                      <span>TAHRIRLASH</span>
                    </button>

                    <button
                      type="button"
                      on:click={() => removeChannel(ch.id)}
                      class="w-7 h-7 rounded-xl bg-rose-500/10 hover:bg-rose-500/20 border border-rose-500/30 text-rose-400 flex items-center justify-center transition-colors active:scale-95"
                      title="Kanalni o'chirish"
                    >
                      <AdminIcon name="delete" size={13} />
                    </button>
                  </div>
                </div>
              {/if}
            {/each}
          </div>
        {/if}
      </div>

      <!-- 4. Telegram Interactive Live Preview Simulator -->
      <div class="p-4 sm:p-5 rounded-2xl bg-cyber-bunker border border-slate-800 space-y-3">
        <div class="flex items-center justify-between border-b border-slate-800 pb-2">
          <span class="text-xs font-headline font-bold text-slate-300 flex items-center gap-2">
            <span>📱 TELEGRAM CHAT KO'RINISHI (JONLI PREVIEW)</span>
          </span>
          <span class="text-[10px] font-mono text-cyan-400 font-bold">
            FOYDALANUVCHIDA BARCHA TUGMALAR BIR XIL CHIQADI
          </span>
        </div>

        <div class="max-w-[420px] mx-auto bg-[#18222d] border border-[#243343] rounded-2xl p-4 shadow-xl text-slate-100 font-sans space-y-3">
          <!-- Bot Message Bubble -->
          <div class="bg-[#213040] rounded-2xl rounded-tl-sm p-3.5 space-y-2 border border-[#2c3e53]">
            <div class="flex items-center gap-2">
              <div class="w-6 h-6 rounded-full bg-cyan-500/20 text-cyan-400 text-xs font-bold flex items-center justify-center font-mono">
                FX
              </div>
              <span class="text-xs font-bold text-cyan-400 font-mono">Fx TDM Bot</span>
            </div>
            <p class="text-xs text-slate-200 whitespace-pre-line leading-relaxed">
              {subConfig.instruction_text_uz || "⚠️ Botdan to'liq foydalanish uchun quyidagi rasmiy havolalarga a'zo bo'ling!"}
            </p>
          </div>

          <!-- Channel Inline Link Buttons - Uniform & Clean -->
          <div class="space-y-1.5">
            {#if subConfig.channels.filter(c => c.is_active).length === 0}
              <div class="w-full py-2.5 rounded-xl bg-[#2b3a4a] text-slate-400 text-xs text-center font-medium border border-[#3b4c5e]">
                👉 [Hali faol havolalar qo'shilmagan]
              </div>
            {:else}
              {#each subConfig.channels.filter(c => c.is_active) as ch}
                <!-- All buttons look 100% uniform without platform icons leaked -->
                <div class="w-full py-2.5 px-3 rounded-xl bg-[#2b3a4a] hover:bg-[#344659] text-white text-xs font-medium border border-[#3b4c5e] flex items-center justify-center gap-1.5 cursor-pointer">
                  <span>👉</span>
                  <span class="truncate">{ch.title || "Havola"}</span>
                </div>
              {/each}
            {/if}

            <!-- Verification Action Button -->
            <div class="w-full py-2.5 px-3 rounded-xl bg-[#2392df] hover:bg-[#2083c9] text-white text-xs font-bold flex items-center justify-center gap-1.5 cursor-pointer shadow-md">
              <span>✅ A'zolikni tekshirish</span>
            </div>
          </div>
        </div>

        <div class="grid grid-cols-1 sm:grid-cols-2 gap-2 text-[11px] font-mono">
          <div class="p-3 rounded-xl bg-sky-500/10 border border-sky-500/20 text-sky-300 flex items-start gap-2">
            <span class="text-sky-400 text-sm">✈️</span>
            <div>
              <span class="font-bold text-sky-400">Telegram Kanallari:</span> Bot foydalanuvchilarning a'zoligini Telegram API orqali qat'iy tekshiradi. Bot kanalda Admin bo'lishi shart.
            </div>
          </div>
          <div class="p-3 rounded-xl bg-purple-500/10 border border-purple-500/20 text-purple-300 flex items-start gap-2">
            <span class="text-purple-400 text-sm">🌐</span>
            <div>
              <span class="font-bold text-purple-400">Tashqi Havolalar (Instagram/YT/TT):</span> Tugmalar bir xil ko'rinadi va aqlli o'tish hamda {subConfig.waiting_timer_seconds || 10}s kutish taymeri orqali 100% xatosiz tasdiqlanadi.
            </div>
          </div>
        </div>
      </div>
    </div>

  <!-- TAB 3: Broadcast Mailing -->
  {:else if activeSubTab === 'broadcast' && (!$isSubAdmin || hasPermission('can_broadcast'))}
    <div class="grid {$isSubAdmin ? 'grid-cols-1' : 'grid-cols-1 lg:grid-cols-2'} gap-4 sm:gap-6">
      <!-- Composer Form -->
      <div class="p-4 sm:p-5 rounded-2xl bg-cyber-bunker border border-slate-800 space-y-3.5">
        <h3 class="font-headline font-bold text-xs sm:text-sm tracking-wider text-slate-100 flex items-center gap-2">
          <AdminIcon name="campaign" size={16} color="#00f0ff" />
          <span>XABARNOMA MUHARRIRI</span>
        </h3>

        <div>
          <label for="broadcast-body-text" class="block text-[10px] font-mono text-slate-300 mb-1 font-bold">XABAR MATNI (HTML teglari qo'llab-quvvatlanadi)</label>
          <textarea
            id="broadcast-body-text"
            rows="4"
            bind:value={broadcastText}
            placeholder="Hurmatli o'yinchilar! Yangi haftalik chempionat boshlandi..."
            class="w-full p-3 bg-cyber-void border border-slate-700 rounded-xl text-xs font-mono text-slate-100 focus:border-cyber-cyan focus:outline-none"
          ></textarea>
        </div>

        <div>
          <label for="broadcast-img-url" class="block text-[10px] font-mono text-slate-300 mb-1 font-bold">BANNER RASM URL (Ixtiyoriy)</label>
          <input
            id="broadcast-img-url"
            type="text"
            bind:value={broadcastImage}
            placeholder="https://images.unsplash.com/..."
            class="w-full px-3 py-2 bg-cyber-void border border-slate-700 rounded-xl text-xs font-mono text-slate-200 focus:border-cyber-cyan focus:outline-none"
          />
        </div>

        <div class="grid grid-cols-2 gap-2">
          <div>
            <label for="broadcast-btn-text" class="block text-[10px] font-mono text-slate-300 mb-1 font-bold">TUGMA MATNI (Ixtiyoriy)</label>
            <input
              id="broadcast-btn-text"
              type="text"
              bind:value={broadcastBtnText}
              placeholder="🎮 O'yinga Kirish"
              class="w-full px-3 py-2 bg-cyber-void border border-slate-700 rounded-xl text-xs font-mono text-slate-200 focus:border-cyber-cyan focus:outline-none"
            />
          </div>
          <div>
            <label for="broadcast-btn-link" class="block text-[10px] font-mono text-slate-300 mb-1 font-bold">TUGMA LINKI / URL</label>
            <input
              id="broadcast-btn-link"
              type="text"
              bind:value={broadcastBtnUrl}
              placeholder="https://t.me/..."
              class="w-full px-3 py-2 bg-cyber-void border border-slate-700 rounded-xl text-xs font-mono text-slate-200 focus:border-cyber-cyan focus:outline-none"
            />
          </div>
        </div>

        <button
          type="button"
          on:click={handleSendBroadcast}
          disabled={isSendingBroadcast}
          class="w-full py-2.5 rounded-xl bg-cyber-cyan hover:bg-cyber-cyan/90 text-cyber-void font-headline font-black tracking-wider text-xs shadow-neon-cyan flex items-center justify-center gap-2 disabled:opacity-50 transition-all"
        >
          {#if isSendingBroadcast}
            <div class="w-3 h-3 border-2 border-cyber-void border-t-transparent rounded-full animate-spin"></div>
            <span>Yuborilmoqda...</span>
          {:else}
            <span>BARCHA O'YINCHILARGA YUBORISH</span>
            <AdminIcon name="send" size={14} />
          {/if}
        </button>
      </div>

      <!-- Live Mockup Preview -->
      <div class="p-4 sm:p-5 rounded-2xl bg-cyber-void border border-slate-800 space-y-3 flex flex-col items-center">
        <span class="text-[11px] font-mono text-slate-400 font-bold">TELEGRAMDA KO'RINIShI (LIVE PREVIEW)</span>
        <div class="w-full max-w-sm p-3.5 rounded-2xl bg-[#182533] border border-slate-700 space-y-2.5 shadow-xl">
          {#if broadcastImage}
            <div class="rounded-xl overflow-hidden border border-slate-700/60 aspect-video bg-black flex items-center justify-center">
              <img src={broadcastImage} alt="Banner" class="object-cover w-full h-full" />
            </div>
          {/if}
          <div class="text-xs font-sans text-white leading-relaxed whitespace-pre-line">
            {broadcastText || "Xabar matni bu yerda ko'rinadi..."}
          </div>
          {#if broadcastBtnText}
            <div class="pt-1.5">
              <div class="py-2 rounded-xl bg-[#2b5278] text-center text-xs font-bold text-white shadow">
                {broadcastBtnText}
              </div>
            </div>
          {/if}
        </div>
      </div>
    </div>

  <!-- TAB 5: Referral System & Proportional Math Engine -->
  {:else if activeSubTab === 'referrals' && (!$isSubAdmin || hasPermission('can_manage_referrals'))}
    <div class="space-y-4">
      <!-- Top Control Header & Master Switch -->
      <div class="p-4 sm:p-5 rounded-2xl bg-cyber-bunker border border-amber-500/30 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h3 class="font-headline font-bold text-xs sm:text-sm tracking-wider text-slate-100 flex items-center gap-2">
            <span>👥 REFERAL TIZIMI VA PROPORSIONAL BONUSLAR</span>
          </h3>
          <p class="text-[11px] font-mono text-slate-400 mt-0.5">
            1 ta taklif uchun bazaviy mukofotni belgilang — tizim barcha bosqichlarni avtomatik hisoblaydi.
          </p>
        </div>

        <div class="flex items-center gap-2 flex-wrap">
          <button
            type="button"
            on:click={() => referralConfig.is_enabled = !referralConfig.is_enabled}
            class="px-3 py-1.5 rounded-xl font-mono text-[11px] font-bold border transition-all flex items-center gap-1.5 cursor-pointer {referralConfig.is_enabled ? 'bg-emerald-500/20 border-emerald-500/50 text-emerald-300' : 'bg-rose-500/20 border-rose-500/50 text-rose-300'}"
          >
            <span class="w-2 h-2 rounded-full {referralConfig.is_enabled ? 'bg-emerald-400 animate-pulse' : 'bg-rose-400'}"></span>
            <span>{referralConfig.is_enabled ? 'FAOL' : "O'CHIRILGAN"}</span>
          </button>

          <button
            type="button"
            on:click={saveReferralSettings}
            disabled={isSavingReferrals}
            class="px-4 py-1.5 rounded-xl bg-gradient-to-r from-amber-400 to-yellow-300 hover:from-amber-300 hover:to-yellow-200 text-slate-950 font-headline font-black text-xs tracking-wider shadow-[0_0_15px_rgba(251,191,36,0.3)] flex items-center gap-1.5 disabled:opacity-50 cursor-pointer transition-all"
          >
            {#if isSavingReferrals}
              <div class="w-3 h-3 border-2 border-slate-950 border-t-transparent rounded-full animate-spin"></div>
              <span>SAQLANMOQDA...</span>
            {:else}
              <span>💾 SOZLAMALARNI SAQLASH</span>
            {/if}
          </button>
        </div>
      </div>

      <!-- 4 Telemetry KPI Cards -->
      <div class="grid grid-cols-2 lg:grid-cols-4 gap-2.5 sm:gap-3 font-mono">
        <div class="p-3 rounded-2xl bg-cyber-bunker border border-slate-800">
          <span class="text-[10px] text-slate-400 uppercase block">Tasdiqlangan Referallar</span>
          <strong class="text-lg font-black text-emerald-400 mt-1 block">{referralTelemetry.total_qualified_referrals.toLocaleString()}</strong>
        </div>
        <div class="p-3 rounded-2xl bg-cyber-bunker border border-slate-800">
          <span class="text-[10px] text-slate-400 uppercase block">Obuna Kutilmoqda</span>
          <strong class="text-lg font-black text-amber-400 mt-1 block">{referralTelemetry.total_pending_referrals.toLocaleString()}</strong>
        </div>
        <div class="p-3 rounded-2xl bg-cyber-bunker border border-slate-800">
          <span class="text-[10px] text-slate-400 uppercase block">Tarqatilgan FX Coin</span>
          <strong class="text-lg font-black text-cyber-cyan mt-1 block">{referralTelemetry.total_coins_distributed.toLocaleString()} FXC</strong>
        </div>
        <div class="p-3 rounded-2xl bg-cyber-bunker border border-slate-800">
          <span class="text-[10px] text-slate-400 uppercase block">Olingan Sandiqlar</span>
          <strong class="text-lg font-black text-purple-400 mt-1 block">{referralTelemetry.total_milestone_claims.toLocaleString()} ta</strong>
        </div>
      </div>

      <!-- 1-Qism: Bazaviy Mukofot Miqdorlari (Oson Kiritish) -->
      <div class="p-4 sm:p-5 rounded-2xl bg-cyber-bunker border border-slate-800 space-y-4">
        <h4 class="font-headline font-bold text-xs tracking-wider text-cyber-cyan uppercase">
          1. Bazaviy Mukofot Miqdorlari (1 ta do'st uchun)
        </h4>

        <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
          <!-- Inviter Base Coins -->
          <div class="p-3 rounded-xl bg-cyber-void border border-slate-800 space-y-2">
            <label for="ref-base-coins" class="block text-[10px] font-mono text-slate-300 font-bold uppercase">
              Taklif qiluvchiga 1 do'st uchun (FX Coin)
            </label>
            <input
              id="ref-base-coins"
              type="number"
              min="0"
              max="1000000"
              step="50"
              bind:value={referralConfig.base_reward_coins}
              class="w-full px-3 py-2 bg-slate-900 border border-slate-700 rounded-xl text-sm font-mono font-bold text-cyber-cyan focus:border-cyber-cyan focus:outline-none"
            />
            <div class="flex items-center gap-1.5 flex-wrap font-mono text-[10px]">
              {#each [500, 1000, 2500, 5000] as preset}
                <button
                  type="button"
                  on:click={() => referralConfig.base_reward_coins = preset}
                  class="px-2 py-0.5 rounded border cursor-pointer transition-all {Number(referralConfig.base_reward_coins) === preset ? 'bg-cyber-cyan/20 border-cyber-cyan text-cyber-cyan font-bold' : 'bg-slate-900 border-slate-700 text-slate-400 hover:text-white'}"
                >
                  {preset.toLocaleString()}
                </button>
              {/each}
            </div>
          </div>

          <!-- Inviter Base Spins -->
          <div class="p-3 rounded-xl bg-cyber-void border border-slate-800 space-y-2">
            <label for="ref-base-spins" class="block text-[10px] font-mono text-slate-300 font-bold uppercase">
              Taklif qiluvchiga 1 do'st uchun (Bonus Spin)
            </label>
            <input
              id="ref-base-spins"
              type="number"
              min="0"
              max="100"
              bind:value={referralConfig.base_reward_spins}
              class="w-full px-3 py-2 bg-slate-900 border border-slate-700 rounded-xl text-sm font-mono font-bold text-amber-400 focus:border-amber-400 focus:outline-none"
            />
            <div class="flex items-center gap-1.5 flex-wrap font-mono text-[10px]">
              {#each [0, 1, 2] as spinPreset}
                <button
                  type="button"
                  on:click={() => referralConfig.base_reward_spins = spinPreset}
                  class="px-2 py-0.5 rounded border cursor-pointer transition-all {Number(referralConfig.base_reward_spins) === spinPreset ? 'bg-amber-500/20 border-amber-400 text-amber-300 font-bold' : 'bg-slate-900 border-slate-700 text-slate-400 hover:text-white'}"
                >
                  +{spinPreset} Spin
                </button>
              {/each}
            </div>
          </div>

          <!-- Welcome Bonus Coins -->
          <div class="p-3 rounded-xl bg-cyber-void border border-slate-800 space-y-2">
            <div class="flex items-center justify-between gap-2">
              <label for="ref-welcome-coins" class="block text-[10px] font-mono text-slate-300 font-bold uppercase">
                Yangi do'stga Welcome Bonus (FX Coin)
              </label>
              <button
                type="button"
                on:click={() => referralConfig.welcome_bonus_coins = Math.round((Number(referralConfig.base_reward_coins) || 0) * 0.5)}
                class="px-2 py-0.5 rounded bg-emerald-500/15 border border-emerald-500/40 text-emerald-300 font-mono text-[9.5px] font-bold hover:bg-emerald-500/25 cursor-pointer"
              >
                50% Avto
              </button>
            </div>
            <input
              id="ref-welcome-coins"
              type="number"
              min="0"
              max="1000000"
              step="50"
              bind:value={referralConfig.welcome_bonus_coins}
              class="w-full px-3 py-2 bg-slate-900 border border-slate-700 rounded-xl text-sm font-mono font-bold text-emerald-400 focus:border-emerald-400 focus:outline-none"
            />
          </div>

          <!-- Welcome Bonus Spins -->
          <div class="p-3 rounded-xl bg-cyber-void border border-slate-800 space-y-2">
            <label for="ref-welcome-spins" class="block text-[10px] font-mono text-slate-300 font-bold uppercase">
              Yangi do'stga Welcome Spin
            </label>
            <input
              id="ref-welcome-spins"
              type="number"
              min="0"
              max="50"
              bind:value={referralConfig.welcome_bonus_spins}
              class="w-full px-3 py-2 bg-slate-900 border border-slate-700 rounded-xl text-sm font-mono font-bold text-amber-300 focus:border-amber-400 focus:outline-none"
            />
          </div>
        </div>
      </div>

      <!-- 2-Qism: 3 Xil Matematik Proporsiya Rejimi Tanlagichi -->
      <div class="p-4 sm:p-5 rounded-2xl bg-cyber-bunker border border-slate-800 space-y-3">
        <h4 class="font-headline font-bold text-xs tracking-wider text-amber-300 uppercase">
          2. Matematik Proporsiya Rejimini Tanlang (3 xil model)
        </h4>

        <div class="grid grid-cols-1 md:grid-cols-3 gap-3">
          <button
            type="button"
            on:click={() => referralConfig.math_mode = 'linear'}
            class="text-left p-3.5 rounded-2xl border transition-all cursor-pointer space-y-1.5 {referralConfig.math_mode === 'linear' ? 'bg-emerald-500/15 border-emerald-400 shadow-[0_0_16px_rgba(16,185,129,0.2)]' : 'bg-cyber-void border-slate-800 hover:border-slate-600'}"
          >
            <div class="flex items-center justify-between">
              <span class="text-sm font-headline font-black text-emerald-300">🟢 1. BARQAROR</span>
              {#if referralConfig.math_mode === 'linear'}
                <span class="px-1.5 py-0.5 rounded bg-emerald-500/20 text-emerald-300 font-mono text-[9px] font-bold">TANLANGAN</span>
              {/if}
            </div>
            <div class="font-mono text-[10.5px] font-bold text-white">Chiziqli 50% Keshbek</div>
            <p class="font-mono text-[9.5px] text-slate-400 leading-relaxed">
              Har bosqichda jami takliflar soniga proporsional +50% sandiq bonusi. Inflyatsiyasiz barqaror iqtisodiyot.
            </p>
          </button>

          <button
            type="button"
            on:click={() => referralConfig.math_mode = 'progressive'}
            class="text-left p-3.5 rounded-2xl border transition-all cursor-pointer space-y-1.5 {referralConfig.math_mode === 'progressive' ? 'bg-rose-500/15 border-rose-400 shadow-[0_0_16px_rgba(244,63,94,0.2)]' : 'bg-cyber-void border-slate-800 hover:border-slate-600'}"
          >
            <div class="flex items-center justify-between">
              <span class="text-sm font-headline font-black text-rose-300">🔥 2. AGRESSIV VIRAL</span>
              {#if referralConfig.math_mode === 'progressive'}
                <span class="px-1.5 py-0.5 rounded bg-rose-500/20 text-rose-300 font-mono text-[9px] font-bold">TANLANGAN</span>
              {/if}
            </div>
            <div class="font-mono text-[10.5px] font-bold text-white">Progressiv (0.6x → 1.6x)</div>
            <p class="font-mono text-[9.5px] text-slate-400 leading-relaxed">
              Yuqori bosqichlarga chiqqan sayin mukofot koeffitsiyenti oshib boradi. Tez viral o'sish uchun eng kuchli rejim.
            </p>
          </button>

          <button
            type="button"
            on:click={() => referralConfig.math_mode = 'tiered_rank'}
            class="text-left p-3.5 rounded-2xl border transition-all cursor-pointer space-y-1.5 {referralConfig.math_mode === 'tiered_rank' ? 'bg-amber-500/15 border-amber-400 shadow-[0_0_16px_rgba(251,191,36,0.2)]' : 'bg-cyber-void border-slate-800 hover:border-slate-600'}"
          >
            <div class="flex items-center justify-between">
              <span class="text-sm font-headline font-black text-amber-300">👑 3. PUBG RANK</span>
              {#if referralConfig.math_mode === 'tiered_rank'}
                <span class="px-1.5 py-0.5 rounded bg-amber-500/20 text-amber-300 font-mono text-[9px] font-bold">TANLANGAN</span>
              {/if}
            </div>
            <div class="font-mono text-[10.5px] font-bold text-white">Bronze 1.0x → Conqueror 2.0x</div>
            <p class="font-mono text-[9.5px] text-slate-400 leading-relaxed">
              O'yinchining do'stlari ko'paygan sayin unvoni oshadi va har bir yangi taklif uchun stavkasi 2 barobargacha ko'tariladi.
            </p>
          </button>
        </div>
      </div>

      <!-- 3-Qism: Jonli Proporsional Kalkulyator Jadvali -->
      <div class="p-4 sm:p-5 rounded-2xl bg-cyber-bunker border border-cyan-500/25 space-y-4">
        <div class="flex items-center justify-between gap-2 flex-wrap">
          <h4 class="font-headline font-bold text-xs tracking-wider text-cyber-cyan uppercase">
            3. Jonli Kalkulyator Jadvali (Live Preview)
          </h4>
          <span class="px-2 py-0.5 rounded bg-slate-900 border border-slate-700 font-mono text-[10px] text-amber-300 font-bold">
            Rejim: {referralConfig.math_mode === 'progressive' ? '🔥 Progressiv' : referralConfig.math_mode === 'tiered_rank' ? '👑 PUBG Rank' : '🟢 Barqaror Chiziqli'}
          </span>
        </div>

        <div class="overflow-x-auto">
          <table class="w-full text-left font-mono text-xs border-collapse">
            <thead>
              <tr class="border-b border-slate-800 text-[10px] text-slate-400 uppercase">
                <th class="py-2 pr-3">Bosqich</th>
                <th class="py-2 pr-3">Shart</th>
                <th class="py-2 pr-3">Koeffitsiyent</th>
                <th class="py-2 pr-3">Sandiq Bonusi (FXC)</th>
                <th class="py-2">Spin Bonusi</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-800/70">
              {#each liveCalculatedMilestones as m}
                <tr class="hover:bg-slate-900/40">
                  <td class="py-2 pr-3 text-slate-300 font-bold">#{m.step_index}</td>
                  <td class="py-2 pr-3 text-white font-bold">{m.target_count} ta do'st</td>
                  <td class="py-2 pr-3 text-amber-300">{m.multiplier}x</td>
                  <td class="py-2 pr-3 text-cyber-cyan font-black">+{m.reward_coins.toLocaleString()} FXC</td>
                  <td class="py-2 text-amber-400 font-bold">+{m.reward_spins} Spin</td>
                </tr>
              {/each}
            </tbody>
          </table>
        </div>

        {#if referralConfig.math_mode === 'tiered_rank'}
          <div class="pt-3 border-t border-slate-800 space-y-2">
            <span class="block font-mono text-[10px] text-amber-300 font-bold uppercase">
              PUBG Rank Unvonlari Bo'yicha Har 1 Yangi Taklif Stavkasi:
            </span>
            <div class="grid grid-cols-2 sm:grid-cols-5 gap-2 font-mono text-[10px]">
              {#each liveRankRates as r}
                <div class="p-2 rounded-xl bg-cyber-void border border-amber-500/30 text-center space-y-0.5">
                  <div class="text-base">{r.badge_emoji}</div>
                  <div class="font-bold text-white truncate">{r.title}</div>
                  <div class="text-[9px] text-slate-400">{r.range} ({r.effective_multiplier}x)</div>
                  <div class="text-cyber-cyan font-black">+{r.per_invite_coins.toLocaleString()} FXC</div>
                </div>
              {/each}
            </div>
          </div>
        {/if}
      </div>

      <!-- 4-Qism: Ulashish Matni (UZ / RU / EN) va Top-20 Referallar -->
      <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <!-- Share Texts Editor -->
        <div class="p-4 sm:p-5 rounded-2xl bg-cyber-bunker border border-slate-800 space-y-3">
          <div class="flex items-center justify-between gap-2">
            <h4 class="font-headline font-bold text-xs tracking-wider text-slate-100 uppercase">
              4. Do'stga Yuboriladigan Taklif Matni
            </h4>
            <div class="flex items-center gap-1 font-mono text-[10px]">
              {#each ['uz', 'ru', 'en'] as l}
                <button
                  type="button"
                  on:click={() => referralShareLangTab = l}
                  class="px-2 py-0.5 rounded border uppercase cursor-pointer {referralShareLangTab === l ? 'bg-cyber-cyan text-slate-950 border-cyber-cyan font-black' : 'bg-slate-900 border-slate-700 text-slate-400'}"
                >
                  {l}
                </button>
              {/each}
            </div>
          </div>

          {#if referralShareLangTab === 'uz'}
            <label for="ref-share-uz" class="sr-only">O'zbekcha taklif matni</label>
            <textarea
              id="ref-share-uz"
              rows="4"
              bind:value={referralConfig.share_text_uz}
              class="w-full p-3 bg-cyber-void border border-slate-700 rounded-xl text-xs font-mono text-slate-100 focus:border-cyber-cyan focus:outline-none"
            ></textarea>
          {:else if referralShareLangTab === 'ru'}
            <label for="ref-share-ru" class="sr-only">Ruscha taklif matni</label>
            <textarea
              id="ref-share-ru"
              rows="4"
              bind:value={referralConfig.share_text_ru}
              class="w-full p-3 bg-cyber-void border border-slate-700 rounded-xl text-xs font-mono text-slate-100 focus:border-cyber-cyan focus:outline-none"
            ></textarea>
          {:else}
            <label for="ref-share-en" class="sr-only">Inglizcha taklif matni</label>
            <textarea
              id="ref-share-en"
              rows="4"
              bind:value={referralConfig.share_text_en}
              class="w-full p-3 bg-cyber-void border border-slate-700 rounded-xl text-xs font-mono text-slate-100 focus:border-cyber-cyan focus:outline-none"
            ></textarea>
          {/if}

          <div>
            <label for="ref-bot-username" class="block text-[10px] font-mono text-slate-400 mb-1">
              Bot Username (havola uchun: @ belgisiz)
            </label>
            <input
              id="ref-bot-username"
              type="text"
              bind:value={referralConfig.bot_username}
              placeholder="fx_arena_bot"
              class="w-full px-3 py-2 bg-cyber-void border border-slate-700 rounded-xl text-xs font-mono text-slate-200 focus:border-cyber-cyan focus:outline-none"
            />
          </div>
        </div>

        <!-- Top 20 Referrers Leaderboard -->
        <div class="p-4 sm:p-5 rounded-2xl bg-cyber-bunker border border-slate-800 space-y-3">
          <div class="flex items-center justify-between">
            <h4 class="font-headline font-bold text-xs tracking-wider text-slate-100 uppercase">
              🏆 Top-20 Referallar Jadvali
            </h4>
            <button
              type="button"
              on:click={loadReferralSettings}
              class="px-2 py-1 rounded bg-slate-900 border border-slate-700 text-[10px] font-mono text-slate-300 hover:text-cyber-cyan cursor-pointer"
            >
              🔄 Yangilash
            </button>
          </div>

          {#if isLoadingReferrals}
            <div class="py-8 text-center font-mono text-xs text-slate-400">Yuklanmoqda...</div>
          {:else if referralTopList.length === 0}
            <div class="py-8 text-center font-mono text-xs text-slate-500 bg-cyber-void rounded-xl border border-slate-800">
              Hozircha tasdiqlangan referallarga ega o'yinchilar yo'q.
            </div>
          {:else}
            <div class="space-y-1.5 max-h-64 overflow-y-auto pr-1">
              {#each referralTopList as top}
                <div class="p-2.5 rounded-xl bg-cyber-void border border-slate-800 flex items-center justify-between gap-2 font-mono text-xs">
                  <div class="flex items-center gap-2 min-w-0">
                    <span class="w-6 text-center font-black text-amber-400">#{top.rank_pos}</span>
                    <div class="min-w-0">
                      <div class="font-bold text-white truncate">
                        {top.squad_badge} {top.display_name}
                      </div>
                      <div class="text-[9.5px] text-slate-400 truncate">
                        ID: {top.telegram_id} {top.username ? `• @${top.username}` : ''}
                      </div>
                    </div>
                  </div>
                  <div class="text-right flex-shrink-0">
                    <div class="font-black text-emerald-400">{top.referrals_count} do'st</div>
                    <div class="text-[9.5px] text-cyber-cyan">+{Number(top.referral_coins_earned || 0).toLocaleString()} FXC</div>
                  </div>
                </div>
              {/each}
            </div>
          {/if}
        </div>
      </div>
    </div>
  {/if}
</div>
