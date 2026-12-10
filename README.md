# PHANTOM AVIATOR BROWSER

A Windows desktop app with its own embedded browser. Type a website such as `winner.com` in the address bar, open Aviator, and the app automatically scans the visible page for the horizontal multiplier-history strip using OCR. No manual screen-region selection is required.

## Features
- Embedded browser with address bar, back, forward and reload.
- Automatic periodic screen capture and OCR scan.
- Captured multiplier history, average, median, maximum and distribution.
- Export captured values to CSV.
- Does not log into accounts, scrape private APIs/DOM, click game controls, or place bets.

## Windows setup
1. Install Python 3.10+ and enable **Add Python to PATH**.
2. Install Tesseract OCR for Windows: https://github.com/UB-Mannheim/tesseract/wiki
3. Run `install_requirements.bat`.
4. Run `run_live_analyzer.bat`.
5. Type `winner.com` in the app address bar, open Aviator. Automatic OCR starts when the page is loaded.

Tesseract is an external OCR engine and must be installed on the computer. The app checks common Windows install locations automatically. If yours is elsewhere, add this line after importing pytesseract in the Python file, using your actual path:
```python
pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
```

## Download Windows EXE
Open the repository **Actions** tab, choose **Build Windows EXE**, click **Run workflow**, then download artifact `PHANTOM-Aviator-Browser-Windows` from the completed run.

## OCR limitations
The automatic scanner searches a predefined horizontal zone near the top of the game page, based on the supplied Winner.com layout. If the website changes its layout, browser zoom, screen scaling, or responsive mode, OCR may fail to find the strip or may misread values. Compare captured data with the visible game history. The app does not predict the next random result; past rounds do not establish what comes next.


## Windows screen-capture fix
The app captures the visible embedded-browser rectangle using MSS (desktop capture), not QtWebEngine's widget-grab path. This avoids the Windows `decoder 5368 not available` failure seen on some GPU/video surfaces. Keep the app window visible and do not minimize it while automatic OCR is running. Windows display scaling is accounted for using the browser widget's device-pixel ratio.
