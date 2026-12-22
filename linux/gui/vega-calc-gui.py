#!/usr/bin/env python3
"""Vega Scientific - Linux GUI.

Tkinter keypad front-end for the Vega keystroke calculator (Casio
fx-82MS style, same model as the Android app and the Rust CLI).
There is deliberately NO expression parser and NO algebraic
precedence: chained operations evaluate immediately, left to right,
exactly as physical keys would. 2 + 3 x 4 = is 20, not 14.

The Calc engine below mirrors src/main.rs key for key, so the GUI
and the `vega-calc` CLI agree on every keystroke sequence.
Standard-library Python only; requires python3-tk.
"""

import math
import sys

VERSION = "1.2.0"


def parse_entry(raw):
    raw = raw.strip()
    if raw == "":
        return 0.0
    if raw == "-":
        return None
    if "/" in raw:
        num_s, _, den_s = raw.partition("/")
        try:
            num, den = float(num_s), float(den_s)
        except ValueError:
            return None
        if den == 0.0:
            return None
        return num / den
    try:
        v = float(raw)
    except ValueError:
        return None
    return v if math.isfinite(v) else None


def format_num(v):
    if not math.isfinite(v):
        return "Math ERROR"
    if v == 0.0:
        return "0"
    if abs(v) >= 1e10 or abs(v) < 1e-9:
        return f"{v:.9e}"
    if v == math.trunc(v) and abs(v) < 9.007199254740992e15:
        return str(int(v))
    s = f"{v:.10f}".rstrip("0").rstrip(".")
    if len(s.replace("-", "").replace(".", "").lstrip("0")) > 10:
        exp = math.floor(math.log10(abs(v)))
        decimals = max(0, 9 - exp)
        s = f"{v:.{decimals}f}".rstrip("0").rstrip(".")
    return s


def _comb(n, r):
    if r < 0 or r > n:
        return 0.0
    res = 1.0
    for i in range(1, r + 1):
        res = res * (n - i + 1) / i
    return res


def _perm(n, r):
    if r < 0 or r > n:
        return 0.0
    res = 1.0
    for i in range(r):
        res *= n - i
    return res


def calc_op(a, b, op):
    if op == "+":
        return a + b
    if op == "-":
        return a - b
    if op == "*":
        return a * b
    if op == "/":
        return None if b == 0.0 else a / b
    if op == "^":
        try:
            return math.pow(a, b)
        except (ValueError, OverflowError):
            return None
    if op in ("nCr", "nPr"):
        if a < 0 or b < 0 or b > a or a != math.floor(a) or b != math.floor(b) or a > 170:
            return None
        return _comb(int(a), int(b)) if op == "nCr" else _perm(int(a), int(b))
    if op == "root":
        if b == 0.0:
            return None
        try:
            if a < 0 and b % 2.0 != 0.0:
                return -((-a) ** (1.0 / b))
            return a ** (1.0 / b)
        except (ValueError, OverflowError):
            return None
    if op == "Pol":
        return math.hypot(a, b)
    return None


def evaluate(f, x, deg):
    to_rad = math.radians if deg else (lambda v: v)
    from_rad = math.degrees if deg else (lambda v: v)
    try:
        if f == "sqrt":
            return None if x < 0 else math.sqrt(x)
        if f == "cbrt":
            return math.copysign(abs(x) ** (1.0 / 3.0), x)
        if f == "x2":
            return x * x
        if f == "x3":
            return x * x * x
        if f == "inv":
            return None if x == 0 else 1.0 / x
        if f == "log":
            return None if x <= 0 else math.log10(x)
        if f == "ln":
            return None if x <= 0 else math.log(x)
        if f == "10x":
            return 10.0 ** x
        if f == "ex":
            return math.exp(x)
        if f == "sin":
            return math.sin(to_rad(x))
        if f == "cos":
            return math.cos(to_rad(x))
        if f == "tan":
            return math.tan(to_rad(x))
        if f == "asin":
            return None if abs(x) > 1 else from_rad(math.asin(x))
        if f == "acos":
            return None if abs(x) > 1 else from_rad(math.acos(x))
        if f == "atan":
            return from_rad(math.atan(x))
        if f == "fact":
            if x < 0 or x != math.floor(x) or x > 170:
                return None
            r = 1.0
            i = int(x)
            while i > 1:
                r *= i
                i -= 1
            return r
    except (ValueError, OverflowError):
        return None
    return None


def shift_target(key):
    return {
        "x2": "sqrt", "x3": "cbrt", "sqrt": "cbrt", "log": "10x",
        "ln": "ex", "sin": "asin", "cos": "acos", "tan": "atan",
        "inv": "fact", "^": "root", "nCr": "nPr", "Pol": "Rec",
        "exp": "PI", "Ans": "E", "M+": "MC",
    }.get(key)


