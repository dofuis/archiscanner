const status = document.getElementById("status");
const manualPairing = document.getElementById("manual-pairing");
const codeInput = document.getElementById("code");
const saveButton = document.getElementById("save");
let automaticallyPaired = false;

if (typeof chrome === "undefined" || !chrome.storage?.local) {
  status.textContent = "Open these options from the installed extension in edge://extensions or chrome://extensions. The file opened from the folder cannot connect to browser storage.";
  manualPairing.hidden = true;
} else {
  async function syncPairing() {
    try {
      const response = await fetch(chrome.runtime.getURL("pairing-code.json"), { cache: "no-store" });
      if (response.ok) {
        const config = await response.json();
        if (typeof config.pairing_code === "string" && config.pairing_code) {
          await chrome.storage.local.set({ pairingCode: config.pairing_code });
          automaticallyPaired = true;
          manualPairing.hidden = true;
          status.textContent = "Connected automatically to Dorganizer. Keep Dorganizer open to use page shortcuts.";
          return;
        }
      }
    } catch (_) { }

    const { pairingCode } = await chrome.storage.local.get("pairingCode");
    if (pairingCode) {
      manualPairing.hidden = true;
      status.textContent = "Paired with Dorganizer. Keep the app open to use page shortcuts.";
    } else {
      status.textContent = "Waiting for Dorganizer to connect automatically. Open the app and leave it running.";
      manualPairing.hidden = false;
    }
  }

  void syncPairing();
  const pairingCheck = setInterval(() => {
    if (!automaticallyPaired) void syncPairing();
  }, 2000);

  saveButton.addEventListener("click", async () => {
    const pairingCode = codeInput.value.trim();
    try {
      await chrome.storage.local.set({ pairingCode });
      status.textContent = pairingCode ? "Paired with Dorganizer. Keep the app open to use page shortcuts." : "Pairing code cleared.";
      if (pairingCode) manualPairing.hidden = true;
    } catch (_) {
      status.textContent = "Could not save the code. Reload the extension and try again.";
    }
  });
}
