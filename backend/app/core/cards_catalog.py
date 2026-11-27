from copy import deepcopy
from typing import Any, Dict, List, Optional

DEFAULT_BASE_LEVEL_COINS = 2000

RARITY_CONFIG: Dict[str, Dict[str, Any]] = {
    "standard": {
        "key": "standard",
        "count": 16,
        "accentHex": "#4ADE80",
        "secondaryHex": "#22C55E",
        "glowRgba": "rgba(74, 222, 128, 0.55)",
        "label": {"uz": "STANDART", "ru": "СТАНДАРТ", "en": "STANDARD"}
    },
    "mythic": {
        "key": "mythic",
        "count": 5,
        "accentHex": "#A855F7",
        "secondaryHex": "#D946EF",
        "glowRgba": "rgba(168, 85, 247, 0.78)",
        "label": {"uz": "MIFIK", "ru": "МИФИК", "en": "MYTHIC"}
    },
    "gold": {
        "key": "gold",
        "count": 1,
        "accentHex": "#FACC15",
        "secondaryHex": "#EAB308",
        "glowRgba": "rgba(250, 204, 21, 0.85)",
        "label": {"uz": "GOLD", "ru": "ЗОЛОТО", "en": "GOLD"}
    },
    "epic": {
        "key": "epic",
        "count": 3,
        "accentHex": "#FF1E56",
        "secondaryHex": "#BE123C",
        "glowRgba": "rgba(255, 30, 86, 0.85)",
        "label": {"uz": "EPIK", "ru": "ЭПИК", "en": "EPIC"}
    }
}

