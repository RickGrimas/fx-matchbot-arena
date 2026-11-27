import copy
import json
import logging
import re
from typing import Any, Dict, List, Optional

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.session import AsyncSessionLocal
from app.models.referral_claim import ReferralMilestoneClaim
from app.models.system_setting import SystemSetting
from app.models.user import User
from app.schemas.referral import ReferralSettingsSchema

logger = logging.getLogger("fxtdm.referrals")

VALID_MATH_MODES = ("linear", "progressive", "tiered_rank")

DEFAULT_MILESTONES = [3, 5, 10, 25, 50, 100]

PROGRESSIVE_SPIN_TIERS = [1, 2, 3, 6, 10, 15]

RANK_TIERS: List[Dict[str, Any]] = [
    {
        "rank_id": "bronze",
        "min_referrals": 0,
        "rate_multiplier": 1.0,
        "badge_emoji": "🥉",
        "title_uz": "Bronze Squad",
        "title_ru": "Bronze Squad",
        "title_en": "Bronze Squad",
    },
    {
        "rank_id": "silver",
        "min_referrals": 5,
        "rate_multiplier": 1.2,
        "badge_emoji": "🥈",
        "title_uz": "Silver Squad",
        "title_ru": "Silver Squad",
        "title_en": "Silver Squad",
    },
    {
        "rank_id": "gold",
        "min_referrals": 15,
        "rate_multiplier": 1.5,
        "badge_emoji": "🥇",
        "title_uz": "Gold Squad",
        "title_ru": "Gold Squad",
        "title_en": "Gold Squad",
    },
    {
        "rank_id": "ace",
        "min_referrals": 30,
        "rate_multiplier": 1.8,
        "badge_emoji": "💎",
        "title_uz": "Ace Squad",
        "title_ru": "Ace Squad",
        "title_en": "Ace Squad",
    },
    {
        "rank_id": "conqueror",
        "min_referrals": 50,
        "rate_multiplier": 2.0,
        "badge_emoji": "👑",
        "title_uz": "Conqueror Squad",
        "title_ru": "Conqueror Squad",
        "title_en": "Conqueror Squad",
    },
]

DEFAULT_REFERRAL_SETTINGS: Dict[str, Any] = ReferralSettingsSchema().model_dump()


