# PHANTOM-Agent-

## PHANTOM AVIATOR LIVE ANALYZER

Windows desktop tool that reads the visible Aviator multiplier-history strip using screen capture and OCR, then displays descriptive statistics.

### Features
- Select the on-screen history strip with the mouse.
- OCR scan once per second while the app is running.
- Captured round list, mean, median, maximum and multiplier-band distribution.
- Export captured observations to CSV.
- No website login, DOM scraping, clicking, betting or account access.

### Windows setup
1. Install Python 3.10+ and enable **Add Python to PATH**.
2. Install Tesseract OCR for Windows: https://github.com/UB-Mannheim/tesseract/wiki
3. If Tesseract is not in PATH, add this line near the imports in `aviator_live_analyzer.py` (adjust the path if needed):
   ```python
   pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
   ```
4. Run `install_requirements.bat`.
5. Run `run_live_analyzer.bat`.
6. Open Winner.com > Aviator. In the app choose **Select history strip**, drag over the horizontal row of small multipliers above the game, then choose **Start live reading**.

### Build a Windows EXE locally
```bat
python -m pip install pyinstaller
python -m PyInstaller --onefile --windowed --name PHANTOM-Aviator-Live aviator_live_analyzer.py
```
The executable is created under `dist\\`.

### Downloadable build artifact
Open the repository's **Actions** tab, run **Build Windows EXE**, then download the artifact named `PHANTOM-Aviator-Live-Windows` from the completed workflow run.

### Important limitations
This is a screen OCR prototype. It must be tested on the actual browser layout; OCR may misread or omit values, and the strip may show only a limited number of recent rounds. Verify captured values against the game. Historical frequencies and streaks are descriptive only and cannot reliably predict the next random outcome. The app does not place bets or automate gameplay.
