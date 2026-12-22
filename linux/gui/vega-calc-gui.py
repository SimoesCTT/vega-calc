#!/usr/bin/env python3
"""Vega Scientific - Linux GUI, matching the Android original.

Layout, colours, keys and engine mirror the Android app
(MainActivity.kt / CalculatorEngine.kt) exactly:
  bg #202321, body #343A36, LCD #C9D6A6 on #172016 text,
  number keys #454B47, function keys #626A64,
  operator keys #E18A32, AC/ON keys #B94A45, keypad panel #292E2B.
14 rows x 5 keys, VEGA / SCIENTIFIC / HELP header, LCD with top
status line, history panel, footer line.

Keystroke calculator, immediate left-to-right evaluation, no
expression parser: 2 + 3 x 4 = is 20. Standard library only.
Registers, history, statistics and regression samples persist in
~/.config/vega-calc/state.json (Android SharedPreferences analogue).
"""

import json
import math
import os
import re
import sys

VERSION = "1.3.1"

# Colours, verbatim from MainActivity.kt
BG = "#202321"
BODY = "#343A36"
LCD = "#C9D6A6"
LCD_TEXT = "#172016"
KEY_NUM = "#454B47"
KEY_FN = "#626A64"
KEY_OP = "#E18A32"
KEY_AC = "#B94A45"
KEYPAD = "#292E2B"
HIST_BG = "#303832"
TITLE_FG = "#E5E8E4"
SUB_FG = "#B9C0BA"
HELP_FG = "#8EDBFF"
FOOTER_FG = "#9BA39D"
HIST_TITLE_FG = "#E1E7DF"
HIST_RESULT_FG = "#E8F0D8"

# Key rows, verbatim from MainActivity.kt
ROWS = [
    ["SHIFT", "ALPHA", "MODE", "ON", "DEL"],
    ["x⁻¹", "nCr", "Pol", "x³", "+"],
    ["a b/c", "√", "x²", "^", "−"],
    ["log", "ln", "(−)", "°′″", "×"],
    ["sin", "cos", "tan", "M+", "M-"],
    ["7", "8", "9", "AC", "×10ˣ"],
    ["4", "5", "6", "=", "RCL"],
    ["1", "2", "3", "0", "."],
    ["A", "B", "C", "D", "E"],
    ["F", "X", "Y", "STO", "RCL"],
    ["STAT", "DT", "n", "x̄", "sx"],
    ["ENG", "π", "e", "σx", "Σx"],
    ["REG", "a", "b", "r", "ŷ"],
    ["HIST", "LAST", "CLR H", "Ans", "AC"],
]

MAX_STAT_SAMPLES = 5000
VARIABLES = ["A", "B", "C", "D", "E", "F", "X", "Y"]


def format_num(v):
    if not math.isfinite(v):
        return "Math ERROR"
    if v == 0.0:
        return "0"
    if abs(v) >= 1e10 or abs(v) < 1e-9:
        return f"{v:.9e}"
    if v == math.trunc(v) and abs(v) < 9.007199254740992e15:
        return str(int(v))
    # Android: BigDecimal MathContext(10), strip trailing zeros.
    s = f"{v:.10g}"
    if "e" in s or "E" in s:
        s = f"{v:.10f}".rstrip("0").rstrip(".")
    return s


_DMS_RE = re.compile(r"^(-?\d+)°(\d+)'(\d+(?:\.\d+)?)\"$")


def parse_entry(raw_entry):
    raw = raw_entry.strip()
    if raw == "":
        return 0.0
    if raw == "-":
        return None
    if "°" in raw:
        m = _DMS_RE.match(raw)
        if not m:
            return None
        deg_s, minutes, seconds = m.group(1), float(m.group(2)), float(m.group(3))
        if minutes >= 60.0 or seconds >= 60.0:
            return None
        sign = -1.0 if deg_s.startswith("-") else 1.0
        return sign * (abs(float(deg_s)) + minutes / 60.0 + seconds / 3600.0)
    if "⌐" in raw:
        whole_s, _, frac = raw.partition("⌐")
        num_s, sep, den_s = frac.partition("/")
        if not sep:
            return None
        try:
            whole, num, den = float(whole_s), float(num_s), float(den_s)
        except ValueError:
            return None
        if den == 0.0:
            return None
        sign = -1.0 if whole < 0 else 1.0
        return whole + sign * abs(num / den)
    if "/" in raw:
        num_s, _, den_s = raw.partition("/")
        try:
            num, den = float(num_s), float(den_s)
        except ValueError:
            return None
        return None if den == 0.0 else num / den
    try:
        v = float(raw)
    except ValueError:
        return None
    return v if math.isfinite(v) else None


