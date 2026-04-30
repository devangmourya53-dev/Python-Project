"""
India Air Quality Market Analysis
===================================
Tkinter    -> GUI (Frontend)
Pandas     -> Data handling  (reads data.csv)
Matplotlib -> Data visualization
NumPy      -> Numerical operations
MongoDB    -> Database (CRUD operations)

HOW TO USE:
  1. Place data.csv in the SAME folder as this script
  2. Run: python main.py
"""

import os
import sys
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import pandas as pd
import matplotlib
matplotlib.use("TkAgg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import numpy as np
from datetime import datetime

# ── CONFIG ────────────────────────────────────────────────────────────────────
CSV_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data.csv")

PALETTE = [
    "#00C896", "#F4A100", "#0A84FF", "#FF3B5C",
    "#C084FC", "#34D399", "#FB923C", "#38BDF8"
]

AQI_RANGES = [
    (0,   30,  "Good",         "#00e400"),
    (31,  60,  "Satisfactory", "#92d050"),
    (61,  90,  "Moderate",     "#ffff00"),
    (91,  120, "Poor",         "#ff7e00"),
    (121, 250, "Very Poor",    "#ff0000"),
    (251, 999, "Severe",       "#8b0000"),
]

def classify_aqi(val):
    try:
        v = float(val)
        for lo, hi, cat, col in AQI_RANGES:
            if lo <= v <= hi:
                return cat, col
        return "Severe", "#8b0000"
    except Exception:
        return "N/A", "#888888"

# ── MongoDB (graceful fallback) ───────────────────────────────────────────────
try:
    from pymongo import MongoClient
    _mc = MongoClient("mongodb://localhost:27017/", serverSelectionTimeoutMS=2000)
    _mc.server_info()
    _db        = _mc["india_air_quality"]
    collection = _db["readings"]
    MONGO_OK   = True
except Exception:
    MONGO_OK   = False
    collection = None

# ── Data helpers ──────────────────────────────────────────────────────────────
def load_csv(path):
    if not os.path.exists(path):
        messagebox.showerror(
            "File Not Found",
            f"Cannot find:\n{path}\n\nPlace data.csv in the same folder as this script."
        )
        sys.exit(1)
    df = pd.read_csv(path)
    df.columns = df.columns.str.strip()
    df.replace("NA", np.nan, inplace=True)
    for col in ["pollutant_min", "pollutant_max", "pollutant_avg",
                "latitude", "longitude"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col].astype(str).str.strip(), errors="coerce")
    if "state" in df.columns:
        df["state"] = df["state"].str.replace("_", " ")
    return df

# ── MongoDB CRUD ──────────────────────────────────────────────────────────────
def mongo_insert_all(df):
    if not MONGO_OK:
        return "MongoDB not connected."
    collection.drop()
    records = df.dropna(subset=["pollutant_avg"]).to_dict("records")
    for r in records:
        r["inserted_at"] = datetime.utcnow().isoformat()
    collection.insert_many(records)
    return f"Inserted {len(records)} records into MongoDB."

def mongo_read_all(limit=10):
    if not MONGO_OK:
        return pd.DataFrame()
    docs = list(collection.find({}, {"_id": 0, "inserted_at": 0}).limit(limit))
    return pd.DataFrame(docs) if docs else pd.DataFrame()

def mongo_update(state, pollutant, field, value):
    if not MONGO_OK:
        return "MongoDB not connected."
    res = collection.update_many(
        {"state": state, "pollutant_id": pollutant},
        {"$set": {field: value, "updated_at": datetime.utcnow().isoformat()}}
    )
    return f"Updated {res.modified_count} record(s) — state={state}, pollutant={pollutant}."

def mongo_delete(state):
    if not MONGO_OK:
        return "MongoDB not connected."
    res = collection.delete_many({"state": state})
    return f"Deleted {res.deleted_count} record(s) for state='{state}'."

