import { writable } from 'svelte/store';

const STORAGE_PERKS_KEY = 'fx_tdm_user_perks_v3';

function loadPerks() {
  const defaultPerks = {
    // 1. Currently ACTIVE perks in duel battles
    shields: 0,
    boosters: 0,
    activeVip: 0,
    activeTitle: null,
    activeFrame: null,
    activeAvatar: null,

    // 2. INVENTORY / RESERVES (Real backend yutuqlari bilan sinxronlanadi)
    inventoryShields: 0,
    inventoryBoosters: 0,
    inventoryVips: 0,
    inventoryCoupons: 0,

    // 3. General item logs / vouchers
    inventory: []
  };

  if (typeof window === 'undefined') return defaultPerks;
  try {
    const raw = localStorage.getItem(STORAGE_PERKS_KEY);
    if (raw) {
      const parsed = JSON.parse(raw);
      // Purge cosmetic items from existing users' saved storage
      parsed.activeTitle = null;
      parsed.activeFrame = null;
      parsed.activeAvatar = null;
      if (parsed.inventoryShields === undefined) parsed.inventoryShields = 0;
      if (parsed.inventoryBoosters === undefined) parsed.inventoryBoosters = 0;
      if (parsed.inventoryVips === undefined) parsed.inventoryVips = 0;
      if (parsed.inventoryCoupons === undefined) parsed.inventoryCoupons = 0;

      // Filter out legacy hardcoded mock items
      if (Array.isArray(parsed.inventory)) {
        parsed.inventory = parsed.inventory.filter(item => 
          !(item.id === 1 && item.name === '60 UC Vauchyer' && item.wonAt === 'Bugun, 15:20') &&
          !(item.id === 2 && item.name === 'Classic Crate Kupon' && item.wonAt === 'Kecha, 19:45')
        );
      } else {
        parsed.inventory = [];
      }

      return { ...defaultPerks, ...parsed };
    }
  } catch (e) {
    console.warn("Could not load user perks:", e);
  }
  return defaultPerks;
}

function savePerks(perks) {
  if (typeof window !== 'undefined') {
    try {
      localStorage.setItem(STORAGE_PERKS_KEY, JSON.stringify(perks));
    } catch (e) {
      console.warn("Could not save user perks:", e);
    }
  }
}

export const userPerks = writable(loadPerks());

// --- INVENTORY ADDITIONS (Omad barabanidan yutib olinganda zaxiraga tushadi) ---
export function addShieldToInventory(count = 1) {
  userPerks.update(p => {
    const updated = { ...p, inventoryShields: (p.inventoryShields || 0) + count };
    savePerks(updated);
    return updated;
  });
}

export function addBoosterToInventory(count = 1) {
  userPerks.update(p => {
    const updated = { ...p, inventoryBoosters: (p.inventoryBoosters || 0) + count };
    savePerks(updated);
    return updated;
  });
}

export function addVipToInventory(count = 1) {
  userPerks.update(p => {
    const updated = { ...p, inventoryVips: (p.inventoryVips || 0) + count };
    savePerks(updated);
    return updated;
  });
}

export function addCouponToInventory(count = 1) {
  userPerks.update(p => {
    const updated = { ...p, inventoryCoupons: (p.inventoryCoupons || 0) + count };
    savePerks(updated);
    return updated;
  });
}

// Aliases for compatibility
export function addBooster(count = 1) {
  addBoosterToInventory(count);
}

export function addShield(count = 1) {
  addShieldToInventory(count);
}

// --- ACTIVATION / DEACTIVATION CONTROLS ---

/**
 * Activate shields from inventory into battle ready shields
 */
export function activateShields(count = 1) {
  let success = false;
  userPerks.update(p => {
    const toActivate = Math.min(Number(count) || 1, p.inventoryShields || 0);
    if (toActivate > 0) {
      success = true;
      const updated = {
        ...p,
        inventoryShields: (p.inventoryShields || 0) - toActivate,
        shields: (p.shields || 0) + toActivate
      };
      savePerks(updated);
      return updated;
    }
    return p;
  });
  return success;
}