def approximate_fraction(v):
    if not math.isfinite(v):
        return None
    sign = -1 if v < 0 else 1
    h0, h1, k0, k1 = 0, 1, 1, 0
    x = abs(v)
    for _ in range(64):
        a = math.floor(x)
        h2, k2 = a * h1 + h0, a * k1 + k0
        if k2 > 1_000_000:
            return (sign * h1, k1)
        h0, h1, k0, k1 = h1, h2, k1, k2
        frac = x - a
        if frac < 1e-12:
            return (sign * h1, k1)
        x = 1.0 / frac
    return (sign * h1, k1)


class Calc:
    """Keystroke state machine; mirrors the Rust CLI engine."""

    def __init__(self):
        self.entry = "0"
        self.accumulator = None
        self.pending_op = None
        self.last_op = None
        self.last_operand = 0.0
        self.ans = 0.0
        self.deg_mode = True
        self.fresh_entry = True
        self.error_state = False
        self.shift_armed = False
        self.latched_fn = None
        self.memory = 0.0
        self.memory_set = False
        self.polar_theta = 0.0
        self.history = []

    def to_num(self):
        v = parse_entry(self.entry)
        return float("nan") if v is None else v

    def error(self):
        self.entry = "Math ERROR"
        self.error_state = True
        self.fresh_entry = True
        self.latched_fn = None

    def set_result(self, r, expr):
        self.entry = format_num(r)
        self.ans = r
        self.fresh_entry = True
        self.latched_fn = None
        self.history.append((expr, format_num(r)))
        if len(self.history) > 50:
            self.history.pop(0)

    def apply_latched(self):
        if self.latched_fn is not None:
            f, self.latched_fn = self.latched_fn, None
            r = evaluate(f, self.to_num(), self.deg_mode)
            if r is not None and math.isfinite(r):
                self.entry = format_num(r)
                self.fresh_entry = True
            else:
                self.error()

    def apply_unary(self, f):
        if self.fresh_entry:
            # Prefix: latch the function, wait for the operand (Casio style).
            self.latched_fn = f
            return
        x = self.to_num()
        r = evaluate(f, x, self.deg_mode)
        if r is not None and math.isfinite(r):
            self.set_result(r, f"{f}({format_num(x)})")
        else:
            self.error()

    def two_operand(self, op):
        if self.latched_fn is not None:
            self.apply_latched()
        if self.pending_op is not None:
            self.equals()
        if not self.error_state:
            self.accumulator = self.to_num()
            self.pending_op = op
            self.fresh_entry = True
            self.latched_fn = None

    def equals(self):
        if self.latched_fn is not None:
            self.apply_latched()
            if self.error_state:
                return
        if self.pending_op is None and self.last_op is None:
            self.ans = self.to_num()
            self.fresh_entry = True
            return
        if self.pending_op is not None:
            op = self.pending_op
            a = self.accumulator if self.accumulator is not None else 0.0
            b = self.to_num()
            if op == "Rec":
                theta = math.radians(b) if self.deg_mode else b
                x = a * math.cos(theta)
                self.polar_theta = a * math.sin(theta)
                self.pending_op = None
                self.accumulator = None
                self.last_op = None
                self.set_result(x, f"Rec({format_num(a)}, {format_num(b)})")
                return
            r = calc_op(a, b, op)
            if r is not None and math.isfinite(r):
                if op == "Pol":
                    th = math.atan2(b, a)
                    self.polar_theta = math.degrees(th) if self.deg_mode else th
                    self.last_op = None
                else:
                    self.last_op = op
                    self.last_operand = b
                self.pending_op = None
                self.accumulator = None
                self.set_result(r, f"{format_num(a)} {op} {format_num(b)}")
            else:
                self.error()
            return
        if self.last_op is not None:
            # Repeated equals reapplies the last operation.
            a = self.to_num()
            r = calc_op(a, self.last_operand, self.last_op)
            if r is not None and math.isfinite(r):
                self.set_result(
                    r, f"{format_num(a)} {self.last_op} {format_num(self.last_operand)}")
            else:
                self.error()

    def reset(self):
        keep = (self.ans, self.deg_mode, self.memory, self.memory_set, self.history)
        self.__init__()
        self.ans, self.deg_mode, self.memory, self.memory_set, self.history = keep

    def press(self, key):
        if self.shift_armed and key != "shift":
            self.shift_armed = False
            target = shift_target(key)
            if target is None:
                return self.press(key)
            if target == "PI":
                self.entry = "3.14159265358979"
                self.fresh_entry = True
                return
            if target == "E":
                self.entry = "2.71828182845905"
                self.fresh_entry = True
                return
            if target == "MC":
                self.memory = 0.0
                self.memory_set = False
                return
            if target in ("root", "nPr", "Rec"):
                return self.two_operand(target)
            return self.apply_unary(target)
        if self.error_state and key != "ac":
            self.entry = "0"
            self.error_state = False
            self.fresh_entry = True
            self.accumulator = None
            self.pending_op = None
            self.latched_fn = None
        if key == "shift":
            self.shift_armed = not self.shift_armed
        elif key == "ac":
            self.reset()
        elif key == "mode":
            self.deg_mode = not self.deg_mode
        elif key == "=":
            self.equals()
        elif key in ("+", "-", "*", "/", "^", "nCr", "nPr", "Pol", "Rec", "root"):
            self.two_operand(key)
        elif key == "del":
            if not self.fresh_entry:
                self.entry = "0" if len(self.entry) <= 1 else self.entry[:-1]
        elif key == "neg":
            self.entry = self.entry[1:] if self.entry.startswith("-") else "-" + self.entry
        elif key == ".":
            if self.fresh_entry:
                self.entry = "0."
                self.fresh_entry = False
            elif "." not in self.entry:
                self.entry += "."
        elif key == "pi":
            self.entry = "3.14159265358979"
            self.fresh_entry = True
        elif key == "e":
            self.entry = "2.71828182845905"
            self.fresh_entry = True
        elif key == "ans":
            self.entry = format_num(self.ans)
            self.fresh_entry = False
        elif key == "theta":
            self.entry = format_num(self.polar_theta)
            self.fresh_entry = False
        elif key == "m+":
            self.memory += self.to_num()
            self.memory_set = True
            self.fresh_entry = True
        elif key == "m-":
            self.memory -= self.to_num()
            self.memory_set = True
            self.fresh_entry = True
        elif key == "rcl":
            if self.memory_set:
                self.entry = format_num(self.memory)
                self.fresh_entry = False
        elif key == "mc":
            self.memory = 0.0
            self.memory_set = False
        elif key == "exp":
            if "e" not in self.entry:
                self.entry += "e"
                self.fresh_entry = False
        elif key == "eng":
            v = self.to_num()
            if v != 0.0 and math.isfinite(v):
                exponent = math.floor(math.log10(abs(v)) / 3.0) * 3.0
                mantissa = v / (10.0 ** exponent)
                self.entry = f"{format_num(mantissa)}e{int(exponent)}"
                self.fresh_entry = True
        elif key == "frac":
            fr = approximate_fraction(self.to_num())
            if fr is not None:
                self.entry = f"{fr[0]}/{fr[1]}"
                self.fresh_entry = True
        elif key in ("sqrt", "x2", "x3", "inv", "log", "ln", "sin", "cos",
                     "tan", "asin", "acos", "atan", "fact", "cbrt"):
            self.apply_unary(key)
        elif len(key) == 1 and key.isdigit():
            if self.fresh_entry:
                self.entry = key
                self.fresh_entry = False
            else:
                self.entry += key

    def display(self):
        mode = "D" if self.deg_mode else "R"
        if self.accumulator is not None and self.pending_op is not None:
            return f"[{mode} {format_num(self.accumulator)} {self.pending_op}] {self.entry}"
        return f"[{mode}] {self.entry}"

    def pending_text(self):
        parts = []
        if self.shift_armed:
            parts.append("SHIFT")
        parts.append("DEG" if self.deg_mode else "RAD")
        if self.memory_set:
            parts.append("M")
        if self.latched_fn:
            parts.append(f"{self.latched_fn}(")
        elif self.accumulator is not None and self.pending_op is not None:
            op = {"*": "x", "/": "÷"}.get(self.pending_op, self.pending_op)
            parts.append(f"{format_num(self.accumulator)} {op}")
        return "  ".join(parts)


