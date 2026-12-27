(() => {
  const parseNum = (text) => {
    if (!text) return null;
    const m = String(text).replace(/,/g, "").match(/\d+(?:\.\d+)?/);
    return m ? parseFloat(m[0]) : null;
  };

  const parseNumFromNode = (el) => {
    if (!el) return null;
    for (const attr of ["data-value", "title", "aria-valuenow", "aria-label"]) {
      const n = parseNum(el.getAttribute(attr));
      if (n != null) return n;
    }
    return parseNum(el.textContent);
  };

  const SEAT_ANCHORS = ["1", "2", "3", "4", "5", "6", "7", "8"];

  const isSeatVacant = (seatEl) => {
    if (!seatEl) return true;
    const inviteP = seatEl.querySelector('p[data-tcm-color*="global.light"]');
    if (inviteP && /^\s*(invite|sit)\s*$/i.test((inviteP.textContent || "").trim())) {
      return true;
    }
    return false;
  };

  const isSeatSittingOut = (seatEl) => {
    if (!seatEl) return false;
    const badge = seatEl.querySelector(
      '[data-testid="desktop-hand-status-badge"]'
    );
    if (badge) {
      const t = (badge.textContent || "").replace(/\s+/g, " ").trim();
      if (/^(?:away|waiting|offline)$/i.test(t)) return true;
    }
    for (const p of seatEl.querySelectorAll(
      'p[data-tcm-color], p[data-tcm-string], span[data-tcm-color]'
    )) {
      const t = (p.textContent || "").replace(/\s+/g, " ").trim();
      if (/^(?:away|waiting|offline)$/i.test(t)) return true;
    }
    return false;
  };

  const isSeatAway = (seatEl) => {
    if (!seatEl) return false;
    if (isSeatSittingOut(seatEl)) return true;
    const badge = seatEl.querySelector(
      '[data-testid="desktop-hand-status-badge"]'
    );
    if (badge) {
      const t = (badge.textContent || "").replace(/\s+/g, " ").trim();
      if (/^away$/i.test(t)) return true;
    }
    for (const p of seatEl.querySelectorAll(
      'p[data-tcm-color], p[data-tcm-string], span[data-tcm-color]'
    )) {
      const t = (p.textContent || "").replace(/\s+/g, " ").trim();
      if (/^away$/i.test(t)) return true;
    }
    for (const el of seatEl.querySelectorAll("[data-tcm-string]")) {
      const tag = (el.getAttribute("data-tcm-string") || "").toUpperCase();
      if (tag.includes("AWAY")) return true;
    }
    return false;
  };

  const isStackLabelNode = (el) => {
    if (!el) return false;
    if (el.closest("button")) return false;
    if (el.closest('[data-testid="check-action-ui"]')) return false;
    if (el.closest('[data-testid="desktop-hand-status-badge"]')) return false;
    const title = (el.getAttribute("title") || "").trim();
    if (title && /[a-zA-Z]/.test(title)) return false;
    const text = (el.textContent || "").trim();
    if (!text) return false;
    if (/[a-zA-Z]{2,}/.test(text)) return false;
    const n = parseNumFromNode(el);
    if (n == null) return false;
    if (n === 0 && !/\b0\.0+$/.test(text.replace(/,/g, "")) && !/\b0\.00\b/.test(text)) {
      return false;
    }
    return true;
  };

  const readSeatStack = (seatEl) => {
    if (!seatEl || isSeatVacant(seatEl)) return null;
    const candidates = [];
    for (const p of seatEl.querySelectorAll(
      'p[data-tcm-color*="global.text.light"]'
    )) {
      if (!isStackLabelNode(p)) continue;
      const text = (p.textContent || "").trim();
      const n = parseNumFromNode(p);
      if (n == null) continue;
      const cents = /\d+\.\d{2}\b/.test(text.replace(/,/g, ""));
      candidates.push({ n, cents });
    }
    if (!candidates.length) return null;
    const withCents = candidates.filter((c) => c.cents);
    const pool = withCents.length ? withCents : candidates;
    return pool.reduce((best, c) => (c.n > best ? c.n : best), pool[0].n);
  };

  /** Hand-over win: yellow pot under winner (mini pot widget or global.light amount). */
  const readSeatShowdownPotAward = (seatEl) => {
    if (!seatEl || isSeatVacant(seatEl)) return null;
    const stack = readSeatStack(seatEl);
    if (stack == null) return null;

    const awardFromPotRoot = (root) => {
      if (!root) return null;
      const chip = root.querySelector("[data-pot-chip-target]");
      const p =
        root.querySelector('p[data-tcm-color*="global.light"]') ||
        (chip && chip.parentElement
          ? chip.parentElement.querySelector('p[data-tcm-color*="global.light"]')
          : null) ||
        (chip && chip.nextElementSibling && chip.nextElementSibling.matches("p")
          ? chip.nextElementSibling
          : null);
      if (!p || !isStackLabelNode(p)) return null;
      const n = parseNumFromNode(p);
      if (n == null || n <= 0) return null;
      return n;
    };

    for (const potRoot of seatEl.querySelectorAll('[data-pot-target="true"]')) {
      const n = awardFromPotRoot(potRoot);
      if (n != null && Math.abs(n - stack) >= 0.02) return n;
    }

    for (const el of seatEl.querySelectorAll(
      'p[data-tcm-color*="global.light"], span[data-tcm-color*="global.light"]'
    )) {
      if (el.closest("button")) continue;
      if (el.closest('[data-hole-card]')) continue;
      if (el.closest('[data-testid="desktop-hand-status-badge"]')) continue;
      const c = el.getAttribute("data-tcm-color") || "";
      if (c.includes("fill.overlay")) continue;
      const text = (el.textContent || "").trim();
      if (/^(?:invite|sit)$/i.test(text)) continue;
      if (!isStackLabelNode(el)) continue;
      const n = parseNumFromNode(el);
      if (n == null || n <= 0) continue;
      if (Math.abs(n - stack) < 0.02) continue;
      return n;
    }
    return null;
  };

  const readSeatDisplayName = (seatEl) => {
    if (!seatEl || isSeatVacant(seatEl)) return null;
    const titled = seatEl.querySelector(
      'p[title][data-tcm-color*="global.text.light"]'
    );
    if (titled) {
      const label = (titled.getAttribute("title") || titled.textContent || "").trim();
      if (label && /[a-zA-Z]/.test(label)) {
        return label.replace(/\s*\(you\)\s*/gi, "").trim() || null;
      }
    }
    for (const p of seatEl.querySelectorAll("p[title], p[data-tcm-color]")) {
      const title = (p.getAttribute("title") || "").trim();
      const text = (p.textContent || "").trim();
      const label = title || text;
      if (!label) continue;
      if (/^(?:\d+(?:\.\d+)?)$/.test(label.replace(/,/g, ""))) continue;
      if (/\(you\)/i.test(label)) {
        return label.replace(/\s*\(you\)\s*/gi, "").trim() || null;
      }
      if (/[a-zA-Z]/.test(label) && label.length <= 40 && !/high card|pair|flush/i.test(label)) {
        return label;
      }
    }
    return null;
  };

  const readSeatHudStats = (seatEl) => {
    if (!seatEl || isSeatVacant(seatEl)) {
      return { hands_won: null, hands_played: null };
    }
    for (const box of seatEl.querySelectorAll("div")) {
      const text = (box.textContent || "").replace(/\s+/g, "");
      const m = text.match(/^(\d+)\((\d+)\)$/);
      if (!m) continue;
      return {
        hands_won: parseInt(m[1], 10),
        hands_played: parseInt(m[2], 10),
      };
    }
    return { hands_won: null, hands_played: null };
  };

  const isSeatActing = (seatEl) => {
    if (!seatEl) return false;
    for (const el of seatEl.querySelectorAll("[data-tcm-color]")) {
      const c = el.getAttribute("data-tcm-color") || "";
      if (
        c.includes("global.primary") &&
        (c.includes("global.player.in.container") ||
          c.includes("global.player.out.container"))
      ) {
        return true;
      }
    }
    return false;
  };

  const readSeatStreetBet = (seatEl) => {
    if (!seatEl) return null;
    const pickBest = (candidates) => {
      if (!candidates.length) return null;
      const frac = candidates.filter((c) => c.frac);
      const pool = frac.length ? frac : candidates;
      return pool.reduce((best, c) => (c.n > best ? c.n : best), pool[0].n);
    };

    const betChipImg = seatEl.querySelector(
      'img[data-tcm-string="PLAYER_BET_CHIP_ALT"]'
    );
    if (betChipImg) {
      const betRow = betChipImg.parentElement && betChipImg.parentElement.parentElement;
      if (betRow) {
        const p = betRow.querySelector('p[data-tcm-color*="global.dark"]');
        const n = parseNumFromNode(p);
        if (n != null) return n;
      }
    }

    for (const chip of seatEl.querySelectorAll(
      '[data-tcm-anchor][data-tcm-color*="global.shadow"]'
    )) {
      if (chip.querySelector('img[data-tcm-string="PLAYER_BET_CHIP_ALT"]')) continue;
      if (chip.closest("[data-hole-card]")) continue;
      const container = chip.parentElement;
      if (!container) continue;
      for (const p of container.querySelectorAll(
        'p[data-tcm-color*="global.dark"]'
      )) {
        if (p.closest("button")) continue;
        const n = parseNumFromNode(p);
        if (n != null) return n;
      }
    }

    const candidates = [];
    for (const p of seatEl.querySelectorAll('p[data-tcm-color*="global.dark"]')) {
      if (p.closest("button")) continue;
      if (p.closest('[data-testid="check-action-ui"]')) continue;
      const n = parseNumFromNode(p);
      if (n == null) continue;
      const raw = `${p.getAttribute("title") || ""} ${p.textContent || ""}`;
      candidates.push({ n, frac: /\.\d/.test(raw) });
    }
    return pickBest(candidates);
  };

  const CARD_CODE = /^((?:10|[2-9TJQKA]))([cdhs])$/i;

  const normalizeCard = (raw) => {
    if (!raw) return null;
    const m = String(raw).trim().match(CARD_CODE);
    if (!m) return null;
    return m[1].toUpperCase() + m[2].toLowerCase();
  };

  const cardFromImg = (img) => {
    if (!img) return null;
    const src = img.getAttribute("src") || "";
    if (src.includes("frontFace/")) {
      const m = src.match(/frontFace\/((?:10|[2-9TJQKA])[cdhs])\.png/i);
      if (m) return normalizeCard(m[1]);
    }
    const alt = (img.getAttribute("alt") || "").trim();
    if (alt && alt !== "Card back" && !/face.down/i.test(alt)) {
      const fromAlt = normalizeCard(alt);
      if (fromAlt) return fromAlt;
    }
    const asset = img.getAttribute("data-tcm-asset") || "";
    const tcmStr = img.getAttribute("data-tcm-string") || "";
    if (asset === "poker_face_down_card" || tcmStr.includes("FACE_DOWN")) return null;
    return null;
  };

  const readHoleCardsForSeat = (seatNum) => {
    if (!seatNum) return [];
    const holeSlots = [
      ...document.querySelectorAll(
        `[data-hole-card="true"][data-seat-number="${seatNum}"]`
      ),
    ].sort(
      (a, b) =>
        parseInt(a.getAttribute("data-card-index") || "0", 10) -
        parseInt(b.getAttribute("data-card-index") || "0", 10)
    );
    const cards = [];
    for (const slot of holeSlots) {
      let card = null;
      for (const img of slot.querySelectorAll('img[src*="frontFace"]')) {
        card = cardFromImg(img);
        if (card) break;
      }
      if (!card) {
        for (const img of slot.querySelectorAll("img")) {
          card = cardFromImg(img);
          if (card) break;
        }
      }
      if (card) cards.push(card);
    }
    return cards;
  };

  const slotVisible = (el) => {
    if (!el) return false;
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0;
  };

  const boardCards = [];
  const slots = [...document.querySelectorAll("[data-community-card-index]")].sort(
    (a, b) =>
      parseInt(a.getAttribute("data-community-card-index") || "0", 10) -
      parseInt(b.getAttribute("data-community-card-index") || "0", 10)
  );
  for (const slot of slots) {
    if (!slotVisible(slot)) continue;
    let card = null;
    // Community cards: only face-up frontFace — ReBet often leaves the river face-down
    // at showdown (SHOW / SHOW BOTH) while a hidden frontFace img may still be in DOM.
    for (const img of slot.querySelectorAll('img[src*="frontFace"]')) {
      if (!slotVisible(img)) continue;
      card = cardFromImg(img);
      if (card) break;
    }
    if (card) boardCards.push(card);
  }
  const board_card_count = boardCards.length;

  const potRoot = document.querySelector('[data-pot-target="true"]');
  const potEl =
    (potRoot &&
      potRoot.querySelector('p[data-tcm-color*="global.light"]')) ||
    document.querySelector("[data-pot-chip-target='true'] + p") ||
    document.querySelector("[data-pot-chip-target='true'] p");
  const potCenter = parseNum(potEl && potEl.textContent);

  const seatStreetBets = {};
  let seatStreetBetsSum = 0;
  for (const seat of document.querySelectorAll("[data-request-seat-anchor]")) {
    const anchor = seat.getAttribute("data-request-seat-anchor");
    if (!anchor) continue;
    const seatBet = readSeatStreetBet(seat);
    if (seatBet != null) {
      seatStreetBets[anchor] = seatBet;
      seatStreetBetsSum += seatBet;
    }
  }
  const onBoard = board_card_count > 0;
  let potEffective = potCenter;
  if (seatStreetBetsSum > 0) {
    if (onBoard) {
      if (potCenter != null && potCenter >= seatStreetBetsSum) {
        potEffective = potCenter;
      } else {
        potEffective = (potCenter ?? 0) + seatStreetBetsSum;
      }
    } else if (potCenter == null || seatStreetBetsSum > potCenter) {
      potEffective = seatStreetBetsSum;
    }
  }

  const findHeroSeatRoot = () => {
    for (const seat of document.querySelectorAll("[data-request-seat-anchor]")) {
      for (const p of seat.querySelectorAll("p[title], p[data-tcm-color]")) {
        const label = `${p.getAttribute("title") || ""} ${p.textContent || ""}`;
        if (/\(you\)/i.test(label)) return seat;
      }
    }
    return null;
  };

  const seatRoot = findHeroSeatRoot();
  const seatAnchor = seatRoot ? seatRoot.getAttribute("data-request-seat-anchor") : null;

  let playerColor = "";
  let heroSeatActing = false;
  if (seatRoot) {
    for (const el of seatRoot.querySelectorAll("[data-tcm-color]")) {
      const c = el.getAttribute("data-tcm-color") || "";
      if (!c.includes("global.player.")) continue;
      if (!playerColor) playerColor = c;
      if (
        c.includes("global.primary") &&
        (c.includes("global.player.in.container") ||
          c.includes("global.player.out.container"))
      ) {
        heroSeatActing = true;
        playerColor = c;
        break;
      }
    }
    if (!playerColor) {
      const playerEl = seatRoot.querySelector('[data-tcm-color*="global.player."]');
      if (playerEl) playerColor = playerEl.getAttribute("data-tcm-color") || "";
    }
  }

  const seatPrimary = playerColor.includes("global.primary");
  const seatIn =
    seatPrimary && playerColor.includes("global.player.in.container");
  const seatActingHighlight =
    heroSeatActing ||
    (seatPrimary &&
      (playerColor.includes("global.player.in.container") ||
        playerColor.includes("global.player.out.container")));
  const heroTurnSeatCue =
    seatActingHighlight ||
    (seatPrimary && playerColor.includes("global.player.seat.container"));

  const isVisible = (el) => {
    if (!el) return false;
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0;
  };

  const labels = [];
  const tcmLabels = [];
  let checkCallMode = null;
  let toCall = null;

  const tcmButtons = document.querySelectorAll("button[data-tcm-string]");
  for (const el of tcmButtons) {
    const tag = (el.getAttribute("data-tcm-string") || "").toUpperCase().trim();
    if (!tag) continue;
    if (["FOLD", "CHECK", "CALL", "BET", "RAISE"].includes(tag)) {
      labels.push(tag);
      tcmLabels.push(tag);
    }
    if (tag === "CALL") {
      checkCallMode = "call";
      const dark = el.querySelector('p[data-tcm-color*="global.dark"]');
      const fromP = parseNum(dark && dark.textContent);
      if (fromP != null) toCall = fromP;
      else {
        const raw = (el.textContent || "").toUpperCase();
        const compact = raw.replace(/\s+/g, "");
        let m = compact.match(/CALL(\d+(?:\.\d+)?)/);
        if (!m) m = raw.match(/CALL\s+(\d+(?:\.\d+)?)/);
        if (m) toCall = parseFloat(m[1]);
        else {
          const nums = raw.match(/\d+(?:\.\d+)?/g);
          if (nums && nums.length) toCall = parseFloat(nums[nums.length - 1]);
        }
      }
    }
    if (tag === "CHECK" && checkCallMode !== "call") checkCallMode = "check";
  }

  if (labels.length === 0) {
    const candidates = document.querySelectorAll("button, [role='button']");
    for (const el of candidates) {
      const raw = (el.textContent || "").toUpperCase().replace(/\s+/g, " ").trim();
      if (!raw) continue;
      if (/\bFOLD\b/.test(raw)) labels.push("FOLD");
      if (/\bRAISE\b/.test(raw)) labels.push("RAISE");
      if (/\bBET\b/.test(raw)) labels.push("BET");
      if (/\bCALL\b/.test(raw)) {
        labels.push("CALL");
        checkCallMode = "call";
      }
      if (/\bCHECK\b/.test(raw) && !/\bCALL\b/.test(raw)) {
        labels.push("CHECK");
        if (!checkCallMode) checkCallMode = "check";
      }
    }
  }

  const tcmSet = new Set(tcmLabels);
  const labelsFromButtons = [...new Set(labels)];

  const betPresets = [];
  const betPresetAmounts = [];
  const customRaise = document.querySelector('button[aria-label="Custom raise"]');
  const presetContainer =
    customRaise && customRaise.nextElementSibling ? customRaise.nextElementSibling : null;
  const raiseUiVisible =
    isVisible(customRaise) || tcmSet.has("BET") || tcmSet.has("RAISE");
  const facingBetRow = tcmSet.has("FOLD") && tcmSet.has("CALL");
  const facingCheckRow =
    tcmSet.has("FOLD") &&
    tcmSet.has("CHECK") &&
    !tcmSet.has("CALL") &&
    (raiseUiVisible || heroSeatActing);

  const collectPresetsFromRoot = (root) => {
    if (!root) return;
    for (const btn of root.querySelectorAll("button")) {
      const parts = [...btn.querySelectorAll("p")].map((p) =>
        (p.textContent || "").trim()
      );
      const frac = parts.find((t) =>
        /^(33|50|75|100)%$/.test(t) || /^pot$/i.test(t) || /^\d+bb$/i.test(t)
      );
      if (!frac) continue;
      betPresets.push(frac.toLowerCase() === "pot" ? "pot" : frac);
      const amt = parts.find((t) => /^\d+(?:\.\d+)?$/.test(t));
      betPresetAmounts.push(amt != null ? parseFloat(amt) : null);
    }
  };

  if (facingBetRow || facingCheckRow) {
    const foldBtnElEarly = document.querySelector('button[data-tcm-string="FOLD"]');
    if (presetContainer) collectPresetsFromRoot(presetContainer);
    if (!betPresets.length && foldBtnElEarly) {
      let root = foldBtnElEarly.parentElement;
      for (let i = 0; i < 10 && root && !betPresets.length; i++) {
        collectPresetsFromRoot(root);
        root = root.parentElement;
      }
    }
    const opening =
      labelsFromButtons.includes("CHECK") && !labelsFromButtons.includes("CALL");
    if (betPresets.length || raiseUiVisible) {
      if (opening && labels.indexOf("BET") === -1) labels.push("BET");
      else if (!opening && labels.indexOf("RAISE") === -1) labels.push("RAISE");
    }
  }

  const uniq = [...new Set(labels)];
  const order = ["FOLD", "CHECK", "CALL", "BET", "RAISE"];
  uniq.sort((a, b) => order.indexOf(a) - order.indexOf(b));

  const foldBtnEl = document.querySelector('button[data-tcm-string="FOLD"]');
  let actionRegionText = "";
  if (foldBtnEl) {
    let el = foldBtnEl;
    for (let i = 0; i < 10 && el; i++) {
      actionRegionText += ` ${el.textContent || ""}`;
      el = el.parentElement;
    }
  }
  actionRegionText = actionRegionText.toUpperCase().replace(/\s+/g, " ");
  const waitCheckOrFoldPhrase =
    /CHECK\s*OR\s*FOLD|CHECK\s*\/\s*FOLD/.test(actionRegionText);

  const realActionRow = facingBetRow || facingCheckRow;

  // Gray wait toggle — only when hero seat has no acting ring (no primary on in/out).
  const waitCheckOrFoldOnly =
    !heroSeatActing &&
    (waitCheckOrFoldPhrase ||
      (tcmSet.has("FOLD") && tcmSet.has("CHECK") && !tcmSet.has("CALL")));

  const heroToAct = heroSeatActing && realActionRow;

  let actionLabelsOut = uniq;
  let checkCallModeOut = checkCallMode;
  let toCallOut = toCall;
  if (waitCheckOrFoldOnly) {
    actionLabelsOut = [];
    checkCallModeOut = null;
    toCallOut = null;
  }

  const heroHoleCards = seatAnchor ? readHoleCardsForSeat(seatAnchor) : [];
  const seatHoleCards = {};
  let opponentHoleCards = [];
  for (const seat of document.querySelectorAll("[data-request-seat-anchor]")) {
    const anchor = seat.getAttribute("data-request-seat-anchor");
    if (!anchor) continue;
    const cards = readHoleCardsForSeat(anchor);
    if (cards.length) seatHoleCards[anchor] = cards;
    if (anchor !== seatAnchor && cards.length >= 2) opponentHoleCards = cards;
  }

  const heroStreetBet =
    seatAnchor && seatStreetBets[seatAnchor] != null
      ? seatStreetBets[seatAnchor]
      : null;

  const isSeatFolded = (seatEl) => {
    if (!seatEl) return false;
    if (
      seatEl.querySelector(
        '[data-tcm-color*="fill.overlay.medium"] p[data-tcm-string="FOLD"]'
      )
    ) {
      return true;
    }
    for (const p of seatEl.querySelectorAll('p[data-tcm-string="FOLD"]')) {
      if (p.closest("button")) continue;
      return true;
    }
    return false;
  };

  const isSeatChecked = (seatEl) => {
    if (!seatEl) return false;
    const ui = seatEl.querySelector('[data-testid="check-action-ui"]');
    if (!ui) return false;
    return !!ui.querySelector('[data-tcm-string="CHECK"]');
  };

  const seatFolded = {};
  const seatChecked = {};
  let heroFolded = false;
  let opponentFolded = false;
  let heroChecked = false;
  let opponentChecked = false;
  for (const seat of document.querySelectorAll("[data-request-seat-anchor]")) {
    const anchor = seat.getAttribute("data-request-seat-anchor");
    if (!anchor) continue;
    const folded = isSeatFolded(seat);
    const checked = isSeatChecked(seat);
    seatFolded[anchor] = folded;
    seatChecked[anchor] = checked;
    if (anchor === seatAnchor) {
      heroFolded = folded;
      heroChecked = checked;
    } else {
      if (folded) opponentFolded = true;
      if (checked) opponentChecked = true;
    }
  }

  const seats = {};
  let actingSeatAnchor = null;
  let showdownWinnerAnchor = null;
  let showdownPotAward = null;
  for (const anchor of SEAT_ANCHORS) {
    const seatEl = document.querySelector(
      `[data-request-seat-anchor="${anchor}"]`
    );
    const vacant = isSeatVacant(seatEl);
    const sittingOut = !vacant && isSeatSittingOut(seatEl);
    const away = sittingOut || (!vacant && isSeatAway(seatEl));
    const stack = vacant || away ? null : readSeatStack(seatEl);
    const occupied = stack != null && !away;
    const acting = occupied && isSeatActing(seatEl);
    if (acting && actingSeatAnchor == null) actingSeatAnchor = anchor;
    const potAward =
      occupied && !vacant ? readSeatShowdownPotAward(seatEl) : null;
    if (potAward != null) {
      showdownWinnerAnchor = anchor;
      showdownPotAward = potAward;
    }
    const hud = !vacant ? readSeatHudStats(seatEl) : { hands_won: null, hands_played: null };
    seats[anchor] = {
      anchor,
      occupied,
      away,
      stack: occupied ? stack : null,
      pot_award: potAward,
      street_bet:
        seatStreetBets[anchor] != null ? seatStreetBets[anchor] : null,
      folded: !!seatFolded[anchor],
      checked: !!seatChecked[anchor],
      hole_cards: seatHoleCards[anchor] ? [...seatHoleCards[anchor]] : [],
      acting,
      is_hero: anchor === seatAnchor,
      name: occupied ? readSeatDisplayName(seatEl) : null,
      hands_won: hud.hands_won,
      hands_played: hud.hands_played,
    };
  }

  const occupiedSeatAnchors = SEAT_ANCHORS.filter((a) => seats[a].occupied);
  const seatStacks = {};
  for (const a of occupiedSeatAnchors) {
    if (seats[a].stack != null) seatStacks[a] = seats[a].stack;
  }

  const pushPresetButton = (btn) => {
    const parts = [...btn.querySelectorAll("p")].map((p) =>
      (p.textContent || "").trim()
    );
    const frac = parts.find((t) =>
      /^(33|50|75|100)%$/.test(t) || /^pot$/i.test(t) || /^\d+bb$/i.test(t)
    );
    if (!frac) return;
    const label = frac.toLowerCase() === "pot" ? "pot" : frac;
    if (betPresets.includes(label)) return;
    betPresets.push(label);
    const amt = parts.find((t) => /^\d+(?:\.\d+)?$/.test(t));
    betPresetAmounts.push(amt != null ? parseFloat(amt) : null);
  };

  const canOpenPreflop =
    checkCallModeOut === "check" ||
    (checkCallModeOut === "call" &&
      tcmSet.has("FOLD") &&
      tcmSet.has("CALL") &&
      !tcmSet.has("CHECK"));

  if (betPresets.length === 0 && foldBtnEl && canOpenPreflop) {
    let root = foldBtnEl.parentElement;
    for (let i = 0; i < 12 && root; i++) {
      for (const btn of root.querySelectorAll("button")) {
        pushPresetButton(btn);
      }
      if (betPresets.length) break;
      root = root.parentElement;
    }
  }

  if (
    betPresets.length &&
    canOpenPreflop &&
    !actionLabelsOut.includes("BET") &&
    !actionLabelsOut.includes("RAISE")
  ) {
    const opening = checkCallModeOut === "check";
    actionLabelsOut = [
      ...new Set([...actionLabelsOut, opening ? "BET" : "RAISE"]),
    ];
    actionLabelsOut.sort((a, b) => order.indexOf(a) - order.indexOf(b));
  }

  return {
    ok: true,
    pot: potEffective,
    pot_center: potCenter,
    pot_effective: potEffective,
    pot_displayed: potCenter,
    seat_street_bets_sum: seatStreetBetsSum,
    seat_street_bets: seatStreetBets,
    hero_street_bet: heroStreetBet,
    hero_to_act: heroToAct,
    check_call_mode: checkCallModeOut,
    to_call: toCallOut,
    action_labels: actionLabelsOut,
    bet_preset_count: betPresets.length,
    bet_presets: betPresets,
    bet_preset_amounts: betPresetAmounts,
    player_tcm_color: playerColor,
    seat_anchor: seatAnchor,
    seat_in: !!seatIn,
    seat_acting_highlight: !!seatActingHighlight,
    hero_seat_acting: !!heroSeatActing,
    hero_turn_seat_cue: !!heroTurnSeatCue,
    wait_check_or_fold_only: !!waitCheckOrFoldOnly,
    board_card_count,
    board_cards: boardCards,
    hero_seat_anchor: seatAnchor,
    hero_hole_cards: heroHoleCards,
    opponent_hole_cards: opponentHoleCards,
    seat_hole_cards: seatHoleCards,
    seat_folded: seatFolded,
    seat_checked: seatChecked,
    hero_folded: heroFolded,
    opponent_folded: opponentFolded,
    hero_checked: heroChecked,
    opponent_checked: opponentChecked,
    seats,
    seat_stacks: seatStacks,
    occupied_seat_anchors: occupiedSeatAnchors,
    occupied_seat_count: occupiedSeatAnchors.length,
    acting_seat_anchor: actingSeatAnchor,
    showdown_payout_visible: showdownPotAward != null,
    showdown_winner_anchor: showdownWinnerAnchor,
    showdown_pot_award: showdownPotAward,
  };
})();