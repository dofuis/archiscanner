const BRIDGE = "http://127.0.0.1:47651/poll";
const RESULT = "http://127.0.0.1:47651/result";
let pollLoopStarted = false;

function normalizedPage(value) {
    try {
      const parsed = new URL(value);
      const hostname = parsed.hostname.toLowerCase().replace(/^www\./, "");
      const pathname = decodeURIComponent(parsed.pathname).replace(/\/+$/, "") || "/";
      return { site: `${hostname}${parsed.port ? `:${parsed.port}` : ""}`, path: pathname };
    } catch (_) {
      return null;
    }
}

function isSamePageOrSubpage(saved, candidate) {
  if (!saved || !candidate || saved.site !== candidate.site) return false;
  if (candidate.path === saved.path) return true;
  return saved.path !== "/" && candidate.path.startsWith(`${saved.path}/`);
}

async function findMatchingTab(url) {
  const target = normalizedPage(url);
  if (!target) return null;
  const tabs = await chrome.tabs.query({});
  return tabs
    .filter(tab => tab.url && isSamePageOrSubpage(target, normalizedPage(tab.url)))
    .sort((left, right) => (right.lastAccessed || 0) - (left.lastAccessed || 0))[0] || null;
}

async function report(pairingCode, result) {
  await fetch(`${RESULT}?code=${encodeURIComponent(pairingCode)}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(result),
    cache: "no-store"
  });
}

async function getPairingCode(savedCode) {
  try {
    const response = await fetch(chrome.runtime.getURL("pairing-code.json"), { cache: "no-store" });
    if (response.ok) {
      const config = await response.json();
      if (typeof config.pairing_code === "string" && config.pairing_code) {
        if (config.pairing_code !== savedCode) {
          await chrome.storage.local.set({ pairingCode: config.pairing_code });
        }
        return config.pairing_code;
      }
    }
  } catch (_) { }
  return savedCode || "";
}

async function handleCommand(command, pairingCode, clientId) {
  if (command.kind === "search") {
    let target = null;
    try { target = await findMatchingTab(command.url); } catch (_) { }
    const result = { kind: "search", sequence: command.sequence, client_id: clientId,
      found: Boolean(target) };
    if (target) {
      result.tab_id = target.id;
      result.window_id = target.windowId;
      result.last_accessed = target.lastAccessed || Date.now();
      try { result.window_state = (await chrome.windows.get(target.windowId)).state; } catch (_) { }
    }
    await report(pairingCode, result);
    return;
  }

  if (command.kind === "list_tabs") {
    let tabs = [];
    let focusedWindowId = null;
    try {
      const windows = await chrome.windows.getAll({ windowTypes: ["normal"], populate: true });
      try { focusedWindowId = (await chrome.windows.getLastFocused()).id; } catch (_) { }
      // Edge can enumerate a background window whose ID it refuses to open.
      const confirmed = await Promise.all(windows.map(async window => {
        try {
          await chrome.windows.get(window.id);
          return window;
        } catch (_) {
          return null;
        }
      }));
      tabs = confirmed.filter(Boolean).flatMap(window => (window.tabs || [])
        .filter(tab => tab.id !== undefined && tab.url)
        .map(tab => ({
            id: tab.id,
            window_id: window.id,
            index: tab.index,
            title: tab.title || tab.url,
            url: tab.url,
            active: Boolean(tab.active),
            window_focused: window.id === focusedWindowId,
            window_state: window.state || "normal"
        })));
    } catch (_) { }
    const { browserFocusAt = 0 } = await chrome.storage.local.get("browserFocusAt");
    const browser = /Edg\//.test(navigator.userAgent) ? "Edge" : "Chrome";
    await report(pairingCode, {
      kind: "tabs", sequence: command.sequence, client_id: clientId,
      browser, focus_at: browserFocusAt, tabs
    });
    return;
  }

  if (command.kind === "focus_url" && command.target_client === clientId) {
    let focused = false;
    try {
      let target = null;
      if (Number.isInteger(command.tab_id)) {
        try { target = await chrome.tabs.get(command.tab_id); } catch (_) { }
      }
      if (!target?.url || !isSamePageOrSubpage(normalizedPage(command.url), normalizedPage(target.url))) {
        target = await findMatchingTab(command.url);
      }
      if (target) {
        await chrome.windows.update(target.windowId, { focused: true });
        await chrome.tabs.update(target.id, { active: true });
      } else {
        target = await chrome.tabs.create({ url: command.url, active: true });
        if (target?.windowId !== undefined) {
          await chrome.windows.update(target.windowId, { focused: true });
        }
      }
      focused = Boolean(target);
    } catch (_) { }
    await report(pairingCode, {
      kind: "focus_url", sequence: command.sequence, client_id: clientId, focused
    });
    return;
  }

  if (command.kind === "select_tab" && command.target_client === clientId) {
    let title;
    let activated = false;
    try {
      const tab = await chrome.tabs.update(command.tab_id, { active: true });
      activated = true;
      title = tab.title;
    } catch (_) { }
    await report(pairingCode, { kind: "activate", sequence: command.sequence, activated, title,
      failed_at: activated ? null : "activate-tab" });
    return;
  }

  if (command.kind === "activate" && command.target_client === clientId) {
    let activated = false;
    let failedAt = "get-tab";
    try {
      const tab = await chrome.tabs.get(command.tab_id);
      failedAt = "get-window";
      const window = await chrome.windows.get(tab.windowId);
      if (window.state === "minimized") {
        failedAt = "restore-window";
        await chrome.windows.update(window.id, { state: "normal" });
      }
      failedAt = "activate-tab";
      await chrome.tabs.update(tab.id, { active: true });
      failedAt = "focus-window";
      await chrome.windows.update(window.id, { focused: true });
      activated = true;
    } catch (_) { }
    await report(pairingCode, { kind: "activate", sequence: command.sequence, activated,
      failed_at: activated ? null : failedAt });
  }
}

async function poll() {
  const saved = await chrome.storage.local.get([
    "pairingCode", "bridgeEpoch", "lastSequence", "clientId"
  ]);
  const pairingCode = await getPairingCode(saved.pairingCode);
  if (!pairingCode) {
    setTimeout(poll, 2000);
    return;
  }
  const clientId = saved.clientId || crypto.randomUUID();
  if (!saved.clientId) await chrome.storage.local.set({ clientId });
  try {
    const query = new URLSearchParams({
      code: pairingCode,
      client_id: clientId,
      epoch: saved.bridgeEpoch || "",
      after: String(saved.lastSequence || 0)
    });
    const response = await fetch(`${BRIDGE}?${query}`, {
      cache: "no-store",
      signal: AbortSignal.timeout(22000)
    });
    if (response.ok) {
      const result = await response.json();
      let sequence = result.epoch === saved.bridgeEpoch ? (saved.lastSequence || 0) : 0;
      const commands = result.commands || [];
      const latestTabSelection = commands.findLast(command =>
        command.kind === "select_tab" && command.target_client === clientId);
      for (const command of commands) {
        if (command.sequence <= sequence) continue;
        if (command.kind !== "select_tab" || command === latestTabSelection) {
          await handleCommand(command, pairingCode, clientId);
        }
        sequence = command.sequence;
      }
      await chrome.storage.local.set({ bridgeEpoch: result.epoch, lastSequence: sequence });
    }
  } catch (_) {
    // Dorganizer may be closed. Retry quietly when it is open again.
    setTimeout(poll, 2000);
    return;
  }
  setTimeout(poll, 150);
}

function startPolling() {
  if (pollLoopStarted) return;
  pollLoopStarted = true;
  void poll();
}

chrome.runtime.onInstalled.addListener(() => {
  chrome.alarms.create("archiscanner-poll", { periodInMinutes: 0.5 });
  startPolling();
});
chrome.runtime.onStartup.addListener(startPolling);
chrome.alarms.onAlarm.addListener(alarm => {
  if (alarm.name === "archiscanner-poll") startPolling();
});
chrome.windows.onFocusChanged.addListener(windowId => {
  if (windowId !== chrome.windows.WINDOW_ID_NONE) {
    void chrome.storage.local.set({ browserFocusAt: Date.now() });
  }
});
startPolling();
