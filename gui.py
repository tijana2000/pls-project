"""PySide6 korisnički interfejs za PLS aplikaciju."""
from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QCheckBox, QComboBox, QDoubleSpinBox, QFrame,
    QHBoxLayout, QHeaderView, QLabel, QMainWindow, QProgressBar, QPushButton,
    QSlider, QSpinBox, QStackedWidget, QTableWidget, QTableWidgetItem, QTextBrowser,
    QVBoxLayout, QWidget,
)
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as Canvas
from matplotlib.figure import Figure
from matplotlib.patches import Patch

from pls_algorithm import (
    STATUS_OFF, STATUS_RUNNING, Generator, PLSResult, distribute_load,
)
from scenarios import SCENARIOS

COLORS = ["#3B82F6", "#22C55E", "#F59E0B", "#A855F7", "#EF4444"]
MAX_LOAD = 1500
STEP_MS = 1800

STYLE = """
QMainWindow, QWidget#page { background: #F1F5F9; }
QWidget#sidebar { background: #172036; }
QPushButton#nav { color: #CBD5E1; background: transparent; text-align: left;
    padding: 10px 14px; border: none; border-radius: 8px; font-size: 13px; }
QPushButton#nav:checked { background: #2563EB; color: white; }
QPushButton#nav:hover:!checked { background: #243049; }
QFrame#panel, QFrame#card { background: white; border: 1px solid #E2E8F0; border-radius: 10px; }
QLabel { color: #0F172A; }
QLabel#muted { color: #64748B; }
QLabel#h1 { font-size: 22px; font-weight: bold; }
QLabel#h2 { font-size: 13px; font-weight: bold; }
QLabel#warn { color: #B45309; background: #FEF3C7; border-radius: 6px; padding: 6px; }
QPushButton#run { background: #2563EB; color: white; border: none; border-radius: 8px;
    padding: 10px; font-weight: bold; }
QPushButton#run:hover { background: #1D4ED8; }
QTableWidget { background: white; border: none; gridline-color: #E2E8F0; }
QHeaderView::section { background: #F8FAFC; border: none; padding: 4px; color: #475569; }
QProgressBar { border: none; background: #E2E8F0; border-radius: 4px; text-align: center; color: #0F172A; font-size: 11px; }
QProgressBar::chunk { background: #22C55E; border-radius: 4px; }
"""


def panel(layout) -> QFrame:
    f = QFrame(); f.setObjectName("panel"); f.setLayout(layout); return f


