# ArchiScanner

ArchiScanner is a Windows app that counts visible soul stones in the French Dofus Unity inventory or bank, then lets you review and sync those counts with a MetaMob quest. It automates monster searches so you do not have to count every stone by hand. The interface is available in French and English, with French as the default for new installations.

**[Download the latest release](https://github.com/dofuis/archiscanner/releases/latest) · [Français](README.md)**

## What the app does

- Runs a Dofus search for each selected archimonster, boss, and quest step.
- Counts soul stones and displayed stack quantities in the visible grid without scrolling the inventory.
- Saves scans so you can resume, review, or correct them.
- Compares scanned counts with a MetaMob quest, flags monsters missing from the quest, and shows a preview before sending.
- Lets you replace MetaMob stock with the scanned total (including zeroes) or add that total to the current stock.
- Fast Farm reads the name on a hovered soul stone, asks how many you captured, and adds that count to your last selected MetaMob quest.

If your actual inventory no longer matches MetaMob, rescan your stones and replace the quest quantities from the reviewed results instead of manually re-entering every archimonster.

## Download and run on Windows

Download `ArchiScanner.exe` from the [latest releases](https://github.com/dofuis/archiscanner/releases/latest), then double-click it. The executable includes Python, its dependencies, and Fast Farm's OCR engine. Scans, overlay positions, and downloaded portraits are stored under `%LOCALAPPDATA%\ArchiScanner`. The API key is stored separately in Windows Credential Manager.

### Run from source

Install Python 3.12 for Windows, including the Python Launcher. In PowerShell, open the ArchiScanner folder and run:

```powershell
py -m pip install -r requirements.txt
powershell -ExecutionPolicy Bypass -File prepare-tesseract.ps1
py app.py
```

You can also double-click `run.bat` for later launches.

## Connect to MetaMob

On the welcome screen, open MetaMob and go to **Settings → API Key**. Generate or copy your key and paste it into ArchiScanner. After connecting, the app loads your active MetaMob quests and reveals the server and quest choices. It refreshes quests every five minutes while the MetaMob screen is open; you can also refresh manually. You can use a key already saved in Windows Credential Manager or scan offline without a MetaMob account.

## First scan

1. Click **Position scan areas** on the setup screen or **Adjust areas** in the floating panel. Move each frame by its center and resize it from an edge or corner. Place the gold frame over the editable search field and fit the green frame around the complete visible grid. Click **Done** to save both areas.

   ![GIF showing how to position the scan frames in Dofus](assets/guides/position-boxes.gif)

2. Create a named scan with archimonsters, bosses, or both, then choose the quest steps. Click **Start scan**. A three-second countdown gives you time to switch to Dofus; you can pause/resume or adjust scan speed with **− / +** in the mini-window, from 0.8× to 1.2× normal speed. The app then clicks the Dofus search field and counts visible stones and their quantities. Keep the field and grid visible; the scan does not scroll the inventory.

   ![GIF showing the saved scan areas and the scan screen](assets/guides/save-areas.gif)
3. Pause from the floating panel, resume a saved session, or change the selection. **Update** replaces rechecked counts, **Add** sums them, and **Discard earlier counts** starts with an empty count.
4. Open a saved scan to see its archimonster and boss counts, resume it, or continue to MetaMob. A visible zero is a scanned result; an unscanned monster has no row.
5. Connect your API key, choose an ongoing quest by server and character, and select scans to send, including partial scans. The preview shows **Current**, **Scanned**, and **After sending** counts and flags monsters missing from the quest. **Replace counts** replaces MetaMob stock with the scanned total, including zero. **Add to stock** adds the scanned total to current counts.

Session progress and overlay positions are stored in `data/state.json`. After reopening the app, click **Resume** to continue. The MetaMob key is stored with Windows Credential Manager. If a sync is interrupted, the preview lets you retry with the same final quantities.

## Fast Farm

Open **Fast Farm** on the setup screen, record a shortcut using Ctrl, Alt, or Windows, and save it. Then choose a MetaMob quest on the sync screen; Fast Farm remembers the most recently selected quest as its destination. After combat, hover over the soul stone and press the shortcut. Fast Farm reads text locally from an area around the cursor, then opens a small borderless popup where you can check or correct the detected monster and enter how many stones you captured. It adds that quantity directly to the selected MetaMob quest. Fast Farm keeps an in-app history. Screenshots stay on your PC and are not sent to MetaMob.

The included icon templates were verified against the supplied inventory screenshots. Other Dofus themes, stone variants, UI scales, and bank layouts need live verification.

## Coming next

The next update will focus on scanning archimonsters and bosses in additional Dofus languages.

## Support

The **Support** button opens [ArchiScanner on Ko-fi](https://ko-fi.com/nix818).

## Build the Windows executable

Run `build-windows.bat` on 64-bit Windows with Python 3.12. It installs build dependencies in `.venv`, downloads Tesseract OCR and its French model into `build/`, then creates `dist/ArchiScanner.exe`. Tesseract is bundled in the executable for Fast Farm; local data and portrait cache remain excluded. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for OCR licenses.

## Disclaimer

- This project is an independent, unofficial tool and is not affiliated with Ankama or Metamob.
- You are responsible for how you use automation/scanning features and for complying with game/platform rules.
- Use at your own risk. The maintainers are not responsible for account, data, or service issues.
