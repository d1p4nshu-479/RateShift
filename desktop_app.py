"""RateShift for Windows (and macOS/Linux). Run with:  python desktop_app.py"""
import json
import queue
import threading
import sys
import time
import tkinter as tk
import webbrowser
from pathlib import Path

from setup_check import ensure

ensure(["customtkinter", "requests", "PIL"], "requirements-desktop.txt")

import customtkinter as ctk
from PIL import Image

from converter import (RANGES, ConverterError, CurrencyEngine, format_money,
                       parse_amount)

ASSETS = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)) / "static"
INDIGO, BLUE, HOVER = "#4a4ad9", "#0f93d6", "#3a37b8"
HISTORY_FILE = Path.home() / ".rateshift_history.json"
CARD_PAIRS = (("GBP", "USD"), ("GBP", "EUR"), ("GBP", "INR"))
CARD = ("#ffffff", "#1b1b3a")
PAGE = ("#e9e9f3", "#101024")
INK = ("#191953", "#eeeefc")
MUTED = ("#666a85", "#a9abc8")


class App(ctk.CTk):
    def __init__(self, engine=None, history_file=HISTORY_FILE):
        super().__init__()
        self.engine = engine or CurrencyEngine()
        self.history_file = Path(history_file)
        self.log = self._read_log()
        self.last = None
        self.results = queue.Queue()
        self.run = {"convert": 0, "history": 0, "currencies": 0, "cards": 0}
        self.points = []
        self.period = "1M"
        self.codes = []
        self._typing = None

        self.title("RateShift")
        self.geometry("1100x740")
        self.minsize(960, 640)
        self.configure(fg_color=PAGE)
        self.grid_columnconfigure(0, weight=3)
        self.grid_columnconfigure(1, weight=2)
        self.grid_rowconfigure(3, weight=1)
        self._build()
        self._show_log()
        self.after(50, self._poll)
        self.load_currencies()

    def _window_icon(self):
        try:
            self.iconbitmap(str(ASSETS / "favicon.ico"))
        except tk.TclError:
            pass

    # ---- layout -------------------------------------------------------
    def _build(self):
        top = ctk.CTkFrame(self, fg_color=INDIGO, corner_radius=0)
        top.grid(row=0, column=0, columnspan=2, sticky="ew")
        top.grid_columnconfigure(0, weight=1)
        try:
            logo = Image.open(ASSETS / "logo.png")
            image = ctk.CTkImage(logo, size=(round(56 * logo.width / logo.height), 56))
            ctk.CTkLabel(top, text="", image=image, fg_color="white", corner_radius=10).grid(
                row=0, column=0, padx=20, pady=8, sticky="w")
        except (OSError, ValueError):
            ctk.CTkLabel(top, text="RateShift", text_color="white",
                         font=("Segoe UI", 24, "bold")).grid(row=0, column=0, padx=24, pady=16, sticky="w")
        self.after(300, self._window_icon)
        ctk.CTkButton(top, text="Light / dark", width=110, fg_color="transparent", border_width=1,
                      hover_color=HOVER, command=self.toggle_theme).grid(row=0, column=1, padx=24)

        cards = ctk.CTkFrame(self, fg_color="transparent")
        cards.grid(row=1, column=0, columnspan=2, padx=12, pady=(14, 4), sticky="ew")
        self.cards = []
        for column, (a, b) in enumerate(CARD_PAIRS):
            cards.grid_columnconfigure(column, weight=1, uniform="card")
            button = ctk.CTkButton(cards, text=f"{a} to {b}\n…", height=82, corner_radius=16,
                                   font=("Segoe UI", 18, "bold"), fg_color=CARD, text_color=INK,
                                   hover_color=("#dfe0fb", "#2c2c58"),
                                   command=lambda a=a, b=b: self.use_pair(a, b))
            button.grid(row=0, column=column, padx=8, sticky="ew")
            self.cards.append(button)

        card = ctk.CTkFrame(self, fg_color=CARD, corner_radius=16)
        card.grid(row=2, column=0, padx=(20, 8), pady=8, sticky="ew")
        card.grid_columnconfigure((0, 2), weight=1, uniform="side")
        for column, text in ((0, "Amount"), (2, "Converted to")):
            ctk.CTkLabel(card, text=text, text_color=MUTED).grid(row=0, column=column, padx=18, pady=(14, 2), sticky="w")

        self.amount = ctk.CTkEntry(card, height=54, font=("Segoe UI", 28, "bold"))
        self.amount.insert(0, "100")
        self.amount.grid(row=1, column=0, padx=18, sticky="ew")
        self.amount.bind("<KeyRelease>", self._typed)
        self.amount.bind("<Return>", lambda _e: self.convert(record=True))

        self.swap_button = ctk.CTkButton(card, text="⇄", width=48, height=48, corner_radius=24,
                                         fg_color=INDIGO, hover_color=HOVER, text_color="white",
                                         font=("Segoe UI", 22), command=self.swap)
        self.swap_button.grid(row=1, column=1, rowspan=2)

        self.result = ctk.CTkLabel(card, text="…", height=54, anchor="w", text_color=INK,
                                   font=("Segoe UI", 28, "bold"))
        self.result.grid(row=1, column=2, padx=18, sticky="ew")

        self.source = ctk.StringVar(value="GBP")
        self.target = ctk.StringVar(value="USD")
        self.boxes = []
        for column, variable in ((0, self.source), (2, self.target)):
            box = ctk.CTkComboBox(card, variable=variable, values=[variable.get()], height=34,
                                  command=lambda _v: self.pair_changed())
            box.grid(row=2, column=column, padx=18, pady=10, sticky="ew")
            box.bind("<Return>", lambda _e: self.pair_changed())
            box.bind("<FocusOut>", lambda _e: self.pair_changed())
            self.boxes.append(box)

        self.status = ctk.CTkLabel(card, text="Loading rates…", text_color=MUTED, wraplength=560)
        self.status.grid(row=3, column=0, columnspan=3, padx=18)
        actions = ctk.CTkFrame(card, fg_color="transparent")
        actions.grid(row=4, column=0, columnspan=3, pady=(6, 14))
        ctk.CTkButton(actions, text="Convert and record", fg_color=INDIGO, hover_color=HOVER, command=self.refresh).pack(side="left", padx=5)
        self.copy_button = ctk.CTkButton(actions, text="Copy result", fg_color=INDIGO, hover_color=HOVER, command=self.copy)
        self.copy_button.pack(side="left", padx=5)

        lower = ctk.CTkFrame(self, fg_color=CARD, corner_radius=16)
        lower.grid(row=3, column=0, padx=(20, 8), pady=8, sticky="nsew")
        lower.grid_columnconfigure(0, weight=1)
        lower.grid_rowconfigure(2, weight=1)
        self.chart_title = ctk.CTkLabel(lower, text="Rate history", text_color=INK, font=("Segoe UI", 17, "bold"))
        self.chart_title.grid(row=0, column=0, padx=18, pady=(12, 0), sticky="w")
        ranges = ctk.CTkSegmentedButton(lower, values=list(RANGES), selected_color=INDIGO,
                                        selected_hover_color=HOVER, command=self.set_period)
        ranges.set(self.period)
        ranges.grid(row=0, column=1, padx=18, pady=(12, 0))
        self.change = ctk.CTkLabel(lower, text="", text_color=MUTED)
        self.change.grid(row=1, column=0, columnspan=2, padx=18, sticky="w")
        self.canvas = tk.Canvas(lower, height=140, highlightthickness=0)
        self.canvas.grid(row=2, column=0, columnspan=2, padx=14, pady=(0, 14), sticky="nsew")
        self.canvas.bind("<Configure>", lambda _e: self.draw_chart())
        self.canvas.bind("<Motion>", self.hover)
        self.canvas.bind("<Leave>", lambda _e: self.canvas.delete("hover"))

        side = ctk.CTkFrame(self, fg_color=CARD, corner_radius=16)
        side.grid(row=2, column=1, rowspan=2, padx=(8, 20), pady=8, sticky="nsew")
        side.grid_columnconfigure(0, weight=1)
        side.grid_rowconfigure(1, weight=1)
        ctk.CTkLabel(side, text="Conversion history", text_color=INK,
                     font=("Segoe UI", 17, "bold")).grid(row=0, column=0, padx=16, pady=12, sticky="w")
        ctk.CTkButton(side, text="Clear", width=60, fg_color=INDIGO, hover_color=HOVER,
                      command=self.clear_log).grid(row=0, column=1, padx=16)
        self.log_box = ctk.CTkScrollableFrame(side, fg_color="transparent")
        self.log_box.grid(row=1, column=0, columnspan=2, padx=6, pady=(0, 10), sticky="nsew")
        self.log_box.grid_columnconfigure(0, weight=1)

        credit = ctk.CTkLabel(self, text="Rates By Exchange Rate API. History from Frankfurter. For information only.",
                              text_color=MUTED, cursor="hand2")
        credit.grid(row=4, column=0, columnspan=2, pady=(0, 10))
        credit.bind("<Button-1>", lambda _e: webbrowser.open("https://www.exchangerate-api.com"))

    # ---- background work (so the window never freezes) ----------------
    def _background(self, kind, job, done):
        self.run[kind] += 1
        number = self.run[kind]

        def work():
            try:
                self.results.put((kind, number, done, job(), None))
            except ConverterError as error:
                self.results.put((kind, number, done, None, str(error)))
            except Exception:
                self.results.put((kind, number, done, None, "Something went wrong. Try again."))

        threading.Thread(target=work, daemon=True).start()

    def _poll(self):
        while not self.results.empty():
            kind, number, done, value, error = self.results.get()
            if number == self.run[kind]:
                done(value, error)
        self.after(50, self._poll)

    # ---- actions ------------------------------------------------------
    def load_currencies(self):
        self._background("currencies", self.engine.currencies, self._currencies_ready)

    def _currencies_ready(self, items, error):
        if error:
            self.status.configure(text=error + " Press Convert to retry.")
            return
        self.codes = [c["code"] for c in items]
        for box in self.boxes:
            box.configure(values=self.codes)
        self.pair_changed()
        self._background("cards", self._card_rates, self._cards_ready)

    # ---- rate cards ---------------------------------------------------
    def _card_rates(self):
        return [self.engine.convert("1", a, b)["rate"] for a, b in CARD_PAIRS]

    def _cards_ready(self, rates, error):
        for button, (a, b), rate in zip(self.cards, CARD_PAIRS, rates or []):
            button.configure(text=f"{a} to {b}\n1 : {rate:.6g}")

    def use_pair(self, source, target):
        self.source.set(source)
        self.target.set(target)
        self.pair_changed()

    def _mark_cards(self):
        for button, pair in zip(self.cards, CARD_PAIRS):
            chosen = pair == (self.source.get(), self.target.get())
            button.configure(fg_color=INDIGO if chosen else CARD, text_color="white" if chosen else INK,
                             hover_color=HOVER if chosen else ("#dfe0fb", "#2c2c58"))

    # ---- conversion history (kept in a file in your user folder) ------
    def _read_log(self):
        try:
            rows = json.loads(self.history_file.read_text(encoding="utf-8"))
            keys = {"time", "amount", "from", "to", "rate", "result"}
            return [r for r in rows if keys <= set(r)][:100]
        except (OSError, ValueError, TypeError):
            return []

    def _write_log(self):
        try:
            self.history_file.write_text(json.dumps(self.log), encoding="utf-8")
        except OSError:
            self.status.configure(text="Couldn't save your history to disk.")

    def record(self, data):
        keys = ("amount", "from", "to", "rate", "result")
        self.log = [{"time": time.time(), **{k: data[k] for k in keys}}, *self.log][:100]
        self._write_log()
        self._show_log()

    def clear_log(self):
        self.log = []
        self._write_log()
        self._show_log()

    def _show_log(self):
        for child in self.log_box.winfo_children():
            child.destroy()
        if not self.log:
            ctk.CTkLabel(self.log_box, text="Press Convert and record\nto add one.",
                         text_color=MUTED).grid(row=0, column=0, pady=20)
        for row, item in enumerate(self.log[:30]):
            text = (f"{format_money(item['amount'])} {item['from']} = {format_money(item['result'])} {item['to']}\n"
                    f"Rate {item['rate']:.6g}, {time.strftime('%d %b %H:%M', time.localtime(item['time']))}")
            ctk.CTkLabel(self.log_box, text=text, text_color=INK, justify="left", anchor="w", wraplength=330,
                         fg_color=PAGE, corner_radius=10, height=52).grid(row=row, column=0, padx=4, pady=3, sticky="ew")

    def refresh(self):
        if not self.codes:
            self.load_currencies()
        else:
            self.pair_changed()
            self.convert(record=True)

    def pair_changed(self):
        if not self.codes:
            return
        for variable in (self.source, self.target):
            variable.set(variable.get().strip().upper()[:3])   # currencies can be typed
        self._mark_cards()
        self.convert()
        self.load_history()

    def swap(self):
        a, b = self.source.get(), self.target.get()
        self.source.set(b)
        self.target.set(a)
        self.pair_changed()

    def _typed(self, _event):
        if self._typing:
            self.after_cancel(self._typing)
        self._typing = self.after(350, self.convert)

    def convert(self, record=False):
        if not self.codes:
            return
        amount, source, target = self.amount.get(), self.source.get(), self.target.get()
        try:
            parse_amount(amount)
        except ConverterError as error:
            self.run["convert"] += 1
            self._converted(None, str(error))
            return
        def done(data, error):
            self._converted(data, error)
            if record and data:
                self.record(data)

        self._background("convert", lambda: self.engine.convert(amount, source, target), done)

    def _converted(self, data, error):
        if error:
            self.result.configure(text="–")
            self.status.configure(text=error)
            return
        text = format_money(data["result"])
        size = 28 if len(text) <= 14 else 20 if len(text) <= 20 else 14
        self.result.configure(text=text, font=("Segoe UI", size, "bold"))
        note = (f"Service unreachable, older rates from {data['updated']}" if data["stale"]
                else f"Rates dated {data['updated']}")
        self.status.configure(text=f"1 {data['from']} = {data['rate']:.6g} {data['to']}.  {note}.")

    def copy(self):
        if self.result.cget("text") in ("–", "…"):
            return
        self.clipboard_clear()
        self.clipboard_append(f"{self.amount.get()} {self.source.get()} = "
                              f"{self.result.cget('text')} {self.target.get()}")
        self.copy_button.configure(text="Copied")
        self.after(1500, lambda: self.copy_button.configure(text="Copy result"))

    def set_period(self, period):
        self.period = period
        self.load_history()

    def load_history(self):
        if not self.codes:
            return
        source, target, period = self.source.get(), self.target.get(), self.period
        self.chart_title.configure(text=f"{source} to {target} history")
        self.points = []
        self.change.configure(text="Loading…")
        self.draw_chart()
        self._background("history", lambda: self.engine.history(source, target, period), self._history_ready)

    def _history_ready(self, points, error):
        self.points = points or []
        if error:
            self.change.configure(text=error)
        elif len(self.points) < 2:
            self.change.configure(text="There's no history for this pair and range.")
        else:
            change = (self.points[-1]["rate"] / self.points[0]["rate"] - 1) * 100
            word = "▲ Up" if change >= 0 else "▼ Down"
            self.change.configure(text=f"{word} {abs(change):.2f}% since {self.points[0]['date']}")
        self.draw_chart()

    # ---- chart --------------------------------------------------------
    def _shade(self, pair):
        return pair[1] if ctk.get_appearance_mode() == "Dark" else pair[0]

    def draw_chart(self):
        canvas = self.canvas
        canvas.delete("all")
        canvas.configure(bg=self._shade(CARD))
        self.xy = []
        width, height = canvas.winfo_width(), canvas.winfo_height()
        if len(self.points) < 2 or width < 100:
            return
        rates = [p["rate"] for p in self.points]
        low, high = min(rates), max(rates)
        pad = (high - low) * 0.1 or high * 0.01
        low, high = low - pad, high + pad
        left, right, top, bottom = 62, 10, 20, 24
        steps = 3 if height >= 150 else 1      # fewer labels when the window is short
        for i in range(steps + 1):
            value = low + (high - low) * i / steps
            y = height - bottom - (height - top - bottom) * i / steps
            canvas.create_line(left, y, width - right, y, fill=self._shade(("#e8e8f2", "#2c2c52")))
            canvas.create_text(4, y, text=f"{value:.4g}", anchor="w", fill=self._shade(MUTED))
        step = (width - left - right) / (len(rates) - 1)
        self.xy = [(left + i * step, top + (high - r) / (high - low) * (height - top - bottom))
                   for i, r in enumerate(rates)]
        canvas.create_line(*[v for point in self.xy for v in point], fill=BLUE, width=2)
        for x, anchor, index in ((left, "w", 0), (width - right, "e", -1)):
            canvas.create_text(x, height - 8, text=self.points[index]["date"], anchor=anchor, fill=self._shade(MUTED))

    def hover(self, event):
        self.canvas.delete("hover")
        if not getattr(self, "xy", None):
            return
        i = min(range(len(self.xy)), key=lambda n: abs(self.xy[n][0] - event.x))
        x, y = self.xy[i]
        self.canvas.create_oval(x - 4, y - 4, x + 4, y + 4, fill=BLUE, outline="", tags="hover")
        self.canvas.create_text(self.canvas.winfo_width() - 10, 8, anchor="e", tags="hover",
                                fill=self._shade(INK),
                                text=f"{self.points[i]['date']}:  {self.points[i]['rate']:.6g}")

    def toggle_theme(self):
        ctk.set_appearance_mode("Light" if ctk.get_appearance_mode() == "Dark" else "Dark")
        self.draw_chart()


if __name__ == "__main__":
    ctk.set_appearance_mode("Light")
    App().mainloop()
