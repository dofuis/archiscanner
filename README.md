# ArchiScanner

Windows desktop scanner that counts visible soul stones in the French Dofus Unity inventory or bank. You can review the results locally and optionally send them to an ongoing MetaMob quest. The interface is available in English and French.

## Run on Windows

Download the Windows `ArchiScanner.exe` asset from [GitHub Releases](https://github.com/dofuis/archiscanner/releases) and double-click it. The executable includes Python and its dependencies. It stores scans, overlay positions, and portrait downloads under `%LOCALAPPDATA%\ArchiScanner`. API keys are stored separately in Windows Credential Manager.

## Run from source

Install Python 3.12 for Windows, including the Python Launcher. In PowerShell, open the extracted ArchiScanner folder and run:

```powershell
py -m pip install -r requirements.txt
py app.py
```

You can double-click `run.bat` for later launches.

## Connect to MetaMob

On the welcome screen, open MetaMob and go to **Settings → API Key**. Generate or copy your key, paste it into ArchiScanner, and click **Connect and continue**. You can also connect with a key already saved in Windows Credential Manager or continue offline for local scanning.

Monster portraits load as you browse scan results and previews. The image cache is local and excluded from Git.

## First scan

1. Click **Position scan areas** on the setup screen or **Adjust areas** in the floating panel. Move each box by its center and resize from an edge or corner. Center the gold box on the editable search text and fit the green box around the complete visible grid. Click **Done** to save both areas and let clicks pass through.
2. Create a named scan with archimonsters, bosses or both and the quest steps you want. Open **Quest steps** to change the default selection. Click **Start scan**, and the app clicks the Dofus search field for you. Keep the grid and the search field visible. The scanner counts visible stones and stack quantities without scrolling.
3. Use the floating **Pause** button, open a saved session to resume, or change the scan selection. Returning to a previously scanned selection shows its checkpoint and offers to resume or start it again. Close the floating panel or click **Hide scanner** to pause and hide both boxes. Use **Show scanner** to bring them back. **Update** replaces rechecked monster counts, **Add** sums them, and **Discard earlier counts** starts the selection with an empty count.
4. Click a saved scan to see its archimonster and boss counts, resume scanning, or continue to MetaMob. Use **Delete scan** on that scan’s details page to remove it. A visible zero is a scanned result. An unscanned monster has no row.
5. Connect with your MetaMob API key and choose an ongoing quest by server and character name. Select any saved scans with results, including partial scans. Click any scan in the sync list to inspect its contents. The preview shows the **Current**, **Scanned**, and **After sending** counts and flags monsters missing from the selected quest. **Replace counts** sets MetaMob to the scanned total, including zero. **Add to stock** adds that total to the current MetaMob counts. Set the number of parallel quests on MetaMob.

Session progress and overlay positions are stored in `data/state.json`. Reopening the app requires clicking **Resume** before it starts typing. The MetaMob key is stored with Windows Credential Manager. An interrupted sync can retry the same final quantities from the preview.

The included icon templates were verified against the supplied inventory screenshots. Other Dofus themes, stone variants, UI scales and bank layouts need live verification.

## Support link

The **Support** button opens [ArchiScanner on Ko-fi](https://ko-fi.com/nix818) in your browser.

## Build the Windows executable

Run `build-windows.bat` on 64-bit Windows with Python 3.12. It installs the build dependencies in `.venv` and creates `dist/ArchiScanner.exe`. The build includes app assets and excludes local state and cached portraits.