def _comb(n, r):
    res = 1.0
    for i in range(1, r + 1):
        res = res * (n - i + 1) / i
    return res


def _perm(n, r):
    res = 1.0
    for i in range(r):
        res *= n - i
    return res


def _calc(a, b, op):
    try:
        if op == "+":
            return a + b
        if op == "-":
            return a - b
        if op == "*":
            return a * b
        if op == "/":
            return None if b == 0.0 else a / b
        if op == "^":
            return math.pow(a, b)
        if op in ("nCr", "nPr"):
            if a < 0 or b < 0 or b > a or a != math.floor(a) or b != math.floor(b) or a > 170:
                return None
            return _comb(int(a), int(b)) if op == "nCr" else _perm(int(a), int(b))
        if op == "root":
            if b == 0.0:
                return None
            if a < 0 and b % 2.0 != 0.0:
                return -((-a) ** (1.0 / b))
            return a ** (1.0 / b)
        if op == "Pol":
            return math.hypot(a, b)
    except (ValueError, OverflowError):
        return None
    return None


def _evaluate(fn, x, deg):
    to_rad = math.radians if deg else (lambda v: v)
    from_rad = math.degrees if deg else (lambda v: v)
    try:
        if fn == "sqrt":
            return None if x < 0 else math.sqrt(x)
        if fn == "cbrt":
            return math.copysign(abs(x) ** (1.0 / 3.0), x)
        if fn == "x2":
            return x * x
        if fn == "x3":
            return x * x * x
        if fn == "inv":
            return None if x == 0 else 1.0 / x
        if fn == "log":
            return None if x <= 0 else math.log10(x)
        if fn == "ln":
            return None if x <= 0 else math.log(x)
        if fn == "10x":
            return 10.0 ** x
        if fn == "ex":
            return math.exp(x)
        if fn == "sin":
            return math.sin(to_rad(x))
        if fn == "cos":
            return math.cos(to_rad(x))
        if fn == "tan":
            return math.tan(to_rad(x))
        if fn == "asin":
            return None if abs(x) > 1 else from_rad(math.asin(x))
        if fn == "acos":
            return None if abs(x) > 1 else from_rad(math.acos(x))
        if fn == "atan":
            return from_rad(math.atan(x))
        if fn == "fact":
            if x < 0 or x != math.floor(x) or x > 170:
                return None
            r, i = 1.0, int(x)
            while i > 1:
                r *= i
                i -= 1
            return r
    except (ValueError, OverflowError):
        return None
    return None


def _shift_target(key):
    return {
        "x²": "sqrt", "x³": "cbrt", "√": "cbrt", "log": "10x",
        "ln": "ex", "sin": "asin", "cos": "acos", "tan": "atan",
        "x⁻¹": "fact", "^": "root", "nCr": "nPr", "Pol": "Rec",
        "a b/c": "DC", "×10ˣ": "PI", "Ans": "E", "M+": "MC",
        "STO": "CLRREG", "STAT": "CLRSTAT",
    }.get(key)


def _approximate_fraction(v, max_den=1_000_000):
    if not math.isfinite(v):
        return None
    sign = -1 if v < 0 else 1
    h0, h1, k0, k1 = 0, 1, 1, 0
    x = abs(v)
    for _ in range(64):
        a = math.floor(x)
        h2, k2 = a * h1 + h0, a * k1 + k0
        if k2 > max_den:
            return (sign * h1, k1)
        h0, h1, k0, k1 = h1, h2, k1, k2
        frac = x - a
        if frac < 1e-12:
            return (sign * h1, k1)
        x = 1.0 / frac
    return (sign * h1, k1)