# (label, shift-label, key) rows, fx-82MS layout.
KEY_ROWS = [
    [("SHIFT", "SHIFT", "shift"), ("MODE", "MODE", "mode"),
     ("x²", "√", "x2"), ("√", "∛", "sqrt"), ("x³", "∛", "x3")],
    [("log", "10ˣ", "log"), ("ln", "eˣ", "ln"), ("sin", "sin⁻¹", "sin"),
     ("cos", "cos⁻¹", "cos"), ("tan", "tan⁻¹", "tan")],
    [("x⁻¹", "x!", "inv"), ("xʸ", "ʸ√x", "^"), ("nCr", "nPr", "nCr"),
     ("Pol", "Rec", "Pol"), ("EXP", "π", "exp")],
    [("π", "π", "pi"), ("e", "e", "e"), ("M+", "MC", "M+"),
     ("M-", "M-", "m-"), ("RCL", "RCL", "rcl")],
    [("θ", "θ", "theta"), ("ENG", "ENG", "eng"), ("a b/c", "a b/c", "frac"),
     ("DEL", "DEL", "del"), ("AC", "AC", "ac")],
    [("7", "7", "7"), ("8", "8", "8"), ("9", "9", "9"),
     ("×", "×", "*"), ("÷", "÷", "/")],
    [("4", "4", "4"), ("5", "5", "5"), ("6", "6", "6"),
     ("+", "+", "+"), ("-", "-", "-")],
    [("1", "1", "1"), ("2", "2", "2"), ("3", "3", "3"),
     ("(-)", "(-)", "neg"), ("Ans", "e", "Ans")],
    [("0", "0", "0"), (".", ".", "."), ("=", "=", "=")],
]

