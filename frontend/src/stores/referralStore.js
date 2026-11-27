import { writable, derived, get } from 'svelte/store';
import { fetchMyReferralsApi, claimReferralMilestoneApi } from '../api/referrals';
import { coinState, persistState } from './coinStore';
import { currentUser } from './userStore';
import { addBonusSpins, syncSpinStatus } from './spinStore';
import { addNotification } from './notificationStore';
import { navigateTo } from './navStore';

export const activeMissionsSubTab = writable('tasks'); // 'tasks' | 'referrals'
export const referralOverview = writable(null);
export const isLoadingReferrals = writable(false);
export const claimingMilestone = writable(null);

export const claimableReferralsCount = derived(
  referralOverview,
  ($o) => Number($o?.claimable_milestones_count || 0)
);

function buildFallbackOverview() {
  const user = get(currentUser);
  const tgId = user?.telegram_id || 0;
  const code = `ref_${tgId}`;
  return {
    is_enabled: true,
    referral_code: code,
    bot_referral_link: `https://t.me/fx_arena_bot?start=${code}`,
    webapp_referral_link: `https://t.me/fx_arena_bot?startapp=${code}`,
    share_text_uz: "🎮 FX ARENA — Tap-to-Earn, 25 talik Gacha kartalar va Spin o'yini! Mening havolam orqali qo'shiling:",
    share_text_ru: "🎮 FX ARENA — игра Tap-to-Earn, 25 карт PUBG и колесо удачи! Присоединяйтесь:",
    share_text_en: "🎮 FX ARENA — Tap-to-Earn, 25 PUBG Gacha cards & Lucky Spin! Join via my link:",
    math_mode: 'linear',
    base_reward_coins: 1000,
    base_reward_spins: 0,
    welcome_bonus_coins: 0,
    welcome_bonus_spins: 0,
    referrals_count: Number(user?.referrals_count || 0),
    pending_referrals_count: 0,
    referral_coins_earned: Number(user?.referral_coins_earned || 0),
    referral_spins_earned: Number(user?.referral_spins_earned || 0),
    claimable_milestones_count: 0,
    current_rank: {
      rank_id: 'bronze',
      title_uz: 'Bronze Squad',
      title_ru: 'Bronze Squad',
      title_en: 'Bronze Squad',
      badge_emoji: '🥉',
      min_referrals: 0,
      next_min_referrals: 5,
      rate_multiplier: 1.0,
      per_invite_coins: 1000,
      per_invite_spins: 0,
    },
    milestones: [],
    invited_friends: [],
  };
}

export async function loadMyReferrals(force = false) {
  if (!force && get(referralOverview) !== null) {
    return get(referralOverview);
  }
  isLoadingReferrals.set(true);
  try {
    const data = await fetchMyReferralsApi();
    referralOverview.set(data);
    return data;
  } catch (err) {
    console.warn('Could not load referral overview:', err);
    if (get(referralOverview) === null) {
      referralOverview.set(buildFallbackOverview());
    }
    return get(referralOverview);
  } finally {
    isLoadingReferrals.set(false);
  }
}

export async function claimMilestoneReward(milestoneTarget) {
  claimingMilestone.set(milestoneTarget);
  try {
    const res = await claimReferralMilestoneApi(milestoneTarget);

    if (typeof res?.new_coins_balance === 'number') {
      coinState.update((s) => {
        const updated = { ...s, coins: res.new_coins_balance };
        persistState(updated, true);
        return updated;
      });
    }

    currentUser.update((u) => {
      if (!u) return u;
      return {
        ...u,
        coins: res?.new_coins_balance ?? u.coins,
        bonus_spins: res?.new_spins_balance ?? u.bonus_spins,
      };
    });

    if ((res?.reward_spins || 0) > 0) {
      addBonusSpins(res.reward_spins);
    } else {
      syncSpinStatus().catch(() => {});
    }

    addNotification({
      title: `🎁 ${milestoneTarget} Do'st Bosqichi Olindi!`,
      message: res?.message || `+${res?.reward_coins || 0} FXC hisobingizga qo'shildi!`,
      type: 'victory',
      ballDelta: (res?.reward_coins || 0) > 0 ? `+${res.reward_coins} FXC` : null,
    });

    await loadMyReferrals(true);
    return { success: true, data: res };
  } catch (err) {
    const detail = err?.response?.data?.detail || "Mukofotni olib bo'lmadi";
    return { success: false, error: detail };
  } finally {
    claimingMilestone.set(null);
  }
}

export function openReferralSection() {
  activeMissionsSubTab.set('referrals');
  navigateTo('tasks');
}