class Calc:
    """Engine ported from CalculatorEngine.kt, key label for key label."""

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
        self.fraction_mode = False
        self.fraction_triple = None
        self.polar_theta = 0.0
        self.memory = 0.0
        self.memory_set = False
        self.alpha_armed = False
        self.store_armed = False
        self.variables = {}
        self.statistics_mode = False
        self.samples = []
        self.regression_mode = False
        self.regression_samples = []
        self.history = []  # (expression, result, numeric)
        self.history_visible = False

    def to_num(self):
        v = parse_entry(self.entry)
        return float("nan") if v is None else v

    def top_line(self):
        parts = []
        if self.shift_armed:
            parts.append("S")
        if self.fraction_mode:
            parts.append("F")
        if self.latched_fn:
            parts.append("f")
        if self.memory_set:
            parts.append("M")
        if self.alpha_armed:
            parts.append("A")
        if self.store_armed:
            parts.append("STO")
        if self.statistics_mode:
            if self.regression_mode:
                parts.append(f"REG:{len(self.regression_samples)}")
            else:
                parts.append(f"SD:{len(self.samples)}")
        parts.append("D" if self.deg_mode else "R")
        line = " ".join(parts)
        if self.accumulator is not None and self.pending_op is not None:
            sym = {"+": "+", "-": "−", "*": "×", "/": "÷", "^": "^",
                   "nCr": "C", "nPr": "P", "root": "ˣ√",
                   "Pol": "Pol", "Rec": "Rec"}.get(self.pending_op, self.pending_op)
            line += f"  {format_num(self.accumulator)} {sym}"
        return line

    # -- internals -----------------------------------------------------
    def _error(self):
        self.entry = "Math ERROR"
        self.error_state = True
        self.fresh_entry = True

    def _with_history(self, expression, result):
        self.history.append((expression, format_num(result), result))
        self.history = self.history[-50:]

    def _set_result(self, r, expression):
        self.entry = format_num(r)
        self.ans = r
        self.fresh_entry = True
        self._with_history(expression, r)

    def _apply_latched(self):
        fn, self.latched_fn = self.latched_fn, None
        r = _evaluate(fn, self.to_num(), self.deg_mode)
        if r is None or not math.isfinite(r):
            self._error()
        else:
            self.entry = format_num(r)
            self.fresh_entry = True

    def _apply_unary(self, fn):
        if self.fresh_entry:
            self.latched_fn = fn
            return
        x = self.to_num()
        r = _evaluate(fn, x, self.deg_mode)
        if r is None or not math.isfinite(r):
            self._error()
        else:
            self.latched_fn = None
            self._set_result(r, f"{fn}({format_num(x)})")

    def _two_operand(self, op):
        if self.latched_fn:
            self._apply_latched()
        if self.pending_op is not None:
            self._equals()
        if not self.error_state:
            self.accumulator = self.to_num()
            self.pending_op = op
            self.fresh_entry = True
            self.latched_fn = None
            self.fraction_mode = False

    def _equals(self):
        if self.latched_fn:
            self._apply_latched()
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
                self.pending_op = self.accumulator = self.last_op = None
                self._set_result(x, f"Rec({format_num(a)}, {format_num(b)})")
                return
            r = _calc(a, b, op)
            if r is None or not math.isfinite(r):
                self._error()
                return
            if op == "Pol":
                th = math.atan2(b, a)
                self.polar_theta = math.degrees(th) if self.deg_mode else th
                self.last_op = None
                expr = f"Pol({format_num(a)}, {format_num(b)})"
            elif op == "root":
                self.last_op, self.last_operand = op, b
                expr = f"{format_num(a)} root {format_num(b)}"
            else:
                self.last_op, self.last_operand = op, b
                sym = {"+": "+", "-": "−", "*": "×", "/": "÷", "^": "^",
                       "nCr": "C", "nPr": "P"}.get(op, op)
                expr = f"{format_num(a)} {sym} {format_num(b)}"
            self.pending_op = self.accumulator = None
            self._set_result(r, expr)
            return
        if self.last_op is not None:
            a = self.to_num()
            r = _calc(a, self.last_operand, self.last_op)
            if r is None or not math.isfinite(r):
                self._error()
            else:
                sym = {"+": "+", "-": "−", "*": "×", "/": "÷", "^": "^",
                       "nCr": "C", "nPr": "P", "root": "root"}.get(self.last_op, self.last_op)
                self._set_result(r, f"{format_num(a)} {sym} {format_num(self.last_operand)}")

    def _reset(self):
        keep = (self.ans, self.deg_mode, self.memory, self.memory_set,
                self.variables, self.samples, self.regression_samples,
                self.statistics_mode, self.regression_mode, self.history)
        self.__init__()
        (self.ans, self.deg_mode, self.memory, self.memory_set,
         self.variables, self.samples, self.regression_samples,
         self.statistics_mode, self.regression_mode, self.history) = keep

    def _toggle_fraction(self):
        f = _approximate_fraction(self.to_num())
        if f is None:
            return
        num, den = f
        self.entry = f"{num}/{den}"
        self.fraction_mode = True
        self.fresh_entry = True
        whole = int(num / den) if den else 0
        # Kotlin Long division truncates toward zero.
        whole = abs(num) // den * (1 if num >= 0 else -1)
        self.fraction_triple = (whole, abs(num % den) if num >= 0 else abs(num) % den, den)

    def _toggle_dc(self):
        if not self.fraction_triple:
            return
        whole, num, den = self.fraction_triple
        signed = -num if whole < 0 else num
        if self.fraction_mode:
            self.entry = f"{whole * den + signed}/{den}"
            self.fraction_mode = False
        else:
            self.entry = f"{whole}⌐{num}/{den}" if whole != 0 else f"{whole * den + signed}/{den}"
            self.fraction_mode = True

    def _toggle_dms(self):
        raw = self.entry
        if "°" in raw:
            v = parse_entry(raw)
            if v is not None:
                self.entry = format_num(v)
                self.fresh_entry = True
            return
        value = self.to_num()
        if not math.isfinite(value):
            return
        sign = "-" if value < 0 else ""
        total_ms = round(abs(value) * 3_600_000)
        degrees = total_ms // 3_600_000
        rem = total_ms % 3_600_000
        minutes = rem // 60_000
        seconds = (rem % 60_000) / 1000.0
        sec_text = f"{seconds:.3f}".rstrip("0").rstrip(".")
        self.entry = f"{sign}{degrees}°{minutes}'{sec_text}\""
        self.fresh_entry = True

    # -- main key dispatch, mirroring press() in CalculatorEngine.kt ---
    def press(self, key):
        if self.shift_armed and key != "SHIFT":
            self.shift_armed = False
            target = _shift_target(key)
            if target is None:
                return self.press(key)
            if target == "PI":
                self.entry, self.fresh_entry = "3.14159265358979", True
            elif target == "E":
                self.entry, self.fresh_entry = "2.71828182845905", True
            elif target == "MC":
                self.memory, self.memory_set = 0.0, False
            elif target == "CLRREG":
                self.variables = {}
                self.store_armed = self.alpha_armed = False
            elif target == "CLRSTAT":
                self.samples, self.regression_samples = [], []
                self.statistics_mode = True
            elif target == "DC":
                self._toggle_dc()
            elif target in ("root", "nPr", "Rec"):
                self._two_operand(target)
            else:
                self._apply_unary(target)
            return
        if key == "SHIFT":
            self.shift_armed = not self.shift_armed
            return
        if key == "ALPHA":
            self.alpha_armed = not self.alpha_armed
            self.store_armed = False
            return
        if key == "STO":
            self.store_armed, self.alpha_armed = True, False
            return
        if key == "HIST":
            self.history_visible = not self.history_visible
            return
        if key == "LAST":
            if self.history:
                _, result, numeric = self.history[-1]
                self.entry, self.ans = result, numeric
                self.fresh_entry = False
                self.pending_op = self.accumulator = self.last_op = None
                self.error_state = self.history_visible = False
            return
        if key == "CLR H":
            self.history, self.history_visible = [], False
            return
        if key == "STAT":
            self.statistics_mode = not self.statistics_mode
            self.regression_mode = False
            return
        if key == "REG":
            self.statistics_mode = True
            self.regression_mode = not self.regression_mode
            return
        if key == "ENG":
            v = self.to_num()
            if v != 0.0 and math.isfinite(v):
                exponent = math.floor(math.log10(abs(v)) / 3.0) * 3
                mantissa = v / (10.0 ** exponent)
                self.entry = f"{format_num(mantissa)}e{int(exponent)}"
                self.fresh_entry = True
            return
        if key == "π":
            self.entry, self.fresh_entry = "3.14159265358979", True
            return
        if key == "e":
            self.entry, self.fresh_entry = "2.71828182845905", True
            return
        if key == "DT":
            if not self.statistics_mode:
                return
            v = self.to_num()
            if not math.isfinite(v):
                return
            if self.regression_mode:
                if "Y" not in self.variables:
                    return
                self.regression_samples = (self.regression_samples + [(v, self.variables["Y"])])[-MAX_STAT_SAMPLES:]
            else:
                self.samples = (self.samples + [v])[-MAX_STAT_SAMPLES:]
            self.fresh_entry = True
            return
        if self.statistics_mode and self.regression_mode and key in ("a", "b", "r", "ŷ"):
            pts = self.regression_samples
            if len(pts) < 2:
                return self._error()
            mx = sum(p[0] for p in pts) / len(pts)
            my = sum(p[1] for p in pts) / len(pts)
            sxx = sum((p[0] - mx) ** 2 for p in pts)
            syy = sum((p[1] - my) ** 2 for p in pts)
            sxy = sum((p[0] - mx) * (p[1] - my) for p in pts)
            if sxx == 0.0 or syy == 0.0:
                return self._error()
            slope = sxy / sxx
            intercept = my - slope * mx
            result = {"a": intercept, "b": slope,
                      "r": sxy / math.sqrt(sxx * syy)}.get(
                          key, intercept + slope * self.to_num())
            self.entry, self.ans, self.fresh_entry = format_num(result), result, True
            return
        if self.statistics_mode and key in ("n", "x̄", "sx", "σx", "Σx"):
            vals = self.samples
            if not vals:
                return self._error()
            mean = sum(vals) / len(vals)
            if key == "n":
                result = float(len(vals))
            elif key == "x̄":
                result = mean
            elif key == "Σx":
                result = sum(vals)
            elif key == "σx":
                result = math.sqrt(sum((v - mean) ** 2 for v in vals) / len(vals))
            else:
                if len(vals) < 2:
                    return self._error()
                result = math.sqrt(sum((v - mean) ** 2 for v in vals) / (len(vals) - 1))
            self.entry, self.ans, self.fresh_entry = format_num(result), result, True
            return
        if key in VARIABLES:
            if self.store_armed:
                self.variables[key] = self.to_num()
                self.store_armed = self.alpha_armed = False
                self.fresh_entry = True
            elif self.alpha_armed:
                self.alpha_armed = False
                if key in self.variables:
                    self.entry = format_num(self.variables[key])
                    self.fresh_entry = False
            return
        if self.error_state and key not in ("AC", "ON"):
            self.entry, self.error_state, self.fresh_entry = "0", False, True
            self.accumulator = self.pending_op = self.latched_fn = None
            self.alpha_armed = self.store_armed = False

        if len(key) == 1 and key.isdigit():
            self.entry = key if self.fresh_entry else self.entry + key
            self.fresh_entry = False
            self.fraction_mode, self.fraction_triple = False, None
        elif key == ".":
            if self.fresh_entry:
                self.entry, self.fresh_entry = "0.", False
            elif "." not in self.entry:
                self.entry += "."
            self.fraction_mode, self.fraction_triple = False, None
        elif key in ("+", "−", "×", "÷", "^"):
            op = {"−": "-", "×": "*", "÷": "/"}.get(key, key)
            self._two_operand(op)
        elif key == "nCr":
            self._two_operand("nCr")
        elif key == "Pol":
            self._two_operand("Pol")
        elif key == "=":
            self._equals()
        elif key in ("AC", "ON"):
            self._reset()
        elif key == "DEL":
            if not self.fresh_entry:
                self.entry = "0" if len(self.entry) <= 1 else self.entry[:-1]
        elif key == "(−)":
            self.entry = self.entry[1:] if self.entry.startswith("-") else "-" + self.entry
        elif key == "a b/c":
            self._toggle_fraction()
        elif key == "°′″":
            self._toggle_dms()
        elif key in ("√", "x²", "x³", "x⁻¹", "log", "ln", "sin", "cos", "tan"):
            self._apply_unary({"√": "sqrt", "x²": "x2", "x³": "x3",
                               "x⁻¹": "inv"}.get(key, key))
        elif key == "Ans":
            self.entry, self.fresh_entry = format_num(self.ans), False
        elif key == "M+":
            self.memory += self.to_num()
            self.memory_set, self.fresh_entry = True, True
        elif key == "M-":
            self.memory -= self.to_num()
            self.memory_set, self.fresh_entry = True, True
        elif key == "RCL":
            if self.memory_set:
                self.entry, self.fresh_entry = format_num(self.memory), False
        elif key == "×10ˣ":
            if "e" not in self.entry:
                self.entry += "e"
                self.fresh_entry = False
        elif key == "MODE":
            self.deg_mode = not self.deg_mode