# GUI keys that need the engine's canonical spelling.
_ENGINE_KEY = {"M+": "m+", "Ans": "ans"}


def engine_key(key):
    return _ENGINE_KEY.get(key, key)


def run_gui():
    import tkinter as tk

    calc = Calc()
    root = tk.Tk()
    root.title(f"Vega Scientific {VERSION}")
    root.minsize(340, 520)

    pending = tk.StringVar(value=calc.pending_text())
    entry = tk.StringVar(value=calc.entry)
    history = tk.StringVar(value="")

    top = tk.Frame(root)
    top.pack(fill="x", padx=10, pady=(10, 0))
    tk.Label(top, textvariable=pending, anchor="w",
             font=("TkDefaultFont", 10, "bold")).pack(side="left")
    tk.Label(top, textvariable=history, anchor="e",
             font=("TkDefaultFont", 9)).pack(side="right")
    tk.Label(root, textvariable=entry, anchor="e",
             font=("TkDefaultFont", 28, "bold"),
             relief="sunken", padx=8, pady=8).pack(fill="x", padx=10, pady=8)

    buttons = {}

    def refresh():
        pending.set(calc.pending_text())
        entry.set(calc.entry)
        history.set(f"{calc.history[-1][0]} =" if calc.history else "")
        for (label, shift_label, key), btn in buttons.items():
            btn.config(text=shift_label if calc.shift_armed else label)

    def press(key):
        # SHIFT+M+ / SHIFT+Ans are engine shift targets keyed "M+"/"Ans";
        # every other key goes through in canonical engine spelling.
        if calc.shift_armed and key in ("M+", "Ans"):
            calc.press(key)
        else:
            calc.press(engine_key(key))
        refresh()

    pad = tk.Frame(root)
    pad.pack(fill="both", expand=True, padx=8, pady=(0, 10))
    for r, row in enumerate(KEY_ROWS):
        pad.rowconfigure(r, weight=1)
        span = 5 // len(row) if len(row) < 5 else 1
        for c, (label, shift_label, key) in enumerate(row):
            pad.columnconfigure(c, weight=1)
            style = {}
            if key == "=":
                style = {"bg": "#2e7d32", "fg": "white"}
            elif key in ("ac", "del"):
                style = {"bg": "#c62828", "fg": "white"}
            elif key == "shift":
                style = {"bg": "#f9a825"}
            btn = tk.Button(pad, text=label, font=("TkDefaultFont", 13),
                            command=lambda k=key: press(k), **style)
            btn.grid(row=r, column=c * span, columnspan=span,
                     sticky="nsew", padx=2, pady=2)
            buttons[(label, shift_label, key)] = btn

    keymap = {
        "Return": "=", "KP_Enter": "=", "equal": "=", "BackSpace": "del",
        "Delete": "del", "Escape": "ac", "asterisk": "*", "slash": "/",
        "plus": "+", "minus": "-", "period": ".", "asciicircum": "^",
    }
    for ch in "0123456789":
        keymap[ch] = ch

    def on_key(event):
        key = keymap.get(event.keysym)
        if key is not None:
            press(key)

    root.bind("<Key>", on_key)
    refresh()
    root.mainloop()
    return 0


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if "--version" in argv or "-V" in argv:
        print(f"vega-calc-gui {VERSION}")
        return 0
    if "--help" in argv or "-h" in argv:
        print("Vega Scientific GUI - keystroke calculator, left to right.\n"
              "2 + 3 x 4 = is 20, not 14. SHIFT arms the second function\n"
              "printed on each key; MODE toggles DEG/RAD.")
        return 0
    return run_gui()


if __name__ == "__main__":
    sys.exit(main())
