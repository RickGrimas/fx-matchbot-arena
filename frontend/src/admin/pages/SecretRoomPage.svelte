<script>
  import { onMount } from 'svelte';
  import { adminFetch, isStealthMaster, API_BASE, adminToken, openStealthPasskeyModal } from '../stores/adminAuthStore';
  import AdminIcon from '../components/AdminIcon.svelte';
  import FeedbackSupportHub from '../components/FeedbackSupportHub.svelte';
  import {
    getSecretCardsRiggedOdds,
    saveSecretCardsRiggedOdds,
    getSecretCardsLimits,
    saveSecretCardsLimits,
    resetSecretCardsCounters,
    getSecretUserCards,
    toggleSecretUserVip,
    secretUserForceUnlock,
    setSecretUserTargetedDrop
  } from '../../api/cards';
  import {
    CARDS_CATALOG,
    RARITY_CONFIG,
    getDefaultRiggedOdds,
    RIGGED_ODDS_WEIGHTS,
    STORAGE_RIGGED_ODDS_KEY
  } from '../../stores/cardStore';
  import { normalizeExternalUrl } from '../../stores/taskStore';

  let activeSection = 'cards'; // 'cards', 'matrix', 'deliveries', 'users', 'leaderboard', 'emergency', 'tasks', 'admins', 'telemetry'

  // System Telemetry & DevOps Cockpit State
  let systemTelemetry = null;
  let isLoadingTelemetry = false;
  let isSendingTestBillingAlert = false;
  let isSavingBillingConfig = false;
  let telemetryToast = null;
  let showEditBillingModal = false;
  let selectedIssueForDetail = null;
  let telemetryFilterStatus = 'all'; // 'all', 'open', 'fixed', 'ignored'
  let isUpdatingIssueStatus = false;
  let issueResolutionNote = '';

  let editBillingForm = {
    service_name: "Render & Supabase Pro/Free",
    monthly_cost_usd: 7.0,
    billing_cycle_day: 1,
    max_disk_mb: 500.0,
    max_ram_mb: 512.0,
    notify_admin_telegram_id: 843508714
  };

  async function loadSystemTelemetry() {
    isLoadingTelemetry = true;
    try {
      const res = await adminFetch('/system/status');
      if (res.ok) {
        systemTelemetry = await res.json();
        if (systemTelemetry.billing) {
          editBillingForm = {
            service_name: systemTelemetry.billing.service_name || "Render & Supabase Pro/Free",
            monthly_cost_usd: systemTelemetry.billing.monthly_cost_usd || 7.0,
            billing_cycle_day: systemTelemetry.billing.cycle_day || 1,
            max_disk_mb: systemTelemetry.database?.max_disk_mb || 500.0,
            max_ram_mb: 512.0,
            notify_admin_telegram_id: systemTelemetry.billing.notify_admin_telegram_id || 843508714
          };
        }
      }
    } catch (e) {
      console.warn("Failed to load telemetry:", e);
    } finally {
      isLoadingTelemetry = false;
    }
  }

  function showTelemetryToast(msg) {
    telemetryToast = msg;
    setTimeout(() => {
      if (telemetryToast === msg) telemetryToast = null;
    }, 3500);
  }

  async function handleSendTestBillingAlert() {
    if (isSendingTestBillingAlert) return;
    isSendingTestBillingAlert = true;
    try {
      const res = await adminFetch('/system/billing-alert/test', { method: 'POST' });
      if (res.ok) {
        const data = await res.json();
        if (data.success) {
          showTelemetryToast("✅ Test ogohlantirishi Bosh Adminga (843508714) yuborildi!");
        } else {
          showTelemetryToast("⚠️ Natija: " + (data.details?.reason || data.details?.error || "Kutilmagan"));
        }
        await loadSystemTelemetry();
      } else {
        alert("Xabarnoma yuborishda xatolik yuz berdi");
      }
    } catch (e) {
      alert("Aloqa xatosi: " + e.message);
    } finally {
      isSendingTestBillingAlert = false;
    }
  }

  async function handleSaveBillingConfig() {
    if (isSavingBillingConfig) return;
    isSavingBillingConfig = true;
    try {
      const res = await adminFetch('/system/billing-config', {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(editBillingForm)
      });
      if (res.ok) {
        showEditBillingModal = false;
        showTelemetryToast("✅ Server to'lov sozlamalari saqlandi!");
        await loadSystemTelemetry();
      } else {
        const err = await res.json();
        alert(err.detail || "Sozlamalarni saqlashda xatolik");
      }
    } catch (e) {
      alert("Aloqa xatosi: " + e.message);
    } finally {
      isSavingBillingConfig = false;
    }
  }

  async function handleUpdateIssueStatus(issueId, newStatus) {
    if (isUpdatingIssueStatus) return;
    isUpdatingIssueStatus = true;
    try {
      const res = await adminFetch(`/system/issues/${issueId}`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          status: newStatus,
          resolution_notes: issueResolutionNote.trim() || undefined
        })
      });
      if (res.ok) {
        showTelemetryToast(`Xatolik #${issueId} holati '${newStatus}' ga yangilandi!`);
        selectedIssueForDetail = null;
        issueResolutionNote = '';
        await loadSystemTelemetry();
      } else {
        const err = await res.json();
        alert(err.detail || "Holatni yangilab bo'lmadi");
      }
    } catch (e) {
      alert("Aloqa xatosi: " + e.message);
    } finally {
      isUpdatingIssueStatus = false;
    }
  }

  let isAuditingBusinessLogic = false;

  async function handleRunBusinessLogicAudit(autoFix = true) {
    if (isAuditingBusinessLogic) return;
    isAuditingBusinessLogic = true;
    try {
      const res = await adminFetch(`/system/business-logic-audit?auto_fix=${autoFix}`, {
        method: 'POST'
      });
      const data = await res.json();
      if (data.success) {
        showTelemetryToast(`⚖️ Biznes Mantig'i Auditi: ${data.anomalies_count} ta anomaliya aniqlandi, ${data.auto_fixed_count} ta avto-tuzatildi!`);
        await loadSystemTelemetry();
      } else {
        showTelemetryToast(`❌ Audit xatosi: ${data.error || 'Noma\'lum xatolik'}`);
      }
    } catch (e) {
      showTelemetryToast(`❌ Audit so'rovi uzildi: ${e.message}`);
    } finally {
      isAuditingBusinessLogic = false;
    }
  }

  // 1. True RNG Matrix
  let secretRewards = [];
  let isSavingMatrix = false;

  // Spin Deliveries state (Secret Room Exclusive)
  let spinDeliveries = [];
  let spinDeliveryStats = {
    total_count: 0,
    pending_count: 0,
    delivered_count: 0,
    pending_uc_sum: 0,
    delivered_uc_sum: 0
  };
  let isLoadingDeliveries = false;
  let deliveryStatusFilter = 'all';
  let deliveryTypeFilter = 'all';
  let deliverySearch = '';
  let deliveryPage = 1;
  let deliveryTotal = 0;

  let selectedDeliveryForFulfill = null;
  let deliveryMidasbuyReceipt = '';
  let isSubmittingDelivery = false;
  let copiedDeliveryPubgId = null;

  async function loadSpinDeliveries() {
    isLoadingDeliveries = true;
    try {
      const q = new URLSearchParams({
        status_filter: deliveryStatusFilter,
        reward_type: deliveryTypeFilter,
        page: String(deliveryPage),
        limit: '30'
      });
      if (deliverySearch.trim()) q.set('search', deliverySearch.trim());

      const res = await adminFetch(`/secret/spin/deliveries?${q.toString()}`);
      if (res.ok) {
        const data = await res.json();
        spinDeliveries = data.deliveries || [];
        spinDeliveryStats = data.stats || spinDeliveryStats;
        deliveryTotal = data.total || 0;
      }
    } catch (e) {
      console.warn("Load spin deliveries error:", e);
    } finally {
      isLoadingDeliveries = false;
    }
  }

  function copyPubgId(pubgId, id) {
    if (!pubgId) return;
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(pubgId);
      } else {
        const ta = document.createElement('textarea');
        ta.value = pubgId;
        document.body.appendChild(ta);
        ta.select();
        document.execCommand('copy');
        document.body.removeChild(ta);
      }
      copiedDeliveryPubgId = id;
      setTimeout(() => {
        if (copiedDeliveryPubgId === id) copiedDeliveryPubgId = null;
      }, 2500);
    } catch (e) {
      console.warn("Could not copy PUBG ID:", e);
    }
  }

  async function handleMarkDelivered(delivery) {
    selectedDeliveryForFulfill = delivery;
    deliveryMidasbuyReceipt = '';
  }

  async function confirmDeliveryFulfillment() {
    if (!selectedDeliveryForFulfill) return;
    isSubmittingDelivery = true;
    try {
      const res = await adminFetch(`/secret/spin/deliveries/${selectedDeliveryForFulfill.id}/deliver`, {
        method: 'POST',
        body: JSON.stringify({ admin_notes: deliveryMidasbuyReceipt.trim() || 'Midasbuy orqali yuborildi' })
      });
      if (res.ok) {
        selectedDeliveryForFulfill = null;
        await loadSpinDeliveries();
      } else {
        const err = await res.json();
        alert(err.detail || "Yetkazish holatini yangilab bo'lmadi");
      }
    } catch (e) {
      alert("Aloqa xatosi yuz berdi");
    } finally {
      isSubmittingDelivery = false;
    }
  }

  async function handleRejectDelivery(delivery) {
    const reason = prompt(`Sovrinni (#${delivery.voucher_code || delivery.id}) rad etish sababini kiriting:`, "Tekshiruvdan o'tmadi");
    if (reason === null) return;
    try {
      const res = await adminFetch(`/secret/spin/deliveries/${delivery.id}/reject`, {
        method: 'POST',
        body: JSON.stringify({ admin_notes: reason.trim() })
      });
      if (res.ok) {
        await loadSpinDeliveries();
      }
    } catch (e) {
      console.warn("Reject delivery error:", e);
    }
  }

  async function handleResetPending(delivery) {
    if (!confirm(`Haqiqatan ham #${delivery.voucher_code || delivery.id} sovrinini qayta 'Kutilmoqda' holatiga o'tkazmoqchimisiz?`)) return;
    try {
      const res = await adminFetch(`/secret/spin/deliveries/${delivery.id}/reset-pending`, {
        method: 'POST'
      });
      if (res.ok) {
        await loadSpinDeliveries();
      }
    } catch (e) {
      console.warn("Reset delivery error:", e);
    }
  }

  // 2. User Intel Database
  let users = [];
  let totalUsers = 0;
  let userSearch = '';
  let serverFilter = '';
  let isBannedFilter = '';
  let page = 1;
  let limit = 25;
  let isLoadingUsers = false;

  // ELO adjust modal
  let selectedUserForElo = null;
  let eloDelta = 0;
  let eloReason = 'Bosh Administrator tomonidan tuzatish';
  let isAdjustingElo = false;

  // 3. Emergency Kill-Switch
  let emergencyStatus = { is_enabled: false, message: '' };
  let isTogglingEmergency = false;

  // 4. Secret Cards Odds Rigging State
  let riggedCardOdds = {};
  let riggedCardsData = [];
  let riggedTierWeights = { high: 100, medium: 20, low: 2, zero: 0 };
  let isSavingOdds = false;
  let oddsSuccessMsg = '';

  // 4.5. Multi-Tier Card Drop Limits & Quotas
  let activePeriodMode = 'daily'; // 'daily' | 'weekly' | 'monthly'
  let cardLimitsTelemetry = null;
  let cardRarityLimits = {
    gold: { daily: 1, weekly: 4, monthly: 15, enabled: true },
    mythic: { daily: 5, weekly: 25, monthly: 80, enabled: true },
    epic: { daily: 15, weekly: 60, monthly: 200, enabled: true },
    standard: { daily: -1, weekly: -1, monthly: -1, enabled: false }
  };
  let cardSpecialLimits = {
    "20": { daily: 1, weekly: 3, monthly: 10, enabled: true }
  };
  let cardPityConfig = {
    soft_pity_threshold: 10,
    hard_pity_threshold: 25,
    enabled: true
  };
  let cardCashbackConfig = {
    max_stars: 5,
    cashback_coins: 500,
    enabled: true
  };
  let isSavingLimits = false;
  let limitsSuccessMsg = '';
  let limitsErrorMsg = '';

  // 5. User VIP & Force Unlock State
  let targetSearchQuery = '';
  let selectedUserCards = null;
  let isLoadingUserCards = false;
  let isTogglingVip = false;
  let isForceUnlocking = false;
  let selectedTargetedCard = '';
  let isSavingTargeted = false;

  // 6. Super Admin & Cryptographic Security State
  let adminList = [];
  let isLoadingAdmins = false;
  let adminSearchQuery = '';

  // New Super Admin form
  let newSuperTgId = '';
  let newSuperUsername = '';
  let newSuperFullName = '';
  let newSuperPassword = '';
  let newSuperConfirmPassword = '';
  let showNewSuperPwd = false;
  let showNewSuperConfirmPwd = false;
  let isCreatingSuperAdmin = false;
  let createSuperAdminMsg = '';
  let createSuperAdminError = '';

  $: newSuperLengthOk = newSuperPassword.length >= 8;
  $: newSuperUpperOk = /[A-Z]/.test(newSuperPassword);
  $: newSuperLowerOk = /[a-z]/.test(newSuperPassword);
  $: newSuperDigitOk = /\d/.test(newSuperPassword);
  $: newSuperSpecialOk = /[!@#$%^&*(),.?":{}|<>\-_+=\[\]\\/`~]/.test(newSuperPassword);
  $: newSuperMatchOk = newSuperPassword.length > 0 && newSuperPassword === newSuperConfirmPassword;
  $: newSuperScore = [newSuperLengthOk, newSuperUpperOk, newSuperLowerOk, newSuperDigitOk, newSuperSpecialOk].filter(Boolean).length;

  // Change Super Admin Personal Password form
  let currAdminPwd = '';
  let newAdminPwd = '';
  let confirmAdminPwd = '';
  let showChangeAdminPwd = false;
  let showConfirmChangeAdminPwd = false;
  let isChangingAdminPwd = false;
  let changeAdminPwdMsg = '';
  let changeAdminPwdError = '';

  $: changeLengthOk = newAdminPwd.length >= 8;
  $: changeUpperOk = /[A-Z]/.test(newAdminPwd);
  $: changeLowerOk = /[a-z]/.test(newAdminPwd);
  $: changeDigitOk = /\d/.test(newAdminPwd);
  $: changeSpecialOk = /[!@#$%^&*(),.?":{}|<>\-_+=\[\]\\/`~]/.test(newAdminPwd);
  $: changeMatchOk = newAdminPwd.length > 0 && newAdminPwd === confirmAdminPwd;
  $: changeScore = [changeLengthOk, changeUpperOk, changeLowerOk, changeDigitOk, changeSpecialOk].filter(Boolean).length;

  // Change Secret Room Stealth Passkey form
  let currStealthKey = '';
  let newStealthKey = '';
  let confirmStealthKey = '';
  let stealthKeyInfo = null;
  let showCurrStealthKey = false;
  let showNewStealthKey = false;
  let showConfirmStealthKey = false;
  let isChangingStealthKey = false;
  let changeStealthKeyMsg = '';
  let changeStealthKeyError = '';

  $: stealthLengthOk = newStealthKey.length >= 8;
  $: stealthUpperOk = /[A-Z]/.test(newStealthKey);
  $: stealthLowerOk = /[a-z]/.test(newStealthKey);
  $: stealthDigitOk = /\d/.test(newStealthKey);
  $: stealthSpecialOk = /[!@#$%^&*(),.?":{}|<>\-_+=\[\]\\/`~]/.test(newStealthKey);
  $: stealthMatchOk = newStealthKey.length > 0 && newStealthKey === confirmStealthKey;
  $: stealthScore = [stealthLengthOk, stealthUpperOk, stealthLowerOk, stealthDigitOk, stealthSpecialOk].filter(Boolean).length;

  // 7. Leaderboard & Ghost Bots Engine (Secret Room Exclusive)
  let leaderboardOverview = {
    total_real_users: 0,
    total_bot_users: 0,
    total_circulating_coins: 0,
    show_ghost_players: false,
    top_players: []
  };
  let isLoadingLeaderboard = false;
  let isTogglingGhostVisibility = false;

  // Bot generator modal state
  let showGenerateBotsModal = false;
  let generateBotsCount = 10;
  let generateBotsMinCoins = 5000;
  let generateBotsMaxCoins = 45000;
  let isGeneratingBots = false;

  // Bulk Airdrop modal state
  let showAirdropModal = false;
  let airdropAmount = 1000;
  let airdropTarget = 'all'; // 'all', 'real_only', 'bots_only'
  let airdropReason = "Super Admin ommaviy airdropi";
  let isSubmittingAirdrop = false;

  // Professional Coin & Rank Injection Modal State
  let selectedUserForCoinModal = null;
  let coinModalTab = 'boost'; // 'boost', 'exact', 'delta'
  let targetRankBoost = 1; // 1, 3, 5, 10
  let boostExtraCoins = 50;
  let exactCoinsValue = 100000;
  let coinDeltaValue = 1000;
  let coinActionReason = 'Bosh Administrator tuzatishi';
  let isApplyingCoinAction = false;

  onMount(() => {
    if (!$isStealthMaster) return;
    loadSecretMatrix();
    loadSpinDeliveries();
    loadUsers();
    loadLeaderboardOverview();
    loadEmergencyStatus();
    loadRiggedOdds();
    loadCardLimits();
    loadSecretTasks();
    loadAdmins();
    loadStealthKeyInfo();
    loadSystemTelemetry();

    window.addEventListener('contextmenu', handleInputContextMenu);
    return () => {
      window.removeEventListener('contextmenu', handleInputContextMenu);
    };
  });

  async function loadSecretMatrix() {
    try {
      const res = await adminFetch('/secret/spin/matrix');
      if (res.ok) {
        secretRewards = await res.json();
      }
    } catch (e) {
      console.warn("Load secret matrix error:", e);
    }
  }

  const parseLimit = (val) => {
    if (val === undefined || val === null || val === '' || val === -1 || val === '-1') return -1;
    const num = parseInt(val, 10);
    return isNaN(num) ? -1 : Math.max(-1, num);
  };

  function parseWeight(val) {
    if (val === undefined || val === null || val === '') return 0.0;
    const num = parseFloat(String(val).replace(',', '.'));
    return isNaN(num) ? 0.0 : Math.max(0.0, num);
  }

  async function saveSecretMatrix() {
    isSavingMatrix = true;
    try {
      const payload = {
        rewards: secretRewards.map(r => ({
          slot_index: r.slot_index,
          title: r.title,
          reward_type: r.reward_type,
          amount: parseFloat(r.amount) || 0,
          tier: r.tier || ([3, 6, 9, 12, 15].includes(r.slot_index) ? 'high' : 'normal'),
          probability_weight: parseWeight(r.probability_weight),
          daily_max_drop: parseLimit(r.daily_max_drop),
          weekly_max_drop: parseLimit(r.weekly_max_drop),
          monthly_max_drop: parseLimit(r.monthly_max_drop),
          is_active: r.is_active,
          icon_name: r.icon_name,
          color_hex: r.color_hex
        }))
      };

      const res = await adminFetch('/secret/spin/matrix', {
        method: 'PUT',
        body: JSON.stringify(payload)
      });
      if (res.ok) {
        alert("✅ Haqiqiy Omad Barabani ehtimollik matritsasi yangilandi!");
        await loadSecretMatrix();
      } else {
        let errDetail = "Server xatosi (" + res.status + ")";
        try {
          const errJson = await res.json();
          if (errJson && errJson.detail) errDetail = errJson.detail;
        } catch (_) {
          try {
            const errTxt = await res.text();
            if (errTxt) errDetail = errTxt;
          } catch (_) {}
        }
        alert("Xatolik: " + errDetail);
      }
    } catch (e) {
      alert("Xatolik: " + e.message);
    } finally {
      isSavingMatrix = false;
    }
  }

  // 4-Tier Probability Scale System: Yuqori (15.0), O'rta (7.0), Past (1.5), Nol (0.0)
  function getRewardTier(r) {
    const w = parseWeight(r.probability_weight);
    if (w <= 0 || !r.is_active) return 'zero';
    if (w > 10.0) return 'high';
    if (w > 3.0) return 'medium';
    return 'low';
  }

  function isRewardLimitBlocked(r) {
    return r.daily_max_drop === 0 || r.weekly_max_drop === 0 || r.monthly_max_drop === 0;
  }

  function unblockRewardLimits(r) {
    if (r.daily_max_drop === 0) r.daily_max_drop = -1;
    if (r.weekly_max_drop === 0) r.weekly_max_drop = -1;
    if (r.monthly_max_drop === 0) r.monthly_max_drop = -1;
    if (parseWeight(r.probability_weight) <= 0) {
      r.probability_weight = 6.0;
    }
    r.is_active = true;
    secretRewards = [...secretRewards];
  }

  function setRewardTier(r, tierKey) {
    if (tierKey === 'zero') {
      r.probability_weight = 0.0;
    } else {
      if (tierKey === 'high') r.probability_weight = 15.0;
      else if (tierKey === 'medium') r.probability_weight = 7.0;
      else if (tierKey === 'low') r.probability_weight = 1.5;
      r.is_active = true;
      // Drop limiti 0 (blok) bo'lsa, avtomatik ravishda -1 (cheksiz) qilib ochiladi
      if (r.daily_max_drop === 0) r.daily_max_drop = -1;
      if (r.weekly_max_drop === 0) r.weekly_max_drop = -1;
      if (r.monthly_max_drop === 0) r.monthly_max_drop = -1;
    }
    secretRewards = [...secretRewards];
  }

  function setAllTiers(tierKey) {
    secretRewards = secretRewards.map(r => {
      if (tierKey === 'zero') {
        r.probability_weight = 0.0;
      } else {
        if (tierKey === 'high') r.probability_weight = 15.0;
        else if (tierKey === 'medium') r.probability_weight = 7.0;
        else if (tierKey === 'low') r.probability_weight = 1.5;
        r.is_active = true;
        if (r.daily_max_drop === 0) r.daily_max_drop = -1;
        if (r.weekly_max_drop === 0) r.weekly_max_drop = -1;
        if (r.monthly_max_drop === 0) r.monthly_max_drop = -1;
      }
      return r;
    });
  }

  function zeroOutHighValueRewards() {
    secretRewards = secretRewards.map(r => {
      const isHigh = [3, 6, 9, 12, 15].includes(r.slot_index) ||
                     r.reward_type === 'uc' || 
                     r.reward_type === 'item' || 
                     (r.title && (r.title.includes('UC') || r.title.includes('Airdrop') || r.title.includes('Glacier') || r.title.includes('Muzlik') || r.title.includes('AWM')));
      if (isHigh) {
        r.probability_weight = 0.0;
        r.daily_max_drop = 0;
      }
      return r;
    });
  }

  function resetToDefaultBalance() {
    const defaults = {
      1: { title: "+100 FX Tangasi", reward_type: "coin", amount: 100, weight: 8.0, daily: -1, weekly: -1, monthly: -1 },
      2: { title: "1x Karta Ochish", reward_type: "card_pick", amount: 1, weight: 8.0, daily: -1, weekly: -1, monthly: -1 },
      3: { title: "60 UC Vauchyer", reward_type: "uc", amount: 60, weight: 1.5, daily: 5, weekly: 25, monthly: 100 },
      4: { title: "+300 FX Tangasi", reward_type: "coin", amount: 300, weight: 8.0, daily: -1, weekly: -1, monthly: -1 },
      5: { title: "To'liq Quvvat Booster", reward_type: "energy_refill", amount: 1, weight: 7.0, daily: 30, weekly: -1, monthly: -1 },
      6: { title: "30 UC Vauchyer", reward_type: "uc", amount: 30, weight: 1.5, daily: 5, weekly: 25, monthly: 100 },
      7: { title: "+250 FX Tangasi", reward_type: "coin", amount: 250, weight: 8.0, daily: -1, weekly: -1, monthly: -1 },
      8: { title: "Classic Crate Kupon", reward_type: "item", amount: 1, weight: 8.0, daily: -1, weekly: -1, monthly: -1 },
      9: { title: "PUBG Airdrop Sandig'i", reward_type: "item", amount: 1, weight: 1.0, daily: 5, weekly: 25, monthly: 100 },
      10: { title: "+50 FX Tangasi", reward_type: "coin", amount: 50, weight: 9.0, daily: -1, weekly: -1, monthly: -1 },
      11: { title: "+500 FX Tangasi", reward_type: "coin", amount: 500, weight: 7.0, daily: -1, weekly: -1, monthly: -1 },
      12: { title: "2x Karta Ochish", reward_type: "card_pick", amount: 2, weight: 1.5, daily: 10, weekly: 50, monthly: 200 },
      13: { title: "+1 Qo'shimcha Omad", reward_type: "spin", amount: 1, weight: 8.0, daily: -1, weekly: -1, monthly: -1 },
      14: { title: "+750 FX Tangasi", reward_type: "coin", amount: 750, weight: 6.0, daily: -1, weekly: -1, monthly: -1 },
      15: { title: "Premium Crate Kupon", reward_type: "item", amount: 1, weight: 1.0, daily: 5, weekly: 25, monthly: 100 }
    };
    secretRewards = secretRewards.map(r => {
      const def = defaults[r.slot_index] || { title: r.title, reward_type: r.reward_type, amount: r.amount, weight: 5.0, daily: -1, weekly: -1, monthly: -1 };
      r.title = def.title;
      r.reward_type = def.reward_type;
      r.amount = def.amount;
      r.probability_weight = def.weight;
      r.daily_max_drop = def.daily;
      r.weekly_max_drop = def.weekly;
      r.monthly_max_drop = def.monthly;
      r.is_active = true;
      return r;
    });
  }

  async function loadUsers() {
    isLoadingUsers = true;
    try {
      let url = `/secret/users?page=${page}&limit=${limit}`;
      if (userSearch) url += `&search=${encodeURIComponent(userSearch)}`;
      if (serverFilter) url += `&server=${encodeURIComponent(serverFilter)}`;
      if (isBannedFilter !== '') url += `&is_banned=${isBannedFilter}`;

      const res = await adminFetch(url);
      if (res.ok) {
        const data = await res.json();
        users = data.items || [];
        totalUsers = data.total || 0;
      }
    } catch (e) {
      console.warn("Load users error:", e);
    } finally {
      isLoadingUsers = false;
    }
  }

  async function toggleBan(user) {
    const actionName = user.is_banned ? "Bandan chiqarishni" : "Bloklashni (Ban)";
    if (!confirm(`${user.in_game_name || user.pubg_id} o'yinchisini ${actionName} tasdiqlaysizmi?`)) return;

    try {
      const res = await adminFetch(`/secret/users/${user.id}/ban`, { method: 'PATCH' });
      if (res.ok) {
        await loadUsers();
      }
    } catch (e) {
      alert(e.message);
    }
  }

  async function loadLeaderboardOverview() {
    isLoadingLeaderboard = true;
    try {
      const res = await adminFetch('/secret/leaderboard/overview');
      if (res.ok) {
        leaderboardOverview = await res.json();
      }
    } catch (e) {
      console.warn("Load leaderboard overview error:", e);
    } finally {
      isLoadingLeaderboard = false;
    }
  }

  async function handleToggleGhostVisibility() {
    if (isTogglingGhostVisibility) return;
    isTogglingGhostVisibility = true;
    try {
      const res = await adminFetch('/secret/ghost-players/toggle-visibility', { method: 'POST' });
      if (res.ok) {
        const data = await res.json();
        leaderboardOverview.show_ghost_players = data.show_ghost_players;
        alert(`✅ ${data.message}`);
        await loadLeaderboardOverview();
      } else {
        const err = await res.json();
        alert(err.detail || "Holatni o'zgartirishda xatolik yuz berdi");
      }
    } catch (e) {
      alert("Aloqa xatosi yuz berdi");
    } finally {
      isTogglingGhostVisibility = false;
    }
  }

  async function handleGenerateBots() {
    if (generateBotsCount < 1 || generateBotsCount > 100) {
      alert("Botlar soni 1 dan 100 gacha bo'lishi kerak!");
      return;
    }
    if (generateBotsMinCoins < 0 || generateBotsMaxCoins < generateBotsMinCoins) {
      alert("Tanga chegaralari noto'g'ri kiritildi!");
      return;
    }
    isGeneratingBots = true;
    try {
      const res = await adminFetch('/secret/ghost-players/generate', {
        method: 'POST',
        body: JSON.stringify({
          count: parseInt(generateBotsCount, 10),
          min_coins: parseInt(generateBotsMinCoins, 10),
          max_coins: parseInt(generateBotsMaxCoins, 10)
        })
      });
      if (res.ok) {
        const data = await res.json();
        alert(`✅ ${data.message || `${data.created_count} ta ghost bot yaratildi!`}`);
        showGenerateBotsModal = false;
        await loadLeaderboardOverview();
        await loadUsers();
      } else {
        const err = await res.json();
        alert(err.detail || "Botlarni generatsiya qilishda xatolik");
      }
    } catch (e) {
      alert("Aloqa xatosi yuz berdi");
    } finally {
      isGeneratingBots = false;
    }
  }

  async function handleDeleteAllBots() {
    if (!confirm("⚠️ DIQQAT! Barcha yaratilgan Ghost botlarni bazadan to'liq o'chirmoqchimisiz? Ushbu amal qaytarilmaydi!")) return;
    try {
      const res = await adminFetch('/secret/ghost-players', { method: 'DELETE' });
      if (res.ok) {
        const data = await res.json();
        alert(`✅ ${data.message || "Barcha botlar o'chirildi"}`);
        await loadLeaderboardOverview();
        await loadUsers();
      } else {
        const err = await res.json();
        alert(err.detail || "Botlarni o'chirishda xatolik");
      }
    } catch (e) {
      alert("Aloqa xatosi yuz berdi");
    }
  }

  async function handleDeleteSingleBot(botId, botName) {
    if (!confirm(`Haqiqatan ham '${botName}' nomli botni o'chirmoqchimisiz?`)) return;
    try {
      const res = await adminFetch(`/secret/ghost-players/${botId}`, { method: 'DELETE' });
      if (res.ok) {
        await loadLeaderboardOverview();
        await loadUsers();
      } else {
        const err = await res.json();
        alert(err.detail || "Botni o'chirishda xatolik");
      }
    } catch (e) {
      alert("Aloqa xatosi yuz berdi");
    }
  }

  async function handleBulkAirdrop() {
    if (!airdropAmount || airdropAmount <= 0) {
      alert("Airdrop tanga miqdori 0 dan katta bo'lishi shart!");
      return;
    }
    const targetLabel = airdropTarget === 'all'
      ? "barcha o'yinchilarga (real + botlar)"
      : (airdropTarget === 'real_only' ? "faqat haqiqiy o'yinchilarga" : "faqat ghost botlarga");
    if (!confirm(`Haqiqatan ham ${targetLabel} har biriga ${Number(airdropAmount).toLocaleString()} FXC airdrop tarqatmoqchimisiz?`)) return;

    isSubmittingAirdrop = true;
    try {
      const res = await adminFetch('/secret/users/bulk-airdrop', {
        method: 'POST',
        body: JSON.stringify({
          amount: parseInt(airdropAmount, 10),
          target: airdropTarget,
          reason: airdropReason.trim() || 'Super Admin ommaviy airdropi'
        })
      });
      if (res.ok) {
        const data = await res.json();
        alert(`✅ ${data.message}`);
        showAirdropModal = false;
        await loadLeaderboardOverview();
        await loadUsers();
      } else {
        const err = await res.json();
        alert(err.detail || "Airdrop yuborishda xatolik");
      }
    } catch (e) {
      alert("Aloqa xatosi yuz berdi");
    } finally {
      isSubmittingAirdrop = false;
    }
  }

  function openCoinModal(user, initialTab = 'boost') {
    selectedUserForCoinModal = user;
    coinModalTab = initialTab;
    targetRankBoost = 1;
    boostExtraCoins = 50;
    exactCoinsValue = user.coins ?? user.elo_rating ?? 0;
    coinDeltaValue = 1000;
    coinActionReason = 'Bosh Administrator tuzatishi';
  }

  function openEloModal(u) {
    openCoinModal(u, 'boost');
  }

  async function handleApplyCoinAction() {
    if (!selectedUserForCoinModal) return;
    isApplyingCoinAction = true;
    try {
      let res;
      if (coinModalTab === 'boost') {
        res = await adminFetch(`/secret/leaderboard/boost-rank/${selectedUserForCoinModal.id}`, {
          method: 'POST',
          body: JSON.stringify({
            target_rank: parseInt(targetRankBoost, 10),
            extra_coins: parseInt(boostExtraCoins || 50, 10),
            reason: coinActionReason.trim() || `Top ${targetRankBoost} ga sun'iy ko'tarish`
          })
        });
      } else if (coinModalTab === 'exact') {
        if (exactCoinsValue === undefined || exactCoinsValue === null || exactCoinsValue < 0) {
          alert("Balans musbat son bo'lishi kerak!");
          isApplyingCoinAction = false;
          return;
        }
        res = await adminFetch(`/secret/users/${selectedUserForCoinModal.id}/set-coins`, {
          method: 'PATCH',
          body: JSON.stringify({
            coins: parseInt(exactCoinsValue, 10),
            reason: coinActionReason.trim() || "Balans qat'iy belgilandi"
          })
        });
      } else if (coinModalTab === 'delta') {
        if (!coinDeltaValue) {
          alert("O'zgarish qiymatini kiriting!");
          isApplyingCoinAction = false;
          return;
        }
        res = await adminFetch(
          `/secret/users/${selectedUserForCoinModal.id}/elo?delta=${parseInt(coinDeltaValue, 10)}&reason=${encodeURIComponent(coinActionReason.trim() || "Delta o'zgarish")}`,
          { method: 'PATCH' }
        );
      }

      if (res && res.ok) {
        const data = await res.json();
        alert(`✅ ${data.message || "Tanga balansi muvaffaqiyatli yangilandi!"}`);
        selectedUserForCoinModal = null;
        await loadLeaderboardOverview();
        await loadUsers();
      } else if (res) {
        const err = await res.json();
        alert(err.detail || "Amalni bajarishda xatolik yuz berdi");
      }
    } catch (e) {
      alert(`Xatolik: ${e.message}`);
    } finally {
      isApplyingCoinAction = false;
    }
  }

  let isExportingExcel = false;

  async function exportToTelegram() {
    isExportingExcel = true;
    try {
      const res = await adminFetch('/secret/users/export-telegram', { method: 'POST' });
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || "Telegramga yuborishda xatolik yuz berdi");
      }
      alert(`✅ ${data.message || "Fayl shaxsiy Telegram botingizga yuborildi!"}`);
    } catch (e) {
      alert(`Xatolik: ${e.message}`);
    } finally {
      isExportingExcel = false;
    }
  }

  async function downloadExport(format = 'xlsx') {
    // In Telegram Mini App WebView, blob downloads are blocked by mobile Android/iOS WebKit.
    // Seamlessly forward XLSX requests to the private Telegram Bot for 100% reliability.
    const isTelegramMiniApp = typeof window !== 'undefined' && Boolean(window.Telegram?.WebApp?.initData);
    if (isTelegramMiniApp && format === 'xlsx') {
      await exportToTelegram();
      return;
    }

    isExportingExcel = true;
    try {
      const res = await adminFetch(`/secret/users/export?format=${format}`);
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || "Yuklab olishda xatolik yuz berdi");
      }

      const blob = await res.blob();
      const downloadUrl = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = downloadUrl;
      a.download = `fxtdm_users_intel_${Date.now()}.${format}`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(downloadUrl);
    } catch (e) {
      alert(e.message);
    } finally {
      isExportingExcel = false;
    }
  }

  async function loadEmergencyStatus() {
    try {
      const res = await adminFetch('/secret/emergency/status');
      if (res.ok) emergencyStatus = await res.json();
    } catch (e) {}
  }

  async function toggleEmergency() {
    const newState = !emergencyStatus.is_enabled;
    const promptMsg = newState
      ? "Platformani to'xtatishni (Maintenance Mode) tasdiqlaysizmi?"
      : "Platformani qayta ishga tushirishni tasdiqlaysizmi?";
    if (!confirm(promptMsg)) return;

    isTogglingEmergency = true;
    try {
      const res = await adminFetch(
        `/secret/emergency/toggle?is_enabled=${newState}&message=${encodeURIComponent(emergencyStatus.message || 'Texnik ishlar')}`,
        { method: 'POST' }
      );
      if (res.ok) {
        emergencyStatus.is_enabled = newState;
        alert(`✅ Platforma holati: ${newState ? "TEXNIK TANAFUSGA TUSHIRILDI" : "QAYTA FAOL BO'LDI"}`);
      }
    } catch (e) {
      alert(e.message);
    } finally {
      isTogglingEmergency = false;
    }
  }

  // Auto-compute total probability weights
  $: totalWeightSum = secretRewards.reduce((s, r) => {
    const isZeroLimit = (r.daily_max_drop === 0 || r.weekly_max_drop === 0 || r.monthly_max_drop === 0);
    const w = parseWeight(r.probability_weight);
    return s + (r.is_active && !isZeroLimit && w > 0 ? w : 0);
  }, 0);

  // ------------------- RIGGED ODDS LOGIC -------------------
  async function loadRiggedOdds() {
    try {
      const data = await getSecretCardsRiggedOdds();
      if (data) {
        if (data.active_period) {
          activePeriodMode = data.active_period;
        }
        if (data.tier_weights) {
          riggedTierWeights = { ...data.tier_weights };
        }
        if (Array.isArray(data.cards)) {
          riggedCardsData = data.cards;
          const map = {};
          data.cards.forEach(c => {
            if (c.card_id && c.drop_tier) {
              map[c.card_id] = c.drop_tier;
            }
          });
          riggedCardOdds = map;
        } else if (data.card_odds && typeof data.card_odds === 'object') {
          riggedCardOdds = { ...data.card_odds };
        }
      }
    } catch (e) {
      console.warn("Rigged odds backend fetch fallback to local:", e);
      try {
        const local = localStorage.getItem(STORAGE_RIGGED_ODDS_KEY);
        if (local) {
          riggedCardOdds = JSON.parse(local);
        } else {
          riggedCardOdds = getDefaultRiggedOdds();
        }
      } catch (err) {
        riggedCardOdds = getDefaultRiggedOdds();
      }
    }
  }

  function setCardTier(cardId, tier) {
    riggedCardOdds = {
      ...riggedCardOdds,
      [cardId]: tier
    };
  }

  function setIndividualCardLimit(cardId, period, val) {
    const cidStr = String(cardId);
    if (!cardSpecialLimits[cidStr]) {
      cardSpecialLimits[cidStr] = { daily: -1, weekly: -1, monthly: -1, enabled: true };
    }
    const num = val === '' ? -1 : parseInt(val, 10);
    cardSpecialLimits[cidStr][period] = isNaN(num) ? -1 : num;
    cardSpecialLimits = { ...cardSpecialLimits };
  }

  function applyPreset(presetName) {
    const nextOdds = {};
    if (presetName === 'standard_balance') {
      for (let i = 1; i <= 25; i++) {
        nextOdds[i] = i <= 16 ? 'medium' : 'low';
      }
    } else if (presetName === 'block_mythic_epic') {
      for (let i = 1; i <= 25; i++) {
        nextOdds[i] = i <= 16 ? 'medium' : 'zero';
      }
    } else if (presetName === 'jackpot_mode') {
      for (let i = 1; i <= 25; i++) {
        nextOdds[i] = i <= 16 ? 'low' : 'high';
      }
    } else if (presetName === 'all_medium') {
      for (let i = 1; i <= 25; i++) {
        nextOdds[i] = 'medium';
      }
    }
    riggedCardOdds = nextOdds;
  }

  async function saveRiggedOdds() {
    isSavingOdds = true;
    oddsSuccessMsg = '';
    try {
      const payload = {
        card_odds: riggedCardOdds,
        tier_weights: riggedTierWeights
      };
      await saveSecretCardsRiggedOdds(payload);
      try {
        localStorage.setItem(STORAGE_RIGGED_ODDS_KEY, JSON.stringify(riggedCardOdds));
      } catch (e) {}
      await loadRiggedOdds();
      oddsSuccessMsg = "✅ 4-darajali kartalar ruletka matritsasi muvaffaqiyatli saqlandi!";
      setTimeout(() => oddsSuccessMsg = '', 4500);
      alert("✅ HAQIQIY KARTA RULETKASI MATRITSASI SERVERGA SAQLANDI!");
    } catch (e) {
      try {
        localStorage.setItem(STORAGE_RIGGED_ODDS_KEY, JSON.stringify(riggedCardOdds));
        alert("⚠️ Server bilan aloqa uzildi, lekin matritsa mahalliy xotiraga (localStorage) to'liq saqlandi!");
      } catch (err) {
        alert("Xatolik: " + e.message);
      }
    } finally {
      isSavingOdds = false;
    }
  }

  async function loadCardLimits() {
    try {
      const data = await getSecretCardsLimits();
      if (data && data.limits) {
        cardLimitsTelemetry = data;
        if (data.active_period) {
          activePeriodMode = data.active_period;
        } else if (data.limits.active_period) {
          activePeriodMode = data.limits.active_period;
        }
        if (data.limits.rarity_limits) {
          cardRarityLimits = { ...cardRarityLimits, ...data.limits.rarity_limits };
        }
        if (data.limits.card_limits) {
          cardSpecialLimits = { ...cardSpecialLimits, ...data.limits.card_limits };
        }
        if (data.limits.pity_config) {
          cardPityConfig = { ...cardPityConfig, ...data.limits.pity_config };
        }
        if (data.limits.duplicate_cashback) {
          cardCashbackConfig = { ...cardCashbackConfig, ...data.limits.duplicate_cashback };
        }
      }
    } catch (e) {
      console.warn("Card limits fetch fallback:", e);
    }
  }

  async function saveCardLimits() {
    isSavingLimits = true;
    limitsSuccessMsg = '';
    limitsErrorMsg = '';
    try {
      const payload = {
        active_period: activePeriodMode,
        rarity_limits: cardRarityLimits,
        card_limits: cardSpecialLimits,
        pity_config: cardPityConfig,
        duplicate_cashback: cardCashbackConfig
      };
      const res = await saveSecretCardsLimits(payload);
      if (res && res.telemetry) {
        cardLimitsTelemetry = res.telemetry;
      }
      await loadRiggedOdds();
      const periodLabel = activePeriodMode === 'daily' ? 'Kunlik' : activePeriodMode === 'weekly' ? 'Haftalik' : 'Oylik';
      limitsSuccessMsg = `✅ Kartalar tushish limitlari (${periodLabel} rejim) va Pity sozlamalari muvaffaqiyatli saqlandi!`;
      setTimeout(() => limitsSuccessMsg = '', 4500);
    } catch (e) {
      limitsErrorMsg = "Xatolik: " + (e.message || "Limitlarni saqlab bo'lmadi");
      setTimeout(() => limitsErrorMsg = '', 4500);
    } finally {
      isSavingLimits = false;
    }
  }

  async function resetCardCounters() {
    if (!confirm("Barcha jonli tushish sanagichlarini (kunlik, haftalik, oylik) nollashtirmoqchimisiz?")) {
      return;
    }
    try {
      const res = await resetSecretCardsCounters();
      if (res && res.telemetry) {
        cardLimitsTelemetry = res.telemetry;
      }
      limitsSuccessMsg = "✅ Barcha tushish sanagichlari nollashtirildi!";
      setTimeout(() => limitsSuccessMsg = '', 4500);
    } catch (e) {
      alert("Xatolik: " + e.message);
    }
  }

  $: totalRiggedWeight = CARDS_CATALOG.reduce((acc, card) => {
    const tier = riggedCardOdds[card.id] || (card.rarity === 'standard' ? 'medium' : 'low');
    const cardServer = riggedCardsData.find(c => c.card_id === card.id);
    const cidStr = String(card.id);
    const indLim = cardSpecialLimits[cidStr] ? cardSpecialLimits[cidStr][activePeriodMode] : undefined;
    const isIndBlocked = indLim === 0 || indLim === '0';
    if (tier === 'zero' || isIndBlocked || (cardServer && cardServer.is_quota_blocked)) {
      return acc;
    }
    const w = riggedTierWeights[tier] !== undefined ? riggedTierWeights[tier] : 20;
    return acc + w;
  }, 0);

  $: zeroBlockedCount = CARDS_CATALOG.filter(card => {
    const tier = riggedCardOdds[card.id] || (card.rarity === 'standard' ? 'medium' : 'low');
    const cardServer = riggedCardsData.find(c => c.card_id === card.id);
    const cidStr = String(card.id);
    const indLim = cardSpecialLimits[cidStr] ? cardSpecialLimits[cidStr][activePeriodMode] : undefined;
    const isIndBlocked = indLim === 0 || indLim === '0';
    return tier === 'zero' || isIndBlocked || (cardServer && cardServer.is_quota_blocked) || (riggedTierWeights[tier] === 0);
  }).length;

  // ------------------- USER VIP & FORCE UNLOCK LOGIC -------------------
  async function searchUserForCards(query) {
    const q = (query || targetSearchQuery || '').trim();
    if (!q) {
      alert("Iltimos, Telegram ID yoki PUBG ID kiriting");
      return;
    }

    isLoadingUserCards = true;
    try {
      let targetUser = users.find(u =>
        String(u.telegram_id) === q ||
        String(u.pubg_id).toLowerCase() === q.toLowerCase() ||
        (u.username && u.username.toLowerCase() === q.toLowerCase().replace('@', ''))
      );

      let tgId = targetUser ? targetUser.telegram_id : parseInt(q);
      if (!tgId || isNaN(tgId)) {
        alert(`O'yinchi topilmadi. To'g'ri Telegram ID yoki PUBG ID kiriting.`);
        isLoadingUserCards = false;
        return;
      }

      const intel = await getSecretUserCards(tgId);
      const cState = intel.cards_state || intel;
      const uData = intel.user || targetUser || intel;
      const tDrop = intel.targeted_drop || {};
      selectedUserCards = {
        telegram_id: tgId,
        in_game_name: intel.in_game_name || uData.in_game_name || targetUser?.in_game_name || `O'yinchi #${tgId}`,
        pubg_id: intel.pubg_id || uData.pubg_id || targetUser?.pubg_id || '-',
        username: intel.username || uData.username || targetUser?.username || '',
        coins: intel.coins ?? intel.elo_rating ?? uData.coins ?? uData.elo_rating ?? 0,
        elo_rating: intel.coins ?? intel.elo_rating ?? uData.coins ?? uData.elo_rating ?? 0,
        is_vip: Boolean(intel.is_vip),
        unlocked_card_ids: intel.unlocked_card_ids ?? cState.unlocked_card_ids ?? [],
        unlocked_card_levels: intel.unlocked_card_levels ?? cState.unlocked_card_levels ?? {},
        active_card_id: intel.active_card_id ?? cState.active_card_id ?? null,
        active_card_taps: intel.active_card_taps ?? cState.active_card_taps ?? 0,
        targeted_drop_card_id: intel.targeted_drop_card_id ?? tDrop.force_card_id ?? null
      };

      selectedTargetedCard = selectedUserCards.targeted_drop_card_id ? String(selectedUserCards.targeted_drop_card_id) : '';
    } catch (e) {
      console.warn("User cards intel error:", e);
      let tgId = parseInt(q);
      if (tgId) {
        selectedUserCards = {
          telegram_id: tgId,
          in_game_name: `O'yinchi #${tgId}`,
          pubg_id: q,
          coins: 0,
          elo_rating: 0,
          is_vip: false,
          unlocked_card_ids: [],
          unlocked_card_levels: {},
          active_card_id: null,
          active_card_taps: 0,
          targeted_drop_card_id: null
        };
        selectedTargetedCard = '';
      } else {
        alert("Foydalanuvchini yuklashda xatolik: " + e.message);
      }
    } finally {
      isLoadingUserCards = false;
    }
  }

  function selectUserForCards(u) {
    activeSection = 'cards';
    targetSearchQuery = String(u.telegram_id);
    searchUserForCards(String(u.telegram_id));
  }

  async function handleToggleUserVip() {
    if (!selectedUserCards) return;
    const newStatus = !selectedUserCards.is_vip;
    isTogglingVip = true;
    try {
      await toggleSecretUserVip(selectedUserCards.telegram_id, newStatus);
      selectedUserCards = {
        ...selectedUserCards,
        is_vip: newStatus
      };
      await searchUserForCards(String(selectedUserCards.telegram_id));
      alert(`✅ ${selectedUserCards.in_game_name} uchun VIP status: ${newStatus ? 'FAOL QILINDI 👑' : 'BEKOR QILINDI'}!`);
    } catch (e) {
      alert("VIP status o'zgartirishda xatolik: " + e.message);
    } finally {
      isTogglingVip = false;
    }
  }

  async function handleForceUnlockAllCards() {
    if (!selectedUserCards) return;
    if (!confirm(`${selectedUserCards.in_game_name} o'yinchisiga BARCHA 25 TA KARTANI ochib berishni tasdiqlaysizmi?`)) return;

    isForceUnlocking = true;
    try {
      const allIds = CARDS_CATALOG.map(c => c.id);
      await secretUserForceUnlock(selectedUserCards.telegram_id, {
        unlock_all: true,
        card_ids: allIds
      });
      selectedUserCards = {
        ...selectedUserCards,
        unlocked_card_ids: allIds,
        active_card_id: null
      };
      await searchUserForCards(String(selectedUserCards.telegram_id));
      alert(`🌟 ${selectedUserCards.in_game_name} ga barcha 25 ta karta 1-click bilan to'liq ochildi!`);
    } catch (e) {
      alert("Xatolik: " + e.message);
    } finally {
      isForceUnlocking = false;
    }
  }

  async function handleResetAllCards() {
    if (!selectedUserCards) return;
    if (!confirm(`${selectedUserCards.in_game_name} o'yinchisining barcha kartalarini qulflashni tasdiqlaysizmi?`)) return;

    isForceUnlocking = true;
    try {
      await secretUserForceUnlock(selectedUserCards.telegram_id, {
        unlock_all: false,
        card_ids: []
      });
      selectedUserCards = {
        ...selectedUserCards,
        unlocked_card_ids: [],
        active_card_id: null
      };
      await searchUserForCards(String(selectedUserCards.telegram_id));
      alert("🔒 Barcha kartalar muvaffaqiyatli qulflandi!");
    } catch (e) {
      alert("Xatolik: " + e.message);
    } finally {
      isForceUnlocking = false;
    }
  }

  async function handleToggleCardLock(cardId) {
    if (!selectedUserCards) return;
    const unlockedSet = new Set(selectedUserCards.unlocked_card_ids || []);
    const isUnlocked = unlockedSet.has(cardId);

    if (isUnlocked) {
      unlockedSet.delete(cardId);
    } else {
      unlockedSet.add(cardId);
    }

    const nextIds = Array.from(unlockedSet);
    try {
      await secretUserForceUnlock(selectedUserCards.telegram_id, {
        unlock_all: false,
        card_ids: nextIds
      });
      selectedUserCards = {
        ...selectedUserCards,
        unlocked_card_ids: nextIds
      };
      await searchUserForCards(String(selectedUserCards.telegram_id));
    } catch (e) {
      alert("Karta holatini o'zgartirishda xatolik: " + e.message);
    }
  }

  async function handleSaveTargetedDrop() {
    if (!selectedUserCards) return;
    isSavingTargeted = true;
    try {
      const cid = selectedTargetedCard ? parseInt(selectedTargetedCard) : null;
      await setSecretUserTargetedDrop(selectedUserCards.telegram_id, cid);
      selectedUserCards = {
        ...selectedUserCards,
        targeted_drop_card_id: cid
      };
      await searchUserForCards(String(selectedUserCards.telegram_id));
      if (cid) {
        const cObj = CARDS_CATALOG.find(c => c.id === cid);
        alert(`🎯 100% NISHON BELGILANDI: Ushbu foydalanuvchi keyingi safar karta tortganda #${cid} - "${cObj?.name?.uz || 'Karta'}" tushadi!`);
      } else {
        alert("🎯 Maqsadli nishon bekor qilindi. Karta umumiy ruletka bo'yicha tushadi.");
      }
    } catch (e) {
      alert("Nishonni saqlashda xatolik: " + e.message);
    } finally {
      isSavingTargeted = false;
    }
  }

  // =========================================================================
  // 6. B2B HOMIYLIK VA VAZIFALAR (TASKS & AUDIT PROOFS) STATE & LOGIC
  // =========================================================================
  let secretTasks = [];
  let isLoadingSecretTasks = false;
  let taskFilter = 'all'; // 'all', 'active', 'queued', 'paused', 'completed_limit'
  let isTaskModalOpen = false;
  let editingTaskId = null;
  let isSavingTask = false;
  let taskActionLoading = {}; // taskId -> string ('status', 'excel', 'zip', 'delete')

  const initialTaskForm = {
    title: '',
    description: '',
    task_type: 'instagram',
    action_type: 'account_follow',
    sponsor_name: '',
    target_url: '',
    target_identifier: '',
    target_limit: 1000,
    is_auto_switch: true,
    queue_order: 1,
    reward_coins: 500,
    reward_spin_tickets: 1,
    timer_seconds: 25,
    required_watch_seconds: 30,
    icon: 'task_alt',
    badge_text: 'HOMIY',
    status: 'active'
  };

  let taskFormData = { ...initialTaskForm };

  $: filteredSecretTasks = secretTasks.filter(t => {
    if (taskFilter === 'all') return true;
    if (taskFilter === 'active') return t.status === 'active';
    if (taskFilter === 'queued') return t.status === 'queued';
    if (taskFilter === 'paused') return t.status === 'paused';
    if (taskFilter === 'completed_limit') return t.status === 'completed_limit';
    return true;
  });

  $: tasksStats = {
    total: secretTasks.length,
    active: secretTasks.filter(t => t.status === 'active').length,
    queued: secretTasks.filter(t => t.status === 'queued').length,
    completed: secretTasks.filter(t => t.status === 'completed_limit').length,
    paused: secretTasks.filter(t => t.status === 'paused').length,
    totalProofs: secretTasks.reduce((acc, t) => acc + (t.screenshot_proofs_count || 0), 0)
  };

  // Smart Task Form Reactive Filters
  $: isTelegramTask = taskFormData.task_type === 'telegram';
  $: isYouTubeTask = taskFormData.task_type === 'youtube';
  $: isVideoWatch = taskFormData.action_type === 'video_watch';
  
  // Timers dynamic visibility
  $: showWatchSeconds = isVideoWatch && isYouTubeTask;
  $: showAntiBotTimer = !isTelegramTask && !isVideoWatch;

  $: targetIdPlaceholder = isTelegramTask 
    ? "@kanal_username yoki -100123456789" 
    : isYouTubeTask 
      ? (isVideoWatch ? "Video ID (masalan: cq-HqCrugPs) yoki bo'sh qoldiring" : "@KanalNomi")
      : taskFormData.task_type === 'tiktok'
        ? "TikTok username (masalan: ._yozaax)"
        : "Akkaunt username (masalan: apex_energy)";

  $: targetUrlPlaceholder = isTelegramTask
    ? "https://t.me/kanal_username"
    : isYouTubeTask
      ? (isVideoWatch ? "https://youtube.com/shorts/... yoki watch?v=..." : "https://youtube.com/@KanalNomi")
      : taskFormData.task_type === 'tiktok'
        ? "https://vt.tiktok.com/... yoki https://tiktok.com/@..."
        : "https://instagram.com/profil_nomi/";

  function handlePlatformChange() {
    if (taskFormData.task_type === 'telegram') {
      taskFormData.action_type = 'channel_join';
      taskFormData.timer_seconds = 0;
      taskFormData.required_watch_seconds = 0;
    } else if (taskFormData.task_type === 'youtube') {
      if (taskFormData.action_type === 'channel_join') {
        taskFormData.action_type = 'video_watch';
      }
      if (taskFormData.action_type === 'video_watch') {
        taskFormData.required_watch_seconds = 30;
        taskFormData.timer_seconds = 0;
      }
    } else {
      if (taskFormData.action_type === 'channel_join') {
        taskFormData.action_type = 'account_follow';
      }
      taskFormData.required_watch_seconds = 0;
      if (!taskFormData.timer_seconds) taskFormData.timer_seconds = 20;
    }
  }

  async function loadSecretTasks() {
    isLoadingSecretTasks = true;
    try {
      const res = await adminFetch('/secret/tasks');
      if (res.ok) {
        const data = await res.json();
        secretTasks = data.tasks || [];
      } else {
        const err = await res.json().catch(() => ({}));
        console.warn("Failed to load secret tasks:", err);
      }
    } catch (e) {
      console.warn("Error loading secret tasks:", e);
    } finally {
      isLoadingSecretTasks = false;
    }
  }

  function openCreateTaskModal() {
    editingTaskId = null;
    taskFormData = {
      ...initialTaskForm,
      status: 'active',
      queue_order: secretTasks.length + 1
    };
    isTaskModalOpen = true;
  }

  function openEditTaskModal(task) {
    editingTaskId = task.id;
    taskFormData = {
      title: task.title,
      description: task.description || '',
      task_type: task.task_type,
      action_type: task.action_type || 'account_follow',
      sponsor_name: task.sponsor_name || '',
      target_url: task.target_url,
      target_identifier: task.target_identifier || '',
      target_limit: task.target_limit || 0,
      is_auto_switch: task.is_auto_switch ?? true,
      queue_order: task.queue_order || 1,
      reward_coins: task.reward_coins || 500,
      reward_spin_tickets: task.reward_spin_tickets || 1,
      timer_seconds: task.timer_seconds || 25,
      required_watch_seconds: task.required_watch_seconds || 30,
      icon: task.icon || 'task_alt',
      badge_text: task.badge_text || 'HOMIY',
      status: task.status || 'active'
    };
    isTaskModalOpen = true;
  }

  function closeTaskModal() {
    isTaskModalOpen = false;
    editingTaskId = null;
  }

  async function handleSaveTask() {
    if (!taskFormData.title.trim() || !taskFormData.target_url.trim()) {
      alert("Iltimos, vazifa nomi va nishon havolasini kiriting!");
      return;
    }

    const rawUrl = normalizeExternalUrl(taskFormData.target_url.trim(), taskFormData.task_type);

    isSavingTask = true;
    try {
      const payload = {
        title: taskFormData.title.trim(),
        description: taskFormData.description.trim() || null,
        task_type: taskFormData.task_type,
        action_type: taskFormData.action_type,
        sponsor_name: taskFormData.sponsor_name.trim() || null,
        target_url: rawUrl,
        target_identifier: taskFormData.target_identifier.trim() || null,
        target_limit: parseInt(taskFormData.target_limit) || 0,
        is_auto_switch: Boolean(taskFormData.is_auto_switch),
        queue_order: parseInt(taskFormData.queue_order) || 0,
        reward_coins: parseInt(taskFormData.reward_coins) || 0,
        reward_spin_tickets: parseInt(taskFormData.reward_spin_tickets) || 0,
        timer_seconds: parseInt(taskFormData.timer_seconds) || 0,
        required_watch_seconds: parseInt(taskFormData.required_watch_seconds) || 0,
        icon: taskFormData.icon || 'task_alt',
        badge_text: taskFormData.badge_text.trim() || null,
        is_active: taskFormData.status === 'active',
        status: taskFormData.status || 'active'
      };

      const url = editingTaskId ? `/secret/tasks/${editingTaskId}` : '/secret/tasks';
      const method = editingTaskId ? 'PUT' : 'POST';

      const res = await adminFetch(url, {
        method,
        body: JSON.stringify(payload)
      });

      if (res.ok) {
        alert(editingTaskId ? "✅ Homiylik vazifasi muvaffaqiyatli yangilandi!" : "✅ Yangi homiylik vazifasi muvaffaqiyatli saqlandi!");
        closeTaskModal();
        await loadSecretTasks();
      } else {
        const err = await res.json().catch(() => ({}));
        alert("Xatolik: " + (err.detail || "Vazifani saqlashda xatolik yuz berdi"));
      }
    } catch (e) {
      alert("Aloqa xatosi: " + e.message);
    } finally {
      isSavingTask = false;
    }
  }

  async function handleToggleTaskStatus(task) {
    taskActionLoading = { ...taskActionLoading, [task.id]: 'status' };
    try {
      const res = await adminFetch(`/secret/tasks/${task.id}/toggle-status`, {
        method: 'POST'
      });
      if (res.ok) {
        await loadSecretTasks();
      } else {
        const err = await res.json().catch(() => ({}));
        alert("Statusni o'zgartirishda xatolik: " + (err.detail || res.statusText));
      }
    } catch (e) {
      alert("Aloqa xatosi: " + e.message);
    } finally {
      taskActionLoading = { ...taskActionLoading, [task.id]: null };
    }
  }

  async function handleDeleteTask(task) {
    if (!confirm(`Haqiqatan ham "${task.title}" vazifasini va unga tegishli barcha isbotlovchi skrinshotlarni o'chirmoqchimisiz?`)) {
      return;
    }
    taskActionLoading = { ...taskActionLoading, [task.id]: 'delete' };
    try {
      const res = await adminFetch(`/secret/tasks/${task.id}`, {
        method: 'DELETE'
      });
      if (res.ok) {
        alert("✅ Vazifa o'chirildi.");
        await loadSecretTasks();
      } else {
        const err = await res.json().catch(() => ({}));
        alert("O'chirishda xatolik: " + (err.detail || res.statusText));
      }
    } catch (e) {
      alert("Aloqa xatosi: " + e.message);
    } finally {
      taskActionLoading = { ...taskActionLoading, [task.id]: null };
    }
  }

  async function handleDownloadExcel(task) {
    taskActionLoading = { ...taskActionLoading, [task.id]: 'excel' };
    try {
      const res = await adminFetch(`/secret/tasks/${task.id}/export-excel`);
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        alert("Excel hisobotni yuklab olishda xatolik: " + (err.detail || res.statusText));
        return;
      }
      const blob = await res.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      const disposition = res.headers.get('content-disposition');
      let filename = `fxtdm_task_${task.id}_report.xlsx`;
      if (disposition && disposition.includes('filename=')) {
        const match = disposition.match(/filename=["']?([^"';]+)["']?/);
        if (match && match[1]) filename = match[1];
      }
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      window.URL.revokeObjectURL(url);
      document.body.removeChild(a);
    } catch (e) {
      alert("Yuklab olishda xatolik: " + e.message);
    } finally {
      taskActionLoading = { ...taskActionLoading, [task.id]: null };
    }
  }

  async function handleDownloadZip(task) {
    taskActionLoading = { ...taskActionLoading, [task.id]: 'zip' };
    try {
      const res = await adminFetch(`/secret/tasks/${task.id}/export-zip`);
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        alert("ZIP arxivni yuklab olishda xatolik: " + (err.detail || res.statusText));
        return;
      }
      const blob = await res.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      const disposition = res.headers.get('content-disposition');
      let filename = `fxtdm_task_${task.id}_proofs.zip`;
      if (disposition && disposition.includes('filename=')) {
        const match = disposition.match(/filename=["']?([^"';]+)["']?/);
        if (match && match[1]) filename = match[1];
      }
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      window.URL.revokeObjectURL(url);
      document.body.removeChild(a);
    } catch (e) {
      alert("Yuklab olishda xatolik: " + e.message);
    } finally {
      taskActionLoading = { ...taskActionLoading, [task.id]: null };
    }
  }

  function getPlatformMeta(type) {
    switch (type) {
      case 'telegram':
        return { label: 'Telegram', color: 'text-sky-400 bg-sky-500/10 border-sky-500/30', icon: '✈️' };
      case 'instagram':
        return { label: 'Instagram', color: 'text-pink-400 bg-pink-500/10 border-pink-500/30', icon: '📸' };
      case 'tiktok':
        return { label: 'TikTok', color: 'text-cyan-400 bg-cyan-500/10 border-cyan-500/30', icon: '🎵' };
      case 'youtube':
        return { label: 'YouTube', color: 'text-rose-400 bg-rose-500/10 border-rose-500/30', icon: '▶️' };
      default:
        return { label: 'Hamkor', color: 'text-amber-400 bg-amber-500/10 border-amber-500/30', icon: '🤝' };
    }
  }

  function getActionLabel(action) {
    switch (action) {
      case 'account_follow':
        return '👤 Profilga Obuna';
      case 'post_like':
        return '❤️ Postga Like';
      case 'channel_join':
        return '📢 Kanalga A\'zo';
      case 'video_watch':
        return '⏱️ Video Tomosha';
      default:
        return '✅ Amal Bajarish';
    }
  }

  function getStatusMeta(status) {
    switch (status) {
      case 'active':
        return { label: 'FAOL (ACTIVE)', bg: 'bg-emerald-500/20 text-emerald-300 border-emerald-500/40', dot: 'bg-emerald-400 shadow-neon-emerald' };
      case 'queued':
        return { label: 'NAVBATDA (QUEUED)', bg: 'bg-cyan-500/20 text-cyan-300 border-cyan-500/40', dot: 'bg-cyan-400 shadow-neon-cyan' };
      case 'paused':
        return { label: 'PAUZADA (PAUSED)', bg: 'bg-amber-500/20 text-amber-300 border-amber-500/40', dot: 'bg-amber-400 shadow-neon-amber' };
      case 'completed_limit':
        return { label: 'LIMIT TO\'LDI (100%)', bg: 'bg-slate-700/40 text-slate-400 border-slate-600', dot: 'bg-slate-500' };
      default:
        return { label: status ? status.toUpperCase() : 'NOFAOL', bg: 'bg-slate-800 text-slate-400 border-slate-700', dot: 'bg-slate-500' };
    }
  }

  // --- 6. Admin Management Handlers ---
  async function loadAdmins() {
    isLoadingAdmins = true;
    try {
      const res = await adminFetch('/secret/admins');
      if (res.ok) {
        adminList = await res.json();
      }
    } catch (e) {
      console.warn("Load admins error:", e);
    } finally {
      isLoadingAdmins = false;
    }
  }

  async function loadStealthKeyInfo() {
    try {
      const res = await adminFetch('/secret/stealth-passkey-info');
      if (res.ok) {
        stealthKeyInfo = await res.json();
      }
    } catch (e) {
      console.warn("Load stealth info error:", e);
    }
  }

  async function handleCreateSuperAdmin() {
    createSuperAdminError = '';
    createSuperAdminMsg = '';

    const cleanTgId = String(newSuperTgId || '').trim();
    const cleanPwd = String(newSuperPassword || '').trim();
    const cleanConfirm = String(newSuperConfirmPassword || '').trim();

    if (!cleanTgId) {
      createSuperAdminError = "Iltimos, Telegram ID raqamini kiriting!";
      return;
    }
    const parsedTgId = parseInt(cleanTgId, 10);
    if (isNaN(parsedTgId) || parsedTgId <= 0) {
      createSuperAdminError = "Telegram ID faqat musbat raqamlardan iborat bo'lishi kerak!";
      return;
    }
    if (!cleanPwd) {
      createSuperAdminError = "Iltimos, yangi Super Admin parolini kiriting!";
      return;
    }
    if (cleanPwd.length < 8) {
      createSuperAdminError = "Parol kamida 8 ta belgidan iborat bo'lishi shart!";
      return;
    }
    if (!/[A-Z]/.test(cleanPwd)) {
      createSuperAdminError = "Parolda kamida 1 ta katta harf (A-Z) bo'lishi shart!";
      return;
    }
    if (!/[a-z]/.test(cleanPwd)) {
      createSuperAdminError = "Parolda kamida 1 ta kichik harf (a-z) bo'lishi shart!";
      return;
    }
    if (!/\d/.test(cleanPwd)) {
      createSuperAdminError = "Parolda kamida 1 ta raqam (0-9) bo'lishi shart!";
      return;
    }
    if (!/[!@#$%^&*(),.?":{}|<>\-_+=\[\]\\/`~]/.test(cleanPwd)) {
      createSuperAdminError = "Parolda kamida 1 ta maxsus belgi (!@#$%^&*...) bo'lishi shart!";
      return;
    }
    if (!cleanConfirm) {
      createSuperAdminError = "Iltimos, parolni tasdiqlash maydoniga ham parolni qayta kiriting!";
      return;
    }
    if (cleanPwd !== cleanConfirm) {
      createSuperAdminError = "Kiritilgan parollar bir-biriga mos kelmadi! Ikkala maydondagi parolni bir xil kiriting.";
      return;
    }

    isCreatingSuperAdmin = true;

    try {
      const res = await adminFetch('/secret/admins/super', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          telegram_id: parsedTgId,
          username: newSuperUsername.trim() || null,
          full_name: newSuperFullName.trim() || null,
          password: cleanPwd,
          confirm_password: cleanConfirm
        })
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data?.detail || "Super Admin qo'shishda xatolik yuz berdi");
      }
      createSuperAdminMsg = data.message || "Yangi Super Admin muvaffaqiyatli qo'shildi va butun tizim boshqaruvi berildi!";
      newSuperTgId = '';
      newSuperUsername = '';
      newSuperFullName = '';
      newSuperPassword = '';
      newSuperConfirmPassword = '';
      await loadAdmins();
    } catch (err) {
      createSuperAdminError = err.message;
    } finally {
      isCreatingSuperAdmin = false;
    }
  }

  async function handleToggleAdminActive(adminItem) {
    if (!confirm(`Haqiqatdan ham admin (#${adminItem.telegram_id}) faollik holatini o'zgartirmoqchimisiz?`)) return;
    try {
      const res = await adminFetch(`/secret/admins/${adminItem.id}/toggle-active`, {
        method: 'PATCH'
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        alert(data?.detail || "Holatni o'zgartirishda xatolik");
        return;
      }
      await loadAdmins();
    } catch (e) {
      alert("Server xatosi: " + e.message);
    }
  }

  async function handleDeleteAdmin(adminItem) {
    if (!confirm(`DIQQAT: Admin (#${adminItem.telegram_id}) hisobi butunlay o'chiriladi. Ushbu amalni ortga qaytarib bo'lmaydi. Davom etasizmi?`)) return;
    try {
      const res = await adminFetch(`/secret/admins/${adminItem.id}`, {
        method: 'DELETE'
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        alert(data?.detail || "Adminni o'chirishda xatolik");
        return;
      }
      await loadAdmins();
    } catch (e) {
      alert("Server xatosi: " + e.message);
    }
  }

  async function handleChangeSuperAdminPassword() {
    changeAdminPwdError = '';
    changeAdminPwdMsg = '';

    const cleanCurr = String(currAdminPwd || '').trim();
    const cleanNew = String(newAdminPwd || '').trim();
    const cleanConfirm = String(confirmAdminPwd || '').trim();

    if (!cleanCurr) {
      changeAdminPwdError = "Iltimos, amaldagi joriy parolingizni kiriting!";
      return;
    }
    if (!cleanNew) {
      changeAdminPwdError = "Iltimos, yangi parolni kiriting!";
      return;
    }
    if (cleanNew.length < 8) {
      changeAdminPwdError = "Yangi parol kamida 8 ta belgidan iborat bo'lishi shart!";
      return;
    }
    if (!/[A-Z]/.test(cleanNew)) {
      changeAdminPwdError = "Yangi parolda kamida 1 ta katta harf (A-Z) bo'lishi shart!";
      return;
    }
    if (!/[a-z]/.test(cleanNew)) {
      changeAdminPwdError = "Yangi parolda kamida 1 ta kichik harf (a-z) bo'lishi shart!";
      return;
    }
    if (!/\d/.test(cleanNew)) {
      changeAdminPwdError = "Yangi parolda kamida 1 ta raqam (0-9) bo'lishi shart!";
      return;
    }
    if (!/[!@#$%^&*(),.?":{}|<>\-_+=\[\]\\/`~]/.test(cleanNew)) {
      changeAdminPwdError = "Yangi parolda kamida 1 ta maxsus belgi (!@#$%^&*...) bo'lishi shart!";
      return;
    }
    if (!cleanConfirm) {
      changeAdminPwdError = "Iltimos, yangi parolni tasdiqlash maydoniga ham qayta kiriting!";
      return;
    }
    if (cleanNew !== cleanConfirm) {
      changeAdminPwdError = "Kiritilgan yangi parollar bir-biriga mos kelmadi! Ikkala maydonga ham bir xil parol kiriting.";
      return;
    }

    isChangingAdminPwd = true;

    try {
      const res = await adminFetch('/secret/change-password', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          current_password: cleanCurr,
          new_password: cleanNew,
          confirm_password: cleanConfirm
        })
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data?.detail || "Parolni o'zgartirishda xatolik");
      }
      changeAdminPwdMsg = data.message || "Super Admin paroli muvaffaqiyatli yangilandi!";
      currAdminPwd = '';
      newAdminPwd = '';
      confirmAdminPwd = '';
    } catch (err) {
      changeAdminPwdError = err.message;
    } finally {
      isChangingAdminPwd = false;
    }
  }

  async function handleChangeStealthPasskey() {
    changeStealthKeyError = '';
    changeStealthKeyMsg = '';

    const cleanCurr = String(currStealthKey || '').trim();
    const cleanNew = String(newStealthKey || '').trim();
    const cleanConfirm = String(confirmStealthKey || '').trim();

    if (!cleanCurr) {
      changeStealthKeyError = "Iltimos, amaldagi joriy Stealth kodni kiriting!";
      return;
    }
    if (!cleanNew) {
      changeStealthKeyError = "Iltimos, yangi Stealth kodni kiriting!";
      return;
    }
    if (cleanNew.length < 8) {
      changeStealthKeyError = "Yangi Stealth kod kamida 8 ta belgidan iborat bo'lishi shart!";
      return;
    }
    if (!/[A-Z]/.test(cleanNew)) {
      changeStealthKeyError = "Yangi Stealth kodda kamida 1 ta katta harf (A-Z) bo'lishi shart!";
      return;
    }
    if (!/[a-z]/.test(cleanNew)) {
      changeStealthKeyError = "Yangi Stealth kodda kamida 1 ta kichik harf (a-z) bo'lishi shart!";
      return;
    }
    if (!/\d/.test(cleanNew)) {
      changeStealthKeyError = "Yangi Stealth kodda kamida 1 ta raqam (0-9) bo'lishi shart!";
      return;
    }
    if (!/[!@#$%^&*(),.?":{}|<>\-_+=\[\]\\/`~]/.test(cleanNew)) {
      changeStealthKeyError = "Yangi Stealth kodda kamida 1 ta maxsus belgi (!@#$%^&*...) bo'lishi shart!";
      return;
    }
    if (!cleanConfirm) {
      changeStealthKeyError = "Iltimos, yangi Stealth kodni tasdiqlash maydoniga ham qayta kiriting!";
      return;
    }
    if (cleanNew !== cleanConfirm) {
      changeStealthKeyError = "Kiritilgan yangi Stealth kodlar bir-biriga mos kelmadi!";
      return;
    }

    isChangingStealthKey = true;

    try {
      const res = await adminFetch('/secret/change-stealth-passkey', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          current_passkey: cleanCurr,
          new_passkey: cleanNew,
          confirm_passkey: cleanConfirm
        })
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data?.detail || "Stealth kalitni o'zgartirishda xatolik");
      }
      changeStealthKeyMsg = data.message || "Secret Room stealth kaliti muvaffaqiyatli yangilandi!";
      currStealthKey = '';
      newStealthKey = '';
      confirmStealthKey = '';
      await loadStealthKeyInfo();
    } catch (err) {
      changeStealthKeyError = err.message;
    } finally {
      isChangingStealthKey = false;
    }
  }

  // ============================================================
  // UNIVERSAL CLIPBOARD & CUSTOM CONTEXT-MENU ENGINE FOR INPUTS
  // ============================================================
  let contextMenu = {
    visible: false,
    x: 0,
    y: 0,
    targetInput: null
  };
  let pasteToast = '';
  let pasteToastTimer = null;

  function showToast(msg) {
    pasteToast = msg;
    if (pasteToastTimer) clearTimeout(pasteToastTimer);
    pasteToastTimer = setTimeout(() => { pasteToast = ''; }, 2200);
  }

  function handleInputContextMenu(e) {
    const input = e.target.closest('input, textarea');
    if (!input) return;

    // Right-click on any input or textarea
    e.preventDefault();
    e.stopPropagation();

    const menuWidth = 195;
    const menuHeight = 170;
    const posX = Math.min(e.clientX, (typeof window !== 'undefined' ? window.innerWidth : 1200) - menuWidth - 12);
    const posY = Math.min(e.clientY, (typeof window !== 'undefined' ? window.innerHeight : 800) - menuHeight - 12);

    contextMenu = {
      visible: true,
      x: Math.max(10, posX),
      y: Math.max(10, posY),
      targetInput: input
    };
  }

  function closeContextMenu() {
    contextMenu.visible = false;
    contextMenu.targetInput = null;
  }

  function applyTextToInput(input, text) {
    if (!input) return;
    input.focus();
    const start = input.selectionStart ?? (input.value ? input.value.length : 0);
    const end = input.selectionEnd ?? (input.value ? input.value.length : 0);
    const currentVal = input.value || '';
    const updatedVal = currentVal.slice(0, start) + text + currentVal.slice(end);

    input.value = updatedVal;
    input.dispatchEvent(new Event('input', { bubbles: true }));
    input.dispatchEvent(new Event('change', { bubbles: true }));

    const newCursor = start + text.length;
    try {
      input.setSelectionRange(newCursor, newCursor);
    } catch (_) {}
  }

  async function pasteIntoField(input) {
    if (!input) return;
    input.focus();

    // 1. Modern Async Clipboard API
    if (typeof navigator !== 'undefined' && navigator.clipboard && navigator.clipboard.readText) {
      try {
        const text = await navigator.clipboard.readText();
        if (text !== undefined && text !== null && text !== '') {
          applyTextToInput(input, text);
          showToast("📋 Matn muvaffaqiyatli joylandi!");
          return;
        }
      } catch (err) {
        console.warn("navigator.clipboard.readText() blocked or unsupported:", err);
      }
    }

    // 2. Fallback: Prompt dialog for Telegram Desktop CEF sandbox
    const pasted = window.prompt("Matnni shu yerga joylang (Ctrl+V) va OK bosing:", "");
    if (pasted !== null && pasted !== '') {
      applyTextToInput(input, pasted);
      showToast("📋 Matn muvaffaqiyatli joylandi!");
    }
  }

  async function handlePasteContext() {
    if (!contextMenu.targetInput) return;
    const input = contextMenu.targetInput;
    closeContextMenu();
    await pasteIntoField(input);
  }

  async function handleCopyContext() {
    if (!contextMenu.targetInput) return;
    const input = contextMenu.targetInput;
    closeContextMenu();

    const start = input.selectionStart ?? 0;
    const end = input.selectionEnd ?? (input.value ? input.value.length : 0);
    const selected = (input.value || '').substring(start, end);
    const textToCopy = selected || input.value;
    if (!textToCopy) return;

    if (typeof navigator !== 'undefined' && navigator.clipboard && navigator.clipboard.writeText) {
      try {
        await navigator.clipboard.writeText(textToCopy);
        showToast("📄 Nusxa olindi!");
        return;
      } catch (_) {}
    }

    try {
      input.select();
      document.execCommand('copy');
      showToast("📄 Nusxa olindi!");
    } catch (_) {}
  }

  async function handleCutContext() {
    if (!contextMenu.targetInput) return;
    const input = contextMenu.targetInput;
    closeContextMenu();

    const start = input.selectionStart ?? 0;
    const end = input.selectionEnd ?? (input.value ? input.value.length : 0);
    const selected = (input.value || '').substring(start, end);
    const textToCut = selected || input.value;
    if (!textToCut) return;

    if (typeof navigator !== 'undefined' && navigator.clipboard && navigator.clipboard.writeText) {
      try {
        await navigator.clipboard.writeText(textToCut);
      } catch (_) {}
    }

    applyTextToInput(input, '');
    showToast("✂️ Kesib olindi!");
  }

  function handleClearContext() {
    if (!contextMenu.targetInput) return;
    const input = contextMenu.targetInput;
    closeContextMenu();
    input.value = '';
    input.dispatchEvent(new Event('input', { bubbles: true }));
    input.dispatchEvent(new Event('change', { bubbles: true }));
    showToast("🧹 Tozalandi!");
  }
</script>

<svelte:window 
  on:keydown={(e) => { if (e.key === 'Escape' && contextMenu.visible) closeContextMenu(); }} 
  on:click={(e) => { if (contextMenu.visible && !e.target.closest('#cyber-context-menu')) closeContextMenu(); }}
/>

{#if !$isStealthMaster}
  <div class="p-12 text-center text-xs font-mono text-rose-400">
    ⛔ Ruxsat berilmagan hudud.
  </div>
{:else}
  <div class="space-y-6">
    <!-- Top Stealth Banner -->
    <div class="p-4 rounded-xl bg-amber-500/10 border border-amber-500/30 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 shadow-neon-amber">
      <div class="flex items-center gap-3">
        <div class="w-10 h-10 rounded-lg bg-amber-500/20 border border-amber-500/50 flex items-center justify-center text-amber-300">
          <AdminIcon name="security" size={20} color="#f59e0b" />
        </div>
        <div>
          <h2 class="font-headline font-black text-sm tracking-wider text-amber-300 flex items-center gap-2">
            SECRET STEALTH COMMAND ROOM
          </h2>
          <p class="text-[11px] font-mono text-amber-400/80">
            Faqat Bosh Administratorga tegishli izolyatsiyalangan maxfiy boshqaruv zali.
          </p>
        </div>
      </div>

      <div class="flex items-center gap-2 flex-wrap">
        <button type="button"
          on:click={openStealthPasskeyModal}
          class="px-3.5 py-2 rounded-lg bg-gradient-to-r from-amber-500/25 to-rose-500/25 hover:from-amber-500/40 hover:to-rose-500/40 text-amber-300 hover:text-white text-xs font-headline font-black border border-amber-500/50 flex items-center gap-1.5 shadow-neon-amber transition-all active:scale-95 cursor-pointer"
          title="Maxfiy Xona kirish kodini (Stealth Master Passkey) o'zgartirish"
        >
          <AdminIcon name="security" size={16} color="#fbbf24" />
          <span>🛡️ Yashirin So'zni O'zgartirish</span>
        </button>

        <button type="button"
          on:click={() => downloadExport('xlsx')}
          disabled={isExportingExcel}
          class="px-3.5 py-2 rounded-lg bg-emerald-500 hover:bg-emerald-400 text-black text-xs font-headline font-black flex items-center gap-1.5 shadow-lg transition-transform active:scale-95 disabled:opacity-50"
          title="Faylni yuklab olish yoki TMA da to'g'ridan-to'g'ri botga yuborish"
        >
          {#if isExportingExcel}
            <AdminIcon name="refresh" size={16} className="animate-spin" color="#000" />
            <span>Tayyorlanmoqda...</span>
          {:else}
            <AdminIcon name="table_view" size={16} color="#000" />
            <span>Excel (.xlsx) Yuklab Olish</span>
          {/if}
        </button>
        <button type="button"
          on:click={exportToTelegram}
          disabled={isExportingExcel}
          class="px-3 py-2 rounded-lg bg-sky-600/30 hover:bg-sky-600/50 text-sky-300 text-xs font-mono font-bold border border-sky-500/40 flex items-center gap-1 transition-transform active:scale-95 disabled:opacity-50"
          title="Faylni bevosita shaxsiy Telegram botingizga jo'natish"
        >
          <span>📱 Botga Jo'natish</span>
        </button>
        <button type="button"
          on:click={() => downloadExport('csv')}
          disabled={isExportingExcel}
          class="px-3 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-mono border border-slate-700"
        >
          CSV
        </button>
      </div>
    </div>

    <!-- Section Tabs: Clean, Non-Sticky Tactical HUD Navigation Bar -->
    <div class="relative w-full rounded-2xl bg-cyber-bunker/95 border border-slate-800/80 p-2 shadow-xl backdrop-blur-md">
      <div 
        class="flex items-center gap-2 overflow-x-auto no-scrollbar scroll-smooth whitespace-nowrap py-1 px-1"
        on:wheel={(e) => {
          if (e.deltaY !== 0 && e.currentTarget.scrollWidth > e.currentTarget.clientWidth) {
            e.currentTarget.scrollLeft += e.deltaY;
          }
        }}
      >
        <!-- Tab 1: Cards Odds & VIP -->
        <button type="button"
          on:click={() => activeSection = 'cards'}
          class="px-3.5 py-2 rounded-xl text-xs font-headline font-bold transition-all duration-200 flex items-center gap-2 flex-shrink-0 cursor-pointer {activeSection === 'cards' ? 'bg-gradient-to-r from-amber-400 via-yellow-400 to-amber-500 text-black font-black shadow-neon-amber ring-2 ring-amber-300/70 border-amber-300' : 'bg-slate-900/90 hover:bg-slate-800/90 border border-slate-800 hover:border-slate-700 text-slate-300 hover:text-white shadow-sm'}"
        >
          <AdminIcon name="style" size={16} color={activeSection === 'cards' ? '#000' : '#f59e0b'} />
          <span>🎴 Karta Ruletkasi & VIP</span>
        </button>

        <!-- Tab 2: True RNG Matrix -->
        <button type="button"
          on:click={() => activeSection = 'matrix'}
          class="px-3.5 py-2 rounded-xl text-xs font-headline font-bold transition-all duration-200 flex items-center gap-2 flex-shrink-0 cursor-pointer {activeSection === 'matrix' ? 'bg-gradient-to-r from-cyan-400 via-teal-400 to-cyan-500 text-black font-black shadow-neon-cyan ring-2 ring-cyan-300/70 border-cyan-300' : 'bg-slate-900/90 hover:bg-slate-800/90 border border-slate-800 hover:border-slate-700 text-slate-300 hover:text-white shadow-sm'}"
        >
          <AdminIcon name="tune" size={16} color={activeSection === 'matrix' ? '#000' : '#06b6d4'} />
          <span>🎚️ True RNG Baraban</span>
        </button>

        <!-- Tab 3: Deliveries -->
        <button type="button"
          on:click={() => { activeSection = 'deliveries'; loadSpinDeliveries(); }}
          class="px-3.5 py-2 rounded-xl text-xs font-headline font-bold transition-all duration-200 flex items-center gap-2 flex-shrink-0 cursor-pointer {activeSection === 'deliveries' ? 'bg-gradient-to-r from-amber-500 via-yellow-400 to-amber-500 text-black font-black shadow-neon-amber ring-2 ring-amber-300/70 border-amber-300' : 'bg-slate-900/90 hover:bg-slate-800/90 border border-slate-800 hover:border-slate-700 text-slate-300 hover:text-white shadow-sm'}"
        >
          <AdminIcon name="redeem" size={16} color={activeSection === 'deliveries' ? '#000' : '#f59e0b'} />
          <span>🎁 Sovrinlar & UC Yetkazish</span>
          <span class="px-1.5 py-0.5 rounded text-[10px] font-mono font-bold {activeSection === 'deliveries' ? 'bg-black/20 text-black' : 'bg-slate-800 text-amber-400 border border-amber-500/30'}">
            {spinDeliveryStats.pending_count}
          </span>
        </button>

        <!-- Tab 4: User Intel -->
        <button type="button"
          on:click={() => activeSection = 'users'}
          class="px-3.5 py-2 rounded-xl text-xs font-headline font-bold transition-all duration-200 flex items-center gap-2 flex-shrink-0 cursor-pointer {activeSection === 'users' ? 'bg-gradient-to-r from-emerald-400 via-teal-400 to-emerald-500 text-black font-black shadow-neon-emerald ring-2 ring-emerald-300/70 border-emerald-300' : 'bg-slate-900/90 hover:bg-slate-800/90 border border-slate-800 hover:border-slate-700 text-slate-300 hover:text-white shadow-sm'}"
        >
          <AdminIcon name="people_alt" size={16} color={activeSection === 'users' ? '#000' : '#10b981'} />
          <span>👥 Intel Foydalanuvchilar Bazasi</span>
          <span class="px-1.5 py-0.5 rounded text-[10px] font-mono font-bold {activeSection === 'users' ? 'bg-black/20 text-black' : 'bg-slate-800 text-emerald-400 border border-emerald-500/30'}">
            {totalUsers}
          </span>
        </button>

        <!-- Tab 4.5: Leaderboard & Ghost Bots -->
        <button type="button"
          on:click={() => { activeSection = 'leaderboard'; loadLeaderboardOverview(); }}
          class="px-3.5 py-2 rounded-xl text-xs font-headline font-bold transition-all duration-200 flex items-center gap-2 flex-shrink-0 cursor-pointer {activeSection === 'leaderboard' ? 'bg-gradient-to-r from-amber-400 via-orange-500 to-yellow-500 text-black font-black shadow-neon-amber ring-2 ring-amber-300/70 border-amber-300' : 'bg-slate-900/90 hover:bg-slate-800/90 border border-slate-800 hover:border-slate-700 text-slate-300 hover:text-white shadow-sm'}"
        >
          <AdminIcon name="insights" size={16} color={activeSection === 'leaderboard' ? '#000' : '#f59e0b'} />
          <span>🏆 Reyting & Sun'iy O'yinchilar</span>
          <span class="px-1.5 py-0.5 rounded text-[10px] font-mono font-bold {activeSection === 'leaderboard' ? 'bg-black/20 text-black' : 'bg-slate-800 text-amber-400 border border-amber-500/30'}">
            {leaderboardOverview?.total_bot_users || 0} Bot
          </span>
        </button>

        <!-- Tab 5: Kill Switch -->
        <button type="button"
          on:click={() => activeSection = 'emergency'}
          class="px-3.5 py-2 rounded-xl text-xs font-headline font-bold transition-all duration-200 flex items-center gap-2 flex-shrink-0 cursor-pointer {activeSection === 'emergency' ? 'bg-gradient-to-r from-rose-500 via-red-500 to-rose-600 text-white font-black shadow-neon-red ring-2 ring-rose-400/70 border-rose-400' : 'bg-slate-900/90 hover:bg-slate-800/90 border border-slate-800 hover:border-slate-700 text-slate-300 hover:text-white shadow-sm'}"
        >
          <AdminIcon name="warning" size={16} color={activeSection === 'emergency' ? '#fff' : '#f43f5e'} />
          <span>⚠️ Favqulodda Kill-Switch</span>
        </button>

        <!-- Tab 6: Tasks -->
        <button type="button"
          on:click={() => { activeSection = 'tasks'; loadSecretTasks(); }}
          class="px-3.5 py-2 rounded-xl text-xs font-headline font-bold transition-all duration-200 flex items-center gap-2 flex-shrink-0 cursor-pointer {activeSection === 'tasks' ? 'bg-gradient-to-r from-indigo-500 via-purple-500 to-cyan-500 text-white font-black shadow-neon-purple ring-2 ring-indigo-300/70 border-indigo-400' : 'bg-slate-900/90 hover:bg-slate-800/90 border border-slate-800 hover:border-slate-700 text-slate-300 hover:text-white shadow-sm'}"
        >
          <AdminIcon name="target" size={16} color={activeSection === 'tasks' ? '#fff' : '#818cf8'} />
          <span>🎯 B2B Homiylik & Vazifalar</span>
          <span class="px-1.5 py-0.5 rounded text-[10px] font-mono font-bold {activeSection === 'tasks' ? 'bg-black/20 text-white' : 'bg-slate-800 text-indigo-400 border border-indigo-500/30'}">
            {tasksStats.total}
          </span>
        </button>

        <!-- Tab 7: Super Admins -->
        <button type="button"
          on:click={() => { activeSection = 'admins'; loadAdmins(); loadStealthKeyInfo(); }}
          class="px-3.5 py-2 rounded-xl text-xs font-headline font-bold transition-all duration-200 flex items-center gap-2 flex-shrink-0 cursor-pointer {activeSection === 'admins' ? 'bg-gradient-to-r from-purple-500 via-fuchsia-500 to-amber-400 text-black font-black shadow-neon-purple ring-2 ring-purple-300/70 border-purple-300' : 'bg-slate-900/90 hover:bg-slate-800/90 border border-slate-800 hover:border-slate-700 text-slate-300 hover:text-white shadow-sm'}"
        >
          <AdminIcon name="admin_panel_settings" size={16} color={activeSection === 'admins' ? '#000' : '#c084fc'} />
          <span>👑 Super Admin & Xavfsizlik</span>
          <span class="px-1.5 py-0.5 rounded text-[10px] font-mono font-bold {activeSection === 'admins' ? 'bg-black/20 text-black' : 'bg-slate-800 text-purple-400 border border-purple-500/30'}">
            {adminList.length}
          </span>
        </button>

        <!-- Tab 8: Tizim Texnik Holati & DevOps HUD -->
        <button type="button"
          on:click={() => { activeSection = 'telemetry'; loadSystemTelemetry(); }}
          class="px-3.5 py-2 rounded-xl text-xs font-headline font-bold transition-all duration-200 flex items-center gap-2 flex-shrink-0 cursor-pointer {activeSection === 'telemetry' ? 'bg-gradient-to-r from-emerald-400 via-teal-400 to-cyan-500 text-black font-black shadow-neon-emerald ring-2 ring-emerald-300/70 border-emerald-300' : 'bg-slate-900/90 hover:bg-slate-800/90 border border-slate-800 hover:border-slate-700 text-slate-300 hover:text-white shadow-sm'}"
        >
          <AdminIcon name="dns" size={16} color={activeSection === 'telemetry' ? '#000' : '#10b981'} />
          <span>🖥️ Tizim Texnik Holati & DevOps</span>
          <span class="px-1.5 py-0.5 rounded text-[10px] font-mono font-bold {activeSection === 'telemetry' ? 'bg-black/20 text-black' : (systemTelemetry?.status === 'healthy' ? 'bg-slate-800 text-emerald-400 border border-emerald-500/30' : 'bg-slate-800 text-amber-400 border border-amber-500/30')}">
            {systemTelemetry ? (systemTelemetry.status === 'healthy' ? 'HEALTHY' : 'DEGRADED') : 'ONLINE'}
          </span>
        </button>
      </div>
    </div>

    <!-- SECTION 0: Cards Odds Rigging & User VIP Manipulation -->
    {#if activeSection === 'cards'}
      <div class="space-y-8">

        <!-- ==================== PANEL 1: FOYDALANUVCHI VIP & KARTALARINI MAJBURIY BOSHQARISH ==================== -->
        <div class="p-6 rounded-2xl bg-cyber-bunker border border-amber-500/40 space-y-6 shadow-2xl relative overflow-hidden">
          <div class="absolute -top-24 -right-24 w-80 h-80 rounded-full bg-amber-500/10 blur-3xl pointer-events-none"></div>

          <!-- Panel 1 Header -->
          <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-800 pb-4">
            <div>
              <h3 class="font-headline font-black text-base text-amber-300 flex items-center gap-2">
                <span>👑</span>
                FOYDALANUVCHI VIP & KARTALARINI MAJBURIY BOSHQARISH (FORCE UNLOCK & VIP)
              </h3>
              <p class="text-xs font-mono text-slate-400 mt-1">
                Foydalanuvchini Telegram ID yoki PUBG ID orqali qidiring yoki Intel ro'yxatidan tanlang. VIP maqomini o'zgartiring, barcha 25 ta kartani oching yoki keyingi safar tushadigan kartani 100% nishon qilib belgilang.
              </p>
            </div>
          </div>

          <!-- User Search Box -->
          <div class="flex flex-wrap items-center gap-2 p-3 bg-cyber-void border border-slate-800 rounded-xl">
            <div class="flex-1 min-w-[240px] relative flex items-center">
              <input
                id="target-search-input"
                type="text"
                placeholder="Telegram ID yoki PUBG ID kiriting (masalan: 123456789 yoki 51234567)..."
                bind:value={targetSearchQuery}
                on:keydown={(e) => { if (e.key === 'Enter') searchUserForCards(); }}
                class="w-full pl-3.5 pr-20 py-2 bg-slate-900/90 border border-slate-700 rounded-lg text-xs font-mono text-slate-100 placeholder-slate-500 focus:border-amber-400 focus:outline-none"
              />
              <button
                type="button"
                on:click={() => pasteIntoField(document.getElementById('target-search-input'))}
                class="absolute right-2 text-[10px] font-mono text-amber-400 hover:text-amber-200 bg-amber-900/40 hover:bg-amber-800/60 px-2 py-0.5 rounded border border-amber-500/40 transition-all flex items-center gap-1 active:scale-95"
                title="Clipboarddan joylash"
              >
                📋 Joylash
              </button>
            </div>
            <button type="button"
              on:click={() => searchUserForCards()}
              disabled={isLoadingUserCards}
              class="px-4 py-2 rounded-lg bg-amber-400 hover:bg-amber-300 text-black text-xs font-headline font-black flex items-center gap-1.5 shadow-neon-amber transition-transform active:scale-95 disabled:opacity-50"
            >
              <AdminIcon name="search" size={16} color="#000" />
              {#if isLoadingUserCards} Qidirilmoqda... {:else} Qidirish & Yuklash {/if}
            </button>
            <span class="text-[11px] font-mono text-slate-500 hidden md:inline">
              yoki quyidagi <button type="button" class="text-amber-400 underline font-bold bg-transparent border-0 p-0 cursor-pointer" on:click={() => activeSection = 'users'}>Intel bazasidan</button> "🎴 Tanlash" tugmasini bosing
            </span>
          </div>

          <!-- Loaded User HUD & Controls -->
          {#if selectedUserCards}
            {@const unlockedSet = new Set(selectedUserCards.unlocked_card_ids || [])}
            {@const unlockedCount = unlockedSet.size}
            {@const progressPct = Math.round((unlockedCount / 25) * 100)}

            <div class="p-5 rounded-xl bg-slate-950/80 border border-slate-800 space-y-5">
              <!-- Player Profile Info Bar -->
              <div class="flex flex-col lg:flex-row lg:items-center justify-between gap-4 p-4 rounded-xl bg-cyber-bunker border border-slate-700/80">
                <!-- Left: Identity -->
                <div class="flex items-center gap-4">
                  <div class="w-14 h-14 rounded-xl bg-gradient-to-br from-amber-400/20 to-slate-900 border-2 {selectedUserCards.is_vip ? 'border-amber-400 shadow-neon-amber' : 'border-slate-700'} flex items-center justify-center text-2xl">
                    {selectedUserCards.is_vip ? '👑' : '🎮'}
                  </div>
                  <div class="space-y-1">
                    <div class="flex items-center gap-2">
                      <span class="font-headline font-black text-base text-slate-100 tracking-wider">
                        {selectedUserCards.in_game_name}
                      </span>
                      {#if selectedUserCards.username}
                        <span class="text-xs font-mono text-cyan-400">@{selectedUserCards.username}</span>
                      {/if}
                    </div>
                    <div class="flex flex-wrap items-center gap-3 text-xs font-mono text-slate-400">
                      <span>TG ID: <b class="text-slate-200">{selectedUserCards.telegram_id}</b></span>
                      <span>PUBG ID: <b class="text-slate-200">{selectedUserCards.pubg_id}</b></span>
                      <span>Tanga: <b class="text-amber-400 font-bold">🪙 {(selectedUserCards.coins ?? selectedUserCards.elo_rating ?? 0).toLocaleString()}</b></span>
                    </div>
                  </div>
                </div>

                <!-- Middle: Collection Progress -->
                <div class="min-w-[200px] space-y-1.5 font-mono">
                  <div class="flex items-center justify-between text-xs">
                    <span class="text-slate-400">Ochilgan Kartalar:</span>
                    <span class="font-bold text-amber-300">{unlockedCount} / 25 ({progressPct}%)</span>
                  </div>
                  <div class="w-full h-2.5 bg-slate-900 rounded-full overflow-hidden border border-slate-800">
                    <div
                      class="h-full bg-gradient-to-r from-emerald-500 via-amber-400 to-yellow-300 rounded-full transition-all duration-500"
                      style="width: {progressPct}%"
                    ></div>
                  </div>
                </div>

                <!-- Right: VIP Status Badge & Actions -->
                <div class="flex flex-wrap items-center gap-2">
                  {#if selectedUserCards.is_vip}
                    <div class="px-3.5 py-1.5 rounded-lg bg-gradient-to-r from-amber-500/20 to-yellow-500/10 border border-amber-400/60 text-amber-300 text-xs font-headline font-black tracking-wider flex items-center gap-1.5 shadow-neon-amber animate-pulse">
                      <span>👑</span> VIP STATUS: FAOL
                    </div>
                  {:else}
                    <div class="px-3 py-1.5 rounded-lg bg-slate-800/80 border border-slate-700 text-slate-400 text-xs font-mono">
                      ODDIY STATUS (VIP EMAS)
                    </div>
                  {/if}

                  <button type="button"
                    on:click={handleToggleUserVip}
                    disabled={isTogglingVip}
                    class="px-3.5 py-1.5 rounded-lg text-xs font-headline font-bold transition-all flex items-center gap-1.5 {selectedUserCards.is_vip ? 'bg-rose-500/20 hover:bg-rose-500/30 text-rose-300 border border-rose-500/40' : 'bg-gradient-to-r from-amber-400 to-yellow-400 hover:brightness-110 text-black shadow-neon-amber font-black'}"
                  >
                    <span>👑</span>
                    {#if isTogglingVip}
                      Kutilmoqda...
                    {:else if selectedUserCards.is_vip}
                      VIP Bekor Qilish
                    {:else}
                      VIP Status Berish
                    {/if}
                  </button>
                </div>
              </div>

              <!-- Quick Force Buttons: Unlock All / Reset All -->
              <div class="flex flex-wrap items-center justify-between gap-3 p-3.5 bg-cyber-void border border-slate-800 rounded-xl">
                <div class="text-xs font-mono text-slate-300">
                  ⚡ Tezkor manipulyatsiya: Bitta bosish orqali butun kolleksiyani to'liq ochish yoki test maqsadida tozalash.
                </div>
                <div class="flex items-center gap-2">
                  <button type="button"
                    on:click={handleForceUnlockAllCards}
                    disabled={isForceUnlocking}
                    class="px-4 py-2 rounded-lg bg-gradient-to-r from-emerald-400 via-teal-300 to-emerald-500 hover:brightness-110 text-black text-xs font-headline font-black tracking-wider shadow-neon-emerald flex items-center gap-1.5 active:scale-95 transition-transform disabled:opacity-50"
                  >
                    <span>🌟</span>
                    {#if isForceUnlocking} Ochilmoqda... {:else} BARCHA 25 TA KARTANI OCHISH (UNLOCK ALL) {/if}
                  </button>
                  <button type="button"
                    on:click={handleResetAllCards}
                    disabled={isForceUnlocking}
                    class="px-3 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-rose-300 text-xs font-mono flex items-center gap-1"
                    title="Barcha kartalarni qulflash"
                  >
                    <span>🔒</span> Qayta Qulflash
                  </button>
                </div>
              </div>

              <!-- Targeted Drop Rigging Block -->
              <div class="p-4 rounded-xl bg-gradient-to-r from-rose-950/20 via-cyber-bunker to-purple-950/20 border border-rose-500/40 space-y-3">
                <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                  <div>
                    <h4 class="font-headline font-black text-xs text-rose-400 flex items-center gap-1.5 tracking-wider">
                      <span>🎯</span> KEYINGI TUSHADIGAN KARTANI BELGILASH (TARGETED RIG)
                    </h4>
                    <p class="text-[11px] font-mono text-slate-400">
                      Ushbu o'yinchi keyingi safar ilovada karta tortganda 100% aynan shu karta tushadi (ruletkani chetlab o'tadi).
                    </p>
                  </div>

                  {#if selectedUserCards.targeted_drop_card_id}
                    {@const targetedCardObj = CARDS_CATALOG.find(c => c.id === selectedUserCards.targeted_drop_card_id)}
                    <div class="px-3 py-1 rounded bg-rose-500/20 border border-rose-500/60 text-rose-300 text-[11px] font-mono font-bold flex items-center gap-1 animate-pulse">
                      <span>🎯</span> NISHON FAOL: #{selectedUserCards.targeted_drop_card_id} - {targetedCardObj?.name?.uz || 'Karta'} (100% DROP)
                    </div>
                  {/if}
                </div>

                <div class="flex flex-wrap items-center gap-2">
                  <select
                    bind:value={selectedTargetedCard}
                    class="flex-1 min-w-[250px] px-3 py-2 bg-slate-900 border border-rose-500/40 rounded-lg text-xs font-mono text-slate-100 focus:border-rose-400 focus:outline-none"
                  >
                    <option value="">🎲 Tasodifiy Ruletka Bo'yicha (Nishon yo'q)</option>
                    {#each CARDS_CATALOG as card}
                      {@const rKey = card.rarity}
                      {@const rLabel = RARITY_CONFIG[rKey]?.label?.uz || rKey}
                      {@const isGold = card.rarity === 'gold' || card.id === 20}
                      <option value={String(card.id)}>
                        #{String(card.id).padStart(2, '0')} - {isGold ? '👑 ' : ''}{card.name.uz} ({isGold ? 'GOLD JACKPOT - 50K + VIP' : rLabel})
                      </option>
                    {/each}
                  </select>

                  <button type="button"
                    on:click={handleSaveTargetedDrop}
                    disabled={isSavingTargeted}
                    class="px-4 py-2 rounded-lg bg-rose-500 hover:bg-rose-400 text-white text-xs font-headline font-black tracking-wider shadow-neon-red flex items-center gap-1.5 disabled:opacity-50"
                  >
                    <span>🎯</span>
                    {#if isSavingTargeted} Saqlanmoqda... {:else} Nishonni Tasdiqlash {/if}
                  </button>
                </div>
              </div>

              <!-- 25 Cards Interactive Grid for User -->
              <div class="space-y-2">
                <div class="flex items-center justify-between text-xs font-mono text-slate-400">
                  <span>25 Ta Kartaning Majburiy Holati (Har birini alohida ochish/qulflash):</span>
                  <span>Ochilgan: <b class="text-emerald-400">{unlockedCount}</b> / Qulflangan: <b class="text-rose-400">{25 - unlockedCount}</b></span>
                </div>

                <div class="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 gap-2.5">
                  {#each CARDS_CATALOG as card}
                    {@const isUnlocked = unlockedSet.has(card.id)}
                    {@const rKey = card.rarity}
                    {@const rConf = RARITY_CONFIG[rKey] || RARITY_CONFIG.standard}
                    {@const rLabel = rConf.label?.uz || rKey}

                    <div
                      class="p-2.5 rounded-xl border flex flex-col justify-between transition-all duration-300 relative overflow-hidden group {isUnlocked ? 'bg-slate-900/90 border-emerald-500/50 shadow-md shadow-emerald-500/10' : 'bg-slate-950/90 border-slate-800 opacity-75 hover:opacity-100'}"
                    >
                      <!-- Top badge -->
                      <div class="flex items-center justify-between mb-1.5">
                        <span class="text-[10px] font-mono font-bold text-slate-400">#{String(card.id).padStart(2, '0')}</span>
                        <span
                          class="px-1.5 py-0.5 rounded text-[9px] font-mono font-bold flex items-center gap-1"
                          style="color: {rConf.accentHex}; background: rgba(0,0,0,0.4); border: 1px solid {rConf.accentHex}40;"
                        >
                          {#if card.rarity === 'gold' || card.id === 20}
                            <span>👑</span>
                          {/if}
                          {rLabel}
                        </span>
                      </div>

                      <!-- Thumbnail / Icon -->
                      <div class="w-full h-24 rounded-lg bg-cyber-void border border-slate-800 flex items-center justify-center overflow-hidden my-1 relative">
                        {#if card.image}
                          <img
                            src={card.image}
                            alt={card.name.uz}
                            class="w-full h-full object-cover transition-transform duration-300 group-hover:scale-105 {isUnlocked ? '' : 'grayscale contrast-125 brightness-75'}"
                            loading="lazy"
                            on:error={(e) => { e.target.style.display = 'none'; }}
                          />
                        {/if}
                        <div class="absolute inset-0 flex items-center justify-center pointer-events-none" style="display: {card.image ? 'none' : 'flex'}">
                          <AdminIcon name="style" size={28} color={isUnlocked ? rConf.accentHex : '#64748b'} />
                        </div>

                        {#if isUnlocked}
                          <div class="absolute top-1 right-1 px-1.5 py-0.5 rounded bg-emerald-500/80 text-black text-[9px] font-mono font-black">
                            OCHIQ
                          </div>
                        {:else}
                          <div class="absolute inset-0 bg-black/60 flex items-center justify-center">
                            <span class="text-xs">🔒</span>
                          </div>
                        {/if}
                      </div>

                      <!-- Card Name -->
                      <div class="my-1">
                        <div class="font-headline font-bold text-xs text-slate-100 truncate" title={card.name.uz}>
                          {card.name.uz}
                        </div>
                        <div class="text-[10px] font-mono text-slate-500 truncate">{card.weaponTag || card.subtitle?.uz || ''}</div>
                      </div>

                      <!-- Toggle Button -->
                      <button type="button"
                        on:click={() => handleToggleCardLock(card.id)}
                        class="w-full mt-1 py-1 rounded text-[10px] font-headline font-black tracking-wider transition-all {isUnlocked ? 'bg-rose-500/20 hover:bg-rose-500/30 text-rose-300 border border-rose-500/30' : 'bg-emerald-500/20 hover:bg-emerald-500/30 text-emerald-300 border border-emerald-500/40'}"
                      >
                        {isUnlocked ? '🔒 Qulflash' : '🔓 Ochish'}
                      </button>
                    </div>
                  {/each}
                </div>
              </div>
            </div>
          {:else}
            <!-- Empty state when no user is loaded -->
            <div class="p-8 text-center rounded-xl bg-slate-950/60 border border-dashed border-slate-800 space-y-2">
              <div class="text-3xl">👤</div>
              <div class="font-headline font-bold text-sm text-slate-300">Foydalanuvchi tanlanmagan</div>
              <div class="text-xs font-mono text-slate-500 max-w-md mx-auto">
                Yuqoridagi qidiruv maydoniga Telegram ID yoki PUBG ID kiriting, yoki quyidagi Intel bazasidan biror o'yinchining "🎴 Tanlash" tugmasini bosing.
              </div>
            </div>
          {/if}
        </div>


        <!-- ==================== PANEL 2: 4-DARAJALI KARTA RULETKASI VA TUSHISH EHTIMOLLIGI MATRITSASI ==================== -->
        <div class="p-6 rounded-2xl bg-cyber-bunker border border-cyan-500/40 space-y-6 shadow-2xl relative overflow-hidden">
          <div class="absolute -bottom-24 -left-24 w-80 h-80 rounded-full bg-cyan-500/10 blur-3xl pointer-events-none"></div>

          <!-- Header & Save Button -->
          <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-800 pb-4">
            <div>
              <h3 class="font-headline font-black text-base text-cyan-300 flex items-center gap-2">
                <span>🎰</span>
                4-DARAJALI KARTA RULETKASI VA TUSHISH EHTIMOLLIGI MATRITSASI (ODDS RIGGING)
              </h3>
              <p class="text-xs font-mono text-slate-400 mt-1">
                Foydalanuvchilar o'yinda karta chiylaganda/tortganda har bir kartaning tushish ehtimolini boshqaruvchi maxfiy matritsa. 0% Nol qilingan kartalar UMUMAN tushmaydi!
              </p>
            </div>

            <div class="flex items-center gap-2">
              <button type="button"
                on:click={saveRiggedOdds}
                disabled={isSavingOdds}
                class="px-5 py-2.5 rounded-lg bg-gradient-to-r from-cyan-400 via-amber-400 to-yellow-400 hover:brightness-110 text-black font-headline font-black text-xs shadow-neon-amber flex items-center gap-2 active:scale-95 transition-transform disabled:opacity-50"
              >
                <span>💾</span>
                {#if isSavingOdds} Saqlanmoqda... {:else} HAQIQIY RULETKA MATRITSASINI SAQLASH {/if}
              </button>
            </div>
          </div>

          <!-- Success Notification Banner if saved -->
          {#if oddsSuccessMsg}
            <div class="p-3 rounded-lg bg-emerald-500/20 border border-emerald-500/50 text-emerald-300 text-xs font-mono font-bold flex items-center gap-2 animate-fade-in">
              <span>✅</span> {oddsSuccessMsg}
            </div>
          {/if}

          <!-- Telemetry HUD & Tier Explanations -->
          <div class="grid grid-cols-2 sm:grid-cols-4 gap-2.5 font-mono text-xs">
            <div class="p-3 rounded-xl bg-slate-900/90 border border-emerald-500/30 space-y-1">
              <div class="flex items-center gap-1.5 font-bold text-emerald-400">
                <span class="w-2.5 h-2.5 rounded-full bg-emerald-400"></span>
                🟢 Yuqori (High)
              </div>
              <div class="text-[11px] text-slate-400">Katta ehtimol (Vazn: <b class="text-slate-200">100</b>)</div>
            </div>

            <div class="p-3 rounded-xl bg-slate-900/90 border border-amber-500/30 space-y-1">
              <div class="flex items-center gap-1.5 font-bold text-amber-300">
                <span class="w-2.5 h-2.5 rounded-full bg-amber-400"></span>
                🟡 O'rta (Medium)
              </div>
              <div class="text-[11px] text-slate-400">O'rtacha me'yor (Vazn: <b class="text-slate-200">20</b>)</div>
            </div>

            <div class="p-3 rounded-xl bg-slate-900/90 border border-orange-500/30 space-y-1">
              <div class="flex items-center gap-1.5 font-bold text-orange-400">
                <span class="w-2.5 h-2.5 rounded-full bg-orange-400"></span>
                🟠 Past (Low)
              </div>
              <div class="text-[11px] text-slate-400">Kamdan-kam (Vazn: <b class="text-slate-200">2</b>)</div>
            </div>

            <div class="p-3 rounded-xl bg-rose-950/30 border border-rose-500/50 space-y-1 shadow-sm shadow-rose-500/20">
              <div class="flex items-center gap-1.5 font-bold text-rose-400">
                <span class="w-2.5 h-2.5 rounded-full bg-rose-500 animate-ping"></span>
                🔴 Nol (Zero / 0%)
              </div>
              <div class="text-[11px] text-rose-300/80">UMUMAN TUSHMAYDI (Vazn: <b class="text-white">0</b>)</div>
            </div>
          </div>

          <!-- Quick Presets -->
          <div class="p-3.5 rounded-xl bg-cyber-void border border-slate-800 flex flex-wrap items-center justify-between gap-3">
            <div class="text-xs font-mono text-slate-400 flex items-center gap-2">
              <span class="font-bold text-amber-300">⚡ TEZKOR SHABLONLAR:</span>
              <span>Bitta tugma bilan 25 ta karta ehtimolligini belgilash</span>
            </div>

            <div class="flex flex-wrap items-center gap-2">
              <button type="button"
                on:click={() => applyPreset('standard_balance')}
                class="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-mono border border-slate-700 hover:border-slate-500"
              >
                ⚖️ Standart Balans (1..16 O'rta, 17..25 Past)
              </button>
              <button type="button"
                on:click={() => applyPreset('block_mythic_epic')}
                class="px-3 py-1.5 rounded-lg bg-rose-950/40 hover:bg-rose-900/60 text-rose-300 text-xs font-mono border border-rose-500/50"
              >
                🚫 Mifik & Epik Bloklash (Nol)
              </button>
              <button type="button"
                on:click={() => applyPreset('jackpot_mode')}
                class="px-3 py-1.5 rounded-lg bg-amber-500/20 hover:bg-amber-500/30 text-amber-300 text-xs font-mono border border-amber-500/40"
              >
                💎 Jackpot Rejimi (Mifik/Epik Yuqori)
              </button>
              <button type="button"
                on:click={() => applyPreset('all_medium')}
                class="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs font-mono"
              >
                🔄 Barchasini O'rta Qilish
              </button>
            </div>
          </div>

          <!-- Summary Stats -->
          <div class="flex items-center justify-between text-xs font-mono px-2 text-slate-400">
            <div>
              Jami Faol Vazn: <b class="text-cyan-400">{totalRiggedWeight}</b>
            </div>
            <div>
              Bloklangan Kartalar (0%):
              {#if zeroBlockedCount > 0}
                <b class="text-rose-400 font-bold">{zeroBlockedCount} ta karta butunlay bloklangan</b>
              {:else}
                <b class="text-slate-400">0 ta</b>
              {/if}
            </div>
          </div>

          <!-- ==================== MULTI-TIER DROP LIMITS & QUOTA MANAGEMENT ==================== -->
          <div class="p-5 rounded-xl bg-slate-900/90 border border-amber-500/40 space-y-4 shadow-xl">
            <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-800 pb-3">
              <div>
                <h4 class="font-headline font-black text-sm text-amber-300 flex items-center gap-2">
                  <span>🎯</span>
                  KUNLIK, HAFTALIK, OYLIK TUSHISH LIMITLARI & KVOTALAR (DROP QUOTAS)
                </h4>
                <p class="text-[11px] font-mono text-slate-400 mt-0.5">
                  Qimmatbaho kartalarning server bo'yicha maksimal tushish soni. Limit to'lganda ehtimollik avtomatik 0% (Nol) bo'ladi. (-1 = cheksiz, 0 = blok).
                </p>
              </div>

              <div class="flex items-center gap-2">
                {#if cardLimitsTelemetry}
                  <div class="px-2.5 py-1 rounded bg-slate-950 border border-slate-800 font-mono text-[10px] text-slate-300">
                    <span>Toshkent: <b class="text-amber-400">{cardLimitsTelemetry.tashkent_time}</b></span>
                    <span class="text-slate-600">|</span>
                    <span>Resetgacha: <b class="text-cyan-400">{cardLimitsTelemetry.time_until_midnight}</b></span>
                  </div>
                {/if}
                <button
                  type="button"
                  on:click={resetCardCounters}
                  class="px-2.5 py-1.5 rounded bg-slate-800 hover:bg-slate-700 text-slate-300 text-[10px] font-mono border border-slate-700 hover:border-slate-500 flex items-center gap-1 cursor-pointer"
                  title="Barcha kunlik/haftalik/oylik sanagichlarni 0 ga tushirish"
                >
                  <span>🔄</span> Nollash
                </button>
                <button
                  type="button"
                  on:click={saveCardLimits}
                  disabled={isSavingLimits}
                  class="px-3.5 py-1.5 rounded bg-gradient-to-r from-amber-500 to-yellow-400 hover:from-amber-400 hover:to-yellow-300 text-slate-950 text-xs font-mono font-bold shadow-md cursor-pointer disabled:opacity-50"
                >
                  {#if isSavingLimits}Saqlanmoqda...{:else}💾 Limitlarni Saqlash{/if}
                </button>
              </div>
            </div>

            {#if limitsSuccessMsg}
              <div class="p-2.5 rounded bg-emerald-500/20 border border-emerald-500/50 text-emerald-300 text-xs font-mono font-bold flex items-center gap-2">
                <span>✅</span> {limitsSuccessMsg}
              </div>
            {/if}
            {#if limitsErrorMsg}
              <div class="p-2.5 rounded bg-rose-500/20 border border-rose-500/50 text-rose-300 text-xs font-mono font-bold flex items-center gap-2">
                <span>⚠️</span> {limitsErrorMsg}
              </div>
            {/if}

            <!-- Single-Period Mode Selector Pill -->
            <div class="flex flex-wrap items-center justify-between gap-3 p-3 rounded-lg bg-slate-950 border border-slate-800">
              <div class="flex items-center gap-2.5">
                <span class="text-[11px] font-mono text-slate-400 font-bold uppercase tracking-wider">Tanlangan Davr Rejimi:</span>
                <div class="inline-flex rounded-lg p-0.5 bg-slate-900 border border-slate-700">
                  <button
                    type="button"
                    on:click={() => activePeriodMode = 'daily'}
                    class="px-3 py-1 rounded text-xs font-mono font-bold transition-all {activePeriodMode === 'daily' ? 'bg-amber-400 text-slate-950 shadow-md font-black' : 'text-slate-400 hover:text-white'}"
                  >
                    ☀️ KUNLIK
                  </button>
                  <button
                    type="button"
                    on:click={() => activePeriodMode = 'weekly'}
                    class="px-3 py-1 rounded text-xs font-mono font-bold transition-all {activePeriodMode === 'weekly' ? 'bg-cyan-400 text-slate-950 shadow-md font-black' : 'text-slate-400 hover:text-white'}"
                  >
                    📅 HAFTALIK
                  </button>
                  <button
                    type="button"
                    on:click={() => activePeriodMode = 'monthly'}
                    class="px-3 py-1 rounded text-xs font-mono font-bold transition-all {activePeriodMode === 'monthly' ? 'bg-purple-400 text-slate-950 shadow-md font-black' : 'text-slate-400 hover:text-white'}"
                  >
                    🌕 OYLIK
                  </button>
                </div>
              </div>

              <div class="text-[11px] font-mono text-slate-400 flex items-center gap-2">
                <span>Hozir boshqarilmoqda:</span>
                <span class="px-2.5 py-1 rounded font-bold text-[10px] {activePeriodMode === 'daily' ? 'bg-amber-500/20 text-amber-300 border border-amber-500/40' : activePeriodMode === 'weekly' ? 'bg-cyan-500/20 text-cyan-300 border border-cyan-500/40' : 'bg-purple-500/20 text-purple-300 border border-purple-500/40'}">
                  {activePeriodMode === 'daily' ? '☀️ KUNLIK REJIM (Har 00:00 da yangilanadi)' : activePeriodMode === 'weekly' ? '📅 HAFTALIK REJIM (Dushanba 00:00 da yangilanadi)' : '🌕 OYLIK REJIM (1-sana 00:00 da yangilanadi)'}
                </span>
              </div>
            </div>

            <!-- 4 Rarity Quota Cards Grid -->
            <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 font-mono text-xs">
              <!-- 1. GOLD (#20 & Gold Rarity) -->
              <div class="p-3 rounded-lg bg-slate-950 border {cardLimitsTelemetry?.summary_badges?.gold?.is_blocked ? 'border-rose-500/80 bg-rose-950/20' : 'border-amber-500/50'} space-y-2.5">
                <div class="flex items-center justify-between">
                  <span class="font-headline font-black text-xs text-amber-300 flex items-center gap-1.5">
                    👑 GOLD (Card #20)
                  </span>
                  <span class="px-1.5 py-0.5 rounded text-[9px] font-bold {cardLimitsTelemetry?.summary_badges?.gold?.is_blocked ? 'bg-rose-500/20 text-rose-300 border border-rose-500/60 animate-pulse' : 'bg-amber-500/20 text-amber-300 border border-amber-500/40'}">
                    {cardLimitsTelemetry?.summary_badges?.gold?.is_blocked ? "TO'LDI (0%)" : "FAOL"}
                  </span>
                </div>

                <!-- Primary Active Period Input -->
                <div class="p-2 rounded bg-slate-900 border border-amber-500/30 space-y-1">
                  <div class="flex items-center justify-between text-[11px]">
                    <span class="text-amber-300 font-bold uppercase">{activePeriodMode === 'daily' ? '☀️ Kunlik Limit' : activePeriodMode === 'weekly' ? '📅 Haftalik Limit' : '🌕 Oylik Limit'}:</span>
                    <span class="text-amber-200 font-bold">
                      {activePeriodMode === 'daily' ? (cardLimitsTelemetry?.summary_badges?.gold?.daily_display || '0/1') : activePeriodMode === 'weekly' ? (cardLimitsTelemetry?.summary_badges?.gold?.weekly_display || '0/4') : (cardLimitsTelemetry?.summary_badges?.gold?.monthly_display || '0/15')}
                    </span>
                  </div>
                  <div class="flex items-center gap-2 mt-1">
                    <input
                      type="number"
                      bind:value={cardRarityLimits.gold[activePeriodMode]}
                      class="flex-1 px-2 py-1 rounded bg-slate-950 border border-amber-400 text-white font-mono text-xs font-bold text-center"
                      title="-1 = cheksiz, 0 = blok"
                    />
                    <span class="text-[10px] text-slate-400 font-normal">ta/odam</span>
                  </div>
                </div>

                <!-- Secondary compact periods -->
                <div class="space-y-1 text-[10px] pt-1 border-t border-slate-800 text-slate-400">
                  {#if activePeriodMode !== 'daily'}
                    <div class="flex items-center justify-between">
                      <span>Kunlik: <b>{cardLimitsTelemetry?.summary_badges?.gold?.daily_display || '0/1'}</b></span>
                      <input type="number" bind:value={cardRarityLimits.gold.daily} class="w-12 px-1 py-0.5 rounded bg-slate-900 border border-slate-700 text-right text-slate-300" />
                    </div>
                  {/if}
                  {#if activePeriodMode !== 'weekly'}
                    <div class="flex items-center justify-between">
                      <span>Haftalik: <b>{cardLimitsTelemetry?.summary_badges?.gold?.weekly_display || '0/4'}</b></span>
                      <input type="number" bind:value={cardRarityLimits.gold.weekly} class="w-12 px-1 py-0.5 rounded bg-slate-900 border border-slate-700 text-right text-slate-300" />
                    </div>
                  {/if}
                  {#if activePeriodMode !== 'monthly'}
                    <div class="flex items-center justify-between">
                      <span>Oylik: <b>{cardLimitsTelemetry?.summary_badges?.gold?.monthly_display || '0/15'}</b></span>
                      <input type="number" bind:value={cardRarityLimits.gold.monthly} class="w-12 px-1 py-0.5 rounded bg-slate-900 border border-slate-700 text-right text-slate-300" />
                    </div>
                  {/if}
                </div>
              </div>

              <!-- 2. MIFIK (17..22) -->
              <div class="p-3 rounded-lg bg-slate-950 border {cardLimitsTelemetry?.summary_badges?.mythic?.is_blocked ? 'border-rose-500/80 bg-rose-950/20' : 'border-purple-500/50'} space-y-2.5">
                <div class="flex items-center justify-between">
                  <span class="font-headline font-black text-xs text-purple-300 flex items-center gap-1.5">
                    🟣 MIFIK (17..22)
                  </span>
                  <span class="px-1.5 py-0.5 rounded text-[9px] font-bold {cardLimitsTelemetry?.summary_badges?.mythic?.is_blocked ? 'bg-rose-500/20 text-rose-300 border border-rose-500/60' : 'bg-purple-500/20 text-purple-300 border border-purple-500/40'}">
                    {cardLimitsTelemetry?.summary_badges?.mythic?.is_blocked ? "TO'LDI (0%)" : "FAOL"}
                  </span>
                </div>

                <!-- Primary Active Period Input -->
                <div class="p-2 rounded bg-slate-900 border border-purple-500/30 space-y-1">
                  <div class="flex items-center justify-between text-[11px]">
                    <span class="text-purple-300 font-bold uppercase">{activePeriodMode === 'daily' ? '☀️ Kunlik Limit' : activePeriodMode === 'weekly' ? '📅 Haftalik Limit' : '🌕 Oylik Limit'}:</span>
                    <span class="text-purple-200 font-bold">
                      {activePeriodMode === 'daily' ? (cardLimitsTelemetry?.summary_badges?.mythic?.daily_display || '0/5') : activePeriodMode === 'weekly' ? (cardLimitsTelemetry?.summary_badges?.mythic?.weekly_display || '0/25') : (cardLimitsTelemetry?.summary_badges?.mythic?.monthly_display || '0/80')}
                    </span>
                  </div>
                  <div class="flex items-center gap-2 mt-1">
                    <input
                      type="number"
                      bind:value={cardRarityLimits.mythic[activePeriodMode]}
                      class="flex-1 px-2 py-1 rounded bg-slate-950 border border-purple-400 text-white font-mono text-xs font-bold text-center"
                      title="-1 = cheksiz, 0 = blok"
                    />
                    <span class="text-[10px] text-slate-400 font-normal">ta/odam</span>
                  </div>
                </div>

                <!-- Secondary compact periods -->
                <div class="space-y-1 text-[10px] pt-1 border-t border-slate-800 text-slate-400">
                  {#if activePeriodMode !== 'daily'}
                    <div class="flex items-center justify-between">
                      <span>Kunlik: <b>{cardLimitsTelemetry?.summary_badges?.mythic?.daily_display || '0/5'}</b></span>
                      <input type="number" bind:value={cardRarityLimits.mythic.daily} class="w-12 px-1 py-0.5 rounded bg-slate-900 border border-slate-700 text-right text-slate-300" />
                    </div>
                  {/if}
                  {#if activePeriodMode !== 'weekly'}
                    <div class="flex items-center justify-between">
                      <span>Haftalik: <b>{cardLimitsTelemetry?.summary_badges?.mythic?.weekly_display || '0/25'}</b></span>
                      <input type="number" bind:value={cardRarityLimits.mythic.weekly} class="w-12 px-1 py-0.5 rounded bg-slate-900 border border-slate-700 text-right text-slate-300" />
                    </div>
                  {/if}
                  {#if activePeriodMode !== 'monthly'}
                    <div class="flex items-center justify-between">
                      <span>Oylik: <b>{cardLimitsTelemetry?.summary_badges?.mythic?.monthly_display || '0/80'}</b></span>
                      <input type="number" bind:value={cardRarityLimits.mythic.monthly} class="w-12 px-1 py-0.5 rounded bg-slate-900 border border-slate-700 text-right text-slate-300" />
                    </div>
                  {/if}
                </div>
              </div>

              <!-- 3. EPIK (23..25) -->
              <div class="p-3 rounded-lg bg-slate-950 border {cardLimitsTelemetry?.summary_badges?.epic?.is_blocked ? 'border-rose-500/80 bg-rose-950/20' : 'border-rose-500/50'} space-y-2.5">
                <div class="flex items-center justify-between">
                  <span class="font-headline font-black text-xs text-rose-300 flex items-center gap-1.5">
                    🔴 EPIK (23..25)
                  </span>
                  <span class="px-1.5 py-0.5 rounded text-[9px] font-bold {cardLimitsTelemetry?.summary_badges?.epic?.is_blocked ? 'bg-rose-500/20 text-rose-300 border border-rose-500/60' : 'bg-rose-500/20 text-rose-300 border border-rose-500/40'}">
                    {cardLimitsTelemetry?.summary_badges?.epic?.is_blocked ? "TO'LDI (0%)" : "FAOL"}
                  </span>
                </div>

                <!-- Primary Active Period Input -->
                <div class="p-2 rounded bg-slate-900 border border-rose-500/30 space-y-1">
                  <div class="flex items-center justify-between text-[11px]">
                    <span class="text-rose-300 font-bold uppercase">{activePeriodMode === 'daily' ? '☀️ Kunlik Limit' : activePeriodMode === 'weekly' ? '📅 Haftalik Limit' : '🌕 Oylik Limit'}:</span>
                    <span class="text-rose-200 font-bold">
                      {activePeriodMode === 'daily' ? (cardLimitsTelemetry?.summary_badges?.epic?.daily_display || '0/15') : activePeriodMode === 'weekly' ? (cardLimitsTelemetry?.summary_badges?.epic?.weekly_display || '0/60') : (cardLimitsTelemetry?.summary_badges?.epic?.monthly_display || '0/200')}
                    </span>
                  </div>
                  <div class="flex items-center gap-2 mt-1">
                    <input
                      type="number"
                      bind:value={cardRarityLimits.epic[activePeriodMode]}
                      class="flex-1 px-2 py-1 rounded bg-slate-950 border border-rose-400 text-white font-mono text-xs font-bold text-center"
                      title="-1 = cheksiz, 0 = blok"
                    />
                    <span class="text-[10px] text-slate-400 font-normal">ta/odam</span>
                  </div>
                </div>

                <!-- Secondary compact periods -->
                <div class="space-y-1 text-[10px] pt-1 border-t border-slate-800 text-slate-400">
                  {#if activePeriodMode !== 'daily'}
                    <div class="flex items-center justify-between">
                      <span>Kunlik: <b>{cardLimitsTelemetry?.summary_badges?.epic?.daily_display || '0/15'}</b></span>
                      <input type="number" bind:value={cardRarityLimits.epic.daily} class="w-12 px-1 py-0.5 rounded bg-slate-900 border border-slate-700 text-right text-slate-300" />
                    </div>
                  {/if}
                  {#if activePeriodMode !== 'weekly'}
                    <div class="flex items-center justify-between">
                      <span>Haftalik: <b>{cardLimitsTelemetry?.summary_badges?.epic?.weekly_display || '0/60'}</b></span>
                      <input type="number" bind:value={cardRarityLimits.epic.weekly} class="w-12 px-1 py-0.5 rounded bg-slate-900 border border-slate-700 text-right text-slate-300" />
                    </div>
                  {/if}
                  {#if activePeriodMode !== 'monthly'}
                    <div class="flex items-center justify-between">
                      <span>Oylik: <b>{cardLimitsTelemetry?.summary_badges?.epic?.monthly_display || '0/200'}</b></span>
                      <input type="number" bind:value={cardRarityLimits.epic.monthly} class="w-12 px-1 py-0.5 rounded bg-slate-900 border border-slate-700 text-right text-slate-300" />
                    </div>
                  {/if}
                </div>
              </div>

              <!-- 4. PITY & DUPLICATE CASHBACK -->
              <div class="p-3 rounded-lg bg-slate-950 border border-cyan-500/40 space-y-2.5">
                <div class="flex items-center justify-between">
                  <span class="font-headline font-black text-xs text-cyan-300 flex items-center gap-1.5">
                    🛡️ SMART PITY & CASHBACK
                  </span>
                  <span class="px-1.5 py-0.5 rounded text-[9px] font-bold bg-cyan-500/20 text-cyan-300 border border-cyan-500/40">
                    HIMOYA
                  </span>
                </div>
                <div class="space-y-1.5 text-[11px]">
                  <div class="flex items-center justify-between">
                    <span class="text-slate-400">Soft Pity (Epik+):</span>
                    <div class="flex items-center gap-1">
                      <input type="number" bind:value={cardPityConfig.soft_pity_threshold} class="w-12 px-1 py-0.5 rounded bg-slate-900 border border-slate-700 text-right text-white font-mono text-[10px]" />
                      <span class="text-[9px] text-slate-500">ochish</span>
                    </div>
                  </div>
                  <div class="flex items-center justify-between">
                    <span class="text-slate-400">Hard Pity (5x Imkon):</span>
                    <div class="flex items-center gap-1">
                      <input type="number" bind:value={cardPityConfig.hard_pity_threshold} class="w-12 px-1 py-0.5 rounded bg-slate-900 border border-slate-700 text-right text-white font-mono text-[10px]" />
                      <span class="text-[9px] text-slate-500">ochish</span>
                    </div>
                  </div>
                  <div class="flex items-center justify-between">
                    <span class="text-slate-400">★5 Dublikat Cashback:</span>
                    <div class="flex items-center gap-1">
                      <input type="number" bind:value={cardCashbackConfig.cashback_coins} class="w-14 px-1 py-0.5 rounded bg-slate-900 border border-slate-700 text-right text-amber-300 font-mono text-[10px]" />
                      <span class="text-[9px] text-amber-400">FXC</span>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>

          <!-- 25 Cards Odds Matrix Table -->
          <div class="rounded-xl bg-slate-950/90 border border-slate-800 overflow-x-auto">
            <table class="w-full text-left text-xs font-mono">
              <thead class="bg-cyber-void border-b border-slate-800 text-slate-400">
                <tr>
                  <th class="p-3 w-14">№</th>
                  <th class="p-3">KARTA NOMI VA EMBLEMASI</th>
                  <th class="p-3">KAMYOBLIK</th>
                  <th class="p-3 text-center">4-DARAJALI TUSHISH EHTIMOLLIGI</th>
                  <th class="p-3 text-center">INDIVIDUAL KVOTA ({activePeriodMode === 'daily' ? 'KUNLIK' : activePeriodMode === 'weekly' ? 'HAFTALIK' : 'OYLIK'})</th>
                  <th class="p-3 text-right">MATEMATIK HAQIQIY IMKON (%)</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-slate-800 text-slate-200">
                {#each CARDS_CATALOG as card}
                  {@const currentTier = riggedCardOdds[card.id] || (card.rarity === 'standard' ? 'medium' : 'low')}
                  {@const cardServerData = riggedCardsData.find(c => c.card_id === card.id)}
                  {@const isServerQuotaBlocked = cardServerData ? cardServerData.is_quota_blocked : false}
                  {@const serverBlockReason = cardServerData ? cardServerData.block_reason : null}
                  {@const serverRealPct = cardServerData ? cardServerData.real_percentage : null}

                  {@const cidStr = String(card.id)}
                  {@const indLim = cardSpecialLimits[cidStr] ? cardSpecialLimits[cidStr][activePeriodMode] : undefined}
                  {@const hasSpecialLimit = indLim !== undefined && indLim !== -1 && indLim !== ''}
                  {@const isIndividualBlocked = indLim === 0 || indLim === '0'}
                  {@const defaultRarityLimit = cardRarityLimits[card.rarity] ? cardRarityLimits[card.rarity][activePeriodMode] : -1}

                  {@const isZero = currentTier === 'zero' || isServerQuotaBlocked || isIndividualBlocked}
                  {@const w = (!isZero) ? (riggedTierWeights[currentTier] !== undefined ? riggedTierWeights[currentTier] : 20) : 0}
                  {@const realPct = serverRealPct !== null ? serverRealPct.toFixed(2) : (totalRiggedWeight > 0 && w > 0 ? ((w / totalRiggedWeight) * 100).toFixed(2) : '0.00')}
                  {@const rConf = RARITY_CONFIG[card.rarity] || RARITY_CONFIG.standard}
                  {@const isGold = card.rarity === 'gold' || card.id === 20}

                  <tr class="hover:bg-slate-800/40 transition-colors {isGold ? 'bg-amber-950/20' : (isZero ? 'bg-rose-950/15' : '')}">
                    <!-- Card Number -->
                    <td class="p-3 font-mono font-bold text-slate-500">
                      #{String(card.id).padStart(2, '0')}
                    </td>

                    <!-- Name & Image -->
                    <td class="p-3">
                      <div class="flex items-center gap-3">
                        <div class="w-9 h-9 rounded-lg bg-cyber-void border border-slate-800 flex items-center justify-center overflow-hidden flex-shrink-0">
                          {#if card.image}
                            <img src={card.image} alt={card.name.uz} class="w-full h-full object-cover {isZero ? 'grayscale' : ''}" loading="lazy" />
                          {:else}
                            <AdminIcon name="style" size={18} color={rConf.accentHex} />
                          {/if}
                        </div>
                        <div>
                          <div class="font-headline font-bold text-slate-100 flex items-center gap-1.5">
                            <span>{card.name.uz}</span>
                            <span class="text-[10px] font-mono text-slate-500 font-normal">({card.code})</span>
                          </div>
                          <div class="text-[10px] text-slate-400">{card.weaponTag || card.subtitle?.uz || ''}</div>
                        </div>
                      </div>
                    </td>

                    <!-- Rarity Badge -->
                    <td class="p-3">
                      <span
                        class="px-2 py-0.5 rounded text-[10px] font-mono font-bold flex items-center gap-1 w-fit"
                        style="color: {rConf.accentHex}; background: {rConf.accentHex}15; border: 1px solid {rConf.accentHex}40;"
                      >
                        {#if isGold}
                          <span>👑</span>
                        {/if}
                        {rConf.label?.uz || card.rarity}
                      </span>
                    </td>

                    <!-- 4-Tier Toggle Button Group -->
                    <td class="p-3">
                      <div class="flex items-center justify-center gap-1 bg-cyber-void p-1 rounded-lg border border-slate-800 max-w-sm mx-auto">
                        <!-- High -->
                        <button
                          type="button"
                          on:click={() => setCardTier(card.id, 'high')}
                          class="flex-1 py-1 px-2 rounded text-[10px] font-mono font-bold transition-all {currentTier === 'high' ? 'bg-emerald-500 text-black shadow-neon-emerald' : 'text-slate-400 hover:text-emerald-300'}"
                          title="Vazn: 100"
                        >
                          🟢 Yuqori
                        </button>

                        <!-- Medium -->
                        <button
                          type="button"
                          on:click={() => setCardTier(card.id, 'medium')}
                          class="flex-1 py-1 px-2 rounded text-[10px] font-mono font-bold transition-all {currentTier === 'medium' ? 'bg-amber-400 text-black shadow-neon-amber' : 'text-slate-400 hover:text-amber-300'}"
                          title="Vazn: 20"
                        >
                          🟡 O'rta
                        </button>

                        <!-- Low -->
                        <button
                          type="button"
                          on:click={() => setCardTier(card.id, 'low')}
                          class="flex-1 py-1 px-2 rounded text-[10px] font-mono font-bold transition-all {currentTier === 'low' ? 'bg-orange-500 text-black font-bold' : 'text-slate-400 hover:text-orange-300'}"
                          title="Vazn: 2"
                        >
                          🟠 Past
                        </button>

                        <!-- Zero (0% Blocked) -->
                        <button
                          type="button"
                          on:click={() => setCardTier(card.id, 'zero')}
                          class="flex-1 py-1 px-2 rounded text-[10px] font-mono font-bold transition-all {currentTier === 'zero' ? 'bg-rose-600 text-white shadow-neon-red animate-pulse' : 'text-slate-500 hover:text-rose-400'}"
                          title="Vazn: 0 (Umuman tushmaydi!)"
                        >
                          🔴 Nol (0%)
                        </button>
                      </div>
                    </td>

                    <!-- Individual Limit Column -->
                    <td class="p-3 text-center">
                      <div class="flex items-center justify-center gap-1.5">
                        <input
                          type="number"
                          placeholder={defaultRarityLimit >= 0 ? defaultRarityLimit : 'Cheksiz'}
                          value={hasSpecialLimit ? indLim : ''}
                          on:input={(e) => setIndividualCardLimit(card.id, activePeriodMode, e.target.value)}
                          class="w-16 px-1.5 py-1 rounded bg-slate-900 border {isIndividualBlocked ? 'border-rose-500 text-rose-300 font-bold' : hasSpecialLimit ? 'border-cyan-500 text-cyan-300 font-bold' : 'border-slate-700 text-slate-300'} text-center font-mono text-[11px]"
                          title="Individual limit (-1 = umumiy kamyoblik limiti, 0 = qat'iy blok, >0 = max soni)"
                        />
                        {#if isIndividualBlocked}
                          <span class="px-1.5 py-0.5 rounded text-[9px] bg-rose-500/20 text-rose-400 font-bold border border-rose-500/40">BLOK</span>
                        {:else if hasSpecialLimit}
                          <span class="px-1.5 py-0.5 rounded text-[9px] bg-cyan-500/20 text-cyan-300 font-bold border border-cyan-500/40">MAXSUS</span>
                        {:else}
                          <span class="text-[9px] text-slate-500">standart</span>
                        {/if}
                      </div>
                    </td>

                    <!-- Calculated Real Percentage -->
                    <td class="p-3 text-right">
                      {#if isZero}
                        <div class="flex flex-col items-end">
                          <span class="px-2.5 py-1 rounded-full text-[10px] font-mono font-black bg-rose-500/20 text-rose-400 border border-rose-500/50 animate-pulse">
                            ⛔ 0.00% BLOKLANGAN
                          </span>
                          {#if serverBlockReason}
                            <span class="text-[9px] text-rose-400/80 mt-0.5 truncate max-w-[150px]" title={serverBlockReason}>
                              {serverBlockReason}
                            </span>
                          {:else if isIndividualBlocked}
                            <span class="text-[9px] text-rose-400/80 mt-0.5">
                              Limit 0 qilingan
                            </span>
                          {/if}
                        </div>
                      {:else}
                        <span class="px-2 py-0.5 rounded text-[11px] font-mono font-bold {parseFloat(realPct) >= 5 ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/30' : 'bg-slate-800 text-slate-300'}">
                          {realPct}% IMKON
                        </span>
                      {/if}
                    </td>
                  </tr>
                {/each}
              </tbody>
            </table>
          </div>
        </div>

      </div>

    <!-- SECTION 1: True RNG Matrix -->
    {:else if activeSection === 'matrix'}
      <div class="space-y-4">
        <!-- Header & Save Bar -->
        <div class="p-4 rounded-xl bg-cyber-bunker border border-slate-800 flex flex-wrap items-center justify-between gap-3">
          <div class="space-y-1">
            <div class="text-xs font-mono text-slate-200 flex items-center gap-2">
              <span class="inline-block w-2.5 h-2.5 rounded-full bg-amber-400 animate-pulse"></span>
              Jami faol vazn (Total Weight): <b class="text-amber-400 font-bold text-sm">{totalWeightSum.toFixed(2)}</b>
            </div>
            <p class="text-[11px] font-mono text-slate-400">
              Har bir sovg'aning haqiqiy tushish ehtimolligi serverda matematik ravishda hisoblanadi. <b>Nol (0)</b> qilib belgilangan sovg'alar tizim tomonidan 100% chiqarib tashlanadi.
            </p>
          </div>
          <button type="button"
            on:click={saveSecretMatrix}
            disabled={isSavingMatrix}
            class="px-5 py-2.5 rounded-lg bg-amber-400 hover:bg-amber-300 text-black font-headline font-black text-xs shadow-neon-amber flex items-center gap-2 disabled:opacity-50 transition-all active:scale-95 cursor-pointer"
          >
            <AdminIcon name="save" size={16} color="#000" />
            {#if isSavingMatrix} Saqlanmoqda... {:else} Haqiqiy Matritsani Saqlash {/if}
          </button>
        </div>

        <!-- 4-Tier Scale Quick Actions Bar -->
        <div class="p-3 rounded-xl bg-slate-950/80 border border-slate-800 space-y-2">
          <div class="text-[11px] font-headline font-bold text-slate-300 flex items-center gap-1.5 uppercase tracking-wider">
            <AdminIcon name="tune" size={14} color="#f59e0b" />
            4 TA EHTIMOLLIK SHKALASI VA TEZKOR BOSHQARUV:
          </div>
          <div class="flex flex-wrap items-center gap-2 pt-1">
            <button
              type="button"
              on:click={zeroOutHighValueRewards}
              class="px-3 py-1.5 rounded-lg bg-rose-500/15 hover:bg-rose-500/25 border border-rose-500/40 text-rose-300 text-xs font-mono font-bold flex items-center gap-1.5 transition-all cursor-pointer"
              title="60 UC, 30 UC, Airdrop va Glacier sovg'alarini darhol 0% ga tushirish"
            >
              🛡️ Qimmatbaho Sovg'alarni NOL qilish
            </button>
            <button
              type="button"
              on:click={resetToDefaultBalance}
              class="px-3 py-1.5 rounded-lg bg-cyan-500/15 hover:bg-cyan-500/25 border border-cyan-500/40 text-cyan-300 text-xs font-mono font-bold flex items-center gap-1.5 transition-all cursor-pointer"
              title="PUBG Mobile rasmiy ehtimollik balansiga qaytarish"
            >
              ⚖️ Standart Balansga Qaytarish
            </button>
            <button
              type="button"
              on:click={() => setAllTiers('high')}
              class="px-2.5 py-1.5 rounded-lg bg-emerald-500/15 hover:bg-emerald-500/25 border border-emerald-500/30 text-emerald-300 text-xs font-mono font-semibold transition-all cursor-pointer"
            >
              🟢 Hammasi Yuqori (15.0)
            </button>
            <button
              type="button"
              on:click={() => setAllTiers('medium')}
              class="px-2.5 py-1.5 rounded-lg bg-amber-500/15 hover:bg-amber-500/25 border border-amber-500/30 text-amber-300 text-xs font-mono font-semibold transition-all cursor-pointer"
            >
              🟡 Hammasi O'rta (7.0)
            </button>
            <button
              type="button"
              on:click={() => setAllTiers('low')}
              class="px-2.5 py-1.5 rounded-lg bg-orange-500/15 hover:bg-orange-500/25 border border-orange-500/30 text-orange-300 text-xs font-mono font-semibold transition-all cursor-pointer"
            >
              🟠 Hammasi Past (1.5)
            </button>
            <button
              type="button"
              on:click={() => setAllTiers('zero')}
              class="px-2.5 py-1.5 rounded-lg bg-rose-500/15 hover:bg-rose-500/25 border border-rose-500/30 text-rose-300 text-xs font-mono font-semibold transition-all cursor-pointer"
            >
              🔴 Hammasi NOL (0.0)
            </button>
          </div>

          <!-- 4-Tier Legend -->
          <div class="grid grid-cols-2 sm:grid-cols-4 gap-2 pt-2 border-t border-slate-800/80 text-[10px] font-mono">
            <div class="flex items-center gap-1.5 text-emerald-400">
              <span class="w-2 h-2 rounded-full bg-emerald-500"></span>
              <b>YUQORI (15.0):</b> ~15-20% tez-tez
            </div>
            <div class="flex items-center gap-1.5 text-amber-300">
              <span class="w-2 h-2 rounded-full bg-amber-400"></span>
              <b>O'RTA (7.0):</b> ~6-10% standart
            </div>
            <div class="flex items-center gap-1.5 text-orange-400">
              <span class="w-2 h-2 rounded-full bg-orange-500"></span>
              <b>PAST (1.5):</b> ~1-3% kamdan-kam
            </div>
            <div class="flex items-center gap-1.5 text-rose-400">
              <span class="w-2 h-2 rounded-full bg-rose-500"></span>
              <b>NOL (0.0):</b> 0.00% MUTLAQO TUSHMAYDI
            </div>
          </div>
        </div>

        <!-- 15 Sector Cards -->
        <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
          {#each secretRewards as r}
            {@const wVal = parseWeight(r.probability_weight)}
            {@const isLimitBlocked = isRewardLimitBlocked(r)}
            {@const tier = getRewardTier(r)}
            {@const realPct = totalWeightSum > 0 && r.is_active && !isLimitBlocked && wVal > 0 ? ((wVal / totalWeightSum) * 100).toFixed(2) : '0.00'}
            <div class="p-3.5 rounded-xl border space-y-3 relative transition-all {
              tier === 'zero' || isLimitBlocked
                ? 'bg-rose-950/20 border-rose-600/60 shadow-[0_0_15px_rgba(225,29,72,0.12)]' 
                : tier === 'high'
                ? 'bg-emerald-950/15 border-emerald-500/40'
                : tier === 'medium'
                ? 'bg-amber-950/15 border-amber-500/40'
                : 'bg-orange-950/15 border-orange-500/40'
            }">
              <!-- Card Header -->
              <div class="flex items-center justify-between">
                <span class="font-mono text-xs font-bold text-amber-300 flex items-center gap-1.5">
                  <span class="px-1.5 py-0.5 rounded bg-slate-900 border border-slate-700 text-[11px]">#{r.slot_index}</span>
                  {#if [3, 6, 9, 12, 15].includes(r.slot_index)}
                    <span class="px-1.5 py-0.5 rounded text-[9px] bg-amber-400/20 text-amber-300 border border-amber-400/40">👑 YUQORI</span>
                  {:else}
                    <span class="px-1.5 py-0.5 rounded text-[9px] bg-slate-800 text-slate-400 border border-slate-700">📦 ODDIY</span>
                  {/if}
                  <span class="text-slate-300 text-[11px] truncate max-w-[120px]">{r.title}</span>
                </span>
                
                <!-- Dynamic Tier Badge -->
                {#if tier === 'zero'}
                  <span class="px-2 py-0.5 rounded text-[10px] font-mono font-bold bg-rose-500/20 text-rose-300 border border-rose-500/50 flex items-center gap-1">
                    <span class="w-1.5 h-1.5 rounded-full bg-rose-500 animate-pulse"></span>
                    0.00% NOL (VAZN 0)
                  </span>
                {:else if isLimitBlocked}
                  <div class="flex items-center gap-1">
                    <span class="px-2 py-0.5 rounded text-[10px] font-mono font-bold bg-rose-500/20 text-rose-300 border border-rose-500/50 flex items-center gap-1" title="Kunlik, haftalik yoki oylik drop limiti 0 bo'lgani sababli ushbu sovg'a tushmaydi">
                      <span class="w-1.5 h-1.5 rounded-full bg-rose-500 animate-pulse"></span>
                      0.00% BLOK (LIMIT 0)
                    </span>
                    <button
                      type="button"
                      on:click={() => unblockRewardLimits(r)}
                      class="px-1.5 py-0.5 rounded text-[9px] font-mono font-bold bg-cyan-500/20 hover:bg-cyan-500/30 text-cyan-300 border border-cyan-500/40 cursor-pointer"
                      title="Limitni ∞ (cheksiz) qilib blokdan chiqarish"
                    >
                      🔓 Ochish
                    </button>
                  </div>
                {:else if tier === 'low'}
                  <span class="px-2 py-0.5 rounded text-[10px] font-mono font-bold bg-orange-500/20 text-orange-300 border border-orange-500/40">
                    {realPct}% PAST
                  </span>
                {:else if tier === 'medium'}
                  <span class="px-2 py-0.5 rounded text-[10px] font-mono font-bold bg-amber-500/20 text-amber-300 border border-amber-500/40">
                    {realPct}% O'RTA
                  </span>
                {:else}
                  <span class="px-2 py-0.5 rounded text-[10px] font-mono font-bold bg-emerald-500/20 text-emerald-300 border border-emerald-500/40">
                    {realPct}% YUQORI
                  </span>
                {/if}
              </div>

              <!-- Sovg'a nomi & Izoh -->
              <div>
                <div class="flex items-center justify-between mb-1">
                  <label for="reward-title-{r.slot_index}" class="text-[10px] font-mono text-slate-400 font-bold">SOVG'A NOMI</label>
                  <span class="text-[8.5px] font-mono text-slate-500" title="Barabanda va g'alaba tabriknomasida ko'rinadigan nom">ℹ️ Barabandagi matn</span>
                </div>
                <input
                  id="reward-title-{r.slot_index}"
                  type="text"
                  bind:value={r.title}
                  class="w-full px-2.5 py-1.5 bg-[#080c14] border border-slate-700 rounded text-xs font-mono text-slate-100 focus:border-amber-400 focus:outline-none"
                />
              </div>

              <!-- Sovg'a turi va Miqdori -->
              <div class="grid grid-cols-2 gap-2">
                <div>
                  <label for="reward-type-{r.slot_index}" class="text-[9.5px] font-mono text-slate-400 font-bold block mb-1">SOVG'A TURI</label>
                  <select
                    id="reward-type-{r.slot_index}"
                    bind:value={r.reward_type}
                    class="w-full px-2 py-1.5 bg-[#080c14] border border-slate-700 rounded text-[11px] font-mono text-cyan-400 focus:border-amber-400 focus:outline-none"
                  >
                    <option value="coin">🪙 FX Tangasi</option>
                    <option value="card_pick">🃏 Karta Ochish</option>
                    <option value="uc">💵 PUBG UC</option>
                    <option value="energy_refill">⚡ To'liq Quvvat</option>
                    <option value="item">📦 Kupon / Sandiq</option>
                    <option value="spin">🎰 Omad Spini</option>
                  </select>
                </div>
                <div>
                  <label for="reward-amount-{r.slot_index}" class="text-[9.5px] font-mono text-slate-400 font-bold block mb-1">MIQDOR (SON)</label>
                  <input
                    id="reward-amount-{r.slot_index}"
                    type="number"
                    step="any"
                    min="0"
                    bind:value={r.amount}
                    class="w-full px-2 py-1.5 bg-[#080c14] border border-slate-700 rounded text-[11px] font-mono text-emerald-400 font-bold focus:border-amber-400 focus:outline-none"
                  />
                </div>
              </div>

              <!-- 4-Tier Interactive Selector Buttons -->
              <div>
                <div class="flex items-center justify-between mb-1">
                  <span class="text-[10px] font-mono text-slate-400 font-bold">EHTIMOLLIK SHKALASI (4 TA DARAJA)</span>
                  <span class="text-[8.5px] font-mono text-amber-400/80" title="Tugmalar orqali standart vaznlarni tezkor biriktirish (🟢15.0, 🟡7.0, 🟠1.5, 🔴0.0)">⚡ Tezkor shablon</span>
                </div>
                <div class="grid grid-cols-4 gap-1 p-1 rounded-lg bg-[#080c14] border border-slate-800">
                  <button
                    type="button"
                    on:click={() => setRewardTier(r, 'high')}
                    class="py-1 px-1 rounded text-[10px] font-mono font-bold transition-all cursor-pointer text-center {
                      tier === 'high'
                        ? 'bg-emerald-500 text-black shadow-[0_0_8px_rgba(16,185,129,0.5)]'
                        : 'text-slate-400 hover:text-emerald-300 hover:bg-emerald-950/40'
                    }"
                    title="Yuqori ehtimollik (Vazn 15.0)"
                  >
                    🟢 YUQORI
                  </button>
                  <button
                    type="button"
                    on:click={() => setRewardTier(r, 'medium')}
                    class="py-1 px-1 rounded text-[10px] font-mono font-bold transition-all cursor-pointer text-center {
                      tier === 'medium'
                        ? 'bg-amber-400 text-black shadow-[0_0_8px_rgba(245,158,11,0.5)]'
                        : 'text-slate-400 hover:text-amber-300 hover:bg-amber-950/40'
                    }"
                    title="O'rtacha ehtimollik (Vazn 7.0)"
                  >
                    🟡 O'RTA
                  </button>
                  <button
                    type="button"
                    on:click={() => setRewardTier(r, 'low')}
                    class="py-1 px-1 rounded text-[10px] font-mono font-bold transition-all cursor-pointer text-center {
                      tier === 'low'
                        ? 'bg-orange-500 text-black shadow-[0_0_8px_rgba(249,115,22,0.5)]'
                        : 'text-slate-400 hover:text-orange-300 hover:bg-orange-950/40'
                    }"
                    title="Kam tushadigan ehtimollik (Vazn 1.5)"
                  >
                    🟠 PAST
                  </button>
                  <button
                    type="button"
                    on:click={() => setRewardTier(r, 'zero')}
                    class="py-1 px-1 rounded text-[10px] font-mono font-bold transition-all cursor-pointer text-center {
                      tier === 'zero'
                        ? 'bg-rose-600 text-white shadow-[0_0_10px_rgba(225,29,72,0.6)] font-black'
                        : 'text-slate-400 hover:text-rose-300 hover:bg-rose-950/40'
                    }"
                    title="Mutlaqo tushmaydigan qilish (Vazn 0.0)"
                  >
                    🔴 NOL
                  </button>
                </div>
              </div>

              <!-- Aniq Vazn (Izohli nozik sozlash) -->
              <div>
                <div class="flex items-center justify-between mb-1">
                  <label for="reward-weight-{r.slot_index}" class="text-[10px] font-mono text-slate-400 font-bold">
                    ANIQ VAZN ({r.probability_weight ?? 0})
                  </label>
                  <span class="text-[8.5px] font-mono text-amber-300" title="Server RNG koeffitsiyenti. 0 = mutlaqo tushmaydi. Masalan: 12.5, 0.5 yoki 20">
                    ⚙️ Nozik sozlash
                  </span>
                </div>
                <input
                  id="reward-weight-{r.slot_index}"
                  type="number"
                  step="0.01"
                  min="0"
                  bind:value={r.probability_weight}
                  class="w-full px-2.5 py-1.5 bg-[#080c14] border border-amber-500/40 rounded text-xs font-mono text-amber-300 font-bold focus:border-amber-300 focus:outline-none"
                  placeholder="0.0"
                />
                <p class="text-[8.5px] font-mono text-slate-500 mt-1">
                  Izoh: Matematik vazn. Yuqoridagi 4 shablondan tashqari istalgan o'nli yoki butun son kiritishingiz mumkin.
                </p>
              </div>

              <!-- Multi-Period Rate Limits (Kunlik, Haftalik, Oylik - Anti-Bankrot) -->
              <div class="p-2.5 rounded-lg bg-[#060a12] border border-slate-800 space-y-2">
                <div class="flex items-center justify-between pb-1 border-b border-slate-800/80">
                  <span class="text-[10px] font-mono text-amber-300 font-bold flex items-center gap-1">
                    <span class="material-symbols-outlined text-[13px] text-amber-400">shield</span>
                    DROP LIMITLARI (KUN / HAFTA / OY)
                  </span>
                  <span class="text-[8.5px] font-mono text-slate-400" title="0 = Mutlaqo tushmaydi, ∞ (-1) = Cheksiz, Son = Belgilangan maksimal chegara">
                    0 = 🚫 Blok | ∞ = Cheksiz
                  </span>
                </div>

                <div class="grid grid-cols-3 gap-1.5">
                  <!-- 1. KUNLIK LIMIT -->
                  <div class="flex flex-col gap-1 p-1.5 rounded bg-[#090e18] border {r.daily_max_drop === 0 ? 'border-rose-500/60' : 'border-slate-800'}">
                    <div class="flex items-center justify-between">
                      <span class="text-[8.5px] font-mono text-slate-300 font-bold uppercase">Kunlik</span>
                      <button 
                        type="button" 
                        on:click={() => { r.daily_max_drop = (r.daily_max_drop === -1 ? 0 : -1); secretRewards = [...secretRewards]; }}
                        class="px-1 py-0.2 rounded text-[7.5px] font-mono font-bold transition-all cursor-pointer {r.daily_max_drop === -1 ? 'bg-cyan-500/25 text-cyan-300 border border-cyan-500/40' : 'bg-slate-800 text-slate-400 hover:text-white'}"
                        title="Cheksiz rejimga o'tkazish"
                      >
                        {r.daily_max_drop === -1 ? '∞' : '∞ Qilish'}
                      </button>
                    </div>
                    <input
                      type="number"
                      min="-1"
                      bind:value={r.daily_max_drop}
                      on:input={() => secretRewards = [...secretRewards]}
                      class="w-full px-1 py-1 bg-[#05080f] border {r.daily_max_drop === 0 ? 'border-rose-500 text-rose-300 font-black' : r.daily_max_drop === -1 ? 'border-cyan-500/40 text-cyan-300 font-bold' : 'border-slate-700 text-slate-100'} rounded text-[11px] font-mono text-center focus:outline-none"
                    />
                    <div class="text-[8px] font-mono text-center truncate {r.daily_max_drop === 0 ? 'text-rose-400 font-bold' : r.daily_max_drop === -1 ? 'text-cyan-400' : 'text-slate-400'}">
                      {#if r.daily_max_drop === 0}
                        🚫 0 (Blok)
                      {:else if r.daily_max_drop === -1}
                        ∞ Cheksiz
                      {:else}
                        {r.current_day_drops || 0}/{r.daily_max_drop} ta
                      {/if}
                    </div>
                  </div>

                  <!-- 2. HAFTALIK LIMIT -->
                  <div class="flex flex-col gap-1 p-1.5 rounded bg-[#090e18] border {r.weekly_max_drop === 0 ? 'border-rose-500/60' : 'border-slate-800'}">
                    <div class="flex items-center justify-between">
                      <span class="text-[8.5px] font-mono text-slate-300 font-bold uppercase">Haftalik</span>
                      <button 
                        type="button" 
                        on:click={() => { r.weekly_max_drop = (r.weekly_max_drop === -1 ? 0 : -1); secretRewards = [...secretRewards]; }}
                        class="px-1 py-0.2 rounded text-[7.5px] font-mono font-bold transition-all cursor-pointer {r.weekly_max_drop === -1 ? 'bg-cyan-500/25 text-cyan-300 border border-cyan-500/40' : 'bg-slate-800 text-slate-400 hover:text-white'}"
                        title="Cheksiz rejimga o'tkazish"
                      >
                        {r.weekly_max_drop === -1 ? '∞' : '∞ Qilish'}
                      </button>
                    </div>
                    <input
                      type="number"
                      min="-1"
                      bind:value={r.weekly_max_drop}
                      on:input={() => secretRewards = [...secretRewards]}
                      class="w-full px-1 py-1 bg-[#05080f] border {r.weekly_max_drop === 0 ? 'border-rose-500 text-rose-300 font-black' : r.weekly_max_drop === -1 ? 'border-cyan-500/40 text-cyan-300 font-bold' : 'border-slate-700 text-slate-100'} rounded text-[11px] font-mono text-center focus:outline-none"
                    />
                    <div class="text-[8px] font-mono text-center truncate {r.weekly_max_drop === 0 ? 'text-rose-400 font-bold' : r.weekly_max_drop === -1 ? 'text-cyan-400' : 'text-slate-400'}">
                      {#if r.weekly_max_drop === 0}
                        🚫 0 (Blok)
                      {:else if r.weekly_max_drop === -1}
                        ∞ Cheksiz
                      {:else}
                        {r.current_week_drops || 0}/{r.weekly_max_drop} ta
                      {/if}
                    </div>
                  </div>

                  <!-- 3. OYLIK LIMIT -->
                  <div class="flex flex-col gap-1 p-1.5 rounded bg-[#090e18] border {r.monthly_max_drop === 0 ? 'border-rose-500/60' : 'border-slate-800'}">
                    <div class="flex items-center justify-between">
                      <span class="text-[8.5px] font-mono text-slate-300 font-bold uppercase">Oylik</span>
                      <button 
                        type="button" 
                        on:click={() => { r.monthly_max_drop = (r.monthly_max_drop === -1 ? 0 : -1); secretRewards = [...secretRewards]; }}
                        class="px-1 py-0.2 rounded text-[7.5px] font-mono font-bold transition-all cursor-pointer {r.monthly_max_drop === -1 ? 'bg-cyan-500/25 text-cyan-300 border border-cyan-500/40' : 'bg-slate-800 text-slate-400 hover:text-white'}"
                        title="Cheksiz rejimga o'tkazish"
                      >
                        {r.monthly_max_drop === -1 ? '∞' : '∞ Qilish'}
                      </button>
                    </div>
                    <input
                      type="number"
                      min="-1"
                      bind:value={r.monthly_max_drop}
                      on:input={() => secretRewards = [...secretRewards]}
                      class="w-full px-1 py-1 bg-[#05080f] border {r.monthly_max_drop === 0 ? 'border-rose-500 text-rose-300 font-black' : r.monthly_max_drop === -1 ? 'border-cyan-500/40 text-cyan-300 font-bold' : 'border-slate-700 text-slate-100'} rounded text-[11px] font-mono text-center focus:outline-none"
                    />
                    <div class="text-[8px] font-mono text-center truncate {r.monthly_max_drop === 0 ? 'text-rose-400 font-bold' : r.monthly_max_drop === -1 ? 'text-cyan-400' : 'text-slate-400'}">
                      {#if r.monthly_max_drop === 0}
                        🚫 0 (Blok)
                      {:else if r.monthly_max_drop === -1}
                        ∞ Cheksiz
                      {:else}
                        {r.current_month_drops || 0}/{r.monthly_max_drop} ta
                      {/if}
                    </div>
                  </div>
                </div>

                <p class="text-[8px] font-mono text-slate-500">
                  Izoh: Kunlik (00:00 da), Haftalik (Dushanba), Oylik (1-sanada) yangilanadi. Qaysidir biri 0 bo'lsa yoki tugasa, sovg'a tushishi to'xtaydi.
                </p>
              </div>

              <!-- Zero-Probability or Zero-Limit Alert Banner -->
              {#if tier === 'zero' || r.daily_max_drop === 0 || r.weekly_max_drop === 0 || r.monthly_max_drop === 0}
                <div class="p-2 rounded bg-rose-950/40 border border-rose-600/50 text-[10px] font-mono text-rose-300 flex items-center gap-1.5">
                  <span class="material-symbols-outlined text-rose-400 text-sm">block</span>
                  <span><b>MUTLAQO TUSHMAYDI:</b> {r.daily_max_drop === 0 || r.weekly_max_drop === 0 || r.monthly_max_drop === 0 ? 'Limitlardan biri 0 (Bloklangan).' : 'Ehtimollik 0.'} Server ushbu sovg'ani tanlov ro'yxatidan butunlay chetlatadi.</span>
                </div>
              {/if}

              <!-- Card Footer with Multi-Period Telemetry -->
              <div class="flex items-center justify-between pt-2 border-t border-slate-800 text-[10px] font-mono text-slate-400">
                <div class="flex items-center gap-1.5 text-[9px]">
                  <span>Kun: <b class="text-slate-200">{r.current_day_drops || 0}</b></span>
                  <span>| Hafta: <b class="text-slate-200">{r.current_week_drops || 0}</b></span>
                  <span>| Oy: <b class="text-slate-200">{r.current_month_drops || 0}</b></span>
                </div>
                <label class="flex items-center gap-1.5 cursor-pointer">
                  <input type="checkbox" bind:checked={r.is_active} class="accent-amber-400 cursor-pointer" />
                  <span class={r.is_active ? 'text-amber-300 font-semibold' : 'text-slate-500'}>Faol</span>
                </label>
              </div>
            </div>
          {/each}
        </div>
      </div>

    <!-- SECTION 1B: Spin Deliveries & Reward Fulfillment (Midasbuy UC & Physical Items) -->
    {:else if activeSection === 'deliveries'}
      <div class="space-y-4">
        <!-- Top Stats Banner -->
        <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
          <!-- Stat 1: Pending UC -->
          <div class="p-4 rounded-xl bg-amber-500/10 border border-amber-500/30 flex items-center justify-between">
            <div>
              <span class="text-[11px] font-mono text-amber-300 block uppercase tracking-wider">Kutilayotgan UC Arizalari</span>
              <strong class="text-2xl font-black font-headline text-amber-400 mt-1 block">
                {spinDeliveryStats.pending_count} ta
              </strong>
              <span class="text-[10px] font-mono text-amber-200/80 mt-0.5 block">
                Jami: <b>{spinDeliveryStats.pending_uc_sum} UC</b>
              </span>
            </div>
            <div class="w-12 h-12 rounded-xl bg-amber-500/20 flex items-center justify-center text-amber-400">
              <AdminIcon name="hourglass_top" size={24} />
            </div>
          </div>

          <!-- Stat 2: Delivered UC -->
          <div class="p-4 rounded-xl bg-emerald-500/10 border border-emerald-500/30 flex items-center justify-between">
            <div>
              <span class="text-[11px] font-mono text-emerald-300 block uppercase tracking-wider">Yetkazilgan UC Sovrinlari</span>
              <strong class="text-2xl font-black font-headline text-emerald-400 mt-1 block">
                {spinDeliveryStats.delivered_count} ta
              </strong>
              <span class="text-[10px] font-mono text-emerald-200/80 mt-0.5 block">
                Jami: <b>{spinDeliveryStats.delivered_uc_sum} UC</b>
              </span>
            </div>
            <div class="w-12 h-12 rounded-xl bg-emerald-500/20 flex items-center justify-center text-emerald-400">
              <AdminIcon name="task_alt" size={24} />
            </div>
          </div>

          <!-- Stat 3: Total Deliveries -->
          <div class="p-4 rounded-xl bg-cyan-500/10 border border-cyan-500/30 flex items-center justify-between">
            <div>
              <span class="text-[11px] font-mono text-cyan-300 block uppercase tracking-wider">Jami Sovrinlar</span>
              <strong class="text-2xl font-black font-headline text-cyan-400 mt-1 block">
                {spinDeliveryStats.total_count} ta
              </strong>
              <span class="text-[10px] font-mono text-cyan-200/80 mt-0.5 block">
                Barcha turlar bo'yicha
              </span>
            </div>
            <div class="w-12 h-12 rounded-xl bg-cyan-500/20 flex items-center justify-center text-cyan-400">
              <AdminIcon name="redeem" size={24} />
            </div>
          </div>

          <!-- Stat 4: Midasbuy Direct Portal Link -->
          <div class="p-4 rounded-xl bg-slate-900 border border-slate-800 flex flex-col justify-between">
            <span class="text-[11px] font-mono text-slate-400 block uppercase">Midasbuy To'lov Xizmati</span>
            <p class="text-[10px] font-mono text-slate-500 mt-1">O'yinchining PUBG ID siga UC yuborish uchun rasmiy portal</p>
            <a
              href="https://www.midasbuy.com"
              target="_blank"
              rel="noreferrer"
              class="mt-2 inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-yellow-500/20 hover:bg-yellow-500/30 border border-yellow-500/40 text-yellow-300 font-headline font-bold text-xs transition-colors"
            >
              <span>Midasbuy portalini ochish</span>
              <AdminIcon name="open_in_new" size={12} />
            </a>
          </div>
        </div>

        <!-- Filter bar -->
        <div class="flex flex-wrap items-center justify-between gap-3 p-4 rounded-xl bg-cyber-bunker border border-slate-800">
          <div class="flex flex-wrap items-center gap-2 flex-1 min-w-[280px]">
            <!-- Search -->
            <div class="relative flex-1 min-w-[200px]">
              <input
                type="text"
                bind:value={deliverySearch}
                on:keydown={(e) => e.key === 'Enter' && loadSpinDeliveries()}
                placeholder="PUBG ID, Telegram ID, Vaucher kodi yoki IGN qidiring..."
                class="w-full bg-slate-950 border border-slate-800 rounded-lg pl-9 pr-3 py-2 text-xs font-mono text-white placeholder-slate-500 focus:border-amber-400 focus:outline-none"
              />
              <span class="absolute left-3 top-2.5 text-slate-500">
                <AdminIcon name="search" size={14} />
              </span>
            </div>

            <!-- Status Filter -->
            <select
              bind:value={deliveryStatusFilter}
              on:change={() => { deliveryPage = 1; loadSpinDeliveries(); }}
              class="bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-xs font-mono text-slate-300 focus:border-amber-400 focus:outline-none"
            >
              <option value="all">Holat: Barchasi</option>
              <option value="pending">⏳ Kutilmoqda (Pending UC)</option>
              <option value="delivered">✅ Yetkazilgan (Delivered)</option>
              <option value="available">🎟️ Zahirada / Faol</option>
              <option value="rejected">❌ Rad etilgan</option>
            </select>

            <!-- Type Filter -->
            <select
              bind:value={deliveryTypeFilter}
              on:change={() => { deliveryPage = 1; loadSpinDeliveries(); }}
              class="bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-xs font-mono text-slate-300 focus:border-amber-400 focus:outline-none"
            >
              <option value="all">Tur: Barchasi</option>
              <option value="uc">💎 UC Vauchyer</option>
              <option value="ticket">🎟️ Chiptalar</option>
              <option value="booster">⚡ Bukerlar</option>
              <option value="item">📦 Kassa / Airdrop</option>
            </select>

            <button type="button"
              on:click={() => { deliveryPage = 1; loadSpinDeliveries(); }}
              class="px-3 py-2 rounded-lg bg-amber-400 hover:bg-amber-300 text-black text-xs font-headline font-bold flex items-center gap-1 cursor-pointer"
            >
              <AdminIcon name="search" size={14} color="#000" />
              <span>Qidirish</span>
            </button>
          </div>

          <button type="button"
            on:click={loadSpinDeliveries}
            class="p-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 transition-colors"
            title="Yangilash"
          >
            <AdminIcon name="refresh" size={16} className={isLoadingDeliveries ? 'animate-spin' : ''} />
          </button>
        </div>

        <!-- Deliveries Table / List -->
        {#if isLoadingDeliveries && spinDeliveries.length === 0}
          <div class="py-12 text-center text-slate-500 font-mono text-xs flex flex-col items-center gap-2">
            <AdminIcon name="refresh" size={24} className="animate-spin text-amber-400" />
            <span>Sovrin arizalari yuklanmoqda...</span>
          </div>
        {:else if spinDeliveries.length === 0}
          <div class="py-12 text-center text-slate-500 font-mono text-xs flex flex-col items-center gap-2 rounded-xl bg-cyber-bunker border border-slate-800">
            <AdminIcon name="inbox" size={32} color="#64748b" />
            <span class="text-slate-300 font-bold">Hech qanday sovrin arizalari topilmadi</span>
            <span class="text-slate-500 text-[11px]">Filtrni o'zgartirib ko'ring yoki yangi arizalarni kuting.</span>
          </div>
        {:else}
          <div class="rounded-xl bg-slate-950/90 border border-slate-800 overflow-x-auto">
            <table class="w-full text-left font-mono text-xs">
              <thead class="bg-slate-900/90 text-[11px] font-headline uppercase text-slate-400 border-b border-slate-800">
                <tr>
                  <th class="p-3">O'yinchi & PUBG ID</th>
                  <th class="p-3">Sovrin</th>
                  <th class="p-3">Vaucher Kodi</th>
                  <th class="p-3">Holati</th>
                  <th class="p-3">Yutgan Vaqti</th>
                  <th class="p-3">Midasbuy Cheki / Izoh</th>
                  <th class="p-3 text-right">Amallar</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-slate-800/80">
                {#each spinDeliveries as item (item.id)}
                  <tr class="hover:bg-slate-900/40 transition-colors">
                    <!-- Player & PUBG ID -->
                    <td class="p-3">
                      <div class="flex items-center gap-2">
                        {#if item.user?.avatar_url}
                          <img src={item.user.avatar_url} alt="" class="w-8 h-8 rounded-full border border-slate-700" />
                        {:else}
                          <div class="w-8 h-8 rounded-full bg-slate-800 flex items-center justify-center text-slate-400 font-bold">
                            {(item.user?.username || 'U')[0].toUpperCase()}
                          </div>
                        {/if}
                        <div>
                          <div class="font-bold text-slate-100 flex items-center gap-1.5">
                            <span>{item.user?.in_game_name || item.user?.username || 'Nomalum'}</span>
                            <span class="text-[10px] text-slate-500">TG: {item.telegram_id}</span>
                          </div>
                          <!-- Highlighted PUBG ID with one-click copy -->
                          {#if item.user?.pubg_id}
                            <div class="mt-1 flex items-center gap-1.5">
                              <span class="px-1.5 py-0.5 rounded bg-amber-500/15 border border-amber-500/40 text-amber-300 font-black text-[11px]">
                                PUBG ID: {item.user.pubg_id}
                              </span>
                              <button
                                type="button"
                                on:click={() => copyPubgId(item.user.pubg_id, item.id)}
                                class="p-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-300 hover:text-white transition-colors cursor-pointer text-[10px]"
                                title="PUBG ID dan nusxa olish (Midasbuy ga qo'yish uchun)"
                              >
                                {#if copiedDeliveryPubgId === item.id}
                                  <span class="text-emerald-400 font-bold text-[10px]">Nusxalandi!</span>
                                {:else}
                                  <AdminIcon name="content_copy" size={12} />
                                {/if}
                              </button>
                            </div>
                          {:else}
                            <span class="text-rose-400 text-[10px] block mt-0.5 font-bold">
                              ⚠️ PUBG ID kiritilmagan
                            </span>
                          {/if}
                        </div>
                      </div>
                    </td>

                    <!-- Prize -->
                    <td class="p-3">
                      <div class="flex items-center gap-1.5">
                        <span class="font-bold text-white">{item.title}</span>
                        {#if item.reward_type === 'uc'}
                          <span class="px-1.5 py-0.2 bg-amber-500/20 text-amber-300 border border-amber-500/40 rounded text-[9px] font-black">
                            {item.amount} UC
                          </span>
                        {/if}
                      </div>
                    </td>

                    <!-- Voucher code -->
                    <td class="p-3 font-mono text-[11px] text-slate-300">
                      {#if item.voucher_code}
                        <span class="px-2 py-0.5 rounded bg-slate-900 border border-slate-700 font-bold tracking-wider text-amber-300">
                          {item.voucher_code}
                        </span>
                      {:else}
                        <span class="text-slate-600">—</span>
                      {/if}
                    </td>

                    <!-- Status -->
                    <td class="p-3">
                      {#if item.status === 'delivered'}
                        <span class="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-emerald-500/10 text-emerald-400 border border-emerald-500/30 text-[10px] font-bold">
                          <AdminIcon name="check_circle" size={12} />
                          Yetkazildi
                        </span>
                      {:else if item.status === 'pending'}
                        <span class="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-amber-500/10 text-amber-400 border border-amber-500/30 text-[10px] font-bold animate-pulse">
                          <AdminIcon name="hourglass_top" size={12} />
                          Kutilmoqda
                        </span>
                      {:else if item.status === 'rejected'}
                        <span class="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-rose-500/10 text-rose-400 border border-rose-500/30 text-[10px] font-bold">
                          <AdminIcon name="cancel" size={12} />
                          Rad etildi
                        </span>
                      {:else}
                        <span class="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-cyan-500/10 text-cyan-400 border border-cyan-500/30 text-[10px] font-bold">
                          <AdminIcon name="verified" size={12} />
                          Zahirada / Faol
                        </span>
                      {/if}
                    </td>

                    <!-- Created at -->
                    <td class="p-3 text-[10px] text-slate-400">
                      {item.created_at ? new Date(item.created_at).toLocaleString('uz-UZ') : '—'}
                    </td>

                    <!-- Admin notes / Midasbuy receipt -->
                    <td class="p-3 text-[11px] text-slate-300 max-w-xs truncate">
                      {#if item.admin_notes}
                        <span class="text-emerald-300 bg-emerald-950/40 px-2 py-0.5 rounded border border-emerald-800/60 block truncate">
                          {item.admin_notes}
                        </span>
                      {:else}
                        <span class="text-slate-600">—</span>
                      {/if}
                    </td>

                    <!-- Actions -->
                    <td class="p-3 text-right">
                      <div class="flex items-center justify-end gap-1.5">
                        {#if item.status === 'pending'}
                          <button
                            type="button"
                            on:click={() => handleMarkDelivered(item)}
                            class="px-2.5 py-1 rounded bg-emerald-500 hover:bg-emerald-400 text-slate-950 text-[11px] font-headline font-bold flex items-center gap-1 shadow-[0_0_8px_rgba(16,185,129,0.3)] cursor-pointer"
                            title="Midasbuy orqali yetkazilgan deb belgilash"
                          >
                            <AdminIcon name="check" size={14} color="#000" />
                            <span>Yetkazildi</span>
                          </button>
                          <button
                            type="button"
                            on:click={() => handleRejectDelivery(item)}
                            class="px-2 py-1 rounded bg-rose-500/20 hover:bg-rose-500/30 text-rose-300 border border-rose-500/40 text-[11px] font-headline font-bold cursor-pointer"
                            title="Arizani rad etish"
                          >
                            <span>Rad etish</span>
                          </button>
                        {:else}
                          <button
                            type="button"
                            on:click={() => handleResetPending(item)}
                            class="px-2 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-400 hover:text-white border border-slate-700 text-[10px] font-mono cursor-pointer"
                            title="Qayta kutilmoqdaga o'tkazish"
                          >
                            Qayta tiklash
                          </button>
                        {/if}
                      </div>
                    </td>
                  </tr>
                {/each}
              </tbody>
            </table>
          </div>
        {/if}
      </div>

    <!-- SECTION 2: User Intel Database -->
    {:else if activeSection === 'users'}
      <div class="space-y-4">
        <!-- Filter bar -->
        <div class="flex flex-wrap items-center justify-between gap-3 p-4 rounded-xl bg-cyber-bunker border border-slate-800">
          <div class="flex flex-wrap items-center gap-2">
            <div class="relative flex items-center">
              <input
                id="intel-user-search-input"
                type="text"
                placeholder="PUBG ID, Nik, Telegram ID..."
                bind:value={userSearch}
                on:keydown={(e) => { if (e.key === 'Enter') loadUsers(); }}
                class="pl-3 pr-20 py-1.5 bg-cyber-void border border-slate-700 rounded-lg text-xs font-mono text-slate-200 focus:border-amber-400 focus:outline-none"
              />
              <button
                type="button"
                on:click={() => pasteIntoField(document.getElementById('intel-user-search-input'))}
                class="absolute right-2 text-[10px] font-mono text-amber-400 hover:text-amber-200 bg-amber-900/40 hover:bg-amber-800/60 px-2 py-0.5 rounded border border-amber-500/40 transition-all flex items-center gap-1 active:scale-95"
                title="Clipboarddan joylash"
              >
                📋 Joylash
              </button>
            </div>
            <select bind:value={serverFilter} on:change={loadUsers} class="px-2.5 py-1.5 bg-cyber-void border border-slate-700 rounded-lg text-xs font-mono text-slate-200">
              <option value="">Barcha Serverlar</option>
              <option value="Yevropa">Yevropa</option>
              <option value="Yaqin Sharq">Yaqin Sharq</option>
              <option value="Osiyo">Osiyo</option>
            </select>
            <select bind:value={isBannedFilter} on:change={loadUsers} class="px-2.5 py-1.5 bg-cyber-void border border-slate-700 rounded-lg text-xs font-mono text-slate-200">
              <option value="">Barcha Holatlar</option>
              <option value="false">Faol O'yinchilar</option>
              <option value="true">Bloklanganlar (Ban)</option>
            </select>
            <button type="button" on:click={loadUsers} class="p-1.5 rounded-lg bg-amber-400 text-black">
              <AdminIcon name="search" size={16} color="#000" />
            </button>
          </div>

          <div class="text-xs font-mono text-slate-400">
            Topildi: <b class="text-slate-100">{totalUsers} ta</b>
          </div>
        </div>

        <!-- Intel Table -->
        <div class="rounded-xl bg-cyber-bunker border border-slate-800 overflow-x-auto">
          <table class="w-full text-left text-xs font-mono">
            <thead class="bg-cyber-void border-b border-slate-800 text-slate-400">
              <tr>
                <th class="p-3">№</th>
                <th class="p-3">TELEGRAM ID & NIK</th>
                <th class="p-3">PUBG ID & IGN</th>
                <th class="p-3">SERVER / QURILMA</th>
                <th class="p-3">FX TANGA</th>
                <th class="p-3">BONUS SPIN</th>
                <th class="p-3">HOLATI</th>
                <th class="p-3 text-right">AMALLAR</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-800 text-slate-200">
              {#each users as u, idx}
                <tr class="hover:bg-slate-800/40">
                  <td class="p-3 text-slate-500">{(page - 1) * limit + idx + 1}</td>
                  <td class="p-3">
                    <div class="flex items-center gap-1.5">
                      <span class="font-bold text-cyber-cyan">{u.telegram_id}</span>
                      {#if u.is_bot}
                        <span class="px-1.5 py-0.2 rounded text-[9px] font-bold bg-purple-500/30 text-purple-300 border border-purple-500/40">🤖 BOT</span>
                      {/if}
                    </div>
                    <div class="text-[10px] text-slate-400">{u.username ? `@${u.username}` : (u.first_name || '-')}</div>
                  </td>
                  <td class="p-3">
                    <div class="font-bold text-slate-100">{u.in_game_name || '-'}</div>
                    <div class="text-[10px] text-slate-500">ID: {u.pubg_id || '-'}</div>
                  </td>
                  <td class="p-3">
                    <div>{u.server}</div>
                    <div class="text-[10px] text-slate-500">{u.device}</div>
                  </td>
                  <td class="p-3 font-bold text-amber-400">🪙 {(u.coins ?? u.elo_rating ?? 0).toLocaleString()}</td>
                  <td class="p-3 text-purple-300 font-bold">
                    🎰 {u.bonus_spins || 0} ta
                  </td>
                  <td class="p-3">
                    {#if u.is_banned}
                      <span class="px-2 py-0.5 rounded text-[10px] font-bold bg-rose-500/20 text-rose-400">BANNED</span>
                    {:else}
                      <span class="px-2 py-0.5 rounded text-[10px] font-bold bg-emerald-500/20 text-emerald-400">FAOL</span>
                    {/if}
                  </td>
                  <td class="p-3 text-right space-x-1.5">
                    <button type="button"
                      on:click={() => selectUserForCards(u)}
                      class="px-2 py-1 rounded bg-amber-400/20 hover:bg-amber-400/30 text-amber-300 text-[10px] font-bold border border-amber-500/40"
                      title="Kartalar Kolleksiyasi & VIP Boshqarish"
                    >
                      🎴 Tanlash
                    </button>
                    <button type="button"
                      on:click={() => openCoinModal(u, 'boost')}
                      class="px-2 py-1 rounded bg-amber-500/20 hover:bg-amber-500/30 text-amber-400 text-[10px] font-bold"
                      title="Tanga balansini va reytingini boshqarish"
                    >
                      🪙 Tanga / Boost
                    </button>
                    <button type="button"
                      on:click={() => toggleBan(u)}
                      class="px-2 py-1 rounded {u.is_banned ? 'bg-emerald-500/20 text-emerald-400' : 'bg-rose-500/20 text-rose-400'} text-[10px]"
                    >
                      {u.is_banned ? 'Unban' : 'Ban'}
                    </button>
                  </td>
                </tr>
              {/each}
            </tbody>
          </table>
        </div>
      </div>

    <!-- SECTION 2.5: Leaderboard & Ghost Bots Engine -->
    {:else if activeSection === 'leaderboard'}
      <div class="space-y-6">
        <!-- 4 KPI Telemetry Cards -->
        <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <!-- Total Coins -->
          <div class="p-4 rounded-xl bg-cyber-bunker border border-amber-500/30 relative overflow-hidden group">
            <div class="absolute -right-4 -bottom-4 w-20 h-20 bg-amber-500/5 rounded-full blur-xl group-hover:bg-amber-500/10 transition-all"></div>
            <div class="text-[11px] font-mono font-bold uppercase tracking-wider text-slate-400 mb-1 flex items-center justify-between">
              <span>Jami Aylanmadagi Tanga</span>
              <span class="text-amber-400">🪙 FXC</span>
            </div>
            <div class="text-xl font-headline font-black text-amber-400 tracking-wide">
              🪙 {(leaderboardOverview?.total_circulating_coins || 0).toLocaleString()}
            </div>
            <div class="text-[10px] font-mono text-slate-500 mt-1">Hamma o'yinchilar hisobidagi jamg'arma</div>
          </div>

          <!-- Real Users -->
          <div class="p-4 rounded-xl bg-cyber-bunker border border-emerald-500/30 relative overflow-hidden group">
            <div class="absolute -right-4 -bottom-4 w-20 h-20 bg-emerald-500/5 rounded-full blur-xl group-hover:bg-emerald-500/10 transition-all"></div>
            <div class="text-[11px] font-mono font-bold uppercase tracking-wider text-slate-400 mb-1 flex items-center justify-between">
              <span>Haqiqiy O'yinchilar</span>
              <span class="text-emerald-400">👤 Real</span>
            </div>
            <div class="text-xl font-headline font-black text-emerald-400 tracking-wide">
              {(leaderboardOverview?.total_real_users || 0).toLocaleString()} ta
            </div>
            <div class="text-[10px] font-mono text-slate-500 mt-1">Telegram orqali kirgan haqiqiy hisoblar</div>
          </div>

          <!-- Ghost Bots -->
          <div class="p-4 rounded-xl bg-cyber-bunker border border-purple-500/30 relative overflow-hidden group">
            <div class="absolute -right-4 -bottom-4 w-20 h-20 bg-purple-500/5 rounded-full blur-xl group-hover:bg-purple-500/10 transition-all"></div>
            <div class="text-[11px] font-mono font-bold uppercase tracking-wider text-slate-400 mb-1 flex items-center justify-between">
              <span>Sun'iy (Ghost) Botlar</span>
              <span class="text-purple-400">🤖 NPC</span>
            </div>
            <div class="text-xl font-headline font-black text-purple-300 tracking-wide">
              {(leaderboardOverview?.total_bot_users || 0).toLocaleString()} ta
            </div>
            <div class="text-[10px] font-mono text-slate-500 mt-1">Reytingni qizdiruvchi realistik botlar</div>
          </div>

          <!-- Visibility Control -->
          <div class="p-4 rounded-xl bg-cyber-bunker border {leaderboardOverview?.show_ghost_players ? 'border-cyan-500/40' : 'border-slate-800'} relative overflow-hidden">
            <div class="text-[11px] font-mono font-bold uppercase tracking-wider text-slate-400 mb-1 flex items-center justify-between">
              <span>Botlar Reytingda</span>
              <span class="px-1.5 py-0.5 rounded text-[9px] font-bold {leaderboardOverview?.show_ghost_players ? 'bg-cyan-500/20 text-cyan-300' : 'bg-slate-800 text-slate-400'}">
                {leaderboardOverview?.show_ghost_players ? 'OCHIQ' : 'YASHIRIN'}
              </span>
            </div>
            <button
              type="button"
              on:click={handleToggleGhostVisibility}
              disabled={isTogglingGhostVisibility}
              class="w-full mt-1 px-3 py-1.5 rounded-lg text-xs font-headline font-bold flex items-center justify-center gap-1.5 transition-all cursor-pointer {leaderboardOverview?.show_ghost_players ? 'bg-cyan-500/20 hover:bg-cyan-500/30 text-cyan-300 border border-cyan-500/50' : 'bg-slate-800 hover:bg-slate-700 text-slate-300 border border-slate-700'}"
            >
              <AdminIcon name={leaderboardOverview?.show_ghost_players ? 'eye' : 'eye_off'} size={14} />
              <span>{isTogglingGhostVisibility ? 'Yangilanmoqda...' : (leaderboardOverview?.show_ghost_players ? "Ommaga Ko'rinmoqda" : "Faqat Maxfiy Xonada")}</span>
            </button>
            <div class="text-[10px] font-mono text-slate-500 mt-1">
              {leaderboardOverview?.show_ghost_players ? "O'yinchilar botlarni liderlar jadvalida ko'rishadi" : "O'yinchilar botlarni ko'rmaydi (faqat real)"}
            </div>
          </div>
        </div>

        <!-- Action Control Bar -->
        <div class="flex flex-wrap items-center justify-between gap-3 p-4 rounded-xl bg-cyber-bunker border border-slate-800">
          <div class="flex flex-wrap items-center gap-2">
            <button
              type="button"
              on:click={() => showGenerateBotsModal = true}
              class="px-3.5 py-2 rounded-xl bg-gradient-to-r from-purple-600 to-indigo-600 hover:from-purple-500 hover:to-indigo-500 text-white font-headline font-bold text-xs flex items-center gap-1.5 shadow-[0_0_15px_rgba(147,51,234,0.3)] cursor-pointer transition-all active:scale-95"
            >
              <AdminIcon name="bot" size={15} color="#fff" />
              <span>+ Ghost Botlar Yaratish</span>
            </button>

            <button
              type="button"
              on:click={() => showAirdropModal = true}
              class="px-3.5 py-2 rounded-xl bg-gradient-to-r from-amber-500 to-yellow-500 hover:from-amber-400 hover:to-yellow-400 text-black font-headline font-black text-xs flex items-center gap-1.5 shadow-neon-amber cursor-pointer transition-all active:scale-95"
            >
              <span>🎁</span>
              <span>Ommaviy Tanga Airdropi</span>
            </button>

            {#if (leaderboardOverview?.total_bot_users || 0) > 0}
              <button
                type="button"
                on:click={handleDeleteAllBots}
                class="px-3.5 py-2 rounded-xl bg-rose-500/20 hover:bg-rose-500/30 text-rose-300 border border-rose-500/40 font-headline font-bold text-xs flex items-center gap-1.5 cursor-pointer transition-all active:scale-95"
              >
                <AdminIcon name="delete" size={15} color="#f43f5e" />
                <span>Barcha Botlarni Tozalash</span>
              </button>
            {/if}
          </div>

          <div class="flex items-center gap-2">
            <button
              type="button"
              on:click={loadLeaderboardOverview}
              disabled={isLoadingLeaderboard}
              class="px-3.5 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 font-mono text-xs flex items-center gap-1.5 border border-slate-700 cursor-pointer disabled:opacity-50 transition-all active:scale-95"
            >
              <AdminIcon name="refresh" size={15} color="#cbd5e1" />
              <span>{isLoadingLeaderboard ? 'Yuklanmoqda...' : 'Yangilash'}</span>
            </button>
          </div>
        </div>

        <!-- Telemetry Table: Top 30 Leaderboard -->
        <div class="rounded-xl bg-cyber-bunker border border-slate-800 overflow-hidden">
          <div class="p-3.5 bg-cyber-void/80 border-b border-slate-800 flex items-center justify-between">
            <h3 class="font-headline font-bold text-xs text-slate-200 flex items-center gap-2">
              <span class="text-amber-400">🏆</span>
              <span>PESHQADAMLAR JADVALI TELEMETRIYASI (TOP 30)</span>
            </h3>
            <span class="text-[11px] font-mono text-slate-400">
              Jami ko'rsatilmoqda: <b>{leaderboardOverview?.top_players?.length || 0} ta</b>
            </span>
          </div>

          {#if isLoadingLeaderboard}
            <div class="p-8 text-center text-xs font-mono text-slate-400">
              <div class="inline-block animate-spin mb-2 text-amber-400">⏳</div>
              <div>Reyting telemetriyasi yuklanmoqda...</div>
            </div>
          {:else if !leaderboardOverview?.top_players || leaderboardOverview.top_players.length === 0}
            <div class="p-8 text-center text-xs font-mono text-slate-500">
              Hozircha reytingda hech qanday o'yinchi mavjud emas. Yuqoridagi "+ Ghost Botlar Yaratish" orqali o'yinchilar qo'shishingiz mumkin.
            </div>
          {:else}
            <div class="overflow-x-auto">
              <table class="w-full text-left text-xs font-mono">
                <thead class="bg-cyber-void border-b border-slate-800 text-slate-400">
                  <tr>
                    <th class="p-3 text-center w-14">O'RIN</th>
                    <th class="p-3">O'YINCHI (IGN & PUBG ID)</th>
                    <th class="p-3">TELEGRAM HISOB</th>
                    <th class="p-3">SERVER / QURILMA</th>
                    <th class="p-3">FX TANGA (BALANS)</th>
                    <th class="p-3 text-center">TURI</th>
                    <th class="p-3 text-right">AMALLAR</th>
                  </tr>
                </thead>
                <tbody class="divide-y divide-slate-800 text-slate-200">
                  {#each leaderboardOverview.top_players as p}
                    <tr class="hover:bg-slate-800/40 transition-colors {p.rank <= 3 ? 'bg-amber-500/[0.03]' : ''}">
                      <!-- Rank -->
                      <td class="p-3 text-center font-headline font-black">
                        {#if p.rank === 1}
                          <span class="inline-flex items-center justify-center w-7 h-7 rounded-full bg-amber-400 text-black font-black text-sm shadow-[0_0_10px_rgba(251,191,36,0.6)]">🥇</span>
                        {:else if p.rank === 2}
                          <span class="inline-flex items-center justify-center w-7 h-7 rounded-full bg-slate-300 text-black font-black text-sm shadow-[0_0_10px_rgba(203,213,225,0.4)]">🥈</span>
                        {:else if p.rank === 3}
                          <span class="inline-flex items-center justify-center w-7 h-7 rounded-full bg-amber-700 text-white font-black text-sm shadow-[0_0_10px_rgba(180,83,9,0.4)]">🥉</span>
                        {:else}
                          <span class="text-slate-400 font-bold">#{p.rank}</span>
                        {/if}
                      </td>

                      <!-- Player Name & PUBG ID -->
                      <td class="p-3">
                        <div class="font-bold text-slate-100 flex items-center gap-1.5">
                          <span>{p.in_game_name || 'Noma\'lum'}</span>
                          {#if p.rank <= 3}
                            <span class="text-[9px] px-1 py-0.2 rounded bg-amber-400/20 text-amber-300 font-bold">TOP</span>
                          {/if}
                        </div>
                        <div class="text-[10px] text-slate-500 font-mono">
                          PUBG ID: <span class="text-slate-400">{p.pubg_id || '—'}</span>
                        </div>
                      </td>

                      <!-- Telegram ID -->
                      <td class="p-3">
                        <div class="font-mono text-cyan-400 font-semibold">{p.telegram_id}</div>
                      </td>

                      <!-- Server / Device -->
                      <td class="p-3 text-[11px] text-slate-400">
                        <div>{p.server || 'Yevropa'}</div>
                        <div class="text-[10px] text-slate-500">{p.device || 'Mobile'}</div>
                      </td>

                      <!-- Coins -->
                      <td class="p-3 font-headline font-black text-amber-400 text-sm">
                        🪙 {p.coins.toLocaleString()}
                      </td>

                      <!-- Type: Real vs Bot -->
                      <td class="p-3 text-center">
                        {#if p.is_bot}
                          <span class="px-2 py-0.5 rounded text-[10px] font-bold bg-purple-500/20 text-purple-300 border border-purple-500/40">
                            🤖 GHOST BOT
                          </span>
                        {:else}
                          <span class="px-2 py-0.5 rounded text-[10px] font-bold bg-emerald-500/20 text-emerald-400 border border-emerald-500/40">
                            👤 REAL
                          </span>
                        {/if}
                      </td>

                      <!-- Actions -->
                      <td class="p-3 text-right space-x-1.5">
                        <button
                          type="button"
                          on:click={() => openCoinModal(p, 'boost')}
                          class="px-2.5 py-1 rounded bg-amber-400/20 hover:bg-amber-400/30 text-amber-300 text-[10px] font-bold border border-amber-500/40 cursor-pointer shadow-sm transition-all active:scale-95"
                          title="Tanga balansini va reytingini boshqarish"
                        >
                          ⚡ Boost / Tanga
                        </button>
                        {#if p.is_bot}
                          <button
                            type="button"
                            on:click={() => handleDeleteSingleBot(p.id, p.in_game_name)}
                            class="px-2 py-1 rounded bg-rose-500/20 hover:bg-rose-500/30 text-rose-400 text-[10px] font-bold border border-rose-500/30 cursor-pointer transition-all active:scale-95"
                            title="Ushbu botni o'chirish"
                          >
                            🗑️
                          </button>
                        {/if}
                      </td>
                    </tr>
                  {/each}
                </tbody>
              </table>
            </div>
          {/if}
        </div>
      </div>

    <!-- SECTION 3: Emergency Kill-Switch -->
    {:else if activeSection === 'emergency'}
      <div class="p-6 rounded-xl bg-cyber-bunker border border-rose-500/40 space-y-6">
        <div class="flex items-center justify-between">
          <div>
            <h3 class="font-headline font-black text-base text-rose-400 flex items-center gap-2">
              <AdminIcon name="power_settings_new" size={20} color="#f43f5e" />
              FAVQULODDA TIZIM TO'XTATISH (KILL-SWITCH)
            </h3>
            <p class="text-xs font-mono text-slate-400 mt-1">
              Favqulodda hujum, kutilmagan bug yoki nosozlik holatida butun o'yin matchmaking tizimini bir zumda texnik to'xtatishga tushirish.
            </p>
          </div>
          <button type="button"
            on:click={toggleEmergency}
            disabled={isTogglingEmergency}
            class="px-6 py-2.5 rounded-lg text-xs font-headline font-black tracking-wider transition-all {emergencyStatus.is_enabled ? 'bg-emerald-500 hover:bg-emerald-400 text-black shadow-neon-emerald' : 'bg-rose-600 hover:bg-rose-500 text-white shadow-neon-red'}"
          >
            {#if isTogglingEmergency}
              Amal bajarilmoqda...
            {:else if emergencyStatus.is_enabled}
              QAYTA ISHGA TUSHIRISH (RESUME)
            {:else}
              PLATFORMANI TO'XTATISH (KILL SWITCH)
            {/if}
          </button>
        </div>

        <div>
          <label for="kill-switch-msg" class="block text-xs font-mono text-slate-300 mb-1">FOYDALANUVCHILARGA KO'RINUVCHI TEXNIK XABAR</label>
          <input
            id="kill-switch-msg"
            type="text"
            bind:value={emergencyStatus.message}
            placeholder="Texnik profilaktika ishlari olib borilmoqda. Tez orada qaytamiz!"
            class="w-full px-3 py-2 bg-cyber-void border border-slate-700 rounded-lg text-xs font-mono text-slate-200"
          />
        </div>
      </div>
    {:else if activeSection === 'tasks'}
      <div class="space-y-6">
        <!-- Hero Telemetry Banner -->
        <div class="p-5 rounded-xl bg-gradient-to-r from-emerald-950/40 via-cyber-bunker to-cyan-950/30 border border-emerald-500/30 shadow-neon-emerald flex flex-col md:flex-row items-start md:items-center justify-between gap-4">
          <div>
            <div class="flex items-center gap-2">
              <span class="px-2 py-0.5 rounded text-[10px] font-mono font-bold bg-emerald-500/20 text-emerald-300 border border-emerald-500/40">
                B2B SPONSOR PROTOCOL
              </span>
              <span class="text-xs font-mono text-slate-400">
                Render 512MB RAM Optimallashtirilgan
              </span>
            </div>
            <h3 class="font-headline font-black text-base text-slate-100 mt-1 flex items-center gap-2">
              🎯 B2B HOMIYLIK VA TAKTIK VAZIFALAR MARKAZI
            </h3>
            <p class="text-xs font-mono text-slate-400 mt-1 max-w-2xl">
              Homiylar va hamkorlar uchun kanallar, profillar yoki postlarni rivojlantirish. Qat'iy buyurtma limiti (masalan 1,000 obuna/like), avto-almashish navbati, AI tekshiruvi va mijoz uchun yaxlit Excel jadval hamda skrinshotlar ZIP arxivi.
            </p>
          </div>

          <div class="flex items-center gap-2 self-stretch md:self-auto">
            <button type="button"
              on:click={openCreateTaskModal}
              class="flex-1 md:flex-none px-4 py-2.5 rounded-lg bg-gradient-to-r from-emerald-400 via-teal-400 to-cyan-500 hover:from-emerald-300 hover:to-cyan-400 text-black text-xs font-headline font-black tracking-wider flex items-center justify-center gap-2 shadow-neon-emerald transition-all active:scale-95"
            >
              <AdminIcon name="plus" size={16} color="#000" />
              YANGI HOMIYLIK VAZIFASI
            </button>
            <button type="button"
              on:click={loadSecretTasks}
              disabled={isLoadingSecretTasks}
              class="px-3.5 py-2.5 rounded-lg bg-cyber-void hover:bg-slate-800 text-slate-300 text-xs font-mono border border-slate-700 flex items-center justify-center gap-1.5 transition-all"
              title="Yangilash"
            >
              <AdminIcon name="refresh" size={16} className={isLoadingSecretTasks ? 'animate-spin' : ''} />
            </button>
          </div>
        </div>

        <!-- 4 Telemetry Metrics Cards -->
        <div class="grid grid-cols-2 lg:grid-cols-4 gap-3">
          <div class="p-3.5 rounded-xl bg-cyber-bunker border border-slate-800 flex items-center gap-3">
            <div class="w-10 h-10 rounded-lg bg-cyan-500/10 border border-cyan-500/30 flex items-center justify-center text-cyan-400">
              <AdminIcon name="target" size={20} />
            </div>
            <div>
              <div class="text-[11px] font-mono text-slate-400 uppercase">JAMI VAZIFALAR</div>
              <div class="text-lg font-headline font-black text-slate-100">{tasksStats.total} <span class="text-xs font-mono text-slate-500 font-normal">ta</span></div>
            </div>
          </div>

          <div class="p-3.5 rounded-xl bg-cyber-bunker border border-slate-800 flex items-center gap-3">
            <div class="w-10 h-10 rounded-lg bg-emerald-500/10 border border-emerald-500/30 flex items-center justify-center text-emerald-400">
              <AdminIcon name="play" size={20} />
            </div>
            <div>
              <div class="text-[11px] font-mono text-slate-400 uppercase">FAOL JARAYONDA</div>
              <div class="text-lg font-headline font-black text-emerald-400">{tasksStats.active} <span class="text-xs font-mono text-slate-500 font-normal">ta</span></div>
            </div>
          </div>

          <div class="p-3.5 rounded-xl bg-cyber-bunker border border-slate-800 flex items-center gap-3">
            <div class="w-10 h-10 rounded-lg bg-amber-500/10 border border-amber-500/30 flex items-center justify-center text-amber-400">
              <AdminIcon name="tune" size={20} />
            </div>
            <div>
              <div class="text-[11px] font-mono text-slate-400 uppercase">NAVBATDA (QUEUE)</div>
              <div class="text-lg font-headline font-black text-amber-400">{tasksStats.queued} <span class="text-xs font-mono text-slate-500 font-normal">ta</span></div>
            </div>
          </div>

          <div class="p-3.5 rounded-xl bg-cyber-bunker border border-slate-800 flex items-center gap-3">
            <div class="w-10 h-10 rounded-lg bg-purple-500/10 border border-purple-500/30 flex items-center justify-center text-purple-400">
              <AdminIcon name="archive" size={20} />
            </div>
            <div>
              <div class="text-[11px] font-mono text-slate-400 uppercase">ISBOT SKRINSHOTLAR</div>
              <div class="text-lg font-headline font-black text-purple-300">{tasksStats.totalProofs} <span class="text-xs font-mono text-slate-500 font-normal">fayl</span></div>
            </div>
          </div>
        </div>

        <!-- Filter Pills Bar -->
        <div class="flex flex-wrap items-center justify-between gap-3 bg-cyber-bunker p-2.5 rounded-xl border border-slate-800">
          <div class="flex flex-wrap items-center gap-1.5">
            <button type="button"
              on:click={() => taskFilter = 'all'}
              class="px-3 py-1.5 rounded-lg text-xs font-mono transition-all {taskFilter === 'all' ? 'bg-slate-700 text-white font-bold' : 'text-slate-400 hover:text-white'}"
            >
              Barchasi ({tasksStats.total})
            </button>
            <button type="button"
              on:click={() => taskFilter = 'active'}
              class="px-3 py-1.5 rounded-lg text-xs font-mono transition-all {taskFilter === 'active' ? 'bg-emerald-500 text-black font-bold shadow-neon-emerald' : 'text-slate-400 hover:text-white'}"
            >
              Faol ({tasksStats.active})
            </button>
            <button type="button"
              on:click={() => taskFilter = 'queued'}
              class="px-3 py-1.5 rounded-lg text-xs font-mono transition-all {taskFilter === 'queued' ? 'bg-cyan-500 text-black font-bold' : 'text-slate-400 hover:text-white'}"
            >
              Navbatda ({tasksStats.queued})
            </button>
            <button type="button"
              on:click={() => taskFilter = 'paused'}
              class="px-3 py-1.5 rounded-lg text-xs font-mono transition-all {taskFilter === 'paused' ? 'bg-amber-500 text-black font-bold' : 'text-slate-400 hover:text-white'}"
            >
              Pauzada ({tasksStats.paused})
            </button>
            <button type="button"
              on:click={() => taskFilter = 'completed_limit'}
              class="px-3 py-1.5 rounded-lg text-xs font-mono transition-all {taskFilter === 'completed_limit' ? 'bg-slate-600 text-white font-bold' : 'text-slate-400 hover:text-white'}"
            >
              Limit To'lgan ({tasksStats.completed})
            </button>
          </div>

          <div class="text-xs font-mono text-slate-400 flex items-center gap-1">
            <span>Ko'rsatilmoqda:</span>
            <span class="font-bold text-slate-200">{filteredSecretTasks.length} ta</span>
          </div>
        </div>

        <!-- Task List or Empty State -->
        {#if isLoadingSecretTasks}
          <div class="p-12 text-center text-xs font-mono text-emerald-400 bg-cyber-bunker rounded-xl border border-slate-800 flex items-center justify-center gap-2">
            <AdminIcon name="refresh" size={18} className="animate-spin" />
            B2B Vazifalar va telemetriya hisobotlari yuklanmoqda...
          </div>
        {:else if filteredSecretTasks.length === 0}
          <div class="p-12 text-center bg-cyber-bunker rounded-xl border border-slate-800/80 space-y-3">
            <div class="w-12 h-12 rounded-full bg-slate-800/60 border border-slate-700 mx-auto flex items-center justify-center text-slate-400">
              <AdminIcon name="target" size={24} />
            </div>
            <div class="font-headline font-bold text-sm text-slate-200">Ushbu bo'limda vazifalar topilmadi</div>
            <p class="text-xs font-mono text-slate-400 max-w-sm mx-auto">
              Homiylar uchun yangi vazifa qo'shish tugmasini bosing yoki filtrni o'zgartiring.
            </p>
            <button type="button"
              on:click={openCreateTaskModal}
              class="px-4 py-2 rounded-lg bg-emerald-500 hover:bg-emerald-400 text-black font-headline font-bold text-xs shadow-neon-emerald"
            >
              + Birinchi Homiylik Vazifasini Qo'shish
            </button>
          </div>
        {:else}
          <div class="grid grid-cols-1 xl:grid-cols-2 gap-4">
            {#each filteredSecretTasks as task (task.id)}
              {@const pMeta = getPlatformMeta(task.task_type)}
              {@const sMeta = getStatusMeta(task.status)}
              <div class="p-5 rounded-xl bg-cyber-bunker border transition-all {task.status === 'active' ? 'border-emerald-500/40 shadow-[0_0_15px_rgba(16,185,129,0.1)]' : task.status === 'queued' ? 'border-cyan-500/30' : 'border-slate-800'} space-y-4">
                
                <!-- Card Header -->
                <div class="flex items-start justify-between gap-3">
                  <div class="flex flex-wrap items-center gap-2">
                    <span class="px-2 py-0.5 rounded text-[11px] font-mono font-bold border {pMeta.color} flex items-center gap-1">
                      <span>{pMeta.icon}</span>
                      <span>{pMeta.label}</span>
                    </span>
                    <span class="px-2 py-0.5 rounded text-[11px] font-mono text-slate-300 bg-slate-800/80 border border-slate-700">
                      {getActionLabel(task.action_type)}
                    </span>
                    {#if task.sponsor_name}
                      <span class="px-2 py-0.5 rounded text-[11px] font-mono text-amber-300 bg-amber-500/10 border border-amber-500/30">
                        🏢 {task.sponsor_name}
                      </span>
                    {/if}
                  </div>

                  <span class="px-2.5 py-1 rounded-full text-[10px] font-headline font-bold border flex items-center gap-1.5 {sMeta.bg}">
                    <span class="w-1.5 h-1.5 rounded-full {sMeta.dot}"></span>
                    {sMeta.label}
                  </span>
                </div>

                <!-- Title & Target Details -->
                <div>
                  <h4 class="font-headline font-bold text-sm text-slate-100 flex items-center gap-2">
                    #{task.id} - {task.title}
                  </h4>
                  {#if task.description}
                    <p class="text-xs font-mono text-slate-400 mt-1 line-clamp-2">{task.description}</p>
                  {/if}

                  <div class="mt-2.5 p-2.5 rounded-lg bg-cyber-void border border-slate-800/80 flex items-center justify-between text-xs font-mono">
                    <div class="flex items-center gap-2 truncate">
                      <span class="text-slate-500 font-bold">Nishon:</span>
                      {#if task.target_identifier}
                        <span class="text-cyan-400 font-bold truncate">@{task.target_identifier}</span>
                      {/if}
                      <a
                        href={task.target_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        class="text-slate-400 hover:text-white underline truncate max-w-xs"
                        title={task.target_url}
                      >
                        {task.target_url}
                      </a>
                    </div>
                    <span class="text-[10px] text-slate-500 ml-2 whitespace-nowrap">↗ Havola</span>
                  </div>
                </div>

                <!-- Progress Bar & Quota Limits -->
                <div class="p-3 rounded-lg bg-cyber-void/60 border border-slate-800 space-y-2">
                  <div class="flex items-center justify-between text-xs font-mono">
                    <span class="text-slate-300">
                      Bajarildi: <b class="text-white">{task.current_completions}</b> / 
                      <b class={task.target_limit > 0 ? 'text-amber-400' : 'text-slate-400'}>
                        {task.target_limit > 0 ? `${task.target_limit} ta` : 'Cheksiz'}
                      </b>
                    </span>
                    <span class="font-bold {task.progress_percent >= 100 ? 'text-emerald-400' : task.progress_percent >= 50 ? 'text-cyan-400' : 'text-amber-400'}">
                      {task.progress_percent || 0}%
                    </span>
                  </div>

                  <!-- Progress Bar -->
                  <div class="w-full h-2 rounded-full bg-slate-800 overflow-hidden relative">
                    <div
                      class="h-full rounded-full transition-all duration-500 {task.progress_percent >= 100 ? 'bg-gradient-to-r from-emerald-500 to-teal-400 shadow-neon-emerald' : 'bg-gradient-to-r from-cyan-500 to-emerald-400'}"
                      style="width: {Math.min(100, task.progress_percent || 0)}%"
                    ></div>
                  </div>

                  <div class="flex items-center justify-between text-[11px] font-mono text-slate-400">
                    <div>
                      {#if task.target_limit > 0}
                        Qoldi: <b class="text-slate-200">{task.remaining} ta</b>
                      {:else}
                        Cheklovsiz doimiy vazifa
                      {/if}
                    </div>
                    <div class="text-purple-300 flex items-center gap-1 font-bold">
                      📸 {task.screenshot_proofs_count || 0} ta skrinshot
                    </div>
                  </div>
                </div>

                <!-- Meta Badges (Rewards, Timer, Auto-switch) -->
                <div class="flex flex-wrap items-center gap-2 text-xs font-mono">
                  <span class="px-2 py-1 rounded bg-slate-800/80 text-amber-300 border border-slate-700/60 font-bold">
                    💰 +{task.reward_coins} FXC
                  </span>
                  <span class="px-2 py-1 rounded bg-slate-800/80 text-cyan-300 border border-slate-700/60 font-bold">
                    🎟️ +{task.reward_spin_tickets} Spin
                  </span>
                  <span class="px-2 py-1 rounded bg-slate-800/80 text-slate-300 border border-slate-700/60">
                    ⏱️ {task.timer_seconds}s
                  </span>
                  <span class="px-2 py-1 rounded bg-slate-800/80 {task.is_auto_switch ? 'text-emerald-300 border-emerald-500/30' : 'text-slate-400 border-slate-700/60'}">
                    🔄 Navbat: #{task.queue_order || 0} {task.is_auto_switch ? '(Avto-yoqish faol)' : ''}
                  </span>
                </div>

                <!-- Actions Control Bar -->
                <div class="pt-3 border-t border-slate-800/80 flex flex-wrap items-center justify-between gap-2">
                  <!-- Left: Status toggle -->
                  <div class="flex items-center gap-2">
                    <button type="button"
                      on:click={() => handleToggleTaskStatus(task)}
                      disabled={taskActionLoading[task.id] === 'status'}
                      class="px-3 py-1.5 rounded-lg text-xs font-headline font-bold flex items-center gap-1.5 transition-all {task.status === 'active' ? 'bg-amber-500/20 hover:bg-amber-500/30 text-amber-300 border border-amber-500/40' : task.status === 'paused' ? 'bg-emerald-500 hover:bg-emerald-400 text-black shadow-neon-emerald' : task.status === 'queued' ? 'bg-cyan-500 hover:bg-cyan-400 text-black' : 'bg-slate-700 hover:bg-slate-600 text-slate-200'}"
                    >
                      {#if taskActionLoading[task.id] === 'status'}
                        <AdminIcon name="refresh" size={14} className="animate-spin" />
                      {:else if task.status === 'active'}
                        <AdminIcon name="pause" size={14} /> Pauza Qilish
                      {:else if task.status === 'paused'}
                        <AdminIcon name="play" size={14} color="#000" /> Faollashtirish
                      {:else if task.status === 'queued'}
                        <AdminIcon name="play" size={14} color="#000" /> Hozir Yoqish
                      {:else}
                        <AdminIcon name="refresh" size={14} /> Qayta Yoqish
                      {/if}
                    </button>
                  </div>

                  <!-- Right: Export B2B Reports & Controls -->
                  <div class="flex items-center gap-1.5">
                    <!-- Excel Export -->
                    <button type="button"
                      on:click={() => handleDownloadExcel(task)}
                      disabled={taskActionLoading[task.id] === 'excel'}
                      class="px-2.5 py-1.5 rounded-lg bg-emerald-500/20 hover:bg-emerald-500/30 text-emerald-300 border border-emerald-500/40 text-xs font-mono font-bold flex items-center gap-1 transition-all"
                      title="Mijoz uchun Excel jadval hisobotini yuklab olish"
                    >
                      {#if taskActionLoading[task.id] === 'excel'}
                        <AdminIcon name="refresh" size={14} className="animate-spin" />
                      {:else}
                        <AdminIcon name="table_view" size={14} color="#10b981" />
                      {/if}
                      <span>Excel (.xlsx)</span>
                    </button>

                    <!-- ZIP Proof Export -->
                    <button type="button"
                      on:click={() => handleDownloadZip(task)}
                      disabled={taskActionLoading[task.id] === 'zip'}
                      class="px-2.5 py-1.5 rounded-lg bg-purple-500/20 hover:bg-purple-500/30 text-purple-300 border border-purple-500/40 text-xs font-mono font-bold flex items-center gap-1 transition-all"
                      title="Barcha tekshirilgan skrinshotlar va hisobot solingan to'liq ZIP paketni yuklab olish"
                    >
                      {#if taskActionLoading[task.id] === 'zip'}
                        <AdminIcon name="refresh" size={14} className="animate-spin" />
                      {:else}
                        <AdminIcon name="archive" size={14} color="#c084fc" />
                      {/if}
                      <span>Isbot ZIP ({task.screenshot_proofs_count || 0})</span>
                    </button>

                    <!-- Edit -->
                    <button type="button"
                      on:click={() => openEditTaskModal(task)}
                      class="p-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 border border-slate-700 transition-all"
                      title="Tahrirlash"
                    >
                      <AdminIcon name="edit" size={14} />
                    </button>

                    <!-- Delete -->
                    <button type="button"
                      on:click={() => handleDeleteTask(task)}
                      disabled={taskActionLoading[task.id] === 'delete'}
                      class="p-1.5 rounded-lg bg-rose-500/10 hover:bg-rose-500/25 text-rose-400 border border-rose-500/30 transition-all"
                      title="O'chirish"
                    >
                      {#if taskActionLoading[task.id] === 'delete'}
                        <AdminIcon name="refresh" size={14} className="animate-spin" />
                      {:else}
                        <AdminIcon name="delete" size={14} color="#f43f5e" />
                      {/if}
                    </button>
                  </div>
                </div>
              </div>
            {/each}
          </div>
        {/if}
      </div>
    {:else if activeSection === 'admins'}
      <div class="space-y-6">
        <!-- Hero Telemetry Banner -->
        <div class="p-5 rounded-xl bg-gradient-to-r from-purple-950/40 via-cyber-bunker to-amber-950/30 border border-purple-500/30 shadow-neon-purple flex flex-col md:flex-row items-start md:items-center justify-between gap-4">
          <div>
            <div class="flex items-center gap-2">
              <span class="px-2 py-0.5 rounded text-[10px] font-mono font-bold bg-purple-500/20 text-purple-300 border border-purple-500/40">
                ROOT GOVERNANCE & PRIVILEGED ACCESS
              </span>
              <span class="text-xs font-mono text-slate-400">
                Kriptografik 256-Bit Xavfsizlik Protokoli
              </span>
            </div>
            <h3 class="font-headline font-black text-base text-slate-100 mt-1 flex items-center gap-2">
              👑 SUPER ADMIN & KRIPTOGRAFIK XAVFSIZLIK MARKAZI
            </h3>
            <p class="text-xs font-mono text-slate-400 mt-1 max-w-2xl">
              Yangi Super Admin tayinlash (butun tizim boshqaruvi to'liq o'tadi), administratorlar hisob parollarini murakkablik standartlari asosida yangilash hamda Maxfiy Xona stealth kodini boshqarish.
            </p>
          </div>

          <div class="flex flex-wrap items-center gap-2">
            <span class="px-3 py-1.5 rounded-lg bg-slate-900 border border-slate-700 text-xs font-mono text-slate-300 flex items-center gap-1.5">
              <span>Jami:</span>
              <b class="text-white">{adminList.length}</b>
            </span>
            <span class="px-3 py-1.5 rounded-lg bg-purple-500/10 border border-purple-500/30 text-xs font-mono text-purple-300 flex items-center gap-1.5">
              <span>Super Adminlar:</span>
              <b class="text-purple-400">{adminList.filter(a => a.role === 'super_admin').length}</b>
            </span>
            <span class="px-3 py-1.5 rounded-lg bg-cyan-500/10 border border-cyan-500/30 text-xs font-mono text-cyan-300 flex items-center gap-1.5">
              <span>Sub Adminlar:</span>
              <b class="text-cyan-400">{adminList.filter(a => a.role === 'sub_admin').length}</b>
            </span>
            <span class="px-3 py-1.5 rounded-lg bg-emerald-500/10 border border-emerald-500/30 text-xs font-mono text-emerald-300 flex items-center gap-1.5">
              <span>Faol:</span>
              <b class="text-emerald-400">{adminList.filter(a => a.is_active).length}</b>
            </span>
          </div>
        </div>

        <!-- Upper Grid: Create Super Admin & Password Management -->
        <div class="grid grid-cols-1 lg:grid-cols-2 gap-6">

          <!-- ================= CARD 1: YANGI SUPER ADMIN QO'SHISH ================= -->
          <div class="p-6 rounded-2xl bg-cyber-bunker border border-purple-500/40 space-y-5 shadow-2xl relative overflow-hidden">
            <div class="absolute -top-24 -right-24 w-80 h-80 rounded-full bg-purple-500/10 blur-3xl pointer-events-none"></div>

            <div class="flex items-center gap-3 border-b border-slate-800 pb-3">
              <div class="w-10 h-10 rounded-xl bg-purple-500/20 border border-purple-500/40 flex items-center justify-center text-purple-300">
                <AdminIcon name="admin_panel_settings" size={22} color="#c084fc" />
              </div>
              <div>
                <h4 class="font-headline font-bold text-sm text-slate-100 flex items-center gap-2">
                  👑 YANGI SUPER ADMIN TAYINLASH
                </h4>
                <p class="text-[11px] font-mono text-purple-300/80">
                  Butun tizim boshqaruvi to'liq o'tadi (Wildcard root huquqi).
                </p>
              </div>
            </div>

            <div class="p-3 rounded-xl bg-purple-900/20 border border-purple-500/30 text-purple-200 text-xs font-mono leading-relaxed">
              ⚠️ <b>DIQQAT:</b> Yangi qo'shiladigan Super Admin tizimdagi barcha modullar (matchmaking, baraban haqiqiy matritsasi, maxfiy xona, audit loglar, foydalanuvchilar va homiylik) ustidan <b>to'liq boshqaruv huquqiga</b> ega bo'ladi.
            </div>

            {#if createSuperAdminError}
              <div class="p-3 rounded-xl bg-rose-500/15 border border-rose-500/40 text-rose-300 text-xs font-mono flex items-center gap-2">
                <AdminIcon name="warning" size={16} color="#fb7185" />
                <span class="flex-1">{createSuperAdminError}</span>
              </div>
            {/if}

            {#if createSuperAdminMsg}
              <div class="p-3 rounded-xl bg-emerald-500/15 border border-emerald-500/40 text-emerald-300 text-xs font-mono flex items-center gap-2">
                <AdminIcon name="check_circle" size={16} color="#34d399" />
                <span class="flex-1">{createSuperAdminMsg}</span>
              </div>
            {/if}

            <form on:submit|preventDefault={handleCreateSuperAdmin} class="space-y-4">
              <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <div class="flex items-center justify-between mb-1">
                    <label for="new-super-tg-id" class="text-xs font-mono text-slate-300">
                      TELEGRAM ID *
                    </label>
                    <button
                      type="button"
                      on:click={() => pasteIntoField(document.getElementById('new-super-tg-id'))}
                      class="text-[10px] font-mono text-purple-400 hover:text-purple-200 bg-purple-900/40 hover:bg-purple-800/60 px-2 py-0.5 rounded border border-purple-500/40 transition-all flex items-center gap-1 active:scale-95"
                      title="Clipboarddan joylash"
                    >
                      📋 Joylash
                    </button>
                  </div>
                  <input
                    id="new-super-tg-id"
                    type="text"
                    bind:value={newSuperTgId}
                    placeholder="Masalan: 123456789"
                    class="w-full px-3 py-2 bg-cyber-void border border-slate-700 rounded-lg text-slate-100 text-sm font-mono focus:border-purple-400 focus:outline-none placeholder:text-slate-600"
                  />
                </div>

                <div>
                  <div class="flex items-center justify-between mb-1">
                    <label for="new-super-username" class="text-xs font-mono text-slate-300">
                      TELEGRAM USERNAME
                    </label>
                    <button
                      type="button"
                      on:click={() => pasteIntoField(document.getElementById('new-super-username'))}
                      class="text-[10px] font-mono text-purple-400 hover:text-purple-200 bg-purple-900/40 hover:bg-purple-800/60 px-2 py-0.5 rounded border border-purple-500/40 transition-all flex items-center gap-1 active:scale-95"
                      title="Clipboarddan joylash"
                    >
                      📋 Joylash
                    </button>
                  </div>
                  <input
                    id="new-super-username"
                    type="text"
                    bind:value={newSuperUsername}
                    placeholder="@username"
                    class="w-full px-3 py-2 bg-cyber-void border border-slate-700 rounded-lg text-slate-100 text-sm font-mono focus:border-purple-400 focus:outline-none placeholder:text-slate-600"
                  />
                </div>
              </div>

              <div>
                <div class="flex items-center justify-between mb-1">
                  <label for="new-super-fullname" class="text-xs font-mono text-slate-300">
                    ADMIN ISMI VA FAMILIYASI
                  </label>
                  <button
                    type="button"
                    on:click={() => pasteIntoField(document.getElementById('new-super-fullname'))}
                    class="text-[10px] font-mono text-purple-400 hover:text-purple-200 bg-purple-900/40 hover:bg-purple-800/60 px-2 py-0.5 rounded border border-purple-500/40 transition-all flex items-center gap-1 active:scale-95"
                    title="Clipboarddan joylash"
                  >
                    📋 Joylash
                  </button>
                </div>
                <input
                  id="new-super-fullname"
                  type="text"
                  bind:value={newSuperFullName}
                  placeholder="Masalan: Asilbek Boshqaruvchi"
                  class="w-full px-3 py-2 bg-cyber-void border border-slate-700 rounded-lg text-slate-100 text-sm font-mono focus:border-purple-400 focus:outline-none placeholder:text-slate-600"
                />
              </div>

              <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <div class="flex items-center justify-between mb-1">
                    <label for="new-super-pwd" class="text-xs font-mono text-slate-300">
                      YANGI PAROL *
                    </label>
                    <button
                      type="button"
                      on:click={() => pasteIntoField(document.getElementById('new-super-pwd'))}
                      class="text-[10px] font-mono text-purple-400 hover:text-purple-200 bg-purple-900/40 hover:bg-purple-800/60 px-2 py-0.5 rounded border border-purple-500/40 transition-all flex items-center gap-1 active:scale-95"
                      title="Clipboarddan joylash"
                    >
                      📋 Joylash
                    </button>
                  </div>
                  <div class="relative">
                    <input
                      id="new-super-pwd"
                      type={showNewSuperPwd ? 'text' : 'password'}
                      bind:value={newSuperPassword}
                      placeholder="Parol..."
                      class="w-full pl-3 pr-9 py-2 bg-cyber-void border border-slate-700 rounded-lg text-slate-100 text-sm font-mono focus:border-purple-400 focus:outline-none placeholder:text-slate-600"
                    />
                    <button
                      type="button"
                      on:click={() => showNewSuperPwd = !showNewSuperPwd}
                      class="absolute right-2.5 top-2 text-slate-400 hover:text-purple-400"
                    >
                      <AdminIcon name={showNewSuperPwd ? 'visibility_off' : 'visibility'} size={15} />
                    </button>
                  </div>
                </div>

                <div>
                  <div class="flex items-center justify-between mb-1">
                    <label for="new-super-confirm-pwd" class="text-xs font-mono text-slate-300">
                      PAROLNI TASDIQLASH *
                    </label>
                    <button
                      type="button"
                      on:click={() => pasteIntoField(document.getElementById('new-super-confirm-pwd'))}
                      class="text-[10px] font-mono text-purple-400 hover:text-purple-200 bg-purple-900/40 hover:bg-purple-800/60 px-2 py-0.5 rounded border border-purple-500/40 transition-all flex items-center gap-1 active:scale-95"
                      title="Clipboarddan joylash"
                    >
                      📋 Joylash
                    </button>
                  </div>
                  <div class="relative">
                    <input
                      id="new-super-confirm-pwd"
                      type={showNewSuperConfirmPwd ? 'text' : 'password'}
                      bind:value={newSuperConfirmPassword}
                      placeholder="Qaytadan yozing..."
                      class="w-full pl-3 pr-9 py-2 bg-cyber-void border border-slate-700 rounded-lg text-slate-100 text-sm font-mono focus:border-purple-400 focus:outline-none placeholder:text-slate-600"
                    />
                    <button
                      type="button"
                      on:click={() => showNewSuperConfirmPwd = !showNewSuperConfirmPwd}
                      class="absolute right-2.5 top-2 text-slate-400 hover:text-purple-400"
                    >
                      <AdminIcon name={showNewSuperConfirmPwd ? 'visibility_off' : 'visibility'} size={15} />
                    </button>
                  </div>
                </div>
              </div>

              <!-- Real-time complexity check -->
              <div class="p-3 rounded-xl bg-slate-900/90 border border-slate-800 text-[11px] font-mono space-y-2">
                <div class="flex justify-between items-center text-xs">
                  <span class="text-slate-400">Xavfsizlik darajasi:</span>
                  <span class="{newSuperScore === 5 ? 'text-emerald-400 font-bold' : newSuperScore >= 3 ? 'text-amber-400' : 'text-rose-400'}">
                    {newSuperScore === 5 ? 'MUKAMMAL (KUCHLI)' : newSuperScore >= 3 ? 'O\'RTA' : 'TALABGA JAVOB BERMAYDI'}
                  </span>
                </div>
                <div class="h-1.5 w-full bg-slate-800 rounded-full overflow-hidden flex gap-1">
                  <div class="h-full flex-1 rounded-full {newSuperLengthOk ? 'bg-emerald-500' : 'bg-slate-700'}"></div>
                  <div class="h-full flex-1 rounded-full {newSuperUpperOk ? 'bg-emerald-500' : 'bg-slate-700'}"></div>
                  <div class="h-full flex-1 rounded-full {newSuperLowerOk ? 'bg-emerald-500' : 'bg-slate-700'}"></div>
                  <div class="h-full flex-1 rounded-full {newSuperDigitOk ? 'bg-emerald-500' : 'bg-slate-700'}"></div>
                  <div class="h-full flex-1 rounded-full {newSuperSpecialOk ? 'bg-emerald-500' : 'bg-slate-700'}"></div>
                </div>
                <div class="grid grid-cols-2 gap-1 text-[10px] text-slate-400 pt-1">
                  <span class="{newSuperLengthOk ? 'text-emerald-400 font-bold' : ''}">
                    {newSuperLengthOk ? '✓' : '✗'} Kamida 8 ta belgi
                  </span>
                  <span class="{newSuperUpperOk ? 'text-emerald-400 font-bold' : ''}">
                    {newSuperUpperOk ? '✓' : '✗'} Katta harf (A-Z)
                  </span>
                  <span class="{newSuperLowerOk ? 'text-emerald-400 font-bold' : ''}">
                    {newSuperLowerOk ? '✓' : '✗'} Kichik harf (a-z)
                  </span>
                  <span class="{newSuperDigitOk ? 'text-emerald-400 font-bold' : ''}">
                    {newSuperDigitOk ? '✓' : '✗'} Raqam (0-9)
                  </span>
                  <span class="{newSuperSpecialOk ? 'text-emerald-400 font-bold' : ''}">
                    {newSuperSpecialOk ? '✓' : '✗'} Maxsus belgi (!@#)
                  </span>
                  <span class="{newSuperMatchOk ? 'text-emerald-400 font-bold' : 'text-slate-500'}">
                    {newSuperMatchOk ? '✓' : '✗'} Parollar mos keladi
                  </span>
                </div>
              </div>

              {#if createSuperAdminError}
                <div class="p-3 rounded-xl bg-rose-500/15 border border-rose-500/40 text-rose-300 text-xs font-mono flex items-center gap-2">
                  <AdminIcon name="warning" size={16} color="#fb7185" />
                  <span class="flex-1 font-semibold">{createSuperAdminError}</span>
                </div>
              {/if}

              {#if createSuperAdminMsg}
                <div class="p-3 rounded-xl bg-emerald-500/15 border border-emerald-500/40 text-emerald-300 text-xs font-mono flex items-center gap-2">
                  <AdminIcon name="check_circle" size={16} color="#34d399" />
                  <span class="flex-1 font-semibold">{createSuperAdminMsg}</span>
                </div>
              {/if}

              <button
                type="submit"
                on:click|preventDefault={handleCreateSuperAdmin}
                disabled={isCreatingSuperAdmin}
                class="w-full py-3 rounded-xl bg-gradient-to-r from-purple-500 via-indigo-500 to-purple-600 hover:from-purple-400 hover:to-indigo-500 active:scale-[0.98] text-white font-headline font-black text-xs tracking-wider shadow-neon-purple transition-all flex items-center justify-center gap-2 cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed"
              >
                {#if isCreatingSuperAdmin}
                  <div class="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin"></div>
                  <span>QO'SHILMOQDA...</span>
                {:else}
                  <AdminIcon name="verified_user" size={16} color="#fff" />
                  <span>👑 YANGI SUPER ADMIN QO'SHISH (TO'LIQ BOSHQARUV)</span>
                {/if}
              </button>
            </form>
          </div>

          <!-- ================= CARD 2: PAROLLARNI BOSHQARISH ================= -->
          <div class="p-6 rounded-2xl bg-cyber-bunker border border-amber-500/40 space-y-6 shadow-2xl relative overflow-hidden">
            <div class="absolute -top-24 -right-24 w-80 h-80 rounded-full bg-amber-500/10 blur-3xl pointer-events-none"></div>

            <div class="flex items-center gap-3 border-b border-slate-800 pb-3">
              <div class="w-10 h-10 rounded-xl bg-amber-500/20 border border-amber-500/40 flex items-center justify-center text-amber-300">
                <AdminIcon name="vpn_key" size={22} color="#fbbf24" />
              </div>
              <div>
                <h4 class="font-headline font-bold text-sm text-slate-100 flex items-center gap-2">
                  🔐 SUPER ADMIN & STEALTH PAROLLARNI YANGILASH
                </h4>
                <p class="text-[11px] font-mono text-amber-300/80">
                  Ikki marta tasdiqlanuvchi yuqori murakkablikdagi parollar.
                </p>
              </div>
            </div>

            <!-- TAB A: SUPER ADMIN ACCOUNT PASSWORD -->
            <div class="p-4 rounded-xl bg-cyber-void/80 border border-slate-800 space-y-4">
              <div class="flex items-center justify-between">
                <span class="font-headline font-bold text-xs text-amber-300 flex items-center gap-1.5">
                  <AdminIcon name="security" size={14} color="#fbbf24" />
                  SHAXSIY SUPER ADMIN PAROLINI O'ZGARTIRISH
                </span>
                <span class="text-[10px] font-mono text-slate-500">2-BOSQICHLI TASDIQ</span>
              </div>

              {#if changeAdminPwdError}
                <div class="p-2.5 rounded-lg bg-rose-500/15 border border-rose-500/30 text-rose-300 text-xs font-mono">
                  {changeAdminPwdError}
                </div>
              {/if}
              {#if changeAdminPwdMsg}
                <div class="p-2.5 rounded-lg bg-emerald-500/15 border border-emerald-500/30 text-emerald-300 text-xs font-mono">
                  {changeAdminPwdMsg}
                </div>
              {/if}

              <div class="space-y-3">
                <div>
                  <div class="flex items-center justify-between mb-1">
                    <label for="curr-admin-pwd" class="text-[11px] font-mono text-slate-400">JORIY PAROL</label>
                    <button
                      type="button"
                      on:click={() => pasteIntoField(document.getElementById('curr-admin-pwd'))}
                      class="text-[10px] font-mono text-amber-400 hover:text-amber-200 bg-amber-900/40 hover:bg-amber-800/60 px-2 py-0.5 rounded border border-amber-500/40 transition-all flex items-center gap-1 active:scale-95"
                      title="Clipboarddan joylash"
                    >
                      📋 Joylash
                    </button>
                  </div>
                  <input
                    id="curr-admin-pwd"
                    type="password"
                    bind:value={currAdminPwd}
                    placeholder="Amaldagi parolingiz..."
                    class="w-full px-3 py-2 bg-cyber-surface border border-slate-700 rounded-lg text-slate-100 text-xs font-mono focus:border-amber-400 focus:outline-none"
                  />
                </div>

                <div class="grid grid-cols-1 sm:grid-cols-2 gap-2">
                  <div>
                    <div class="flex items-center justify-between mb-1">
                      <label for="new-admin-pwd" class="text-[11px] font-mono text-slate-400">YANGI PAROL</label>
                      <button
                        type="button"
                        on:click={() => pasteIntoField(document.getElementById('new-admin-pwd'))}
                        class="text-[10px] font-mono text-amber-400 hover:text-amber-200 bg-amber-900/40 hover:bg-amber-800/60 px-2 py-0.5 rounded border border-amber-500/40 transition-all flex items-center gap-1 active:scale-95"
                        title="Clipboarddan joylash"
                      >
                        📋 Joylash
                      </button>
                    </div>
                    <div class="relative">
                      <input
                        id="new-admin-pwd"
                        type={showChangeAdminPwd ? 'text' : 'password'}
                        bind:value={newAdminPwd}
                        placeholder="Yangi parol..."
                        class="w-full pl-3 pr-8 py-2 bg-cyber-surface border border-slate-700 rounded-lg text-slate-100 text-xs font-mono focus:border-amber-400 focus:outline-none"
                      />
                      <button
                        type="button"
                        on:click={() => showChangeAdminPwd = !showChangeAdminPwd}
                        class="absolute right-2 top-2 text-slate-400 hover:text-amber-300"
                      >
                        <AdminIcon name={showChangeAdminPwd ? 'visibility_off' : 'visibility'} size={14} />
                      </button>
                    </div>
                  </div>

                  <div>
                    <div class="flex items-center justify-between mb-1">
                      <label for="confirm-admin-pwd" class="text-[11px] font-mono text-slate-400">PAROLNI TASDIQLASH</label>
                      <button
                        type="button"
                        on:click={() => pasteIntoField(document.getElementById('confirm-admin-pwd'))}
                        class="text-[10px] font-mono text-amber-400 hover:text-amber-200 bg-amber-900/40 hover:bg-amber-800/60 px-2 py-0.5 rounded border border-amber-500/40 transition-all flex items-center gap-1 active:scale-95"
                        title="Clipboarddan joylash"
                      >
                        📋 Joylash
                      </button>
                    </div>
                    <div class="relative">
                      <input
                        id="confirm-admin-pwd"
                        type={showConfirmChangeAdminPwd ? 'text' : 'password'}
                        bind:value={confirmAdminPwd}
                        placeholder="Yangi parolni takrorlang..."
                        class="w-full pl-3 pr-8 py-2 bg-cyber-surface border border-slate-700 rounded-lg text-slate-100 text-xs font-mono focus:border-amber-400 focus:outline-none"
                      />
                      <button
                        type="button"
                        on:click={() => showConfirmChangeAdminPwd = !showConfirmChangeAdminPwd}
                        class="absolute right-2 top-2 text-slate-400 hover:text-amber-300"
                      >
                        <AdminIcon name={showConfirmChangeAdminPwd ? 'visibility_off' : 'visibility'} size={14} />
                      </button>
                    </div>
                  </div>
                </div>

                <!-- Indicator -->
                <div class="flex items-center justify-between text-[10px] font-mono text-slate-400 pt-1">
                  <span>Talab: 8+ belgi, A-Z, a-z, 0-9, belgi</span>
                  <span class="{changeScore === 5 && changeMatchOk ? 'text-emerald-400 font-bold' : 'text-slate-500'}">
                    {changeScore === 5 && changeMatchOk ? '✓ Barcha talablar bajarildi' : `${changeScore}/5 shart`}
                  </span>
                </div>

                <button
                  type="button"
                  disabled={isChangingAdminPwd}
                  on:click={handleChangeSuperAdminPassword}
                  class="w-full py-2.5 rounded-lg bg-amber-500 hover:bg-amber-400 active:scale-[0.98] text-cyber-void font-headline font-black text-xs shadow-neon-amber transition-all flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed"
                >
                  {#if isChangingAdminPwd}
                    <div class="w-3.5 h-3.5 border-2 border-cyber-void border-t-transparent rounded-full animate-spin"></div>
                    <span>SAQLANMOQDA...</span>
                  {:else}
                    <AdminIcon name="save" size={14} color="#000" />
                    <span>💾 SUPER ADMIN PAROLINI YANGILASH</span>
                  {/if}
                </button>
              </div>
            </div>

            <!-- TAB B: SECRET ROOM STEALTH PASSKEY -->
            <div class="p-4 rounded-xl bg-cyber-void/80 border border-slate-800 space-y-4">
              <div class="flex items-center justify-between">
                <span class="font-headline font-bold text-xs text-rose-300 flex items-center gap-1.5">
                  <AdminIcon name="vpn_lock" size={14} color="#f43f5e" />
                  MAXFIY XONA (SECRET ROOM) STEALTH KODI
                </span>
                <span class="text-[10px] font-mono px-2 py-0.5 rounded bg-rose-500/15 text-rose-300 border border-rose-500/30">
                  {stealthKeyInfo?.is_custom ? "MAXSUS SOZLANGAN" : "STANDART KALIT"}
                </span>
              </div>

              {#if changeStealthKeyError}
                <div class="p-2.5 rounded-lg bg-rose-500/15 border border-rose-500/30 text-rose-300 text-xs font-mono">
                  {changeStealthKeyError}
                </div>
              {/if}
              {#if changeStealthKeyMsg}
                <div class="p-2.5 rounded-lg bg-emerald-500/15 border border-emerald-500/30 text-emerald-300 text-xs font-mono">
                  {changeStealthKeyMsg}
                </div>
              {/if}

              <div class="space-y-3">
                <div>
                  <div class="flex items-center justify-between mb-1">
                    <label for="curr-stealth-key" class="text-[11px] font-mono text-slate-400">JORIY STEALTH KOD</label>
                    <button
                      type="button"
                      on:click={() => pasteIntoField(document.getElementById('curr-stealth-key'))}
                      class="text-[10px] font-mono text-rose-400 hover:text-rose-200 bg-rose-900/40 hover:bg-rose-800/60 px-2 py-0.5 rounded border border-rose-500/40 transition-all flex items-center gap-1 active:scale-95"
                      title="Clipboarddan joylash"
                    >
                      📋 Joylash
                    </button>
                  </div>
                  <div class="relative">
                    <input
                      id="curr-stealth-key"
                      type={showCurrStealthKey ? 'text' : 'password'}
                      bind:value={currStealthKey}
                      placeholder="Joriy Secret Room kaliti..."
                      class="w-full pl-3 pr-8 py-2 bg-cyber-surface border border-slate-700 rounded-lg text-slate-100 text-xs font-mono focus:border-rose-400 focus:outline-none"
                    />
                    <button
                      type="button"
                      on:click={() => showCurrStealthKey = !showCurrStealthKey}
                      class="absolute right-2 top-2 text-slate-400 hover:text-rose-300"
                    >
                      <AdminIcon name={showCurrStealthKey ? 'visibility_off' : 'visibility'} size={14} />
                    </button>
                  </div>
                </div>

                <div class="grid grid-cols-1 sm:grid-cols-2 gap-2">
                  <div>
                    <div class="flex items-center justify-between mb-1">
                      <label for="new-stealth-key" class="text-[11px] font-mono text-slate-400">YANGI STEALTH KOD</label>
                      <button
                        type="button"
                        on:click={() => pasteIntoField(document.getElementById('new-stealth-key'))}
                        class="text-[10px] font-mono text-rose-400 hover:text-rose-200 bg-rose-900/40 hover:bg-rose-800/60 px-2 py-0.5 rounded border border-rose-500/40 transition-all flex items-center gap-1 active:scale-95"
                        title="Clipboarddan joylash"
                      >
                        📋 Joylash
                      </button>
                    </div>
                    <div class="relative">
                      <input
                        id="new-stealth-key"
                        type={showNewStealthKey ? 'text' : 'password'}
                        bind:value={newStealthKey}
                        placeholder="Yangi master kod..."
                        class="w-full pl-3 pr-8 py-2 bg-cyber-surface border border-slate-700 rounded-lg text-slate-100 text-xs font-mono focus:border-rose-400 focus:outline-none"
                      />
                      <button
                        type="button"
                        on:click={() => showNewStealthKey = !showNewStealthKey}
                        class="absolute right-2 top-2 text-slate-400 hover:text-rose-300"
                      >
                        <AdminIcon name={showNewStealthKey ? 'visibility_off' : 'visibility'} size={14} />
                      </button>
                    </div>
                  </div>

                  <div>
                    <div class="flex items-center justify-between mb-1">
                      <label for="confirm-stealth-key" class="text-[11px] font-mono text-slate-400">KODNI TASDIQLASH</label>
                      <button
                        type="button"
                        on:click={() => pasteIntoField(document.getElementById('confirm-stealth-key'))}
                        class="text-[10px] font-mono text-rose-400 hover:text-rose-200 bg-rose-900/40 hover:bg-rose-800/60 px-2 py-0.5 rounded border border-rose-500/40 transition-all flex items-center gap-1 active:scale-95"
                        title="Clipboarddan joylash"
                      >
                        📋 Joylash
                      </button>
                    </div>
                    <div class="relative">
                      <input
                        id="confirm-stealth-key"
                        type={showConfirmStealthKey ? 'text' : 'password'}
                        bind:value={confirmStealthKey}
                        placeholder="Qaytadan yozing..."
                        class="w-full pl-3 pr-8 py-2 bg-cyber-surface border border-slate-700 rounded-lg text-slate-100 text-xs font-mono focus:border-rose-400 focus:outline-none"
                      />
                      <button
                        type="button"
                        on:click={() => showConfirmStealthKey = !showConfirmStealthKey}
                        class="absolute right-2 top-2 text-slate-400 hover:text-rose-300"
                      >
                        <AdminIcon name={showConfirmStealthKey ? 'visibility_off' : 'visibility'} size={14} />
                      </button>
                    </div>
                  </div>
                </div>

                <button
                  type="button"
                  disabled={isChangingStealthKey}
                  on:click={handleChangeStealthPasskey}
                  class="w-full py-2.5 rounded-lg bg-gradient-to-r from-rose-500 to-amber-500 hover:from-rose-400 hover:to-amber-400 active:scale-[0.98] text-white font-headline font-black text-xs shadow-neon-red transition-all flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed"
                >
                  {#if isChangingStealthKey}
                    <div class="w-3.5 h-3.5 border-2 border-white border-t-transparent rounded-full animate-spin"></div>
                    <span>SAQLANMOQDA...</span>
                  {:else}
                    <AdminIcon name="lock" size={14} color="#fff" />
                    <span>🛡️ STEALTH MASTER KODINI YANGILASH</span>
                  {/if}
                </button>
              </div>
            </div>
          </div>

        </div>

        <!-- Lower Panel: Existing Admins Table / Directory -->
        <div class="p-6 rounded-2xl bg-cyber-bunker border border-slate-800 space-y-4 shadow-xl">
          <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-800 pb-3">
            <div>
              <h4 class="font-headline font-bold text-sm text-slate-100 flex items-center gap-2">
                <AdminIcon name="people_alt" size={18} color="#00f0ff" />
                TIZIMDAGI BARCHA ADMINISTRATORLAR RO'YXATI
              </h4>
              <p class="text-[11px] font-mono text-slate-400">
                Super Adminlar va Sub-Adminlar hisoblari, statuslari va oxirgi kirgan vaqtlari.
              </p>
            </div>

            <div class="flex items-center gap-2">
              <div class="relative flex items-center">
                <input
                  id="admin-search-input"
                  type="text"
                  bind:value={adminSearchQuery}
                  placeholder="Telegram ID, ism yoki username..."
                  class="pl-3 pr-20 py-1.5 bg-cyber-void border border-slate-700 rounded-lg text-xs font-mono text-slate-200 placeholder:text-slate-600 focus:border-cyber-cyan focus:outline-none w-64"
                />
                <button
                  type="button"
                  on:click={() => pasteIntoField(document.getElementById('admin-search-input'))}
                  class="absolute right-2 text-[10px] font-mono text-cyber-cyan hover:text-white bg-cyber-cyan/15 hover:bg-cyber-cyan/30 px-2 py-0.5 rounded border border-cyber-cyan/30 transition-all flex items-center gap-1 active:scale-95"
                  title="Clipboarddan joylash"
                >
                  📋 Joylash
                </button>
              </div>
              <button
                type="button"
                on:click={loadAdmins}
                class="px-3 py-1.5 bg-slate-800 hover:bg-slate-700 rounded-lg text-xs font-mono text-slate-300 flex items-center gap-1 border border-slate-700"
              >
                <AdminIcon name="refresh" size={14} className={isLoadingAdmins ? 'animate-spin' : ''} />
                <span>Yangilash</span>
              </button>
            </div>
          </div>

          {#if isLoadingAdmins}
            <div class="py-12 text-center text-xs font-mono text-slate-400 flex items-center justify-center gap-2">
              <div class="w-4 h-4 border-2 border-cyber-cyan border-t-transparent rounded-full animate-spin"></div>
              <span>Adminlar yuklanmoqda...</span>
            </div>
          {:else if adminList.length === 0}
            <div class="py-12 text-center text-xs font-mono text-slate-500">
              Hech qanday administrator topilmadi.
            </div>
          {:else}
            <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
              {#each adminList.filter(a => {
                if (!adminSearchQuery) return true;
                const q = adminSearchQuery.toLowerCase();
                return String(a.telegram_id).includes(q) ||
                  (a.username && a.username.toLowerCase().includes(q)) ||
                  (a.full_name && a.full_name.toLowerCase().includes(q));
              }) as adm}
                <div class="p-4 rounded-xl bg-cyber-surface border {adm.role === 'super_admin' ? 'border-purple-500/40 bg-purple-950/10' : 'border-slate-800'} space-y-3 relative overflow-hidden transition-all hover:border-slate-700">
                  <div class="flex items-start justify-between">
                    <div class="flex items-center gap-2.5">
                      <div class="w-10 h-10 rounded-xl {adm.role === 'super_admin' ? 'bg-purple-500/20 text-purple-300 border border-purple-500/40' : 'bg-cyan-500/20 text-cyan-300 border border-cyan-500/40'} flex items-center justify-center font-bold font-headline text-sm">
                        {adm.role === 'super_admin' ? '👑' : '👤'}
                      </div>
                      <div>
                        <div class="font-headline font-bold text-xs text-slate-100 flex items-center gap-1.5">
                          <span>{adm.full_name || 'Nomsiz Admin'}</span>
                          {#if adm.username}
                            <span class="text-[10px] font-mono text-slate-400">@{adm.username}</span>
                          {/if}
                        </div>
                        <div class="text-[11px] font-mono text-slate-400">
                          ID: <b class="text-slate-200">{adm.telegram_id}</b>
                        </div>
                      </div>
                    </div>

                    <span class="px-2 py-0.5 rounded text-[9px] font-mono font-bold uppercase {adm.role === 'super_admin' ? 'bg-purple-500/20 text-purple-300 border border-purple-500/40' : 'bg-cyan-500/20 text-cyan-300 border border-cyan-500/40'}">
                      {adm.role === 'super_admin' ? 'SUPER' : 'SUB'}
                    </span>
                  </div>

                  <div class="grid grid-cols-2 gap-2 text-[10px] font-mono pt-1 border-t border-slate-800/80">
                    <div>
                      <span class="text-slate-500">Holati:</span>
                      <span class="ml-1 font-bold {adm.is_active ? 'text-emerald-400' : 'text-rose-400'}">
                        {adm.is_active ? '● FAOL' : '● MUZLATILGAN'}
                      </span>
                    </div>
                    <div>
                      <span class="text-slate-500">Kirgan:</span>
                      <span class="ml-1 text-slate-300 truncate">
                        {adm.last_login_at ? new Date(adm.last_login_at).toLocaleDateString('uz-UZ') : 'Kirmagan'}
                      </span>
                    </div>
                  </div>

                  <div class="flex items-center gap-2 pt-2 border-t border-slate-800/80">
                    <button
                      type="button"
                      on:click={() => handleToggleAdminActive(adm)}
                      class="flex-1 py-1.5 rounded-lg text-[10px] font-mono font-bold transition-all {adm.is_active ? 'bg-amber-500/15 hover:bg-amber-500/25 text-amber-300 border border-amber-500/30' : 'bg-emerald-500/15 hover:bg-emerald-500/25 text-emerald-300 border border-emerald-500/30'}"
                    >
                      {adm.is_active ? "Muzlatish" : "Faollashtirish"}
                    </button>
                    <button
                      type="button"
                      on:click={() => handleDeleteAdmin(adm)}
                      class="p-1.5 rounded-lg bg-rose-500/15 hover:bg-rose-500/25 text-rose-300 border border-rose-500/30 transition-all"
                      title="Adminni o'chirish"
                    >
                      <AdminIcon name="delete" size={14} color="#fb7185" />
                    </button>
                  </div>
                </div>
              {/each}
            </div>
          {/if}
        </div>
      </div>
    {:else if activeSection === 'telemetry'}
      <!-- SECTION: DevOps Telemetry, System Health & Hosting Cockpit -->
      <div class="space-y-6">

        <!-- Toast Feedback -->
        {#if telemetryToast}
          <div class="p-3 rounded-xl bg-emerald-500/20 border border-emerald-500/50 text-emerald-300 font-mono text-xs flex items-center justify-between shadow-lg">
            <span>{telemetryToast}</span>
            <button type="button" on:click={() => telemetryToast = null} class="text-emerald-400 hover:text-white">✕</button>
          </div>
        {/if}

        <!-- Hero Telemetry Banner -->
        <div class="p-6 rounded-2xl bg-cyber-bunker border border-emerald-500/40 relative overflow-hidden shadow-2xl">
          <div class="absolute -top-24 -right-24 w-80 h-80 rounded-full bg-emerald-500/10 blur-3xl pointer-events-none"></div>

          <div class="flex flex-col lg:flex-row lg:items-center justify-between gap-4 border-b border-slate-800 pb-5">
            <div>
              <div class="flex items-center gap-2 mb-1.5">
                <span class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[10px] font-mono font-bold {systemTelemetry?.status === 'healthy' ? 'bg-emerald-950 text-emerald-400 border border-emerald-500/40' : 'bg-rose-950 text-rose-400 border border-rose-500/40'}">
                  <span class="w-2 h-2 rounded-full {systemTelemetry?.status === 'healthy' ? 'bg-emerald-400 animate-ping' : 'bg-rose-400 animate-pulse'}"></span>
                  {systemTelemetry?.status === 'healthy' ? 'OPERATIONAL (BARQAROR)' : 'DEGRADED (OGOHLANTIRISH)'}
                </span>
                <span class="text-slate-500 text-xs font-mono">• Frankfurt (FRA) Cloud</span>
              </div>
              <h3 class="font-headline font-black text-lg text-emerald-300 flex items-center gap-2">
                <span>🖥️</span> TIZIM TEXNIK HOLATI VA XOSTING TELEMETRIYASI
              </h3>
              <p class="text-xs font-mono text-slate-400 mt-1">
                Render Web Service va Supabase PostgreSQL real vaqt telemetriyasi, hosting to'lov sikli va xatolar monitoringi.
              </p>
            </div>

            <!-- Quick Action Buttons -->
            <div class="flex flex-wrap items-center gap-2">
              <button
                type="button"
                on:click={loadSystemTelemetry}
                disabled={isLoadingTelemetry}
                class="px-3.5 py-2 rounded-xl bg-slate-900 border border-slate-700 hover:border-slate-500 text-slate-300 hover:text-white text-xs font-mono font-bold flex items-center gap-1.5 transition-all active:scale-95 cursor-pointer"
              >
                <AdminIcon name="refresh" size={14} color="#10b981" />
                <span>{isLoadingTelemetry ? 'Yuklanmoqda...' : 'Yangilash'}</span>
              </button>

              <button
                type="button"
                on:click={() => showEditBillingModal = true}
                class="px-3.5 py-2 rounded-xl bg-slate-900 border border-amber-500/40 hover:border-amber-400 text-amber-300 text-xs font-mono font-bold flex items-center gap-1.5 transition-all active:scale-95 cursor-pointer"
              >
                <AdminIcon name="tune" size={14} color="#f59e0b" />
                <span>To'lov Sozlamalari</span>
              </button>

              <button
                type="button"
                on:click={handleSendTestBillingAlert}
                disabled={isSendingTestBillingAlert}
                class="px-4 py-2 rounded-xl bg-gradient-to-r from-amber-500 to-yellow-500 text-black font-black text-xs font-headline flex items-center gap-1.5 shadow-neon-amber transition-all active:scale-95 cursor-pointer"
              >
                <AdminIcon name="credit_card" size={14} color="#000" />
                <span>{isSendingTestBillingAlert ? 'Yuborilmoqda...' : '🔔 Test Alert (843508714)'}</span>
              </button>
            </div>
          </div>

          <!-- 4 Core Metric KPI Cards -->
          <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mt-6">

            <!-- KPI 1: Uptime & Server -->
            <div class="p-4 rounded-xl bg-cyber-void/80 border border-cyan-500/30 space-y-2">
              <div class="flex items-center justify-between text-xs font-mono text-cyan-400">
                <span>SERVER UPTIME</span>
                <AdminIcon name="timer" size={16} color="#06b6d4" />
              </div>
              <div class="text-xl font-headline font-black text-slate-100">
                {systemTelemetry?.server?.uptime_human || '—'}
              </div>
              <div class="text-[11px] font-mono text-slate-400 flex items-center justify-between">
                <span>Muhit:</span>
                <span class="text-cyan-300 font-bold uppercase">{systemTelemetry?.server?.environment || 'PROD'}</span>
              </div>
              <div class="text-[10px] font-mono text-slate-500 truncate" title={systemTelemetry?.server?.boot_time}>
                Boshlangan: {systemTelemetry?.server?.boot_time ? new Date(systemTelemetry.server.boot_time).toLocaleTimeString() : '—'}
              </div>
            </div>

            <!-- KPI 2: Supabase DB & Disk -->
            <div class="p-4 rounded-xl bg-cyber-void/80 border border-emerald-500/30 space-y-2">
              <div class="flex items-center justify-between text-xs font-mono text-emerald-400">
                <span>SUPABASE DB RESURSLARI</span>
                <AdminIcon name="database" size={16} color="#10b981" />
              </div>
              <div class="text-xl font-headline font-black text-slate-100">
                {systemTelemetry?.database?.size_mb || 0} <span class="text-xs font-normal text-slate-400">/ {systemTelemetry?.database?.max_disk_mb || 500} MB</span>
              </div>
              <!-- Disk Progress Bar -->
              <div class="w-full bg-slate-800 rounded-full h-1.5 overflow-hidden">
                <div
                  class="bg-gradient-to-r from-emerald-500 to-teal-400 h-1.5 rounded-full transition-all duration-500"
                  style="width: {Math.min(systemTelemetry?.database?.disk_usage_percent || 0, 100)}%"
                ></div>
              </div>
              <div class="text-[11px] font-mono text-slate-400 flex items-center justify-between">
                <span>Ping: <b class="text-emerald-300">{systemTelemetry?.database?.ping_ms || 0} ms</b></span>
                <span>Pool: <b class="text-slate-200">{systemTelemetry?.database?.active_connections || 1} faol</b></span>
              </div>
            </div>

            <!-- KPI 3: Hosting Billing Countdown -->
            <div class="p-4 rounded-xl bg-cyber-void/80 border {systemTelemetry?.billing?.needs_warning ? 'border-amber-500/80 shadow-neon-amber' : 'border-amber-500/30'} space-y-2">
              <div class="flex items-center justify-between text-xs font-mono text-amber-400">
                <span>HOSTING TO'LOV SIKLI</span>
                <AdminIcon name="credit_card" size={16} color="#f59e0b" />
              </div>
              <div class="text-xl font-headline font-black {systemTelemetry?.billing?.needs_warning ? 'text-amber-300 animate-pulse' : 'text-slate-100'}">
                {systemTelemetry?.billing?.days_remaining ?? '—'} <span class="text-xs font-normal text-slate-400">kun qoldi</span>
              </div>
              <div class="text-[11px] font-mono text-slate-400 flex items-center justify-between">
                <span>To'lov sanasi:</span>
                <span class="text-amber-300 font-bold">{systemTelemetry?.billing?.next_payment_date || '—'}</span>
              </div>
              <div class="text-[10px] font-mono text-slate-400 flex items-center justify-between">
                <span>Reja summasi:</span>
                <span class="text-slate-200 font-bold">${systemTelemetry?.billing?.monthly_cost_usd || 7.0}/oy</span>
              </div>
            </div>

            <!-- KPI 4: Open Issues & Reports -->
            <div class="p-4 rounded-xl bg-cyber-void/80 border border-purple-500/30 space-y-2">
              <div class="flex items-center justify-between text-xs font-mono text-purple-400">
                <span>XATOLIKLAR & SHIKOYATLAR</span>
                <AdminIcon name="security" size={16} color="#c084fc" />
              </div>
              <div class="text-xl font-headline font-black text-slate-100">
                {systemTelemetry?.issues?.open_count || 0} <span class="text-xs font-normal text-slate-400">ochiq xato</span>
              </div>
              <div class="text-[11px] font-mono text-slate-400 flex items-center justify-between">
                <span>P0 Kritik:</span>
                <span class="{systemTelemetry?.issues?.p0_critical_count > 0 ? 'text-rose-400 font-black animate-pulse' : 'text-slate-300'}">
                  {systemTelemetry?.issues?.p0_critical_count || 0} ta
                </span>
              </div>
              <div class="text-[10px] font-mono text-slate-400 flex items-center justify-between">
                <span>Foydalanuvchi arizasi:</span>
                <span class="text-indigo-300 font-bold">{systemTelemetry?.issues?.pending_user_reports || 0} ta</span>
              </div>
            </div>

          </div>
        </div>

        <!-- FX Sentinel AI Radar HUD (4 Detection Layers) -->
        <div class="p-4 rounded-xl bg-slate-900/90 border border-slate-800 space-y-3">
          <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-slate-800 pb-2.5">
            <div class="flex items-center gap-2">
              <span class="w-2 h-2 rounded-full bg-emerald-400 animate-ping"></span>
              <span class="font-headline font-bold text-xs text-emerald-300 uppercase tracking-wider">
                🛡️ FX Sentinel AI Radar (4-Qatlamli Telemetriya)
              </span>
            </div>
            <button
              type="button"
              on:click={() => handleRunBusinessLogicAudit(true)}
              disabled={isAuditingBusinessLogic}
              class="px-3 py-1.5 rounded-lg bg-indigo-600/30 hover:bg-indigo-600/50 border border-indigo-500/40 text-[11px] font-mono text-indigo-200 font-bold transition-all flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
            >
              <span>{isAuditingBusinessLogic ? '⚡ Audit O\'tkazilmoqda...' : '⚡ Biznes Mantig\'i Auditi (Auto-Fix)'}</span>
            </button>
          </div>
          <div class="grid grid-cols-2 sm:grid-cols-4 gap-2.5 pt-1">
            <div class="p-2.5 rounded-lg bg-cyber-void/60 border border-slate-800/80">
              <div class="text-[10px] font-mono text-cyan-400 font-bold">🤖 BOT UI WATCHDOG</div>
              <div class="text-sm font-headline font-black text-slate-200 mt-1">
                {systemTelemetry?.issues?.categories?.ui_callbacks || 0} <span class="text-[10px] font-normal text-slate-500">ta</span>
              </div>
            </div>
            <div class="p-2.5 rounded-lg bg-cyber-void/60 border border-slate-800/80">
              <div class="text-[10px] font-mono text-purple-400 font-bold">📱 MINI APP CLIENT</div>
              <div class="text-sm font-headline font-black text-slate-200 mt-1">
                {systemTelemetry?.issues?.categories?.client_runtime || 0} <span class="text-[10px] font-normal text-slate-500">ta</span>
              </div>
            </div>
            <div class="p-2.5 rounded-lg bg-cyber-void/60 border border-slate-800/80">
              <div class="text-[10px] font-mono text-rose-400 font-bold">⚙️ BACKEND & BAZA</div>
              <div class="text-sm font-headline font-black text-slate-200 mt-1">
                {systemTelemetry?.issues?.categories?.backend_exceptions || 0} <span class="text-[10px] font-normal text-slate-500">ta</span>
              </div>
            </div>
            <div class="p-2.5 rounded-lg bg-cyber-void/60 border border-slate-800/80">
              <div class="text-[10px] font-mono text-amber-400 font-bold">⚖️ BIZNES MANTIG'I</div>
              <div class="text-sm font-headline font-black text-slate-200 mt-1">
                {systemTelemetry?.issues?.categories?.business_logic || 0} <span class="text-[10px] font-normal text-slate-500">ta</span>
              </div>
            </div>
          </div>
        </div>

        <!-- Hosting Renewal & Telegram Alert Cockpit -->
        <div class="p-6 rounded-2xl bg-cyber-bunker border border-slate-800 space-y-4 shadow-xl">
          <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-slate-800 pb-3">
            <div>
              <h4 class="font-headline font-bold text-sm text-amber-300 flex items-center gap-2">
                <span>💳</span> SERVER TO'LOVLARI VA BOSHQARUV PROTOKOLI
              </h4>
              <p class="text-xs font-mono text-slate-400">
                To'lov muddati tugashiga 3 kun va 1 kun qolganda tizim avtomatik Bosh Admin hisobiga Telegram xabarnoma yuboradi.
              </p>
            </div>
            <div class="flex items-center gap-2">
              <span class="px-2.5 py-1 rounded bg-slate-900 border border-slate-700 text-xs font-mono text-slate-300">
                Bosh Admin ID: <b class="text-amber-400">{systemTelemetry?.billing?.notify_admin_telegram_id || 843508714}</b>
              </span>
            </div>
          </div>

          <div class="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs font-mono">
            <div class="p-3 rounded-xl bg-slate-900/60 border border-slate-800">
              <span class="text-slate-500 block mb-1">Xizmat Provayderi:</span>
              <span class="text-slate-200 font-bold">{systemTelemetry?.billing?.service_name || 'Render & Supabase Pro/Free'}</span>
            </div>
            <div class="p-3 rounded-xl bg-slate-900/60 border border-slate-800">
              <span class="text-slate-500 block mb-1">Har oylik to'lov sanasi:</span>
              <span class="text-slate-200 font-bold">Har oyning {systemTelemetry?.billing?.cycle_day || 1}-kuni</span>
            </div>
            <div class="p-3 rounded-xl bg-slate-900/60 border border-slate-800">
              <span class="text-slate-500 block mb-1">Avtomatik Ogohlantirish:</span>
              <span class="text-emerald-400 font-bold">Faol (Har 6 soatda tekshiriladi)</span>
            </div>
          </div>
        </div>

        <!-- Incident Logs & Recent Technical Fixes Table -->
        <div class="p-6 rounded-2xl bg-cyber-bunker border border-slate-800 space-y-4 shadow-xl">
          <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-800 pb-3">
            <div>
              <h4 class="font-headline font-bold text-sm text-cyan-300 flex items-center gap-2">
                <span>🛠️</span> TEXNIK ISHLAR VA AVTO-TUZATISHLAR TARIXI (INCIDENT LOG)
              </h4>
              <p class="text-xs font-mono text-slate-400">
                Tizimda chiqqan nuqsonlar, takrorlanishlar soni, AI va admin tomonidan kiritilgan tuzatishlar jurnali.
              </p>
            </div>

            <!-- Filter Buttons -->
            <div class="flex items-center gap-1.5 p-1 bg-cyber-void border border-slate-800 rounded-xl">
              {#each ['all', 'open', 'fixed', 'ignored'] as st}
                <button
                  type="button"
                  on:click={() => telemetryFilterStatus = st}
                  class="px-2.5 py-1 rounded-lg text-xs font-mono transition-all cursor-pointer {telemetryFilterStatus === st ? 'bg-cyan-500 text-black font-bold shadow-sm' : 'text-slate-400 hover:text-slate-200'}"
                >
                  {st === 'all' ? 'Barchasi' : (st === 'open' ? 'Ochiq' : (st === 'fixed' ? 'Tuzatilgan' : 'E\'tiborsiz'))}
                </button>
              {/each}
            </div>
          </div>

          <!-- Issues Table / List -->
          {#if !systemTelemetry?.recent_fixes || systemTelemetry.recent_fixes.length === 0}
            <div class="p-8 text-center border border-dashed border-slate-800 rounded-xl space-y-2">
              <span class="text-3xl">🎉</span>
              <h5 class="font-headline font-bold text-sm text-emerald-400">Hech qanday xatolik qayd etilmagan!</h5>
              <p class="text-xs font-mono text-slate-500">Tizim 100% toza va barqaror ishlamoqda.</p>
            </div>
          {:else}
            <div class="space-y-2.5">
              {#each systemTelemetry.recent_fixes.filter(f => telemetryFilterStatus === 'all' || f.status === telemetryFilterStatus) as fix (fix.id)}
                <div class="p-3.5 rounded-xl bg-slate-900/70 border border-slate-800 hover:border-slate-700 transition-all flex flex-col md:flex-row md:items-center justify-between gap-3">
                  <div class="space-y-1 flex-1 min-w-0">
                    <div class="flex flex-wrap items-center gap-2">
                      <!-- Severity Badge -->
                      <span class="px-2 py-0.5 rounded text-[10px] font-mono font-black {fix.severity === 'P0' ? 'bg-rose-950 text-rose-300 border border-rose-500/50 shadow-neon-red' : (fix.severity === 'P1' ? 'bg-amber-950 text-amber-300 border border-amber-500/40' : 'bg-cyan-950 text-cyan-300 border border-cyan-500/40')}">
                        {fix.severity}
                      </span>

                      <!-- Status Badge -->
                      <span class="px-2 py-0.5 rounded text-[10px] font-mono {fix.status === 'fixed' ? 'bg-emerald-950 text-emerald-300 border border-emerald-500/40' : (fix.status === 'open' ? 'bg-rose-950 text-rose-300 border border-rose-500/40 animate-pulse' : 'bg-slate-800 text-slate-400')}">
                        {fix.status === 'fixed' ? 'HAL QILINDI' : (fix.status === 'open' ? 'OCHIQ' : fix.status.toUpperCase())}
                      </span>

                      <span class="text-xs font-mono font-bold text-slate-200 truncate">{fix.title}</span>
                    </div>

                    <div class="flex flex-wrap items-center gap-x-4 gap-y-1 text-[11px] font-mono text-slate-500">
                      <span>Xatolik: <b class="text-slate-400">{fix.error_type}</b></span>
                      <span>Takrorlanish: <b class="text-amber-400">{fix.occurrences} marta</b></span>
                      {#if fix.resolved_by}
                        <span>Tuzatuvchi: <b class="text-emerald-400">{fix.resolved_by}</b></span>
                      {/if}
                      {#if fix.last_seen_at}
                        <span>So'nggi: {new Date(fix.last_seen_at).toLocaleTimeString()}</span>
                      {/if}
                    </div>
                  </div>

                  <!-- Actions -->
                  <div class="flex items-center gap-2 flex-shrink-0">
                    {#if fix.status === 'open'}
                      <button
                        type="button"
                        on:click={() => handleUpdateIssueStatus(fix.id, 'fixed')}
                        class="px-2.5 py-1.5 rounded-lg bg-emerald-500/20 hover:bg-emerald-500/30 border border-emerald-500/40 text-emerald-300 hover:text-white text-xs font-mono transition-all cursor-pointer"
                        title="Hal qilindi deb belgilash"
                      >
                        ✓ Hal qilindi
                      </button>
                    {/if}

                    <button
                      type="button"
                      on:click={() => { selectedIssueForDetail = fix; issueResolutionNote = fix.resolution_notes || ''; }}
                      class="px-2.5 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 hover:text-white text-xs font-mono transition-all cursor-pointer"
                    >
                      Batafsil
                    </button>
                  </div>
                </div>
              {/each}
            </div>
          {/if}
        </div>

        <!-- Murojaatlar, Shikoyatlar va Takliflar Hubi (Feedback & Support) -->
        <FeedbackSupportHub onNotify={showTelemetryToast} />

      </div>

    <!-- Edit Server Billing Modal -->
    {#if showEditBillingModal}
      <div class="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm">
        <div class="w-full max-w-md bg-cyber-bunker border border-amber-500/50 rounded-2xl p-6 space-y-4 shadow-2xl animate-fadeIn">
          <div class="flex items-center justify-between border-b border-slate-800 pb-3">
            <h4 class="font-headline font-bold text-sm text-amber-300 flex items-center gap-2">
              <span>⚙️</span> SERVER TO'LOV VA RESURS SOZLAMALARI
            </h4>
            <button type="button" on:click={() => showEditBillingModal = false} class="text-slate-400 hover:text-white">✕</button>
          </div>

          <div class="space-y-3 text-xs font-mono">
            <div>
              <label for="billing-service-name" class="text-slate-400 block mb-1">Xizmat Nomi:</label>
              <input
                id="billing-service-name"
                type="text"
                bind:value={editBillingForm.service_name}
                class="w-full bg-cyber-void border border-slate-700 rounded-lg px-3 py-2 text-slate-100"
              />
            </div>

            <div class="grid grid-cols-2 gap-3">
              <div>
                <label for="billing-monthly-cost" class="text-slate-400 block mb-1">Oylik Reja ($ USD):</label>
                <input
                  id="billing-monthly-cost"
                  type="number"
                  step="0.5"
                  bind:value={editBillingForm.monthly_cost_usd}
                  class="w-full bg-cyber-void border border-slate-700 rounded-lg px-3 py-2 text-slate-100 font-bold"
                />
              </div>
              <div>
                <label for="billing-cycle-day" class="text-slate-400 block mb-1">To'lov Kuni (1-31):</label>
                <input
                  id="billing-cycle-day"
                  type="number"
                  min="1"
                  max="31"
                  bind:value={editBillingForm.billing_cycle_day}
                  class="w-full bg-cyber-void border border-slate-700 rounded-lg px-3 py-2 text-amber-300 font-bold"
                />
              </div>
            </div>

            <div class="grid grid-cols-2 gap-3">
              <div>
                <label for="billing-max-disk" class="text-slate-400 block mb-1">Max Disk Limiti (MB):</label>
                <input
                  id="billing-max-disk"
                  type="number"
                  bind:value={editBillingForm.max_disk_mb}
                  class="w-full bg-cyber-void border border-slate-700 rounded-lg px-3 py-2 text-slate-100"
                />
              </div>
              <div>
                <label for="billing-admin-id" class="text-slate-400 block mb-1">Admin Telegram ID:</label>
                <input
                  id="billing-admin-id"
                  type="number"
                  bind:value={editBillingForm.notify_admin_telegram_id}
                  class="w-full bg-cyber-void border border-slate-700 rounded-lg px-3 py-2 text-slate-100 font-bold"
                />
              </div>
            </div>
          </div>

          <div class="flex items-center justify-end gap-2 pt-3 border-t border-slate-800">
            <button
              type="button"
              on:click={() => showEditBillingModal = false}
              class="px-4 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs font-mono"
            >
              Bekor qilish
            </button>
            <button
              type="button"
              on:click={handleSaveBillingConfig}
              disabled={isSavingBillingConfig}
              class="px-4 py-2 rounded-xl bg-amber-500 hover:bg-amber-400 text-black font-black text-xs font-headline flex items-center gap-1.5 shadow-neon-amber"
            >
              <span>{isSavingBillingConfig ? 'Saqlanmoqda...' : 'Saqlash'}</span>
            </button>
          </div>
        </div>
      </div>
    {/if}

    <!-- Issue Detail & Resolution Modal -->
    {#if selectedIssueForDetail}
      <div class="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm">
        <div class="w-full max-w-2xl bg-cyber-bunker border border-cyan-500/50 rounded-2xl p-6 space-y-4 shadow-2xl animate-fadeIn max-h-[90vh] overflow-y-auto">
          <div class="flex items-center justify-between border-b border-slate-800 pb-3">
            <h4 class="font-headline font-bold text-sm text-cyan-300 flex items-center gap-2">
              <span>🔍</span> XATOLIK TAFSILOTLARI (#{selectedIssueForDetail.id})
            </h4>
            <button type="button" on:click={() => selectedIssueForDetail = null} class="text-slate-400 hover:text-white">✕</button>
          </div>

          <div class="space-y-3 text-xs font-mono">
            <div>
              <span class="text-slate-500 block mb-0.5">Sarlavha:</span>
              <span class="text-slate-100 font-bold text-sm">{selectedIssueForDetail.title}</span>
            </div>

            <div class="grid grid-cols-2 md:grid-cols-4 gap-2 p-3 bg-cyber-void rounded-xl border border-slate-800">
              <div>
                <span class="text-slate-500 block">Xatolik Turi:</span>
                <span class="text-cyan-300 font-bold">{selectedIssueForDetail.error_type}</span>
              </div>
              <div>
                <span class="text-slate-500 block">Daraja:</span>
                <span class="text-rose-400 font-bold">{selectedIssueForDetail.severity}</span>
              </div>
              <div>
                <span class="text-slate-500 block">Takrorlanish:</span>
                <span class="text-amber-300 font-bold">{selectedIssueForDetail.occurrences} marta</span>
              </div>
              <div>
                <span class="text-slate-500 block">Holat:</span>
                <span class="text-emerald-300 font-bold">{selectedIssueForDetail.status}</span>
              </div>
            </div>

            <div>
              <label for="issue-resolution-note" class="text-slate-400 block mb-1">Tuzatish izohi / Qaydlar:</label>
              <textarea
                id="issue-resolution-note"
                bind:value={issueResolutionNote}
                placeholder="Masalan: Null tekshiruvi qo'shildi, kod yangilandi..."
                rows="2"
                class="w-full bg-cyber-void border border-slate-700 rounded-lg p-2 text-slate-100 text-xs font-mono"
              ></textarea>
            </div>
          </div>

          <div class="flex flex-wrap items-center justify-between gap-2 pt-3 border-t border-slate-800">
            <div class="flex items-center gap-2">
              {#if selectedIssueForDetail.status !== 'fixed'}
                <button
                  type="button"
                  on:click={() => handleUpdateIssueStatus(selectedIssueForDetail.id, 'fixed')}
                  class="px-3.5 py-2 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-black font-black text-xs font-headline"
                >
                  ✓ Hal qilindi deb belgilash
                </button>
              {/if}
              {#if selectedIssueForDetail.status !== 'ignored'}
                <button
                  type="button"
                  on:click={() => handleUpdateIssueStatus(selectedIssueForDetail.id, 'ignored')}
                  class="px-3.5 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs font-mono"
                >
                  E'tiborsiz qoldirish
                </button>
              {/if}
            </div>

            <button
              type="button"
              on:click={() => selectedIssueForDetail = null}
              class="px-4 py-2 rounded-xl bg-slate-900 border border-slate-700 text-slate-300 text-xs font-mono"
            >
              Yopish
            </button>
          </div>
        </div>
      </div>
    {/if}

    {/if}
  </div>
{/if}

{#if selectedUserForCoinModal}
  <div class="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm">
    <div class="w-full max-w-lg bg-cyber-bunker border border-amber-500/50 rounded-2xl p-6 space-y-4 shadow-[0_0_30px_rgba(251,191,36,0.2)] animate-fadeIn">
      <!-- Modal Header -->
      <div class="flex items-center justify-between border-b border-slate-800 pb-3">
        <h3 class="font-headline font-bold text-sm text-slate-100 flex items-center gap-2">
          <span class="text-amber-400 text-base">👑</span>
          <span>TANGA & REYTING MANIPULYATSIYASI HUD</span>
        </h3>
        <button
          type="button"
          on:click={() => selectedUserForCoinModal = null}
          class="text-slate-400 hover:text-white p-1 rounded-lg hover:bg-slate-800 cursor-pointer"
          aria-label="Yopish"
        >
          <AdminIcon name="close" size={18} />
        </button>
      </div>

      <!-- Player Intel Summary Banner -->
      <div class="p-3 bg-cyber-void rounded-xl border border-slate-800 grid grid-cols-2 gap-2 text-xs font-mono">
        <div>
          <span class="text-slate-500">O'yinchi:</span>
          <div class="font-bold text-slate-100 truncate">{selectedUserForCoinModal.in_game_name || selectedUserForCoinModal.pubg_id || 'Noma\'lum'}</div>
        </div>
        <div>
          <span class="text-slate-500">PUBG ID:</span>
          <div class="font-bold text-cyan-400">{selectedUserForCoinModal.pubg_id || '—'}</div>
        </div>
        <div>
          <span class="text-slate-500">Akkaunt Turi:</span>
          <div>
            {#if selectedUserForCoinModal.is_bot}
              <span class="px-1.5 py-0.2 rounded text-[10px] font-bold bg-purple-500/30 text-purple-300">🤖 Ghost Bot</span>
            {:else}
              <span class="px-1.5 py-0.2 rounded text-[10px] font-bold bg-emerald-500/30 text-emerald-400">👤 Real O'yinchi</span>
            {/if}
          </div>
        </div>
        <div>
          <span class="text-slate-500">Joriy Balans:</span>
          <div class="font-headline font-black text-amber-400 text-sm">
            🪙 {(selectedUserForCoinModal.coins ?? selectedUserForCoinModal.elo_rating ?? 0).toLocaleString()} FXC
          </div>
        </div>
      </div>

      <!-- 3-Mode SubTab Switcher -->
      <div class="flex rounded-xl bg-cyber-void p-1 border border-slate-800 text-xs font-headline font-bold">
        <button
          type="button"
          on:click={() => coinModalTab = 'boost'}
          class="flex-1 py-2 rounded-lg text-center transition-all cursor-pointer {coinModalTab === 'boost' ? 'bg-amber-400 text-black shadow-neon-amber' : 'text-slate-400 hover:text-slate-200'}"
        >
          🥇 Reyting Boost
        </button>
        <button
          type="button"
          on:click={() => coinModalTab = 'exact'}
          class="flex-1 py-2 rounded-lg text-center transition-all cursor-pointer {coinModalTab === 'exact' ? 'bg-amber-400 text-black shadow-neon-amber' : 'text-slate-400 hover:text-slate-200'}"
        >
          ✍️ Aniq Balans
        </button>
        <button
          type="button"
          on:click={() => coinModalTab = 'delta'}
          class="flex-1 py-2 rounded-lg text-center transition-all cursor-pointer {coinModalTab === 'delta' ? 'bg-amber-400 text-black shadow-neon-amber' : 'text-slate-400 hover:text-slate-200'}"
        >
          ➕ Qo'lda (+/-)
        </button>
      </div>

      <!-- Tab 1: Instant Rank Booster -->
      {#if coinModalTab === 'boost'}
        <div class="space-y-3 font-mono text-xs">
          <div class="p-2.5 rounded-lg bg-amber-500/10 border border-amber-500/30 text-amber-200 text-[11px] leading-relaxed">
            ⚡ <b>Bir zumda peshqadam qilish:</b> Belgilangan o'rindagi o'yinchidan ko'proq tanga avtomatik hisoblanib, ushbu foydalanuvchiga yoziladi.
          </div>

          <div>
            <span class="block text-slate-300 mb-1.5 font-bold">MAQSADLI REYTING O'RNI:</span>
            <div class="grid grid-cols-4 gap-2">
              <button
                type="button"
                on:click={() => targetRankBoost = 1}
                class="py-2.5 rounded-xl border text-center font-headline font-black transition-all cursor-pointer {targetRankBoost === 1 ? 'border-amber-400 bg-amber-400/20 text-amber-300 ring-2 ring-amber-400/50 shadow-neon-amber' : 'border-slate-800 bg-cyber-void text-slate-400 hover:border-slate-700'}"
              >
                <div class="text-base">🏆</div>
                <div>Top 1</div>
              </button>
              <button
                type="button"
                on:click={() => targetRankBoost = 3}
                class="py-2.5 rounded-xl border text-center font-headline font-black transition-all cursor-pointer {targetRankBoost === 3 ? 'border-amber-400 bg-amber-400/20 text-amber-300 ring-2 ring-amber-400/50 shadow-neon-amber' : 'border-slate-800 bg-cyber-void text-slate-400 hover:border-slate-700'}"
              >
                <div class="text-base">🥈</div>
                <div>Top 3</div>
              </button>
              <button
                type="button"
                on:click={() => targetRankBoost = 5}
                class="py-2.5 rounded-xl border text-center font-headline font-black transition-all cursor-pointer {targetRankBoost === 5 ? 'border-amber-400 bg-amber-400/20 text-amber-300 ring-2 ring-amber-400/50 shadow-neon-amber' : 'border-slate-800 bg-cyber-void text-slate-400 hover:border-slate-700'}"
              >
                <div class="text-base">🥉</div>
                <div>Top 5</div>
              </button>
              <button
                type="button"
                on:click={() => targetRankBoost = 10}
                class="py-2.5 rounded-xl border text-center font-headline font-black transition-all cursor-pointer {targetRankBoost === 10 ? 'border-amber-400 bg-amber-400/20 text-amber-300 ring-2 ring-amber-400/50 shadow-neon-amber' : 'border-slate-800 bg-cyber-void text-slate-400 hover:border-slate-700'}"
              >
                <div class="text-base">🎖️</div>
                <div>Top 10</div>
              </button>
            </div>
          </div>

          <div>
            <label for="extra-coins-input" class="block text-slate-300 mb-1">Oldinga o'tish zaxirasi (Extra Coins):</label>
            <input
              id="extra-coins-input"
              type="number"
              bind:value={boostExtraCoins}
              min="1"
              step="10"
              class="w-full px-3 py-2 bg-cyber-void border border-slate-700 rounded-lg text-slate-100 font-bold"
            />
            <span class="text-[10px] text-slate-500">Mavjud o'rindagi raqibidan qancha ko'proq tanga berilishi (+50 FXC)</span>
          </div>

          <div>
            <label for="boost-reason-input" class="block text-slate-300 mb-1">Izoh / Sabab:</label>
            <input
              id="boost-reason-input"
              type="text"
              bind:value={coinActionReason}
              class="w-full px-3 py-2 bg-cyber-void border border-slate-700 rounded-lg text-slate-200"
            />
          </div>
        </div>

      <!-- Tab 2: Exact Balance Setter -->
      {:else if coinModalTab === 'exact'}
        <div class="space-y-3 font-mono text-xs">
          <div class="p-2.5 rounded-lg bg-cyan-500/10 border border-cyan-500/30 text-cyan-200 text-[11px] leading-relaxed">
            ✍️ <b>Qat'iy balans o'rnatish:</b> Foydalanuvchining umumiy tanga balansi kiritilgan summaga qat'iyan tenglashtiriladi.
          </div>

          <div>
            <label for="exact-coins-input" class="block text-slate-300 mb-1 font-bold">YANGI TANGA BALANSI (FXC):</label>
            <input
              id="exact-coins-input"
              type="number"
              bind:value={exactCoinsValue}
              min="0"
              step="1000"
              class="w-full px-3 py-2 bg-cyber-void border border-amber-500/50 rounded-lg text-amber-300 font-headline font-black text-sm"
            />
          </div>

          <!-- Quick Presets -->
          <div>
            <span class="text-[10px] text-slate-500 block mb-1">Tezkor shablonlar:</span>
            <div class="flex flex-wrap gap-1.5">
              {#each [10000, 25000, 50000, 100000, 250000, 500000, 1000000] as amt}
                <button
                  type="button"
                  on:click={() => exactCoinsValue = amt}
                  class="px-2 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-300 text-[10px] font-mono border border-slate-700 cursor-pointer"
                >
                  {amt.toLocaleString()}
                </button>
              {/each}
            </div>
          </div>

          <div>
            <label for="exact-reason-input" class="block text-slate-300 mb-1">Izoh / Sabab:</label>
            <input
              id="exact-reason-input"
              type="text"
              bind:value={coinActionReason}
              class="w-full px-3 py-2 bg-cyber-void border border-slate-700 rounded-lg text-slate-200"
            />
          </div>
        </div>

      <!-- Tab 3: Delta Adjust (+/-) -->
      {:else}
        <div class="space-y-3 font-mono text-xs">
          <div class="p-2.5 rounded-lg bg-purple-500/10 border border-purple-500/30 text-purple-200 text-[11px] leading-relaxed">
            ➕ <b>Qo'shish yoki Ayirish:</b> Mavjud balansga belgilangan summani qo'shish (+1000) yoki ayirish (-500).
          </div>

          <div>
            <label for="delta-coins-input" class="block text-slate-300 mb-1 font-bold">O'ZGARTIRISH MIQDORI (+/-):</label>
            <input
              id="delta-coins-input"
              type="number"
              bind:value={coinDeltaValue}
              step="100"
              class="w-full px-3 py-2 bg-cyber-void border border-slate-700 rounded-lg text-slate-100 font-bold"
            />
          </div>

          <!-- Quick Delta Presets -->
          <div>
            <span class="text-[10px] text-slate-500 block mb-1">Tezkor amallar:</span>
            <div class="flex flex-wrap gap-1.5">
              {#each [500, 1000, 5000, 10000, 50000] as d}
                <button
                  type="button"
                  on:click={() => coinDeltaValue = d}
                  class="px-2 py-1 rounded bg-emerald-500/20 text-emerald-300 text-[10px] font-mono border border-emerald-500/30 cursor-pointer"
                >
                  +{d.toLocaleString()}
                </button>
              {/each}
              {#each [-500, -1000, -5000, -10000] as d}
                <button
                  type="button"
                  on:click={() => coinDeltaValue = d}
                  class="px-2 py-1 rounded bg-rose-500/20 text-rose-300 text-[10px] font-mono border border-rose-500/30 cursor-pointer"
                >
                  {d.toLocaleString()}
                </button>
              {/each}
            </div>
          </div>

          <div>
            <label for="delta-reason-input" class="block text-slate-300 mb-1">Izoh / Sabab:</label>
            <input
              id="delta-reason-input"
              type="text"
              bind:value={coinActionReason}
              class="w-full px-3 py-2 bg-cyber-void border border-slate-700 rounded-lg text-slate-200"
            />
          </div>
        </div>
      {/if}

      <!-- Modal Footer -->
      <div class="flex justify-end gap-2 pt-3 border-t border-slate-800">
        <button
          type="button"
          on:click={() => selectedUserForCoinModal = null}
          class="px-4 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs font-mono cursor-pointer"
        >
          Bekor Qilish
        </button>
        <button
          type="button"
          on:click={handleApplyCoinAction}
          disabled={isApplyingCoinAction}
          class="px-5 py-2 rounded-xl bg-gradient-to-r from-amber-400 to-yellow-500 hover:from-amber-300 hover:to-yellow-400 text-black font-headline font-black text-xs shadow-neon-amber cursor-pointer disabled:opacity-50"
        >
          {#if isApplyingCoinAction}
            Bajarilmoqda...
          {:else if coinModalTab === 'boost'}
            ⚡ Top {targetRankBoost} ga Ko'tarish
          {:else if coinModalTab === 'exact'}
            ✍️ Balansni O'rnatish
          {:else}
            ➕ Balansni Yangilash
          {/if}
        </button>
      </div>
    </div>
  </div>
{/if}

<!-- Ghost / Bot O'yinchilar Generator Modali -->
{#if showGenerateBotsModal}
  <div class="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm">
    <div class="w-full max-w-md bg-cyber-bunker border border-purple-500/50 rounded-2xl p-6 space-y-4 shadow-[0_0_30px_rgba(147,51,234,0.3)] animate-fadeIn">
      <div class="flex items-center justify-between border-b border-slate-800 pb-3">
        <h3 class="font-headline font-bold text-sm text-purple-200 flex items-center gap-2">
          <AdminIcon name="bot" size={18} color="#c084fc" />
          <span>GHOST / BOT GENERATORI</span>
        </h3>
        <button
          type="button"
          on:click={() => showGenerateBotsModal = false}
          class="text-slate-400 hover:text-white p-1 rounded-lg hover:bg-slate-800 cursor-pointer"
          aria-label="Yopish"
        >
          <AdminIcon name="close" size={18} />
        </button>
      </div>

      <div class="p-3 rounded-xl bg-purple-500/10 border border-purple-500/30 text-purple-200 text-xs font-mono leading-relaxed">
        🤖 Haqiqiy o'zbek/MDH o'yinchilari niklari, real PUBG ID-lar, qurilma va serverlar bilan to'ldirilgan sun'iy hisoblar generatsiya qilinadi. Salbiy Telegram ID beriladi, real foydalanuvchilar bilan to'qnashmaydi.
      </div>

      <div class="space-y-3 font-mono text-xs">
        <div>
          <label for="generate-bots-count" class="block text-slate-300 mb-1 font-bold">YARATILADIGAN BOTLAR SONI (1 - 100):</label>
          <input
            id="generate-bots-count"
            type="number"
            min="1"
            max="100"
            bind:value={generateBotsCount}
            class="w-full px-3 py-2 bg-cyber-void border border-slate-700 rounded-lg text-slate-100 font-bold"
          />
          <div class="flex gap-1.5 mt-1.5">
            {#each [5, 10, 20, 50] as cnt}
              <button
                type="button"
                on:click={() => generateBotsCount = cnt}
                class="px-2 py-0.5 rounded bg-slate-800 text-slate-300 text-[10px] font-mono hover:bg-slate-700 cursor-pointer"
              >
                {cnt} ta
              </button>
            {/each}
          </div>
        </div>

        <div class="grid grid-cols-2 gap-3">
          <div>
            <label for="min-coins-input" class="block text-slate-300 mb-1">MIN TANGA:</label>
            <input
              id="min-coins-input"
              type="number"
              min="0"
              step="1000"
              bind:value={generateBotsMinCoins}
              class="w-full px-3 py-2 bg-cyber-void border border-slate-700 rounded-lg text-slate-100 font-bold"
            />
          </div>
          <div>
            <label for="max-coins-input" class="block text-slate-300 mb-1">MAX TANGA:</label>
            <input
              id="max-coins-input"
              type="number"
              min="0"
              step="1000"
              bind:value={generateBotsMaxCoins}
              class="w-full px-3 py-2 bg-cyber-void border border-slate-700 rounded-lg text-slate-100 font-bold"
            />
          </div>
        </div>

        <div>
          <span class="text-[10px] text-slate-500 block mb-1">Taqsimot shablonlari:</span>
          <div class="grid grid-cols-3 gap-1.5">
            <button
              type="button"
              on:click={() => { generateBotsMinCoins = 1000; generateBotsMaxCoins = 15000; }}
              class="p-1.5 rounded bg-slate-800 hover:bg-slate-700 text-[10px] text-slate-300 text-center font-mono cursor-pointer border border-slate-700"
            >
              Past (1k - 15k)
            </button>
            <button
              type="button"
              on:click={() => { generateBotsMinCoins = 15000; generateBotsMaxCoins = 60000; }}
              class="p-1.5 rounded bg-slate-800 hover:bg-slate-700 text-[10px] text-slate-300 text-center font-mono cursor-pointer border border-slate-700"
            >
              O'rta (15k - 60k)
            </button>
            <button
              type="button"
              on:click={() => { generateBotsMinCoins = 60000; generateBotsMaxCoins = 250000; }}
              class="p-1.5 rounded bg-slate-800 hover:bg-slate-700 text-[10px] text-slate-300 text-center font-mono cursor-pointer border border-slate-700"
            >
              Yuqori (60k - 250k)
            </button>
          </div>
        </div>
      </div>

      <div class="flex justify-end gap-2 pt-3 border-t border-slate-800">
        <button
          type="button"
          on:click={() => showGenerateBotsModal = false}
          class="px-4 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs font-mono cursor-pointer"
        >
          Bekor Qilish
        </button>
        <button
          type="button"
          on:click={handleGenerateBots}
          disabled={isGeneratingBots}
          class="px-5 py-2 rounded-xl bg-gradient-to-r from-purple-600 to-indigo-600 hover:from-purple-500 hover:to-indigo-500 text-white font-headline font-bold text-xs flex items-center gap-1.5 shadow-[0_0_15px_rgba(147,51,234,0.4)] cursor-pointer disabled:opacity-50"
        >
          <AdminIcon name="bot" size={15} color="#fff" />
          <span>{isGeneratingBots ? 'Generatsiya qilinmoqda...' : 'Botlarni Yaratish'}</span>
        </button>
      </div>
    </div>
  </div>
{/if}

<!-- Ommaviy Airdrop Modali -->
{#if showAirdropModal}
  <div class="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm">
    <div class="w-full max-w-md bg-cyber-bunker border border-amber-500/50 rounded-2xl p-6 space-y-4 shadow-neon-amber animate-fadeIn">
      <div class="flex items-center justify-between border-b border-slate-800 pb-3">
        <h3 class="font-headline font-bold text-sm text-slate-100 flex items-center gap-2">
          <span class="text-amber-400 text-base">🎁</span>
          <span>OMMAVIY TANGA AIRDROPI</span>
        </h3>
        <button
          type="button"
          on:click={() => showAirdropModal = false}
          class="text-slate-400 hover:text-white p-1 rounded-lg hover:bg-slate-800 cursor-pointer"
          aria-label="Yopish"
        >
          <AdminIcon name="close" size={18} />
        </button>
      </div>

      <div class="p-3 rounded-xl bg-amber-500/10 border border-amber-500/30 text-amber-200 text-xs font-mono leading-relaxed">
        ⚠️ Tanlangan auditoriyadagi barcha foydalanuvchilar hisobiga bir vaqtning o'zida ko'rsatilgan miqdorda FX Coins qo'shiladi.
      </div>

      <div class="space-y-3 font-mono text-xs">
        <div>
          <label for="airdrop-amount-input" class="block text-slate-300 mb-1 font-bold">HAR BIR O'YINCHIGA TANGA (FXC):</label>
          <input
            id="airdrop-amount-input"
            type="number"
            min="1"
            step="500"
            bind:value={airdropAmount}
            class="w-full px-3 py-2 bg-cyber-void border border-amber-500/50 rounded-lg text-amber-300 font-headline font-black text-sm"
          />
          <div class="flex flex-wrap gap-1.5 mt-1.5">
            {#each [500, 1000, 2500, 5000, 10000] as amt}
              <button
                type="button"
                on:click={() => airdropAmount = amt}
                class="px-2 py-0.5 rounded bg-slate-800 text-slate-300 text-[10px] font-mono hover:bg-slate-700 cursor-pointer"
              >
                +{amt.toLocaleString()}
              </button>
            {/each}
          </div>
        </div>

        <div>
          <span class="block text-slate-300 mb-1 font-bold">MAQSADLI AUDITORIYA:</span>
          <div class="space-y-1.5">
            <label class="flex items-center gap-2 p-2 rounded-lg bg-cyber-void border border-slate-800 cursor-pointer hover:border-slate-700">
              <input type="radio" bind:group={airdropTarget} value="all" class="text-amber-400" />
              <span>🌐 Barchaga (Haqiqiy o'yinchilar + Ghost botlar)</span>
            </label>
            <label class="flex items-center gap-2 p-2 rounded-lg bg-cyber-void border border-slate-800 cursor-pointer hover:border-slate-700">
              <input type="radio" bind:group={airdropTarget} value="real_only" class="text-amber-400" />
              <span>👤 Faqat Haqiqiy o'yinchilarga (Real Telegram hisoblar)</span>
            </label>
            <label class="flex items-center gap-2 p-2 rounded-lg bg-cyber-void border border-slate-800 cursor-pointer hover:border-slate-700">
              <input type="radio" bind:group={airdropTarget} value="bots_only" class="text-amber-400" />
              <span>🤖 Faqat Ghost botlarga</span>
            </label>
          </div>
        </div>

        <div>
          <label for="airdrop-reason-input" class="block text-slate-300 mb-1">Airdrop Sababi / Kampaniya Nomi:</label>
          <input
            id="airdrop-reason-input"
            type="text"
            bind:value={airdropReason}
            class="w-full px-3 py-2 bg-cyber-void border border-slate-700 rounded-lg text-slate-200"
          />
        </div>
      </div>

      <div class="flex justify-end gap-2 pt-3 border-t border-slate-800">
        <button
          type="button"
          on:click={() => showAirdropModal = false}
          class="px-4 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs font-mono cursor-pointer"
        >
          Bekor Qilish
        </button>
        <button
          type="button"
          on:click={handleBulkAirdrop}
          disabled={isSubmittingAirdrop}
          class="px-5 py-2 rounded-xl bg-gradient-to-r from-amber-500 to-yellow-500 hover:from-amber-400 hover:to-yellow-400 text-black font-headline font-black text-xs shadow-neon-amber cursor-pointer disabled:opacity-50"
        >
          {isSubmittingAirdrop ? 'Tarqatilmoqda...' : '🎁 Airdropni Boshlash'}
        </button>
      </div>
    </div>
  </div>
{/if}

<!-- Create / Edit B2B Task Modal -->
{#if isTaskModalOpen}
  <div class="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm overflow-y-auto">
    <div class="w-full max-w-xl bg-cyber-bunker border border-emerald-500/40 rounded-xl p-6 space-y-4 my-8 shadow-2xl">
      <div class="flex items-center justify-between border-b border-slate-800 pb-3">
        <h3 class="font-headline font-bold text-sm text-slate-100 flex items-center gap-2">
          <AdminIcon name="target" size={18} color="#10b981" />
          {editingTaskId ? `HOMIYLIK VAZIFASINI TAHRIRLASH (#${editingTaskId})` : "YANGI B2B HOMIYLIK VAZIFASI QO'SHISH"}
        </h3>
        <button type="button" on:click={closeTaskModal} class="text-slate-400 hover:text-white" aria-label="Yopish">
          <AdminIcon name="close" size={18} />
        </button>
      </div>

      <div class="space-y-3 font-mono text-xs max-h-[70vh] overflow-y-auto pr-1">
        <!-- Title -->
        <div>
          <label for="task-form-title" class="block text-slate-300 mb-1 font-bold">VAZIFA NOMI *</label>
          <input
            id="task-form-title"
            type="text"
            bind:value={taskFormData.title}
            placeholder="Masalan: Apex Energy Instagram profiliga obuna bo'ling"
            class="w-full px-3 py-2 bg-cyber-void border border-slate-700 rounded-lg text-slate-100 font-bold focus:border-emerald-400 focus:outline-none"
          />
        </div>

        <!-- Description -->
        <div>
          <label for="task-form-desc" class="block text-slate-300 mb-1">TAVSIF / KO'RSATMA</label>
          <input
            id="task-form-desc"
            type="text"
            bind:value={taskFormData.description}
            placeholder="Profilga kiring, obuna bo'ling va skrinshot yuklang"
            class="w-full px-3 py-2 bg-cyber-void border border-slate-700 rounded-lg text-slate-200 focus:border-emerald-400 focus:outline-none"
          />
        </div>

        <!-- Sponsor & Platform (2 cols) -->
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div>
            <label for="task-form-sponsor" class="block text-slate-300 mb-1">HOMIY / BREND NOMI</label>
            <input
              id="task-form-sponsor"
              type="text"
              bind:value={taskFormData.sponsor_name}
              placeholder="Masalan: Apex Energy"
              class="w-full px-3 py-2 bg-cyber-void border border-slate-700 rounded-lg text-amber-300 font-bold focus:border-emerald-400 focus:outline-none"
            />
          </div>

          <div>
            <label for="task-form-platform" class="block text-slate-300 mb-1 font-bold">PLATFORMA</label>
            <select
              id="task-form-platform"
              bind:value={taskFormData.task_type}
              on:change={handlePlatformChange}
              class="w-full px-3 py-2 bg-cyber-void border border-slate-700 rounded-lg text-slate-200 focus:border-emerald-400 focus:outline-none"
            >
              <option value="instagram">📸 Instagram</option>
              <option value="tiktok">🎵 TikTok</option>
              <option value="telegram">✈️ Telegram</option>
              <option value="youtube">▶️ YouTube</option>
              <option value="partner">🤝 Hamkor</option>
            </select>
          </div>
        </div>

        <!-- Action Type & Target Identifier (2 cols) -->
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div>
            <label for="task-form-action" class="block text-slate-300 mb-1 font-bold">AMAL TURI (ACTION TYPE)</label>
            <select
              id="task-form-action"
              bind:value={taskFormData.action_type}
              class="w-full px-3 py-2 bg-cyber-void border border-slate-700 rounded-lg text-cyan-300 font-bold focus:border-emerald-400 focus:outline-none"
            >
              {#if taskFormData.task_type === 'telegram'}
                <option value="channel_join">📢 Kanalga A'zo Bo'lish</option>
              {:else if taskFormData.task_type === 'youtube'}
                <option value="video_watch">⏱️ Videoni Tomosha Qilish</option>
                <option value="account_follow">👤 Kanalga Obuna Bo'lish (AI Skrinshot)</option>
                <option value="post_like">❤️ Videoga Like Bosish (AI Skrinshot)</option>
              {:else if taskFormData.task_type === 'instagram'}
                <option value="account_follow">👤 Profilga Obuna Bo'lish (AI Skrinshot)</option>
                <option value="post_like">❤️ Post / Reels'ga Like Bosish</option>
                <option value="video_watch">⏱️ Reels / Video Ko'rish</option>
              {:else if taskFormData.task_type === 'tiktok'}
                <option value="account_follow">👤 Profilga Obuna Bo'lish (AI Skrinshot)</option>
                <option value="post_like">❤️ Videoga Like Bosish (AI Skrinshot)</option>
                <option value="video_watch">⏱️ Videoni Ko'rish</option>
              {:else}
                <option value="partner_visit">🤝 Sayt / Ilovaga Kirish</option>
              {/if}
            </select>
          </div>

          <div>
            <label for="task-form-identifier" class="block text-slate-300 mb-1 font-bold">NISHON IDENTIFIKATORI</label>
            <input
              id="task-form-identifier"
              type="text"
              bind:value={taskFormData.target_identifier}
              placeholder={targetIdPlaceholder}
              class="w-full px-3 py-2 bg-cyber-void border border-slate-700 rounded-lg text-slate-200 focus:border-emerald-400 focus:outline-none font-mono"
            />
            {#if isTelegramTask}
              <span class="text-[10px] text-amber-400 block mt-0.5">⚠️ Bot kanalga admin bo'lishi shart!</span>
            {/if}
          </div>
        </div>

        <!-- Target URL -->
        <div>
          <label for="task-form-url" class="block text-slate-300 mb-1 font-bold">NISHON URL MANZILI *</label>
          <input
            id="task-form-url"
            type="url"
            bind:value={taskFormData.target_url}
            placeholder={targetUrlPlaceholder}
            class="w-full px-3 py-2 bg-cyber-void border border-slate-700 rounded-lg text-slate-100 focus:border-emerald-400 focus:outline-none font-mono"
          />
        </div>

        <!-- Status & Target Limit & Auto-switch Queue (3 cols) -->
        <div class="grid grid-cols-1 sm:grid-cols-3 gap-3 p-3 rounded-lg bg-cyber-void/80 border border-slate-800">
          <div>
            <label for="task-form-status" class="block text-emerald-400 mb-1 font-bold">STATUS</label>
            <select
              id="task-form-status"
              bind:value={taskFormData.status}
              class="w-full px-3 py-2 bg-cyber-bunker border border-slate-700 rounded-lg text-emerald-300 font-bold focus:border-emerald-400 focus:outline-none"
            >
              <option value="active">🟢 Faol (Parallel ishlaydi)</option>
              <option value="queued">🟡 Navbatda (Kutishda)</option>
              <option value="paused">⏸️ Pauzada</option>
            </select>
            <span class="text-[10px] text-slate-500">Ilovada ko'rinish holati</span>
          </div>

          <div>
            <label for="task-form-limit" class="block text-amber-300 mb-1 font-bold">BUYURTMA LIMITI (KVOTA)</label>
            <input
              id="task-form-limit"
              type="number"
              min="0"
              step="10"
              bind:value={taskFormData.target_limit}
              placeholder="Masalan: 1000 (0 = cheksiz)"
              class="w-full px-3 py-2 bg-cyber-bunker border border-slate-700 rounded-lg text-amber-300 font-bold focus:border-emerald-400 focus:outline-none"
            />
            <span class="text-[10px] text-slate-500">Limit to'lgach yangi odamga ko'rinmaydi</span>
          </div>

          <div>
            <label for="task-form-queue" class="block text-slate-300 mb-1 font-bold">KO'RSATISH TARTIBI</label>
            <input
              id="task-form-queue"
              type="number"
              min="1"
              bind:value={taskFormData.queue_order}
              class="w-full px-3 py-2 bg-cyber-bunker border border-slate-700 rounded-lg text-slate-200 font-bold focus:border-emerald-400 focus:outline-none"
            />
            <span class="text-[10px] text-slate-500">Ilovadagi o'rni (1, 2, 3...)</span>
          </div>
        </div>

        <!-- Auto-switch checkbox -->
        <div class="flex items-center gap-2 p-2 rounded-lg bg-emerald-500/10 border border-emerald-500/20">
          <input
            id="is-auto-switch-toggle"
            type="checkbox"
            bind:checked={taskFormData.is_auto_switch}
            class="w-4 h-4 rounded text-emerald-500 bg-cyber-void border-slate-700 focus:ring-0"
          />
          <label for="is-auto-switch-toggle" class="text-xs text-emerald-300 font-bold cursor-pointer">
            Limit to'lganda navbatdagi kutayotgan vazifani avtomatik faollashtirish (Auto-Switch)
          </label>
        </div>

        <!-- Rewards & Timers (Dynamic Columns) -->
        <div class="grid grid-cols-2 {showWatchSeconds && showAntiBotTimer ? 'sm:grid-cols-4' : (showWatchSeconds || showAntiBotTimer ? 'sm:grid-cols-3' : 'sm:grid-cols-2')} gap-2 p-3 bg-cyber-void/50 rounded-lg border border-slate-800/80">
          <div>
            <label for="task-form-coins" class="block text-slate-400 mb-1 text-[11px] font-bold">FX COINS</label>
            <input
              id="task-form-coins"
              type="number"
              min="0"
              step="50"
              bind:value={taskFormData.reward_coins}
              class="w-full px-2 py-1.5 bg-cyber-void border border-slate-700 rounded text-amber-300 font-bold text-center"
            />
          </div>

          <div>
            <label for="task-form-spins" class="block text-slate-400 mb-1 text-[11px] font-bold">SPIN CHIPTA</label>
            <input
              id="task-form-spins"
              type="number"
              min="0"
              bind:value={taskFormData.reward_spin_tickets}
              class="w-full px-2 py-1.5 bg-cyber-void border border-slate-700 rounded text-cyan-300 font-bold text-center"
            />
          </div>

          {#if showAntiBotTimer}
            <div>
              <label for="task-form-timer" class="block text-slate-400 mb-1 text-[11px] font-bold">
                ANTI-BOT TAYMER (SEK)
              </label>
              <input
                id="task-form-timer"
                type="number"
                min="0"
                step="5"
                bind:value={taskFormData.timer_seconds}
                class="w-full px-2 py-1.5 bg-cyber-void border border-slate-700 rounded text-slate-200 font-bold text-center"
              />
              <span class="text-[9px] text-slate-500 block text-center mt-0.5">Ixtiyoriy (standart: 15s)</span>
            </div>
          {/if}

          {#if showWatchSeconds}
            <div>
              <label for="task-form-watch" class="block text-slate-400 mb-1 text-[11px] font-bold">
                TOMOSHA VAQTI (SEK)
              </label>
              <input
                id="task-form-watch"
                type="number"
                min="5"
                step="5"
                bind:value={taskFormData.required_watch_seconds}
                class="w-full px-2 py-1.5 bg-cyber-void border border-slate-700 rounded text-amber-400 font-bold text-center"
              />
              <span class="text-[9px] text-slate-500 block text-center mt-0.5">Majburiy video ko'rish</span>
            </div>
          {/if}
        </div>
      </div>

      <div class="flex justify-end gap-2 pt-3 border-t border-slate-800">
        <button type="button"
          on:click={closeTaskModal}
          class="px-4 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs font-mono"
        >
          Bekor Qilish
        </button>
        <button type="button"
          on:click={handleSaveTask}
          disabled={isSavingTask}
          class="px-5 py-2 rounded-lg bg-gradient-to-r from-emerald-400 via-teal-400 to-cyan-500 hover:from-emerald-300 hover:to-cyan-400 text-black font-headline font-black text-xs shadow-neon-emerald transition-all active:scale-95"
        >
          {#if isSavingTask}
            Saqlanmoqda...
          {:else}
            {editingTaskId ? "O'zgarishlarni Saqlash" : "Vazifani Joylashtirish"}
          {/if}
        </button>
      </div>
    </div>
  
    <!-- Floating Cyberpunk Context Menu on Right-Click -->
    {#if contextMenu.visible}
      <button 
        type="button"
        class="fixed inset-0 z-[999] bg-transparent cursor-default border-none w-full h-full"
        on:click|stopPropagation={closeContextMenu}
        on:contextmenu|preventDefault|stopPropagation={closeContextMenu}
        aria-label="Close Context Menu"
      ></button>

      <div 
        id="cyber-context-menu"
        class="fixed z-[1000] w-48 rounded-xl bg-slate-900/98 border border-purple-500/50 shadow-[0_10px_30px_rgba(0,0,0,0.85),0_0_15px_rgba(192,132,252,0.25)] p-1.5 backdrop-blur-xl animate-fadeIn font-mono text-xs select-none"
        style="left: {contextMenu.x}px; top: {contextMenu.y}px;"
      >
        <div class="px-2.5 py-1 text-[10px] font-bold text-purple-400/80 border-b border-slate-800 flex items-center justify-between mb-1">
          <span>AMALLAR</span>
          <span class="text-[9px] text-slate-500">CLIPBOARD</span>
        </div>

        <button
          type="button"
          on:click|stopPropagation={handlePasteContext}
          class="w-full px-2.5 py-2 rounded-lg text-left text-slate-100 hover:text-white hover:bg-purple-600/25 flex items-center gap-2 transition-colors cursor-pointer group"
        >
          <span class="text-sm">📋</span>
          <span class="font-bold flex-1">Joylash (Paste)</span>
          <span class="text-[9px] text-slate-500 group-hover:text-purple-300">Ctrl+V</span>
        </button>

        <button
          type="button"
          on:click|stopPropagation={handleCopyContext}
          class="w-full px-2.5 py-2 rounded-lg text-left text-slate-100 hover:text-white hover:bg-purple-600/25 flex items-center gap-2 transition-colors cursor-pointer group"
        >
          <span class="text-sm">📄</span>
          <span class="font-bold flex-1">Nusxalash (Copy)</span>
          <span class="text-[9px] text-slate-500 group-hover:text-purple-300">Ctrl+C</span>
        </button>

        <button
          type="button"
          on:click|stopPropagation={handleCutContext}
          class="w-full px-2.5 py-2 rounded-lg text-left text-slate-100 hover:text-white hover:bg-purple-600/25 flex items-center gap-2 transition-colors cursor-pointer group"
        >
          <span class="text-sm">✂️</span>
          <span class="font-bold flex-1">Kesib olish (Cut)</span>
          <span class="text-[9px] text-slate-500 group-hover:text-purple-300">Ctrl+X</span>
        </button>

        <div class="border-t border-slate-800 my-1"></div>

        <button
          type="button"
          on:click|stopPropagation={handleClearContext}
          class="w-full px-2.5 py-1.5 rounded-lg text-left text-rose-400 hover:text-rose-300 hover:bg-rose-500/20 flex items-center gap-2 transition-colors cursor-pointer"
        >
          <span class="text-sm">🧹</span>
          <span>Tozalash</span>
        </button>
      </div>
    {/if}

    <!-- Fulfill Delivery Modal (Midasbuy Cheki kiritish) -->
    {#if selectedDeliveryForFulfill}
      <div class="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm animate-fade-in">
        <div class="w-full max-w-md bg-cyber-bunker border border-emerald-500/50 p-6 rounded-2xl shadow-[0_0_40px_rgba(16,185,129,0.2)] space-y-4">
          <div class="flex items-center justify-between pb-3 border-b border-slate-800">
            <div class="flex items-center gap-2">
              <div class="w-8 h-8 rounded-lg bg-emerald-500/20 flex items-center justify-center text-emerald-400">
                <AdminIcon name="verified" size={18} />
              </div>
              <h3 class="text-sm font-headline font-bold text-white uppercase tracking-wider">
                Sovrin Yetkazilishini Tasdiqlash
              </h3>
            </div>
            <button
              type="button"
              on:click={() => selectedDeliveryForFulfill = null}
              class="text-slate-400 hover:text-white cursor-pointer"
            >
              <AdminIcon name="close" size={18} />
            </button>
          </div>

          <div class="space-y-2 text-xs font-mono text-slate-300">
            <div class="p-3 bg-slate-950/80 rounded-xl border border-slate-800 space-y-1.5">
              <div class="flex justify-between">
                <span class="text-slate-500">Sovrin:</span>
                <strong class="text-amber-300 font-bold">{selectedDeliveryForFulfill.title}</strong>
              </div>
              <div class="flex justify-between">
                <span class="text-slate-500">O'yinchi IGN:</span>
                <span class="text-white font-bold">{selectedDeliveryForFulfill.user?.in_game_name || selectedDeliveryForFulfill.user?.username || 'Nomalum'}</span>
              </div>
              <div class="flex justify-between items-center">
                <span class="text-slate-500">PUBG ID:</span>
                <div class="flex items-center gap-1.5">
                  <b class="text-amber-400 font-mono text-sm">{selectedDeliveryForFulfill.user?.pubg_id || 'Kiritilmagan'}</b>
                  {#if selectedDeliveryForFulfill.user?.pubg_id}
                    <button
                      type="button"
                      on:click={() => copyPubgId(selectedDeliveryForFulfill.user.pubg_id, 'modal')}
                      class="px-1.5 py-0.5 rounded bg-slate-800 text-[10px] text-slate-300 hover:text-white cursor-pointer"
                    >
                      Nusxalash
                    </button>
                  {/if}
                </div>
              </div>
              <div class="flex justify-between">
                <span class="text-slate-500">Vaucher Kodi:</span>
                <span class="text-slate-300">{selectedDeliveryForFulfill.voucher_code || '—'}</span>
              </div>
            </div>

            <div>
              <label for="midasbuyReceiptInput" class="block text-[11px] font-headline font-bold text-slate-300 mb-1">
                Midasbuy Tranzaksiya / Chek Raqami (ixtiyoriy):
              </label>
              <input
                id="midasbuyReceiptInput"
                type="text"
                bind:value={deliveryMidasbuyReceipt}
                placeholder="Masalan: Order #MB982312 yoki Payme cheki"
                class="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-xs font-mono text-white placeholder-slate-600 focus:border-emerald-400 focus:outline-none"
              />
            </div>
          </div>

          <div class="flex items-center justify-end gap-2 pt-2 border-t border-slate-800">
            <button
              type="button"
              on:click={() => selectedDeliveryForFulfill = null}
              class="px-4 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs font-headline font-bold cursor-pointer"
            >
              Bekor qilish
            </button>
            <button
              type="button"
              on:click={confirmDeliveryFulfillment}
              disabled={isSubmittingDelivery}
              class="px-4 py-2 rounded-lg bg-emerald-500 hover:bg-emerald-400 text-slate-950 text-xs font-headline font-bold flex items-center gap-1.5 cursor-pointer shadow-[0_0_15px_rgba(16,185,129,0.4)] disabled:opacity-50"
            >
              <AdminIcon name="check" size={16} color="#000" />
              <span>{isSubmittingDelivery ? 'Saqlanmoqda...' : 'Yetkazildi deb Tasdiqlash'}</span>
            </button>
          </div>
        </div>
      </div>
    {/if}

    <!-- Toast Notification for Clipboard feedback -->
    {#if pasteToast}
      <div class="fixed bottom-6 right-6 z-[1001] px-4 py-2.5 rounded-xl bg-purple-950/95 border border-purple-400 text-purple-200 text-xs font-mono shadow-2xl flex items-center gap-2 animate-fadeIn pointer-events-none">
        <span>{pasteToast}</span>
      </div>
    {/if}
  </div>
{/if}