BASE_CARDS_CATALOG: List[Dict[str, Any]] = [{'id': 1, 'code': 'FX-01', 'rarity': 'standard', 'rating': 95, 'stage': 'I', 'name': {'uz': "Qarg'a Valkiriya", 'ru': 'Валькирия Ворона', 'en': 'Raven Valkyrie'}, 'subtitle': {'uz': 'Qora Patli Taktik Mergan', 'ru': 'Тактический Стрелок Черного Пера', 'en': 'Tactical Operative // Raven Claw'}, 'weaponTag': 'TACTICAL OPERATIVE // RAVEN CLAW', 'emblemIcon': 'flutter_dash', 'ornament': 'raven_feathers', 'accentHex': '#4ADE80', 'secondaryHex': '#22C55E', 'secondaryAccentHex': '#FF1E56', 'image': '/images/cards/card_01.png', 'hasCustomImage': True, 'stats': {'atk': 95, 'def': 88, 'spd': 94}, 'is_active': True}, {'id': 2, 'code': 'FX-02', 'rarity': 'standard', 'rating': 96, 'stage': 'I', 'name': {'uz': 'Oltin Shoxli Avangard', 'ru': 'Шипастый Авангард', 'en': 'Spiked Vanguard'}, 'subtitle': {'uz': "Tikanli Dubulg'a Shturmchisi", 'ru': 'Тяжелый Штурмовик Золотого Рога', 'en': 'Heavy Assault // Golden Horn'}, 'weaponTag': 'HEAVY ASSAULT // GOLDEN HORN', 'emblemIcon': 'military_tech', 'ornament': 'spiked_helmet', 'accentHex': '#4ADE80', 'secondaryHex': '#22C55E', 'secondaryAccentHex': '#FACC15', 'image': '/images/cards/card_02.png', 'hasCustomImage': True, 'stats': {'atk': 96, 'def': 94, 'spd': 90}, 'is_active': True}, {'id': 3, 'code': 'FX-03', 'rarity': 'standard', 'rating': 97, 'stage': 'I', 'name': {'uz': 'Qizil Sukut Shinobi', 'ru': 'Алый Шиноби Безмолвия', 'en': 'Crimson Shinobi'}, 'subtitle': {'uz': "Oltin Qo'lqop Maxfiy Qotili", 'ru': 'Скрытный Ассасин Тихого Убийства', 'en': 'Stealth Assassin // Silent Kill'}, 'weaponTag': 'STEALTH ASSASSIN // SILENT KILL', 'emblemIcon': 'visibility_off', 'ornament': 'crimson_shinobi', 'accentHex': '#4ADE80', 'secondaryHex': '#22C55E', 'secondaryAccentHex': '#F59E0B', 'image': '/images/cards/card_03.png', 'hasCustomImage': True, 'stats': {'atk': 97, 'def': 91, 'spd': 98}, 'is_active': True}, {'id': 4, 'code': 'FX-04', 'rarity': 'standard', 'rating': 98, 'stage': 'I', 'name': {'uz': 'Platina Kiber-Fantom', 'ru': 'Платиновый Кибер-Фантом', 'en': 'Platinum Phantom'}, 'subtitle': {'uz': 'Muzlik Nigohli Neyro-Snayper', 'ru': 'Нейро-Снайпер Крио-Матрицы', 'en': 'Neural Sniper // Cryo Matrix'}, 'weaponTag': 'NEURAL SNIPER // CRYO MATRIX', 'emblemIcon': 'center_focus_strong', 'ornament': 'platinum_phantom', 'accentHex': '#4ADE80', 'secondaryHex': '#22C55E', 'secondaryAccentHex': '#38BDF8', 'image': '/images/cards/card_04.png', 'hasCustomImage': True, 'stats': {'atk': 98, 'def': 92, 'spd': 96}, 'is_active': True}, {'id': 5, 'code': 'FX-05', 'rarity': 'standard', 'rating': 99, 'stage': 'I', 'name': {'uz': 'Kumush Soya Qirolichasi', 'ru': 'Теневая Гадюка Королева', 'en': 'Shadow Viper'}, 'subtitle': {'uz': "Elita Kiber-Tig' // Soya Qirolichasi", 'ru': 'Элитный Кибер-Клинок Королевы Теней', 'en': 'Elite Cyber-Blade // Shadow Queen'}, 'weaponTag': 'ELITE CYBER-BLADE // SHADOW QUEEN', 'emblemIcon': 'bolt', 'ornament': 'silver_assassin', 'accentHex': '#4ADE80', 'secondaryHex': '#22C55E', 'secondaryAccentHex': '#E2E8F0', 'image': '/images/cards/card_05.png', 'hasCustomImage': True, 'stats': {'atk': 99, 'def': 95, 'spd': 99}, 'is_active': True}, {'id': 6, 'code': 'FX-06', 'rarity': 'standard', 'rating': 95, 'stage': 'I', 'name': {'uz': 'Sindikat Baroni', 'ru': 'Барон Синдиката', 'en': 'Syndicate Baron'}, 'subtitle': {'uz': 'Kiber-Mafiya Taktik Lideri', 'ru': 'Тактический Лидер Кибер-Мафии', 'en': 'Cyber Syndicate Mastermind'}, 'weaponTag': 'TOMMY GUN // CRIMSON MOB', 'emblemIcon': 'shield', 'ornament': 'syndicate_crest', 'accentHex': '#4ADE80', 'secondaryHex': '#22C55E', 'secondaryAccentHex': '#F59E0B', 'image': '/images/cards/card_06.png', 'hasCustomImage': True, 'stats': {'atk': 95, 'def': 90, 'spd': 89}, 'is_active': True}, {'id': 7, 'code': 'FX-07', 'rarity': 'standard', 'rating': 96, 'stage': 'I', 'name': {'uz': 'Sariq Kamuflyaj Mergani', 'ru': 'Снайпер Желтого Камуфляжа', 'en': 'Yellow Camo Stalker'}, 'subtitle': {'uz': "Tikanli Dubulg'a Sukut Qo'riqchisi", 'ru': 'Безмолвный Страж Шипастого Шлема', 'en': 'Silent Spiked Helm Sentinel'}, 'weaponTag': 'GROZA // GOLDEN SPIKE', 'emblemIcon': 'military_tech', 'ornament': 'golden_horns_camo', 'accentHex': '#4ADE80', 'secondaryHex': '#22C55E', 'secondaryAccentHex': '#FACC15', 'image': '/images/cards/card_07.png', 'hasCustomImage': True, 'stats': {'atk': 96, 'def': 93, 'spd': 91}, 'is_active': True}, {'id': 8, 'code': 'FX-08', 'rarity': 'standard', 'rating': 97, 'stage': 'I', 'name': {'uz': 'Mumiya Kiber-Chopqon', 'ru': 'Мумия Кибер-Гонщик', 'en': 'Mummy Apex Racer'}, 'subtitle': {'uz': 'Oq Superkar Taktik Haydovchisi', 'ru': 'Пилот Белого Суперкара', 'en': 'White Supercar Drift Tactician'}, 'weaponTag': 'M416 & BMW // APEX DRIFT', 'emblemIcon': 'directions_car', 'ornament': 'supercar_drift', 'accentHex': '#4ADE80', 'secondaryHex': '#22C55E', 'secondaryAccentHex': '#38BDF8', 'image': '/images/cards/card_08.png', 'hasCustomImage': True, 'stats': {'atk': 97, 'def': 91, 'spd': 98}, 'is_active': True}, {'id': 9, 'code': 'FX-09', 'rarity': 'standard', 'rating': 98, 'stage': 'I', 'name': {'uz': "Qorli Bo'ron Dueti", 'ru': 'Дуэт Снежной Бури', 'en': 'Blizzard Duo Operatives'}, 'subtitle': {'uz': 'Shimoliy Muzlik Taktik Juftligi', 'ru': 'Тактическая Пара Северного Ледника', 'en': 'Arctic Frost Tactical Duo'}, 'weaponTag': 'AWM & MK14 // FROST BITE', 'emblemIcon': 'ac_unit', 'ornament': 'blizzard_snow', 'accentHex': '#4ADE80', 'secondaryHex': '#22C55E', 'secondaryAccentHex': '#E2E8F0', 'image': '/images/cards/card_09.png', 'hasCustomImage': True, 'stats': {'atk': 98, 'def': 95, 'spd': 94}, 'is_active': True}, {'id': 10, 'code': 'FX-10', 'rarity': 'standard', 'rating': 99, 'stage': 'I', 'name': {'uz': 'Quyosh Lochini', 'ru': 'Солнечный Сокол', 'en': 'Solar Falcon Striker'}, 'subtitle': {'uz': 'Olovli Qanot Shturmchisi', 'ru': 'Штурмовик Огненного Крыла', 'en': 'Flaming Talon Assault Wing'}, 'weaponTag': 'SCAR-L // EAGLE TALON', 'emblemIcon': 'local_fire_department', 'ornament': 'solar_falcon', 'accentHex': '#4ADE80', 'secondaryHex': '#22C55E', 'secondaryAccentHex': '#EF4444', 'image': '/images/cards/card_10.png', 'hasCustomImage': True, 'stats': {'atk': 99, 'def': 94, 'spd': 98}, 'is_active': True}, {'id': 11, 'code': 'FX-11', 'rarity': 'standard', 'rating': 95, 'stage': 'I', 'name': {'uz': 'Qora Kostyumli Soya', 'ru': 'Теневой Твинтейл Нуар', 'en': 'Noir Twintail Muse'}, 'subtitle': {'uz': 'Taktik Noir Shturmchisi', 'ru': 'Тактический Агент Нуар', 'en': 'Tactical Noir Operative'}, 'weaponTag': 'VECTOR // NOIR STRIKE', 'emblemIcon': 'flare', 'ornament': 'noir_twintail', 'accentHex': '#4ADE80', 'secondaryHex': '#22C55E', 'secondaryAccentHex': '#E2E8F0', 'image': '/images/cards/card_11.png', 'hasCustomImage': True, 'stats': {'atk': 95, 'def': 89, 'spd': 94}, 'is_active': True}, {'id': 12, 'code': 'FX-12', 'rarity': 'standard', 'rating': 96, 'stage': 'I', 'name': {'uz': 'Muzlik Godzilla Mergani', 'ru': 'Ледяной Годзилла Стрелок', 'en': 'Glacier Godzilla Striker'}, 'subtitle': {'uz': 'Muzlagan M416 Elita Jangchisi', 'ru': 'Элитный Боец Ледяного M416', 'en': 'Glacier M416 Elite Hunter'}, 'weaponTag': 'M416 GLACIER // FROST KING', 'emblemIcon': 'ac_unit', 'ornament': 'glacier_ice', 'accentHex': '#4ADE80', 'secondaryHex': '#22C55E', 'secondaryAccentHex': '#38BDF8', 'image': '/images/cards/card_12.png', 'hasCustomImage': True, 'stats': {'atk': 96, 'def': 94, 'spd': 93}, 'is_active': True}, {'id': 13, 'code': 'FX-13', 'rarity': 'standard', 'rating': 97, 'stage': 'I', 'name': {'uz': 'Kiber Akula Kamuflyaj', 'ru': 'Кибер-Акула Камуфляж', 'en': 'Cyber Shark Camo'}, 'subtitle': {'uz': "BAPE Taktik Ko'cha Qotili", 'ru': 'Тактический Уличный Охотник BAPE', 'en': 'Streetwear Tactical Apex'}, 'weaponTag': 'BAPE TACTICAL // SHARK BITE', 'emblemIcon': 'sports_kabaddi', 'ornament': 'shark_camo', 'accentHex': '#4ADE80', 'secondaryHex': '#22C55E', 'secondaryAccentHex': '#3B82F6', 'image': '/images/cards/card_13.png', 'hasCustomImage': True, 'stats': {'atk': 97, 'def': 91, 'spd': 95}, 'is_active': True}, {'id': 14, 'code': 'FX-14', 'rarity': 'standard', 'rating': 98, 'stage': 'I', 'name': {'uz': "Yomg'irli Kumush Qiz", 'ru': 'Серебряный Дождь', 'en': 'Silver Rain Operative'}, 'subtitle': {'uz': 'Shaffof Soyabonli Neyro-Mergan', 'ru': 'Нейро-Снайпер под Прозрачным Зонтом', 'en': 'Clear Umbrella Cyber Marksman'}, 'weaponTag': 'AWM // STORM DROP', 'emblemIcon': 'water_drop', 'ornament': 'rain_umbrella', 'accentHex': '#4ADE80', 'secondaryHex': '#22C55E', 'secondaryAccentHex': '#93C5FD', 'image': '/images/cards/card_14.png', 'hasCustomImage': True, 'stats': {'atk': 98, 'def': 93, 'spd': 96}, 'is_active': True}, {'id': 15, 'code': 'FX-15', 'rarity': 'standard', 'rating': 99, 'stage': 'I', 'name': {'uz': 'Qizil Shoxli Iblis', 'ru': 'Алый Рогатый Демон', 'en': 'Crimson Horn Demon'}, 'subtitle': {'uz': 'Ajdaho M416 Elita Mergani', 'ru': 'Элитный Стрелок Драконьего M416', 'en': 'Dragon M416 Hellfire Hunter'}, 'weaponTag': 'M416 DRAGON // HELLFIRE', 'emblemIcon': 'local_fire_department', 'ornament': 'crimson_dragon', 'accentHex': '#4ADE80', 'secondaryHex': '#22C55E', 'secondaryAccentHex': '#EF4444', 'image': '/images/cards/card_15.png', 'hasCustomImage': True, 'stats': {'atk': 99, 'def': 95, 'spd': 97}, 'is_active': True}, {'id': 16, 'code': 'FX-16', 'rarity': 'standard', 'rating': 99, 'stage': 'I', 'name': {'uz': 'Smokingli Iblis', 'ru': 'Демон в Смокинге', 'en': 'Tuxedo Devil'}, 'subtitle': {'uz': 'Kiber Yakudza Elita Qotili', 'ru': 'Элитный Киллер Кибер-Якудза', 'en': 'Cyber Yakuza Hitman // Sunrise Strike'}, 'weaponTag': 'M24 & DESERT EAGLE // SUNRISE', 'emblemIcon': 'verified_user', 'ornament': 'tuxedo_devil', 'accentHex': '#4ADE80', 'secondaryHex': '#22C55E', 'secondaryAccentHex': '#EF4444', 'image': '/images/cards/card_16.png', 'hasCustomImage': True, 'stats': {'atk': 99, 'def': 92, 'spd': 96}, 'is_active': True}, {'id': 17, 'code': 'FX-17', 'rarity': 'mythic', 'rating': 100, 'stage': 'II', 'name': {'uz': 'Spetsnaz Arvohi', 'ru': 'Призрак Спецназа', 'en': 'Spetsnaz Ghost'}, 'subtitle': {'uz': 'KAR98K PHANTOM // LEVEL-3 APEX', 'ru': 'KAR98K PHANTOM // LEVEL-3 APEX', 'en': 'KAR98K PHANTOM // LEVEL-3 APEX'}, 'weaponTag': 'KAR98K PHANTOM // LEVEL-3 APEX', 'emblemIcon': 'diamond', 'accentHex': '#A855F7', 'secondaryHex': '#D946EF', 'image': '/images/cards/card_17.png', 'hasCustomImage': True, 'stats': {'atk': 100, 'def': 96, 'spd': 98}, 'is_active': True}, {'id': 18, 'code': 'FX-18', 'rarity': 'mythic', 'rating': 100, 'stage': 'II', 'name': {'uz': 'Oy Nuri Ronini', 'ru': 'Лунный Ронин', 'en': 'Moonlight Ronin'}, 'subtitle': {'uz': 'SHADOW SAMURAI // ECLIPSE BLADE', 'ru': 'SHADOW SAMURAI // ECLIPSE BLADE', 'en': 'SHADOW SAMURAI // ECLIPSE BLADE'}, 'weaponTag': 'SHADOW SAMURAI // ECLIPSE BLADE', 'emblemIcon': 'theater_comedy', 'accentHex': '#A855F7', 'secondaryHex': '#D946EF', 'image': '/images/cards/card_18.png', 'hasCustomImage': True, 'stats': {'atk': 100, 'def': 95, 'spd': 100}, 'is_active': True}, {'id': 19, 'code': 'FX-19', 'rarity': 'mythic', 'rating': 100, 'stage': 'II', 'name': {'uz': 'Sindikat Hukmdori', 'ru': 'Властелин Синдиката', 'en': 'Syndicate Warlord'}, 'subtitle': {'uz': 'THRONE OVERLORD // DUAL BERETTA', 'ru': 'THRONE OVERLORD // DUAL BERETTA', 'en': 'THRONE OVERLORD // DUAL BERETTA'}, 'weaponTag': 'THRONE OVERLORD // DUAL BERETTA', 'emblemIcon': 'waves', 'accentHex': '#A855F7', 'secondaryHex': '#D946EF', 'image': '/images/cards/card_19.png', 'hasCustomImage': True, 'stats': {'atk': 100, 'def': 98, 'spd': 97}, 'is_active': True}, {'id': 20, 'code': 'FX-20', 'rarity': 'gold', 'name': {'uz': 'Shadow AHR1', 'ru': 'Shadow AHR1', 'en': 'Shadow AHR1'}, 'subtitle': {'uz': 'ARCTIC APEX S30 // LEVEL-5 MAX', 'ru': 'ARCTIC APEX S30 // LEVEL-5 MAX', 'en': 'ARCTIC APEX S30 // LEVEL-5 MAX'}, 'weaponTag': 'GOLDEN M416 // GOLD APEX', 'emblemIcon': 'military_tech', 'accentHex': '#FACC15', 'secondaryHex': '#EAB308', 'secondaryAccentHex': '#FEF08A', 'image': '/images/cards/card_20.png', 'hasCustomImage': True, 'stats': {'atk': 100, 'def': 98, 'spd': 99}, 'stage': 'II', 'rating': 100, 'is_active': True}, {'id': 21, 'code': 'FX-21', 'rarity': 'mythic', 'name': {'uz': 'Silvanus X-Suit', 'ru': 'Сильван X-Костюм', 'en': 'Sylvanus X-Suit'}, 'subtitle': {'uz': 'Qadimiy Tabiat Va Zumrad Ruh', 'ru': 'Древний дух природы и изумрудной брони', 'en': 'Ancient Forest Guardian X-Suit'}, 'weaponTag': 'X-SUIT // SYLVANUS 6-STAR', 'emblemIcon': 'park', 'accentHex': '#A855F7', 'secondaryHex': '#D946EF', 'image': '/images/cards/card_21.png', 'hasCustomImage': True, 'stats': {'atk': 94, 'def': 95, 'spd': 93}, 'stage': 'II', 'rating': 94, 'is_active': True}, {'id': 22, 'code': 'FX-22', 'rarity': 'mythic', 'name': {'uz': 'Arkan Jester X-Suit', 'ru': 'Аркан Шут X-Костюм', 'en': 'Arcane Jester X-Suit'}, 'subtitle': {'uz': 'Mifik Siyohrang Illyuziya Hukmdori', 'ru': 'Владыка мифической пурпурной иллюзии', 'en': 'Mythic Violet Illusionist Overlord'}, 'weaponTag': 'X-SUIT // ARCANE 6-STAR', 'emblemIcon': 'auto_awesome', 'accentHex': '#A855F7', 'secondaryHex': '#D946EF', 'image': '/images/cards/card_22.png', 'hasCustomImage': True, 'stats': {'atk': 97, 'def': 92, 'spd': 95}, 'stage': 'II', 'rating': 95, 'is_active': True},     {'id': 23, 'code': 'FX-23', 'rarity': 'epic', 'rating': 105, 'stage': 'III', 'name': {'uz': "Qonli Qarg'a X-Suit", 'ru': 'Кровавый Ворон X-Костюм', 'en': 'Blood Raven'}, 'subtitle': {'uz': 'BLOOD RAVEN X-SUIT // CRIMSON STORM', 'ru': 'BLOOD RAVEN X-SUIT // CRIMSON STORM', 'en': 'BLOOD RAVEN X-SUIT // CRIMSON STORM'}, 'weaponTag': 'BLOOD RAVEN X-SUIT // CRIMSON STORM', 'emblemIcon': 'local_fire_department', 'accentHex': '#FF1E56', 'secondaryHex': '#BE123C', 'image': '/images/cards/card_23.png', 'hasCustomImage': True, 'stats': {'atk': 105, 'def': 102, 'spd': 104}, 'is_active': True},
    {'id': 24, 'code': 'FX-24', 'rarity': 'epic', 'rating': 105, 'stage': 'III', 'name': {'uz': 'Zumrad Qirolicha', 'ru': 'Изумрудная Императрица', 'en': 'Emerald Empress'}, 'subtitle': {'uz': 'SOVEREIGN QUEEN // EMERALD SILK', 'ru': 'SOVEREIGN QUEEN // EMERALD SILK', 'en': 'SOVEREIGN QUEEN // EMERALD SILK'}, 'weaponTag': 'SOVEREIGN QUEEN // EMERALD SILK', 'emblemIcon': 'auto_awesome', 'accentHex': '#FF1E56', 'secondaryHex': '#BE123C', 'image': '/images/cards/card_24.png', 'hasCustomImage': True, 'stats': {'atk': 104, 'def': 105, 'spd': 103}, 'is_active': True},
    {'id': 25, 'code': 'FX-25', 'rarity': 'epic', 'rating': 105, 'stage': 'III', 'name': {'uz': "Oltin Fir'avn X-Suit", 'ru': 'Золотой Фараон X-Костюм', 'en': 'Golden Pharaoh'}, 'subtitle': {'uz': 'IMMORTAL GOD-KING // ANUBIS THRONE', 'ru': 'IMMORTAL GOD-KING // ANUBIS THRONE', 'en': 'IMMORTAL GOD-KING // ANUBIS THRONE'}, 'weaponTag': 'IMMORTAL GOD-KING // ANUBIS THRONE', 'emblemIcon': 'workspace_premium', 'accentHex': '#FF1E56', 'secondaryHex': '#BE123C', 'image': '/images/cards/card_25.png', 'hasCustomImage': True, 'stats': {'atk': 105, 'def': 105, 'spd': 105}, 'is_active': True}
]


