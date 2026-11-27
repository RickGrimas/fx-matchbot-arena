<script>
  import { createEventDispatcher } from 'svelte';
  import { soundManager } from '../lib/audio/soundManager';

  export let subData = null;

  const dispatch = createEventDispatcher();
  let isChecking = false;
  let checkError = '';

  $: channels = subData?.channels || [];
  $: message = subData?.message || "Bot va Mini Appdan foydalanish uchun barcha majburiy kanallarga a'zo bo'lishingiz shart!";

  function openChannelLink(url) {
    if (!url) return;
    try {
      soundManager?.playClick?.();
      if (window.Telegram?.WebApp?.openTelegramLink && (url.includes('t.me') || url.startsWith('@'))) {
        window.Telegram.WebApp.openTelegramLink(url);
      } else if (window.Telegram?.WebApp?.openLink) {
        window.Telegram.WebApp.openLink(url);
      } else {
        window.open(url, '_blank');
      }
    } catch (e) {
      window.open(url, '_blank');
    }
  }

  async function handleVerify() {
    if (isChecking) return;
    isChecking = true;
    checkError = '';
    try {
      soundManager?.playClick?.();
      dispatch('retry');
    } catch (e) {
      checkError = "Tekshirishda xatolik yuz berdi. Iltimos qaytadan urinib ko'ring.";
    } finally {
      setTimeout(() => {
        isChecking = false;
      }, 1500);
    }
  }
</script>

<div
  class="fixed inset-0 z-50 flex items-center justify-center p-4 select-none"
  style="background-color: rgba(4, 7, 17, 0.96); backdrop-filter: blur(16px);"
>
  <div class="relative w-full max-w-md p-5 sm:p-6 rounded-3xl bg-[#090d1a] border border-amber-500/40 shadow-2xl shadow-amber-500/10 space-y-4 text-center">
    <!-- Header Shield Icon -->
    <div class="mx-auto w-16 h-16 rounded-2xl bg-amber-500/15 border border-amber-500/40 flex items-center justify-center text-amber-400 text-3xl shadow-lg shadow-amber-500/20 animate-pulse">
      📢
    </div>

    <div>
      <div class="inline-block px-3 py-1 rounded-full bg-amber-500/15 border border-amber-500/30 text-amber-300 text-[10px] font-mono font-bold tracking-widest uppercase mb-1.5">
        A'zolik Talab Qilinadi
      </div>
      <h2 class="text-lg sm:text-xl font-headline font-black text-slate-100 tracking-wide">
        RASMIY KANALLARGA A'ZO BO'LING
      </h2>
      <p class="text-xs text-slate-400 font-mono mt-1 leading-relaxed">
        {message}
      </p>
    </div>

    <!-- Channels List -->
    <div class="space-y-2.5 max-h-60 overflow-y-auto pr-1">
      {#each channels as ch, idx (ch.id || idx)}
        <div class="p-3 rounded-2xl bg-[#0e1424] border border-slate-700/80 hover:border-amber-500/50 flex items-center justify-between gap-3 transition-colors text-left">
          <div class="flex items-center gap-2.5 min-w-0">
            <span class="w-7 h-7 rounded-xl bg-slate-800 border border-slate-700 flex items-center justify-center text-amber-400 font-mono font-bold text-xs flex-shrink-0">
              #{idx + 1}
            </span>
            <div class="min-w-0">
              <div class="font-headline font-bold text-xs text-slate-200 truncate">
                {ch.title || (ch.channel_type === 'external' ? "Rasmiy Sahifa" : "Rasmiy Kanal")}
              </div>
              <div class="text-[10px] font-mono text-slate-500 truncate">
                {ch.url || ch.chat_id || "Havolaga o'tish"}
              </div>
            </div>
          </div>

          <button
            type="button"
            on:click={() => openChannelLink(ch.url)}
            class="px-3 py-1.5 rounded-xl bg-sky-500/15 hover:bg-sky-500/30 border border-sky-500/40 text-sky-400 font-headline font-bold text-[11px] tracking-wider transition-all flex items-center gap-1 flex-shrink-0 active:scale-95"
          >
            <span>A'zo bo'lish</span>
            <span>↗</span>
          </button>
        </div>
      {/each}
    </div>

    {#if checkError}
      <div class="p-2.5 rounded-xl bg-rose-500/15 border border-rose-500/30 text-rose-300 text-xs font-mono">
        {checkError}
      </div>
    {/if}

    <!-- Verification CTA Button -->
    <div class="pt-2">
      <button
        type="button"
        on:click={handleVerify}
        disabled={isChecking}
        class="w-full py-3.5 rounded-2xl bg-gradient-to-r from-amber-500 to-amber-600 hover:from-amber-400 hover:to-amber-500 text-slate-950 font-headline font-black text-sm tracking-wider uppercase transition-all shadow-lg shadow-amber-500/30 active:scale-95 disabled:opacity-60 flex items-center justify-center gap-2"
      >
        {#if isChecking}
          <div class="w-4 h-4 border-2 border-slate-950 border-t-transparent rounded-full animate-spin"></div>
          <span>Tekshirilmoqda...</span>
        {:else}
          <span>✅ A'zolikni Tekshirish</span>
        {/if}
      </button>
      <p class="text-[10px] font-mono text-slate-500 mt-2">
        Barcha kanallarga a'zo bo'lgach, tekshirish tugmasini bosing
      </p>
    </div>
  </div>
</div>