# ══════════════════════════════════════════════════════════════════════════════
#  Main Application
# ══════════════════════════════════════════════════════════════════════════════
class AirQualityApp(tk.Tk):
    BG     = "#0D1117"
    CARD   = "#161B22"
    ACCENT = "#00C896"
    TEXT   = "#E6EDF3"
    SUB    = "#8B949E"
    BORDER = "#21262D"
    WARN   = "#F4A100"
    DANGER = "#FF3B5C"
    BLUE   = "#0A84FF"

    def __init__(self, csv_path=CSV_FILE):
        super().__init__()
        self.csv_path = csv_path
        self.title("India Air Quality Analysis")
        self.geometry("1340x860")
        self.configure(bg=self.BG)
        self.resizable(True, True)

        plt.rcParams.update({
            "text.color":       self.TEXT,
            "axes.labelcolor":  self.SUB,
            "xtick.color":      self.SUB,
            "ytick.color":      self.SUB,
            "figure.facecolor": self.BG,
            "axes.facecolor":   self.CARD,
            "axes.edgecolor":   self.BORDER,
            "grid.color":       self.BORDER,
            "grid.linestyle":   "--",
            "grid.linewidth":   0.5,
        })

        self._apply_style()
        self.df = load_csv(self.csv_path)
        self._calc_numpy()
        self._build_header()
        self._build_kpi()
        self._build_notebook()

    # ── NumPy calculations ────────────────────────────────────────────────────
    def _calc_numpy(self):
        pm = self.df[self.df["pollutant_id"] == "PM2.5"]["pollutant_avg"].dropna()
        self.pm_arr       = pm.values.astype(float)
        self.pm_mean      = float(np.mean(self.pm_arr))   if len(self.pm_arr) else 0
        self.pm_std       = float(np.std(self.pm_arr))    if len(self.pm_arr) else 0
        self.pm_max       = float(np.max(self.pm_arr))    if len(self.pm_arr) else 0
        self.pm_median    = float(np.median(self.pm_arr)) if len(self.pm_arr) else 0
        self.pm_p95       = float(np.percentile(self.pm_arr, 95)) if len(self.pm_arr) else 0

        # State-wise average PM2.5
        self.state_pm = (
            self.df[self.df["pollutant_id"] == "PM2.5"]
            .groupby("state")["pollutant_avg"]
            .mean()
            .dropna()
            .sort_values(ascending=False)
        )

        # Pollutant counts
        self.poll_avg = (
            self.df.groupby("pollutant_id")["pollutant_avg"]
            .mean()
            .dropna()
        )

        # Top 10 cities by PM2.5
        self.top_cities = (
            self.df[self.df["pollutant_id"] == "PM2.5"]
            .groupby("city")["pollutant_avg"]
            .mean()
            .dropna()
            .nlargest(10)
        )

    # ── Style ─────────────────────────────────────────────────────────────────
    def _apply_style(self):
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure("TNotebook",     background=self.BG,   borderwidth=0)
        s.configure("TNotebook.Tab", background=self.CARD, foreground=self.SUB,
                    padding=[18, 10], font=("Helvetica", 11, "bold"))
        s.map("TNotebook.Tab",
              background=[("selected", self.BG)],
              foreground=[("selected", self.ACCENT)])
        s.configure("Treeview",
                    background=self.CARD, foreground=self.TEXT,
                    fieldbackground=self.CARD, rowheight=26,
                    font=("Courier", 9))
        s.configure("Treeview.Heading",
                    background=self.BORDER, foreground=self.ACCENT,
                    font=("Helvetica", 10, "bold"))
        s.map("Treeview", background=[("selected", "#1F2937")])

    # ── Header ────────────────────────────────────────────────────────────────
    def _build_header(self):
        hdr = tk.Frame(self, bg=self.BG, pady=10)
        hdr.pack(fill="x", padx=20)

        left = tk.Frame(hdr, bg=self.BG)
        left.pack(side="left")
        tk.Label(left, text="India Air Quality Analysis",
                 bg=self.BG, fg=self.ACCENT,
                 font=("Helvetica", 22, "bold")).pack(anchor="w")
        tk.Label(left,
                 text=(f"File: {os.path.basename(self.csv_path)}  |  "
                       f"Rows: {len(self.df):,}  |  "
                       f"States: {self.df['state'].nunique()}  |  "
                       f"Pollutants: {sorted(self.df['pollutant_id'].dropna().unique())}"),
                 bg=self.BG, fg=self.SUB, font=("Helvetica", 8)).pack(anchor="w")

        tk.Button(hdr, text="Browse CSV",
                  bg=self.CARD, fg=self.ACCENT,
                  font=("Helvetica", 10, "bold"),
                  relief="flat", padx=12, pady=6, cursor="hand2",
                  command=self._browse).pack(side="right")

    def _browse(self):
        p = filedialog.askopenfilename(
            title="Select CSV",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")]
        )
        if p:
            self.csv_path = p
            self.df = load_csv(p)
            self._calc_numpy()
            messagebox.showinfo("Loaded",
                f"Loaded {os.path.basename(p)}\nRestart the app to refresh all charts.")

    # ── KPI Strip ─────────────────────────────────────────────────────────────
    def _build_kpi(self):
        strip = tk.Frame(self, bg=self.BG)
        strip.pack(fill="x", padx=20, pady=(0, 8))

        cat, _ = classify_aqi(self.pm_mean)
        kpis = [
            ("PM2.5 Mean",       f"{self.pm_mean:.1f} µg/m³",  self.ACCENT),
            ("PM2.5 Median",     f"{self.pm_median:.1f} µg/m³", self.BLUE),
            ("PM2.5 Max",        f"{self.pm_max:.0f} µg/m³",   self.DANGER),
            ("PM2.5 P95",        f"{self.pm_p95:.1f} µg/m³",   self.WARN),
            ("AQI Category",     cat,                           "#C084FC"),
            ("Total Readings",   f"{len(self.df):,}",           self.ACCENT),
        ]
        for lbl, val, color in kpis:
            c = tk.Frame(strip, bg=self.CARD, padx=16, pady=12,
                         highlightbackground=self.BORDER, highlightthickness=1)
            c.pack(side="left", expand=True, fill="both", padx=6)
            tk.Label(c, text=val, bg=self.CARD, fg=color,
                     font=("Helvetica", 16, "bold")).pack()
            tk.Label(c, text=lbl, bg=self.CARD, fg=self.SUB,
                     font=("Helvetica", 9)).pack()

    # ── Notebook ──────────────────────────────────────────────────────────────
    def _build_notebook(self):
        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=20, pady=(0, 16))

        for name, fn in [
            ("Top Cities PM2.5", self._tab_topcities),
            ("State-wise",       self._tab_statewise),
            ("Pollutant Dist.",  self._tab_pollutant),
            ("PM2.5 Histogram",  self._tab_histogram),
            ("Data Table",       self._tab_table),
            ("MongoDB CRUD",     self._tab_mongo),
        ]:
            f = tk.Frame(nb, bg=self.BG)
            nb.add(f, text=f"  {name}  ")
            fn(f)

    # ── TAB 1: Top 10 Cities ──────────────────────────────────────────────────
    def _tab_topcities(self, parent):
        fig, ax = plt.subplots(figsize=(11, 4.8))
        colors = [classify_aqi(v)[1] for v in self.top_cities.values]
        bars = ax.barh(self.top_cities.index, self.top_cities.values,
                       color=colors, edgecolor=self.BG, height=0.6)
        ax.bar_label(bars, fmt="%.0f", padding=4,
                     color=self.TEXT, fontsize=9, fontweight="bold")
        ax.set_title("Top 10 Most Polluted Cities — PM2.5 Average",
                     fontsize=13, fontweight="bold", pad=14)
        ax.set_xlabel("PM2.5 Average (µg/m³)")
        ax.invert_yaxis()
        ax.grid(axis="x")
        fig.tight_layout()
        self._embed(fig, parent)

    # ── TAB 2: State-wise Bar ─────────────────────────────────────────────────
    def _tab_statewise(self, parent):
        data = self.state_pm.head(20)
        fig, ax = plt.subplots(figsize=(11, 4.8))
        colors = [classify_aqi(v)[1] for v in data.values]
        ax.bar(data.index, data.values, color=colors,
               edgecolor=self.BG, width=0.65, alpha=0.9)
        ax.set_title("State-wise Average PM2.5 (Top 20 States)",
                     fontsize=13, fontweight="bold", pad=14)
        ax.set_ylabel("PM2.5 Average (µg/m³)")
        ax.set_xlabel("State")
        plt.setp(ax.get_xticklabels(), rotation=40, ha="right", fontsize=8)
        ax.grid(axis="y")

        # AQI legend
        from matplotlib.patches import Patch
        patches = [Patch(color=col, label=cat) for _, _, cat, col in AQI_RANGES]
        ax.legend(handles=patches, facecolor=self.CARD,
                  labelcolor=self.TEXT, edgecolor=self.BORDER,
                  fontsize=8, loc="upper right")
        fig.tight_layout()
        self._embed(fig, parent)

    # ── TAB 3: Pollutant Donut ────────────────────────────────────────────────
    def _tab_pollutant(self, parent):
        fig, axes = plt.subplots(1, 2, figsize=(11, 4.8))

        # Pie — avg level per pollutant
        ax = axes[0]
        colors = [PALETTE[i % len(PALETTE)] for i in range(len(self.poll_avg))]
        w, t, a = ax.pie(
            self.poll_avg.values,
            labels=self.poll_avg.index,
            colors=colors,
            autopct="%1.1f%%", startangle=140, pctdistance=0.78,
            wedgeprops=dict(width=0.55, edgecolor=self.BG, linewidth=2)
        )
        for x in t: x.set_color(self.TEXT)
        for x in a:
            x.set_color(self.BG)
            x.set_fontweight("bold")
        ax.set_title("Avg Pollutant Level Distribution",
                     color=self.ACCENT, fontsize=12, fontweight="bold")

        # Bar — count of readings per pollutant
        ax2 = axes[1]
        counts = self.df["pollutant_id"].value_counts()
        ax2.bar(counts.index, counts.values,
                color=[PALETTE[i % len(PALETTE)] for i in range(len(counts))],
                edgecolor=self.BG, alpha=0.9)
        ax2.set_title("Number of Readings per Pollutant",
                      color=self.ACCENT, fontsize=12, fontweight="bold")
        ax2.set_ylabel("Count")
        ax2.grid(axis="y")

        fig.tight_layout()
        self._embed(fig, parent)

    # ── TAB 4: PM2.5 Histogram ───────────────────────────────────────────────
    def _tab_histogram(self, parent):
        fig, ax = plt.subplots(figsize=(11, 4.8))
        n, bins, patches = ax.hist(self.pm_arr, bins=40, edgecolor=self.BG)
        for patch, left in zip(patches, bins):
            _, col = classify_aqi(left)
            patch.set_facecolor(col)
            patch.set_alpha(0.85)

        ax.axvline(self.pm_mean,   color="white",   lw=2, ls="--",
                   label=f"Mean = {self.pm_mean:.1f}")
        ax.axvline(self.pm_median, color="#ffd700", lw=2, ls=":",
                   label=f"Median = {self.pm_median:.1f}")
        ax.axvline(self.pm_p95,    color=self.DANGER, lw=1.5, ls="-.",
                   label=f"P95 = {self.pm_p95:.1f}")

        ax.set_title("PM2.5 Distribution Histogram",
                     fontsize=13, fontweight="bold", pad=14)
        ax.set_xlabel("PM2.5 Average (µg/m³)")
        ax.set_ylabel("Number of Stations")
        ax.legend(facecolor=self.CARD, labelcolor=self.TEXT,
                  edgecolor=self.BORDER, fontsize=9)
        ax.grid(axis="y")
        fig.tight_layout()
        self._embed(fig, parent)

    # ── TAB 5: Data Table ────────────────────────────────────────────────────
    def _tab_table(self, parent):
        # Filter controls
        ctrl = tk.Frame(parent, bg=self.CARD, pady=8)
        ctrl.pack(fill="x", padx=16, pady=(12, 0))

        tk.Label(ctrl, text="State:", bg=self.CARD, fg=self.SUB,
                 font=("Helvetica", 9)).pack(side="left", padx=(10, 4))
        states = ["All"] + sorted(self.df["state"].dropna().unique())
        self.cb_state = ttk.Combobox(ctrl, values=states, width=20, state="readonly")
        self.cb_state.set("All")
        self.cb_state.pack(side="left", padx=4)

        tk.Label(ctrl, text="Pollutant:", bg=self.CARD, fg=self.SUB,
                 font=("Helvetica", 9)).pack(side="left", padx=(10, 4))
        polls = ["All"] + sorted(self.df["pollutant_id"].dropna().unique())
        self.cb_poll = ttk.Combobox(ctrl, values=polls, width=10, state="readonly")
        self.cb_poll.set("All")
        self.cb_poll.pack(side="left", padx=4)

        tk.Button(ctrl, text="Filter", bg=self.ACCENT, fg=self.BG,
                  font=("Helvetica", 9, "bold"), relief="flat",
                  padx=10, command=self._filter_table).pack(side="left", padx=10)
        tk.Button(ctrl, text="Reset", bg=self.CARD, fg=self.TEXT,
                  relief="flat", padx=8,
                  command=lambda: [self.cb_state.set("All"),
                                   self.cb_poll.set("All"),
                                   self._filter_table()]).pack(side="left")

        # Treeview
        cols = ["state","city","station","pollutant_id",
                "pollutant_min","pollutant_avg","pollutant_max","aqi"]
        self.tree = ttk.Treeview(parent, columns=cols,
                                 show="headings", height=14)
        widths = [120, 100, 260, 90, 80, 80, 80, 110]
        heads  = ["State","City","Station","Pollutant","Min","Avg","Max","AQI"]
        for c, h, w in zip(cols, heads, widths):
            self.tree.heading(c, text=h)
            self.tree.column(c, width=w, anchor="center" if w < 140 else "w")

        for _, _, cat, col in AQI_RANGES:
            self.tree.tag_configure(cat, foreground=col)

        vsb = ttk.Scrollbar(parent, orient="vertical", command=self.tree.yview)
        hsb = ttk.Scrollbar(parent, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        vsb.pack(side="right", fill="y")
        hsb.pack(side="bottom", fill="x")
        self.tree.pack(fill="both", expand=True, padx=(16, 0), pady=8)

        self._filter_table()

    def _filter_table(self):
        state = self.cb_state.get()
        poll  = self.cb_poll.get()
        df    = self.df.copy()
        if state != "All":
            df = df[df["state"] == state]
        if poll != "All":
            df = df[df["pollutant_id"] == poll]

        self.tree.delete(*self.tree.get_children())
        for _, row in df.head(500).iterrows():
            avg = row["pollutant_avg"]
            cat, _ = classify_aqi(avg)
            vals = (
                row.get("state", ""),
                row.get("city", ""),
                row.get("station", ""),
                row.get("pollutant_id", ""),
                f"{row['pollutant_min']:.0f}" if pd.notna(row.get("pollutant_min")) else "—",
                f"{avg:.0f}"                  if pd.notna(avg)                       else "—",
                f"{row['pollutant_max']:.0f}" if pd.notna(row.get("pollutant_max")) else "—",
                cat,
            )
            self.tree.insert("", "end", values=vals, tags=(cat,))

    # ── TAB 6: MongoDB CRUD ───────────────────────────────────────────────────
    def _tab_mongo(self, parent):
        color  = self.ACCENT if MONGO_OK else self.DANGER
        status = "MongoDB Connected ✅" if MONGO_OK else "MongoDB Offline ⚠️  — CRUD disabled"
        tk.Label(parent, text=status, bg=self.BG, fg=color,
                 font=("Helvetica", 11, "bold")).pack(pady=(14, 4))

        self.log_box = tk.Text(
            parent, bg=self.CARD, fg=self.TEXT,
            font=("Courier", 10), height=10, relief="flat",
            state="disabled",
            highlightbackground=self.BORDER, highlightthickness=1
        )
        self.log_box.pack(fill="both", expand=True, padx=16, pady=6)

        # ── Create / Read buttons ──
        br = tk.Frame(parent, bg=self.BG)
        br.pack(pady=6)
        self._btn(br, "⬆ Insert All → DB", self.ACCENT, self._do_insert)
        self._btn(br, "📥 Read from DB",   self.BLUE,   self._do_read)

        # ── Update / Delete controls ──
        cr = tk.Frame(parent, bg=self.BG)
        cr.pack(pady=4)

        states_list = sorted(self.df["state"].dropna().unique())
        polls_list  = sorted(self.df["pollutant_id"].dropna().unique())

        tk.Label(cr, text="State:", bg=self.BG, fg=self.SUB,
                 font=("Helvetica", 10)).grid(row=0, column=0, padx=6)
        self.uy = ttk.Combobox(cr, values=states_list, width=18, state="readonly")
        self.uy.current(0)
        self.uy.grid(row=0, column=1, padx=6)

        tk.Label(cr, text="Pollutant:", bg=self.BG, fg=self.SUB,
                 font=("Helvetica", 10)).grid(row=0, column=2, padx=6)
        self.uf = ttk.Combobox(cr, values=polls_list, width=10, state="readonly")
        self.uf.current(0)
        self.uf.grid(row=0, column=3, padx=6)

        tk.Label(cr, text="Field to update:", bg=self.BG, fg=self.SUB,
                 font=("Helvetica", 10)).grid(row=0, column=4, padx=6)
        self.uf2 = ttk.Combobox(
            cr, values=["pollutant_avg", "pollutant_min", "pollutant_max"],
            width=14, state="readonly")
        self.uf2.current(0)
        self.uf2.grid(row=0, column=5, padx=6)

        tk.Label(cr, text="New Value:", bg=self.BG, fg=self.SUB,
                 font=("Helvetica", 10)).grid(row=0, column=6, padx=6)
        self.uv = tk.Entry(cr, bg=self.CARD, fg=self.TEXT,
                           insertbackground=self.TEXT, width=10,
                           relief="flat", font=("Courier", 10),
                           highlightbackground=self.BORDER, highlightthickness=1)
        self.uv.grid(row=0, column=7, padx=6)

        self._btn(cr, "✏ Update", self.WARN,   self._do_update, g=(0, 8))
        self._btn(cr, "🗑 Delete", self.DANGER, self._do_delete, g=(0, 9))

        self._log(
            f"CSV loaded: {os.path.basename(self.csv_path)} ({len(self.df):,} rows)\n"
            "Use the buttons above for MongoDB CRUD operations."
        )

    def _btn(self, parent, text, color, cmd, g=None):
        b = tk.Button(parent, text=text, bg=color, fg=self.BG,
                      font=("Helvetica", 10, "bold"), relief="flat",
                      padx=14, pady=7, cursor="hand2",
                      activebackground=color, command=cmd)
        if g:
            b.grid(row=g[0], column=g[1], padx=6)
        else:
            b.pack(side="left", padx=6)

    def _log(self, msg):
        self.log_box.config(state="normal")
        ts = datetime.now().strftime("%H:%M:%S")
        self.log_box.insert("end", f"[{ts}]  {msg}\n")
        self.log_box.see("end")
        self.log_box.config(state="disabled")

    def _do_insert(self):
        self._log(mongo_insert_all(self.df))

    def _do_read(self):
        rdf = mongo_read_all(limit=10)
        if rdf.empty:
            self._log("No records found in DB.")
        else:
            cols = ["state", "city", "pollutant_id", "pollutant_avg"]
            cols = [c for c in cols if c in rdf.columns]
            self._log(f"Read {len(rdf)} sample records:\n{rdf[cols].to_string(index=False)}")

    def _do_update(self):
        try:
            val = float(self.uv.get())
            self._log(mongo_update(self.uy.get(), self.uf.get(), self.uf2.get(), val))
        except ValueError:
            self._log("❌ Invalid value — enter a number.")

    def _do_delete(self):
        state = self.uy.get()
        if messagebox.askyesno("Confirm Delete",
                               f"Delete ALL records for state='{state}'?"):
            self._log(mongo_delete(state))

    def _embed(self, fig, parent):
        canvas = FigureCanvasTkAgg(fig, master=parent)
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True, padx=16, pady=16)


# ── Entry point ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    path = sys.argv[1] if len(sys.argv) > 1 else CSV_FILE
    AirQualityApp(csv_path=path).mainloop()