def get_default_cards_config() -> Dict[str, Any]:
    return {
        "base_level_coins": DEFAULT_BASE_LEVEL_COINS,
        "formula_mode": "exponential",
        "custom_coin_limits": {},
        "custom_cards": [],
        "base_card_overrides": {}
    }


def calculate_coin_limit(
    card_id: int,
    card_index: int,
    base_coins: int = DEFAULT_BASE_LEVEL_COINS,
    formula_mode: str = "exponential",
    custom_limits: Optional[Dict[str, int]] = None,
    card_coin_limit: Optional[int] = None
) -> int:
    custom_limits = custom_limits or {}
    str_id = str(card_id)
    if str_id in custom_limits and custom_limits[str_id] is not None:
        try:
            return int(custom_limits[str_id])
        except (ValueError, TypeError):
            pass

    if card_coin_limit is not None and card_coin_limit > 0:
        return int(card_coin_limit)

    safe_index = max(1, card_index)
    return int(base_coins * (2 ** (safe_index - 1)))


def build_all_cards(cards_config: Dict[str, Any]) -> List[Dict[str, Any]]:
    base_coins = int(cards_config.get("base_level_coins") or DEFAULT_BASE_LEVEL_COINS)
    formula_mode = str(cards_config.get("formula_mode") or "exponential")
    custom_limits = cards_config.get("custom_coin_limits") or {}
    custom_cards = cards_config.get("custom_cards") or []
    base_overrides = cards_config.get("base_card_overrides") or {}

    result: List[Dict[str, Any]] = []

    # 1. Base 25 cards
    for idx, base_card in enumerate(BASE_CARDS_CATALOG, start=1):
        c = deepcopy(base_card)
        cid_str = str(c["id"])
        if cid_str in base_overrides:
            override = base_overrides[cid_str]
            if isinstance(override, dict):
                c.update(override)

        c["is_custom"] = False
        c["coin_limit"] = calculate_coin_limit(
            card_id=c["id"],
            card_index=idx,
            base_coins=base_coins,
            formula_mode=formula_mode,
            custom_limits=custom_limits,
            card_coin_limit=c.get("coin_limit")
        )
        result.append(c)

    # 2. Custom cards
    base_len = len(BASE_CARDS_CATALOG)
    for idx, custom_card in enumerate(custom_cards, start=base_len + 1):
        c = deepcopy(custom_card)
        c["is_custom"] = True
        c["coin_limit"] = calculate_coin_limit(
            card_id=c.get("id", idx),
            card_index=idx,
            base_coins=base_coins,
            formula_mode=formula_mode,
            custom_limits=custom_limits,
            card_coin_limit=c.get("coin_limit")
        )
        result.append(c)

    return result


def build_stats_summary(all_cards: List[Dict[str, Any]], custom_limits: Dict[str, Any]) -> Dict[str, int]:
    total_cards = len(all_cards)
    standard_count = sum(1 for c in all_cards if c.get("rarity") == "standard")
    mythic_count = sum(1 for c in all_cards if c.get("rarity") == "mythic")
    gold_count = sum(1 for c in all_cards if c.get("rarity") == "gold")
    epic_count = sum(1 for c in all_cards if c.get("rarity") == "epic")
    custom_count = sum(1 for c in all_cards if c.get("is_custom"))
    manual_limits_count = len(custom_limits)

    return {
        "total_cards": total_cards,
        "standard_count": standard_count,
        "mythic_count": mythic_count,
        "gold_count": gold_count,
        "epic_count": epic_count,
        "custom_count": custom_count,
        "manual_limits_count": manual_limits_count
    }