def label(text, name="") -> QLabel:
    l = QLabel(text)
    if name:
        l.setObjectName(name)
    return l


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Power Load Sharing (PLS) – AI Data Centre Microgrid")
        self.resize(1280, 820)
        self.setStyleSheet(STYLE)

        self.rows: list[dict] = []
        self.history: list[tuple] = []
        self.steps = ()
        self.step_idx = 0
        self.timer = QTimer(self, interval=STEP_MS)
        self.timer.timeout.connect(self.next_step)

        root = QWidget(); root.setObjectName("page")
        self.setCentralWidget(root)
        lay = QHBoxLayout(root); lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(0)
        lay.addWidget(self._build_sidebar())
        self.pages = QStackedWidget()
        lay.addWidget(self.pages, 1)
        self.pages.addWidget(self._build_sim_page())
        self.pages.addWidget(self._build_history_page())
        self.pages.addWidget(self._build_scenarios_page())
        self.pages.addWidget(self._build_about_page())

        self.on_scenario_changed()

    # ------------------------------------------------------------------ sidebar
    def _build_sidebar(self) -> QWidget:
        sb = QWidget(); sb.setObjectName("sidebar"); sb.setFixedWidth(170)
        v = QVBoxLayout(sb); v.setContentsMargins(10, 20, 10, 10); v.setSpacing(4)
        title = QLabel("⚡ PLS"); title.setStyleSheet("color:white;font-size:20px;font-weight:bold;padding:0 4px 16px 4px;")
        v.addWidget(title)
        self.nav_buttons = []
        for i, text in enumerate(["▶  Simulacija", "▮  Rezultati", "≡  Scenariji", "ⓘ  O aplikaciji"]):
            b = QPushButton(text); b.setObjectName("nav"); b.setCheckable(True)
            b.clicked.connect(lambda _=False, i=i: self.show_page(i))
            v.addWidget(b); self.nav_buttons.append(b)
        v.addStretch()
        self.nav_buttons[0].setChecked(True)
        return sb

    def show_page(self, i: int):
        self.pages.setCurrentIndex(i)
        for j, b in enumerate(self.nav_buttons):
            b.setChecked(j == i)

    # ------------------------------------------------------------- simulation page
    def _build_sim_page(self) -> QWidget:
        page = QWidget(); page.setObjectName("page")
        outer = QVBoxLayout(page); outer.setContentsMargins(20, 16, 20, 16); outer.setSpacing(10)
        outer.addWidget(label("Power Load Sharing (PLS)", "h1"))
        outer.addWidget(label("Raspodela opterećenja između generatora u mikromreži AI Data Centre", "muted"))

        body = QHBoxLayout(); body.setSpacing(14); outer.addLayout(body, 1)

        # --- leva kolona: parametri
        left = QVBoxLayout(); left.setSpacing(8)
        left.addWidget(label("Parametri simulacije", "h2"))
        left.addWidget(label("Izaberi scenario", "muted"))
        self.scenario_box = QComboBox()
        self.scenario_box.addItems([s.name for s in SCENARIOS])
        self.scenario_box.currentIndexChanged.connect(self.on_scenario_changed)
        left.addWidget(self.scenario_box)

        left.addWidget(label("Ukupno opterećenje (kW)", "muted"))
        self.load_spin = QSpinBox(); self.load_spin.setRange(0, MAX_LOAD); self.load_spin.setSingleStep(10)
        self.load_slider = QSlider(Qt.Horizontal); self.load_slider.setRange(0, MAX_LOAD)
        self.load_slider.valueChanged.connect(self.load_spin.setValue)
        self.load_spin.valueChanged.connect(self.load_slider.setValue)
        self.load_spin.valueChanged.connect(self.recompute)
        left.addWidget(self.load_spin); left.addWidget(self.load_slider)

        left.addWidget(label("Parametri generatora", "h2"))
        self.gen_table = QTableWidget(3, 5)
        self.gen_table.setHorizontalHeaderLabels(["Gen.", "P_min", "P_max", "Dostupno", "Uključen"])
        self.gen_table.verticalHeader().setVisible(False)
        self.gen_table.setSelectionMode(QAbstractItemView.NoSelection)
        self.gen_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.gen_table.setFixedHeight(150)
        defaults = [("G1", 100, 400), ("G2", 50, 300), ("G3", 50, 300)]
        for r, (name, pmin, pmax) in enumerate(defaults):
            self._add_gen_row(r, name, pmin, pmax)
        left.addWidget(self.gen_table)

        self.run_btn = QPushButton("▶  Pokreni simulaciju"); self.run_btn.setObjectName("run")
        self.run_btn.clicked.connect(self.toggle_run)
        left.addWidget(self.run_btn)
        self.step_label = label("", "muted"); self.step_label.setWordWrap(True)
        left.addWidget(self.step_label)
        left.addStretch()
        lw = panel(left); lw.setFixedWidth(360)
        body.addWidget(lw)

        # --- desna kolona: rezultati
        right = QVBoxLayout(); right.setSpacing(10)
        cards = QHBoxLayout(); cards.setSpacing(10)
        self.card_load = self._card("Ukupno opterećenje", "#DBEAFE", "#1D4ED8")
        self.card_prod = self._card("Ukupna proizvodnja", "#DCFCE7", "#15803D")
        self.card_bal = self._card("Balans sistema", "#EDE9FE", "#6D28D9")
        for c in (self.card_load, self.card_prod, self.card_bal):
            cards.addWidget(c[0])
        right.addLayout(cards)
        self.warn_label = label("", "warn"); self.warn_label.setWordWrap(True); self.warn_label.hide()
        right.addWidget(self.warn_label)

        self.bar_fig = Figure(figsize=(6, 3), tight_layout=True)
        self.bar_canvas = Canvas(self.bar_fig)
        bl = QVBoxLayout(); bl.addWidget(label("Raspodela aktivne snage po generatorima", "h2")); bl.addWidget(self.bar_canvas)
        right.addWidget(panel(bl), 3)

        bottom = QHBoxLayout(); bottom.setSpacing(10)
        self.pie_fig = Figure(figsize=(3.5, 3), tight_layout=True)
        self.pie_canvas = Canvas(self.pie_fig)
        pl = QVBoxLayout(); pl.addWidget(label("Udeo generatora u ukupnoj proizvodnji", "h2")); pl.addWidget(self.pie_canvas)
        bottom.addWidget(panel(pl), 1)

        self.res_table = QTableWidget(0, 4)
        self.res_table.setHorizontalHeaderLabels(["Generator", "Snaga (kW)", "Iskorišćenje", "Status"])
        self.res_table.verticalHeader().setVisible(False)
        self.res_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.res_table.setSelectionMode(QAbstractItemView.NoSelection)
        self.res_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        rl = QVBoxLayout(); rl.addWidget(label("Rezultati simulacije", "h2")); rl.addWidget(self.res_table)
        bottom.addWidget(panel(rl), 1)
        right.addLayout(bottom, 3)
        body.addLayout(right, 1)
        return page

    def _card(self, title, bg, fg):
        f = QFrame(); f.setStyleSheet(f"QFrame{{background:{bg};border-radius:10px;border:none;}}")
        v = QVBoxLayout(f); v.setContentsMargins(14, 10, 14, 10); v.setSpacing(0)
        t = QLabel(title); t.setStyleSheet("color:#475569;font-size:12px;background:transparent;")
        val = QLabel("0 kW"); val.setStyleSheet(f"color:{fg};font-size:24px;font-weight:bold;background:transparent;")
        v.addWidget(t); v.addWidget(val)
        return f, val

    def _spin(self, value, maxv=MAX_LOAD):
        s = QDoubleSpinBox(); s.setRange(0, maxv); s.setDecimals(0); s.setSingleStep(10); s.setValue(value)
        s.setButtonSymbols(QDoubleSpinBox.NoButtons)
        return s

    def _add_gen_row(self, r, name, pmin, pmax):
        name_item = QTableWidgetItem(name); name_item.setFlags(Qt.ItemIsEnabled)
        self.gen_table.setItem(r, 0, name_item)
        s_min, s_max, s_av = self._spin(pmin), self._spin(pmax), self._spin(pmax)
        chk = QCheckBox(); chk.setChecked(True)
        holder = QWidget(); hl = QHBoxLayout(holder); hl.setContentsMargins(0, 0, 0, 0); hl.setAlignment(Qt.AlignCenter); hl.addWidget(chk)
        for c, w in ((1, s_min), (2, s_max), (3, s_av)):
            self.gen_table.setCellWidget(r, c, w)
        self.gen_table.setCellWidget(r, 4, holder)
        row = dict(name=name, pmin=s_min, pmax=s_max, avail=s_av, chk=chk)
        self.rows.append(row)
        s_max.valueChanged.connect(lambda v, row=row: self._pmax_changed(row))
        for w in (s_min, s_av):
            w.valueChanged.connect(self.recompute)
        chk.toggled.connect(self.recompute)

    def _pmax_changed(self, row):
        row["avail"].blockSignals(True)
        row["avail"].setMaximum(row["pmax"].value())
        row["avail"].setValue(min(row["avail"].value(), row["pmax"].value()))
        row["avail"].blockSignals(False)
        row["pmin"].setMaximum(row["pmax"].value())
        self.recompute()

    # ------------------------------------------------------------------ other pages
    def _build_history_page(self) -> QWidget:
        page = QWidget(); page.setObjectName("page")
        v = QVBoxLayout(page); v.setContentsMargins(20, 16, 20, 16)
        v.addWidget(label("Rezultati", "h1"))
        v.addWidget(label("Istorija izvršenih koraka simulacije", "muted"))
        self.hist_table = QTableWidget(0, 6)
        self.hist_table.setHorizontalHeaderLabels(["Scenario / korak", "Opterećenje (kW)", "Proizvodnja (kW)", "Balans (kW)", "Nedostatak (kW)", "Raspodela"])
        self.hist_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.hist_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        v.addWidget(panel(self._wrap(self.hist_table)), 1)
        clear = QPushButton("Obriši istoriju"); clear.clicked.connect(lambda: self.hist_table.setRowCount(0))
        v.addWidget(clear, 0, Qt.AlignLeft)
        return page

    def _wrap(self, w):
        l = QVBoxLayout(); l.addWidget(w); return l

    def _build_scenarios_page(self) -> QWidget:
        page = QWidget(); page.setObjectName("page")
        v = QVBoxLayout(page); v.setContentsMargins(20, 16, 20, 16)
        v.addWidget(label("Scenariji", "h1"))
        tb = QTextBrowser()
        html = ""
        for s in SCENARIOS:
            html += f"<h3>{s.name}</h3><p>{s.description}</p><ol>"
            for st in s.steps:
                off = [f"G{i+1}" for i, on in enumerate(st.online) if not on]
                extra = f" (isključen: {', '.join(off)})" if off else ""
                html += f"<li>{st.label}: {st.load:.0f} kW{extra}</li>"
            html += "</ol>"
        tb.setHtml(html)
        v.addWidget(tb, 1)
        return page

    def _build_about_page(self) -> QWidget:
        page = QWidget(); page.setObjectName("page")
        v = QVBoxLayout(page); v.setContentsMargins(20, 16, 20, 16)
        v.addWidget(label("O aplikaciji", "h1"))
        tb = QTextBrowser()
        tb.setHtml(
            "<p><b>Power Load Sharing (PLS)</b> – projekat iz predmeta Napredni infrastrukturni sistemi.</p>"
            "<p>Aplikacija raspodeljuje ukupno opterećenje mikromreže AI Data Centre između generatora "
            "<b>proporcionalno njihovom raspoloživom kapacitetu</b>:</p>"
            "<p><code>P_i = P_opterećenje · Kap_i / Σ Kap</code></p>"
            "<p>Granice P_min i P_max svakog generatora se poštuju: generator koji bi pao ispod P_min "
            "postavlja se na P_min, a preostala snaga se ponovo raspoređuje na ostale. Ako je opterećenje veće "
            "od zbira kapaciteta, svi rade na maksimumu, a razlika se prikazuje kao nedostatak.</p>"
            "<p>Svaka promena opterećenja, parametara ili stanja generatora automatski pokreće novu raspodelu.</p>"
        )
        v.addWidget(tb, 1)
        return page

    # -------------------------------------------------------------------- logic
    def read_generators(self) -> list[Generator]:
        gens = []
        for r in self.rows:
            pmax = r["pmax"].value()
            gens.append(Generator(r["name"], min(r["pmin"].value(), pmax), pmax,
                                  r["chk"].isChecked(), r["avail"].value()))
        return gens

    def recompute(self):
        result = distribute_load(self.load_spin.value(), self.read_generators())
        self.render(result)
        return result

    def on_scenario_changed(self):
        self.stop_run()
        sc = SCENARIOS[self.scenario_box.currentIndex()]
        self.apply_step(sc.steps[0], log=False)
        self.step_label.setText(sc.description)

    def apply_step(self, step, log=True):
        widgets = [self.load_spin, self.load_slider] + [r["chk"] for r in self.rows]
        for w in widgets:
            w.blockSignals(True)
        self.load_spin.setValue(int(step.load)); self.load_slider.setValue(int(step.load))
        for r, on in zip(self.rows, step.online):
            r["chk"].setChecked(on)
        for w in widgets:
            w.blockSignals(False)
        result = self.recompute()
        if log:
            self.log_result(step.label, result)

    def toggle_run(self):
        if self.timer.isActive():
            self.stop_run()
        else:
            self.steps = SCENARIOS[self.scenario_box.currentIndex()].steps
            self.step_idx = 0
            self.run_btn.setText("■  Zaustavi simulaciju")
            self.next_step()
            if len(self.steps) > 1:
                self.timer.start()
            else:
                self.stop_run(keep_text=True)

    def next_step(self):
        if self.step_idx >= len(self.steps):
            self.stop_run(keep_text=True)
            return
        step = self.steps[self.step_idx]
        self.apply_step(step)
        self.step_label.setText(f"Korak {self.step_idx + 1}/{len(self.steps)}: {step.label}")
        self.step_idx += 1
        if self.step_idx >= len(self.steps):
            self.timer.stop()
            self.run_btn.setText("▶  Pokreni simulaciju")

    def stop_run(self, keep_text=False):
        self.timer.stop()
        self.run_btn.setText("▶  Pokreni simulaciju")

    def log_result(self, step_label, res: PLSResult):
        scenario = self.scenario_box.currentText()
        dist = " / ".join(f"{g.name}: {g.power:.0f}" for g in res.generators)
        vals = [f"{scenario} – {step_label}", f"{res.load:.0f}", f"{res.production:.0f}",
                f"{res.balance:+.0f}", f"{res.shortage:.0f}", dist]
        r = self.hist_table.rowCount(); self.hist_table.insertRow(r)
        for c, v in enumerate(vals):
            self.hist_table.setItem(r, c, QTableWidgetItem(v))

    # ---------------------------------------------------------------- rendering
    def render(self, res: PLSResult):
        self.card_load[1].setText(f"{res.load:.0f} kW")
        self.card_prod[1].setText(f"{res.production:.0f} kW")
        if res.shortage > 0.5:
            self.card_bal[1].setText(f"-{res.shortage:.0f} kW")
            self.card_bal[1].setStyleSheet("color:#DC2626;font-size:24px;font-weight:bold;background:transparent;")
        else:
            self.card_bal[1].setText(f"{res.balance:.0f} kW")
            self.card_bal[1].setStyleSheet("color:#6D28D9;font-size:24px;font-weight:bold;background:transparent;")

        msgs = list(res.warnings)
        if msgs:
            self.warn_label.setText("⚠ " + "\n⚠ ".join(msgs)); self.warn_label.show()
        else:
            self.warn_label.hide()

        self._draw_bar(res); self._draw_pie(res); self._fill_table(res)

    def _draw_bar(self, res: PLSResult):
        self.bar_fig.clear()
        ax = self.bar_fig.add_subplot(111)
        names = [g.name for g in res.generators]
        x = range(len(names))
        caps = [g.capacity for g in res.generators]
        pw = [g.power for g in res.generators]
        ax.bar(x, caps, width=0.72, fill=False, edgecolor="#94A3B8", linestyle="--")
        ax.bar(x, pw, width=0.55, color=COLORS[: len(names)])
        top = max(max(caps, default=0), res.load / max(len(names), 1), 100)
        for i, g in enumerate(res.generators):
            if g.status == STATUS_OFF:
                ax.text(i, top * 0.04, "ISKLJUČEN", ha="center", color="#DC2626", fontsize=9, fontweight="bold")
            else:
                ax.text(i, g.power + top * 0.02, f"{g.power:.0f} kW", ha="center", fontsize=9, fontweight="bold")
        ax.set_xticks(list(x))
        ax.set_xticklabels([f"{g.name}\nKap. {g.capacity:.0f} kW" for g in res.generators], fontsize=8)
        ax.tick_params(axis="y", labelsize=8)
        ax.set_ylabel("Snaga (kW)", fontsize=8); ax.set_ylim(0, top * 1.15)
        ax.spines[["top", "right"]].set_visible(False)
        ax.legend(handles=[Patch(color="#3B82F6", label="Proizvedena snaga"),
                           Patch(fill=False, edgecolor="#94A3B8", linestyle="--", label="Raspoloživi kapacitet")],
                  loc="upper center", bbox_to_anchor=(0.5, -0.22), ncol=2, fontsize=8, frameon=False)
        self.bar_canvas.draw_idle()

    def _draw_pie(self, res: PLSResult):
        self.pie_fig.clear()
        ax = self.pie_fig.add_subplot(111)
        run = [(g, COLORS[i]) for i, g in enumerate(res.generators) if g.power > 0.5]
        if run and res.production > 0:
            wedges, _ = ax.pie([g.power for g, _ in run], colors=[c for _, c in run],
                               startangle=90, counterclock=False,
                               wedgeprops=dict(width=0.42, edgecolor="white"))
            ax.text(0, 0.06, f"{res.production:.0f} kW", ha="center", fontsize=10, fontweight="bold")
            ax.text(0, -0.16, "Ukupno", ha="center", fontsize=7, color="#64748B")
            ax.legend(wedges, [f"{g.name}: {g.power:.0f} kW ({100 * g.power / res.production:.0f}%)" for g, _ in run],
                      loc="upper center", bbox_to_anchor=(0.5, 0.02), ncol=1, fontsize=8, frameon=False)
        else:
            ax.text(0.5, 0.5, "Nema proizvodnje", ha="center", va="center", transform=ax.transAxes, color="#64748B")
            ax.axis("off")
        self.pie_canvas.draw_idle()

    def _fill_table(self, res: PLSResult):
        t = self.res_table
        t.setRowCount(0)  # briše i stare cell widgete
        t.setRowCount(len(res.generators) + 1)
        t.verticalHeader().setDefaultSectionSize(30)
        for r, g in enumerate(res.generators):
            t.setItem(r, 0, QTableWidgetItem(g.name))
            t.setItem(r, 1, QTableWidgetItem(f"{g.power:.0f}"))
            bar = QProgressBar(); bar.setRange(0, 100); bar.setValue(round(g.utilization))
            bar.setFormat(f"{g.utilization:.0f}%"); bar.setTextVisible(True); bar.setFixedHeight(18)
            t.setCellWidget(r, 2, bar)
            item = QTableWidgetItem(g.status)
            if g.status != STATUS_RUNNING:
                item.setForeground(Qt.red if g.status == STATUS_OFF else Qt.darkYellow)
            t.setItem(r, 3, item)
        last = len(res.generators)
        for c, text in enumerate(["Ukupno", f"{res.production:.0f}", "–", ""]):
            it = QTableWidgetItem(text)
            f = it.font(); f.setBold(True); it.setFont(f)
            t.setItem(last, c, it)


def run():
    import sys
    app = QApplication(sys.argv)
    w = MainWindow(); w.show()
    sys.exit(app.exec())
