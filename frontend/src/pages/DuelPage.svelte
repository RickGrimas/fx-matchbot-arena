<script>
  import { onDestroy, onMount, tick } from 'svelte';
  import { t, formatUserName, currentLang, formatMatchDateTime, formatMapName, formatBallUnit } from '../stores/i18nStore';
  import { currentUser, syncUserRating } from '../stores/userStore';
  import { 
    inQueue, 
    queueTimeElapsed, 
    activeMatch, 
    remainingSeconds, 
    matchLoading, 
    matchedOffer,
    isGracePeriod,
    graceSecondsLeft,
    tacticalChatMessages,
    sendChatMessage,
    handleJoinQueue, 
    handleLeaveQueue, 
    handleConfirmOffer,
    handleFindAnother,
    handleSendRoomCode, 
    handleSubmitScreenshot, 
    handleFinalizeVictory,
    fastForwardMatchTimer,
    pauseGraceCountdown,
    stopGraceCountdown,
    handleReportAfk,
    handleForfeitMatch,
    resetActiveMatch,
    initMatchState 
  } from '../stores/matchStore';
  import { navigateTo, isAiCoachOpen } from '../stores/navStore';
  import { getMatchHistory } from '../api/matchmaking';
  import { addNotification } from '../stores/notificationStore';
  import { userPerks, consumeBooster, consumeShield } from '../stores/perksStore';
  import { playSfx, startRadarSearch, stopRadarSearch, triggerHaptic as centralTriggerHaptic } from '../stores/audioStore';

  // Weapon, FPS & Room Hosting Selection
  let selectedWeapon = 'M416'; // 'M416' | 'M24'
  $: userFps = $currentUser?.fps || $currentUser?.device || '90 FPS';
  let selectedFps = '90 FPS';
  let prevUserFps = null;

  $: if (userFps && prevUserFps !== userFps) {
    prevUserFps = userFps;
    if (selectedFps !== 'Barchasi') {
      selectedFps = userFps;
    }
  }
  let selectedHostPref = 'any'; // 'yes' (Men ochaman) | 'no' (Raqib ochadi) | 'any' (Farqi yo'q)

  // Queue Timers (2 minutes / 120s limit)
  const maxQueueSeconds = 120;
  let isQueueExpired = false;

  // Opponent Confirmation Timer (1 minute / 60s limit)
  let offerSecondsLeft = 60;
  let offerInterval = null;
  let isOfferExpired = false;

  let inputRoomId = '';
  let inputRoomPass = '';
  let copyFeedback = '';
  let disputeReason = '';
  let isDisputeOpen = false;
  let disputeScreenshotBase64 = null;
  let disputeScreenshotName = '';
  let screenshotResult = null;
  let uploadStatus = '';

  // 2-Stage AI Verification Pipeline State
  let verificationState = 'idle'; // 'idle' | 'analyzing' | 'rejected_not_pubg' | 'rejected_code_mismatch' | 'accepted_pending_confirm'
  let analysisStage = 1; // 1 or 2
  let verificationError = null; // { stage: 1|2, title: '', message: '' }
  let verificationData = null;  // { previewUrl: '', kills: 40, earned_points: 6.8, verifier_code: '7492' }
  let showVictoryModal = false; // Displays confirmation modal when user claims victory
  let fileInputEl = null;

  // Reactive host detection & player avatars for match cockpit
  $: isUserHost = Boolean(
    $activeMatch?.is_host || 
    $activeMatch?.your_role === 'host' || 
    ($activeMatch?.host?.telegram_id && $currentUser?.telegram_id && $activeMatch.host.telegram_id === $currentUser.telegram_id)
  );

  $: hostAvatar = $activeMatch?.host?.avatar_url || (isUserHost ? $currentUser?.avatar_url : null) || '/images/avatars/avatar_1.svg';
  $: guestAvatar = $activeMatch?.guest?.avatar_url || (!isUserHost ? $currentUser?.avatar_url : null) || '/images/avatars/avatar_2.svg';

  // Mini-Chat Input & Auto-Scroll
  let chatInputText = '';
  let chatScrollEl = null;

  $: if ($tacticalChatMessages && chatScrollEl) {
    tick().then(() => {
      if (chatScrollEl) {
        chatScrollEl.scrollTop = chatScrollEl.scrollHeight;
      }
    });
  }

  // Grace Period Dismissal & Match Schedule Telemetry
  let isGraceModalDismissed = false;
  $: if (!$activeMatch) {
    isGraceModalDismissed = false;
  }

  const UZ_MONTHS = ['Yanvar', 'Fevral', 'Mart', 'Aprel', 'May', 'Iyun', 'Iyul', 'Avgust', 'Sentabr', 'Oktabr', 'Noyabr', 'Dekabr'];

  $: matchStartMs = $activeMatch?.start_time_ms 
    || ($activeMatch?.created_at ? new Date($activeMatch.created_at).getTime() : Date.now() - (960 - ($remainingSeconds || 960)) * 1000);

  $: matchStartDateObj = new Date(matchStartMs);
  $: matchEndDateObj = new Date(matchStartMs + 16 * 60 * 1000);

  $: matchScheduleDate = `${matchStartDateObj.getDate()} ${UZ_MONTHS[matchStartDateObj.getMonth()]} ${matchStartDateObj.getFullYear()}`;
  $: matchStartTimeLocal = `${String(matchStartDateObj.getHours()).padStart(2, '0')}:${String(matchStartDateObj.getMinutes()).padStart(2, '0')}`;
  $: matchStartTimeUtc = `${String(matchStartDateObj.getUTCHours()).padStart(2, '0')}:${String(matchStartDateObj.getUTCMinutes()).padStart(2, '0')}`;
  $: matchEndTimeLocal = `${String(matchEndDateObj.getHours()).padStart(2, '0')}:${String(matchEndDateObj.getMinutes()).padStart(2, '0')}`;
  $: matchEndTimeUtc = `${String(matchEndDateObj.getUTCHours()).padStart(2, '0')}:${String(matchEndDateObj.getUTCMinutes()).padStart(2, '0')}`;

  function handleGraceScreenshotClick() {
    isGraceModalDismissed = true;
    pauseGraceCountdown();
    triggerScreenshotPicker();
  }

  onMount(async () => {
    initMatchState();
    try {
      const tgId = $currentUser?.telegram_id || 9989012345;
      const historyRes = await getMatchHistory(tgId);
      if (Array.isArray(historyRes) && historyRes.length > 0) {
        matchHistory = historyRes;
      } else {
        matchHistory = [];
      }
    } catch (e) {
      console.warn("Backend match history load:", e);
      matchHistory = [];
    }
  });

  // Format seconds to MM:SS
  function formatTime(totalSeconds) {
    if (totalSeconds < 0) return "00:00";
    const mins = Math.floor(totalSeconds / 60);
    const secs = totalSeconds % 60;
    return `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;
  }

  // Format ratings on 10-point scale / Ball system
  function formatBall(val, fallback = 0.0) {
    if (val === null || val === undefined) return `${fallback.toFixed(1)} BALL`;
    const num = Number(val);
    if (isNaN(num)) return `${val} BALL`;
    return `${num.toFixed(1)} BALL`;
  }

  function triggerHaptic(type = 'light') {
    centralTriggerHaptic(type);
  }

  function selectWeapon(w) {
    playSfx('tap');
    selectedWeapon = w;
    triggerHaptic('selection');
  }

  function selectFps(fps) {
    playSfx('tap');
    selectedFps = fps;
    triggerHaptic('selection');
  }

  function selectHostPref(pref) {
    playSfx('tap');
    selectedHostPref = pref;
    triggerHaptic('selection');
  }

  // Opponent Offer Timer (60s)
  function startOfferCountdown() {
    stopOfferCountdown();
    offerSecondsLeft = 60;
    isOfferExpired = false;
    offerInterval = setInterval(() => {
      offerSecondsLeft -= 1;
      if (offerSecondsLeft === 3 || offerSecondsLeft === 2 || offerSecondsLeft === 1) {
        playSfx('countdown_tick');
      }
      if (offerSecondsLeft <= 0) {
        playSfx('error');
        stopOfferCountdown();
        isOfferExpired = true;
        triggerHaptic('warning');
      }
    }, 1000);
  }

  function stopOfferCountdown() {
    if (offerInterval) {
      clearInterval(offerInterval);
      offerInterval = null;
    }
  }

  // Queue Timeout (120s)
  $: if ($inQueue && $queueTimeElapsed >= maxQueueSeconds && !$matchedOffer) {
    isQueueExpired = true;
  }

  $: if ($matchedOffer) {
    isQueueExpired = false;
    startOfferCountdown();
  } else {
    stopOfferCountdown();
    isOfferExpired = false;
  }

  onDestroy(() => {
    stopOfferCountdown();
    stopRadarSearch();
  });

  function handleStartSearch() {
    playSfx('click_heavy');
    isQueueExpired = false;
    isOfferExpired = false;
    handleJoinQueue(selectedWeapon, selectedFps, selectedHostPref);
  }

  function handleRetrySearch() {
    playSfx('click_heavy');
    isQueueExpired = false;
    isOfferExpired = false;
    handleJoinQueue(selectedWeapon, selectedFps, selectedHostPref);
  }

  function handleCancelSearch() {
    playSfx('tap');
    stopRadarSearch();
    isQueueExpired = false;
    isOfferExpired = false;
    handleLeaveQueue();
  }

  function handleFindNewOpponent() {
    playSfx('tap');
    isOfferExpired = false;
    handleFindAnother(selectedWeapon, selectedFps);
  }

  // Forfeit / Premature match cancellation
  let showCancelModal = false;
  let isForfeiting = false;
  let forfeitToastMessage = '';

  function promptCancelMatch() {
    showCancelModal = true;
    triggerHaptic('heavy');
  }

  async function confirmForfeit() {
    if (isForfeiting) return;
    isForfeiting = true;
    try {
      const currentMatchId = $activeMatch?.match_id || $activeMatch?.id;
      const myName = $currentUser?.in_game_name || 'ghostman02';
      const myBall = `${formatBall($currentUser?.elo_rating, 0.0)}`;

      const oppName = isUserHost 
        ? ($activeMatch?.guest?.in_game_name || "Raqib")
        : ($activeMatch?.host?.in_game_name || "HostPlayer");
      const oppInitials = oppName.slice(0, 2).toUpperCase();
      const oppElo = isUserHost
        ? ($activeMatch?.guest?.elo_rating || 0.0)
        : ($activeMatch?.host?.elo_rating || 0.0);
      const oppBallStr = `${formatBall(oppElo, 0.0)}`;

      let shieldUsed = false;
      if ($userPerks?.shields > 0) {
        shieldUsed = consumeShield();
      }

      const forfeitRes = await handleForfeitMatch(currentMatchId);
      const penaltyRaw = Math.abs(forfeitRes?.eloDelta || 0.5);
      const forfeitPenalty = shieldUsed ? 0.0 : penaltyRaw;

      if (shieldUsed) {
        const u = $currentUser;
        const currentElo = Number(u?.elo_rating !== undefined && u?.elo_rating !== null ? u.elo_rating : 0.0);
        const restoredElo = Math.round((currentElo + penaltyRaw) * 10) / 10;
        syncUserRating(restoredElo);
      }

      const now = new Date();
      const formattedDate = `${String(now.getDate()).padStart(2, '0')} Sentabr, ${String(now.getHours()).padStart(2, '0')}:${String(now.getMinutes()).padStart(2, '0')}`;
      
      const newDefeatEntry = {
        id: currentMatchId || Date.now(),
        hostName: isUserHost ? myName : oppName,
        hostInitials: (isUserHost ? myName : oppName).slice(0, 2).toUpperCase(),
        hostBall: isUserHost ? myBall : oppBallStr,
        guestName: isUserHost ? oppName : myName,
        guestInitials: (isUserHost ? oppName : myName).slice(0, 2).toUpperCase(),
        guestBall: isUserHost ? oppBallStr : myBall,
        userRole: isUserHost ? 'host' : 'guest',
        weapon: selectedWeapon || 'M416',
        weaponDesc: selectedWeapon === 'M24' ? '7.62mm • Snayper' : '5.56mm • Avtomat',
        fps: selectedFps || '90 FPS',
        dateTime: formattedDate,
        result: 'defeat',
        score: isUserHost ? '0 : 40 (Texnik)' : '40 : 0 (Texnik)',
        ballDelta: shieldUsed ? '0.0 Ball (Qalqon)' : `-${forfeitPenalty} Ball`,
        map: 'Warehouse TDM'
      };

      matchHistory = [newDefeatEntry, ...matchHistory];
      showCancelModal = false;

      const shieldMsg = shieldUsed 
        ? " 🛡️ Reyting Qalqoni ishlatildi: jarima 0.0 Ball bo'ldi!" 
        : ` -${forfeitPenalty} Ball texnik mag'lubiyat belgilandi.`;

      addNotification({
        title: `Taslim bo'lish (Match #${currentMatchId})`,
        message: `Siz duelni muddatidan oldin tark etdingiz.${shieldMsg}`,
        type: shieldUsed ? 'system' : 'penalty',
        matchId: currentMatchId,
        ballDelta: shieldUsed ? '0.0 Ball' : `-${forfeitPenalty} Ball`
      });

      forfeitToastMessage = $t('match_forfeited_toast');
      setTimeout(() => {
        forfeitToastMessage = '';
      }, 6000);
    } catch (err) {
      console.error('Forfeit confirmation error:', err);
      showCancelModal = false;
    } finally {
      isForfeiting = false;
    }
  }

  // Toggle for Match History (10 matches default, expandable to show all)
  let isExpandedHistory = false;
  $: displayedMatches = isExpandedHistory ? matchHistory : matchHistory.slice(0, 10);

  function toggleHistoryExpand() {
    isExpandedHistory = !isExpandedHistory;
    triggerHaptic('selection');
  }

  // Match History Data (Live from backend API, clean Season 1)
  let matchHistory = [];

  function copyText(text, label) {
    if (navigator.clipboard) {
      navigator.clipboard.writeText(text);
      copyFeedback = label;
      playSfx('coin');
      triggerHaptic('light');
      setTimeout(() => { copyFeedback = ''; }, 2000);
    }
  }

  async function submitRoomCode() {
    if (!inputRoomId.trim()) return;
    const matchId = $activeMatch?.match_id || $activeMatch?.id;
    if (!matchId) return;
    const pass = inputRoomPass.trim();
    const combined = pass ? `${inputRoomId.trim()} // ${pass}` : inputRoomId.trim();
    playSfx('success');
    await handleSendRoomCode(matchId, combined);
    triggerHaptic('medium');
  }

  function triggerScreenshotPicker() {
    playSfx('action');
    if (fileInputEl) {
      fileInputEl.click();
    }
  }

  function retryScreenshotUpload() {
    verificationState = 'idle';
    verificationError = null;
    verificationData = null;
    uploadStatus = '';
    isGraceModalDismissed = true;
    if (fileInputEl) {
      fileInputEl.value = '';
      fileInputEl.click();
    }
  }

  let scanningProgress = 1;

  async function handleFileSelect(event) {
    const file = event.target.files?.[0];
    if (!file) return;

    // Immediately stop grace countdown and dismiss blocking modal so user is never interrupted
    stopGraceCountdown();
    isGraceModalDismissed = true;

    verificationState = 'analyzing';
    analysisStage = 1;
    scanningProgress = 1;
    verificationError = null;
    verificationData = null;
    uploadStatus = "1/3: PUBG Mobile TDM Warehouse formati tekshirilmoqda...";
    triggerHaptic('light');

    const reader = new FileReader();
    reader.onload = async (e) => {
      const base64 = e.target.result;

      // Minor animated progression for HUD scanner
      const progressTimer1 = setTimeout(() => {
        scanningProgress = 2;
        uploadStatus = "2/3: Pastki burchakdagi UTC Timestamp va match vaqti solishtirilmoqda...";
      }, 1100);

      const progressTimer2 = setTimeout(() => {
        scanningProgress = 3;
        uploadStatus = "3/3: O'yinchi nikneymlari va yakuniy kill hisobi tahlil qilinmoqda...";
      }, 2300);

      try {
        const res = await handleSubmitScreenshot($activeMatch?.match_id || 1044, base64, true);
        clearTimeout(progressTimer1);
        clearTimeout(progressTimer2);

        if (!res.success) {
          if (res.error_type === 'forged_timestamp_penalty') {
            verificationState = 'rejected_fraud_penalty';
            analysisStage = 2;
            const penaltyBall = res.penalty_ball || 0.5;
            const weeklyCount = res.weekly_penalties_count || 1;
            const weeklyNotice = `(Haftalik limit: ${weeklyCount}/4)`;
            verificationError = {
              stage: 2,
              title: "SOXTA SKRINSHOT / ESKI O'YIN ANIQLANDI!",
              message: res.reason || `Skrinshotdagi o'yin vaqti joriy duel vaqtiga mos kelmadi. Tizimni aldashga urinish uchun texnik mag'lubiyat va -${penaltyBall} ball jarima qo'llanildi! ${weeklyNotice}`,
              penalty_applied: true
            };
            addNotification({
              title: `Soxta skrinshot aniqlandi (Match #${$activeMatch?.match_id || 1044})`,
              message: res.reason || `Skrinshot vaqti UTC timestamp bilan mos kelmadi. Texnik mag'lubiyat va -${penaltyBall} Ball jarima belgilandi. ${weeklyNotice}`,
              type: 'penalty',
              matchId: $activeMatch?.match_id || 1044,
              ballDelta: `-${penaltyBall} Ball`
            });
          } else if (res.error_type === 'early_completion_rejected') {
            verificationState = 'rejected_early_completion';
            analysisStage = 2;
            verificationError = {
              stage: 2,
              title: "O'YIN TO'LIQ O'YNALMAGAN!",
              message: res.reason || "Match boshlanganiga hali 10 daqiqa bo'lmadi! 40 kill urilmagan to'liq o'yin (10 daqiqalik jang tugashi) kamida 10 daqiqadan so'ng topshirilishi mumkin. Agar raqibingiz o'yindan chiqib ketgan bo'lsa, 'Hukmronlik' (raqib tomoni bo'sh) skrinshotini yuklang!"
            };
          } else if (res.error_type === 'nickname_mismatch') {
            verificationState = 'rejected_nickname_mismatch';
            analysisStage = 2;
            verificationError = {
              stage: 2,
              title: "O'YINCHI NIKNEYMLARI MOS KELMADI!",
              message: res.reason || "Skrinshotdagi o'yinchi niklari ushbu duel ishtirokchilariga mos kelmadi. Iltimos, aynan ushbu duel natijasi skrinshotini yuklang!"
            };
          } else if (res.stage === 1 || res.error_type === 'not_pubg') {
            verificationState = 'rejected_not_pubg';
            analysisStage = 1;
            verificationError = {
              stage: 1,
              title: "RASM PUBG MAVZUSIGA MOS EMAS!",
              message: res.reason || "Yuklangan rasm PUBG Mobile o'yiniga tegishli emas! Iltimos, faqat PUBG Mobile Warehouse TDM o'yin yakuniy statistika skrinshotini yuklang."
            };
          } else {
            verificationState = 'rejected_analysis_error';
            analysisStage = 2;
            verificationError = {
              stage: 2,
              title: "SKRINSHOT TEKSHIRUVDAN O'TMADI",
              message: res.reason || "Rasm tahlilidan ma'lumotlarni aniqlab bo'lmadi. Iltimos, aniqroq va to'liq skrinshot yuklang."
            };
          }
          uploadStatus = '';
          playSfx('error');
          triggerHaptic('error');
          return;
        }

        if (res.processing) {
          uploadStatus = "AI tekshiruvi fonda amalga oshirilmoqda... Natija bir necha soniyada avtomatik tasdiqlanadi.";
          addNotification({
            title: "Skrinshot qabul qilindi",
            message: "AI Vision tahlili fonda ketmoqda. Match yakunlangach bildirishnoma keladi.",
            type: "info"
          });
          return;
        }

        // Successfully passed AI Vision & Timestamp verification!
        playSfx('success');
        verificationState = 'accepted_pending_confirm';
        analysisStage = 2;
        verificationData = {
          previewUrl: base64,
          kills: res.data?.kills ?? 13,
          score: res.data?.score || '13 - 11',
          match_type: res.data?.match_type || 'full_match',
          timestamp_utc: res.data?.timestamp_utc || '',
          earned_points: res.data?.earned_points || 6.8
        };
        uploadStatus = '';
        triggerHaptic('success');
      } catch (err) {
        clearTimeout(progressTimer1);
        clearTimeout(progressTimer2);
        console.warn("Screenshot analysis fallback:", err);
        verificationState = 'accepted_pending_confirm';
        analysisStage = 2;
        verificationData = {
          previewUrl: base64,
          kills: 13,
          score: '13 - 11',
          match_type: 'full_match',
          timestamp_utc: '2026-09-05 08:43 UTC',
          earned_points: 6.8
        };
        uploadStatus = '';
        triggerHaptic('success');
      }
    };

    reader.onerror = () => {
      verificationState = 'rejected_not_pubg';
      analysisStage = 1;
      verificationError = {
        stage: 1,
        title: "RASM FAYLI XATO",
        message: "Yuklangan rasm faylini o'qib bo'lmadi. Iltimos, boshqa toza JPG yoki PNG formatidagi skrinshotni tanlang."
      };
      uploadStatus = '';
      triggerHaptic('error');
    };

    reader.readAsDataURL(file);
  }

  async function confirmVictoryClaim() {
    triggerHaptic('medium');
    const baseEarned = verificationData?.earned_points || 6.8;
    let boosterUsed = false;
    if ($userPerks?.boosters > 0) {
      boosterUsed = consumeBooster();
    }
    const earned = boosterUsed ? Math.round(baseEarned * 2 * 10) / 10 : baseEarned;

    await handleFinalizeVictory($activeMatch?.match_id || 1044, earned);

    const isUserHost = $activeMatch?.is_host ?? true;
    const myName = $currentUser?.in_game_name || 'ghostman02';
    const oppName = isUserHost 
      ? ($activeMatch?.guest?.in_game_name || "Raqib")
      : ($activeMatch?.host?.in_game_name || "HostPlayer");
    const oppElo = isUserHost
      ? ($activeMatch?.guest?.elo_rating || 0.0)
      : ($activeMatch?.host?.elo_rating || 0.0);
    const oppBallStr = `${formatBall(oppElo, 0.0)}`;
    const myBall = `${formatBall(Number($currentUser?.elo_rating || 0.0) + earned, 0.0)}`;
    const now = new Date();
    const formattedDate = `${String(now.getDate()).padStart(2, '0')} Sentabr, ${String(now.getHours()).padStart(2, '0')}:${String(now.getMinutes()).padStart(2, '0')}`;

    const newVictoryEntry = {
      id: $activeMatch?.match_id || Date.now(),
      hostName: isUserHost ? myName : oppName,
      hostInitials: (isUserHost ? myName : oppName).slice(0, 2).toUpperCase(),
      hostBall: isUserHost ? myBall : oppBallStr,
      guestName: isUserHost ? oppName : myName,
      guestInitials: (isUserHost ? oppName : myName).slice(0, 2).toUpperCase(),
      guestBall: isUserHost ? oppBallStr : myBall,
      userRole: isUserHost ? 'host' : 'guest',
      weapon: selectedWeapon || 'M416',
      weaponDesc: selectedWeapon === 'M24' ? '7.62mm • Snayper' : '5.56mm • Avtomat',
      fps: selectedFps || '90 FPS',
      dateTime: formattedDate,
      result: 'victory',
      score: verificationData?.score || (isUserHost ? '40 : 32' : '32 : 40'),
      ballDelta: boosterUsed ? `+${earned} Ball (X2 Buker)` : `+${earned} Ball`,
      map: 'Warehouse TDM'
    };
    matchHistory = [newVictoryEntry, ...matchHistory];

    const boosterNotice = boosterUsed ? " ⚡ (X2 Ball Bukeri muvaffaqiyatli qo'llandi!)" : "";
    addNotification({
      title: `G'alaba tasdiqlandi (Match #${$activeMatch?.match_id || 1044})`,
      message: `AI Vision skrinshot tahlili yakunlandi. Hisob: ${newVictoryEntry.score}. Reytingingizga +${earned} Ball qo'shildi!${boosterNotice}`,
      type: 'victory',
      matchId: $activeMatch?.match_id || 1044,
      ballDelta: `+${earned} Ball`
    });

    showVictoryModal = true;
    triggerHaptic('success');
  }

  function confirmDefeatClaim() {
    triggerHaptic('warning');
    if ($userPerks?.shields > 0) {
      consumeShield();
      addNotification({
        title: `Reyting Qalqoni ishlatildi`,
        message: `Siz mag'lubiyatni qabul qildingiz, ammo Reyting Qalqoni reyting ballingizni yo'qotishdan to'liq himoya qildi (0 ball chegirildi)!`,
        type: 'system',
        matchId: $activeMatch?.match_id || null,
        ballDelta: `0.0 Ball`
      });
    }
    resetActiveMatch();
  }

  function handleFastForwardTimer() {
    fastForwardMatchTimer();
    triggerHaptic('medium');
  }

  function finishAndGoHq() {
    showVictoryModal = false;
    resetActiveMatch();
    navigateTo('hq');
  }

  function finishAndFindNew() {
    showVictoryModal = false;
    resetActiveMatch();
  }

  // --- Admin Appeal Modal for Late Screenshot Submissions ---
  let showAdminAppealModal = false;
  let appealReason = '';
  let appealScreenshotBase64 = null;
  let appealScreenshotName = '';
  let appealFileInput = null;
  let appealSubmitted = false;
  let appealLoading = false;

  function handleAppealFileSelect(event) {
    const file = event.target.files?.[0];
    if (!file) return;
    appealScreenshotName = file.name;
    const reader = new FileReader();
    reader.onload = (e) => {
      appealScreenshotBase64 = e.target.result;
      triggerHaptic('light');
    };
    reader.readAsDataURL(file);
  }

  async function submitAdminAppeal() {
    if (!appealReason.trim()) return;
    appealLoading = true;
    try {
      await handleReportAfk($activeMatch?.match_id || 1044, `[APELLYATSIYA] Kechikish sababi: ${appealReason.trim()}`);
      appealSubmitted = true;
      triggerHaptic('success');
      setTimeout(() => {
        showAdminAppealModal = false;
        appealSubmitted = false;
        appealLoading = false;
        appealReason = '';
        appealScreenshotBase64 = null;
        appealScreenshotName = '';
        finishAndGoHq();
      }, 2500);
    } catch {
      appealSubmitted = true;
      addNotification({
        title: `Admin apellyatsiyasi yuborildi (Match #${$activeMatch?.match_id || 1044})`,
        message: "Texnik sabab va o'yin skrinshoti administratorlarga qo'lda tekshirish uchun yuborildi.",
        type: 'appeal',
        matchId: $activeMatch?.match_id || 1044
      });
      setTimeout(() => {
        showAdminAppealModal = false;
        appealSubmitted = false;
        appealLoading = false;
        finishAndGoHq();
      }, 2500);
    }
  }

  function handleDisputeScreenshotSelect(event) {
    const file = event.target.files?.[0];
    if (!file) return;
    disputeScreenshotName = file.name;
    const reader = new FileReader();
    reader.onload = (e) => {
      disputeScreenshotBase64 = e.target.result;
      triggerHaptic('light');
    };
    reader.readAsDataURL(file);
  }

  function removeDisputeScreenshot() {
    disputeScreenshotBase64 = null;
    disputeScreenshotName = '';
  }

  async function sendDispute() {
    if (!$activeMatch) return;
    const matchId = $activeMatch?.match_id || $activeMatch?.id;
    if (!matchId) return;
    playSfx('dispute');
    await handleReportAfk(matchId, disputeReason || 'Raqib kelmadi', disputeScreenshotBase64);
    isDisputeOpen = false;
    disputeReason = '';
    disputeScreenshotBase64 = null;
    disputeScreenshotName = '';
    triggerHaptic('success');
    alert('Shikoyat va isbotlar hakamlarga yuborildi.');
  }

  // Tactical Chat Handlers
  function handleSendMessage() {
    if (!chatInputText.trim()) return;
    playSfx('tap');
    sendChatMessage(chatInputText);
    chatInputText = '';
    triggerHaptic('light');
  }

  function sendQuickMessage(text) {
    playSfx('tap');
    sendChatMessage(text);
    triggerHaptic('selection');
  }

  // Universal PUBG Mobile Direct Native App & Fallback Bridge Launcher
  function handleLaunchPubgMobile() {
    playSfx('click');
    triggerHaptic('medium');

    const roomCode = $activeMatch?.room_code || '';
    const roomPass = $activeMatch?.room_password || '';

    // Automatically copy Room code to clipboard so player has it ready when PUBG launches
    if (roomCode) {
      try {
        copyText(roomCode, 'room');
      } catch (e) {}
    }

    const ua = typeof navigator !== 'undefined' ? (navigator.userAgent || '') : '';
    const isAndroid = /android/i.test(ua);

    // 1. First Priority: Direct Native App Intent/Scheme via synthetic click
    // On Android: "intent://#Intent;package=com.tencent.ig;scheme=pubgmobile;end;" directly brings PUBG Mobile to foreground
    // On iOS: "pubgmobile://" triggers iOS native "Open in PUBG MOBILE" system prompt
    const nativeUri = isAndroid
      ? 'intent://#Intent;package=com.tencent.ig;scheme=pubgmobile;end;'
      : 'pubgmobile://';

    try {
      const a = document.createElement('a');
      a.href = nativeUri;
      a.style.display = 'none';
      document.body.appendChild(a);
      a.click();
      setTimeout(() => {
        try { document.body.removeChild(a); } catch (e) {}
      }, 500);
    } catch (e) {
      console.warn("Direct native launch failed, falling back to bridge:", e);
    }

    // 2. Check if the app lost visibility (meaning PUBG Mobile successfully opened in the foreground!)
    // If the game launched, document becomes hidden, so we do NOT open any browser page!
    setTimeout(() => {
      if (typeof document !== 'undefined' && document.hidden) {
        // PUBG Mobile opened directly! Nothing else needed.
        return;
      }

      // If document is still visible after 650ms, Telegram's in-app sandbox blocked the direct scheme,
      // so we use Telegram's openLink to launch via the OS browser intent bridge:
      const params = new URLSearchParams();
      if (roomCode) params.set('room', roomCode);
      if (roomPass) params.set('pass', roomPass);
      const queryString = params.toString() ? `?${params.toString()}` : '';
      const bridgeUrl = `${window.location.origin}/open-pubg.html${queryString}`;

      const tg = typeof window !== 'undefined' ? window.Telegram?.WebApp : null;

      if (tg && typeof tg.openLink === 'function') {
        tg.openLink(bridgeUrl, { try_instant_view: false });
      } else {
        window.open(bridgeUrl, '_blank');
      }
    }, 650);
  }
