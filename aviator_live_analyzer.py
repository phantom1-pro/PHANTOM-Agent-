"""PHANTOM AVIATOR BROWSER — embedded browser + automatic history OCR.
Reads only visible page pixels. No login automation, DOM/API scraping, betting or game control.
"""
import sys, re, time, csv, shutil
from io import BytesIO
from datetime import datetime
from statistics import mean, median
from collections import Counter

from PySide6.QtCore import Qt, QUrl, QTimer, QObject, Signal, QRunnable, QThreadPool, QPoint
from PySide6.QtGui import QFont, QImage
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
    QHBoxLayout, QLineEdit, QPushButton, QLabel, QFrame, QTableWidget,
    QTableWidgetItem, QTextEdit, QFileDialog, QMessageBox, QHeaderView,
    QSplitter)
from PySide6.QtWebEngineWidgets import QWebEngineView

try:
    from PIL import Image, ImageOps, ImageEnhance
    import pytesseract
    import mss
except ImportError:
    Image = ImageOps = ImageEnhance = pytesseract = mss = None

if pytesseract and sys.platform == "win32":
    candidates = [
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"
    ]
    for candidate in candidates:
        import os
        if os.path.exists(candidate):
            pytesseract.pytesseract.tesseract_cmd = candidate
            break

def parse_values(text):
    # Require the x suffix to avoid mistaking player counts, balances, or UI labels for multipliers.
    found = re.findall(r"(?<![\d.])(\d{1,4}(?:[.,]\d{1,3})?)\s*[xX]", text)
    vals = []
    for token in found:
        try:
            v = float(token.replace(",", "."))
            if 1.0 <= v <= 100000:
                vals.append(round(v, 3))
        except ValueError:
            pass
    return vals

def find_new(previous, current):
    if not current:
        return []
    if not previous:
        return current[:]
    kmax = min(len(previous), len(current))
    for k in range(kmax, 0, -1):
        if previous[-k:] == current[:k]:
            return current[k:]
        if previous[:k] == current[-k:]:
            return current[:-k]
    if previous == current:
        return []
    # Conservative fallback when OCR changed a character: only add a clearly new edge value.
    if current[0] not in previous:
        return [current[0]]
    if current[-1] not in previous:
        return [current[-1]]
    return []

class ScanSignals(QObject):
    done = Signal(list, str)

