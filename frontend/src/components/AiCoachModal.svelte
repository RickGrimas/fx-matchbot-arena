<script>
  import { createEventDispatcher, onMount, onDestroy } from 'svelte';
  import { currentUser } from '../stores/userStore';
  import { playSfx, triggerHaptic } from '../stores/audioStore';
  import { apiClient } from '../api/client';

  export let isOpen = false;

  const dispatch = createEventDispatcher();

  let activeTab = 'coach'; // 'coach' | 'reflex'

  // --- TAB 1: AI COACH STATE ---
  let chatMessages = [
    {
      sender: 'ai',
      text: "Salom jangchi! Men FX ARENA ning Taktik AI Kouchiman. PUBG Mobile TDM 1v1 dagi qurollar recoil nazorati, Warehouse pozitsiyalari va qurilmangiz uchun giroskop/sezgirlik sozlamalari bo'yicha savollaringizga javob beraman. Pastdagi tayyor mavzulardan birini tanlang yoki o'z savolingizni yozing!",
      time: 'Hozir'
    }
  ];
  let inputMessage = '';
  let isSending = false;
  let chatContainer;

  // Daily Tactical Coach limit state
  let queriesLeft = 5;
  let maxQueries = 5;
  let isUnlimited = false;
  let isLoadingStatus = false;

  async function fetchCoachStatus() {
    try {
      isLoadingStatus = true;
      const res = await apiClient.get('/ai/coach-status');
      if (res.data) {
        queriesLeft = res.data.queries_left ?? 5;
        maxQueries = res.data.daily_limit ?? 5;
        isUnlimited = !!res.data.is_unlimited;
      }
    } catch (e) {
      console.warn("Failed to fetch coach status:", e);
    } finally {
      isLoadingStatus = false;
    }
  }

  $: if (isOpen) {
    fetchCoachStatus();
  }

  const QUICK_TOPICS = [
    { title: "🎯 M416 Spray va Recoil", prompt: "M416 bilan TDM 1v1 Warehouse xaritasida spray nazorati va nishonni boshga ushlash (headshot) sirlari qanday?" },
    { title: "📱 Sezgirlik & Gyro sozlamalari", prompt: "PUBG Mobile da 90 FPS va telefon qurilmasi uchun eng optimal ADS va Giroskop sezgirligi (sensitivity) qanday bo'lishi kerak?" },
    { title: "🏢 Warehouse burchaklari (Peeking)", prompt: "Warehouse xaritasida raqibdan oldinroq burchak ochish (pre-fire va jiggle peek) qanday to'g'ri amalga oshiriladi?" },
    { title: "⚡ Crouch & Drop-shot taktikasi", prompt: "Yaqin masofadagi 1v1 to'qnashuvda drop-shot yoki crouch-fire dan qachon va qanday to'g'ri foydalanish lozim?" }
  ];

  async function sendMessage(text) {
    const msgText = (text || inputMessage).trim();
    if (!msgText || isSending) return;

    const now = new Date();
    const timeStr = `${String(now.getHours()).padStart(2, '0')}:${String(now.getMinutes()).padStart(2, '0')}`;

    if (!isUnlimited && queriesLeft <= 0) {
      playSfx('warning');
      triggerHaptic('warning');
      chatMessages = [
        ...chatMessages,
        {
          sender: 'ai',
          text: "⚠️ Bugungi 5 ta kouch maslahati limitingiz tugadi! Yangi savollar ertaga soat 00:00 da ochiladi.",
          time: timeStr
        }
      ];
      scrollToBottom();
      return;
    }

    inputMessage = '';

    chatMessages = [
      ...chatMessages,
      { sender: 'user', text: msgText, time: timeStr }
    ];
    isSending = true;
    playSfx('click');
    triggerHaptic('light');

    scrollToBottom();

    try {
      const user = $currentUser || {};
      const tgId = user.telegram_id || 843508714;
      
      const res = await apiClient.post('/ai/chat', {
        telegram_id: tgId,
        message: msgText,
        mode: 'coach',
        language: 'uz'
      }, {
        timeout: 45000
      });

      if (res.data?.daily_coach_queries_left !== undefined) {
        queriesLeft = res.data.daily_coach_queries_left;
      } else if (!isUnlimited && queriesLeft > 0) {
        queriesLeft -= 1;
      }

      const replyText = res.data?.response || "Savolingiz qabul qilindi. Taktikani aniqlashtiring.";
      chatMessages = [
        ...chatMessages,
        { sender: 'ai', text: replyText, time: timeStr }
      ];
      playSfx('click');
      triggerHaptic('success');
    } catch (err) {
      console.warn("AI Coach chat error:", err);
      chatMessages = [
        ...chatMessages,
        {
          sender: 'ai',
          text: "⚠️ Tarmoq vaqtincha sekinlashdi. Qayta urinib ko'ring yoki yuqoridagi tayyor mavzulardan birini tanlang.",
          time: timeStr
        }
      ];
    } finally {
      isSending = false;
      scrollToBottom();
    }
  }

  function scrollToBottom() {
    setTimeout(() => {
      if (chatContainer) {
        chatContainer.scrollTop = chatContainer.scrollHeight;
      }
    }, 50);
  }

  // --- TAB 2: WARM-UP REFLEX TRAINER STATE ---
  let reflexState = 'idle'; // 'idle' | 'waiting' | 'ready' | 'result' | 'early'
  let waitTimeout = null;
  let startTime = 0;
  let reactionTimeMs = 0;
  let bestScoreMs = null;

  onMount(() => {
    if (typeof window !== 'undefined') {
      const saved = localStorage.getItem('fx_best_reflex_ms');
      if (saved) bestScoreMs = parseInt(saved, 10);
    }
  });

  onDestroy(() => {
    if (waitTimeout) clearTimeout(waitTimeout);
  });

  function startReflexTest() {
    if (waitTimeout) clearTimeout(waitTimeout);
    reflexState = 'waiting';
    playSfx('click');
    triggerHaptic('medium');

    // Random delay between 1200ms and 3600ms
    const delay = Math.floor(Math.random() * 2400) + 1200;
    waitTimeout = setTimeout(() => {
      reflexState = 'ready';
      startTime = performance.now();
      playSfx('match_found');
      triggerHaptic('heavy');
    }, delay);
  }

  function handleReflexTap() {
    if (reflexState === 'idle' || reflexState === 'early' || reflexState === 'result') {
      startReflexTest();
      return;
    }

    if (reflexState === 'waiting') {
      // False start! Tapped too early!
      if (waitTimeout) clearTimeout(waitTimeout);
      reflexState = 'early';
      playSfx('warning');
      triggerHaptic('warning');
      return;
    }

    if (reflexState === 'ready') {
      const endTime = performance.now();
      reactionTimeMs = Math.round(endTime - startTime);
      reflexState = 'result';
      playSfx('level_up');
      triggerHaptic('success');

      if (!bestScoreMs || reactionTimeMs < bestScoreMs) {
        bestScoreMs = reactionTimeMs;
        if (typeof window !== 'undefined') {
          localStorage.setItem('fx_best_reflex_ms', String(bestScoreMs));
        }
      }
    }
  }

  function getReflexTier(ms) {
    if (ms < 195) return { label: "⚡ MYTHIC KIBERSPORTCHI!", color: "text-purple-400 border-purple-500 bg-purple-500/10", desc: "Top 1% TDM pro o'yinchisi tezligi!" };
    if (ms < 250) return { label: "🎯 PRO OPERATIVE", color: "text-cyan-400 border-cyan-500 bg-cyan-500/10", desc: "A'lo darajadagi reaksiya tezligi!" };
    if (ms < 320) return { label: "🛡️ TACTICAL STANDARD", color: "text-emerald-400 border-emerald-500 bg-emerald-500/10", desc: "Yaxshi natija, barqaror o'yin." };
    return { label: "⚠️ ROOKIE (ISINISH KERAK)", color: "text-amber-400 border-amber-500 bg-amber-500/10", desc: "1v1 ga kirishdan oldin qo'lni qizdiring." };
  }

  function close() {
    if (waitTimeout) clearTimeout(waitTimeout);
    playSfx('modal_close');
    isOpen = false;
    dispatch('close');
  }
