"""PHANTOM AVIATOR LIVE ANALYZER — screen OCR and descriptive statistics.
Observation only: does not log in, click, place bets, or predict future rounds.
"""
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import threading, time, re, csv
from datetime import datetime
from collections import Counter
from statistics import mean, median

try:
    import mss
    from PIL import Image
    import pytesseract
except ImportError:
    mss = Image = pytesseract = None

def parse_values(text):
    out=[]
    for s in re.findall(r'(?<![\d.])(\d{1,4}(?:[.,]\d{1,3})?)\s*[xX]?', text):
        try:
            v=float(s.replace(",","."))
            if 1 <= v <= 100000: out.append(round(v,3))
        except ValueError: pass
    return out

def new_values(old, cur):
    if not cur: return []
    if not old: return cur[:]
    kmax=min(len(old),len(cur))
    for k in range(kmax,0,-1):
        if old[-k:]==cur[:k]: return cur[k:]
        if old[:k]==cur[-k:]: return cur[:-k]
    if old==cur: return []
    return cur[-1:]

class App:
    def __init__(self, root):
        self.root=root; root.title("PHANTOM AVIATOR LIVE ANALYZER")
        root.geometry("1040x700"); root.minsize(820,560); root.configure(bg="#10141d")
        self.region=None; self.running=False; self.rounds=[]; self.last=[]
        self.build(); self.refresh()
    def build(self):
        bg="#10141d"; panel="#1a2230"; fg="#edf2f7"; muted="#aab6c5"
        h=tk.Frame(self.root,bg="#171e2b",padx=20,pady=14); h.pack(fill="x")
        tk.Label(h,text="PHANTOM",bg="#171e2b",fg="#e53945",font=("Segoe UI",20,"bold")).pack(side="left")
        tk.Label(h,text=" AVIATOR LIVE ANALYZER",bg="#171e2b",fg=fg,font=("Segoe UI",19,"bold")).pack(side="left")
        tk.Label(h,text="WINDOWS • OCR • LIVE STATS",bg="#171e2b",fg=muted).pack(side="right")
        bar=tk.Frame(self.root,bg=bg,padx=16,pady=12); bar.pack(fill="x")
        self.btn(bar,"Select history strip",self.select,"#e53945").pack(side="left")
        self.btn(bar,"Start live reading",self.start,"#168b45").pack(side="left",padx=7)
        self.btn(bar,"Stop",self.stop,"#34445c").pack(side="left")
        self.btn(bar,"Export CSV",self.export,"#34445c").pack(side="left",padx=7)
        self.status=tk.Label(bar,text="Select the horizontal multiplier history row",bg=bg,fg=muted); self.status.pack(side="right")
        cards=tk.Frame(self.root,bg=bg,padx=12); cards.pack(fill="x")
        self.metrics={}
        for key,label in [("n","Captured rounds"),("avg","Average"),("med","Median"),("max","Highest")]:
            f=tk.Frame(cards,bg=panel,padx=14,pady=12); f.pack(side="left",expand=True,fill="x",padx=5)
            tk.Label(f,text=label.upper(),bg=panel,fg=muted,font=("Segoe UI",8,"bold")).pack(anchor="w")
            v=tk.Label(f,text="—",bg=panel,fg=fg,font=("Segoe UI",20,"bold")); v.pack(anchor="w"); self.metrics[key]=v
        body=tk.Frame(self.root,bg=bg,padx=16,pady=14); body.pack(fill="both",expand=True)
        left=tk.Frame(body,bg=panel,padx=10,pady=10); left.pack(side="left",fill="both",expand=True,padx=(0,6))
        tk.Label(left,text="Captured rounds",bg=panel,fg=fg,font=("Segoe UI",11,"bold")).pack(anchor="w")
        self.tree=ttk.Treeview(left,columns=("time","mult","band"),show="headings")
        for c,t,w in [("time","Time",110),("mult","Multiplier",100),("band","Range",120)]:
            self.tree.heading(c,text=t); self.tree.column(c,width=w,anchor="center")
        self.tree.pack(fill="both",expand=True,pady=8)
        right=tk.Frame(body,bg=panel,padx=10,pady=10); right.pack(side="left",fill="both",expand=True,padx=(6,0))
        tk.Label(right,text="Statistical analysis",bg=panel,fg=fg,font=("Segoe UI",11,"bold")).pack(anchor="w")
        self.report=tk.Text(right,bg="#121925",fg=fg,relief="flat",wrap="word",font=("Segoe UI",9),padx=10,pady=10)
        self.report.pack(fill="both",expand=True,pady=8)
        foot=tk.Frame(self.root,bg="#171e2b",padx=14,pady=7); foot.pack(fill="x")
        tk.Label(foot,text="Historical statistics only — no reliable next-round prediction or betting automation.",bg="#171e2b",fg=muted,font=("Segoe UI",8)).pack(anchor="w")
    def btn(self,p,t,cmd,c):
        return tk.Button(p,text=t,command=cmd,bg=c,fg="white",activebackground=c,relief="flat",padx=12,pady=8,font=("Segoe UI",9,"bold"))
    def select(self):
        if mss is None: messagebox.showerror("Setup","Run install_requirements.bat and install Tesseract OCR first."); return
        self.root.withdraw(); time.sleep(.25)
        with mss.mss() as s: shot=s.grab(s.monitors[1])
        im=Image.frombytes("RGB",shot.size,shot.rgb)
        win=tk.Toplevel(); win.attributes("-fullscreen",True); win.attributes("-topmost",True); win.attributes("-alpha",.35); win.configure(bg="black")
        c=tk.Canvas(win,bg="black",highlightthickness=0,cursor="cross"); c.pack(fill="both",expand=True)
        tk.Label(win,text="Drag over ONLY the horizontal multiplier history strip, then release. ESC cancels.",bg="#111827",fg="white",font=("Segoe UI",12,"bold"),padx=12,pady=8).place(x=20,y=20)
        pos={}; box=[None]
        def down(e): pos.update(x=e.x,y=e.y); box[0]=c.create_rectangle(e.x,e.y,e.x,e.y,outline="red",width=3)
        def move(e):
            if box[0]: c.coords(box[0],pos["x"],pos["y"],e.x,e.y)
        def up(e):
            x,y=pos["x"],pos["y"]; w,h=abs(e.x-x),abs(e.y-y)
            if w<60 or h<8: messagebox.showwarning("Selection","Select the full multiplier strip."); return
            self.region=(min(x,e.x),min(y,e.y),w,h); win.destroy(); self.root.deiconify(); self.status.config(text=f"Selected region {w}×{h}")
        c.bind("<Button-1>",down); c.bind("<B1-Motion>",move); c.bind("<ButtonRelease-1>",up)
        win.bind("<Escape>",lambda e:(win.destroy(),self.root.deiconify()))
    def start(self):
        if mss is None: messagebox.showerror("Setup","Install packages and Tesseract OCR first."); return
        if not self.region: messagebox.showinfo("Select region","Select the history strip first."); return
        if self.running:return
        self.running=True; threading.Thread(target=self.loop,daemon=True).start(); self.status.config(text="LIVE — reading visible history")
    def stop(self): self.running=False; self.status.config(text="Stopped")
    def loop(self):
        while self.running:
            try:
                x,y,w,h=self.region
                with mss.mss() as s: shot=s.grab({"left":x,"top":y,"width":w,"height":h})
                im=Image.frombytes("RGB",shot.size,shot.rgb).resize((w*3,h*3)).convert("L")
                txt=pytesseract.image_to_string(im,config="--psm 7 -c tessedit_char_whitelist=0123456789.xX,")
                vals=parse_values(txt); fresh=new_values(self.last,vals)
                if fresh:
                    stamp=datetime.now().strftime("%H:%M:%S")
                    self.rounds.extend({"time":stamp,"multiplier":v} for v in fresh)
                    self.root.after(0,self.refresh)
                if vals:self.last=vals
                self.root.after(0,lambda t=txt.strip():self.status.config(text="LIVE — OCR: "+t[:65]))
            except Exception as e:self.root.after(0,lambda err=str(e):self.status.config(text="OCR: "+err[:60]))
            time.sleep(1)
    def band(self,v):
        return "1.00–1.49x" if v<1.5 else "1.50–1.99x" if v<2 else "2–4.99x" if v<5 else "5–9.99x" if v<10 else "10x+"
    def refresh(self):
        vals=[r["multiplier"] for r in self.rounds]; n=len(vals)
        self.metrics["n"].config(text=str(n))
        for k,val in [("avg",f"{mean(vals):.2f}x" if n else "—"),("med",f"{median(vals):.2f}x" if n else "—"),("max",f"{max(vals):.2f}x" if n else "—")]:
            self.metrics[k].config(text=val)
        for i in self.tree.get_children():self.tree.delete(i)
        for r in reversed(self.rounds[-300:]):self.tree.insert("","end",values=(r["time"],f'{r["multiplier"]:.2f}x',self.band(r["multiplier"])))
        self.report.delete("1.0","end")
        if not n:
            self.report.insert("end","1. Open Winner.com and enter Aviator.\n2. Select the thin history strip above the game.\n3. Start live reading.\n\nThe app reads visible screen text only.");return
        counts=Counter(self.band(v) for v in vals)
        lines=[f"Captured observations: {n}",f"Mean: {mean(vals):.3f}x | Median: {median(vals):.3f}x",f"Min/Max: {min(vals):.2f}x / {max(vals):.2f}x","","OBSERVED DISTRIBUTION"]
        for b in ["1.00–1.49x","1.50–1.99x","2–4.99x","5–9.99x","10x+"]:lines.append(f"{b}: {counts[b]} ({counts[b]/n*100:.1f}%)")
        lines += ["","INTERPRETATION","These describe only the captured historical sample. A streak or pattern does not establish what the next round will do.","OCR can misread or miss values; compare the capture with the website history."]
        self.report.insert("end","\n".join(lines))
    def export(self):
        if not self.rounds:messagebox.showinfo("No data","No captured rounds yet.");return
        p=filedialog.asksaveasfilename(defaultextension=".csv",filetypes=[("CSV","*.csv")],initialfile="aviator_live_history.csv")
        if p:
            with open(p,"w",newline="",encoding="utf-8") as f:
                w=csv.DictWriter(f,fieldnames=["time","multiplier"]);w.writeheader();w.writerows(self.rounds)
            messagebox.showinfo("Exported",f"Saved {len(self.rounds)} captured values.")
if __name__=="__main__":
    root=tk.Tk(); App(root); root.mainloop()