class ScanTask(QRunnable):
    def __init__(self, image):
        super().__init__()
        self.image = image
        self.signals = ScanSignals()
    def run(self):
        try:
            w, h = self.image.size
            # Winner's recent-round strip sits above the main crash canvas. Search a
            # narrow horizontal zone automatically; no user-drawn crop is required.
            candidates = []
            x1, x2 = int(w * 0.24), int(w * 0.995)
            band_h = max(28, int(h * 0.055))
            for top_ratio in (0.105, 0.125, 0.145, 0.165, 0.185, 0.205, 0.225):
                y = int(h * top_ratio)
                crop = self.image.crop((x1, y, x2, min(h, y + band_h)))
                crop = crop.resize((crop.width * 3, crop.height * 3))
                crop = ImageOps.autocontrast(crop.convert("L"))
                crop = ImageEnhance.Contrast(crop).enhance(1.5)
                txt = pytesseract.image_to_string(
                    crop, config="--psm 7 -c tessedit_char_whitelist=0123456789.xX,"
                )
                vals = parse_values(txt)
                if len(vals) > len(candidates):
                    candidates = vals
            self.signals.done.emit(candidates, "OCR found " + str(len(candidates)) + " multipliers")
        except Exception as exc:
            self.signals.done.emit([], "OCR error: " + str(exc)[:100])

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("PHANTOM AVIATOR BROWSER")
        self.resize(1450, 900)
        self.setMinimumSize(1000, 650)
        self.rounds = []
        self.last_strip = []
        self.scanning = False
        self.pool = QThreadPool.globalInstance()
        self.build_ui()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.capture_page)
        self.browser.loadFinished.connect(self.page_loaded)
        self.navigate(QUrl("https://winner.com"))

    def build_ui(self):
        self.setStyleSheet("""
          QMainWindow, QWidget { background:#10141d; color:#edf2f7; }
          QLineEdit { background:#202a39; color:white; border:1px solid #39465a; border-radius:7px; padding:10px; font-size:14px; }
          QPushButton { background:#29374b; color:white; border:0; border-radius:7px; padding:9px 13px; font-weight:600; }
          QPushButton:hover { background:#3b4d66; }
          QTableWidget, QTextEdit { background:#151e2b; color:#edf2f7; border:0; gridline-color:#2c394b; }
          QHeaderView::section { background:#202a39; color:#b9c5d5; padding:7px; border:0; }
        """)
        base = QWidget(); self.setCentralWidget(base)
        root = QVBoxLayout(base); root.setContentsMargins(12,12,12,12); root.setSpacing(9)

        head = QHBoxLayout()
        brand = QLabel("PHANTOM")
        brand.setStyleSheet("color:#f04452;font-size:23px;font-weight:900")
        title = QLabel(" AVIATOR BROWSER")
        title.setStyleSheet("font-size:22px;font-weight:800")
        head.addWidget(brand); head.addWidget(title); head.addStretch()
        self.live_label = QLabel("● READY")
        self.live_label.setStyleSheet("color:#9aa9bb;font-weight:700")
        head.addWidget(self.live_label); root.addLayout(head)

        nav = QHBoxLayout()
        for label, action in [("←", self.browser_back), ("→", self.browser_forward), ("↻", self.browser_reload)]:
            b=QPushButton(label); b.setFixedWidth(42); b.clicked.connect(action); nav.addWidget(b)
        self.address = QLineEdit("https://winner.com")
        self.address.setPlaceholderText("Andika website, urugero winner.com")
        self.address.returnPressed.connect(self.go_address)
        nav.addWidget(self.address, 1)
        go=QPushButton("GO"); go.clicked.connect(self.go_address); nav.addWidget(go)
        root.addLayout(nav)

        self.browser = QWebEngineView()
        self.browser.setMinimumHeight(340)
        root.addWidget(self.browser, 6)

        statsbar = QHBoxLayout()
        self.metric_labels={}
        for key, caption in [("count","ROUNDS"),("avg","AVERAGE"),("median","MEDIAN"),("max","HIGHEST")]:
            card=QFrame(); card.setStyleSheet("QFrame{background:#1a2432;border-radius:8px}")
            lay=QVBoxLayout(card); lay.setContentsMargins(13,8,13,8)
            lab=QLabel(caption); lab.setStyleSheet("color:#9eacbd;font-size:10px;font-weight:700")
            val=QLabel("—"); val.setStyleSheet("font-size:19px;font-weight:800")
            lay.addWidget(lab); lay.addWidget(val); statsbar.addWidget(card,1)
            self.metric_labels[key]=val
        root.addLayout(statsbar)

        lower=QSplitter(Qt.Horizontal)
        self.table=QTableWidget(0,3); self.table.setHorizontalHeaderLabels(["TIME","MULTIPLIER","BAND"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setAlternatingRowColors(True)
        self.report=QTextEdit(); self.report.setReadOnly(True)
        self.report.setPlaceholderText("Live analysis will appear here after Aviator history is detected.")
        lower.addWidget(self.table); lower.addWidget(self.report); lower.setSizes([600,700])
        root.addWidget(lower,3)

        foot=QHBoxLayout()
        self.status=QLabel("Open Winner.com in the browser above, then enter Aviator. Automatic scan starts when page loads.")
        self.status.setStyleSheet("color:#aab6c5;font-size:11px")
        foot.addWidget(self.status,1)
        export=QPushButton("Export CSV"); export.clicked.connect(self.export_csv); foot.addWidget(export)
        root.addLayout(foot)

    def navigate(self, url):
        text=url.toString() if isinstance(url,QUrl) else str(url)
        if not re.match(r"^https?://",text,re.I):
            text="https://"+text
        self.browser.setUrl(QUrl(text))
    def go_address(self): self.navigate(self.address.text().strip())
    def browser_back(self): self.browser.back()
    def browser_forward(self): self.browser.forward()
    def browser_reload(self): self.browser.reload()
    def page_loaded(self, ok):
        self.address.setText(self.browser.url().toString())
        if ok:
            self.live_label.setText("● AUTO SCAN")
            self.live_label.setStyleSheet("color:#37d67a;font-weight:800")
            if not self.timer.isActive(): self.timer.start(2200)
            self.status.setText("Browser ready. Looking automatically for the visible multiplier history strip.")
        else:
            self.status.setText("Page did not load. Check the address or internet connection.")

    def capture_page(self):
        if self.scanning or Image is None or mss is None or not self.browser.isVisible():
            return
        try:
            # Capture the browser's visible desktop rectangle with MSS instead of
            # QWidget.grab(). QtWebEngine can report decoder 5368 on some Windows
            # GPU/video surfaces; desktop capture bypasses that failing path.
            origin=self.browser.mapToGlobal(QPoint(0,0))
            dpr=self.browser.devicePixelRatioF()
            left=round(origin.x()*dpr); top=round(origin.y()*dpr)
            width=round(self.browser.width()*dpr); height=round(self.browser.height()*dpr)
            with mss.mss() as screen:
                shot=screen.grab({"left":left,"top":top,"width":width,"height":height})
                image=Image.frombytes("RGB",shot.size,shot.rgb)
            self.scanning=True
            task=ScanTask(image)
            task.signals.done.connect(self.scan_done)
            self.pool.start(task)
        except Exception as exc:
            self.status.setText("Screen capture issue: "+str(exc)[:100])

    def scan_done(self, vals, message):
        self.scanning=False
        if vals:
            fresh=find_new(self.last_strip,vals)
            if fresh:
                stamp=datetime.now().strftime("%H:%M:%S")
                for v in fresh:
                    self.rounds.append({"time":stamp,"multiplier":v})
                self.refresh_stats()
            self.last_strip=vals
            self.status.setText(f"AUTO SCAN active — {message}; {len(self.rounds)} values stored.")
        else:
            self.status.setText("AUTO SCAN active — searching for Aviator history. Open the game if not already open.")

    @staticmethod
    def band(v):
        if v<1.5:return "1.00–1.49x"
        if v<2:return "1.50–1.99x"
        if v<5:return "2.00–4.99x"
        if v<10:return "5.00–9.99x"
        return "10x+"

    def refresh_stats(self):
        vals=[r["multiplier"] for r in self.rounds]; n=len(vals)
        self.metric_labels["count"].setText(str(n))
        self.metric_labels["avg"].setText(f"{mean(vals):.2f}x" if n else "—")
        self.metric_labels["median"].setText(f"{median(vals):.2f}x" if n else "—")
        self.metric_labels["max"].setText(f"{max(vals):.2f}x" if n else "—")
        self.table.setRowCount(0)
        for r in reversed(self.rounds[-300:]):
            row=self.table.rowCount(); self.table.insertRow(row)
            for col,val in enumerate([r["time"],f'{r["multiplier"]:.2f}x',self.band(r["multiplier"])]):
                self.table.setItem(row,col,QTableWidgetItem(str(val)))
        counts=Counter(self.band(v) for v in vals)
        lines=[f"Captured rounds: {n}",f"Mean: {mean(vals):.3f}x | Median: {median(vals):.3f}x",
               f"Minimum: {min(vals):.2f}x | Maximum: {max(vals):.2f}x","","OBSERVED DISTRIBUTION"]
        for band in ["1.00–1.49x","1.50–1.99x","2.00–4.99x","5.00–9.99x","10x+"]:
            lines.append(f"{band}: {counts[band]} ({counts[band]/n*100:.1f}%)")
        lines += ["","LIMITS","These are descriptive statistics from the rounds the OCR has captured.",
                  "They do not predict the next round. Random game outcomes can remain independent.",
                  "Check the captured values against the visible website history; OCR can miss or misread values."]
        self.report.setPlainText("\n".join(lines))

    def export_csv(self):
        if not self.rounds:
            QMessageBox.information(self,"No data","No rounds captured yet."); return
        path,_=QFileDialog.getSaveFileName(self,"Export round history","aviator_history.csv","CSV files (*.csv)")
        if path:
            with open(path,"w",newline="",encoding="utf-8") as f:
                writer=csv.DictWriter(f,fieldnames=["time","multiplier"])
                writer.writeheader(); writer.writerows(self.rounds)
            QMessageBox.information(self,"Export complete",f"Saved {len(self.rounds)} captured rounds.")

if __name__=="__main__":
    app=QApplication(sys.argv)
    app.setFont(QFont("Segoe UI",9))
    window=MainWindow(); window.show()
    sys.exit(app.exec())