</script>

{#if isOpen}
  <div class="fixed inset-0 z-50 flex items-center justify-center p-3 sm:p-4 bg-black/85 backdrop-blur-md animate-fade-in font-mono">
    <!-- Modal Frame with Cyber Border -->
    <div class="w-full max-w-md bg-cyber-void border border-cyber-cyan/50 rounded-2xl shadow-[0_0_35px_rgba(0,240,255,0.25)] flex flex-col h-[min(640px,calc(100dvh-2rem))] max-h-[calc(100dvh-1.5rem)] overflow-hidden relative">
      
      <!-- Ambient Cyber Glow -->
      <div class="absolute -top-24 left-1/2 -translate-x-1/2 w-72 h-32 bg-cyber-cyan/15 blur-3xl pointer-events-none"></div>

      <!-- Header -->
      <div class="p-3.5 bg-cyber-surface/90 border-b border-cyber-cyan/30 flex items-center justify-between flex-shrink-0 z-10">
        <div class="flex items-center gap-2">
          <div class="w-7 h-7 rounded-lg bg-cyber-cyan/20 border border-cyber-cyan/50 flex items-center justify-center text-cyber-cyan shadow-sm">
            <span class="text-sm">🧠</span>
          </div>
          <div>
            <h2 class="text-xs sm:text-sm font-headline font-black text-white tracking-wider flex items-center gap-1.5">
              <span>AI MASHG'ULOT & SPARRING</span>
              <span class="px-1.5 py-0.2 rounded text-[9px] bg-cyber-cyan/20 text-cyber-cyan border border-cyber-cyan/40">V2.0</span>
            </h2>
            <p class="text-[10px] text-slate-400">TDM Taktikasi & Warm-Up Refleks Trenajyori</p>
          </div>
        </div>

        <button
          type="button"
          on:click={close}
          class="w-7 h-7 rounded-lg bg-slate-800/80 hover:bg-slate-700 text-slate-300 hover:text-white flex items-center justify-center border border-slate-700 transition-colors"
          aria-label="Yopish"
        >
          <span class="text-base font-bold">✕</span>
        </button>
      </div>

      <!-- Mode Switcher Tabs -->
      <div class="grid grid-cols-2 p-1.5 bg-cyber-surface/60 border-b border-slate-800 flex-shrink-0 z-10 text-xs">
        <button
          type="button"
          on:click={() => { activeTab = 'coach'; playSfx('click'); }}
          class="py-2 rounded-xl font-bold flex items-center justify-center gap-1.5 transition-all {activeTab === 'coach' ? 'bg-cyber-cyan text-cyber-void shadow-neon-cyan' : 'text-slate-400 hover:text-slate-200'}"
        >
          <span>🎯 TAKTIK AI KOUCH</span>
        </button>

        <button
          type="button"
          on:click={() => { activeTab = 'reflex'; playSfx('click'); }}
          class="py-2 rounded-xl font-bold flex items-center justify-center gap-1.5 transition-all {activeTab === 'reflex' ? 'bg-cyber-cyan text-cyber-void shadow-neon-cyan' : 'text-slate-400 hover:text-slate-200'}"
        >
          <span>⚡ REFLEKS SINOVI</span>
        </button>
      </div>

      <!-- Tab 1: AI Coach Content -->
      {#if activeTab === 'coach'}
        <div class="flex-1 flex flex-col min-h-0 bg-cyber-void/90 overflow-hidden">
          
          <!-- Quota Allowance Strip -->
          <div class="px-3 py-1.5 bg-cyber-surface/75 border-b border-slate-800 flex items-center justify-between text-[11px] flex-shrink-0">
            <div class="flex items-center gap-1.5 text-slate-400">
              <span class="text-xs">💬</span>
              <span>Kunlik maslahat:</span>
            </div>
            {#if isUnlimited}
              <span class="px-2 py-0.5 rounded-full text-[10px] font-bold bg-purple-500/20 text-purple-300 border border-purple-500/40">
                👑 Cheksiz (Admin)
              </span>
            {:else}
              <div class="flex items-center gap-1.5">
                <span class="font-telemetry font-bold text-xs {queriesLeft > 0 ? 'text-cyber-cyan' : 'text-rose-400'}">
                  {queriesLeft} / {maxQueries}
                </span>
                <span class="px-1.5 py-0.2 rounded text-[9px] font-bold {queriesLeft > 0 ? 'bg-cyber-cyan/15 text-cyber-cyan border border-cyber-cyan/30' : 'bg-rose-500/15 text-rose-400 border border-rose-500/30'}">
                  {queriesLeft > 0 ? 'FAOL' : 'LIMIT TUGADI'}
                </span>
              </div>
            {/if}
          </div>

          <!-- Quick Preset Topics Horizontal Scroll -->
          <div class="p-2 border-b border-slate-800/80 flex items-center gap-1.5 overflow-x-auto no-scrollbar flex-shrink-0">
            {#each QUICK_TOPICS as topic}
              <button
                type="button"
                disabled={!isUnlimited && queriesLeft <= 0}
                on:click={() => sendMessage(topic.prompt)}
                class="px-2.5 py-1 rounded-lg bg-cyber-surface border border-cyber-cyan/30 text-[10px] text-cyan-300 hover:bg-cyber-cyan/20 disabled:opacity-35 disabled:cursor-not-allowed whitespace-nowrap transition-colors flex-shrink-0"
              >
                {topic.title}
              </button>
            {/each}
          </div>

          <!-- Chat Conversation Log -->
          <div bind:this={chatContainer} class="flex-1 p-3 overflow-y-auto space-y-2.5 text-xs">
            {#each chatMessages as msg}
              <div class="flex flex-col {msg.sender === 'user' ? 'items-end' : 'items-start'}">
                <div class="max-w-[85%] rounded-2xl p-2.5 text-xs leading-relaxed {msg.sender === 'user' ? 'bg-cyber-cyan text-slate-950 font-medium rounded-tr-none shadow-sm' : 'bg-cyber-surface/90 border border-slate-800 text-slate-200 rounded-tl-none'}">
                  <div class="whitespace-pre-wrap">{msg.text}</div>
                </div>
                <span class="text-[9px] text-slate-500 mt-0.5 px-1">{msg.time}</span>
              </div>
            {/each}

            {#if isSending}
              <div class="flex items-center gap-1.5 text-xs text-cyber-cyan p-2 bg-cyber-surface/50 rounded-xl border border-cyber-cyan/20 w-fit">
                <div class="w-3 h-3 border-2 border-cyber-cyan border-t-transparent rounded-full animate-spin"></div>
                <span class="text-[10px]">Taktik AI javob tayyorlamoqda...</span>
              </div>
            {/if}
          </div>

          <!-- Input Footer -->
          <form on:submit|preventDefault={() => sendMessage(inputMessage)} class="p-2.5 bg-cyber-surface border-t border-slate-800 flex items-center gap-1.5 flex-shrink-0">
            <input
              type="text"
              bind:value={inputMessage}
              disabled={isSending || (!isUnlimited && queriesLeft <= 0)}
              placeholder={!isUnlimited && queriesLeft <= 0 ? "Kunlik 5 ta maslahat limitingiz to'ldi (0/5)" : "TDM taktikasi yoki qurol haqida so'rang..."}
              class="flex-1 px-3 py-2 bg-cyber-void border border-slate-700 rounded-xl text-[16px] sm:text-xs text-slate-100 placeholder:text-slate-500 focus:border-cyber-cyan focus:outline-none disabled:opacity-40 disabled:bg-slate-900/50"
            />
            <button
              type="submit"
              disabled={!inputMessage.trim() || isSending || (!isUnlimited && queriesLeft <= 0)}
              class="px-3.5 py-2 rounded-xl bg-cyber-cyan text-cyber-void font-bold text-xs flex items-center gap-1 shadow-neon-cyan disabled:opacity-40 disabled:cursor-not-allowed transition-all"
            >
              <span>Yuborish</span>
            </button>
          </form>
        </div>

      <!-- Tab 2: Warm-Up Reflex Trainer Content -->
      {:else}
        <div class="flex-1 p-4 flex flex-col items-center justify-between text-center select-none bg-cyber-void/90 overflow-y-auto">
          
          <!-- Top Telemetry & Best Score -->
          <div class="w-full flex items-center justify-between p-2.5 rounded-xl bg-cyber-surface border border-slate-800 text-[11px]">
            <span class="text-slate-400">Eng yaxshi natija:</span>
            <span class="font-bold font-telemetry {bestScoreMs ? 'text-cyber-emerald cyber-text-glow-emerald' : 'text-slate-500'}">
              {bestScoreMs ? `${bestScoreMs} ms` : 'Hali o\'ynalmadi'}
            </span>
          </div>

          <!-- Interactive Reflex Arena Button -->
          <button
            type="button"
            on:click={handleReflexTap}
            class="w-full my-4 flex-1 min-h-[220px] rounded-3xl border-2 transition-all duration-150 flex flex-col items-center justify-center p-6 cursor-pointer active:scale-[0.98] {
              reflexState === 'idle'
                ? 'bg-slate-900/60 border-cyber-cyan/50 shadow-neon-cyan/20'
                : reflexState === 'waiting'
                ? 'bg-rose-950/70 border-rose-500 shadow-neon-red animate-pulse'
                : reflexState === 'ready'
                ? 'bg-emerald-500 text-slate-950 border-emerald-400 shadow-[0_0_35px_#10b981] scale-[1.02]'
                : reflexState === 'early'
                ? 'bg-amber-950/70 border-amber-500'
                : 'bg-cyber-surface border-cyber-cyan shadow-neon-cyan'
            }"
          >
            {#if reflexState === 'idle'}
              <div class="w-14 h-14 rounded-full bg-cyber-cyan/20 border border-cyber-cyan flex items-center justify-center text-cyber-cyan mb-3 shadow-[0_0_15px_rgba(0,240,255,0.4)] pointer-events-none">
                <span class="text-2xl">⚡</span>
              </div>
              <h3 class="text-sm font-headline font-black text-white uppercase tracking-wider mb-1 pointer-events-none">
                BOSHLASH UCHUN TEGING
              </h3>
              <p class="text-[11px] text-slate-400 max-w-xs pointer-events-none">
                Ekran <b class="text-emerald-400">YASHIL</b> rangga aylangan lahzada imkon qadar tez bosing!
              </p>

            {:else if reflexState === 'waiting'}
              <div class="w-12 h-12 rounded-full bg-rose-500/20 border border-rose-500 flex items-center justify-center text-rose-400 mb-2 pointer-events-none">
                <span class="text-xl">⏳</span>
              </div>
              <h3 class="text-base font-headline font-black text-rose-300 uppercase tracking-widest pointer-events-none">
                KUTING... (TAYYOR TURING)
              </h3>
              <p class="text-[10px] text-rose-400 mt-1 pointer-events-none">Yashil rangni kuting, oldin bosmang!</p>

            {:else if reflexState === 'ready'}
              <div class="text-4xl font-black mb-1 pointer-events-none">⚡ BOSING! ⚡</div>
              <p class="text-xs font-bold uppercase tracking-wider pointer-events-none">TEZROQ TEGING!</p>

            {:else if reflexState === 'early'}
              <div class="w-12 h-12 rounded-full bg-amber-500/20 border border-amber-500 flex items-center justify-center text-amber-400 mb-2 pointer-events-none">
                <span class="text-xl">⚠️</span>
              </div>
              <h3 class="text-sm font-headline font-black text-amber-300 uppercase pointer-events-none">
                JUDA ERTA BOSTINGIZ!
              </h3>
              <p class="text-[10px] text-amber-400 mt-1 pointer-events-none">Yashil rang paydo bo'lishidan oldin bosildi.</p>
              <div class="mt-3 px-3.5 py-1.5 rounded-xl bg-amber-500/20 border border-amber-500/50 text-amber-300 text-xs font-bold pointer-events-none flex items-center gap-1.5 shadow-sm">
                <span>🔄</span>
                <span>Qayta boshlash uchun teging</span>
              </div>

            {:else if reflexState === 'result'}
              {@const tier = getReflexTier(reactionTimeMs)}
              <div class="text-3xl font-black font-telemetry text-white tracking-wider mb-1 pointer-events-none">
                {reactionTimeMs} <span class="text-sm text-cyber-cyan">MS</span>
              </div>
              <div class="px-2.5 py-1 rounded-lg border text-[11px] font-bold mb-2 {tier.color} pointer-events-none">
                {tier.label}
              </div>
              <p class="text-[10px] text-slate-300 mb-3 pointer-events-none">{tier.desc}</p>
              <div class="px-3.5 py-1.5 rounded-xl bg-cyber-cyan text-cyber-void text-xs font-bold shadow-neon-cyan pointer-events-none flex items-center gap-1.5">
                <span>⚡</span>
                <span>Yana sinab ko'rish ➔</span>
              </div>
            {/if}
          </button>

          <!-- Instructions Card -->
          <div class="w-full p-2.5 rounded-xl bg-cyber-surface/60 border border-slate-800 text-[10px] text-slate-400 text-left space-y-1">
            <div class="font-bold text-slate-300">💡 TDM Mashg'ulot Foydasi:</div>
            <div>• TDM 1v1 dagi o'rtacha otishma vaqti <b>200-300 ms</b> davom etadi.</div>
            <div>• O'yin oldidan 3 marta refleks mashqini bajarish qo'l reaktsiyasini <b>18% ga tezlashtiradi</b>.</div>
          </div>
        </div>
      {/if}
    </div>
  </div>
{/if}