/**
 * Return active shields back to inventory
 */
export function deactivateShields(count = 1) {
  let success = false;
  userPerks.update(p => {
    const toReturn = Math.min(Number(count) || 1, p.shields || 0);
    if (toReturn > 0) {
      success = true;
      const updated = {
        ...p,
        shields: (p.shields || 0) - toReturn,
        inventoryShields: (p.inventoryShields || 0) + toReturn
      };
      savePerks(updated);
      return updated;
    }
    return p;
  });
  return success;
}

/**
 * Activate boosters from inventory into battle ready boosters
 */
export function activateBoosters(count = 1) {
  let success = false;
  userPerks.update(p => {
    const toActivate = Math.min(Number(count) || 1, p.inventoryBoosters || 0);
    if (toActivate > 0) {
      success = true;
      const updated = {
        ...p,
        inventoryBoosters: (p.inventoryBoosters || 0) - toActivate,
        boosters: (p.boosters || 0) + toActivate
      };
      savePerks(updated);
      return updated;
    }
    return p;
  });
  return success;
}

/**
 * Return active boosters back to inventory
 */
export function deactivateBoosters(count = 1) {
  let success = false;
  userPerks.update(p => {
    const toReturn = Math.min(Number(count) || 1, p.boosters || 0);
    if (toReturn > 0) {
      success = true;
      const updated = {
        ...p,
        boosters: (p.boosters || 0) - toReturn,
        inventoryBoosters: (p.inventoryBoosters || 0) + toReturn
      };
      savePerks(updated);
      return updated;
    }
    return p;
  });
  return success;
}

/**
 * Activate VIP match priority ticket
 */
export function activateVip(count = 1) {
  let success = false;
  userPerks.update(p => {
    const toActivate = Math.min(Number(count) || 1, p.inventoryVips || 0);
    if (toActivate > 0) {
      success = true;
      const updated = {
        ...p,
        inventoryVips: (p.inventoryVips || 0) - toActivate,
        activeVip: (p.activeVip || 0) + toActivate
      };
      savePerks(updated);
      return updated;
    }
    return p;
  });
  return success;
}

/**
 * Use a coupon
 */
export function useCoupon(count = 1) {
  let success = false;
  userPerks.update(p => {
    const toUse = Math.min(Number(count) || 1, p.inventoryCoupons || 0);
    if (toUse > 0) {
      success = true;
      const updated = {
        ...p,
        inventoryCoupons: (p.inventoryCoupons || 0) - toUse
      };
      savePerks(updated);
      return updated;
    }
    return p;
  });
  return success;
}

// --- CONSUMPTION IN DUEL MATCHES ---
export function consumeBooster() {
  let consumed = false;
  userPerks.update(p => {
    if ((p.boosters || 0) > 0) {
      consumed = true;
      const updated = { ...p, boosters: p.boosters - 1 };
      savePerks(updated);
      return updated;
    }
    return p;
  });
  return consumed;
}

export function consumeShield() {
  let consumed = false;
  userPerks.update(p => {
    if ((p.shields || 0) > 0) {
      consumed = true;
      const updated = { ...p, shields: p.shields - 1 };
      savePerks(updated);
      return updated;
    }
    return p;
  });
  return consumed;
}

export function setTitle(title) {
  // Cosmetic titles removed from active wheel & duel system
  userPerks.update(p => {
    const updated = { ...p, activeTitle: null };
    savePerks(updated);
    return updated;
  });
}

export function setFrame(frame) {
  // Cosmetic frames removed from active wheel & duel system
  userPerks.update(p => {
    const updated = { ...p, activeFrame: null };
    savePerks(updated);
    return updated;
  });
}

export function addToInventory(item) {
  userPerks.update(p => {
    const newItem = {
      id: Date.now() + Math.floor(Math.random() * 1000),
      ...item,
      wonAt: `Bugun, ${String(new Date().getHours()).padStart(2, '0')}:${String(new Date().getMinutes()).padStart(2, '0')}`
    };
    const updated = {
      ...p,
      inventory: [newItem, ...(p.inventory || [])]
    };
    savePerks(updated);
    return updated;
  });
}