class ReferralService:
    def __init__(self) -> None:
        self._config: Dict[str, Any] = copy.deepcopy(DEFAULT_REFERRAL_SETTINGS)
        self._is_initialized: bool = False
        self._bot_username: str = ""

    def _normalize_config(self, raw: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        merged = copy.deepcopy(DEFAULT_REFERRAL_SETTINGS)
        if isinstance(raw, dict):
            for key, default_val in DEFAULT_REFERRAL_SETTINGS.items():
                if key in raw and raw[key] is not None:
                    merged[key] = raw[key]
        validated = ReferralSettingsSchema(**merged)
        return validated.model_dump()

    async def init_settings(self) -> None:
        """Load referral settings from SystemSetting DB table on startup."""
        try:
            async with AsyncSessionLocal() as session:
                stmt = select(SystemSetting).where(SystemSetting.key == "referral_settings")
                res = await session.execute(stmt)
                st = res.scalar_one_or_none()
                if st and st.value_json:
                    parsed = json.loads(st.value_json)
                    self._config = self._normalize_config(parsed)
                    # Enforce zero welcome bonus for new users per strict platform rules
                    if self._config.get("welcome_bonus_coins", 0) > 0:
                        self._config["welcome_bonus_coins"] = 0
                        st.value_json = json.dumps(self._config, ensure_ascii=False)
                        session.add(st)
                        await session.commit()
                    self._is_initialized = True
                    logger.info(
                        "Loaded referral_settings from DB: enabled=%s, mode=%s, base_coins=%s, welcome_coins=%s",
                        self._config["is_enabled"],
                        self._config["math_mode"],
                        self._config["base_reward_coins"],
                        self._config.get("welcome_bonus_coins", 0),
                    )
                    return
        except Exception as e:
            logger.warning(f"Could not load referral_settings from DB: {e}. Using defaults.")

        self._config = copy.deepcopy(DEFAULT_REFERRAL_SETTINGS)
        self._is_initialized = True

    async def save_settings(
        self,
        session: AsyncSession,
        new_config: Dict[str, Any],
        updated_by: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Validate, persist, and cache updated referral settings."""
        normalized = self._normalize_config(new_config)
        serialized = json.dumps(normalized, ensure_ascii=False)

        stmt = select(SystemSetting).where(SystemSetting.key == "referral_settings")
        res = await session.execute(stmt)
        st = res.scalar_one_or_none()

        if st:
            st.value_json = serialized
            if updated_by:
                st.updated_by = updated_by
        else:
            session.add(
                SystemSetting(
                    key="referral_settings",
                    value_json=serialized,
                    updated_by=updated_by or "system",
                )
            )

        await session.commit()
        self._config = copy.deepcopy(normalized)
        self._is_initialized = True
        return copy.deepcopy(self._config)

    def get_settings(self) -> Dict[str, Any]:
        return copy.deepcopy(self._config)

    def is_enabled(self) -> bool:
        return bool(self._config.get("is_enabled", True))

    def set_bot_username(self, username: Optional[str]) -> None:
        cleaned = (username or "").strip().lstrip("@")
        if cleaned:
            self._bot_username = cleaned

    def get_bot_username(self) -> str:
        if self._bot_username:
            return self._bot_username
        cfg_name = (self._config.get("bot_username") or "").strip().lstrip("@")
        if cfg_name:
            return cfg_name
        env_name = (getattr(settings, "BOT_USERNAME", "") or "").strip().lstrip("@")
        return env_name or "fx_arena_bot"

    def build_referral_links(self, telegram_id: int) -> Dict[str, str]:
        code = f"ref_{int(telegram_id)}"
        bot_username = self.get_bot_username()
        return {
            "referral_code": code,
            "bot_referral_link": f"https://t.me/{bot_username}?start={code}",
            "webapp_referral_link": f"https://t.me/{bot_username}?startapp={code}",
        }

    @staticmethod
    def get_rank_for_count(
        referrals_count: int,
        base_coins: int,
        base_spins: int,
        math_mode: str = "linear",
    ) -> Dict[str, Any]:
        count = max(0, int(referrals_count or 0))
        current_idx = 0
        for idx, tier in enumerate(RANK_TIERS):
            if count >= tier["min_referrals"]:
                current_idx = idx
            else:
                break

        tier = RANK_TIERS[current_idx]
        next_tier = RANK_TIERS[current_idx + 1] if current_idx + 1 < len(RANK_TIERS) else None
        effective_multiplier = tier["rate_multiplier"] if math_mode == "tiered_rank" else 1.0

        return {
            "rank_id": tier["rank_id"],
            "title_uz": tier["title_uz"],
            "title_ru": tier["title_ru"],
            "title_en": tier["title_en"],
            "badge_emoji": tier["badge_emoji"],
            "min_referrals": tier["min_referrals"],
            "next_min_referrals": next_tier["min_referrals"] if next_tier else None,
            "rate_multiplier": effective_multiplier,
            "per_invite_coins": int(round(max(0, int(base_coins)) * effective_multiplier)),
            "per_invite_spins": max(0, int(base_spins)),
        }

    @staticmethod
    def calculate_milestones(
        base_coins: int,
        base_spins: int,
        math_mode: str = "linear",
        milestones: Optional[List[int]] = None,
    ) -> List[Dict[str, Any]]:
        cleaned_targets = sorted({int(m) for m in (milestones or DEFAULT_MILESTONES) if int(m) > 0})
        if not cleaned_targets:
            cleaned_targets = list(DEFAULT_MILESTONES)

        b_coins = max(0, int(base_coins or 0))
        b_spins = max(0, int(base_spins or 0))
        spin_unit = 0 if (b_coins == 0 and b_spins == 0) else max(1, b_spins)
        mode = math_mode if math_mode in VALID_MATH_MODES else "linear"

        items: List[Dict[str, Any]] = []
        for idx, target in enumerate(cleaned_targets, start=1):
            if mode == "progressive":
                multiplier = round(0.4 + 0.2 * idx, 2)
                reward_coins = int(round(target * b_coins * multiplier))
                tier_spin = (
                    PROGRESSIVE_SPIN_TIERS[idx - 1]
                    if idx <= len(PROGRESSIVE_SPIN_TIERS)
                    else max(1, int(round(target * 0.15)))
                )
                reward_spins = tier_spin * spin_unit
            else:
                # Both "linear" (50% cashback) and "tiered_rank" (chest + rank multiplier)
                multiplier = 0.5
                reward_coins = int(round(target * b_coins * 0.5))
                reward_spins = max(1, target // 5) * spin_unit

            items.append(
                {
                    "step_index": idx,
                    "target_count": target,
                    "title_uz": f"{target} ta do'st",
                    "title_ru": f"{target} друзей",
                    "title_en": f"{target} Friends",
                    "multiplier": multiplier,
                    "reward_coins": reward_coins,
                    "reward_spins": reward_spins,
                }
            )
        return items

    @classmethod
    def generate_all_modes_preview(
        cls,
        base_coins: int,
        base_spins: int,
        milestones: Optional[List[int]] = None,
    ) -> Dict[str, Any]:
        b_coins = max(0, int(base_coins or 0))
        b_spins = max(0, int(base_spins or 0))

        rank_rates = [
            {
                "rank_id": tier["rank_id"],
                "title": tier["title_uz"],
                "badge_emoji": tier["badge_emoji"],
                "min_referrals": tier["min_referrals"],
                "rate_multiplier": tier["rate_multiplier"],
                "per_invite_coins": int(round(b_coins * tier["rate_multiplier"])),
                "per_invite_spins": b_spins,
            }
            for tier in RANK_TIERS
        ]

        return {
            "linear": {
                "milestones": cls.calculate_milestones(b_coins, b_spins, "linear", milestones),
            },
            "progressive": {
                "milestones": cls.calculate_milestones(b_coins, b_spins, "progressive", milestones),
            },
            "tiered_rank": {
                "milestones": cls.calculate_milestones(b_coins, b_spins, "tiered_rank", milestones),
                "rank_rates": rank_rates,
            },
        }

    @staticmethod
    def parse_referral_param(raw_param: Optional[str]) -> Optional[int]:
        if not raw_param:
            return None
        cleaned = str(raw_param).strip()
        match = re.search(r"(?:^|\s)ref[_-](\d+)$", cleaned, flags=re.IGNORECASE)
        if not match:
            return None
        try:
            tg_id = int(match.group(1))
            return tg_id if tg_id > 0 else None
        except ValueError:
            return None

    async def attach_pending_referral(
        self,
        session: AsyncSession,
        new_user: User,
        referrer_tg_id: Optional[int],
        is_brand_new_user: bool = True,
    ) -> bool:
        """
        Phase 1 (Anti-Cheat): Record pending inviter for brand-new users only.
        No coins or spins are credited until the user completes verification/activation.
        """
        if not self.is_enabled() or not referrer_tg_id or not is_brand_new_user:
            return False

        if int(new_user.telegram_id) == int(referrer_tg_id):
            return False

        if new_user.referred_by_id is not None or new_user.referral_rewarded:
            return False

        ref_stmt = select(User).where(User.telegram_id == int(referrer_tg_id))
        ref_res = await session.execute(ref_stmt)
        referrer = ref_res.scalar_one_or_none()
        if not referrer or referrer.is_banned:
            return False

        # Prevent circular referral chains (A invited B, B cannot invite A)
        if referrer.referred_by_id is not None and int(referrer.referred_by_id) == int(new_user.telegram_id):
            return False

        new_user.referred_by_id = int(referrer.telegram_id)
        new_user.referral_status = "pending"
        await session.commit()
        await session.refresh(new_user)
        return True

    async def qualify_and_reward_referral(
        self,
        session: AsyncSession,
        user: User,
        bot: Any = None,
    ) -> Optional[Dict[str, Any]]:
        """
        Phase 2 (Atomic Qualification): Credit inviter & welcome bonus once per user.
        Triggered after mandatory subscription verification or Mini App authorization.
        """
        if not self.is_enabled():
            return None
        if not user or user.is_banned:
            return None
        if not user.referred_by_id or user.referral_rewarded:
            return None

        referrer_tg_id = int(user.referred_by_id)
        if referrer_tg_id == int(user.telegram_id):
            return None

        # Atomic guard against double-reward race conditions
        claim_stmt = (
            update(User)
            .where(
                User.id == user.id,
                User.referral_rewarded == False,
                User.referred_by_id.isnot(None),
            )
            .values(referral_rewarded=True, referral_status="qualified")
        )
        claim_res = await session.execute(claim_stmt)
        if (claim_res.rowcount or 0) == 0:
            await session.rollback()
            return None

        ref_stmt = select(User).where(User.telegram_id == referrer_tg_id)
        ref_res = await session.execute(ref_stmt)
        referrer = ref_res.scalar_one_or_none()
        if not referrer or referrer.is_banned:
            await session.rollback()
            return None

        cfg = self._config
        rank_info = self.get_rank_for_count(
            referrals_count=referrer.referrals_count or 0,
            base_coins=cfg["base_reward_coins"],
            base_spins=cfg["base_reward_spins"],
            math_mode=cfg["math_mode"],
        )
        inviter_coins = int(rank_info["per_invite_coins"])
        inviter_spins = int(rank_info["per_invite_spins"])
        welcome_coins = max(0, int(cfg.get("welcome_bonus_coins", 0)))
        welcome_spins = max(0, int(cfg.get("welcome_bonus_spins", 0)))

        # SQL-level atomic increments to preserve concurrency integrity
        await session.execute(
            update(User)
            .where(User.id == referrer.id)
            .values(
                referrals_count=User.referrals_count + 1,
                tournament_referrals=User.tournament_referrals + 1,
                coins=User.coins + inviter_coins,
                lifetime_coins=User.lifetime_coins + inviter_coins,
                bonus_spins=User.bonus_spins + inviter_spins,
                referral_coins_earned=User.referral_coins_earned + inviter_coins,
                referral_spins_earned=User.referral_spins_earned + inviter_spins,
            )
        )

        if welcome_coins > 0 or welcome_spins > 0:
            await session.execute(
                update(User)
                .where(User.id == user.id)
                .values(
                    coins=User.coins + welcome_coins,
                    lifetime_coins=User.lifetime_coins + welcome_coins,
                    bonus_spins=User.bonus_spins + welcome_spins,
                )
            )

        await session.commit()
        await session.refresh(referrer)
        await session.refresh(user)

        new_count = int(referrer.referrals_count or 0)
        milestones_list = [int(m) for m in cfg.get("milestones", DEFAULT_MILESTONES)]
        unlocked_milestone = new_count if new_count in milestones_list else None

        notified = await self._send_inviter_notification(
            bot=bot,
            referrer=referrer,
            invited_user=user,
            inviter_coins=inviter_coins,
            inviter_spins=inviter_spins,
            new_count=new_count,
            unlocked_milestone=unlocked_milestone,
        )

        return {
            "inviter_telegram_id": referrer.telegram_id,
            "inviter_coins": inviter_coins,
            "inviter_spins": inviter_spins,
            "welcome_coins": welcome_coins,
            "welcome_spins": welcome_spins,
            "new_referrals_count": new_count,
            "unlocked_milestone": unlocked_milestone,
            "notified": notified,
        }

    async def _send_inviter_notification(
        self,
        bot: Any,
        referrer: User,
        invited_user: User,
        inviter_coins: int,
        inviter_spins: int,
        new_count: int,
        unlocked_milestone: Optional[int],
    ) -> bool:
        active_bot = bot
        if active_bot is None:
            try:
                from app.bot.bot import bot as global_bot
                active_bot = global_bot
            except Exception:
                active_bot = None

        if active_bot is None:
            return False

        lang = (referrer.language or "uz").lower()
        friend_label = (
            f"@{invited_user.username}"
            if invited_user.username
            else (invited_user.in_game_name or invited_user.first_name or f"ID:{invited_user.telegram_id}")
        )

        reward_parts = []
        if inviter_coins > 0:
            reward_parts.append(f"+{inviter_coins:,} FX Coin")
        if inviter_spins > 0:
            reward_parts.append(f"+{inviter_spins} Spin")
        reward_str = " va ".join(reward_parts) if lang == "uz" else (" и ".join(reward_parts) if lang == "ru" else " & ".join(reward_parts))

        if lang == "ru":
            text = (
                f"🎉 <b>Новый реферал подтверждён!</b>\n\n"
                f"👤 Ваш друг <b>{friend_label}</b> присоединился к FX ARENA по вашей ссылке.\n"
                f"🎁 Начислено: <b>{reward_str or 'Бонус'}</b>\n"
                f"👥 Всего друзей: <b>{new_count}</b>"
            )
            if unlocked_milestone:
                text += f"\n\n🏆 <b>Открыт сундук этапа ({unlocked_milestone} друзей)!</b> Заберите награду в Mini App."
        elif lang == "en":
            text = (
                f"🎉 <b>New Referral Confirmed!</b>\n\n"
                f"👤 Your friend <b>{friend_label}</b> joined FX ARENA via your invite link.\n"
                f"🎁 Rewarded: <b>{reward_str or 'Bonus'}</b>\n"
                f"👥 Total invited: <b>{new_count}</b>"
            )
            if unlocked_milestone:
                text += f"\n\n🏆 <b>Milestone Chest Unlocked ({unlocked_milestone} friends)!</b> Claim it inside the Mini App."
        else:
            text = (
                f"🎉 <b>Yangi referal tasdiqlandi!</b>\n\n"
                f"👤 Do'stingiz <b>{friend_label}</b> sizning taklif havolangiz orqali FX ARENA'ga qo'shildi.\n"
                f"🎁 Hisobingizga: <b>{reward_str or 'Bonus'}</b> qo'shildi!\n"
                f"👥 Jami do'stlaringiz: <b>{new_count} ta</b>"
            )
            if unlocked_milestone:
                text += f"\n\n🏆 <b>{unlocked_milestone} ta do'st bosqichi ochildi!</b> Mini App ichida qo'shimcha sandiqni oling."

        try:
            await active_bot.send_message(
                chat_id=int(referrer.telegram_id),
                text=text,
                parse_mode="HTML",
            )
            return True
        except Exception as e:
            logger.warning(f"Could not send referral notification to {referrer.telegram_id}: {e}")
            return False

    async def claim_milestone(
        self,
        session: AsyncSession,
        user: User,
        milestone_target: int,
    ) -> Dict[str, Any]:
        if not self.is_enabled():
            raise ValueError("Referal tizimi hozirda vaqtincha o'chirilgan.")

        cfg = self._config
        milestones_calc = self.calculate_milestones(
            base_coins=cfg["base_reward_coins"],
            base_spins=cfg["base_reward_spins"],
            math_mode=cfg["math_mode"],
            milestones=cfg.get("milestones"),
        )
        target_item = next((m for m in milestones_calc if m["target_count"] == int(milestone_target)), None)
        if not target_item:
            raise ValueError("Bunday referal bosqichi topilmadi.")

        if int(user.referrals_count or 0) < int(milestone_target):
            raise ValueError(
                f"Ushbu bosqichni ochish uchun kamida {milestone_target} ta tasdiqlangan do'st kerak."
            )

        existing_stmt = select(ReferralMilestoneClaim).where(
            ReferralMilestoneClaim.user_id == user.id,
            ReferralMilestoneClaim.milestone_target == int(milestone_target),
        )
        existing_res = await session.execute(existing_stmt)
        if existing_res.scalar_one_or_none() is not None:
            raise ValueError("Ushbu bosqich mukofoti allaqachon olingan.")

        reward_coins = int(target_item["reward_coins"])
        reward_spins = int(target_item["reward_spins"])

        claim_row = ReferralMilestoneClaim(
            user_id=user.id,
            telegram_id=int(user.telegram_id),
            milestone_target=int(milestone_target),
            reward_coins=reward_coins,
            reward_spins=reward_spins,
            math_mode=cfg["math_mode"],
        )
        session.add(claim_row)

        await session.execute(
            update(User)
            .where(User.id == user.id)
            .values(
                coins=User.coins + reward_coins,
                lifetime_coins=User.lifetime_coins + reward_coins,
                bonus_spins=User.bonus_spins + reward_spins,
                referral_coins_earned=User.referral_coins_earned + reward_coins,
                referral_spins_earned=User.referral_spins_earned + reward_spins,
            )
        )

        try:
            await session.commit()
        except IntegrityError:
            await session.rollback()
            raise ValueError("Ushbu bosqich mukofoti allaqachon olingan.")

        await session.refresh(user)
        return {
            "status": "success",
            "milestone_target": int(milestone_target),
            "reward_coins": reward_coins,
            "reward_spins": reward_spins,
            "new_coins_balance": int(user.coins or 0),
            "new_spins_balance": int(user.bonus_spins or 0),
            "message": f"{milestone_target} ta do'st bosqichi mukofoti hisobingizga qo'shildi!",
        }

    async def get_user_referral_overview(
        self,
        session: AsyncSession,
        user: User,
    ) -> Dict[str, Any]:
        cfg = self._config
        links = self.build_referral_links(int(user.telegram_id))
        referrals_count = int(user.referrals_count or 0)

        claims_stmt = select(ReferralMilestoneClaim).where(ReferralMilestoneClaim.user_id == user.id)
        claims_res = await session.execute(claims_stmt)
        claims_by_target = {c.milestone_target: c for c in claims_res.scalars().all()}

        raw_milestones = self.calculate_milestones(
            base_coins=cfg["base_reward_coins"],
            base_spins=cfg["base_reward_spins"],
            math_mode=cfg["math_mode"],
            milestones=cfg.get("milestones"),
        )

        milestones_out: List[Dict[str, Any]] = []
        claimable_count = 0
        for item in raw_milestones:
            target = item["target_count"]
            claimed = claims_by_target.get(target)
            if claimed:
                status_val = "claimed"
                item_coins = int(claimed.reward_coins)
                item_spins = int(claimed.reward_spins)
                claimed_at = claimed.claimed_at
            elif referrals_count >= target:
                status_val = "claimable"
                item_coins = int(item["reward_coins"])
                item_spins = int(item["reward_spins"])
                claimed_at = None
                claimable_count += 1
            else:
                status_val = "locked"
                item_coins = int(item["reward_coins"])
                item_spins = int(item["reward_spins"])
                claimed_at = None

            milestones_out.append(
                {
                    **item,
                    "reward_coins": item_coins,
                    "reward_spins": item_spins,
                    "status": status_val,
                    "claimed_at": claimed_at,
                }
            )

        friends_stmt = (
            select(User)
            .where(User.referred_by_id == int(user.telegram_id))
            .order_by(User.created_at.desc())
            .limit(100)
        )
        friends_res = await session.execute(friends_stmt)
        friends_rows = friends_res.scalars().all()

        pending_count = 0
        invited_friends: List[Dict[str, Any]] = []
        for f in friends_rows:
            f_status = f.referral_status if f.referral_status in ("pending", "qualified") else ("qualified" if f.referral_rewarded else "pending")
            if f_status == "pending":
                pending_count += 1
            display = f.in_game_name or f.first_name or (f"@{f.username}" if f.username else f"ID:{f.telegram_id}")
            invited_friends.append(
                {
                    "id": f.id,
                    "telegram_id": int(f.telegram_id),
                    "display_name": display,
                    "username": f.username,
                    "avatar_url": f.avatar_url,
                    "status": f_status,
                    "rewarded": bool(f.referral_rewarded),
                    "joined_at": f.created_at,
                }
            )

        current_rank = self.get_rank_for_count(
            referrals_count=referrals_count,
            base_coins=cfg["base_reward_coins"],
            base_spins=cfg["base_reward_spins"],
            math_mode=cfg["math_mode"],
        )

        return {
            "is_enabled": bool(cfg["is_enabled"]),
            **links,
            "share_text_uz": cfg["share_text_uz"],
            "share_text_ru": cfg["share_text_ru"],
            "share_text_en": cfg["share_text_en"],
            "math_mode": cfg["math_mode"],
            "base_reward_coins": int(cfg["base_reward_coins"]),
            "base_reward_spins": int(cfg["base_reward_spins"]),
            "welcome_bonus_coins": int(cfg["welcome_bonus_coins"]),
            "welcome_bonus_spins": int(cfg["welcome_bonus_spins"]),
            "referrals_count": referrals_count,
            "pending_referrals_count": pending_count,
            "referral_coins_earned": int(user.referral_coins_earned or 0),
            "referral_spins_earned": int(user.referral_spins_earned or 0),
            "claimable_milestones_count": claimable_count,
            "current_rank": current_rank,
            "milestones": milestones_out,
            "invited_friends": invited_friends,
        }

    async def get_admin_referral_dashboard(self, session: AsyncSession) -> Dict[str, Any]:
        cfg = self.get_settings()
        cfg["bot_username"] = self.get_bot_username()

        total_qualified = await session.scalar(
            select(func.count(User.id)).where(User.referral_status == "qualified")
        ) or 0
        total_pending = await session.scalar(
            select(func.count(User.id)).where(User.referral_status == "pending")
        ) or 0
        total_coins_distributed = await session.scalar(
            select(func.coalesce(func.sum(User.referral_coins_earned), 0))
        ) or 0
        total_spins_distributed = await session.scalar(
            select(func.coalesce(func.sum(User.referral_spins_earned), 0))
        ) or 0
        total_milestone_claims = await session.scalar(
            select(func.count(ReferralMilestoneClaim.id))
        ) or 0

        top_stmt = (
            select(User)
            .where(User.referrals_count > 0)
            .order_by(User.referrals_count.desc(), User.referral_coins_earned.desc())
            .limit(20)
        )
        top_res = await session.execute(top_stmt)
        top_referrers = []
        for idx, u in enumerate(top_res.scalars().all(), start=1):
            rank_info = self.get_rank_for_count(
                referrals_count=u.referrals_count or 0,
                base_coins=cfg["base_reward_coins"],
                base_spins=cfg["base_reward_spins"],
                math_mode=cfg["math_mode"],
            )
            top_referrers.append(
                {
                    "rank_pos": idx,
                    "id": u.id,
                    "telegram_id": int(u.telegram_id),
                    "username": u.username,
                    "display_name": u.in_game_name or u.first_name or (f"@{u.username}" if u.username else f"ID:{u.telegram_id}"),
                    "referrals_count": int(u.referrals_count or 0),
                    "referral_coins_earned": int(u.referral_coins_earned or 0),
                    "referral_spins_earned": int(u.referral_spins_earned or 0),
                    "squad_rank": rank_info["title_uz"],
                    "squad_badge": rank_info["badge_emoji"],
                }
            )

        modes_preview = self.generate_all_modes_preview(
            base_coins=cfg["base_reward_coins"],
            base_spins=cfg["base_reward_spins"],
            milestones=cfg.get("milestones"),
        )

        return {
            "settings": cfg,
            "telemetry": {
                "total_qualified_referrals": int(total_qualified),
                "total_pending_referrals": int(total_pending),
                "total_coins_distributed": int(total_coins_distributed),
                "total_spins_distributed": int(total_spins_distributed),
                "total_milestone_claims": int(total_milestone_claims),
            },
            "top_referrers": top_referrers,
            "modes_preview": modes_preview,
        }


referral_service = ReferralService()
