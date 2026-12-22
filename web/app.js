(() => {
  "use strict";

  const RANKS = ["3", "4", "5", "6", "7", "8", "9", "10", "J", "K", "Q", "A", "2"];
  const FIVE_ORDER = ["straight", "flush", "full_house", "four", "straight_flush"];
  const SUIT_NAMES = { "♠": "espadas", "♥": "copas", "♦": "ouros", "♣": "paus" };
  const NICKNAMES = { "3♦": "VISÃO DOURADA", "Q♣": "RONALDO" };
  const TYPE_LABELS = {
    single: "CARTA",
    pair: "DRU-DRU",
    triple: "TRIO",
    straight: "SEQUÊNCIA",
    flush: "FLUSH",
    full_house: "FULL HOUSE",
    four: "QUADRA",
    straight_flush: "STRAIGHT FLUSH",
  };
  const EMPTY_HINT = "toca nas cartas pra montar um arranjo (1, 2, 3 ou 5)";
  const CODE_KEY = "peludinhos.code";
  const NAME_KEY = "peludinhos.name";
  const TOKEN_KEY = "peludinhos.token";
  const MAX_SELECTED = 5;
  const MAX_LOG_SENT = 60;

  let els = {};

  const ui = {
    name: "",
    token: "",
    invite: "",
    pending: null,
    ws: null,
    connected: false,
    state: null,
    selected: new Set(),
    lastHandKey: "",
    lastLogKey: "",
    logReady: false,
    screen: "home",
    reconnectTimer: null,
    toastTimer: null,
  };

  // ---------- util ----------
  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = text;
    return node;
  }

  function rankOf(code) {
    return code.slice(0, -1);
  }

  function suitOf(code) {
    return code.slice(-1);
  }

  function seatName(state, index) {
    if (!state || index === null || index === undefined) return "?";
    const seat = state.seats[index];
    return seat && seat.name ? seat.name : "?";
  }

  function storageGet(storage, key) {
    try {
      return storage.getItem(key) || "";
    } catch (error) {
      return "";
    }
  }

  function storageSet(storage, key, value) {
    try {
      if (value) storage.setItem(key, value);
      else storage.removeItem(key);
    } catch (error) {
      /* modo privado da vida */
    }
  }

  function getSessionCode() {
    return storageGet(sessionStorage, CODE_KEY);
  }

  function setSessionCode(code) {
    storageSet(sessionStorage, CODE_KEY, code || "");
  }

  function inviteUrl(code) {
    return `${location.origin}${location.pathname}?mesa=${encodeURIComponent(code)}`;
  }

  function clearInviteFromUrl() {
    try {
      if (location.search) window.history.replaceState(null, "", location.pathname);
    } catch (error) {
      /* história antiga, segue o baile */
    }
  }

  function loadToken() {
    let token = storageGet(localStorage, TOKEN_KEY);
    if (token.length >= 8) return token;
    if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
      try {
        token = crypto.randomUUID();
      } catch (error) {
        token = "";
      }
    }
    if (!token) {
      token = "t-" + Math.random().toString(36).slice(2) + "-" + Date.now().toString(36);
    }
    storageSet(localStorage, TOKEN_KEY, token);
    return token;
  }

  function toast(message, isError) {
    els.toast.textContent = message;
    els.toast.classList.toggle("error", Boolean(isError));
    els.toast.classList.add("show");
    clearTimeout(ui.toastTimer);
    ui.toastTimer = setTimeout(() => els.toast.classList.remove("show"), 3000);
  }

  // ---------- regras no cliente (espelho do servidor) ----------
  function classifyCodes(codes) {
    const n = codes.length;
    if (n === 0 || n === 4 || n > 5) return null;
    if (new Set(codes).size !== n) return null;
    const r = codes.map((code) => RANKS.indexOf(rankOf(code)));
    if (r.some((x) => x < 0)) return null;
    if (n === 1) {
      return { type: "single", size: 1, strength: [r[0]], label: `${TYPE_LABELS.single} ${RANKS[r[0]]}` };
    }
    if (n === 2 || n === 3) {
      if (!r.every((x) => x === r[0])) return null;
      const type = n === 2 ? "pair" : "triple";
      return { type, size: n, strength: [r[0]], label: `${TYPE_LABELS[type]} DE ${RANKS[r[0]]}` };
    }
    const counts = {};
    r.forEach((x) => {
      counts[x] = (counts[x] || 0) + 1;
    });
    const uniq = Object.keys(counts)
      .map(Number)
      .sort((a, b) => a - b);
    const vals = Object.values(counts);
    const suits = codes.map(suitOf);
    const flush = suits.every((s) => s === suits[0]);
    const straight = uniq.length === 5 && uniq[4] - uniq[0] === 4;
    const top = uniq[uniq.length - 1];
    if (straight && flush) {
      return { type: "straight_flush", size: 5, strength: [top], label: `STRAIGHT FLUSH ATÉ ${RANKS[top]}` };
    }
    if (vals.includes(4)) {
      const quad = uniq.find((x) => counts[x] === 4);
      const kicker = uniq.find((x) => x !== quad);
      return {
        type: "four",
        size: 5,
        strength: [quad, kicker],
        label: `QUADRA DE ${RANKS[quad]} (KICKER ${RANKS[kicker]})`,
      };
    }
    if (vals.length === 2 && vals.includes(3)) {
      const trip = uniq.find((x) => counts[x] === 3);
      const pair = uniq.find((x) => x !== trip);
      return {
        type: "full_house",
        size: 5,
        strength: [trip, pair],
        label: `FULL HOUSE DE ${RANKS[trip]} COM ${RANKS[pair]}`,
      };
    }
    if (flush) {
      return {
        type: "flush",
        size: 5,
        strength: r.slice().sort((a, b) => b - a),
        label: `FLUSH ATÉ ${RANKS[top]}`,
      };
    }
    if (straight) {
      return { type: "straight", size: 5, strength: [top], label: `SEQUÊNCIA ATÉ ${RANKS[top]}` };
    }
    return null;
  }

  function compareStrength(a, b) {
    const len = Math.min(a.length, b.length);
    for (let i = 0; i < len; i += 1) {
      if (a[i] !== b[i]) return a[i] - b[i];
    }
    return a.length - b.length;
  }

  function beatsCombo(candidate, current) {
    if (!candidate || !current) return false;
    if (candidate.size !== current.size) return false;
    if (candidate.type === current.type) {
      return compareStrength(candidate.strength, current.strength) > 0;
    }
    if (candidate.size === 5) {
      return FIVE_ORDER.indexOf(candidate.type) > FIVE_ORDER.indexOf(current.type);
    }
    return false;
  }

  // ---------- rede ----------
  function wsUrl() {
    const proto = location.protocol === "https:" ? "wss:" : "ws:";
    return proto + "//" + location.host + "/ws";
  }

  function connect() {
    if (ui.ws && (ui.ws.readyState === WebSocket.OPEN || ui.ws.readyState === WebSocket.CONNECTING)) return;
    let ws;
    try {
      ws = new WebSocket(wsUrl());
    } catch (error) {
      scheduleReconnect();
      return;
    }
    ui.ws = ws;
    ws.onopen = () => {
      if (ui.ws !== ws) return;
      ui.connected = true;
      setConnection(true);
      const code = getSessionCode();
      if (code) {
        send({ type: "join", code, name: ui.name || storedName() || "Anônimo", token: ui.token });
      } else if (ui.invite && (ui.name || storedName())) {
        send({ type: "join", code: ui.invite, name: ui.name || storedName(), token: ui.token });
      }
      if (ui.pending) {
        const payload = ui.pending;
        ui.pending = null;
        send(payload);
      }
    };
    ws.onmessage = (event) => {
      if (ui.ws !== ws) return;
      let msg;
      try {
        msg = JSON.parse(event.data);
      } catch (error) {
        return;
      }
      handleMessage(msg);
    };
    ws.onclose = (event) => {
      if (ui.ws !== ws) return;
      ui.connected = false;
      setConnection(false);
      if (event && event.code === 4001) {
        toast("essa mesa foi aberta em outra aba — essa aqui ficou de fora", true);
        goHome();
        return;
      }
      if (ui.state) toast("conexão caiu — tentando voltar pra mesa…", true);
      scheduleReconnect();
    };
    ws.onerror = () => {
      try {
        ws.close();
      } catch (error) {
        /* já foi */
      }
    };
  }

  function scheduleReconnect() {
    clearTimeout(ui.reconnectTimer);
    ui.reconnectTimer = setTimeout(() => {
      if (!ui.connected) connect();
    }, 1500);
  }

  function send(payload) {
    if (ui.ws && ui.ws.readyState === WebSocket.OPEN) {
      ui.ws.send(JSON.stringify(payload));
      return true;
    }
    return false;
  }

  function sendAction(payload) {
    if (send(payload)) return true;
    ui.pending = payload;
    const connecting = Boolean(ui.ws && ui.ws.readyState === WebSocket.CONNECTING);
    if (!connecting) {
      toast("sem conexão — tentando reconectar…", true);
      connect();
    }
    return false;
  }

  function setConnection(online) {
    if (!els.conn) return;
    els.conn.classList.toggle("off", !online);
    els.connLabel.textContent = online ? "no ar" : "reconectando…";
  }

  function handleMessage(msg) {
    if (!msg || typeof msg !== "object") return;
    if (msg.type === "state") {
      onState(msg);
      return;
    }
    if (msg.type === "error") {
      const text = String(msg.message || "deu ruim");
      if (!ui.state && getSessionCode() && /não encontrada|mesa já tá em jogo|lotada/i.test(text)) {
        setSessionCode("");
      }
      if (!ui.state && ui.invite && /não encontrada|mesa já tá em jogo|lotada/i.test(text)) {
        ui.invite = "";
        els.inputCode.value = "";
        clearInviteFromUrl();
      }
      toast(text, true);
      return;
    }
    if (msg.type === "pong") return;
  }

  function onState(state) {
    ui.state = state;
    ui.invite = "";
    clearInviteFromUrl();
    setSessionCode(state.code);
    if (ui.screen !== "room") showScreen("room");
    const seat = state.seats[state.you.seat];
    if (seat && seat.name && seat.name !== "Anônimo") {
      ui.name = seat.name;
      storageSet(localStorage, NAME_KEY, seat.name);
    }
    render(state);
  }

  // ---------- navegação ----------
  function showScreen(name) {
    ui.screen = name;
    els.screenHome.classList.toggle("hidden", name !== "home");
    els.screenRoom.classList.toggle("hidden", name !== "room");
    window.scrollTo(0, 0);
  }

  function goHome() {
    const ws = ui.ws;
    ui.ws = null;
    if (ws) {
      try {
        ws.close();
      } catch (error) {
        /* já foi */
      }
    }
    ui.state = null;
    ui.pending = null;
    ui.selected.clear();
    ui.lastHandKey = "";
    ui.lastLogKey = "";
    ui.logReady = false;
    setSessionCode("");
    showScreen("home");
    connect();
  }

  function leaveRoom() {
    goHome();
  }

  // ---------- ações ----------
  function storedName() {
    return storageGet(localStorage, NAME_KEY);
  }

  function requireName() {
    const value = els.inputName.value.trim().slice(0, 18);
    if (!value) {
      toast("bota um apelido aí primeiro, maluco", true);
      els.inputName.focus();
      return null;
    }
    ui.name = value;
    storageSet(localStorage, NAME_KEY, value);
    return value;
  }

  function startSolo() {
    const name = requireName();
    if (!name) return;
    sendAction({ type: "solo", name, token: ui.token });
  }

  function createRoom() {
    const name = requireName();
    if (!name) return;
    sendAction({ type: "create", name, token: ui.token });
  }

  function joinRoom() {
    const name = requireName();
    if (!name) return;
    const code = els.inputCode.value.trim().toUpperCase().replace(/[^A-Z0-9]/g, "");
    if (code.length < 4) {
      toast("o código da mesa tem 4 letras", true);
      els.inputCode.focus();
      return;
    }
    sendAction({ type: "join", code, name, token: ui.token });
  }

  async function copyCode() {
    const code = ui.state ? ui.state.code : "";
    if (!code) return;
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        await navigator.clipboard.writeText(code);
        toast(`código ${code} copiado!`);
        return;
      }
    } catch (error) {
      /* cai no fallback */
    }
    const temp = document.createElement("input");
    temp.value = code;
    document.body.appendChild(temp);
    temp.select();
    try {
      document.execCommand("copy");
      toast(`código ${code} copiado!`);
    } catch (error) {
      toast(`anota aí: ${code}`);
    }
    temp.remove();
  }

  async function copyInvite() {
    const code = ui.state ? ui.state.code : "";
    if (!code) return;
    const link = inviteUrl(code);
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        await navigator.clipboard.writeText(link);
        toast("link de convite copiado — é só mandar pra turma!");
        return;
      }
    } catch (error) {
      /* cai no fallback */
    }
    const temp = document.createElement("input");
    temp.value = link;
    document.body.appendChild(temp);
    temp.select();
    try {
      document.execCommand("copy");
      toast("link de convite copiado — é só mandar pra turma!");
    } catch (error) {
      toast(`link: ${link}`, false);
    }
    temp.remove();
  }

  function sendChat(text) {
    const clean = String(text || "").replace(/\s+/g, " ").trim().slice(0, 200);
    if (!clean) return;
    sendAction({ type: "chat", text: clean });
  }

  function evaluateSelection() {
    const state = ui.state;
    const game = state.game;
    const codes = state.you.hand.filter((code) => ui.selected.has(code));
    const combo = classifyCodes(codes);
    const verdict = { codes, combo, valid: false, message: EMPTY_HINT, tone: "" };
    if (codes.length === 0) return verdict;
    if (!combo) {
      verdict.message =
        codes.length === 5
          ? "5 CARTAS INVÁLIDAS — VALE SEQUÊNCIA, FLUSH, FULL HOUSE, QUADRA OU STRAIGHT FLUSH"
          : "ISSO NÃO É UM ARRANJO VÁLIDO (1, 2, 3 OU 5 CARTAS)";
      verdict.tone = "bad";
      return verdict;
    }
    if (game.mustInclude && !codes.includes(game.mustInclude)) {
      verdict.message = `${combo.label} — MAS A PRIMEIRA JOGADA TEM QUE LEVAR A VISÃO DOURADA (3♦)`;
      verdict.tone = "bad";
      return verdict;
    }
    const current = game.currentPlay ? classifyCodes(game.currentPlay.cards) : null;
    if (current && !beatsCombo(combo, current)) {
      verdict.message = `${combo.label} — NÃO MATA ${current.label}`;
      verdict.tone = "bad";
      return verdict;
    }
    verdict.valid = true;
    verdict.message = current ? `${combo.label} — MATA! MANDA VER` : `${combo.label} — PODE JOGAR`;
    verdict.tone = "ok";
    return verdict;
  }

  function syncSelectionClasses() {
    Array.from(els.hand.children).forEach((node) => {
      const on = ui.selected.has(node.dataset.code);
      node.classList.toggle("selected", on);
      node.setAttribute("aria-pressed", on ? "true" : "false");
    });
  }

  function toggleCard(code) {
    const state = ui.state;
    if (!state || !state.game) return;
    const yourTurn = state.status === "playing" && state.game.winner === null && state.game.yourTurn;
    if (!yourTurn) {
      if (state.status === "playing" && state.game.winner === null) toast("calma — ainda não é a sua vez");
      return;
    }
    if (ui.selected.has(code)) {
      ui.selected.delete(code);
    } else {
      if (ui.selected.size >= MAX_SELECTED) {
        toast("máximo de 5 cartas por arranjo", true);
        return;
      }
      ui.selected.add(code);
    }
    syncSelectionClasses();
    updateControls();
  }

  function clearSelection() {
    ui.selected.clear();
    syncSelectionClasses();
    updateControls();
  }

  function playSelected() {
    const state = ui.state;
    if (!state || !state.game) return;
    const verdict = evaluateSelection();
    if (!verdict.valid) {
      if (verdict.message) toast(verdict.message.toLowerCase(), true);
      return;
    }
    sendAction({ type: "play", cards: verdict.codes });
  }

  function passTurn() {
    const state = ui.state;
    if (!state || !state.game) return;
    if (!(state.game.yourTurn && state.game.currentPlay)) return;
    ui.selected.clear();
    syncSelectionClasses();
    updateControls();
    sendAction({ type: "pass" });
  }

  // ---------- render ----------
  function cardEl(code, context) {
    const rank = rankOf(code);
    const suit = suitOf(code);
    const isRed = suit === "♥" || suit === "♦";
    const card = el("button");
    card.type = "button";
    card.className = "card" + (isRed ? " red" : "") + (context === "pile" ? " pile" : "");
    card.dataset.code = code;
    card.appendChild(el("span", "c-rank", rank));
    card.appendChild(el("span", "c-suit", suit));
    card.appendChild(el("span", "c-big", suit));
    const nickname = NICKNAMES[code];
    if (nickname) {
      card.classList.add(code === "3♦" ? "is-vision" : "is-ronaldo");
      card.appendChild(el("span", "tag", nickname));
      card.title = `${rank} de ${SUIT_NAMES[suit]} — ${nickname}`;
    } else {
      card.title = `${rank} de ${SUIT_NAMES[suit]}`;
    }
    if (context === "hand") {
      card.setAttribute("aria-label", `${rank} de ${SUIT_NAMES[suit]}`);
      card.setAttribute("aria-pressed", "false");
    } else {
      card.tabIndex = -1;
      card.disabled = true;
      card.setAttribute("aria-hidden", "true");
    }
    return card;
  }

  function buildSeat(state, index) {
    const seat = state.seats[index];
    const game = state.game;
    if (!seat || !seat.name) return el("div", "seat", "");
    const isTurn = Boolean(game && game.winner === null && game.turn === index);
    const hasPassed = Boolean(game && game.winner === null && (game.passed || []).includes(index));
    const node = el("div", "seat" + (isTurn ? " active" : "") + (hasPassed && !isTurn ? " passed" : ""));
    node.dataset.seat = String(index);

    const fan = el("div", "mini-fan");
    const count = seat.cardsLeft || 0;
    const shown = Math.min(count, 13);
    const spread = shown > 1 ? Math.min(17, 118 / shown) : 0;
    const mid = (shown - 1) / 2;
    for (let i = 0; i < shown; i += 1) {
      const back = el("span");
      const rel = i - mid;
      back.style.setProperty("--dx", (rel * spread).toFixed(1));
      back.style.setProperty("--rot", (rel * (shown > 7 ? 2.4 : 4)).toFixed(1));
      fan.appendChild(back);
    }
    node.appendChild(fan);
    node.appendChild(el("div", "seat-name", seat.name));

    const tags = el("div", "seat-tags");
    if (seat.isBot) tags.appendChild(el("span", "seat-tag cpu", "CPU"));
    else if (!seat.connected) tags.appendChild(el("span", "seat-tag off", "CAIU • CPU"));
    if (tags.childNodes.length) node.appendChild(tags);

    node.appendChild(el("div", "seat-count", `${count} ${count === 1 ? "carta" : "cartas"}`));
    return node;
  }

  function renderLobby(state) {
    const you = state.you.seat;
    els.lobbySeats.replaceChildren();
    for (let i = 0; i < 4; i += 1) {
      const seat = state.seats[i];
      const occupied = Boolean(seat && seat.name);
      const node = el("div", "lobby-seat" + (occupied ? "" : " empty"));
      if (!occupied) {
        node.textContent = `#${i + 1} — lugar vago`;
      } else {
        node.appendChild(el("span", "lseat-name", seat.name));
        const tags = el("span", "lseat-tags");
        if (i === you) tags.appendChild(el("span", "lseat-tag you", "VOCÊ"));
        if (i === state.hostSeat) tags.appendChild(el("span", "lseat-tag host", "ANFITRIÃO"));
        if (seat.isBot) tags.appendChild(el("span", "lseat-tag cpu", "CPU"));
        node.appendChild(tags);
      }
      els.lobbySeats.appendChild(node);
    }

    const isHost = state.hostSeat === you;
    els.lobbyActions.replaceChildren();
    const inviteBtn = el("button", "btn btn-red", "COPIAR LINK DE CONVITE");
    inviteBtn.dataset.action = "copy-invite";
    els.lobbyActions.appendChild(inviteBtn);
    if (isHost) {
      const humans = state.seats.filter((s) => s && s.name && !s.isBot).length;
      const startBtn = el(
        "button",
        "btn btn-yellow btn-big",
        humans >= 4 ? "COMEÇAR PARTIDA" : "COMEÇAR (COMPLETA COM CPU)"
      );
      startBtn.dataset.action = "start";
      const addBtn = el("button", "btn", "+ CPU");
      addBtn.dataset.action = "add-bot";
      const remBtn = el("button", "btn btn-ghost-dark", "− CPU");
      remBtn.dataset.action = "remove-bot";
      els.lobbyActions.append(startBtn, addBtn, remBtn);
      els.lobbyWait.textContent = "os lugares vazios viram CPU quando você começar.";
    } else {
      const host = state.hostSeat;
      els.lobbyWait.textContent =
        host !== null && host !== undefined
          ? `esperando ${seatName(state, host)} apertar o começar…`
          : "esperando alguém virar anfitrião…";
    }
  }

  function renderCenter(state) {
    const game = state.game;
    const cp = game.currentPlay;
    els.pile.replaceChildren();
    if (cp) {
      const total = cp.cards.length;
      cp.cards.forEach((code, i) => {
        const card = cardEl(code, "pile");
        card.style.setProperty("--rot", `${((i - (total - 1) / 2) * 4).toFixed(1)}deg`);
        els.pile.appendChild(card);
      });
      els.pileMeta.textContent = `${String(cp.label).toUpperCase()} • ${seatName(state, cp.owner)}`;
    } else {
      els.pile.appendChild(el("div", "pile-empty", "MESA LIMPA"));
      els.pileMeta.textContent = "";
    }

    els.mambaiaLine.textContent = game.mambaia ? `mambaia da mesa: ${game.mambaia}` : "";
    els.mambaiaLine.title = "mambaia é a menor carta que ainda não foi jogada";

    let note = "";
    let noteClass = "center-note";
    if (game.winner !== null && game.winner !== undefined) {
      note = `${seatName(state, game.winner)} bateu!`;
    } else if (game.mustInclude) {
      if (game.yourTurn) {
        note = "SUA VEZ: abre o jogo com a visão dourada (3♦)";
        noteClass += " destaque";
      } else {
        note = `esperando ${seatName(state, game.turn)} abrir o jogo com a visão dourada (3♦)…`;
      }
    } else if (!cp) {
      note = game.yourTurn
        ? "mesada limpa — é sua vez, lidera a próxima"
        : `${seatName(state, game.turn)} lidera a mesada…`;
      if (game.yourTurn) noteClass += " yourturn";
    } else if (game.yourTurn) {
      note = "é sua vez: mata ou passa";
      noteClass += " yourturn";
    } else {
      note = `esperando ${seatName(state, game.turn)}…`;
    }
    els.centerNote.className = noteClass;
    els.centerNote.textContent = note;
  }

  function layoutHand() {
    const hand = els.hand;
    if (!hand) return;
    const cards = Array.from(hand.querySelectorAll(".card"));
    const total = cards.length;
    cards.forEach((card) => {
      card.style.marginLeft = "";
    });
    if (total < 2) return;
    const style = getComputedStyle(hand);
    const gap = parseFloat(style.columnGap) || 6;
    const padLeft = parseFloat(style.paddingLeft) || 0;
    const padRight = parseFloat(style.paddingRight) || 0;
    const available = hand.clientWidth - padLeft - padRight;
    const cardWidth = cards[0].getBoundingClientRect().width;
    if (!cardWidth || available <= 0) return;
    const full = total * cardWidth + (total - 1) * gap;
    if (full <= available) return;
    const minStep = cardWidth * 0.64;
    const step = Math.max((available - cardWidth) / (total - 1), minStep);
    const shift = cardWidth + gap - step;
    if (shift <= 0.5) return;
    cards.forEach((card, index) => {
      if (index > 0) card.style.marginLeft = `${(-shift).toFixed(1)}px`;
    });
  }

  function renderHand(state) {
    const hand = state.you.hand || [];
    const handKey = hand.join(" ");
    if (handKey !== ui.lastHandKey) {
      ui.selected.clear();
      ui.lastHandKey = handKey;
      els.hand.replaceChildren();
      hand.forEach((code) => {
        const card = cardEl(code, "hand");
        card.addEventListener("click", () => toggleCard(code));
        els.hand.appendChild(card);
      });
    }
    syncSelectionClasses();
    layoutHand();
  }

  function updateControls() {
    const state = ui.state;
    if (!state || !state.game) return;
    const game = state.game;
    const yourTurn = state.status === "playing" && game.winner === null && Boolean(game.yourTurn);
    const verdict = evaluateSelection();
    if (yourTurn) {
      els.comboHint.textContent = verdict.message;
      els.comboHint.className = "combo-hint" + (verdict.tone ? " " + verdict.tone : "");
    } else {
      els.comboHint.textContent = game.winner !== null ? "fim de jogo" : EMPTY_HINT;
      els.comboHint.className = "combo-hint";
    }
    els.clearBtn.classList.toggle("hidden", ui.selected.size === 0 || !yourTurn);
    els.btnPlay.disabled = !(yourTurn && verdict.valid);
    els.btnPass.disabled = !(yourTurn && game.currentPlay !== null);
    els.turnChip.classList.toggle("hidden", !yourTurn);
    els.hand.classList.toggle("locked", !yourTurn);
    els.selfName.textContent = `VOCÊ — ${ui.name || seatName(state, state.you.seat)}`;
  }

  function renderTable(state) {
    const you = state.you.seat;
    els.seatLeft.replaceChildren(buildSeat(state, (you + 1) % 4));
    els.seatTop.replaceChildren(buildSeat(state, (you + 2) % 4));
    els.seatRight.replaceChildren(buildSeat(state, (you + 3) % 4));
    renderCenter(state);
    renderHand(state);
    updateControls();
  }

  function renderLog(state) {
    const log = (state.log || []).slice(-MAX_LOG_SENT);
    const key = log.map((entry) => `${entry.kind}|${entry.seat}|${entry.text}`).join("\n");
    if (key === ui.lastLogKey) return;
    const nearBottom = !ui.logReady || els.log.scrollHeight - els.log.scrollTop - els.log.clientHeight < 70;
    ui.lastLogKey = key;
    els.log.replaceChildren();
    log.forEach((entry) => {
      const row = el("div", "log-entry log-" + entry.kind);
      if (entry.kind === "chat") {
        const who = entry.name || seatName(state, entry.seat);
        row.appendChild(el("b", "", `${who}: `));
        row.appendChild(document.createTextNode(entry.text));
      } else {
        row.textContent = entry.text;
      }
      els.log.appendChild(row);
    });
    if (nearBottom) els.log.scrollTop = els.log.scrollHeight;
    ui.logReady = true;
  }

  function renderOverlay(state) {
    const game = state.game;
    const show = state.status === "finished" && Boolean(game) && game.winner !== null && game.winner !== undefined;
    els.overlay.classList.toggle("hidden", !show);
    if (!show) return;
    const winner = game.winner;
    const you = state.you.seat;
    const isHost = state.hostSeat === you;
    const card = els.overlayCard;
    card.replaceChildren();

    card.appendChild(el("p", "overlay-kicker", "FIM DE JOGO — A MESA CAIU"));
    const title = el("h2", "overlay-title", "PELUDINHOS!");
    title.id = "result-title";
    card.appendChild(title);
    card.appendChild(el("p", "overlay-winner", `${seatName(state, winner)} bateu!`));
    card.appendChild(el("p", "overlay-sub", "a mão ficou vazia primeiro — o resto que se vire na próxima"));

    const sorted = state.seats
      .filter((seat) => seat && seat.name)
      .slice()
      .sort((a, b) => a.cardsLeft - b.cardsLeft || a.index - b.index);
    const scores = el("ul", "overlay-scores");
    sorted.forEach((seat, place) => {
      const row = el("li", seat.index === winner ? "winner-row" : "");
      const label = `${place + 1}º — ${seat.name}${seat.index === you ? " (você)" : ""}`;
      const value = seat.index === winner ? "BATEU!" : `${seat.cardsLeft} ${seat.cardsLeft === 1 ? "carta" : "cartas"}`;
      row.appendChild(el("span", "score-name", label));
      row.appendChild(el("span", "", value));
      scores.appendChild(row);
    });
    card.appendChild(scores);

    const actions = el("div", "overlay-actions");
    if (isHost) {
      const again = el("button", "btn btn-yellow", "JOGAR DE NOVO");
      again.dataset.action = "restart";
      actions.appendChild(again);
    } else {
      const host = state.hostSeat;
      const waitText =
        host !== null && host !== undefined
          ? `esperando ${seatName(state, host)} chamar outra partida…`
          : "esperando alguém chamar outra partida…";
      card.appendChild(el("p", "overlay-wait", waitText));
    }
    const leave = el("button", "btn btn-ghost-dark", "SAIR DA MESA");
    leave.dataset.action = "leave";
    actions.appendChild(leave);
    card.appendChild(actions);
  }

  function render(state) {
    els.roomCode.textContent = state.code;
    els.lobbyCode.textContent = state.code;
    const statusLabels = { waiting: "MESA ABERTA", playing: "EM JOGO", finished: "ACABOU" };
    els.statusChip.textContent = statusLabels[state.status] || state.status;
    els.statusChip.className =
      "chip-status" + (state.status === "playing" ? " playing" : state.status === "finished" ? " finished" : "");
    const waiting = state.status === "waiting";
    els.lobby.classList.toggle("hidden", !waiting);
    els.tableArea.classList.toggle("hidden", waiting);
    if (waiting) renderLobby(state);
    else renderTable(state);
    renderLog(state);
    renderOverlay(state);
  }

  // ---------- init ----------
  function init() {
    els = {
      screenHome: document.getElementById("screen-home"),
      screenRoom: document.getElementById("screen-room"),
      inputName: document.getElementById("input-name"),
      inputCode: document.getElementById("input-code"),
      toast: document.getElementById("toast"),
      conn: document.getElementById("conn"),
      connLabel: document.getElementById("conn-label"),
      statusChip: document.getElementById("status-chip"),
      roomCode: document.getElementById("room-code"),
      lobby: document.getElementById("lobby"),
      lobbyCode: document.getElementById("lobby-code"),
      lobbySeats: document.getElementById("lobby-seats"),
      lobbyActions: document.getElementById("lobby-actions"),
      lobbyWait: document.getElementById("lobby-wait"),
      tableArea: document.getElementById("table-area"),
      seatTop: document.getElementById("seat-top"),
      seatLeft: document.getElementById("seat-left"),
      seatRight: document.getElementById("seat-right"),
      pile: document.getElementById("pile"),
      pileMeta: document.getElementById("pile-meta"),
      mambaiaLine: document.getElementById("mambaia-line"),
      centerNote: document.getElementById("center-note"),
      selfName: document.getElementById("self-name"),
      turnChip: document.getElementById("turn-chip"),
      comboHint: document.getElementById("combo-hint"),
      clearBtn: document.getElementById("clear-btn"),
      hand: document.getElementById("hand"),
      btnPlay: document.getElementById("btn-play"),
      btnPass: document.getElementById("btn-pass"),
      log: document.getElementById("log"),
      chatForm: document.getElementById("chat-form"),
      chatInput: document.getElementById("chat-input"),
      overlay: document.getElementById("result-overlay"),
      overlayCard: document.getElementById("overlay-card"),
    };

    ui.token = loadToken();
    const name = storedName();
    ui.name = name;
    els.inputName.value = name;

    const params = new URLSearchParams(location.search);
    const invite = (params.get("mesa") || params.get("sala") || "").toUpperCase().replace(/[^A-Z0-9]/g, "").slice(0, 6);
    if (invite && !getSessionCode()) {
      ui.invite = invite;
      els.inputCode.value = invite;
      if (!name) els.inputName.focus();
    }

    els.inputCode.addEventListener("input", () => {
      els.inputCode.value = els.inputCode.value.toUpperCase().replace(/[^A-Z0-9]/g, "").slice(0, 6);
    });
    els.inputName.addEventListener("keydown", (event) => {
      if (event.key === "Enter") {
        event.preventDefault();
        els.inputCode.focus();
      }
    });
    els.inputCode.addEventListener("keydown", (event) => {
      if (event.key === "Enter") {
        event.preventDefault();
        joinRoom();
      }
    });
    els.chatForm.addEventListener("submit", (event) => {
      event.preventDefault();
      const text = els.chatInput.value;
      if (!text.trim()) return;
      sendChat(text);
      els.chatInput.value = "";
    });
    window.addEventListener("resize", () => {
      if (ui.state && ui.screen === "room") layoutHand();
    });

    document.addEventListener("click", (event) => {
      const target = event.target.closest("[data-action]");
      if (!target || target.disabled) return;
      const action = target.dataset.action;
      switch (action) {
        case "solo":
          startSolo();
          break;
        case "create":
          createRoom();
          break;
        case "join":
          joinRoom();
          break;
        case "copy-code":
          copyCode();
          break;
        case "copy-invite":
          copyInvite();
          break;
        case "add-bot":
          sendAction({ type: "add_bot" });
          break;
        case "remove-bot":
          sendAction({ type: "remove_bot" });
          break;
        case "start":
          sendAction({ type: "start" });
          break;
        case "restart":
          sendAction({ type: "restart" });
          break;
        case "leave":
          leaveRoom();
          break;
        case "play":
          playSelected();
          break;
        case "pass":
          passTurn();
          break;
        case "clear-selection":
          clearSelection();
          break;
        case "quick-chat":
          sendChat(target.dataset.text || "");
          break;
        default:
          break;
      }
    });

    connect();
  }

  init();
})();
