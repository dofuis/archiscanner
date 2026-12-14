# Dorganizer

Dorganizer is an all-in-one Windows companion for Dofus: switch seamlessly between Dofus clients and browser tabs, open saved pages with global shortcuts, scan soul stones in the French Dofus Unity interface, and sync or Fast Farm directly to MetaMob. The interface is available in French and English.

**[Download latest release](https://github.com/dofuis/archiscanner/releases/latest) · [Complete user guide](docs/user-guide.en.md) · [Install the browser extension](docs/user-guide.en.md#install-the-browser-extension) · [Français](README.md)**

## Main features

| Feature | What it does |
| --- | --- |
| **Switcher** | Cycle cleanly between Dofus Unity/Retro clients and selected Chrome/Edge tabs, or bind direct per-tab shortcuts and use the radial wheel. |
| **Browser page shortcuts** | Save URLs with global hotkeys to jump straight to an open tab or open the page if it is closed. |
| **Soul stone scanner** | Automatically searches monsters in your Dofus inventory or bank, counts visible stones and quantities, and lets you review before sending. |
| **MetaMob sync** | Compares scanned counts to an active MetaMob quest and lets you replace or add to your stock with a full preview. |
| **Fast Farm** | Hover over a captured soul stone after combat, press one shortcut, verify the OCR match, and add the capture immediately to MetaMob. |

## Download and run on Windows

1. Download `Dorganizer-v1.2.2-Windows-x64.zip` from the [latest release](https://github.com/dofuis/archiscanner/releases/latest) and extract all files into a permanent folder (keeping `Dorganizer.exe`, `_internal/`, and `browser-extension/` together).
2. Double-click `Dorganizer.exe`. On **Welcome**, connect your MetaMob API key or choose **Continue offline** to use Switcher and offline scanning right away.
3. To use browser tabs and page shortcuts, [install the included `browser-extension/`](docs/user-guide.en.md#install-the-browser-extension) once in Chrome or Edge.

## How soul stone scanning works

1. Click **Position scan areas** (or **Adjust areas** in the floating panel). Place the gold frame over the Dofus search field and fit the green frame around the visible inventory/bank grid, then click **Done**.

   ![GIF showing how to position the scan frames in Dofus](assets/guides/position-boxes.gif)

2. Create a scan, pick archimonsters, bosses, or both, choose the quest steps, and click **Start scan**. Keep the search field and grid visible while Dorganizer searches and counts each stone.

   ![GIF showing the saved scan areas and the scan screen](assets/guides/save-areas.gif)

See the [complete user guide](docs/user-guide.en.md) for Switcher cycling, per-tab shortcuts, Fast Farm, and MetaMob sync details.

## Run from source

Install Python 3.12 for Windows, including the Python Launcher. In PowerShell, open the repository folder and run:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

For scanning and Fast Farm, install 64-bit Tesseract OCR before preparing its French model:

```powershell
powershell -ExecutionPolicy Bypass -File .\prepare-tesseract.ps1
```

Double-click **Run Dorganizer Source.vbs**, or run `.\.venv\Scripts\python.exe app.py`.

## Build from source

`build-windows.bat` builds `dist/Dorganizer/Dorganizer.exe` and stages `browser-extension` beside it. It requires 64-bit Windows, Python 3.12, and 64-bit Tesseract OCR installed.

## Support & third-party notices

- **Support**: [Support Dorganizer on Ko-fi](https://ko-fi.com/nix818) (also accessible from the **Support** button in the app).
- **Third-party notices**: See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for Tesseract OCR and bundled/adapted Dosoft (by LuframeCode, Apache License 2.0) notices.

## Disclaimer

Dorganizer is an independent, unofficial tool and is not affiliated with Ankama or MetaMob. Use it in accordance with the applicable game and service rules.