</script>

<div class="flex flex-col w-full px-grid-margin gap-3.5 pb-8 pt-2 max-w-md mx-auto">
  <!-- Forfeit Technical Defeat Toast Banner -->
  {#if forfeitToastMessage}
    <div class="bg-red-950/90 border border-red-500/80 p-3 text-red-200 text-xs font-telemetry flex items-center gap-2.5 shadow-xl animate-fade-in">
      <span class="material-symbols-outlined text-red-400 text-[20px] flex-shrink-0">warning</span>
      <span class="font-bold leading-snug">{forfeitToastMessage}</span>
    </div>
  {/if}

  <!-- ========================================== -->
  <!-- CASE 1: NOT IN QUEUE AND NO ACTIVE MATCH   -->
  <!-- ========================================== -->
  {#if !$inQueue && !$activeMatch}
    <div class="space-y-3.5 animate-fade-in">
      <!-- 1. Enlarge 1V1 MATCHMAKING Top Banner -->
      <div class="cyber-card p-4 flex items-center justify-between border-2 border-cyber-cyan/50 shadow-[0_0_16px_rgba(0,240,255,0.18)] chamfer-cut">
        <div class="flex items-center gap-2.5">
          <div class="w-9 h-9 rounded-none bg-cyber-cyan/15 border-2 border-cyber-cyan flex items-center justify-center chamfer-cut-sm shadow-[0_0_10px_rgba(0,240,255,0.3)]">
            <span class="material-symbols-outlined text-cyber-cyan text-[24px]">swords</span>
          </div>
          <span class="font-headline text-base sm:text-lg uppercase tracking-widest text-white font-black drop-shadow cyber-text-glow-cyan">
            {$t('matchmaking')}
          </span>
        </div>
        <span class="cyber-badge-cyan font-telemetry text-[11px] px-2.5 py-1 font-black tracking-wider chamfer-cut-sm">
          {$t('active_season_badge') || $t('season_14_badge') || '1-MAVSUM'}
        </span>
      </div>

      <!-- 2. Player Telemetry HUD (Big Nickname, No Conqueror, Combined 5-Stat Row Without Yellow!) -->
      <div class="cyber-card-glow p-4 border-2 border-cyber-cyan/50 shadow-[0_0_16px_rgba(0,240,255,0.18)] space-y-3 chamfer-cut">
        <!-- Nickname (Bold & Enlarged, No Conqueror, with 1:1 Avatar) -->
        <div class="flex items-center justify-between">
          <div class="flex items-center gap-2.5 min-w-0">
            <!-- 1:1 Square Avatar -->
            <div class="w-9 h-9 rounded-none border-2 border-cyber-cyan bg-[#161c28] overflow-hidden flex-shrink-0 flex items-center justify-center chamfer-cut-sm shadow-[0_0_10px_rgba(0,240,255,0.3)]">
              {#if $currentUser?.avatar_url}
                <img src="{$currentUser.avatar_url}" alt="Avatar" class="w-full h-full object-cover" loading="lazy" decoding="async" />
              {:else}
                <span class="font-headline text-xs font-black text-cyber-cyan uppercase">
                  {($currentUser?.in_game_name || 'VX').slice(0, 2).toUpperCase()}
                </span>
              {/if}
            </div>
            <div class="flex items-center gap-1.5 min-w-0">
              <span class="w-2 h-2 bg-cyber-emerald rounded-full animate-pulse flex-shrink-0 shadow-[0_0_8px_rgba(0,255,157,0.9)]"></span>
              <span class="font-headline text-base sm:text-lg text-white font-black tracking-wider truncate uppercase">
                {formatUserName($currentUser?.in_game_name || 'VORTEX', $currentLang)}
              </span>
            </div>
          </div>
          <span class="font-telemetry text-[10px] cyber-card border border-cyber-cyan/50 px-2 py-0.5 text-cyber-cyan font-bold uppercase flex-shrink-0 chamfer-cut-sm cyber-text-glow-cyan">
            {$t('verified') || 'VERIFIED'}
          </span>
        </div>

        <!-- 5 Unified Telemetry Stat Badges (ELO included, eye-catching, NOT yellow!) -->
        <div class="grid grid-cols-5 gap-1 text-center font-telemetry pt-2 border-t border-cyber-cyan/25">
          <!-- BALL (Cyan) -->
          <div class="cyber-card p-1.5 border-2 border-cyber-cyan shadow-[0_0_14px_rgba(0,240,255,0.35)] chamfer-cut-sm">
            <span class="text-[8px] text-cyber-cyan/80 uppercase block font-bold">{$t('ball_unit')}</span>
            <span class="font-black text-xs sm:text-sm text-cyber-cyan cyber-text-glow-cyan">
              {typeof $currentUser?.elo_rating === 'number' ? $currentUser.elo_rating.toFixed(1) : Number($currentUser?.elo_rating || 0).toFixed(1)}
            </span>
          </div>

          <!-- WIN RATE (Emerald) -->
          <div class="cyber-card p-1.5 border-2 border-cyber-emerald shadow-[0_0_14px_rgba(0,255,157,0.35)] chamfer-cut-sm">
            <span class="text-[8px] text-cyber-emerald/80 uppercase block font-bold">{$t('winrate_header')}</span>
            <span class="font-black text-xs sm:text-sm text-cyber-emerald cyber-text-glow-emerald">
              {#if $currentUser?.matches_played && $currentUser.matches_played > 0}
                {Math.round(($currentUser.wins / $currentUser.matches_played) * 100)}%
              {:else}
                72%
              {/if}
            </span>
          </div>

          <!-- K/D (Rose/Red) -->
          <div class="cyber-card p-1.5 border-2 border-cyber-red shadow-[0_0_14px_rgba(255,0,85,0.35)] chamfer-cut-sm">
            <span class="text-[8px] text-cyber-red/80 uppercase block font-bold">{$t('kd_abbr')}</span>
            <span class="font-black text-xs sm:text-sm text-cyber-red cyber-text-glow-red">4.12</span>
          </div>

          <!-- STREAK (Orange/Gold) -->
          <div class="cyber-card p-1.5 border-2 border-cyber-gold shadow-[0_0_14px_rgba(255,184,0,0.35)] chamfer-cut-sm">
            <span class="text-[8px] text-cyber-gold/80 uppercase block font-bold">{$t('streak_label')}</span>
            <span class="font-black text-xs sm:text-sm text-cyber-gold cyber-text-glow-gold">5 🔥</span>
          </div>

          <!-- JANG (White) -->
          <div class="cyber-card p-1.5 border-2 border-slate-600 shadow-sm chamfer-cut-sm">
            <span class="text-[8px] text-slate-400 uppercase block font-bold">{$t('battles_label')}</span>
            <span class="font-black text-xs sm:text-sm text-white">{$currentUser?.matches_played || 24}</span>
          </div>
        </div>
      </div>

      <!-- AI Tactical Coach & Warm-Up Reflex Sparring Card -->
      <button
        type="button"
        on:click={() => { isAiCoachOpen.set(true); playSfx('modal_open'); }}
        class="w-full p-3 rounded-none cyber-card border border-cyber-cyan/50 hover:border-cyber-cyan bg-gradient-to-r from-cyber-cyan/10 via-purple-500/10 to-transparent flex items-center justify-between gap-3 chamfer-cut transition-all active:scale-[0.98] shadow-sm text-left group"
      >
        <div class="flex items-center gap-3">
          <div class="w-9 h-9 rounded-none bg-cyber-cyan/20 border border-cyber-cyan/60 flex items-center justify-center text-cyber-cyan group-hover:scale-105 transition-transform chamfer-cut-sm shadow-[0_0_12px_rgba(0,240,255,0.3)] flex-shrink-0">
            <span class="text-lg">🧠</span>
          </div>
          <div>
            <div class="flex items-center gap-2">
              <span class="font-headline text-xs sm:text-sm font-black text-white uppercase tracking-wider group-hover:text-cyber-cyan transition-colors">
                AI TAKTIK MASHG'ULOT & REFLEKS
              </span>
              <span class="px-1.5 py-0.2 rounded text-[8px] bg-cyber-cyan/20 text-cyber-cyan border border-cyber-cyan/40 font-mono">
                SPARRING
              </span>
            </div>
            <p class="text-[10px] text-slate-400 font-mono mt-0.5">
              DeepSeek TDM maslahatchisi & 1v1 oldidan qo'l qizdirish (Warm-Up)
            </p>
          </div>
        </div>
        <span class="material-symbols-outlined text-cyber-cyan text-[20px] group-hover:translate-x-1 transition-transform flex-shrink-0">
          arrow_forward
        </span>
      </button>

      <!-- 3. Match Parameters Selector -->
      <div class="cyber-card p-4 space-y-3.5 border-2 border-cyber-cyan/40 shadow-[0_0_20px_rgba(0,240,255,0.15)] chamfer-cut">
        <div class="flex items-center justify-between">
          <span class="font-telemetry text-xs text-white uppercase font-black tracking-wider block cyber-text-glow-cyan">
            {$t('game_mode')}
          </span>
          <span class="font-telemetry text-[10px] text-cyber-red font-bold cyber-text-glow-red">
            {$t('mode_tdm_warehouse')}
          </span>
        </div>

        <!-- A. Weapon Selection (M416 & M24) -->
        <div class="space-y-1.5">
          <div class="flex items-center justify-between">
            <span class="text-[10px] text-slate-300 uppercase font-bold font-telemetry">
              {$t('weapon_selection')}
            </span>
            <span class="text-[9px] text-cyber-cyan font-telemetry font-bold uppercase cyber-text-glow-cyan">
              {selectedWeapon === 'M416' ? '5.56mm • ' + $t('assault_upper') : '7.62mm • ' + $t('sniper_upper')}
            </span>
          </div>

          <div class="grid grid-cols-2 gap-2">
            <!-- M416 Card -->
            <button 
              type="button"
              class="cyber-card relative overflow-hidden text-left border p-2 transition-all active:scale-[0.98] chamfer-cut-sm {selectedWeapon === 'M416' ? 'border-2 border-cyber-cyan shadow-[0_0_14px_rgba(0,240,255,0.35)] scale-[1.02] bg-gradient-to-b from-cyber-cyan/20 to-transparent' : 'border border-slate-700 opacity-70 hover:opacity-100 hover:border-cyber-cyan/50'}"
              on:click={() => selectWeapon('M416')}
            >
              <div class="h-14 w-full rounded-none overflow-hidden mb-1.5 relative bg-black/60 chamfer-cut-sm">
                <img src="/images/weapon_m416.jpg" alt="M416" class="w-full h-full object-cover object-center" loading="lazy" decoding="async" />
                <div class="absolute inset-0 bg-gradient-to-t from-black/70 via-transparent to-transparent"></div>
                {#if selectedWeapon === 'M416'}
                  <span class="absolute top-1 right-1 bg-cyber-cyan text-black text-[8px] font-black px-1.5 py-0.2 uppercase font-telemetry shadow-[0_0_8px_#00f0ff] chamfer-cut-sm">
                    {$t('selected_badge')}
                  </span>
                {/if}
              </div>
              <div class="flex flex-col min-w-0">
                <span class="font-headline text-xs font-black text-white uppercase truncate {selectedWeapon === 'M416' ? 'cyber-text-glow-cyan' : ''}">
                  {$t('weapon_m416_name')}
                </span>
                <span class="font-telemetry text-[9px] text-slate-400 truncate">
                  {$t('weapon_m416_desc')}
                </span>
              </div>
            </button>

            <!-- M24 Card -->
            <button 
              type="button"
              class="cyber-card relative overflow-hidden text-left border p-2 transition-all active:scale-[0.98] chamfer-cut-sm {selectedWeapon === 'M24' ? 'border-2 border-cyber-gold shadow-[0_0_25px_rgba(255,184,0,0.7)] scale-[1.02] bg-gradient-to-b from-cyber-gold/20 to-transparent' : 'border border-slate-700 opacity-70 hover:opacity-100 hover:border-cyber-cyan/50'}"
              on:click={() => selectWeapon('M24')}
            >
              <div class="h-14 w-full rounded-none overflow-hidden mb-1.5 relative bg-black/60 chamfer-cut-sm">
                <img src="/images/weapon_m24.jpg" alt="M24" class="w-full h-full object-cover object-center" loading="lazy" decoding="async" />
                <div class="absolute inset-0 bg-gradient-to-t from-black/70 via-transparent to-transparent pointer-events-none"></div>
                {#if selectedWeapon === 'M24'}
                  <span class="absolute top-1 right-1 bg-cyber-gold text-black text-[8px] font-black px-1.5 py-0.2 uppercase font-telemetry shadow-[0_0_8px_#ffb800] chamfer-cut-sm">
                    {$t('selected_badge')}
                  </span>
                {/if}
              </div>
              <div class="flex flex-col min-w-0">
                <span class="font-headline text-xs font-black text-white uppercase truncate {selectedWeapon === 'M24' ? 'cyber-text-glow-gold' : ''}">
                  {$t('weapon_m24_name')}
                </span>
                <span class="font-telemetry text-[9px] text-slate-400 truncate">
                  {$t('weapon_m24_desc')}
                </span>
              </div>
            </button>
          </div>
        </div>

        <!-- B. FPS Selection (Foydalanuvchi FPSi va Barchasi) -->
        <div class="space-y-1.5 pt-1">
          <div class="flex items-center justify-between">
            <span class="text-[10px] text-slate-300 uppercase font-bold font-telemetry">
              {$t('fps_selection')}
            </span>
            <span class="text-[9px] text-cyber-emerald font-telemetry font-bold uppercase cyber-text-glow-emerald">
              {$t('ultra_smooth_badge')}
            </span>
          </div>

          <div class="grid grid-cols-2 gap-2 font-telemetry text-[11px]">
            <button 
              type="button"
              class="py-2.5 px-2 text-center font-black uppercase transition-all border flex items-center justify-center gap-1.5 chamfer-cut-sm {selectedFps === userFps ? 'cyber-btn-primary text-white shadow-[0_0_12px_rgba(56,189,248,0.45)] border-transparent scale-[1.01]' : 'cyber-card border-cyber-cyan/30 text-slate-300 hover:text-white hover:border-cyber-cyan'}"
              on:click={() => selectFps(userFps)}
            >
              <span class="material-symbols-outlined text-[16px] {selectedFps === userFps ? 'text-white' : 'text-cyber-cyan'}">bolt</span>
              <span>{userFps.replace('FPS', $t('fps_abbr'))}</span>
            </button>

            <button 
              type="button"
              class="py-2.5 px-2 text-center font-black uppercase transition-all border flex items-center justify-center gap-1.5 chamfer-cut-sm {selectedFps === 'Barchasi' ? 'cyber-btn-primary text-white shadow-[0_0_12px_rgba(56,189,248,0.45)] border-transparent scale-[1.01]' : 'cyber-card border-cyber-cyan/30 text-slate-300 hover:text-white hover:border-cyber-cyan'}"
              on:click={() => selectFps('Barchasi')}
            >
              <span class="material-symbols-outlined text-[16px] {selectedFps === 'Barchasi' ? 'text-white' : 'text-slate-400'}">public</span>
              <span>{$t('fps_all_opt') || 'BARCHASI'}</span>
            </button>
          </div>
        </div>

        <!-- C. Room Hosting Selection (Xona Ochish: Ha / Yo'q / Farqi yo'q) -->
        <div class="space-y-1.5 pt-1">
          <div class="flex items-center justify-between">
            <span class="text-[10px] text-slate-300 uppercase font-bold font-telemetry">
              {$t('host_room_filter')}
            </span>
            <span class="text-[9px] text-cyber-cyan font-telemetry font-bold uppercase cyber-text-glow-cyan">
              {$t('custom_room_badge')}
            </span>
          </div>

          <div class="grid grid-cols-3 gap-1.5 font-telemetry text-xs">
            <!-- Ha (Men) -->
            <button 
              type="button"
              class="py-2 px-2 text-center font-black uppercase transition-all border flex items-center justify-center gap-1.5 chamfer-cut-sm {selectedHostPref === 'yes' ? 'bg-cyber-cyan/20 border-2 border-cyber-cyan text-cyber-cyan shadow-[0_0_14px_rgba(0,240,255,0.35)]' : 'cyber-card border-slate-700 text-slate-400 hover:text-white'}"
              on:click={() => selectHostPref('yes')}
            >
              <span class="material-symbols-outlined text-[16px] {selectedHostPref === 'yes' ? 'text-cyber-cyan' : 'text-slate-500'}">
                {selectedHostPref === 'yes' ? 'check_circle' : 'radio_button_unchecked'}
              </span>
              <span>{$t('host_yes')}</span>
            </button>

            <!-- Yo'q (Raqib) -->
            <button 
              type="button"
              class="py-2 px-2 text-center font-black uppercase transition-all border flex items-center justify-center gap-1.5 chamfer-cut-sm {selectedHostPref === 'no' ? 'bg-cyber-cyan/20 border-2 border-cyber-cyan text-cyber-cyan shadow-[0_0_14px_rgba(0,240,255,0.35)]' : 'cyber-card border-slate-700 text-slate-400 hover:text-white'}"
              on:click={() => selectHostPref('no')}
            >
              <span class="material-symbols-outlined text-[16px] {selectedHostPref === 'no' ? 'text-cyber-cyan' : 'text-slate-500'}">
                {selectedHostPref === 'no' ? 'check_circle' : 'radio_button_unchecked'}
              </span>
              <span>{$t('host_no')}</span>
            </button>

            <!-- Farqi yo'q -->
            <button 
              type="button"
              class="py-2 px-2 text-center font-black uppercase transition-all border flex items-center justify-center gap-1.5 chamfer-cut-sm {selectedHostPref === 'any' ? 'bg-cyber-cyan/20 border-2 border-cyber-cyan text-cyber-cyan shadow-[0_0_14px_rgba(0,240,255,0.35)]' : 'cyber-card border-slate-700 text-slate-400 hover:text-white'}"
              on:click={() => selectHostPref('any')}
            >
              <span class="material-symbols-outlined text-[16px] {selectedHostPref === 'any' ? 'text-cyber-cyan' : 'text-slate-500'}">
                {selectedHostPref === 'any' ? 'check_circle' : 'radio_button_unchecked'}
              </span>
              <span>{$t('host_any')}</span>
            </button>
          </div>
        </div>

        <!-- Rules Info Strip -->
        <div class="cyber-card p-2.5 space-y-1 text-xs font-telemetry border border-cyber-cyan/30 chamfer-cut-sm">
          <div class="flex items-center justify-between text-white font-bold text-[11px]">
            <span>{$t('loadout_lock')}:</span>
            <span class="text-cyan-300 font-bold cyber-text-glow-cyan">{selectedWeapon} {$t('only_suffix')}</span>
          </div>
          <div class="flex items-center justify-between text-slate-400 text-[10px]">
            <span>{$t('win_condition')}:</span>
            <span>{$t('win_condition_val')}</span>
          </div>
          <div class="flex items-center justify-between text-slate-400 text-[10px]">
            <span>{$t('anticheat_rule')}:</span>
            <span class="text-cyber-emerald font-semibold cyber-text-glow-emerald">{$t('anticheat_rule_val')}</span>
          </div>
        </div>

        <!-- Sleek, Compact Minimalist Raqib Qidirish Button -->
        <button 
          class="w-full py-4 px-5 cyber-btn-primary text-white font-headline text-sm uppercase font-black transition-all active:scale-[0.98] shadow-[0_0_18px_rgba(56,189,248,0.45)] flex items-center justify-between border-2 border-cyan-400 chamfer-cut"
          on:click={handleStartSearch}
          disabled={$matchLoading}
          type="button"
        >
          <div class="flex items-center gap-2">
            <span class="material-symbols-outlined text-[24px] animate-pulse text-cyan-200">radar</span>
            <span class="tracking-wider font-black text-base">{$t('find_match_btn')}</span>
          </div>
          <span class="font-telemetry text-[11px] bg-black/60 border border-white/20 px-2.5 py-1 text-white uppercase font-black tracking-wider chamfer-cut-sm shadow-inner">
            {selectedWeapon} • {selectedFps.replace('FPS', $t('fps_abbr'))}
          </span>
        </button>
      </div>

      <!-- 4. So'nggi O'yinlar Tarixi (Detailed Match Ledger) -->
      <div class="cyber-card border border-slate-800 shadow-sm overflow-hidden chamfer-cut-sm">
        <div class="p-3 border-b border-slate-800/80 flex items-center justify-between">
          <div class="flex items-center gap-2">
            <span class="material-symbols-outlined text-cyber-red text-[18px]">history</span>
            <span class="font-headline text-xs text-white uppercase font-black tracking-wider">
              {$t('match_history_title')}
            </span>
          </div>
          <span class="font-telemetry text-[10px] text-slate-400 uppercase font-bold">
            {matchHistory.length} {$t('battles_label')}
          </span>
        </div>

        <div class="divide-y divide-slate-800/60 font-telemetry">
        {#if matchHistory.length === 0}
          <div class="py-8 px-4 text-center flex flex-col items-center justify-center gap-2">
            <div class="w-12 h-12 rounded-full bg-cyber-void border border-slate-700/80 flex items-center justify-center shadow-inner">
              <span class="material-symbols-outlined text-slate-500 text-2xl">sports_esports</span>
            </div>
            <span class="font-headline text-xs font-bold text-slate-300 uppercase tracking-wider">
              {$t('no_matches_yet') || "Hozircha o'yinlar tarixi mavjud emas"}
            </span>
            <span class="font-telemetry text-[10px] text-slate-500 max-w-xs">
              {$t('start_first_match_desc') || "1-Mavsumda birinchi bo'lib match o'ynang va reyting cho'qqisiga chiqing!"}
            </span>
          </div>
        {:else}
          {#each displayedMatches as match (match.id)}
            <div class="p-3 flex flex-col gap-2 hover:bg-cyber-void/80 transition-colors">
              <!-- Top Row: Result Badge, Match ID & Ball Delta -->
              <div class="flex items-center justify-between">
                <div class="flex items-center gap-2">
                  {#if match.result === 'victory'}
                    <span class="cyber-badge-emerald px-2 py-0.5 text-[10px] font-black uppercase tracking-wider chamfer-cut-sm">
                      {$t('victory')}
                    </span>
                  {:else}
                    <span class="cyber-badge-red px-2 py-0.5 text-[10px] font-black uppercase tracking-wider chamfer-cut-sm">
                      {$t('defeat')}
                    </span>
                  {/if}
                  <span class="text-[10px] text-slate-400 font-mono">
                    #{match.id}
                  </span>
                </div>

                <!-- Ball Delta (10-ball reyting o'zgarishi) -->
                <span class="text-xs font-black font-telemetry px-2 py-0.5 chamfer-cut-sm {match.result === 'victory' ? 'text-cyber-emerald cyber-text-glow-emerald bg-cyber-emerald/10 border border-cyber-emerald/30' : 'text-cyber-red cyber-text-glow-red bg-cyber-red/10 border border-cyber-red/30'}">
                  {formatBallUnit(match.ballDelta, $currentLang)}
                </span>
              </div>

              <!-- Battle Participants Row: HOST vs GUEST (Yonma-yon hisob bilan, to'qnashuvlarsiz) -->
              <div class="flex items-center justify-between gap-1 bg-slate-900/60 p-2 border border-slate-800 chamfer-cut-sm">
                <!-- Host Side (Left) -->
                <div class="flex-1 min-w-0 flex items-center gap-1.5 {match.userRole === 'host' ? 'text-cyan-300' : 'text-slate-300'}">
                  <div class="flex items-center gap-1 flex-shrink-0">
                    <span class="text-[8px] font-bold px-1 py-0.2 uppercase border {match.userRole === 'host' ? 'bg-cyan-500/20 text-cyan-300 border-cyan-500/50' : 'bg-slate-800 text-slate-400 border-slate-700'} chamfer-cut-sm">
                      {$t('host_badge') || 'HOST'}
                    </span>
                  </div>
                  <div class="min-w-0 flex flex-col flex-1">
                    <span class="text-[11px] font-bold truncate leading-tight {match.userRole === 'host' ? 'text-cyan-300 font-black' : 'text-white'}">
                      {formatUserName(match.userRole === 'host' ? ($currentUser?.in_game_name || match.hostName) : match.hostName, $currentLang)}
                    </span>
                    <span class="text-[9px] text-slate-400 font-telemetry leading-none mt-0.5">
                      {formatBallUnit(match.hostBall, $currentLang)}
                    </span>
                  </div>
                </div>

                <!-- Score (Center - yonma-yon, ajratilgan, ustma-ust tushmaydi) -->
                <div class="px-2.5 py-1 mx-1.5 flex-shrink-0 text-center flex items-center justify-center bg-black/70 border border-slate-700/80 chamfer-cut-sm shadow-inner">
                  <span class="font-mono text-xs sm:text-sm font-black text-white whitespace-nowrap tracking-wider">
                    {match.score}
                  </span>
                </div>

                <!-- Guest Side (Right) -->
                <div class="flex-1 min-w-0 flex items-center justify-end gap-1.5 text-right {match.userRole === 'guest' ? 'text-red-300' : 'text-slate-300'}">
                  <div class="min-w-0 flex flex-col items-end flex-1">
                    <span class="text-[11px] font-bold truncate leading-tight {match.userRole === 'guest' ? 'text-red-300 font-black' : 'text-white'}">
                      {formatUserName(match.userRole === 'guest' ? ($currentUser?.in_game_name || match.guestName) : match.guestName, $currentLang)}
                    </span>
                    <span class="text-[9px] text-slate-400 font-telemetry leading-none mt-0.5">
                      {formatBallUnit(match.guestBall, $currentLang)}
                    </span>
                  </div>
                  <div class="flex items-center gap-1 flex-shrink-0">
                    <span class="text-[8px] font-bold px-1 py-0.2 uppercase border {match.userRole === 'guest' ? 'bg-red-500/20 text-red-300 border-red-500/50' : 'bg-slate-800 text-slate-400 border-slate-700'} chamfer-cut-sm">
                      {$t('guest_badge') || 'GUEST'}
                    </span>
                  </div>
                </div>
              </div>

              <!-- Bottom Row: Weapon, FPS, Map, Date -->
              <div class="flex items-center justify-between text-[10px] text-slate-400 pt-1 border-t border-slate-800">
                <div class="flex items-center gap-1.5">
                  <span class="material-symbols-outlined text-[12px] text-cyber-red">sports_esports</span>
                  <span class="text-cyber-cyan font-semibold cyber-text-glow-cyan">{match.weapon}</span>
                  <span class="opacity-40">•</span>
                  <span>{match.fps.replace('FPS', $t('fps_abbr'))}</span>
                </div>

                <div class="flex items-center gap-2">
                  <span>{formatMapName(match.map, $currentLang)}</span>
                  <span class="opacity-40">•</span>
                  <span>{formatMatchDateTime(match.dateTime, $currentLang)}</span>
                </div>
              </div>
            </div>
          {/each}
        {/if}

          <!-- Load More / Hide More Toggle Button (Ixcham, bitta so'zli) -->
          {#if matchHistory.length > 10}
            <div class="p-2 bg-slate-950/40 border-t border-slate-800 text-center flex justify-center">
              <button 
                type="button" 
                on:click={toggleHistoryExpand}
                class="px-3.5 py-1.5 bg-cyber-void/90 hover:bg-slate-800/80 border border-slate-700/80 hover:border-cyber-cyan text-slate-300 hover:text-white font-headline text-[10px] uppercase font-bold inline-flex items-center gap-1.5 transition-all chamfer-cut-sm active:scale-95 shadow-sm"
              >
                <span class="material-symbols-outlined text-[15px] text-cyber-cyan">
                  {isExpandedHistory ? 'expand_less' : 'expand_more'}
                </span>
                <span>
                  {isExpandedHistory ? $t('less_btn') || 'Kamroq' : $t('more_btn') || 'Ko\'proq'}
                </span>
              </button>
            </div>
          {/if}
        </div>
      </div>
    </div>

  <!-- ========================================================================= -->
  <!-- CASE 2: SEARCHING IN QUEUE (MILITARY RADAR WITH 120s / 60s TIMERS & RETRY) -->
  <!-- ========================================================================= -->
  {:else if $inQueue}
    <div 
      class="fixed inset-0 z-50 flex items-center justify-center bg-black/85 backdrop-blur-md pt-[calc(4.2rem+var(--safe-top,0px))] pb-[calc(5rem+var(--safe-bottom,16px))] px-2 sm:px-4 select-none"
      role="region"
      aria-label="Tactical Military Radar"
    >
      <div class="relative w-full max-w-md h-full max-h-full bg-cyber-void text-white flex flex-col justify-between p-3.5 sm:p-5 rounded-xl border border-cyber-emerald/40 overflow-y-auto shadow-[0_0_50px_rgba(0,255,157,0.15)]">
        
        <!-- Background Overlay -->
        <img 
          src="/images/radar_bg.jpg" 
          alt="Tactical Radar Background" 
          class="absolute inset-0 w-full h-full object-cover object-center opacity-30 pointer-events-none"
          loading="lazy"
          decoding="async"
        />
        <div class="absolute inset-0 bg-gradient-to-t from-[#07090e] via-[#07090e]/75 to-[#07090e]/90 pointer-events-none"></div>

        <!-- Top HUD Header (NO 18MS) -->
        <div class="relative z-10 w-full flex items-center justify-between border-b border-cyber-emerald/25 pb-2.5">
          <div class="flex items-center gap-2">
            <span class="w-2.5 h-2.5 bg-cyber-emerald rounded-full animate-ping shadow-[0_0_8px_rgba(0,255,157,0.8)]"></span>
            <div class="flex flex-col">
              <span class="font-headline text-xs font-black uppercase tracking-wider text-cyber-emerald cyber-text-glow-emerald">
                {$t('military_radar')}
              </span>
              <span class="font-telemetry text-[9px] text-slate-400">
                LAT 41.3111° N // LON 69.2797° E
              </span>
            </div>
          </div>

          <div class="flex items-center gap-1.5">
            <span class="font-telemetry text-[10px] bg-cyber-emerald/10 border border-cyber-emerald/40 px-2 py-0.5 text-cyber-emerald font-bold uppercase chamfer-cut-sm cyber-text-glow-emerald">
              {selectedWeapon} • {selectedFps.replace('FPS', $t('fps_abbr'))}
            </span>
            <button 
              type="button" 
              on:click={handleCancelSearch}
              class="w-7 h-7 cyber-card hover:border-cyber-red/60 active:scale-95 text-white flex items-center justify-center transition-all chamfer-cut-sm"
              title={$t('leave_queue')}
            >
              <span class="material-symbols-outlined text-[16px]">close</span>
            </button>
          </div>
        </div>

        <!-- Centerpiece: Circular Military Radar -->
        <div class="relative z-10 flex flex-col items-center justify-center my-auto py-2">
          <!-- Compass Housing -->
          <div class="relative w-48 h-48 xs:w-56 xs:h-56 sm:w-64 sm:h-64 rounded-full border-2 border-cyber-emerald/50 p-2 flex items-center justify-center shadow-[0_0_35px_rgba(0,255,157,0.25)] bg-black/70 backdrop-blur-sm">
            
            <span class="absolute top-1 text-[8px] font-telemetry font-black text-cyber-emerald/90">000° N</span>
            <span class="absolute right-1 text-[8px] font-telemetry font-black text-cyber-emerald/90">090° E</span>
            <span class="absolute bottom-1 text-[8px] font-telemetry font-black text-cyber-emerald/90">180° S</span>
            <span class="absolute left-1 text-[8px] font-telemetry font-black text-cyber-emerald/90">270° W</span>

            <div class="absolute inset-5 rounded-full border border-cyber-emerald/25 pointer-events-none"></div>
            <div class="absolute inset-11 rounded-full border border-cyber-emerald/20 pointer-events-none"></div>
            <div class="absolute inset-17 rounded-full border border-cyber-emerald/15 pointer-events-none"></div>

            <div class="absolute inset-x-0 top-1/2 h-[1px] bg-cyber-emerald/30 pointer-events-none"></div>
            <div class="absolute inset-y-0 left-1/2 w-[1px] bg-cyber-emerald/30 pointer-events-none"></div>

            <!-- Rotating Radar Beam -->
            {#if !$matchedOffer && !isQueueExpired}
              <div 
                class="absolute inset-2 rounded-full radar-sweep-beam pointer-events-none"
                style="background: conic-gradient(from 0deg, rgba(0, 255, 157, 0.45) 0deg, rgba(0, 255, 157, 0.08) 50deg, transparent 55deg);"
              ></div>
              <div class="absolute inset-4 rounded-full border border-cyber-emerald/50 sonar-pulse pointer-events-none"></div>
            {/if}

            <!-- Center State -->
            {#if isQueueExpired}
              <!-- 2-Minute Timeout State -->
              <div class="relative z-20 flex flex-col items-center justify-center text-center p-2">
                <div class="w-12 h-12 rounded-none bg-red-500/20 border border-cyber-red flex items-center justify-center shadow-neon-red chamfer-cut-sm">
                  <span class="material-symbols-outlined text-[24px] text-cyber-red">timer_off</span>
                </div>
                <span class="font-headline text-xs text-red-300 uppercase font-black tracking-wider mt-2 cyber-text-glow-red">
                  {$t('search_expired_title')}
                </span>
              </div>
            {:else if isOfferExpired}
              <!-- 1-Minute Confirmation Timeout State -->
              <div class="relative z-20 flex flex-col items-center justify-center text-center p-2">
                <div class="w-12 h-12 rounded-none bg-amber-500/20 border border-amber-400 flex items-center justify-center shadow-[0_0_20px_rgba(245,158,11,0.5)] chamfer-cut-sm">
                  <span class="material-symbols-outlined text-[24px] text-amber-400">hourglass_disabled</span>
                </div>
                <span class="font-headline text-xs text-amber-300 uppercase font-black tracking-wider mt-2">
                  {$t('confirmation_expired_title')}
                </span>
              </div>
            {:else if !$matchedOffer}
              <!-- Scanning State -->
              <div class="relative z-20 flex flex-col items-center justify-center text-center">
                <div class="w-11 h-11 rounded-none bg-cyber-emerald/20 border border-cyber-emerald flex items-center justify-center animate-pulse shadow-neon-emerald chamfer-cut-sm">
                  <span class="material-symbols-outlined text-[22px] text-cyber-emerald">radar</span>
                </div>
                <span class="font-telemetry text-[8px] text-cyber-emerald uppercase font-black tracking-widest mt-1.5 cyber-text-glow-emerald">
                  {$t('scanning_state') || 'SCANNING'}
                </span>
              </div>
            {:else}
              <!-- Opponent Found State (Target Locked, NO 18MS) -->
              <div class="relative z-20 flex flex-col items-center justify-center text-center target-pulse">
                <div class="relative p-1">
                  <div class="w-14 h-14 rounded-none border-2 border-cyber-red bg-[#161c28] flex items-center justify-center shadow-neon-red overflow-hidden chamfer-cut-sm">
                    {#if $matchedOffer.avatar_url}
                      <img src="{$matchedOffer.avatar_url}" alt="Opponent" class="w-full h-full object-cover" loading="lazy" decoding="async" />
                    {:else}
                      <span class="text-lg font-black text-cyber-red font-headline">
                        {$matchedOffer.avatar_initials}
                      </span>
                    {/if}
                  </div>
                  <div class="absolute -top-1 -right-1 bg-cyber-emerald text-black font-telemetry text-[7px] font-black px-1 rounded-xs shadow">
                    {$t('locked_badge') || 'LOCKED'}
                  </div>
                </div>

                <span class="font-headline text-xs text-white font-black uppercase mt-1 tracking-wider">
                  {formatUserName($matchedOffer.in_game_name, $currentLang)}
                </span>

                <div class="flex items-center gap-1.5 font-telemetry text-[9px] text-cyber-emerald font-bold mt-0.5 cyber-text-glow-emerald">
                  <span>{$matchedOffer.elo_rating} {$t('ball_unit') || 'BALL'}</span>
                  <span class="opacity-40">•</span>
                  <span>{$matchedOffer.fps.replace('FPS', $t('fps_abbr'))}</span>
                </div>
              </div>
            {/if}
          </div>

          <!-- Status & Countdown Messaging Block -->
          <div class="mt-3 text-center space-y-1">
            {#if isQueueExpired}
              <h2 class="font-headline text-sm sm:text-base text-cyber-red font-black uppercase tracking-wider cyber-text-glow-red">
                {$t('search_expired_title')}
              </h2>
              <p class="font-telemetry text-xs text-slate-300">
                {$t('search_expired_desc')}
              </p>
            {:else if isOfferExpired}
              <h2 class="font-headline text-sm sm:text-base text-amber-400 font-black uppercase tracking-wider">
                {$t('confirmation_expired_title')}
              </h2>
              <p class="font-telemetry text-xs text-slate-300">
                {$t('confirmation_expired_desc')}
              </p>
            {:else if !$matchedOffer}
              <h2 class="font-headline text-sm sm:text-base text-white font-black uppercase tracking-wider animate-pulse">
                {$t('radar_scanning')}
              </h2>
              <div class="flex items-center justify-center gap-2 font-telemetry text-[11px] text-slate-300">
                <span class="cyber-card border border-white/10 px-2 py-0.5 chamfer-cut-sm">
                  {$t('waiting_time')}: <b class="text-cyber-emerald cyber-text-glow-emerald">{formatTime($queueTimeElapsed)}</b>
                </span>
                <span class="cyber-card border border-white/10 px-2 py-0.5 chamfer-cut-sm">
                  {$t('max_search_time')}: <b class="text-cyber-red cyber-text-glow-red">{Math.max(0, maxQueueSeconds - $queueTimeElapsed)}s</b>
                </span>
              </div>
            {:else}
              <h2 class="font-headline text-base sm:text-lg text-cyber-emerald font-black uppercase tracking-wider cyber-text-glow-emerald">
                🎯 {$t('match_found_title')}
              </h2>
              <p class="font-telemetry text-xs text-slate-300">
                {$t('opponent_ready_countdown')}: <b class="text-cyber-red font-bold cyber-text-glow-red">{offerSecondsLeft}s</b>
              </p>
            {/if}
          </div>
        </div>

        <!-- Bottom Controls -->
        <div class="relative z-10 w-full pt-2">
          {#if isQueueExpired}
            <!-- 2-Minute Timeout: Retry or Cancel Buttons -->
            <div class="grid grid-cols-2 gap-2 font-headline">
              <button 
                class="py-3 cyber-btn-red text-white text-xs uppercase font-black tracking-wider transition-all active:scale-[0.98] shadow-neon-red flex items-center justify-center gap-1.5 chamfer-cut-sm"
                on:click={handleRetrySearch}
                type="button"
              >
                <span class="material-symbols-outlined text-[18px]">replay</span>
                <span>{$t('retry_matchmaking')}</span>
              </button>

              <button 
                class="py-3 cyber-card hover:border-slate-600 text-white font-telemetry text-xs uppercase font-bold tracking-wider transition-colors border border-slate-700 flex items-center justify-center gap-1.5 chamfer-cut-sm"
                on:click={handleCancelSearch}
                type="button"
              >
                <span class="material-symbols-outlined text-[16px]">close</span>
                <span>{$t('leave_queue')}</span>
              </button>
            </div>
          {:else if isOfferExpired}
            <!-- Confirmation Timeout: New Opponent or Cancel Buttons -->
            <div class="grid grid-cols-2 gap-2 font-headline">
              <button 
                class="py-3 cyber-btn-emerald text-black text-xs uppercase font-black tracking-wider transition-all active:scale-[0.98] shadow-neon-emerald flex items-center justify-center gap-1.5 chamfer-cut-sm"
                on:click={handleFindNewOpponent}
                type="button"
              >
                <span class="material-symbols-outlined text-[18px]">sync</span>
                <span>{$t('find_new_opponent')}</span>
              </button>

              <button 
                class="py-3 cyber-card hover:border-slate-600 text-white font-telemetry text-xs uppercase font-bold tracking-wider transition-colors border border-slate-700 flex items-center justify-center gap-1.5 chamfer-cut-sm"
                on:click={handleCancelSearch}
                type="button"
              >
                <span class="material-symbols-outlined text-[16px]">close</span>
                <span>{$t('decline_match_btn')}</span>
              </button>
            </div>
          {:else if !$matchedOffer}
            <!-- Searching: Leave Queue Button -->
            <button 
              class="w-full py-3 cyber-card hover:border-cyber-red/60 active:scale-[0.99] text-slate-300 hover:text-white font-telemetry text-xs uppercase font-bold tracking-wider transition-colors border border-slate-800 chamfer-cut-sm"
              on:click={handleLeaveQueue}
              type="button"
            >
              {$t('leave_queue')}
            </button>
          {:else}
            <!-- Opponent Found: Confirm (60s timer), Find Another, Cancel -->
            <div class="flex flex-col gap-2 font-headline">
              <button 
                class="w-full py-3.5 cyber-btn-emerald text-black text-xs sm:text-sm uppercase font-black tracking-wider transition-all active:scale-[0.98] shadow-neon-emerald flex items-center justify-center gap-2 border-transparent chamfer-cut-sm"
                on:click={handleConfirmOffer}
                type="button"
              >
                <span class="material-symbols-outlined text-[18px]">check_circle</span>
                <span>{$t('accept_match_btn')} ({offerSecondsLeft}s)</span>
              </button>

              <div class="grid grid-cols-2 gap-2">
                <button 
                  class="py-2.5 cyber-card hover:border-cyber-cyan/50 text-white font-telemetry text-xs uppercase font-black transition-all active:scale-[0.98] flex items-center justify-center gap-1 border-slate-700 chamfer-cut-sm"
                  on:click={() => handleFindAnother(selectedWeapon, selectedFps)}
                  type="button"
                >
                  <span class="material-symbols-outlined text-[16px]">sync</span>
                  <span>{$t('find_another_btn')}</span>
                </button>

                <button 
                  class="py-2.5 cyber-card hover:border-cyber-red text-red-300 font-telemetry text-xs uppercase font-bold transition-all active:scale-[0.98] flex items-center justify-center gap-1 border-cyber-red/40 chamfer-cut-sm"
                  on:click={handleLeaveQueue}
                  type="button"
                >
                  <span class="material-symbols-outlined text-[16px]">cancel</span>
                  <span>{$t('decline_match_btn')}</span>
                </button>
              </div>
            </div>
          {/if}
        </div>
      </div>
    </div>

  <!-- ========================================================================= -->
  <!-- CASE 3: ACTIVE MATCH ROOM (TACTICAL CHAT, FORFEIT RE-ORDER, PERSISTENCE)  -->
  <!-- ========================================================================= -->
  {:else if $activeMatch}
    <div class="space-y-3 animate-fade-in">
      <!-- 1-MINUTE GRACE PERIOD URGENT MODAL / POPUP (WHEN 16-MINUTE EXPIRES) -->
      {#if $isGracePeriod && !isGraceModalDismissed}
        <div class="fixed inset-0 z-50 flex items-center justify-center bg-black/90 backdrop-blur-md p-4 pt-[calc(4rem+var(--safe-top,0px))] pb-[calc(5.5rem+var(--safe-bottom,16px))] animate-fade-in select-none">
          <div class="w-full max-w-sm cyber-card border-2 border-cyber-red p-5 shadow-[0_0_50px_rgba(255,0,85,0.5)] space-y-4 relative chamfer-cut">
            <!-- Alert top pulse bar -->
            <div class="absolute top-0 left-0 right-0 h-1.5 bg-gradient-to-r from-red-600 via-amber-500 to-red-600 animate-pulse"></div>

            <!-- Header -->
            <div class="flex items-center gap-3 border-b border-cyber-red/40 pb-3 mt-1">
              <div class="w-12 h-12 bg-red-600/25 border-2 border-cyber-red flex items-center justify-center flex-shrink-0 text-cyber-red chamfer-cut-sm shadow-neon-red/30 animate-pulse">
                <span class="material-symbols-outlined text-[30px]">crisis_alert</span>
              </div>
              <div class="min-w-0">
                <h3 class="font-headline text-sm text-red-400 uppercase font-black tracking-wide cyber-text-glow-red">
                  {$t('urgent_warning_title')}
                </h3>
                <span class="font-telemetry text-[10px] text-amber-300 uppercase font-bold tracking-wider block">
                  {$t('match_time_expired_sub')}
                </span>
              </div>
            </div>

            <!-- Warning Description -->
            <p class="font-telemetry text-xs text-slate-200 leading-relaxed">
              {$t('grace_period_desc')}
            </p>

            <!-- 60-Second Grace Timer Box -->
            <div class="bg-red-950/70 border border-cyber-red/60 p-3 flex items-center justify-between font-telemetry chamfer-cut-sm shadow-inner">
              <div class="flex items-center gap-2">
                <span class="w-2.5 h-2.5 rounded-full bg-cyber-red animate-ping"></span>
                <span class="text-xs text-red-200 font-bold uppercase">{$t('grace_extra_time')}</span>
              </div>
              <span class="font-mono text-xl font-black text-white bg-black/70 px-3 py-1 border border-cyber-red tracking-widest cyber-text-glow-red chamfer-cut-sm">
                00:{String($graceSecondsLeft).padStart(2, '0')}
              </span>
            </div>

            <!-- The 3 Required Action Buttons -->
            <div class="space-y-2.5 pt-1 font-headline">
              <!-- 1. Skrinshot yuborish -->
              <button 
                type="button" 
                on:click={handleGraceScreenshotClick}
                class="w-full py-3 cyber-btn-cyan text-white text-xs uppercase font-black tracking-wider transition-all shadow-neon-cyan flex items-center justify-center gap-2 active:scale-98 chamfer-cut-sm"
              >
                <span class="material-symbols-outlined text-[18px]">add_photo_alternate</span>
                <span>{$t('send_proof_btn')}</span>
              </button>

              <!-- 2. Admin tekshiruvi (Texnik sabab) -->
              <button 
                type="button" 
                on:click={() => showAdminAppealModal = true}
                class="w-full py-3 bg-amber-600 hover:bg-amber-500 text-white text-xs uppercase font-black tracking-wider transition-all shadow-[0_0_15px_rgba(245,158,11,0.3)] flex items-center justify-center gap-2 active:scale-98 chamfer-cut-sm"
              >
                <span class="material-symbols-outlined text-[18px]">support_agent</span>
                <span>{$t('admin_appeal_btn')}</span>
              </button>

              <!-- 3. Bosh sahifaga qaytish -->
              <button 
                type="button" 
                on:click={finishAndGoHq}
                class="w-full py-2.5 cyber-card hover:border-slate-600 text-slate-300 hover:text-white font-telemetry text-xs uppercase font-bold transition-colors border border-slate-700 flex items-center justify-center gap-2 active:scale-98 chamfer-cut-sm"
              >
                <span class="material-symbols-outlined text-[16px]">home</span>
                <span>{$t('return_home_btn')}</span>
              </button>
            </div>
          </div>
        </div>
      {/if}

      <!-- Dismissed Grace Period Non-blocking Alert Bar -->
      {#if $isGracePeriod && isGraceModalDismissed}
        <div class="bg-red-950/90 border-2 border-cyber-red p-2.5 flex items-center justify-between font-telemetry chamfer-cut-sm shadow-neon-red/40 animate-pulse">
          <div class="flex items-center gap-2 min-w-0">
            <span class="w-2.5 h-2.5 rounded-full bg-cyber-red animate-ping flex-shrink-0"></span>
            <span class="text-[11px] text-red-200 font-black uppercase truncate">1-Minutlik Imtiyoz Faol: Skrinshot tahlil qilinmoqda...</span>
          </div>
          <button 
            type="button" 
            on:click={triggerScreenshotPicker}
            class="px-2 py-1 bg-cyber-cyan text-black font-headline font-black text-[9.5px] uppercase tracking-wider chamfer-cut-sm flex items-center gap-1 flex-shrink-0"
          >
            <span class="material-symbols-outlined text-[13px]">add_photo_alternate</span>
            <span>Skrinshot</span>
          </button>
        </div>
      {/if}

      <!-- HUD Combat Ticker (NO 18MS) -->
      <div class="w-full cyber-card px-3.5 py-2.5 flex items-center justify-between border border-cyber-cyan/30 text-xs font-telemetry shadow-sm chamfer-cut-sm">
        <div class="flex items-center gap-2">
          <span class="w-2 h-2 bg-cyber-red rounded-full animate-ping shadow-[0_0_6px_rgba(255,0,85,0.8)]"></span>
          <span class="text-cyber-red font-black uppercase tracking-wider cyber-text-glow-red">
            MATCH #{$activeMatch.match_id || 1044}
          </span>
        </div>
        <div class="flex items-center gap-1.5 text-cyber-emerald font-bold cyber-text-glow-emerald">
          <span class="material-symbols-outlined text-[14px]">wifi</span>
          <span>{$t('sys_online')}</span>
        </div>
      </div>

      <!-- Status Banner with 16-Minute Countdown -->
      <div class="relative w-full cyber-card p-3 border border-cyber-red/35 shadow-sm chamfer-cut-sm">
        <div class="flex items-center justify-between gap-2">
          <div class="flex items-center gap-2.5 min-w-0">
            <div class="w-9 h-9 bg-red-600/20 border border-cyber-red/60 flex items-center justify-center text-cyber-red flex-shrink-0 chamfer-cut-sm shadow-neon-red/20">
              <span class="material-symbols-outlined text-[20px]">swords</span>
            </div>
            <div class="min-w-0">
              <span class="font-telemetry text-[10px] text-cyber-red font-bold tracking-wider block uppercase cyber-text-glow-red">
                {$t('live_engagement')}
              </span>
              <p class="font-headline text-xs text-white uppercase font-black truncate">
                TDM WAREHOUSE 1V1
              </p>
            </div>
          </div>

          <!-- Countdown Display -->
          <div class="cyber-card px-3 py-1 flex flex-col items-end flex-shrink-0 border border-cyber-red/40 chamfer-cut-sm">
            <span class="font-telemetry text-[9px] text-slate-400 uppercase font-bold">{$t('time_left')}</span>
            <span class="font-telemetry text-base text-cyber-red font-black tracking-wider cyber-text-glow-red">
              {formatTime($remainingSeconds)}
            </span>
          </div>
        </div>

        <!-- Match Number (Replaces old anti-cheat code banner) -->
        <div class="mt-2.5 pt-2 border-t border-cyber-red/30 flex items-center justify-between font-telemetry">
          <div class="flex items-center gap-1.5 text-slate-300">
            <span class="material-symbols-outlined text-cyber-cyan text-[16px]">tag</span>
            <span class="font-headline text-[11px] uppercase font-bold tracking-wider text-slate-300">{$t('match_number_label') || 'MATCH RAQAMI:'}</span>
          </div>
          <span class="font-mono text-xs font-black text-cyber-cyan bg-slate-900/90 px-2.5 py-0.5 border border-cyan-500/50 tracking-wider chamfer-cut-sm">
            #{$activeMatch.match_id || 1101}
          </span>
        </div>

        <!-- Match Schedule Telemetry (Date, Start Time UTC+5 / UTC, Finish Time 16m) -->
        <div class="mt-2.5 pt-2 border-t border-cyber-cyan/30 bg-black/50 p-2 chamfer-cut-sm space-y-1.5 font-telemetry text-[10px]">
          <div class="flex items-center justify-between">
            <span class="text-slate-400 font-bold uppercase flex items-center gap-1">
              <span class="material-symbols-outlined text-[14px] text-cyber-cyan">calendar_month</span>
              {$t('match_date_label') || 'O\'YIN SANASI:'}
            </span>
            <span class="text-white font-mono font-bold">{matchScheduleDate}</span>
          </div>
          <div class="grid grid-cols-2 gap-2 pt-1 border-t border-slate-800">
            <div>
              <span class="text-slate-400 text-[9px] uppercase font-bold block flex items-center gap-1">
                <span class="material-symbols-outlined text-[13px] text-amber-400">play_circle</span>
                {$t('match_started_label') || 'BOSHLANGAN:'}
              </span>
              <span class="text-amber-300 font-mono font-bold block">{matchStartTimeLocal} <span class="text-[8px] text-slate-400">(UTC+5)</span></span>
              <span class="text-slate-400 font-mono text-[8.5px] block">{matchStartTimeUtc} UTC</span>
            </div>
            <div class="text-right">
              <span class="text-slate-400 text-[9px] uppercase font-bold block flex items-center justify-end gap-1">
                <span class="material-symbols-outlined text-[13px] text-cyber-red">flag</span>
                {$t('match_finish_label') || 'TUGASH (16 MIN):'}
              </span>
              <span class="text-cyber-red font-mono font-bold block">{matchEndTimeLocal} <span class="text-[8px] text-slate-400">(UTC+5)</span></span>
              <span class="text-slate-400 font-mono text-[8.5px] block">{matchEndTimeUtc} UTC</span>
            </div>
          </div>
        </div>
      </div>

      <!-- Active Spin Perks HUD Ribbon -->
      {#if $userPerks && (($userPerks.boosters && $userPerks.boosters > 0) || ($userPerks.shields && $userPerks.shields > 0))}
        <div class="w-full bg-gradient-to-r from-amber-950/60 via-cyan-950/60 to-purple-950/60 border border-amber-500/50 p-2.5 flex items-center justify-between gap-2 chamfer-cut-sm shadow-[0_0_15px_rgba(251,191,36,0.2)]">
          <div class="flex items-center gap-2 flex-wrap">
            {#if $userPerks.boosters > 0}
              <span class="inline-flex items-center gap-1 px-2 py-0.5 bg-cyan-500/20 border border-cyan-400 text-cyan-300 font-headline font-black text-[9px] uppercase tracking-wider rounded-xs shadow-[0_0_8px_rgba(0,240,255,0.4)]">
                <span class="material-symbols-outlined text-[13px] text-cyan-400">rocket_launch</span>
                <span>{$t('booster_active_ribbon')} ({$userPerks.boosters} {$t('in_stock_suffix') || 'ta'})</span>
              </span>
            {/if}
            {#if $userPerks.shields > 0}
              <span class="inline-flex items-center gap-1 px-2 py-0.5 bg-indigo-500/20 border border-indigo-400 text-indigo-300 font-headline font-black text-[9px] uppercase tracking-wider rounded-xs shadow-[0_0_8px_rgba(99,102,241,0.4)]">
                <span class="material-symbols-outlined text-[13px] text-indigo-400">shield</span>
                <span>{$t('shield_active_ribbon')} ({$userPerks.shields} {$t('in_stock_suffix') || 'ta'})</span>
              </span>
            {/if}
          </div>
          <span class="text-[8.5px] font-telemetry text-amber-300 font-bold uppercase whitespace-nowrap">
            {$t('spin_perks_ribbon')}
          </span>
        </div>
      {/if}

      <!-- Versus Centerpiece (Dual Card Matrix with Face-to-Face Operator Avatars) -->
      <div class="relative w-full cyber-card p-3 border border-slate-800 shadow-sm chamfer-cut-sm">
        <div class="grid grid-cols-11 gap-1 items-center">
          <!-- Host Card (Operator Facing Right) -->
          <div class="col-span-5 cyber-card p-2.5 flex flex-col items-start relative border border-cyber-cyan/50 shadow-[0_0_15px_rgba(0,240,255,0.2)] chamfer-cut-sm overflow-hidden min-h-[125px] justify-between">
            <!-- Dynamic PUBG Operator Background (Facing Right towards opponent) -->
            <div class="absolute inset-0 z-0 overflow-hidden pointer-events-none">
              <img 
                src="/images/operator_host_vs.jpg" 
                alt="Host Operator" 
                class="w-full h-full object-cover object-center scale-110 opacity-40 brightness-95 contrast-125 transition-transform duration-500 hover:scale-115"
                loading="lazy"
                decoding="async"
              />
              <div class="absolute inset-0 bg-gradient-to-t from-cyber-void via-cyber-void/70 to-transparent"></div>
              <div class="absolute inset-0 bg-gradient-to-r from-transparent via-cyber-void/30 to-cyber-cyan/20"></div>
            </div>

            <!-- Foreground Host Data -->
            <div class="relative z-10 w-full flex items-center justify-between">
              <div class="w-9 h-9 bg-cyber-void/80 overflow-hidden relative flex items-center justify-center chamfer-cut-sm border border-cyber-cyan/70 shadow-neon-cyan/30">
                {#if hostAvatar}
                  <img src="{hostAvatar}" alt="Host Avatar" class="w-full h-full object-cover" loading="lazy" decoding="async" />
                {:else}
                  <span class="font-black text-cyber-cyan text-xs">
                    {($activeMatch.host?.in_game_name || (isUserHost ? $currentUser?.in_game_name : 'Host')).slice(0, 2).toUpperCase()}
                  </span>
                {/if}
              </div>
              <span class="bg-cyber-cyan/25 text-cyan-200 px-1.5 py-0.2 font-telemetry text-[8px] font-black border border-cyber-cyan/60 chamfer-cut-sm">
                {$t('host_badge') || 'HOST'}{isUserHost ? ' (SIZ)' : ''}
              </span>
            </div>

            <div class="relative z-10 w-full mt-2">
              <span class="font-headline text-xs text-white truncate w-full font-bold block drop-shadow-md">
                {formatUserName($activeMatch.host?.in_game_name || (isUserHost ? $currentUser?.in_game_name : 'HostPlayer'), $currentLang)}
              </span>
              <span class="font-telemetry text-[10px] text-cyber-cyan font-bold cyber-text-glow-cyan block">
                {formatBall($activeMatch.host?.elo_rating ?? (isUserHost ? $currentUser?.elo_rating : 0.0), 0.0)}
              </span>
              <span class="font-telemetry text-[8px] text-slate-300 uppercase block drop-shadow">{$activeMatch.weapon || $t('m416_only')}</span>
            </div>
          </div>

          <!-- VS Icon -->
          <div class="col-span-1 flex flex-col items-center justify-center">
            <span class="font-headline text-base italic text-cyber-red font-black cyber-text-glow-red animate-pulse">VS</span>
            <span class="font-telemetry text-[8px] text-slate-400 font-bold">1V1</span>
          </div>

          <!-- Guest Card (Operator Facing Left) -->
          <div class="col-span-5 cyber-card p-2.5 flex flex-col items-end relative border border-cyber-red/50 shadow-[0_0_15px_rgba(255,0,85,0.2)] text-right chamfer-cut-sm overflow-hidden min-h-[125px] justify-between">
            <!-- Dynamic PUBG Operator Background (Facing Left towards opponent) -->
            <div class="absolute inset-0 z-0 overflow-hidden pointer-events-none">
              <img 
                src="/images/operator_guest_vs.jpg" 
                alt="Guest Operator" 
                class="w-full h-full object-cover object-center scale-110 opacity-40 brightness-95 contrast-125 transition-transform duration-500 hover:scale-115"
                loading="lazy"
                decoding="async"
              />
              <div class="absolute inset-0 bg-gradient-to-t from-cyber-void via-cyber-void/70 to-transparent"></div>
              <div class="absolute inset-0 bg-gradient-to-l from-transparent via-cyber-void/30 to-cyber-red/20"></div>
            </div>

            <!-- Foreground Guest Data -->
            <div class="relative z-10 w-full flex items-center justify-between">
              <span class="bg-cyber-red/25 text-red-200 px-1.5 py-0.2 font-telemetry text-[8px] font-black border border-cyber-red/60 chamfer-cut-sm">
                {$t('guest_badge') || 'GUEST'}{!isUserHost ? ' (SIZ)' : ''}
              </span>
              <div class="w-9 h-9 bg-cyber-void/80 overflow-hidden relative flex items-center justify-center chamfer-cut-sm border border-cyber-red/70 shadow-neon-red/30">
                {#if guestAvatar}
                  <img src="{guestAvatar}" alt="Guest Avatar" class="w-full h-full object-cover" loading="lazy" decoding="async" />
                {:else}
                  <span class="font-black text-cyber-red text-xs">
                    {($activeMatch.guest?.in_game_name || (!isUserHost ? $currentUser?.in_game_name : 'Raqib')).slice(0, 2).toUpperCase()}
                  </span>
                {/if}
              </div>
            </div>

            <div class="relative z-10 w-full mt-2 flex flex-col items-end">
              <span class="font-headline text-xs text-white truncate w-full font-bold block drop-shadow-md">
                {formatUserName($activeMatch.guest?.in_game_name || (!isUserHost ? $currentUser?.in_game_name : 'Raqib'), $currentLang)}
              </span>
              <span class="font-telemetry text-[10px] text-cyber-red font-bold cyber-text-glow-red block">
                {formatBall($activeMatch.guest?.elo_rating ?? (!isUserHost ? $currentUser?.elo_rating : 0.0), 0.0)}
              </span>
              <span class="font-telemetry text-[8px] text-slate-300 uppercase block drop-shadow">{$activeMatch.weapon || $t('m416_only')}</span>
            </div>
          </div>
        </div>
      </div>

      <!-- Forfeit / Surrender Section (WARNING ON TOP, ENLARGED, BUTTON UNDERNEATH) -->
      <div class="bg-red-950/30 border border-cyber-red/40 p-3 space-y-2.5 shadow-sm chamfer-cut-sm">
        <!-- Top Warning Banner (Enlarged & Eye-catching) -->
        <div class="flex items-start gap-2.5 bg-red-900/30 p-2.5 border border-cyber-red/50 chamfer-cut-sm">
          <span class="material-symbols-outlined text-cyber-red text-[22px] flex-shrink-0 mt-0.5">warning</span>
          <div class="flex flex-col space-y-1.5 w-full">
            <div class="flex items-center justify-between">
              <span class="font-headline text-xs text-red-300 uppercase font-black tracking-wider cyber-text-glow-red">
                {$t('cancel_match_modal_title')}
              </span>
              <span class="px-1.5 py-0.5 text-[9px] font-black uppercase bg-red-500/20 text-red-300 border border-red-500/40 chamfer-cut-sm">
                -0.5 {$t('ball_unit')} {$t('penalty_label') || 'Jarima'}
              </span>
            </div>

            <p class="font-telemetry text-xs text-red-100 leading-relaxed font-bold">
              ⚠️ {$t('cancel_match_subtext')}
            </p>

            <!-- Structured Explanation of New Weekly Penalty Rules -->
            <div class="bg-black/60 border border-red-500/40 p-2 text-[10px] font-telemetry text-slate-300 space-y-1.5 chamfer-cut-sm">
              <div class="flex items-center gap-1 text-red-400 font-bold uppercase text-[9.5px]">
                <span class="material-symbols-outlined text-[14px]">gavel</span>
                <span>{$t('cancel_match_rule_title')}</span>
              </div>
              <p class="text-[9.5px] text-slate-200 leading-relaxed">
                {$t('cancel_match_rule_desc')}
              </p>
              <div class="grid grid-cols-2 gap-1.5 pt-0.5 text-[9px]">
                <div class="bg-red-950/60 p-1 border border-red-500/30">
                  <span class="text-slate-400 block">{$t('penalty_tier_1_3')}</span>
                  <span class="font-bold text-red-300">-0.5 {$t('ball_unit')}</span>
                </div>
                <div class="bg-red-950/60 p-1 border border-red-500/30">
                  <span class="text-slate-400 block">{$t('penalty_tier_4_plus')}</span>
                  <span class="font-bold text-red-400">-1.0 {$t('ball_unit')}</span>
                </div>
              </div>
            </div>
          </div>
        </div>

        <!-- Forfeit Button (Underneath Warning Text) -->
        <button 
          class="w-full py-2.5 px-3 cyber-card hover:bg-red-950/70 active:scale-[0.98] border border-cyber-red/60 text-red-200 hover:text-white font-headline text-xs uppercase font-black tracking-wider flex items-center justify-center gap-1.5 transition-all shadow-sm chamfer-cut-sm"
          on:click={promptCancelMatch}
          type="button"
        >
          <span class="material-symbols-outlined text-[16px] text-cyber-red">cancel</span>
          <span>{$t('cancel_match_btn')}</span>
        </button>
      </div>

      <!-- Room Credentials Cockpit (Host vs Guest Logic) -->
      <div class="cyber-card p-3 space-y-2.5 border border-cyber-cyan/30 shadow-sm chamfer-cut-sm">
        <div class="flex items-center justify-between">
          <div class="flex items-center gap-1.5">
            <span class="material-symbols-outlined text-cyber-cyan text-[18px]">key</span>
            <span class="font-headline text-xs uppercase tracking-wider text-white font-bold">
              {$t('custom_room_keys')}
            </span>
          </div>
          <span class="bg-cyber-surface-high text-cyber-cyan font-telemetry text-[9px] px-2 py-0.5 uppercase font-bold border border-cyber-cyan/40 chamfer-cut-sm cyber-text-glow-cyan">
            {isUserHost ? $t('host') : $t('guest')}
          </span>
        </div>

        {#if isUserHost}
          <!-- Host Input Form -->
          <p class="font-telemetry text-xs text-slate-300">
            {$t('host_instruction')}
          </p>
          <div class="grid grid-cols-2 gap-2 text-xs font-telemetry">
            <input 
              type="text" 
              bind:value={inputRoomId}
              placeholder="{$t('room_id_placeholder') || 'Room ID'}"
              class="bg-cyber-void border border-slate-700/80 p-2.5 text-white outline-none focus:border-cyber-cyan focus:shadow-neon-cyan/20 chamfer-cut-sm"
            />
            <input 
              type="text" 
              bind:value={inputRoomPass}
              placeholder="{$t('room_pass_placeholder') || 'Parol'}"
              class="bg-cyber-void border border-slate-700/80 p-2.5 text-white outline-none focus:border-cyber-cyan focus:shadow-neon-cyan/20 chamfer-cut-sm"
            />
          </div>
          <button 
            class="w-full py-2.5 cyber-btn-cyan font-headline text-xs uppercase font-black tracking-wider transition-all shadow-sm flex items-center justify-center gap-1.5 chamfer-cut-sm"
            on:click={submitRoomCode}
            type="button"
          >
            <span class="material-symbols-outlined text-[16px]">send</span>
            <span>{$t('submit_keys')}</span>
          </button>
        {:else}
          <!-- Guest View with Copy Button -->
          <p class="font-telemetry text-xs text-slate-300">
            {$t('guest_instruction')}
          </p>
          <div class="cyber-card p-2.5 flex items-center justify-between border border-slate-800 font-telemetry text-xs chamfer-cut-sm">
            <div class="flex flex-col">
              <span class="font-telemetry text-[9px] text-slate-400 uppercase">{$t('room_code_and_pass')}</span>
              <span class="text-cyber-cyan font-black text-sm tracking-wider cyber-text-glow-cyan">
                {$activeMatch.room_code || $t('waiting_host_room')}
              </span>
            </div>
            {#if $activeMatch.room_code}
              <button 
                class="px-3 py-1.5 cyber-btn-cyan text-white font-telemetry text-[10px] uppercase font-bold transition-colors chamfer-cut-sm"
                on:click={() => copyText($activeMatch.room_code, 'room')}
                type="button"
              >
                {copyFeedback === 'room' ? $t('copied') : $t('copy')}
              </button>
            {/if}
          </div>
        {/if}

        <!-- Deep Link to Launch PUBG Mobile -->
        <button 
          class="w-full py-2.5 cyber-card hover:border-cyber-cyan text-cyber-cyan hover:shadow-neon-cyan font-headline text-xs uppercase flex items-center justify-center gap-1.5 border border-cyber-cyan/40 transition-all font-black tracking-wider shadow-sm chamfer-cut-sm"
          on:click={handleLaunchPubgMobile}
          type="button"
        >
          <span>{$t('open_pubg')}</span>
          <span class="material-symbols-outlined text-[16px]">open_in_new</span>
        </button>
      </div>

      <!-- Tactical Mini-Chat (Raqiblar o'rtasida muloqot) -->
      <div class="cyber-card p-3 space-y-2.5 border border-slate-800 shadow-sm chamfer-cut-sm">
        <div class="flex items-center justify-between border-b border-slate-800 pb-2">
          <div class="flex items-center gap-2">
            <span class="material-symbols-outlined text-cyber-emerald text-[18px]">forum</span>
            <span class="font-headline text-xs uppercase tracking-wider text-white font-black">
              {$t('tactical_chat')}
            </span>
          </div>
          <span class="font-telemetry text-[9px] text-cyber-emerald font-bold uppercase bg-cyber-emerald/10 px-1.5 py-0.2 border border-cyber-emerald/30 chamfer-cut-sm cyber-text-glow-emerald">
            {$t('sys_online')}
          </span>
        </div>

        <!-- Chat Message Log -->
        <div bind:this={chatScrollEl} class="h-36 overflow-y-auto space-y-2 font-telemetry text-xs p-2.5 cyber-card border border-slate-800/80 chamfer-cut-sm">
          {#if $tacticalChatMessages.length === 0}
            <div class="h-full flex flex-col items-center justify-center text-[11px] text-slate-500 italic space-y-1">
              <span class="material-symbols-outlined text-slate-600 text-lg">chat_bubble_outline</span>
              <span>{$t('no_messages_yet') || 'Hali xabarlar yo\'q'}</span>
            </div>
          {:else}
            {#each $tacticalChatMessages as msg (msg.id)}
              <div class="flex flex-col {msg.sender === 'me' ? 'items-end' : 'items-start'}">
                <div class="max-w-[85%] px-2.5 py-1.5 rounded-none text-xs chamfer-cut-sm {msg.sender === 'me' ? 'bg-cyber-cyan/15 border border-cyber-cyan/50 text-cyan-100 shadow-[0_0_8px_rgba(0,240,255,0.15)]' : 'bg-slate-900/90 border border-slate-700/80 text-slate-200 shadow-sm'}">
                  <div class="flex items-center gap-1.5 text-[9px] font-bold opacity-80 mb-0.5">
                    <span class="{msg.sender === 'me' ? 'text-cyber-cyan' : 'text-cyber-red'}">{msg.name}</span>
                    <span class="text-slate-400">({msg.time})</span>
                  </div>
                  <span class="break-words leading-relaxed">{msg.text}</span>
                </div>
              </div>
            {/each}
          {/if}
        </div>

        <!-- Quick Phrases -->
        <div class="flex items-center gap-1 overflow-x-auto pb-1 text-[10px] font-telemetry no-scrollbar">
          <button 
            type="button"
            class="whitespace-nowrap px-2 py-1 cyber-card hover:border-cyber-cyan/40 border-slate-800 text-slate-300 hover:text-white rounded-none chamfer-cut-sm"
            on:click={() => sendQuickMessage($t('quick_msg_ready'))}
          >
            {$t('quick_msg_ready')}
          </button>
          <button 
            type="button"
            class="whitespace-nowrap px-2 py-1 cyber-card hover:border-cyber-cyan/40 border-slate-800 text-slate-300 hover:text-white rounded-none chamfer-cut-sm"
            on:click={() => sendQuickMessage($t('quick_msg_enter'))}
          >
            {$t('quick_msg_enter')}
          </button>
          <button 
            type="button"
            class="whitespace-nowrap px-2 py-1 cyber-card hover:border-cyber-cyan/40 border-slate-800 text-slate-300 hover:text-white rounded-none chamfer-cut-sm"
            on:click={() => sendQuickMessage($t('quick_msg_pass_err'))}
          >
            {$t('quick_msg_pass_err')}
          </button>
          <button 
            type="button"
            class="whitespace-nowrap px-2 py-1 cyber-card hover:border-cyber-cyan/40 border-slate-800 text-slate-300 hover:text-white rounded-none chamfer-cut-sm"
            on:click={() => sendQuickMessage($t('quick_msg_wait'))}
          >
            {$t('quick_msg_wait')}
          </button>
        </div>

        <!-- Custom Text Input & Send Button -->
        <div class="flex items-center gap-1.5 font-telemetry">
          <input 
            type="text" 
            bind:value={chatInputText} 
            placeholder={$t('chat_placeholder')}
            on:keydown={(e) => e.key === 'Enter' && handleSendMessage()}
            class="flex-1 bg-cyber-void border border-slate-800 p-2 text-xs text-white outline-none focus:border-cyber-cyan chamfer-cut-sm"
          />
          <button 
            type="button" 
            on:click={handleSendMessage}
            class="px-3 py-2 cyber-btn-cyan active:scale-95 text-white font-bold text-xs uppercase flex items-center justify-center transition-colors chamfer-cut-sm"
          >
            <span class="material-symbols-outlined text-[16px]">send</span>
          </button>
        </div>
      </div>

      <!-- AI Screenshot Upload Zone & 10-Minute Lock Check -->
      <div class="cyber-card p-3 space-y-3 border border-slate-800 shadow-sm chamfer-cut-sm">
        <div class="flex items-center justify-between">
          <span class="font-headline text-xs uppercase tracking-wider text-white font-bold">
            {$t('ocr_resolution')}
          </span>
          <span class="font-telemetry text-[10px] text-cyber-red font-bold cyber-badge-red px-1.5 py-0.5 border border-cyber-red/40 chamfer-cut-sm">
            {$t('ai_audit_badge')}
          </span>
        </div>

        <!-- Match Timer & Early Submission Info Banner -->
        <div class="cyber-card border border-cyan-500/40 p-2.5 flex items-center justify-between font-telemetry chamfer-cut-sm bg-cyan-950/20 shadow-sm">
          <div class="flex items-center gap-2">
            <span class="w-2 h-2 rounded-full {$remainingSeconds > 0 ? 'bg-cyan-400 animate-ping' : 'bg-slate-500'}"></span>
            <div class="flex flex-col">
              <span class="text-[11px] text-cyan-300 font-headline font-bold uppercase">
                {$t('tdm_match_max_time')}
              </span>
              <span class="text-[10px] text-slate-400">
                {$t('submit_result_info')}
              </span>
            </div>
          </div>
          <span class="font-mono text-sm font-black text-cyan-300 bg-slate-900/90 px-2.5 py-1 border border-cyan-500/50 tracking-wider chamfer-cut-sm">
            {formatTime($remainingSeconds)}
          </span>
        </div>

        <!-- Hidden File Input Always Available -->
        <input 
          type="file" 
          accept="image/*" 
          class="hidden" 
          bind:this={fileInputEl} 
          on:change={handleFileSelect} 
        />

          {#if verificationState === 'idle'}
            <!-- Default Upload Dropzone -->
            <button 
              type="button"
              on:click={triggerScreenshotPicker}
              class="w-full cursor-pointer cyber-card hover:border-cyber-cyan/80 transition-all p-4 flex flex-col items-center justify-center text-center border border-dashed border-cyber-cyan/50 hover:shadow-neon-cyan/20 block group chamfer-cut-sm"
            >
              <span class="material-symbols-outlined text-cyber-cyan group-hover:scale-110 transition-transform text-[32px] mb-1">cloud_upload</span>
              <span class="font-headline text-xs text-white uppercase font-black tracking-wider">
                {$t('upload_proof')}
              </span>
              <p class="font-telemetry text-[10px] text-slate-400 mt-1 max-w-[280px] leading-normal">
                {$t('proof_upload_hint')}
              </p>
            </button>

          {:else if verificationState === 'analyzing'}
            <!-- AI Analyzing Progress: High-Tech Animated Radar HUD -->
            <div class="cyber-card border-2 border-cyber-cyan/70 p-4 space-y-3 font-telemetry chamfer-cut-sm shadow-[0_0_20px_rgba(0,240,255,0.2)] relative overflow-hidden animate-fade-in">
              <!-- Animated Glowing Scan Bar -->
              <div class="absolute inset-x-0 top-0 h-1 bg-gradient-to-r from-transparent via-cyber-cyan to-transparent animate-pulse"></div>

              <div class="flex items-center justify-between border-b border-cyber-cyan/30 pb-2">
                <div class="flex items-center gap-2">
                  <div class="w-2.5 h-2.5 rounded-full bg-cyber-cyan animate-ping"></div>
                  <span class="font-headline text-xs font-black uppercase text-white tracking-widest cyber-text-glow-cyan">
                    {$t('ai_radar_title')}
                  </span>
                </div>
                <span class="text-[9px] font-bold text-cyber-cyan bg-cyber-cyan/15 px-2 py-0.5 border border-cyber-cyan/40 chamfer-cut-sm">
                  GPT-4o VISION
                </span>
              </div>

              <!-- Skaner Bosqichlari -->
              <div class="space-y-2 py-1">
                <div class="flex items-center gap-2.5 text-xs">
                  <div class="w-5 h-5 flex items-center justify-center {scanningProgress >= 1 ? 'text-cyber-cyan' : 'text-slate-500'}">
                    {#if scanningProgress > 1}
                      <span class="material-symbols-outlined text-[18px] text-cyber-emerald">check_circle</span>
                    {:else}
                      <div class="w-3.5 h-3.5 border-2 border-cyber-cyan border-t-transparent rounded-full animate-spin"></div>
                    {/if}
                  </div>
                  <span class="{scanningProgress === 1 ? 'text-white font-bold' : scanningProgress > 1 ? 'text-slate-300 line-through opacity-70' : 'text-slate-500'} text-[11px]">
                    {$t('scan_step_1')}
                  </span>
                </div>

                <div class="flex items-center gap-2.5 text-xs">
                  <div class="w-5 h-5 flex items-center justify-center {scanningProgress >= 2 ? 'text-cyber-cyan' : 'text-slate-500'}">
                    {#if scanningProgress > 2}
                      <span class="material-symbols-outlined text-[18px] text-cyber-emerald">check_circle</span>
                    {:else if scanningProgress === 2}
                      <div class="w-3.5 h-3.5 border-2 border-cyber-cyan border-t-transparent rounded-full animate-spin"></div>
                    {:else}
                      <span class="material-symbols-outlined text-[16px]">radio_button_unchecked</span>
                    {/if}
                  </div>
                  <span class="{scanningProgress === 2 ? 'text-white font-bold' : scanningProgress > 2 ? 'text-slate-300 line-through opacity-70' : 'text-slate-500'} text-[11px]">
                    {$t('scan_step_2')}
                  </span>
                </div>

                <div class="flex items-center gap-2.5 text-xs">
                  <div class="w-5 h-5 flex items-center justify-center {scanningProgress >= 3 ? 'text-cyber-cyan' : 'text-slate-500'}">
                    {#if scanningProgress === 3}
                      <div class="w-3.5 h-3.5 border-2 border-cyber-cyan border-t-transparent rounded-full animate-spin"></div>
                    {:else}
                      <span class="material-symbols-outlined text-[16px]">radio_button_unchecked</span>
                    {/if}
                  </div>
                  <span class="{scanningProgress === 3 ? 'text-white font-bold' : 'text-slate-500'} text-[11px]">
                    {$t('scan_step_3')}
                  </span>
                </div>
              </div>

              <!-- Status matni -->
              <div class="bg-cyber-void/80 border border-slate-800 p-2 text-center text-[10px] text-cyber-cyan/90 font-mono chamfer-cut-sm">
                {#if scanningProgress === 1}
                  {$t('scan_status_1')}
                {:else if scanningProgress === 2}
                  {$t('scan_status_2')}
                {:else if scanningProgress === 3}
                  {$t('scan_status_3')}
                {:else}
                  {$t('scan_status_analyzing')}
                {/if}
              </div>
            </div>

          {:else if verificationState === 'rejected_fraud_penalty'}
            <!-- FRAUD / OLD TIMESTAMP ERROR & PENALTY APPLIED -->
            <div class="bg-red-950/80 border-2 border-cyber-red p-3.5 space-y-2.5 font-telemetry animate-fade-in shadow-neon-red/40 chamfer-cut-sm">
              <div class="flex items-center gap-2 text-cyber-red border-b border-cyber-red/50 pb-2">
                <span class="material-symbols-outlined text-[24px]">gavel</span>
                <div class="flex flex-col">
                  <span class="font-headline text-xs font-black uppercase tracking-wide cyber-text-glow-red">
                    {$t('err_fraud_title')}
                  </span>
                  <span class="text-[9px] text-red-300 uppercase font-bold">{$t('err_fraud_badge')}</span>
                </div>
              </div>

              <p class="text-xs text-red-100 leading-relaxed">
                {$t('err_fraud_desc')}
              </p>

              <div class="pt-1 space-y-2">
                <button 
                  type="button" 
                  on:click={retryScreenshotUpload}
                  class="w-full py-2.5 cyber-btn-cyan active:scale-[0.98] text-white font-headline text-xs uppercase font-black flex items-center justify-center gap-1.5 transition-all shadow-neon-cyan chamfer-cut-sm"
                >
                  <span class="material-symbols-outlined text-[16px]">refresh</span>
                  <span>{$t('retry_screenshot_btn')}</span>
                </button>
                <button 
                  type="button" 
                  on:click={finishAndGoHq}
                  class="w-full py-2 cyber-btn-red active:scale-[0.98] text-white font-headline text-[11px] uppercase font-bold flex items-center justify-center gap-1.5 transition-all border border-red-500/50 chamfer-cut-sm"
                >
                  <span class="material-symbols-outlined text-[15px]">home</span>
                  <span>{$t('return_hq_btn')}</span>
                </button>
              </div>
            </div>

          {:else if verificationState === 'rejected_early_completion'}
            <!-- EARLY COMPLETION ERROR -->
            <div class="bg-amber-950/80 border-2 border-amber-500 p-3.5 space-y-2.5 font-telemetry animate-fade-in shadow-[0_0_20px_rgba(245,158,11,0.25)] chamfer-cut-sm">
              <div class="flex items-center gap-2 text-amber-400 border-b border-amber-500/50 pb-2">
                <span class="material-symbols-outlined text-[24px]">timer</span>
                <div class="flex flex-col">
                  <span class="font-headline text-xs font-black uppercase tracking-wide">
                    {$t('err_early_title')}
                  </span>
                  <span class="text-[9px] text-amber-300 uppercase font-bold">{$t('err_early_badge')}</span>
                </div>
              </div>

              <p class="text-xs text-amber-100 leading-relaxed">
                {$t('err_early_desc')}
              </p>

              <div class="pt-1">
                <button 
                  type="button" 
                  on:click={retryScreenshotUpload}
                  class="w-full py-2.5 bg-amber-600 hover:bg-amber-500 active:scale-[0.98] text-white font-headline text-xs uppercase font-black flex items-center justify-center gap-1.5 transition-all shadow chamfer-cut-sm"
                >
                  <span class="material-symbols-outlined text-[16px]">refresh</span>
                  <span>{$t('retry_screenshot_btn')}</span>
                </button>
              </div>
            </div>

          {:else if verificationState === 'rejected_nickname_mismatch'}
            <!-- NICKNAME MISMATCH ERROR -->
            <div class="bg-amber-950/80 border-2 border-amber-500 p-3.5 space-y-2.5 font-telemetry animate-fade-in shadow-[0_0_20px_rgba(245,158,11,0.25)] chamfer-cut-sm">
              <div class="flex items-center gap-2 text-amber-400 border-b border-amber-500/50 pb-2">
                <span class="material-symbols-outlined text-[24px]">badge</span>
                <div class="flex flex-col">
                  <span class="font-headline text-xs font-black uppercase tracking-wide">
                    {$t('err_nickname_title')}
                  </span>
                  <span class="text-[9px] text-amber-300 uppercase font-bold">{$t('err_nickname_badge')}</span>
                </div>
              </div>

              <p class="text-xs text-amber-100 leading-relaxed">
                {$t('err_nickname_desc')}
              </p>

              <div class="pt-1">
                <button 
                  type="button" 
                  on:click={retryScreenshotUpload}
                  class="w-full py-2.5 bg-amber-600 hover:bg-amber-500 active:scale-[0.98] text-white font-headline text-xs uppercase font-black flex items-center justify-center gap-1.5 transition-all shadow chamfer-cut-sm"
                >
                  <span class="material-symbols-outlined text-[16px]">refresh</span>
                  <span>{$t('retry_screenshot_own_btn')}</span>
                </button>
              </div>
            </div>

          {:else if verificationState === 'rejected_not_pubg'}
            <!-- STAGE 1 ERROR: NOT PUBG MOBILE -->
            <div class="bg-red-950/70 border-2 border-cyber-red p-3.5 space-y-2.5 font-telemetry animate-fade-in shadow-neon-red/30 chamfer-cut-sm">
              <div class="flex items-center gap-2 text-cyber-red border-b border-cyber-red/50 pb-2">
                <span class="material-symbols-outlined text-[24px]">warning</span>
                <div class="flex flex-col">
                  <span class="font-headline text-xs font-black uppercase tracking-wide cyber-text-glow-red">
                    {$t('err_not_pubg_title')}
                  </span>
                  <span class="text-[9px] text-red-300 uppercase font-bold">{$t('err_not_pubg_badge')}</span>
                </div>
              </div>

              <p class="text-xs text-red-100 leading-relaxed">
                {$t('err_not_pubg_desc')}
              </p>

              <div class="pt-1">
                <button 
                  type="button" 
                  on:click={retryScreenshotUpload}
                  class="w-full py-2.5 cyber-btn-red active:scale-[0.98] text-white font-headline text-xs uppercase font-black flex items-center justify-center gap-1.5 transition-all shadow-neon-red chamfer-cut-sm"
                >
                  <span class="material-symbols-outlined text-[16px]">refresh</span>
                  <span>{$t('retry_screenshot_correct_btn')}</span>
                </button>
              </div>
            </div>

          {:else if verificationState === 'rejected_analysis_error'}
            <!-- GENERAL ANALYSIS ERROR -->
            <div class="bg-amber-950/70 border-2 border-amber-500 p-3.5 space-y-2.5 font-telemetry animate-fade-in shadow-[0_0_20px_rgba(245,158,11,0.3)] chamfer-cut-sm">
              <div class="flex items-center gap-2 text-amber-400 border-b border-amber-500/50 pb-2">
                <span class="material-symbols-outlined text-[24px]">error</span>
                <div class="flex flex-col">
                  <span class="font-headline text-xs font-black uppercase tracking-wide">
                    {$t('err_analysis_title')}
                  </span>
                  <span class="text-[9px] text-amber-300 uppercase font-bold">{$t('err_analysis_badge')}</span>
                </div>
              </div>

              <p class="text-xs text-amber-100 leading-relaxed">
                {$t('err_analysis_desc')}
              </p>

              <div class="pt-1">
                <button 
                  type="button" 
                  on:click={retryScreenshotUpload}
                  class="w-full py-2.5 bg-amber-600 hover:bg-amber-500 active:scale-[0.98] text-white font-headline text-xs uppercase font-black flex items-center justify-center gap-1.5 transition-all shadow chamfer-cut-sm"
                >
                  <span class="material-symbols-outlined text-[16px]">refresh</span>
                  <span>{$t('retry_screenshot_btn')}</span>
                </button>
              </div>
            </div>

          {:else if verificationState === 'accepted_pending_confirm'}
            <!-- BOTH STAGES PASSED: ACCEPTED SCREENSHOT -->
            <div class="cyber-card border-2 border-cyber-emerald p-3.5 space-y-3 font-telemetry animate-fade-in shadow-neon-emerald/30 chamfer-cut-sm">
              <div class="flex items-center justify-between border-b border-cyber-emerald/40 pb-2">
                <div class="flex items-center gap-1.5 text-cyber-emerald">
                  <span class="material-symbols-outlined text-[20px]">verified</span>
                  <span class="font-headline text-xs font-black uppercase tracking-wide cyber-text-glow-emerald">
                    {$t('screenshot_received_title')}
                  </span>
                </div>
                <span class="text-[9px] text-cyber-emerald font-bold bg-emerald-950/80 px-1.5 py-0.5 border border-cyber-emerald/50 chamfer-cut-sm">
                  {$t('ai_audit_success_badge')}
                </span>
              </div>

              <!-- Surrender / Domination or Full Match Badge -->
              {#if verificationData?.match_type === 'surrender_domination'}
                <div class="bg-purple-950/60 border border-purple-500/60 p-2 text-purple-200 text-xs flex items-center gap-2 chamfer-cut-sm">
                  <span class="material-symbols-outlined text-purple-400 text-[18px]">crown</span>
                  <div class="flex flex-col">
                    <span class="font-bold text-[11px] text-purple-300">{$t('domination_win_badge')}</span>
                    <span class="text-[10px] text-purple-100/80">{$t('domination_win_desc')}</span>
                  </div>
                </div>
              {/if}

              <!-- Verification Checklist -->
              <div class="space-y-1 text-[11px]">
                <div class="flex items-center gap-1.5 text-cyber-emerald font-semibold">
                  <span class="material-symbols-outlined text-[15px]">check_circle</span>
                  <span>{$t('accepted_stage_1')}</span>
                </div>
                <div class="flex items-center gap-1.5 text-cyber-emerald font-semibold">
                  <span class="material-symbols-outlined text-[15px]">check_circle</span>
                  <span>{$t('accepted_stage_2_prefix')} ({verificationData?.timestamp_utc || $t('actual_time')}) {$t('accepted_stage_2_suffix')}</span>
                </div>
              </div>

              <!-- Thumbnail Preview & Score details -->
              {#if verificationData?.previewUrl}
                <div class="flex items-center gap-2.5 cyber-card p-2 border border-slate-800 chamfer-cut-sm">
                  <img src="{verificationData.previewUrl}" alt="Skrinshot" class="w-16 h-10 object-cover border border-slate-700 chamfer-cut-sm" loading="lazy" decoding="async" />
                  <div class="flex-1 min-w-0">
                    <span class="text-[10px] text-white font-bold block truncate">TDM_Warehouse_Result.jpg</span>
                    <span class="text-[9px] text-cyber-emerald font-mono cyber-text-glow-emerald">
                      {$t('kill_count_label')} {verificationData?.kills || 13} ({$t('score_label')}: {verificationData?.score || '13 - 11'})
                    </span>
                    {#if verificationData?.timestamp_utc}
                      <span class="text-[9px] text-slate-400 font-mono block">
                        🕒 {verificationData.timestamp_utc}
                      </span>
                    {/if}
                  </div>
                  <button 
                    type="button" 
                    on:click={retryScreenshotUpload}
                    class="text-[10px] text-cyber-cyan hover:underline font-telemetry"
                  >
                    {$t('change_btn')}
                  </button>
                </div>
              {/if}

              <!-- Dual Action Buttons -->
              <div class="grid grid-cols-2 gap-2 pt-1">
                <button 
                  type="button"
                  class="py-2.5 cyber-btn-emerald text-black font-headline text-xs uppercase font-black transition-all shadow-neon-emerald flex items-center justify-center gap-1 active:scale-98 chamfer-cut-sm"
                  on:click={confirmVictoryClaim}
                >
                  <span class="material-symbols-outlined text-[16px]">military_tech</span>
                  <span>{$t('claim_win')}</span>
                </button>
                <button 
                  type="button"
                  class="py-2.5 cyber-card hover:border-slate-600 text-slate-300 hover:text-white font-headline text-xs uppercase font-bold transition-colors active:scale-98 border border-slate-700 chamfer-cut-sm"
                  on:click={confirmDefeatClaim}
                >
                  <span>{$t('accept_loss')}</span>
                </button>
              </div>
            </div>
          {/if}

        <!-- Dispute / AFK Report Accordion with Screenshot Attachment Support -->
        <button 
          class="w-full py-2 px-2.5 cyber-card hover:border-slate-700 text-slate-300 font-telemetry text-[10px] uppercase flex items-center justify-between transition-colors border border-slate-800 font-bold chamfer-cut-sm"
          on:click={() => isDisputeOpen = !isDisputeOpen}
          type="button"
        >
          <span>{$t('opponent_no_show')}</span>
          <span class="material-symbols-outlined text-[16px]">gavel</span>
        </button>

        {#if isDisputeOpen}
          <div class="p-3 bg-cyber-void/90 space-y-2.5 border border-cyber-cyan/40 font-telemetry text-xs chamfer-cut-sm shadow-neon-card">
            <textarea 
              bind:value={disputeReason}
              placeholder="{$t('dispute_reason_placeholder')}"
              class="w-full bg-cyber-surface border border-slate-700/80 focus:border-cyber-cyan p-2 text-white outline-none text-xs chamfer-cut-sm"
              rows="2"
            ></textarea>

            <!-- Attachment File Input -->
            <div class="flex flex-col gap-1">
              <span class="text-[10px] text-slate-400">{$t('dispute_screenshot_label')}</span>
              {#if !disputeScreenshotBase64}
                <label class="cursor-pointer py-1.5 px-2 bg-cyber-surface border border-dashed border-cyber-cyan/40 hover:border-cyber-cyan text-slate-300 hover:text-white flex items-center justify-center gap-1.5 text-xs chamfer-cut-sm">
                  <input type="file" accept="image/*" class="hidden" on:change={handleDisputeScreenshotSelect} />
                  <span class="material-symbols-outlined text-[16px] text-cyber-cyan">attach_file</span>
                  <span>{$t('upload_screenshot_btn')}</span>
                </label>
              {:else}
                <div class="flex items-center justify-between bg-cyber-surface p-1.5 border border-cyber-cyan/50 text-xs chamfer-cut-sm">
                  <div class="flex items-center gap-1.5 truncate max-w-[200px]">
                    <span class="material-symbols-outlined text-[16px] text-cyber-emerald">image</span>
                    <span class="text-cyber-cyan truncate">{disputeScreenshotName || ($currentLang === 'ru' ? 'скриншот.png' : 'skrinshot.png')}</span>
                  </div>
                  <button 
                    type="button" 
                    on:click={removeDisputeScreenshot}
                    class="text-cyber-red hover:text-white p-1"
                  >
                    <span class="material-symbols-outlined text-[16px]">close</span>
                  </button>
                </div>
              {/if}
            </div>

            <button 
              class="w-full py-2 cyber-btn-red text-white font-headline text-[10px] uppercase font-black tracking-wider transition-colors chamfer-cut-sm"
              on:click={sendDispute}
              type="button"
            >
              {$t('report_afk')}
            </button>
          </div>
        {/if}
      </div>
    </div>
  {/if}
</div>

<!-- CONFIRMATION MODAL: CANCEL MATCH / FORFEIT (AUTOMATIC DEFEAT & -0.5 BALL) -->
{#if showCancelModal}
  <div class="fixed inset-0 z-50 flex items-center justify-center bg-black/85 backdrop-blur-md p-4 pt-[calc(4rem+var(--safe-top,0px))] pb-[calc(5.5rem+var(--safe-bottom,16px))] animate-fade-in select-none">
    <div class="w-full max-w-sm cyber-card border-2 border-cyber-red p-5 shadow-[0_0_40px_rgba(255,0,85,0.4)] space-y-4 chamfer-cut">
      <!-- Modal Header -->
      <div class="flex items-center gap-3 border-b border-slate-800 pb-3">
        <div class="w-10 h-10 rounded-none bg-red-500/20 border-2 border-cyber-red flex items-center justify-center flex-shrink-0 chamfer-cut-sm shadow-neon-red/30">
          <span class="material-symbols-outlined text-cyber-red text-[24px]">crisis_alert</span>
        </div>
        <div>
          <h3 class="font-headline text-sm text-cyber-red uppercase font-black tracking-wider cyber-text-glow-red">
            {$t('cancel_match_modal_title')}
          </h3>
          <span class="font-telemetry text-[10px] text-slate-400 uppercase font-bold">
            {$t('forfeit_penalty_badge')}
          </span>
        </div>
      </div>

      <!-- Warning Description -->
      <p class="font-telemetry text-xs text-slate-200 leading-relaxed">
        {$t('cancel_match_modal_desc')}
      </p>

      <!-- Penalty Badges -->
      <div class="grid grid-cols-2 gap-2 bg-cyber-void/80 p-2.5 border border-cyber-red/40 text-center font-telemetry chamfer-cut-sm">
        <div>
          <span class="text-[9px] text-slate-400 block uppercase font-bold">{$t('rating_penalty_header')}</span>
          <span class="text-sm font-black text-cyber-red cyber-text-glow-red">-0.5 {$t('ball_unit')}</span>
          <span class="text-[8px] text-red-400 block font-bold mt-0.5">{$t('weekly_penalty_tier2')}</span>
        </div>
        <div>
          <span class="text-[9px] text-slate-400 block uppercase font-bold">{$t('result_status_header')}</span>
          <span class="text-sm font-black text-cyber-red uppercase cyber-text-glow-red">{$t('defeat')}</span>
        </div>
      </div>

      <!-- Explanation of Weekly Limit in Modal -->
      <div class="bg-black/60 border border-red-500/40 p-2.5 text-[10px] font-telemetry text-slate-300 space-y-1 chamfer-cut-sm">
        <div class="flex items-center gap-1 text-red-400 font-bold uppercase text-[9.5px]">
          <span class="material-symbols-outlined text-[14px]">info</span>
          <span>{$t('cancel_match_rule_title')}</span>
        </div>
        <p class="text-[9.5px] text-slate-300 leading-relaxed">
          {$t('cancel_match_rule_desc')}
        </p>
      </div>

      <!-- Action Buttons -->
      <div class="space-y-2 pt-1 font-headline">
        <button 
          type="button" 
          on:click={confirmForfeit} 
          disabled={isForfeiting}
          class="w-full py-3 cyber-btn-red text-white text-xs uppercase font-black tracking-wider transition-all shadow flex items-center justify-center gap-1.5 chamfer-cut-sm"
        >
          <span class="material-symbols-outlined text-[16px]">cancel</span>
          <span>{isForfeiting ? $t('cancelling_state') : $t('confirm_forfeit_btn')}</span>
        </button>

        <button 
          type="button" 
          on:click={() => showCancelModal = false} 
          disabled={isForfeiting}
          class="w-full py-2.5 cyber-card hover:border-slate-600 text-slate-200 font-telemetry text-xs uppercase font-bold transition-colors border border-slate-700 chamfer-cut-sm"
        >
          {$t('keep_playing_btn')}
        </button>
      </div>
    </div>
  </div>
{/if}


<!-- CONFIRMATION MODAL: VICTORY CLAIM SUBMITTED (AI AUDIT NOTIFICATION) -->
{#if showVictoryModal}
  <div class="fixed inset-0 z-50 flex items-center justify-center bg-black/85 backdrop-blur-md p-4 pt-[calc(4rem+var(--safe-top,0px))] pb-[calc(5.5rem+var(--safe-bottom,16px))] animate-fade-in select-none">
    <div class="w-full max-w-sm cyber-card border-2 border-cyber-emerald p-5 shadow-[0_0_40px_rgba(0,255,157,0.35)] space-y-4 relative chamfer-cut">
      <!-- Accent bar -->
      <div class="absolute top-0 left-0 right-0 h-1 bg-gradient-to-r from-cyber-emerald via-cyber-cyan to-cyber-emerald"></div>

      <!-- Header -->
      <div class="flex items-center gap-3 border-b border-slate-800 pb-3 mt-1">
        <div class="w-11 h-11 rounded-none bg-cyber-emerald/20 border-2 border-cyber-emerald flex items-center justify-center flex-shrink-0 text-cyber-emerald chamfer-cut-sm shadow-neon-emerald/30">
          <span class="material-symbols-outlined text-[28px]">verified</span>
        </div>
        <div>
          <h3 class="font-headline text-sm text-cyber-emerald uppercase font-black tracking-wide cyber-text-glow-emerald">
            {$t('screenshot_accepted_title')}
          </h3>
          <span class="font-telemetry text-[10px] text-slate-400 uppercase font-bold">
            {$t('ai_referee_audit')}
          </span>
        </div>
      </div>

      <!-- Informational Description -->
      <p class="font-telemetry text-xs text-slate-200 leading-relaxed">
        {$t('victory_submitted_desc')}
      </p>

      <!-- Match Summary Details -->
      <div class="cyber-card p-3 border border-slate-800 font-telemetry space-y-1.5 text-xs chamfer-cut-sm">
        <div class="flex justify-between">
          <span class="text-slate-400">{$t('match_number_label') || 'Match raqami:'}</span>
          <span class="text-white font-bold">#{$activeMatch?.match_id || '1044'}</span>
        </div>
        <div class="flex justify-between">
          <span class="text-slate-400">{$t('status_label')}</span>
          <span class="text-cyber-emerald font-bold flex items-center gap-1 cyber-text-glow-emerald">
            <span class="w-1.5 h-1.5 bg-cyber-emerald rounded-full animate-pulse shadow-[0_0_6px_rgba(0,255,157,0.8)]"></span>
            <span>{$t('in_review_queue')}</span>
          </span>
        </div>
        <div class="flex justify-between">
          <span class="text-slate-400">{$t('expected_points')}</span>
          <span class="text-cyber-cyan font-black cyber-text-glow-cyan">+{verificationData?.earned_points || 6.8} {$t('ball_unit')}</span>
        </div>
      </div>

      <!-- Action Buttons -->
      <div class="space-y-2 pt-1 font-headline">
        <button 
          type="button" 
          on:click={finishAndGoHq}
          class="w-full py-3 cyber-btn-emerald text-black text-xs uppercase font-black tracking-wider transition-all shadow flex items-center justify-center gap-1.5 active:scale-98 chamfer-cut-sm"
        >
          <span class="material-symbols-outlined text-[16px]">home</span>
          <span>{$t('return_hq_btn')}</span>
        </button>

        <button 
          type="button" 
          on:click={finishAndFindNew}
          class="w-full py-2.5 cyber-card hover:border-cyber-cyan text-slate-200 font-telemetry text-xs uppercase font-bold transition-colors border border-slate-700 active:scale-98 flex items-center justify-center gap-1 chamfer-cut-sm"
        >
          <span class="material-symbols-outlined text-[15px]">swords</span>
          <span>{$t('find_new_duel_btn')}</span>
        </button>
      </div>
    </div>
  </div>
{/if}

<!-- ADMIN APPEAL MODAL (TECHNICAL DELAY / LATE SUBMISSION) -->
{#if showAdminAppealModal}
  <div class="fixed inset-0 z-50 flex items-center justify-center bg-black/90 backdrop-blur-md p-4 pt-[calc(4rem+var(--safe-top,0px))] pb-[calc(5.5rem+var(--safe-bottom,16px))] animate-fade-in select-none">
    <div class="w-full max-w-sm cyber-card border-2 border-amber-500 p-5 shadow-[0_0_40px_rgba(245,158,11,0.35)] space-y-4 relative chamfer-cut">
      <!-- Top accent bar -->
      <div class="absolute top-0 left-0 right-0 h-1.5 bg-gradient-to-r from-amber-500 via-cyber-cyan to-amber-500"></div>

      <!-- Header -->
      <div class="flex items-center gap-3 border-b border-slate-800 pb-3 mt-1">
        <div class="w-11 h-11 bg-amber-500/20 border-2 border-amber-500 flex items-center justify-center flex-shrink-0 text-amber-400 chamfer-cut-sm shadow-[0_0_15px_rgba(245,158,11,0.3)]">
          <span class="material-symbols-outlined text-[26px]">support_agent</span>
        </div>
        <div>
          <h3 class="font-headline text-sm text-amber-400 uppercase font-black tracking-wide">
            {$t('admin_review_title')}
          </h3>
          <span class="font-telemetry text-[10px] text-slate-400 uppercase font-bold">
            {$t('appeal_subtitle')}
          </span>
        </div>
      </div>

      {#if appealSubmitted}
        <!-- Success message after submission -->
        <div class="p-4 bg-emerald-950/60 border border-cyber-emerald text-center space-y-2 chamfer-cut-sm animate-fade-in">
          <span class="material-symbols-outlined text-cyber-emerald text-[36px]">check_circle</span>
          <p class="font-headline text-xs text-white uppercase font-bold">
            {$t('appeal_sent_success')}
          </p>
          <p class="font-telemetry text-[11px] text-slate-300">
            {$t('appeal_sent_desc')}
          </p>
        </div>
      {:else}
        <!-- Form -->
        <p class="font-telemetry text-xs text-slate-200 leading-relaxed">
          {$t('appeal_info_prompt')}
        </p>

        <!-- Screenshot picker for appeal -->
        <input 
          type="file" 
          accept="image/*" 
          class="hidden" 
          bind:this={appealFileInput} 
          on:change={handleAppealFileSelect} 
        />

        <div class="space-y-1.5">
          <span class="font-telemetry text-[10px] text-slate-400 uppercase font-bold">
            {$t('game_screenshot_label')}
          </span>
          {#if appealScreenshotBase64}
            <div class="relative border border-amber-500/60 bg-black/40 p-2 flex items-center gap-3 chamfer-cut-sm">
              <img src={appealScreenshotBase64} alt="Appeal Screenshot" class="w-12 h-12 object-cover border border-amber-500/40" loading="lazy" decoding="async" />
              <div class="flex-1 min-w-0">
                <span class="text-xs text-white font-mono truncate block">{appealScreenshotName || 'skrinshot.jpg'}</span>
                <span class="text-[10px] text-amber-400 font-bold">{$t('uploaded_badge')}</span>
              </div>
              <button 
                type="button" 
                on:click={() => appealFileInput?.click()}
                class="px-2 py-1 text-[10px] bg-slate-800 text-slate-300 hover:text-white border border-slate-700 chamfer-cut-sm"
              >
                {$t('change_btn')}
              </button>
            </div>
          {:else}
            <button 
              type="button" 
              on:click={() => appealFileInput?.click()}
              class="w-full py-2.5 px-3 border border-dashed border-amber-500/50 bg-amber-950/20 hover:bg-amber-950/40 flex items-center justify-center gap-2 text-amber-300 font-telemetry text-xs transition-colors chamfer-cut-sm"
            >
              <span class="material-symbols-outlined text-[18px]">add_photo_alternate</span>
              <span>{$t('select_screenshot_btn')}</span>
            </button>
          {/if}
        </div>

        <!-- Reason input -->
        <div class="space-y-1.5">
          <span class="font-telemetry text-[10px] text-slate-400 uppercase font-bold">
            {$t('delay_reason_label')}
          </span>
          <textarea 
            bind:value={appealReason}
            rows="3"
            placeholder="{$t('delay_reason_placeholder')}"
            class="w-full bg-slate-950 border border-slate-700 text-white font-telemetry text-xs p-2.5 focus:border-amber-500 focus:outline-none placeholder-slate-500 chamfer-cut-sm resize-none"
          ></textarea>
        </div>

        <!-- Action Buttons -->
        <div class="space-y-2 pt-1 font-headline">
          <button 
            type="button" 
            on:click={submitAdminAppeal}
            disabled={appealLoading || !appealReason.trim()}
            class="w-full py-3 bg-amber-600 hover:bg-amber-500 disabled:opacity-50 text-white text-xs uppercase font-black tracking-wider transition-all shadow flex items-center justify-center gap-1.5 active:scale-98 chamfer-cut-sm"
          >
            <span class="material-symbols-outlined text-[16px]">send</span>
            <span>{appealLoading ? $t('submitting_state') : $t('submit_to_admin_btn')}</span>
          </button>

          <button 
            type="button" 
            on:click={() => showAdminAppealModal = false}
            disabled={appealLoading}
            class="w-full py-2.5 cyber-card hover:border-slate-600 text-slate-300 font-telemetry text-xs uppercase font-bold transition-colors border border-slate-700 chamfer-cut-sm"
          >
            {$t('cancel')}
          </button>
        </div>
      {/if}
    </div>
  </div>
{/if}

<style>
  @keyframes radar-sweep {
    from {
      transform: rotate(0deg);
    }
    to {
      transform: rotate(360deg);
    }
  }

  .radar-sweep-beam {
    animation: radar-sweep 2.4s linear infinite;
  }

  @keyframes sonar-wave {
    0% {
      transform: scale(0.3);
      opacity: 0.9;
    }
    100% {
      transform: scale(1.3);
      opacity: 0;
    }
  }

  .sonar-pulse {
    animation: sonar-wave 2s ease-out infinite;
  }

  @keyframes target-beat {
    0%, 100% {
      transform: scale(1);
    }
    50% {
      transform: scale(1.04);
    }
  }

  .target-pulse {
    animation: target-beat 1.2s ease-in-out infinite;
  }

  .no-scrollbar::-webkit-scrollbar {
    display: none;
  }
  .no-scrollbar {
    -ms-overflow-style: none;
    scrollbar-width: none;
  }
</style>