# ----------------------------------------------------------------------
# Persistence (Android SharedPreferences analogue)
# ----------------------------------------------------------------------

def _state_path():
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return os.path.join(base, "vega-calc", "state.json")


def load_state(calc):
    try:
        with open(_state_path(), encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return
    calc.memory = float(data.get("memory", 0.0))
    calc.memory_set = bool(data.get("memory_set", False))
    calc.variables = {k: float(v) for k, v in data.get("variables", {}).items()
                      if k in VARIABLES}
    calc.history = [(h["expression"], h["result"], float(h["value"]))
                    for h in data.get("history", [])][-50:]
    calc.samples = [float(v) for v in data.get("stat_samples", [])][-MAX_STAT_SAMPLES:]
    calc.regression_samples = [(float(x), float(y)) for x, y in
                               data.get("reg_samples", [])][-MAX_STAT_SAMPLES:]


def save_state(calc):
    path = _state_path()
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump({
                "memory": calc.memory,
                "memory_set": calc.memory_set,
                "variables": calc.variables,
                "history": [{"expression": e, "result": r, "value": v}
                            for e, r, v in calc.history[-50:]],
                "stat_samples": calc.samples[-MAX_STAT_SAMPLES:],
                "reg_samples": [list(p) for p in calc.regression_samples[-MAX_STAT_SAMPLES:]],
            }, fh)
    except OSError:
        pass


GUIDE = [
    ("Getting started", "Tap the number keys to enter a value. Choose an operation, enter the next value, then tap =. AC or ON clears the active calculation and starts a fresh entry. DEL removes the last typed character."),
    ("How calculations work", "Vega uses immediate, left-to-right chained evaluation rather than algebraic operator precedence. For example, 2 + 3 × 4 = gives 20. The current keypad does not provide grouped-expression parsing; Vega does not parse a full typed expression. A result is also stored as Ans."),
    ("Basic and scientific keys", "+, −, ×, ÷ and ^ perform arithmetic. x⁻¹, √, x² and x³ perform reciprocal, square root, square and cube. log and ln are base-10 and natural logarithms. sin, cos and tan use the current angle mode. SHIFT accesses the secondary function printed for a key, including inverse trig, cube root, factorial, 10ˣ and eˣ. nCr calculates combinations; SHIFT + nCr selects permutations. SHIFT + ^ starts an nth-root calculation."),
    ("Angle mode and constants", "MODE switches between DEG and RAD. π and e enter the corresponding constants. SHIFT + ×10ˣ enters π; SHIFT + Ans enters e. The °′″ key converts between decimal degrees and degrees–minutes–seconds where supported."),
    ("Fractions and coordinates", "a b/c toggles fraction display/conversion. SHIFT + a b/c performs the decimal/fraction conversion function. Pol accepts two operands for a polar-style magnitude operation; SHIFT + Pol selects the rectangular conversion workflow. Check the displayed result before using it in another calculation."),
    ("Memory and named registers", "M+ adds the displayed value to independent calculator memory; M− subtracts it. RCL recalls memory. SHIFT + M+ clears memory. To save a value in a named register, tap STO then one of A–F, X or Y. ALPHA then a register recalls it. SHIFT + STO clears named registers. Memory and registers persist between launches."),
    ("Statistics", "Statistical samples are saved between launches. Tap STAT to enter or leave one-variable statistics mode. Enter a sample and tap DT to add it. n gives the sample count, x̄ the mean, sx the sample standard deviation, σx the population standard deviation, and Σx the sum. SHIFT + STAT clears collected statistical data. Up to 5,000 recent samples or regression pairs are retained."),
    ("Linear regression", "Regression pairs are saved between launches. Tap REG to enable regression mode. Store each y-value in register Y, enter the matching x-value, then tap DT to add the pair. With at least two valid points, a returns the intercept, b the slope, r the correlation coefficient, and ŷ evaluates the fitted line at the current x-value."),
    ("Engineering notation", "ENG converts the current non-zero value to engineering notation using an exponent that is a multiple of three. ×10ˣ lets you type an exponent directly."),
    ("History and answers", "HIST shows recent calculations; tap a row to restore its result. LAST recalls the most recent successful result. CLR H clears history. Ans recalls the current answer. History is limited to the latest 50 entries and is saved between launches. Restoring a result does not replay the original key sequence."),
    ("Errors and limitations", "An invalid operation (for example, division by zero or a function outside its domain) displays Math ERROR. Tap a new key or AC/ON to recover. Chained operations are evaluated as entered, left to right. Vega is inspired by classic scientific calculators but does not claim complete fx-82MS compatibility."),
]


# ----------------------------------------------------------------------
# GUI: canvas-drawn to match the Android Compose layout
# ----------------------------------------------------------------------

def key_colour(label):
    is_num = label[:1].isdigit() or label == "."
    if label in ("AC", "ON"):
        return KEY_AC
    if label in ("+", "−", "×", "÷", "=", "^"):
        return KEY_OP
    if is_num:
        return KEY_NUM
    return KEY_FN


def fit_window_size(screen_w, screen_h):
    """Largest Vega window that fits the display, preserving its shape.

    Leave room for the desktop panel/title bar.  The old fixed 892px
    height overflowed common 1366x768 laptop screens.
    """
    usable_w = max(300, int(screen_w) - 32)
    usable_h = max(500, int(screen_h) - 72)
    height = min(892, usable_h)
    width = min(440, usable_w, max(320, round(height * 440 / 892)))
    # If width was constrained by a narrow display, shrink height too.
    if width < round(height * 440 / 892):
        height = min(height, round(width * 892 / 440))
    return width, height


def run_gui():
    import tkinter as tk
    from tkinter import font as tkfont

    calc = Calc()
    load_state(calc)

    root = tk.Tk()
    root.title("Vega Scientific")
    root.configure(bg=BG)
    W, H = fit_window_size(root.winfo_screenwidth(), root.winfo_screenheight())
    root.geometry(f"{W}x{H}")
    root.minsize(300, 500)

    canvas = tk.Canvas(root, bg=BG, highlightthickness=0)
    canvas.pack(fill="both", expand=True)

    def rr(x0, y0, x1, y1, r, **kw):
        pts = [x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y1 - r,
               x1, y1, x1 - r, y1, x0 + r, y1, x0, y1, x0, y1 - r,
               x0, y0 + r, x0, y0]
        return canvas.create_polygon(pts, smooth=True, **kw)

    def show_guide():
        win = tk.Toplevel(root)
        win.title("Vega Scientific · User Guide")
        gw, gh = fit_window_size(root.winfo_screenwidth(), root.winfo_screenheight())
        win.geometry(f"{min(460, gw + 80)}x{min(560, gh)}")
        text = tk.Text(win, wrap="word", padx=14, pady=12)
        text.pack(fill="both", expand=True)
        text.tag_configure("h", font=("TkDefaultFont", 11, "bold"),
                           spacing1=10, spacing3=3)
        text.tag_configure("b", font=("TkDefaultFont", 10))
        for head, body in GUIDE:
            text.insert("end", head + "\n", "h")
            text.insert("end", body + "\n", "b")
        text.configure(state="disabled")
        tk.Button(win, text="Close", command=win.destroy).pack(pady=8)

    def draw():
        canvas.delete("all")
        w = max(canvas.winfo_width(), 300)
        h = max(canvas.winfo_height(), 500)
        scale = max(0.56, min(1.0, w / 440, h / 892))
        compact = scale < 0.88
        pad = max(8, round(12 * scale))
        # Body panel with header + LCD
        body_x0, body_y0, body_x1 = pad, max(6, round(10 * scale)), w - pad
        lcd_h = max(64, round(118 * scale))
        header_h = max(24, round(32 * scale))
        body_h = header_h + lcd_h + max(6, round(10 * scale))
        rr(body_x0, body_y0, body_x1, body_y0 + body_h, 18, fill=BODY, outline="")
        canvas.create_text(body_x0 + max(9, round(14 * scale)), body_y0 + header_h / 2, text="V E G A",
                           anchor="w", fill=TITLE_FG,
                           font=("TkDefaultFont", max(9, round(12 * scale)), "bold"))
        help_id = canvas.create_text(body_x1 - max(9, round(14 * scale)), body_y0 + header_h / 2,
                                     text="HELP  ?", anchor="e", fill=HELP_FG,
                                     font=("TkDefaultFont", max(8, round(10 * scale)), "bold"))
        canvas.tag_bind(help_id, "<Button-1>", lambda _e: show_guide())
        canvas.create_text(body_x1 - max(58, round(78 * scale)), body_y0 + header_h / 2, text="S C I E N T I F I C",
                           anchor="e", fill=SUB_FG, font=("TkDefaultFont", max(6, round(8 * scale))))
        lcd_x0, lcd_y0 = body_x0 + max(6, round(10 * scale)), body_y0 + header_h
        lcd_x1, lcd_y1 = body_x1 - max(6, round(10 * scale)), lcd_y0 + lcd_h
        rr(lcd_x0, lcd_y0, lcd_x1, lcd_y1, 7, fill=LCD, outline="")
        canvas.create_text(lcd_x0 + max(8, round(12 * scale)), lcd_y0 + max(11, round(16 * scale)), text=calc.top_line(),
                           anchor="w", fill=LCD_TEXT,
                           font=("TkFixedFont", max(8, round(11 * scale))))
        entry_font = max(15, round((23 if len(calc.entry) > 13 else 31) * scale))
        canvas.create_text(lcd_x1 - max(8, round(12 * scale)), lcd_y1 - max(8, round(14 * scale)), text=calc.entry,
                           anchor="se", fill=LCD_TEXT,
                           font=("TkFixedFont", entry_font))
        y = body_y0 + body_h + max(5, round(9 * scale))
        # History panel
        if calc.history_visible:
            items = list(reversed(calc.history[-4:]))
            row_h = max(16, round(22 * scale))
            hist_h = max(20, round(26 * scale)) + max(1, len(items)) * row_h + 6
            rr(pad, y, w - pad, y + hist_h, 10, fill=HIST_BG, outline="")
            canvas.create_text(pad + 10, y + max(10, round(14 * scale)), text="CALCULATION HISTORY",
                               anchor="w", fill=HIST_TITLE_FG,
                               font=("TkDefaultFont", max(7, round(9 * scale)), "bold"))
            if not items:
                canvas.create_text(pad + 10, y + max(20, round(26 * scale)) + row_h / 2, text="No calculations yet",
                                   anchor="w", fill=SUB_FG,
                                   font=("TkDefaultFont", 11))
            for i, (expr, result, numeric) in enumerate(items):
                ry = y + max(20, round(26 * scale)) + row_h / 2 + i * row_h
                expr_id = canvas.create_text(pad + 10, ry, text=expr, anchor="w",
                                             fill=SUB_FG, font=("TkDefaultFont", 10))
                res_id = canvas.create_text(w - pad - 10, ry, text=result,
                                            anchor="e", fill=HIST_RESULT_FG,
                                            font=("TkDefaultFont", 11, "bold"))

                def restore(_e, result=result, numeric=numeric):
                    calc.entry, calc.ans = result, numeric
                    calc.fresh_entry = False
                    calc.pending_op = calc.accumulator = calc.last_op = None
                    calc.error_state = calc.history_visible = False
                    draw()

                canvas.tag_bind(expr_id, "<Button-1>", restore)
                canvas.tag_bind(res_id, "<Button-1>", restore)
            y += hist_h + max(5, round(9 * scale))
        # Keypad panel
        footer_h = max(17, round(24 * scale))
        kp_y0, kp_y1 = y, h - footer_h - max(3, round(6 * scale))
        rr(pad, kp_y0, w - pad, kp_y1, 18, fill=KEYPAD, outline="")
        inner = max(4, round(8 * scale))
        gap = max(3, round(5 * scale))
        rows_n = len(ROWS)
        avail_h = (kp_y1 - kp_y0) - 2 * inner
        key_h = (avail_h - gap * (rows_n - 1)) / rows_n
        avail_w = (w - 2 * pad) - 2 * inner
        key_w = (avail_w - gap * 4) / 5
        for r, row in enumerate(ROWS):
            for c, label in enumerate(row):
                x0 = pad + inner + c * (key_w + gap)
                y0 = kp_y0 + inner + r * (key_h + gap)
                x1, y1 = x0 + key_w, y0 + key_h
                is_num = label[:1].isdigit() or label == "."
                radius = max(5, round((9 if is_num else 7) * scale))
                # subtle drop shadow, Android elevation 2dp
                rr(x0, y0 + 2, x1, y1 + 2, radius, fill="#1B1E1C", outline="")
                btn = rr(x0, y0, x1, y1, radius, fill=key_colour(label), outline="")
                if len(label) > 4:
                    fsize = max(7, round(9 * scale))
                elif len(label) > 2:
                    fsize = max(8, round(11 * scale))
                else:
                    fsize = max(10, round(15 * scale))
                weight = "bold" if is_num or label in ("+", "−", "×", "÷", "=", "^") else "normal"
                txt = canvas.create_text((x0 + x1) / 2, (y0 + y1) / 2,
                                         text=label, fill="white",
                                         font=("TkDefaultFont", fsize, weight))

                def press_key(_e, label=label):
                    calc.press(label)
                    save_state(calc)
                    draw()

                canvas.tag_bind(btn, "<Button-1>", press_key)
                canvas.tag_bind(txt, "<Button-1>", press_key)
        canvas.create_text(w / 2, h - footer_h / 2 - 2,
                           text="DEG/RAD · SHIFT functions · register-based operation",
                           anchor="center", fill=FOOTER_FG,
                           font=("TkDefaultFont", max(7, round(9 * scale))))

    keymap = {"Return": "=", "KP_Enter": "=", "equal": "=",
              "BackSpace": "DEL", "Delete": "DEL", "Escape": "AC",
              "asterisk": "×", "slash": "÷", "plus": "+", "minus": "−",
              "period": ".", "asciicircum": "^"}
    for ch in "0123456789":
        keymap[ch] = ch

    def on_key(event):
        label = keymap.get(event.keysym)
        if label is not None:
            calc.press(label)
            save_state(calc)
            draw()

    root.bind("<Key>", on_key)
    canvas.bind("<Configure>", lambda _e: draw())
    root.after(50, draw)
    root.mainloop()
    return 0


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if "--version" in argv or "-V" in argv:
        print(f"vega-calc-gui {VERSION}")
        return 0
    if "--help" in argv or "-h" in argv:
        print("Vega Scientific GUI - matches the Android original.\n"
              "Keystroke calculator, left to right: 2 + 3 x 4 = is 20.\n"
              "SHIFT arms second functions; MODE toggles DEG/RAD.")
        return 0
    return run_gui()


if __name__ == "__main__":
    sys.exit(main())
