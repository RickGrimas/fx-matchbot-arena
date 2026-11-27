import { writable, derived, get } from 'svelte/store';
import { soundManager } from '../lib/audio/soundManager.js';

const STORAGE_KEY = 'fx_tdm_notifications';

const DEFAULT_NOTIFICATIONS = [
  {
    id: 1,
    title: "FX ARENA Rasmiy Yangilanishi",
    message: "FX ARENA ga xush kelibsiz! Oltin tangalarni yig'ing, Omad barabanida UC yuting va 25 ta PUBG Mobile golografik kartasini to'plang!",
    type: 'system',
    matchId: null,
    ballDelta: null,
    timestamp: 'Bugun',
    read: false
  }
];

export function isLegacyMatchNotification(n) {
  if (!n) return true;
  const text = `${n.title || ''} ${n.message || ''} ${n.type || ''}`.toLowerCase();
  if (text.includes('season') || text.includes('mavsum') || text.includes('сезон')) return true;
  if (text.includes('warehouse') || text.includes('duel') || text.includes('hakamlik')) return true;
  if (text.includes('apellyatsiya') || text.includes('апелляци') || text.includes('appeal')) return true;
  if (text.includes('jarima') || text.includes('штраф') || text.includes('penalty')) return true;
  if (text.includes('taslim') || text.includes('сдача') || text.includes('surrender')) return true;
  if (text.includes('skrinshot') || text.includes('скриншот') || text.includes('screenshot')) return true;
  if (text.includes('genesis arena') || text.includes('genesis arenasi')) return true;
  if (text.includes('x2 ball bukeri') || text.includes('x3 ball bukeri') || text.includes('reyting qalqoni')) return true;
  if (text.includes('vip match chiptasi')) return true;
  if (n.type === 'penalty' || n.type === 'appeal' || n.type === 'defeat') return true;
  if (n.matchId) return true;
  return false;
}

export function sanitizeNotification(n) {
  if (!n) return n;
  let ballDelta = n.ballDelta;
  if (ballDelta && (ballDelta.includes('-2.0') || ballDelta.includes('-2 Ball') || ballDelta === '-2')) {
    ballDelta = '-0.5 Ball';
  }
  let message = n.message || '';
  message = message
    .replace(/-2\.0\s*ball/gi, '-0.5 Ball')
    .replace(/-2\s*ball/gi, '-0.5 Ball')
    .replace(/\bELO\b/g, 'Ball');

  let title = n.title || '';
  title = title
    .replace(/\bELO\b/g, 'Ball')
    .replace(/-2\.0\s*ball/gi, '-0.5 Ball');

  return {
    ...n,
    ballDelta,
    message,
    title
  };
}

