---
name: atlas-exe-build-ui
description: ATLAS desktop UI is intel_analyst.html baked into the PyInstaller bundle; editing source needs a full rebuild+repackage; build venv is Python 3.14
metadata: 
  node_type: memory
  type: project
  originSessionId: 7c6b80dc-7480-48e4-8af3-65fa4892384a
---

ATLAS desktop app (`D:\Sat\project-main\project-main`) UI = `dashboard_ui/intel_analyst.html`, served by the FastAPI backend at `/intel` and opened in a WebView2/browser window by `atlas_launcher.py`. **The HTML is BAKED INTO the PyInstaller onedir bundle** (`dist/ATLAS/_internal/dashboard_ui/intel_analyst.html`) at build time — editing the source `.html` does nothing until you rebuild. This is why "exe still shows old UI after I changed it."

**Why:** onedir bundle serves the data file from `_internal`, a frozen snapshot from build time.

**How to apply:** to ship a UI change, do the full pipeline: `npm run build` (in `pakistan-orbit-tracker-main/pakistan-orbit-tracker-main`, its postbuild auto-syncs `dist`→`backend/static`) → `python -m PyInstaller atlas.spec --clean --noconfirm` → compile installer with `ISCC atlas_installer.iss` (Inno Setup) → zip `dist/ATLAS` for portable → copy all three (`ATLAS/` folder, `ATLAS-Setup.exe`, `ATLAS-Portable.zip`) into the distribution folder `D:\Sat\SpaceTrack Installer\`.

**Build env gotcha:** the backend `.venv` is **Python 3.14** (rebuilt on 3.14.6 on 2026-07-16 after the original 3.14.3 under a `C:\Users\User\...` profile vanished). `requirements.txt` is incomplete (4 pkgs) — the real build needs ~67 pkgs incl. pyinstaller, pillow, python-docx/pptx, matplotlib, sgp4, edge-tts, pyautogui.

**Native desktop window needs pywebview + pythonnet:** the launcher does `import webview` → `webview.start(gui="edgechromium")` for a native Edge WebView2 window; on ImportError it silently falls back to the default browser. The original 3.14 venv OMITTED these (pythonnet had no cp314 wheel at the time), so the app opened in a browser. Fixed 2026-07-16: `pip install pywebview pythonnet` (pythonnet 3.1.0 now ships cp314 wheels) → rebuilt → native window confirmed (spawns ~18 `msedgewebview2.exe` procs). The spec already bundles webview/pythonnet/clr_loader via `collect_all` when present. If a future rebuild reverts to browser, check pywebview+pythonnet are in the venv.

Verify a UI build: run `ATLAS.exe`, `curl http://127.0.0.1:8001/intel` byte-compare to source; verify native window via presence of `msedgewebview2.exe` child procs. Related: [[atlas-skyclone-project]], [[atlas-mobile-cloud-arch]], [[atlas-no-image-generation]].
