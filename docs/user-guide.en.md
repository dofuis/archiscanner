# Dorganizer user guide

Use this guide with the English interface. The language menu beside the main window's toolbar switches it between **English** and **Français**. The switcher has its own language setting.

## Start here

| What you want to do | Where to start |
| --- | --- |
| Switch between Dofus clients | Open **Switcher**. No browser extension or MetaMob key is needed for Dofus-only switching. |
| Switch between Dofus and browser tabs | [Install the extension](#install-the-browser-extension), then open [Switcher](#switch-between-dofus-and-browser-tabs). |
| Jump to a saved website from any app | Install the extension, then configure [Browser page shortcuts](#save-a-website-shortcut). |
| Count the soul stones in your inventory or bank | [Set up your first scan](#scan-your-soul-stones). |
| Send reviewed scan counts to a quest | Open [MetaMob sync](#sync-scan-results-to-metamob). |
| Record a few stones right after a fight | Use [Fast Farm](#record-captures-with-fast-farm). |

### Start Dorganizer on Windows

- **If you have a Windows package**, extract the whole archive to a permanent folder. Keep **Dorganizer.exe** and the **browser-extension** folder together. Double-click the executable. For a source-only download, use the next step.
- **If you have the source checkout**, follow [the source setup in the README](../README.en.md#run-from-source). Once the local Python environment is ready, double-click **Run Dorganizer Source.vbs**.
- On **Welcome**, choose **Connect and continue** to validate a MetaMob API key, or **Continue offline** to scan or switch windows without MetaMob. **Open MetaMob key instructions** takes you to the service's instructions. You can connect later.
- Windows may ask for permission when you open **Switcher**. The main app and switcher are separate windows. Keep the main app open or minimized when you want browser shortcuts or browser tabs in the cycle.

### Main-window toolbar

| Control | What it does |
| --- | --- |
| **Switcher** | Opens the Dofus and browser window switcher. |
| **■ Stop** beside Switcher | Requests that the switcher launched by the main app stop. If its tray icon remains, right-click it and choose **Quit**. |
| **Show scanner / Hide scanner** | Shows or hides the gold and green frames and the floating scan controls. Changing visibility pauses an active scan. |
| **English / Français** | Changes the main app's interface language. |
| **Support upstream** | Opens the original ArchiScanner project's Ko-fi. |

## Install the browser extension

Do this once per browser profile you plan to use. If you use both Chrome and Edge, repeat the steps in each.

1. Open Dorganizer. On the home screen, expand **Browser page shortcuts** and click **Open extension folder**. Leave that Explorer window available so you can recognize the folder.
2. In your browser's address bar, enter **chrome://extensions** for Chrome or **edge://extensions** for Edge. Press Enter.
3. Turn on **Developer mode**, then click **Load unpacked**.
4. Select the **browser-extension** folder itself. It is the folder containing **manifest.json**. Click **Select Folder**. Leave the **Dorganizer Page Switcher** card enabled. Keep the folder in place after installation.
5. Keep Dorganizer open. When Dorganizer can write its local pairing file into the same installed extension folder, pairing is automatic. To check, open **Details → Extension options** on the extension card. Open options through the browser's extension page.
6. For manual pairing, copy the **local pairing code** shown in **Browser page shortcuts** in Dorganizer. In **Extension options**, expand **Manual pairing fallback**, paste it into **Pairing code**, and click **Pair with Dorganizer**. Use the local pairing code for this step. The MetaMob API key belongs in Dorganizer's MetaMob connection fields.

**Test the connection.** Open a regular web tab, then open **Switcher**. The **Active browser tabs** list should show tabs from your most recently used connected browser. If it is empty, bring Chrome or Edge forward once, wait a few seconds, and check again.

**Updating an existing copy.** If the extension folder stayed in the same place, use **Reload** on its card on the browser's extensions page after replacing its files. If you moved the folder, load the new location using **Load unpacked**.

Official browser instructions: [Chrome](https://developer.chrome.com/docs/extensions/get-started/tutorial/hello-world) · [Microsoft Edge](https://learn.microsoft.com/en-us/microsoft-edge/extensions-chromium/getting-started/extension-sideloading)

## Save a website shortcut

Use a **saved page shortcut** when you want to reach a website even after its tab has been closed. Use a [per-tab shortcut](#browser-tab-controls) when you want a particular open tab, including one of several tabs with the same website.

1. In the main window, expand **Browser page shortcuts** and select **＋ Add page and shortcut**.
2. Paste the full address, starting with **https://** or **http://**.
3. Click the shortcut field. Press **Ctrl**, **Alt**, or the **Windows** key with a letter, number, function key, or supported navigation key. You can add **Shift** to one of these modifiers.
4. Click **Save** and check the status message. Go to another app and press the shortcut. Each saved page needs its own shortcut. Use **×** to remove the saved row and its shortcut.

The app checks connected browser profiles for a matching page. It ignores protocol, a leading **www**, query strings, fragments, and a final slash. It can also match a subpage of a saved non-root path. Among matches it prefers the most recently used tab. If the connected extensions confirm there is no match, the page opens in your default browser. If the browser cannot confirm the search, the app reports the problem and avoids opening a duplicate.

## Switch between Dofus and browser tabs

1. Open Dofus and the regular browser tabs you want to use.
2. Click **Switcher** in the main window. Use **Unity** or **Rétro** to match the game you are playing.
3. Check the Dofus clients and browser tabs you want in the cycle. Newly discovered browser tabs start unchecked. Checking or unchecking a row changes the cycle immediately.
4. Press **Tab** for the previous entry or **²** for the next entry on the default French AZERTY layout. If your keyboard has no **²** key, click the blue button beside **Next** and bind a key you can press. The active Dofus clients come first in their configured order, followed by selected browser tabs. The cycle wraps at both ends.
5. After a successful switch, the switcher hides to the tray. Press **F10** or use the tray icon to bring it back.

### Browser tab controls

| Control | What it does |
| --- | --- |
| Checkbox | Includes or excludes that tab from **Previous / Next**. |
| Blue shortcut button, initially **None** | Click it, then press a key with at least one of **Ctrl**, **Alt**, or **Shift**. The combination appears on the button when saved. Use it to go directly to that exact open tab, even if the checkbox is off. Press **Esc** to cancel capture. |
| Red **×** | Clears that tab's direct shortcut. The tab can still be in the cycle. |
| Green **↗** | Activates that open tab once. |
| Highlight around a row | Shows the active tab in the browser window reported by the extension. |

### Dofus client controls

| Control | What it does |
| --- | --- |
| Checkbox by the character | Includes or excludes that client from the active group. The **ALL / Team 1 / Team 2** filter still applies. |
| Number dropdown | Places a client at an exact position in the active order. |
| **▲ / ▼** | Moves the client one position earlier or later. |
| **T1 / T2** | Moves the client between teams. |
| **☆ / 🌟** | Marks that client as the leader targeted by the **Leader** shortcut. |
| Red **✖** | Immediately closes that Dofus client. Use it after you have finished with that client. |
| Class dropdown | Appears in Retro mode and sets the displayed class for that character. |

### Switcher window controls

| Control | What it does |
| --- | --- |
| **Shortcuts ON / OFF** | Enables or disables the switcher's global shortcuts. |
| **OFF** | Quits the switcher. |
| **Tuto / Tutorial** | Opens a tutorial confirmation. This checkout has no video URL configured. |
| **ALL / Team 1 / Team 2** | Chooses which active Dofus clients participate. Browser-tab checkboxes stay independent of the team filter. |
| **Unity / Rétro** | Selects which game windows to detect. |
| **Auto-Focus** in Retro | Enables Retro event-based automatic focus when a supported notification is detected. |
| **Volume** | Changes the radial menu's sound volume. |
| **Reset Settings** | Asks for confirmation before restoring switcher defaults, including shortcuts and tab settings. |
| **Close Team** | Closes active clients in the current group. |
| **Refresh** | Rescans Dofus windows. Browser tabs already refresh in the background. |
| **Sort Taskbar** | Briefly hides and shows the active Dofus windows again in their configured order. |
| **Tooltips** | Shows or hides explanatory bubbles when you hover. |
| **Debug log** | Opens the current local switcher log. |
| **Hide UI**, window close button | Hides the switcher while it continues running in the notification area. |
| Tray menu | **Show/Hide**, **Sort Taskbar**, **Refresh**, and **Quit** work from the tray. |

The six keyboard rows have a blue button to capture a new binding and a red **×** to clear it. Defaults for fresh settings are **Previous = Tab**, **Next = ²**, **Leader = F1**, **Show UI = F10**, **Refresh = F5**, and **Leave = F12**.

### Settings and advanced shortcuts

- Open **Settings** to enable the **Radial focus wheel**, change or clear its shortcut, choose **French / English / Portuguese**, set **French AZERTY / US QWERTY**, or choose the notification listener version. Changing the notification engine prompts a restart. **Close** dismisses settings. Hold the configured radial shortcut, point at a displayed client, and release to focus it. The default is **Alt + left click**.
- Click the **gear beside Active Accounts** to open **Advanced Bind Manager**. **Cycle** assigns shortcuts by position in the combined cycle. **Bind** targets an active Dofus character by name. **Global Prefix** applies its selected modifier to the assigned keys. Click a blue row button to set its key, **✖** to clear it, then **Save shortcuts** to apply the changes. The default cycle bindings are **Ctrl+F1** through **Ctrl+F8**.

## Scan your soul stones

1. Open your inventory or bank in the French Dofus Unity client. Keep the editable search field and the inventory grid visible.
2. Select **Position scan areas**. Drag the gold frame over the search field. Fit the green frame around the complete visible grid with its edges or corners. Select **Done** to save. [Watch the frame positioning demonstration](../assets/guides/position-boxes.gif).
3. Enter a **Scan name**. Check **Archimonsters**, **Bosses**, or both. Open **Quest steps** and select the steps you want. **Clear steps** removes the step selection, and **All steps** selects every step. Click **Create scan**.
4. Click **Start scan** and return to Dofus during the three-second countdown. The app enters each selected monster name and counts visible stones and quantity stacks. Keep both regions unobstructed. The scanner counts the visible area without scrolling.
5. Use **Pause** whenever you need to move the game, change the layout, or take control. Use **Resume** to continue from the saved position. When asked, choose **Resume** or **Start over** for that selection.

### Scan buttons and results

| Control | What it does |
| --- | --- |
| Floating **Adjust areas / Done** | Pauses and shows draggable frames, then saves their positions. |
| Floating **Pause / Resume** and **− / +** | Controls the running scan and adjusts speed between **0.8× and 1.2×**. |
| Floating **Open app** | Pauses and brings the main app forward. |
| **Change monster selection** | Opens a selection dialog. Choose types and steps, then **Apply selection** or **Cancel**. When a results mode is requested, **Update** replaces rechecked counts, **Add** sums them, and **Discard earlier counts** clears prior results in the session. |
| **Review results** | Opens the counts. A displayed zero is a checked result. An unscanned monster has no result row. |
| **Continue to MetaMob** | Opens the sync screen so you can review what to send. |
| **Back to sessions / Saved scans** | Returns to the list. Open a saved row to review its counts. |
| **Resume / scan controls** | Returns from the results screen to that scan's controls. |
| **Delete scan** | Asks for confirmation, then removes that local scan session. |

## Sync scan results to MetaMob

1. Open **Continue to MetaMob** from the scan or results. Paste the API key you generated in MetaMob and click **Connect to MetaMob**.
2. Choose the **Server** and **MetaMob quest**. **Refresh quests** reloads the list now. **Change API key** lets you enter a different key.
3. In **Scans to send**, check every scan you want to combine. Click a row to inspect its contents. Partial scans can be included.
4. Choose **Replace counts** to set stock to the scanned values, including zeroes. Choose **Add to stock** to add the scanned amount to existing stock. For instance, stock **5** and scan **2** become **2** with Replace or **7** with Add.
5. Click **Preview changes**. Compare **Current**, **Scanned**, and **After sending**, and check any monsters flagged as missing from the quest. Click **Send to MetaMob** to apply the plan or **Cancel** to close the preview. **Back to scan details** returns to your results.
6. If a send was interrupted, **Retry** uses the pending plan. **Discard** clears that pending operation. Check the destination quest if you are unsure whether an earlier request reached MetaMob.

## Record captures with Fast Farm

1. On the home screen, expand **Fast Farm**. Enter your MetaMob API key if needed, then click **Load quests**. Select the **Fast Farm server** and **Quest to update**. This target is saved independently of the scan-sync screen.
2. Click the shortcut field, enter a combination using **Ctrl**, **Alt**, or **Windows** plus a supported key, and click **Save shortcut**. Check the target and saved shortcut in the status line.
3. After a fight, hover the cursor over the soul stone and press the shortcut. In the popup, choose or correct the **monster**, enter the number **Captured**, and confirm with **Add to MetaMob** or Enter from the quantity field. **Cancel** closes the popup.
4. Fast Farm adds that number directly to the selected quest. Check the **Result** column in the history. The history is grouped by app session, and its session counter tracks capture scans launched.
5. To correct a recent entry, double-click it in the history. Review the original target, adjust the monster or quantity, and save the correction. A submitted entry's correction adjusts the original quest to match the updated entry.

## Troubleshooting and local data

| Symptom | What to check |
| --- | --- |
| Extension cannot be loaded | Extract the files, then select the folder containing **manifest.json**. Use **Load unpacked** rather than selecting an individual file. |
| Browser tabs are missing | Keep the main app open and the extension enabled in the active profile. Check automatic/manual pairing and bring a real browser window forward once. |
| A key does nothing | Check **Shortcuts ON**, confirm the blue button or saved-page row shows the shortcut, and choose a different combination if Windows reports a conflict. Change **Next** if **²** is unavailable on your keyboard. |
| Cycle skips a window | Check its row, verify **Unity / Rétro** and the team filter, and click **Refresh** if a Dofus client is missing. Uncheck unavailable browser rows. |
| A saved website opens a new tab | Check the page's saved address and that the browser profile containing the existing tab is connected. |
| Counts are wrong | Reposition both frames, keep the grid fully visible, and try a short scan at a slower speed. Review the results before sending them. |
| MetaMob target is missing | Use **Refresh quests** or **Load quests**, and check the server and account selected for that feature. |

Source scans use **data/state.json**. Packaged scans and the switcher's settings use the existing **%LOCALAPPDATA%\ArchiScanner** data folder, with switcher settings under **Dosoft**. Windows Credential Manager stores the MetaMob key. Fast Farm analyzes the capture region locally. Browser pairing uses its own local code.