export function localizeNotification(notif, lang = 'uz') {
  if (!notif) return notif;

  const normalizeQuotes = (str) => str ? str.replace(/[`’ʻ‘ʹ]/g, "'") : '';

  let locTitle = notif.title ? normalizeQuotes(notif.title.replace(/\bELO\b/g, 'Ball').replace(/-2\.0\s*ball/gi, '-0.5 Ball')) : '';
  let locMessage = notif.message ? normalizeQuotes(notif.message.replace(/-2\.0\s*ball/gi, '-0.5 Ball').replace(/-2\s*ball/gi, '-0.5 Ball').replace(/\bELO\b/g, 'Ball')) : '';
  let locTimestamp = notif.timestamp || '';
  let locBallDelta = notif.ballDelta ? notif.ballDelta.replace(/-2\.0\s*Ball/gi, '-0.5 Ball').replace(/-2\s*Ball/gi, '-0.5 Ball') : null;

  if (lang === 'ru') {
    const ruTitleMap = [
      // Wheel titles
      ["🎁 Omad Barabani:", "🎁 Колесо Удачи:"],
      ["+0.1 Tasalli Balli", "+0.1 Утешительный Балл"],
      ["60 UC Vauchyer", "60 UC Ваучер"],
      ["+1.0 Reyting Ball", "+1.0 Рейтинговый Балл"],
      ["Reyting Qalqoni ishlatildi", "Использован Щит Рейтинга"],
      ["Reyting Qalqoni", "Щит Рейтинга"],
      ["Muzlik M416 Ramka", "Рамка Ледник M416"],
      ["X3 Ball Bukeri", "X3 Бустер Баллов"],
      ["X2 Ball Bukeri", "X2 Бустер Баллов"],
      ["+0.5 Reyting Ball", "+0.5 Рейтинговый Балл"],
      ["30 UC Vauchyer", "30 UC Ваучер"],
      ["Titul: 'TDM Sniper'", "Титул: 'TDM Снайпер'"],
      ["VIP Match Chiptasi", "VIP Билет на Матч"],
      ["+0.2 Bonus Ball", "+0.2 Бонусный Балл"],
      ["Classic Crate Kupon", "Купон Classic Crate"],
      ["Premium Crate Kupon", "Купон Premium Crate"],
      ["Avatar: Cyber Samurai", "Аватар: Кибер Самурай"],
      ["+1 Qo'shimcha Urinish", "+1 Дополнительная Попытка"],
      ["+500 FX Tangasi", "+500 FX Монет"],
      ["Titul: 'TDM Gladiator'", "Титул: 'TDM Гладиатор'"],
      ["Secret Airdrop Sandig'i", "Секретный Ящик Аирдропа"],

      // Match and system titles
      ["G'alaba tasdiqlandi", "Победа подтверждена"],
      ["Mag'lubiyat qayd etildi", "Поражение зафиксировано"],
      ["Mag'lubiyat", "Поражение"],
      ["Taslim bo'lish", "Сдача матча"],
      ["Soxta/Eski skrinshot aniqlandi", "Обнаружен ложный/старый скриншот"],
      ["Soxta skrinshot aniqlandi", "Обнаружен ложный скриншот"],
      ["Admin tekshiruvi (Apellyatsiya)", "Проверка администратором (Апелляция)"],
      ["Admin apellyatsiyasi yuborildi", "Апелляция отправлена администратору"],
      ["Season 1: Genesis Arenasi Rasman Ochiq!", "Сезон 1: Арена Genesis официально открыта!"],
      ["FX ARENA Rasmiy Yangilanishi", "Официальное обновление FX ARENA"],
      ["Match #", "Матч #"]
    ];

    for (const [from, to] of ruTitleMap) {
      locTitle = locTitle.replaceAll(from, to);
      const alt1 = from.replace(/'/g, '’');
      if (alt1 !== from) locTitle = locTitle.replaceAll(alt1, to);
      const alt2 = from.replace(/'/g, 'ʻ');
      if (alt2 !== from) locTitle = locTitle.replaceAll(alt2, to);
    }

    const ruMessageMap = [
      ["FX ARENA ga xush kelibsiz! Oltin tangalarni yig'ing, Omad barabanida UC yuting va 25 ta PUBG Mobile golografik kartasini to'plang!", "Добро пожаловать в FX ARENA! Собирайте золотые монеты, выигрывайте UC в Колесе Удачи и соберите коллекцию из 25 карт PUBG Mobile!"],
      // All Wheel Prize Descriptions (including new ones)
      ["Keyingi 1 ta g'alabali match uchun 3 barobar (3x) ko'proq reyting balli beriladi.", "Утраивает заработанные рейтинговые баллы (3x) за следующий победный матч."],
      ["PUBG Mobile hisobingizga to'g'ridan-to'g'ri 30 UC sovg'asi! ID raqamingizga yuboriladi.", "Подарок 30 UC прямо на ваш аккаунт PUBG Mobile! Будет отправлен по вашему ID."],
      ["PUBG Mobile Premium Crate sandig'ini ochish uchun maxsus rasmiy promo-kod.", "Официальный промо-код для открытия ящика Premium Crate в PUBG Mobile."],
      ["FX Coin Arena hisobingizga 500 FXC tangasi qo'shildi! Baraban va perklar uchun ishlating.", "На ваш баланс FX Coin Arena зачислено 500 монет FXC! Используйте для колеса и перков."],
      ["PUBG Mobile hisobingizga to'g'ridan-to'g'ri 60 UC sovg'asi! ID raqamingizga yuboriladi.", "Подарок 60 UC прямо на ваш аккаунт PUBG Mobile! Будет отправлен по вашему ID."],
      ["Umumiy reyting hisobingizga toza +1.0 Ball qo'shildi!", "Чистые +1.0 Балла добавлены к вашему общему рейтингу!"],
      ["Keyingi 1 ta mag'lubiyatda reyting ballingiz yo'qotilmaydi (0 ball chegirish himoyasi).", "Полная защита от потери рейтинговых баллов в следующем 1 поражении (0 штрафных баллов)."],
      ["Profil uchun neon muzlik effektiga ega eksklyuziv kibersport ramkasi!", "Эксклюзивная киберспортивная рамка с эффектом неона ледника для профиля!"],
      ["Keyingi 1 ta g'alabali match uchun 2 barobar ko'proq reyting balli beriladi.", "Удваивает заработанные рейтинговые баллы (2x) за следующий победный матч."],
      ["Kichik g'alaba! Umumiy hisobingizga +0.5 Reyting Balli qo'shildi.", "Малая победа! К вашему общему счету добавлено +0.5 Рейтингового Балла."],
      ["Umumiy reyting hisobingizga to'g'ridan-to'g'ri +0.5 Ball qo'shildi!", "Малая победа! К вашему общему счету добавлено +0.5 Рейтингового Балла."],
      ["Snayper mahorati uchun profilingizga maxsus 'TDM Sniper' unvoni o'rnatildi!", "В ваш профиль установлен специальный титул 'TDM Sniper' за мастерство снайпера!"],
      ["Profil va duel arenasida ismingiz yonida porlab turuvchi jangovar kiber-unvon.", "В ваш профиль установлен специальный титул 'TDM Sniper' за мастерство снайпера!"],
      ["Duel qidiruvida hech qanday kutishsiz darhol 1-o'rinda raqib topish imtiyozi.", "Привилегия мгновенного поиска соперника вне очереди на 1-м месте в дуэли."],
      ["Omadingiz davom etsin! Reytingingizga +0.2 Ball bonus qo'shildi.", "Пусть удача сопутствует вам! Бонусные +0.2 Балла начислены к вашему рейтингу."],
      ["Profil reytingiga kichik bonus: +0.2 Ball qo'shildi!", "Пусть удача сопутствует вам! Бонусные +0.2 Балла начислены к вашему рейтингу."],
      ["PUBG Mobile Classic Crate sandig'ini ochish uchun maxsus promo-kupon.", "Специальный промо-купон для открытия сундука Classic Crate в PUBG Mobile."],
      ["Eksklyuziv kibersport avatari: Cyber Samurai profilingizga biriktirildi.", "Эксклюзивный киберспортивный аватар: Cyber Samurai прикреплен к вашему профилю."],
      ["Profilingiz uchun eksklyuziv Neon Cyber Samurai rasmiy kiber-avatari.", "Эксклюзивный киберспортивный аватар: Cyber Samurai прикреплен к вашему профилю."],
      ["Omad sizga kulib boqdi! Barabanni yana 1 marotaba bepul aylantirish imkoni berildi.", "Удача улыбнулась вам! Предоставлена еще 1 бесплатная попытка вращения колеса."],
      ["Omadingiz uchun tasalli beruvchi +0.1 Ball hisobingizga o'tkazildi.", "Утешительные +0.1 Балла за вашу попытку зачислены на ваш баланс."],
      ["Duel arenasi shon-sharafi uchun faxriy 'TDM Gladiator' tituli berildi.", "Вам присвоен почетный титул 'TDM Gladiator' за славу на арене дуэлей."],
      ["PUBG Airdrop maxfiy sandig'i! Super sovg'a: Profilingizga 120 UC va maxsus sovrin beriladi!", "Секретный ящик PUBG Airdrop! Супер-приз: 120 UC и специальный приз будут начислены в ваш профиль!"],

      // Match and system messages
      ["AI Vision tekshiruvi muvaffaqiyatli yakunlandi.", "Проверка AI Vision успешно завершена."],
      ["AI Vision skrinshot tahlili yakunlandi.", "Анализ скриншота AI Vision завершен."],
      ["O'yin hisobi:", "Счет матча:"],
      ["Hisob:", "Счет:"],
      ["Reytingingizga +", "К вашему рейтингу добавлено +"],
      ["qo'shildi!", "начислено!"],
      ["⚡ (X2 Ball Bukeri muvaffaqiyatli qo'llandi!)", "⚡ (X2 Бустер Баллов успешно применен!)"],
      ["Skrinshot vaqti joriy match vaqti bilan mos kelmadi (UTC timestamp farqi).", "Время скриншота не совпало со временем матча (разница UTC timestamp)."],
      ["Skrinshot vaqti joriy match vaqti bilan mos kelmadi", "Время скриншота не совпало со временем матча"],
      ["Skrinshot vaqti UTC timestamp bilan mos kelmadi.", "Время скриншота не совпало с UTC timestamp."],
      ["(UTC timestamp farqi).", "(разница UTC timestamp)."],
      ["Texnik mag'lubiyat va", "Техническое поражение и"],
      ["jarima belgilandi.", "штраф начислен."],
      ["(Haftalik limit:", "(Недельный лимит:"] ,
      ["bo'yicha texnik sabab bilan yuborilgan murojaatingiz qabul qilindi.", "обращение по технической причине принято."],
      ["Administratorlar skrinshotni ko'rib chiqmoqda.", "Администраторы проверяют скриншот."],
      ["Tizim to'liq 10 ballik shkalaga o'tkazildi.", "Система переведена на 10-балльную шкалу."],
      ["Warehouse 1v1 duellarida adolatli hakamlik (AI Vision v2.4) va yangi haftalik limitli jarimalar tizimi ishlamoqda.", "В дуэлях Warehouse 1v1 действует честное судейство AI Vision v2.4."],
      ["Texnik sabab va o'yin skrinshoti administratorlarga qo'lda tekshirish uchun yuborildi.", "Техническая причина и скриншот матча отправлены администраторам для ручной проверки."],
      ["Siz duelni muddatidan oldin tark etdingiz.", "Вы досрочно покинули дуэль."],
      ["🛡️ Reyting Qalqoni ishlatildi: jarima 0.0 Ball bo'ldi!", "🛡️ Использован Щит Рейтинга: штраф составил 0.0 Балла!"],
      ["-0.5 Ball texnik mag'lubiyat belgilandi.", "-0.5 Балла: назначено техническое поражение."],
      ["-1.0 Ball texnik mag'lubiyat belgilandi.", "-1.0 Балла: назначено техническое поражение."],
      ["Siz mag'lubiyatni qabul qildingiz, ammo Reyting Qalqoni reyting ballingizni yo'qotishdan to'liq himoya qildi (0 ball chegirildi)!", "Вы признали поражение, но Щит Рейтинга полностью защитил ваши очки от списания (снято 0 баллов)!"],
      ["Match #", "Матч #"]
    ];

    for (const [from, to] of ruMessageMap) {
      locMessage = locMessage.replaceAll(from, to);
      const alt1 = from.replace(/'/g, '’');
      if (alt1 !== from) locMessage = locMessage.replaceAll(alt1, to);
      const alt2 = from.replace(/'/g, 'ʻ');
      if (alt2 !== from) locMessage = locMessage.replaceAll(alt2, to);
    }

    // Replaces any remaining Ball with Балл
    locMessage = locMessage.replaceAll('Ball', 'Балл');
    locTitle = locTitle.replaceAll('Ball', 'Балл');

    locTimestamp = locTimestamp
      .replaceAll('Bugun', 'Сегодня')
      .replaceAll('Kecha', 'Вчера')
      .replaceAll('Sentabr', 'Сентября')
      .replaceAll('Oktabr', 'Октября')
      .replaceAll('Noyabr', 'Ноября')
      .replaceAll('Dekabr', 'Декабря')
      .replaceAll('Yanvar', 'Января')
      .replaceAll('Fevral', 'Февраля')
      .replaceAll('Mart', 'Марта')
      .replaceAll('Aprel', 'Апреля')
      .replaceAll('May', 'Мая')
      .replaceAll('Iyun', 'Июня')
      .replaceAll('Iyul', 'Июля')
      .replaceAll('Avgust', 'Августа');

    if (locBallDelta) {
      locBallDelta = locBallDelta.replaceAll('Ball', 'Балл');
    }
  } else if (lang === 'en') {
    const enTitleMap = [
      // Wheel titles
      ["🎁 Omad Barabani:", "🎁 Lucky Wheel:"],
      ["+0.1 Tasalli Balli", "+0.1 Consolation PTS"],
      ["60 UC Vauchyer", "60 UC Voucher"],
      ["+1.0 Reyting Ball", "+1.0 Rating PTS"],
      ["Reyting Qalqoni ishlatildi", "Rating Shield used"],
      ["Reyting Qalqoni", "Rating Shield"],
      ["Muzlik M416 Ramka", "Glacier M416 Frame"],
      ["X3 Ball Bukeri", "X3 PTS Booster"],
      ["X2 Ball Bukeri", "X2 PTS Booster"],
      ["+0.5 Reyting Ball", "+0.5 Rating PTS"],
      ["30 UC Vauchyer", "30 UC Voucher"],
      ["Titul: 'TDM Sniper'", "Title: 'TDM Sniper'"],
      ["VIP Match Chiptasi", "VIP Match Ticket"],
      ["+0.2 Bonus Ball", "+0.2 Bonus PTS"],
      ["Classic Crate Kupon", "Classic Crate Coupon"],
      ["Premium Crate Kupon", "Premium Crate Coupon"],
      ["Avatar: Cyber Samurai", "Avatar: Cyber Samurai"],
      ["+1 Qo'shimcha Urinish", "+1 Extra Attempt"],
      ["+500 FX Tangasi", "+500 FX Coins"],
      ["Titul: 'TDM Gladiator'", "Title: 'TDM Gladiator'"],
      ["Secret Airdrop Sandig'i", "Secret Airdrop Crate"],

      // Match and system titles
      ["G'alaba tasdiqlandi", "Victory confirmed"],
      ["Mag'lubiyat qayd etildi", "Defeat recorded"],
      ["Mag'lubiyat", "Defeat"],
      ["Taslim bo'lish", "Match surrendered"],
      ["Soxta/Eski skrinshot aniqlandi", "Fake/Old screenshot detected"],
      ["Soxta skrinshot aniqlandi", "Fake screenshot detected"],
      ["Admin tekshiruvi (Apellyatsiya)", "Admin review (Appeal)"],
      ["Admin apellyatsiyasi yuborildi", "Admin appeal submitted"],
      ["Season 1: Genesis Arenasi Rasman Ochiq!", "Season 1: Genesis Arena Officially Open!"],
      ["FX ARENA Rasmiy Yangilanishi", "Official FX ARENA Update"],
      ["Match #", "Match #"]
    ];

    for (const [from, to] of enTitleMap) {
      locTitle = locTitle.replaceAll(from, to);
      const alt1 = from.replace(/'/g, '’');
      if (alt1 !== from) locTitle = locTitle.replaceAll(alt1, to);
      const alt2 = from.replace(/'/g, 'ʻ');
      if (alt2 !== from) locTitle = locTitle.replaceAll(alt2, to);
    }

    const enMessageMap = [
      ["FX ARENA ga xush kelibsiz! Oltin tangalarni yig'ing, Omad barabanida UC yuting va 25 ta PUBG Mobile golografik kartasini to'plang!", "Welcome to FX ARENA! Tap gold coins, win UC on the Lucky Wheel, and collect all 25 PUBG Mobile holographic cards!"],
      // All Wheel Prize Descriptions (including new ones)
      ["Keyingi 1 ta g'alabali match uchun 3 barobar (3x) ko'proq reyting balli beriladi.", "Triples earned rating points (3x) for your next match victory."],
      ["PUBG Mobile hisobingizga to'g'ridan-to'g'ri 30 UC sovg'asi! ID raqamingizga yuboriladi.", "Direct 30 UC gift to your PUBG Mobile account sent by your ID."],
      ["PUBG Mobile Premium Crate sandig'ini ochish uchun maxsus rasmiy promo-kod.", "Official promo coupon to open Premium Crate in PUBG Mobile."],
      ["FX Coin Arena hisobingizga 500 FXC tangasi qo'shildi! Baraban va perklar uchun ishlating.", "500 FXC coins credited to your FX Coin Arena balance for wheel and perks."],
      ["PUBG Mobile hisobingizga to'g'ridan-to'g'ri 60 UC sovg'asi! ID raqamingizga yuboriladi.", "Direct 60 UC gift to your PUBG Mobile account! Will be sent to your ID."],
      ["Umumiy reyting hisobingizga toza +1.0 Ball qo'shildi!", "Clean +1.0 Rating Point has been added to your overall score!"],
      ["Keyingi 1 ta mag'lubiyatda reyting ballingiz yo'qotilmaydi (0 ball chegirish himoyasi).", "Full protection from losing rating points in your next 1 defeat (0 points deducted)."],
      ["Profil uchun neon muzlik effektiga ega eksklyuziv kibersport ramkasi!", "Exclusive esports frame with neon glacier effect for your profile!"],
      ["Keyingi 1 ta g'alabali match uchun 2 barobar ko'proq reyting balli beriladi.", "Doubles earned rating points (2x) for your next match victory."],
      ["Kichik g'alaba! Umumiy hisobingizga +0.5 Reyting Balli qo'shildi.", "Small victory! +0.5 Rating Points added to your total score."],
      ["Umumiy reyting hisobingizga to'g'ridan-to'g'ri +0.5 Ball qo'shildi!", "Direct +0.5 Rating Points added to your total score!"],
      ["Snayper mahorati uchun profilingizga maxsus 'TDM Sniper' unvoni o'rnatildi!", "Special 'TDM Sniper' title has been equipped to your profile for sniper mastery!"],
      ["Profil va duel arenasida ismingiz yonida porlab turuvchi jangovar kiber-unvon.", "Battle esports title displayed proudly next to your name in profile and arena."],
      ["Duel qidiruvida hech qanday kutishsiz darhol 1-o'rinda raqib topish imtiyozi.", "Privilege of instant 1st-priority opponent matchmaking in duel search."],
      ["Omadingiz davom etsin! Reytingingizga +0.2 Ball bonus qo'shildi.", "Keep your luck going! Bonus +0.2 Points added to your rating."],
      ["Profil reytingiga kichik bonus: +0.2 Ball qo'shildi!", "Small bonus to your profile rating: +0.2 Points added!"],
      ["PUBG Mobile Classic Crate sandig'ini ochish uchun maxsus promo-kupon.", "Special promo coupon for opening a Classic Crate in PUBG Mobile."],
      ["Eksklyuziv kibersport avatari: Cyber Samurai profilingizga biriktirildi.", "Exclusive esports avatar: Cyber Samurai equipped to your profile."],
      ["Profilingiz uchun eksklyuziv Neon Cyber Samurai rasmiy kiber-avatari.", "Official exclusive Neon Cyber Samurai esports avatar for your profile."],
      ["Omad sizga kulib boqdi! Barabanni yana 1 marotaba bepul aylantirish imkoni berildi.", "Fortune smiled upon you! Granted 1 additional free spin of the wheel."],
      ["Omadingiz uchun tasalli beruvchi +0.1 Ball hisobingizga o'tkazildi.", "Consolation +0.1 Points for your attempt credited to your balance."],
      ["Duel arenasida shon-sharafi uchun faxriy 'TDM Gladiator' tituli berildi.", "Honorary 'TDM Gladiator' title bestowed for duel arena glory."],
      ["Duel arenasi shon-sharafi uchun faxriy 'TDM Gladiator' tituli berildi.", "Honorary 'TDM Gladiator' title bestowed for duel arena glory."],
      ["PUBG Airdrop maxfiy sandig'i! Super sovg'a: Profilingizga 120 UC va maxsus sovrin beriladi!", "Secret PUBG Airdrop crate! Super prize: 120 UC and a special reward credited to your profile!"],

      // Match and system messages
      ["AI Vision tekshiruvi muvaffaqiyatli yakunlandi.", "AI Vision verification completed successfully."],
      ["AI Vision skrinshot tahlili yakunlandi.", "AI Vision screenshot analysis completed."],
      ["O'yin hisobi:", "Match score:"],
      ["Hisob:", "Score:"],
      ["Reytingingizga +", "Added to your rating: +"],
      ["qo'shildi!", "awarded!"],
      ["⚡ (X2 Ball Bukeri muvaffaqiyatli qo'llandi!)", "⚡ (X2 Points Booster applied successfully!)"],
      ["Skrinshot vaqti joriy match vaqti bilan mos kelmadi (UTC timestamp farqi).", "Screenshot timestamp did not match the match time (UTC timestamp difference)."],
      ["Skrinshot vaqti joriy match vaqti bilan mos kelmadi", "Screenshot timestamp did not match the match time"],
      ["Skrinshot vaqti UTC timestamp bilan mos kelmadi.", "Screenshot timestamp did not match UTC timestamp."],
      ["(UTC timestamp farqi).", "(UTC timestamp difference)."],
      ["Texnik mag'lubiyat va", "Technical defeat and"],
      ["jarima belgilandi.", "penalty issued."],
      ["(Haftalik limit:", "(Weekly limit:"],
      ["bo'yicha texnik sabab bilan yuborilgan murojaatingiz qabul qilindi.", "appeal regarding technical issue accepted."],
      ["Administratorlar skrinshotni ko'rib chiqmoqda.", "Administrators are reviewing the screenshot."],
      ["Tizim to'liq 10 ballik shkalaga o'tkazildi.", "System migrated completely to 10-point scale."],
      ["Warehouse 1v1 duellarida adolatli hakamlik (AI Vision v2.4) va yangi haftalik limitli jarimalar tizimi ishlamoqda.", "Warehouse 1v1 duels feature fair refereeing (AI Vision v2.4) and weekly penalty limits."],
      ["Texnik sabab va o'yin skrinshoti administratorlarga qo'lda tekshirish uchun yuborildi.", "Technical reason and match screenshot submitted to admins for manual review."],
      ["Siz duelni muddatidan oldin tark etdingiz.", "You left the duel prematurely."],
      ["🛡️ Reyting Qalqoni ishlatildi: jarima 0.0 Ball bo'ldi!", "🛡️ Rating Shield used: penalty is 0.0 Points!"],
      ["-0.5 Ball texnik mag'lubiyat belgilandi.", "-0.5 Points technical defeat issued."],
      ["-1.0 Ball texnik mag'lubiyat belgilandi.", "-1.0 Points technical defeat issued."],
      ["Siz mag'lubiyatni qabul qildingiz, ammo Reyting Qalqoni reyting ballingizni yo'qotishdan to'liq himoya qildi (0 ball chegirildi)!", "You conceded defeat, but Rating Shield completely protected your points from deduction (0 points deducted)!"],
      ["Match #", "Match #"]
    ];

    for (const [from, to] of enMessageMap) {
      locMessage = locMessage.replaceAll(from, to);
      const alt1 = from.replace(/'/g, '’');
      if (alt1 !== from) locMessage = locMessage.replaceAll(alt1, to);
      const alt2 = from.replace(/'/g, 'ʻ');
      if (alt2 !== from) locMessage = locMessage.replaceAll(alt2, to);
    }

    locTimestamp = locTimestamp
      .replaceAll('Bugun', 'Today')
      .replaceAll('Kecha', 'Yesterday')
      .replaceAll('Sentabr', 'September')
      .replaceAll('Oktabr', 'October')
      .replaceAll('Noyabr', 'November')
      .replaceAll('Dekabr', 'December')
      .replaceAll('Yanvar', 'January')
      .replaceAll('Fevral', 'February')
      .replaceAll('Mart', 'March')
      .replaceAll('Aprel', 'April')
      .replaceAll('May', 'May')
      .replaceAll('Iyun', 'June')
      .replaceAll('Iyul', 'July')
      .replaceAll('Avgust', 'August');

    if (locBallDelta) {
      locBallDelta = locBallDelta.replaceAll('Ball', 'PTS');
    }

    locTitle = locTitle
      .replaceAll('Bugun', 'Today')
      .replaceAll('Kecha', 'Yesterday')
      .replaceAll('Sentabr', 'September')
      .replaceAll('Ball', 'PTS');

    locMessage = locMessage
      .replaceAll('Bugun', 'Today')
      .replaceAll('Kecha', 'Yesterday')
      .replaceAll('Sentabr', 'September')
      .replaceAll('Ball', 'PTS');
  }

  return {
    ...notif,
    title: locTitle,
    message: locMessage,
    timestamp: locTimestamp,
    ballDelta: locBallDelta
  };
}

function loadNotifications() {
  if (typeof window === 'undefined') return DEFAULT_NOTIFICATIONS.map(sanitizeNotification);
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw);
      if (Array.isArray(parsed) && parsed.length > 0) {
        // Purge legacy match, duel, penalty and season notifications from existing localStorage
        const active = parsed.filter(n => !isLegacyMatchNotification(n));
        const sanitized = active.map(sanitizeNotification);
        if (sanitized.length > 0) {
          try {
            localStorage.setItem(STORAGE_KEY, JSON.stringify(sanitized));
          } catch {
            // ignore
          }
          return sanitized;
        }
      }
    }
  } catch (e) {
    console.warn("Failed to load notifications from localStorage:", e);
  }
  return DEFAULT_NOTIFICATIONS.map(sanitizeNotification);
}

export const notifications = writable(loadNotifications());

export const unreadCount = derived(notifications, ($notifs) => {
  return $notifs.filter(n => !n.read).length;
});

const NOTIF_ENABLED_KEY = 'fx_tdm_notif_enabled';
const initialNotifEnabled = typeof window !== 'undefined'
  ? localStorage.getItem(NOTIF_ENABLED_KEY) !== 'false'
  : true;

export const notificationsEnabled = writable(initialNotifEnabled);

export function toggleNotifications(enabled) {
  notificationsEnabled.set(enabled);
  if (typeof window !== 'undefined') {
    localStorage.setItem(NOTIF_ENABLED_KEY, String(enabled));
  }
}

function save(items) {
  if (typeof window !== 'undefined') {
    try {
      const sanitized = items.map(sanitizeNotification);
      localStorage.setItem(STORAGE_KEY, JSON.stringify(sanitized));
    } catch (e) {
      console.warn("Failed to save notifications to localStorage:", e);
    }
  }
}

export function isNotificationEnabled() {
  return get(notificationsEnabled);
}

export function addNotification({ title, message, type = 'system', matchId = null, ballDelta = null, silent = false }) {
  const isEnabled = get(notificationsEnabled);
  const now = new Date();
  const timestamp = `${String(now.getHours()).padStart(2, '0')}:${String(now.getMinutes()).padStart(2, '0')}`;
  
  const rawNotif = {
    id: Date.now(),
    title,
    message,
    type,
    matchId,
    ballDelta,
    timestamp: `Bugun, ${timestamp}`,
    read: !isEnabled // If notifications are disabled, auto-mark as read so it doesn't bother user
  };

  const newNotif = sanitizeNotification(rawNotif);

  notifications.update(items => {
    const updated = [newNotif, ...items.map(sanitizeNotification)];
    save(updated);
    return updated;
  });

  // Sound and tactile haptic alert only when notifications are enabled
  if (isEnabled && !silent) {
    try {
      soundManager.triggerHaptic(type === 'victory' ? 'success' : type === 'penalty' ? 'warning' : 'light');
    } catch (e) {}
  }
}

export function markAsRead(id) {
  notifications.update(items => {
    const updated = items.map(n => n.id === id ? { ...n, read: true } : n);
    save(updated);
    return updated;
  });
}

export function markAllAsRead() {
  notifications.update(items => {
    const updated = items.map(n => ({ ...n, read: true }));
    save(updated);
    return updated;
  });
}

export function clearNotifications() {
  notifications.set([]);
  save([]);
}
