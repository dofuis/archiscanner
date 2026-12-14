# Dorganizer

Dorganizer is a Windows tool for switching between Dofus clients and browser tabs, scanning soul stones in the French Dofus Unity interface, and syncing captures to MetaMob.

**[Complete user guide](docs/user-guide.en.md) · [Install the browser extension](docs/user-guide.en.md#install-the-browser-extension) · [Français](README.md)**

## Start with the feature you need

| Feature | What to open |
| --- | --- |
| Switch between Dofus clients and open tabs | **Switcher**. Check the clients and tabs you want to cycle through. Use the blue button to assign a direct shortcut to an open tab. |
| Open or find a saved website | **Browser page shortcuts**. Save the URL and its own global key combination. |
| Count your soul stones | **Position scan areas → Create scan → Start scan**. Review the results before sending them anywhere. |
| Send scan results to a quest | **Continue to MetaMob → Preview changes → Send to MetaMob**. |
| Record a capture immediately | **Fast Farm**. Set a destination quest and a shortcut, then use it while hovering a stone. |

Install the extension once in each Chrome or Edge profile where you plan to use browser tabs. The guide explains automatic pairing, manual pairing, updates, and a test you can run after installation.

## Run from source

Install Python 3.12 for Windows, including the Python Launcher. In PowerShell, open the source checkout and run:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

For scanning and Fast Farm, install 64-bit Tesseract OCR before preparing its French model:

```powershell
powershell -ExecutionPolicy Bypass -File .\prepare-tesseract.ps1
```

Double-click **Run Dorganizer Source.vbs**, or run **.\.venv\Scripts\python.exe app.py**. The [guide](docs/user-guide.en.md) walks through the welcome screen and each feature. Use **English / Français** on the main window to change its language.

## Build from source

**build-windows.bat** builds **dist/Dorganizer.exe** and stages the **browser-extension** beside it. It requires 64-bit Windows, Python 3.12, and an installed 64-bit Tesseract OCR. This repository branch publishes the source and guides.

## Credits

Dorganizer builds on [ArchiScanner](https://github.com/dofuis/archiscanner) and [Dosoft by LuframeCode](https://github.com/LuframeCode/dosoft). See [third-party notices](THIRD_PARTY_NOTICES.md). **Support upstream** links to the original ArchiScanner project’s Ko-fi.

Dorganizer is an independent tool. Use it in accordance with the applicable game and service rules.
