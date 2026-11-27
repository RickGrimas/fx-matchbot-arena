import json
import logging
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy import select, update, func, and_, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cards_catalog import BASE_CARDS_CATALOG
from app.models.season import Season
from app.models.season_card import SeasonCard
from app.models.system_setting import SystemSetting
from app.services.secret_cards_service import secret_cards_service, KEY_CARDS_ADMIN

logger = logging.getLogger("fxtdm.event_cards")


class EventCardsService:
    """
    Tournament / Event Cards Lifecycle & Staging Service:
    - Active Event Cards (25 live cards currently appearing in Mystery Grid / TMA)
    - Next Event Draft Staging (25 slots prepared in advance for upcoming season)
    - 1-Click Card Reprint & Re-use from Past Seasons Archive
    - Atomic Event Rollover (Archives old cards, activates draft cards, and preps next draft)
    - Synchronizes active SeasonCard rows into cards_admin_config for player catalog
    """

    def _card_to_dict(self, card: SeasonCard) -> Dict[str, Any]:
        stats = {}
        if card.stats_json:
            try:
                stats = json.loads(card.stats_json)
                if not isinstance(stats, dict):
                    stats = {}
            except Exception:
                stats = {}

        return {
            "id": card.id,
            "season_id": card.season_id,
            "season_number": card.season_number,
            "code": card.code,
            "name_uz": card.name_uz,
            "name_ru": card.name_ru,
            "name_en": card.name_en,
            "subtitle_uz": card.subtitle_uz,
            "subtitle_ru": card.subtitle_ru,
            "subtitle_en": card.subtitle_en,
            "rarity": card.rarity,
            "rating": card.rating,
            "stage": card.stage,
            "image_url": card.image_url,
            "accent_hex": card.accent_hex,
            "secondary_hex": card.secondary_hex,
            "secondary_accent_hex": card.secondary_accent_hex,
            "emblem_icon": card.emblem_icon,
            "weapon_tag": card.weapon_tag,
            "stats": stats,
            "drop_tier": card.drop_tier,
            "coin_level_cost": card.coin_level_cost,
            "grid_position": card.grid_position,
            "status": card.status,
            "is_active": card.is_active,
            "original_card_id": card.original_card_id,
            "times_reused": card.times_reused,
            "created_at": card.created_at,
            "updated_at": card.updated_at,
        }

    async def get_active_season(self, db: AsyncSession) -> Season:
        """Fetch active season or activate latest existing season (fallback to creating new)."""
        stmt = select(Season).where(Season.is_active == True).order_by(desc(Season.number)).limit(1)
        res = await db.execute(stmt)
        season = res.scalar_one_or_none()
        if not season:
            stmt_any = select(Season).order_by(desc(Season.number)).limit(1)
            res_any = await db.execute(stmt_any)
            latest = res_any.scalar_one_or_none()
            if latest:
                latest.is_active = True
                latest.status = "active"
                await db.flush()
                return latest

            max_num_stmt = select(func.max(Season.number))
            max_num = (await db.execute(max_num_stmt)).scalar() or 0
            new_num = max_num + 1

            season = Season(
                number=new_num,
                name=f"Musobaqa {new_num}: Genesis",
                theme_code="genesis",
                status="active",
                is_active=True,
                start_date=datetime.utcnow(),
                end_date=datetime.utcnow() + timedelta(days=60),
                prize_1st="1800 UC",
                prize_2nd="660 UC",
                prize_3rd="325 UC"
            )
            db.add(season)
            await db.flush()
        return season

    async def seed_initial_active_cards(self, db: AsyncSession, season: Season) -> List[SeasonCard]:
        """Seed initial 25 cards into season_cards from BASE_CARDS_CATALOG."""
        cards: List[SeasonCard] = []
        for idx, c in enumerate(BASE_CARDS_CATALOG):
            slot = idx + 1
            code = c.get("code") or f"FX-{slot:02d}"
            names = c.get("name") or {}
            subtitles = c.get("subtitle") or {}
            stats = c.get("stats") or {"atk": 95, "def": 90, "spd": 90}
            rarity = c.get("rarity") or ("gold" if slot == 20 else ("mythic" if 17 <= slot <= 22 else ("epic" if 23 <= slot <= 25 else "standard")))

            card = SeasonCard(
                season_id=season.id,
                season_number=season.number,
                code=code,
                name_uz=names.get("uz") or f"Karta #{slot}",
                name_ru=names.get("ru") or f"Карта #{slot}",
                name_en=names.get("en") or f"Card #{slot}",
                subtitle_uz=subtitles.get("uz") or "",
                subtitle_ru=subtitles.get("ru") or "",
                subtitle_en=subtitles.get("en") or "",
                rarity=rarity,
                rating=int(c.get("rating") or 95),
                stage=c.get("stage") or "I",
                image_url=c.get("image") or f"/images/cards/card_{slot:02d}.png",
                accent_hex=c.get("accentHex") or "#4ADE80",
                secondary_hex=c.get("secondaryHex") or "#22C55E",
                secondary_accent_hex=c.get("secondaryAccentHex"),
                emblem_icon=c.get("emblemIcon") or "shield",
                weapon_tag=c.get("weaponTag") or "PUBG TACTICAL",
                stats_json=json.dumps(stats, ensure_ascii=False),
                drop_tier="medium" if rarity == "standard" else "low",
                coin_level_cost=2000,
                grid_position=slot,
                status="active",
                is_active=True,
                times_reused=0,
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow()
            )
            db.add(card)
            cards.append(card)

        await db.commit()
        logger.info(f"Seeded 25 active cards for Season #{season.number}")
        return cards

    async def get_active_event_cards(self, db: AsyncSession) -> List[Dict[str, Any]]:
        """Fetch current active 25 cards for live tournament."""
        season = await self.get_active_season(db)
        stmt = (
            select(SeasonCard)
            .where(SeasonCard.season_number == season.number, SeasonCard.status == "active")
            .order_by(SeasonCard.grid_position.asc(), SeasonCard.id.asc())
        )
        res = await db.execute(stmt)
        cards = res.scalars().all()

        if len(cards) < 25:
            # Seed if empty or missing
            if len(cards) == 0:
                cards = await self.seed_initial_active_cards(db, season)

        return [self._card_to_dict(c) for c in cards]

    async def get_draft_season_number(self, db: AsyncSession) -> int:
        """Determine next draft season number."""
        active_season = await self.get_active_season(db)
        return active_season.number + 1

    async def get_or_create_draft_cards(self, db: AsyncSession, target_season_number: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        Fetch draft cards for upcoming event.
        If draft cards do not exist yet, automatically clones the 25 active cards into draft status.
        """
        draft_num = target_season_number or await self.get_draft_season_number(db)
        stmt = (
            select(SeasonCard)
            .where(SeasonCard.season_number == draft_num, SeasonCard.status == "draft")
            .order_by(SeasonCard.grid_position.asc(), SeasonCard.id.asc())
        )
        res = await db.execute(stmt)
        draft_cards = res.scalars().all()

        if len(draft_cards) == 0:
            # Clone active cards to draft
            active_cards = await self.get_active_event_cards(db)
            new_drafts: List[SeasonCard] = []
            for ac in active_cards:
                cloned = SeasonCard(
                    season_id=None,
                    season_number=draft_num,
                    code=f"FX-S{draft_num}-{ac.get('grid_position', 1):02d}",
                    name_uz=ac["name_uz"],
                    name_ru=ac["name_ru"],
                    name_en=ac["name_en"],
                    subtitle_uz=ac.get("subtitle_uz"),
                    subtitle_ru=ac.get("subtitle_ru"),
                    subtitle_en=ac.get("subtitle_en"),
                    rarity=ac["rarity"],
                    rating=ac.get("rating", 95),
                    stage=ac.get("stage", "I"),
                    image_url=ac["image_url"],
                    accent_hex=ac.get("accent_hex", "#4ADE80"),
                    secondary_hex=ac.get("secondary_hex", "#22C55E"),
                    secondary_accent_hex=ac.get("secondary_accent_hex"),
                    emblem_icon=ac.get("emblem_icon", "shield"),
                    weapon_tag=ac.get("weapon_tag", "PUBG TACTICAL"),
                    stats_json=json.dumps(ac.get("stats") or {}, ensure_ascii=False),
                    drop_tier=ac.get("drop_tier", "medium"),
                    coin_level_cost=ac.get("coin_level_cost", 2000),
                    grid_position=ac.get("grid_position", 1),
                    status="draft",
                    is_active=False,
                    original_card_id=ac["id"],
                    times_reused=0,
                    created_at=datetime.utcnow(),
                    updated_at=datetime.utcnow()
                )
                db.add(cloned)
                new_drafts.append(cloned)
            await db.commit()
            draft_cards = new_drafts
            logger.info(f"Initialized 25 draft cards for upcoming Season #{draft_num}")

        return [self._card_to_dict(c) for c in draft_cards]

    async def update_draft_card(
        self,
        db: AsyncSession,
        card_id: int,
        payload: Dict[str, Any],
        admin_name: str = "admin"
    ) -> Dict[str, Any]:
        """Update properties of a draft card before it goes live."""
        stmt = select(SeasonCard).where(SeasonCard.id == card_id, SeasonCard.status == "draft")
        res = await db.execute(stmt)
        card = res.scalar_one_or_none()
        if not card:
            raise ValueError(f"Qoralama (draft) karta #{card_id} topilmadi yoki u allaqachon faollashtirilgan.")

        allowed_fields = [
            "code", "name_uz", "name_ru", "name_en",
            "subtitle_uz", "subtitle_ru", "subtitle_en",
            "rarity", "rating", "stage", "image_url",
            "accent_hex", "secondary_hex", "weapon_tag",
            "drop_tier", "coin_level_cost", "grid_position"
        ]

        for field in allowed_fields:
            if field in payload and payload[field] is not None:
                setattr(card, field, payload[field])

        card.updated_at = datetime.utcnow()
        await db.commit()
        await db.refresh(card)
        return self._card_to_dict(card)

    async def reprint_card_to_draft(
        self,
        db: AsyncSession,
        source_card_id: int,
        target_grid_position: int,
        target_season_number: Optional[int] = None,
        admin_name: str = "admin"
    ) -> Dict[str, Any]:
        """
        Reprint / Clone any past archived or active card into a draft slot.
        Increments source card's times_reused counter.
        """
        src_stmt = select(SeasonCard).where(SeasonCard.id == source_card_id)
        src_res = await db.execute(src_stmt)
        src_card = src_res.scalar_one_or_none()
        if not src_card:
            raise ValueError(f"Manba karta #{source_card_id} topilmadi.")

        draft_num = target_season_number or await self.get_draft_season_number(db)

        # Check if a card already occupies target_grid_position in draft
        dst_stmt = select(SeasonCard).where(
            SeasonCard.season_number == draft_num,
            SeasonCard.status == "draft",
            SeasonCard.grid_position == target_grid_position
        )
        dst_res = await db.execute(dst_stmt)
        existing_draft_card = dst_res.scalar_one_or_none()

        now = datetime.utcnow()
        code_str = f"FX-S{draft_num}-{target_grid_position:02d}"

        if existing_draft_card:
            # Overwrite slot
            existing_draft_card.code = code_str
            existing_draft_card.name_uz = src_card.name_uz
            existing_draft_card.name_ru = src_card.name_ru
            existing_draft_card.name_en = src_card.name_en
            existing_draft_card.subtitle_uz = src_card.subtitle_uz
            existing_draft_card.subtitle_ru = src_card.subtitle_ru
            existing_draft_card.subtitle_en = src_card.subtitle_en
            existing_draft_card.rarity = src_card.rarity
            existing_draft_card.rating = src_card.rating
            existing_draft_card.stage = src_card.stage
            existing_draft_card.image_url = src_card.image_url
            existing_draft_card.accent_hex = src_card.accent_hex
            existing_draft_card.secondary_hex = src_card.secondary_hex
            existing_draft_card.secondary_accent_hex = src_card.secondary_accent_hex
            existing_draft_card.emblem_icon = src_card.emblem_icon
            existing_draft_card.weapon_tag = src_card.weapon_tag
            existing_draft_card.stats_json = src_card.stats_json
            existing_draft_card.drop_tier = src_card.drop_tier
            existing_draft_card.coin_level_cost = src_card.coin_level_cost
            existing_draft_card.original_card_id = src_card.id
            existing_draft_card.updated_at = now
            result_card = existing_draft_card
        else:
            new_card = SeasonCard(
                season_id=None,
                season_number=draft_num,
                code=code_str,
                name_uz=src_card.name_uz,
                name_ru=src_card.name_ru,
                name_en=src_card.name_en,
                subtitle_uz=src_card.subtitle_uz,
                subtitle_ru=src_card.subtitle_ru,
                subtitle_en=src_card.subtitle_en,
                rarity=src_card.rarity,
                rating=src_card.rating,
                stage=src_card.stage,
                image_url=src_card.image_url,
                accent_hex=src_card.accent_hex,
                secondary_hex=src_card.secondary_hex,
                secondary_accent_hex=src_card.secondary_accent_hex,
                emblem_icon=src_card.emblem_icon,
                weapon_tag=src_card.weapon_tag,
                stats_json=src_card.stats_json,
                drop_tier=src_card.drop_tier,
                coin_level_cost=src_card.coin_level_cost,
                grid_position=target_grid_position,
                status="draft",
                is_active=False,
                original_card_id=src_card.id,
                times_reused=0,
                created_at=now,
                updated_at=now
            )
            db.add(new_card)
            result_card = new_card

        # Increment source card times_reused
        src_card.times_reused = (src_card.times_reused or 0) + 1
        await db.commit()
        await db.refresh(result_card)

        logger.info(f"Reprinted card #{src_card.id} ({src_card.code}) into Season {draft_num} Slot {target_grid_position}")
        return self._card_to_dict(result_card)

    async def get_archived_cards_catalog(
        self,
        db: AsyncSession,
        season_number: Optional[int] = None,
        rarity: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Fetch all archived cards across past seasons with optional filters."""
        query = select(SeasonCard).where(SeasonCard.status == "archived")

        if season_number:
            query = query.where(SeasonCard.season_number == season_number)
        if rarity:
            query = query.where(SeasonCard.rarity == rarity.lower().strip())

        query = query.order_by(desc(SeasonCard.season_number), SeasonCard.grid_position.asc(), SeasonCard.id.asc())
        res = await db.execute(query)
        cards = res.scalars().all()
        return [self._card_to_dict(c) for c in cards]

    async def sync_active_cards_to_system_config(self, db: AsyncSession, active_cards: List[SeasonCard]) -> None:
        """
        Sync live SeasonCard list into SystemSetting KEY_CARDS_ADMIN so that
        the player Mini App catalog, Mystery Grid, and Secret Room instantly load these cards.
        """
        try:
            custom_cards_payload = []
            custom_limits = {}

            for c in active_cards:
                slot = c.grid_position or c.id
                custom_cards_payload.append({
                    "id": slot,
                    "code": c.code,
                    "name": {"uz": c.name_uz, "ru": c.name_ru, "en": c.name_en},
                    "subtitle": {"uz": c.subtitle_uz or "", "ru": c.subtitle_ru or "", "en": c.subtitle_en or ""},
                    "rarity": c.rarity,
                    "rating": c.rating,
                    "stage": c.stage,
                    "image": c.image_url,
                    "accentHex": c.accent_hex,
                    "secondaryHex": c.secondary_hex,
                    "secondaryAccentHex": c.secondary_accent_hex,
                    "emblemIcon": c.emblem_icon or "shield",
                    "weaponTag": c.weapon_tag or "PUBG TACTICAL",
                    "baseLevelCoins": c.coin_level_cost,
                })
                custom_limits[str(slot)] = c.coin_level_cost

            stmt = select(SystemSetting).where(SystemSetting.key == KEY_CARDS_ADMIN)
            res = await db.execute(stmt)
            setting = res.scalar_one_or_none()

            cfg_dict = {
                "base_level_coins": 2000,
                "formula_mode": "exponential",
                "custom_coin_limits": custom_limits,
                "custom_cards": custom_cards_payload
            }
            val_str = json.dumps(cfg_dict, ensure_ascii=False)
            now = datetime.utcnow()

            if setting:
                setting.value_json = val_str
                setting.updated_at = now
                setting.updated_by = "event_cards_rollover"
            else:
                setting = SystemSetting(
                    key=KEY_CARDS_ADMIN,
                    value_json=val_str,
                    description="FX PUBG Cards collection admin configuration & live cards",
                    updated_by="event_cards_rollover",
                    updated_at=now
                )
                db.add(setting)

            await db.commit()
            secret_cards_service.invalidate_cache()
            logger.info("Successfully synced active SeasonCards to cards_admin_config and invalidated cache.")
        except Exception as e:
            logger.error(f"Failed to sync active cards to system config: {e}", exc_info=True)

    async def rollover_to_next_season(
        self,
        db: AsyncSession,
        admin_name: str = "admin",
        auto_seed_next_draft: bool = True
    ) -> Dict[str, Any]:
        """
        Execute atomic event cards rollover:
        1. Archives all current active cards (status='archived', is_active=False).
        2. Activates draft cards for upcoming season (status='active', is_active=True).
        3. Updates system configuration so player TMA Mini App immediately renders new card pool.
        4. Pre-initializes the next draft pool (Season N+1) for future preparation.
        """
        active_season = await self.get_active_season(db)
        draft_num = active_season.number + 1

        # Check draft cards count
        d_stmt = select(SeasonCard).where(SeasonCard.season_number == draft_num, SeasonCard.status == "draft")
        d_res = await db.execute(d_stmt)
        draft_cards = d_res.scalars().all()

        if len(draft_cards) < 25:
            # Auto-complete or populate if missing
            draft_dicts = await self.get_or_create_draft_cards(db, target_season_number=draft_num)
            d_res2 = await db.execute(d_stmt)
            draft_cards = d_res2.scalars().all()

        # Step 1: Update active season in seasons table
        active_season.is_active = False
        active_season.status = "archived"
        active_season.end_date = datetime.utcnow()

        new_s_stmt = select(Season).where(Season.number == draft_num)
        new_s_res = await db.execute(new_s_stmt)
        new_season = new_s_res.scalar_one_or_none()
        if not new_season:
            new_season = Season(
                number=draft_num,
                name=f"Musobaqa {draft_num}: Yangi Bosqich",
                theme_code="apex",
                status="active",
                is_active=True,
                start_date=datetime.utcnow(),
                end_date=datetime.utcnow() + timedelta(days=60),
                prize_1st=active_season.prize_1st or "1800 UC",
                prize_2nd=active_season.prize_2nd or "660 UC",
                prize_3rd=active_season.prize_3rd or "325 UC"
            )
            db.add(new_season)
            await db.flush()
        else:
            new_season.is_active = True
            new_season.status = "active"
            new_season.start_date = datetime.utcnow()
            new_season.end_date = datetime.utcnow() + timedelta(days=60)

        # Step 2: Archive current active cards
        archive_stmt = (
            update(SeasonCard)
            .where(SeasonCard.status == "active")
            .values(status="archived", is_active=False, updated_at=datetime.utcnow())
        )
        await db.execute(archive_stmt)

        # Step 3: Activate upcoming draft cards
        activate_stmt = (
            update(SeasonCard)
            .where(SeasonCard.season_number == draft_num, SeasonCard.status == "draft")
            .values(status="active", is_active=True, season_id=new_season.id, updated_at=datetime.utcnow())
        )
        await db.execute(activate_stmt)

        # Step 4: Fetch newly activated cards and sync to player catalog
        new_active_stmt = select(SeasonCard).where(SeasonCard.season_number == draft_num, SeasonCard.status == "active")
        new_active_res = await db.execute(new_active_stmt)
        new_active_cards = new_active_res.scalars().all()

        await self.sync_active_cards_to_system_config(db, new_active_cards)

        # Step 5: Pre-seed Season N+1 draft if requested
        if auto_seed_next_draft:
            next_draft_num = draft_num + 1
            await self.get_or_create_draft_cards(db, target_season_number=next_draft_num)

        await db.commit()
        logger.info(f"Event Rollover successful! Activated Season #{draft_num} with {len(new_active_cards)} cards.")

        return {
            "status": "success",
            "message": f"Muvaffaqiyatli! Musobaqa #{draft_num} kartalari rasman aktivlashtirildi va Mini App ga sinxronlandi.",
            "activated_season_number": draft_num,
            "activated_cards_count": len(new_active_cards),
            "next_draft_season_number": draft_num + 1 if auto_seed_next_draft else None,
        }

    async def get_staging_summary(self, db: AsyncSession) -> Dict[str, Any]:
        """Telemetry summary for Event Cards Staging Desk UI."""
        active_season = await self.get_active_season(db)
        draft_num = active_season.number + 1

        # Count active cards for active season
        act_cnt_stmt = select(func.count(SeasonCard.id)).where(
            SeasonCard.status == "active",
            SeasonCard.season_number == active_season.number
        )
        act_cnt = (await db.execute(act_cnt_stmt)).scalar() or 0

        # If 0 active cards, seed now
        if act_cnt == 0:
            await self.seed_initial_active_cards(db, active_season)
            act_cnt = 25

        # Count draft cards
        dft_cnt_stmt = select(func.count(SeasonCard.id)).where(SeasonCard.status == "draft", SeasonCard.season_number == draft_num)
        dft_cnt = (await db.execute(dft_cnt_stmt)).scalar() or 0

        # Count archived cards
        arc_cnt_stmt = select(func.count(SeasonCard.id)).where(SeasonCard.status == "archived")
        arc_cnt = (await db.execute(arc_cnt_stmt)).scalar() or 0

        # Total distinct seasons
        sea_cnt_stmt = select(func.count(func.distinct(SeasonCard.season_number)))
        sea_cnt = (await db.execute(sea_cnt_stmt)).scalar() or 1

        return {
            "active_season_number": active_season.number,
            "active_season_name": active_season.name,
            "active_cards_count": act_cnt,
            "draft_season_number": draft_num,
            "draft_season_name": f"Musobaqa #{draft_num} Qoralamasi",
            "draft_cards_count": dft_cnt,
            "is_draft_ready": (dft_cnt >= 25),
            "archived_cards_count": arc_cnt,
            "total_seasons_count": max(sea_cnt, 1),
        }


event_cards_service = EventCardsService()
