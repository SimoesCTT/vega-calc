//! Vega Scientific — Linux CLI port.
//!
//! A keystroke-driven, register-based calculator modelled on the Android
//! Vega Scientific engine (Casio fx-82MS style). There is deliberately NO
//! expression parser and NO algebraic precedence: chained operations
//! evaluate immediately, left to right, exactly as physical keys would.
//! `2 + 3 x 4 =` is 20, not 14.

use std::io::{self, BufRead, IsTerminal, Write};

#[derive(Clone, Debug)]
pub struct Calc {
    pub entry: String,
    pub accumulator: Option<f64>,
    pub pending_op: Option<String>,
    pub last_op: Option<String>,
    pub last_operand: f64,
    pub ans: f64,
    pub deg_mode: bool,
    pub fresh_entry: bool,
    pub error_state: bool,
    pub shift_armed: bool,
    pub latched_fn: Option<String>,
    pub memory: f64,
    pub memory_set: bool,
    pub polar_theta: f64,
    pub history: Vec<(String, String)>,
}

impl Default for Calc {
    fn default() -> Self {
        Calc {
            entry: "0".into(),
            accumulator: None,
            pending_op: None,
            last_op: None,
            last_operand: 0.0,
            ans: 0.0,
            deg_mode: true,
            fresh_entry: true,
            error_state: false,
            shift_armed: false,
            latched_fn: None,
            memory: 0.0,
            memory_set: false,
            polar_theta: 0.0,
            history: Vec::new(),
        }
    }
}

pub fn parse_entry(raw: &str) -> Option<f64> {
    let raw = raw.trim();
    if raw.is_empty() {
        return Some(0.0);
    }
    if raw == "-" {
        return None;
    }
    if let Some(pos) = raw.find('/') {
        let (n, d) = raw.split_at(pos);
        let num: f64 = n.parse().ok()?;
        let den: f64 = d[1..].parse().ok()?;
        if den == 0.0 {
            return None;
        }
        return Some(num / den);
    }
    // Rust's parser rejects incomplete exponents such as "2e".
    raw.parse::<f64>().ok().filter(|v| v.is_finite())
}

pub fn format_num(v: f64) -> String {
    if !v.is_finite() {
        return "Math ERROR".into();
    }
    if v == 0.0 {
        return "0".into();
    }
    if v.abs() >= 1e10 || v.abs() < 1e-9 {
        return format!("{:.9e}", v);
    }
    if v == v.trunc() && v.abs() < 9.007_199_254_740_992e15 {
        return format!("{}", v as i64);
    }
    // 10 significant digits, trailing zeros stripped (matches Android).
    let s = format!("{:.10}", v);
    let s = s.trim_end_matches('0').trim_end_matches('.').to_string();
    // Re-round to 10 significant figures for large fractional parts.
    if s.replace(['-', '.'], "").trim_start_matches('0').len() > 10 {
        let exp = v.abs().log10().floor() as i32;
        let decimals = (9 - exp).max(0) as usize;
        let s2 = format!("{:.*}", decimals, v);
        return s2.trim_end_matches('0').trim_end_matches('.').to_string();
    }
    s
}

fn comb(n: i64, r: i64) -> f64 {
    if r < 0 || r > n {
        return 0.0;
    }
    let mut res = 1.0;
    for i in 1..=r {
        res = res * (n - i + 1) as f64 / i as f64;
    }
    res
}
fn perm(n: i64, r: i64) -> f64 {
    if r < 0 || r > n {
        return 0.0;
    }
    let mut res = 1.0;
    for i in 0..r {
        res *= (n - i) as f64;
    }
    res
}

fn calc_op(a: f64, b: f64, op: &str) -> Option<f64> {
    match op {
        "+" => Some(a + b),
        "-" => Some(a - b),
        "*" => Some(a * b),
        "/" => {
            if b == 0.0 {
                None
            } else {
                Some(a / b)
            }
        }
        "^" => Some(a.powf(b)),
        "nCr" | "nPr" => {
            if a < 0.0 || b < 0.0 || b > a || a != a.floor() || b != b.floor() || a > 170.0 {
                None
            } else if op == "nCr" {
                Some(comb(a as i64, b as i64))
            } else {
                Some(perm(a as i64, b as i64))
            }
        }
        "root" => {
            if b == 0.0 {
                None
            } else if a < 0.0 && b % 2.0 != 0.0 {
                Some(-((-a).powf(1.0 / b)))
            } else {
                Some(a.powf(1.0 / b))
            }
        }
        "Pol" => Some(a.hypot(b)),
        _ => None,
    }
}

fn evaluate(f: &str, x: f64, deg: bool) -> Option<f64> {
    let to_rad = |v: f64| if deg { v.to_radians() } else { v };
    let from_rad = |v: f64| if deg { v.to_degrees() } else { v };
    match f {
        "sqrt" => {
            if x < 0.0 {
                None
            } else {
                Some(x.sqrt())
            }
        }
        "cbrt" => Some(x.cbrt()),
        "x2" => Some(x * x),
        "x3" => Some(x * x * x),
        "inv" => {
            if x == 0.0 {
                None
            } else {
                Some(1.0 / x)
            }
        }
        "log" => {
            if x <= 0.0 {
                None
            } else {
                Some(x.log10())
            }
        }
        "ln" => {
            if x <= 0.0 {
                None
            } else {
                Some(x.ln())
            }
        }
        "10x" => Some(10f64.powf(x)),
        "ex" => Some(x.exp()),
        "sin" => Some(to_rad(x).sin()),
        "cos" => Some(to_rad(x).cos()),
        "tan" => Some(to_rad(x).tan()),
        "asin" => {
            if x.abs() > 1.0 {
                None
            } else {
                Some(from_rad(x.asin()))
            }
        }
        "acos" => {
            if x.abs() > 1.0 {
                None
            } else {
                Some(from_rad(x.acos()))
            }
        }
        "atan" => Some(from_rad(x.atan())),
        "fact" => {
            if x < 0.0 || x != x.floor() || x > 170.0 {
                None
            } else {
                let mut r = 1.0;
                let mut i = x as i64;
                while i > 1 {
                    r *= i as f64;
                    i -= 1;
                }
                Some(r)
            }
        }
        _ => None,
    }
}

fn shift_target(key: &str) -> Option<&'static str> {
    match key {
        "x2" => Some("sqrt"),
        "x3" | "sqrt" => Some("cbrt"),
        "log" => Some("10x"),
        "ln" => Some("ex"),
        "sin" => Some("asin"),
        "cos" => Some("acos"),
        "tan" => Some("atan"),
        "inv" => Some("fact"),
        "^" => Some("root"),
        "nCr" => Some("nPr"),
        "Pol" => Some("Rec"),
        "exp" => Some("PI"),
        "Ans" => Some("E"),
        "M+" => Some("MC"),
        _ => None,
    }
}

impl Calc {
    fn to_num(&self) -> f64 {
        parse_entry(&self.entry).unwrap_or(f64::NAN)
    }
    fn error(&mut self) {
        self.entry = "Math ERROR".into();
        self.error_state = true;
        self.fresh_entry = true;
        self.latched_fn = None;
    }
    fn set_result(&mut self, r: f64, expr: String) {
        self.entry = format_num(r);
        self.ans = r;
        self.fresh_entry = true;
        self.latched_fn = None;
        self.history.push((expr, format_num(r)));
        if self.history.len() > 50 {
            self.history.remove(0);
        }
    }
    fn apply_latched(&mut self) {
        if let Some(f) = self.latched_fn.take() {
            match evaluate(&f, self.to_num(), self.deg_mode) {
                Some(r) if r.is_finite() => {
                    self.entry = format_num(r);
                    self.fresh_entry = true;
                }
                _ => self.error(),
            }
        }
    }
    fn apply_unary(&mut self, f: &str) {
        if self.fresh_entry {
            // Prefix: latch the function, wait for the operand (Casio style).
            self.latched_fn = Some(f.to_string());
            return;
        }
        let x = self.to_num();
        match evaluate(f, x, self.deg_mode) {
            Some(r) if r.is_finite() => {
                let expr = format!("{}({})", f, format_num(x));
                self.set_result(r, expr);
            }
            _ => self.error(),
        }
    }
    fn two_operand(&mut self, op: &str) {
        if self.latched_fn.is_some() {
            self.apply_latched();
        }
        if self.pending_op.is_some() {
            self.equals();
        }
        if !self.error_state {
            self.accumulator = Some(self.to_num());
            self.pending_op = Some(op.to_string());
            self.fresh_entry = true;
            self.latched_fn = None;
        }
    }
    fn equals(&mut self) {
        if self.latched_fn.is_some() {
            self.apply_latched();
            if self.error_state {
                return;
            }
        }
        if self.pending_op.is_none() && self.last_op.is_none() {
            self.ans = self.to_num();
            self.fresh_entry = true;
            return;
        }
        if let Some(op) = self.pending_op.clone() {
            let a = self.accumulator.unwrap_or(0.0);
            let b = self.to_num();
            if op == "Rec" {
                let theta = if self.deg_mode { b.to_radians() } else { b };
                let x = a * theta.cos();
                self.polar_theta = a * theta.sin();
                self.pending_op = None;
                self.accumulator = None;
                self.last_op = None;
                self.set_result(x, format!("Rec({}, {})", format_num(a), format_num(b)));
                return;
            }
            match calc_op(a, b, &op) {
                Some(r) if r.is_finite() => {
                    if op == "Pol" {
                        let mut th = b.atan2(a);
                        if self.deg_mode {
                            th = th.to_degrees();
                        }
                        self.polar_theta = th;
                        self.last_op = None;
                    } else {
                        self.last_op = Some(op.clone());
                        self.last_operand = b;
                    }
                    self.pending_op = None;
                    self.accumulator = None;
                    self.set_result(r, format!("{} {} {}", format_num(a), op, format_num(b)));
                }
                _ => self.error(),
            }
            return;
        }
        if let Some(op) = self.last_op.clone() {
            // Repeated equals reapplies the last operation.
            let a = self.to_num();
            match calc_op(a, self.last_operand, &op) {
                Some(r) if r.is_finite() => {
                    let expr = format!("{} {} {}", format_num(a), op, format_num(self.last_operand));
                    self.set_result(r, expr);
                }
                _ => self.error(),
            }
        }
    }
    fn reset(&mut self) {
        let keep = (self.ans, self.deg_mode, self.memory, self.memory_set, self.history.clone());
        *self = Calc::default();
        self.ans = keep.0;
        self.deg_mode = keep.1;
        self.memory = keep.2;
        self.memory_set = keep.3;
        self.history = keep.4;
    }

    /// Press one calculator key. Keys: 0-9 . + - * / ^ = ac del neg sqrt x2
    /// x3 inv log ln sin cos tan asin acos atan fact pi e ans m+ m- rcl mc
    /// mode shift ncr npr root pol rec eng exp theta hist
    pub fn press(&mut self, key: &str) {
        if self.shift_armed && key != "shift" {
            self.shift_armed = false;
            match shift_target(key) {
                None => return self.press(key),
                Some("PI") => {
                    self.entry = "3.14159265358979".into();
                    self.fresh_entry = true;
                    return;
                }
                Some("E") => {
                    self.entry = "2.71828182845905".into();
                    self.fresh_entry = true;
                    return;
                }
                Some("MC") => {
                    self.memory = 0.0;
                    self.memory_set = false;
                    return;
                }
                Some(op @ ("root" | "nPr" | "Rec")) => return self.two_operand(op),
                Some(f) => return self.apply_unary(f),
            }
        }
        if self.error_state && key != "ac" {
            self.entry = "0".into();
            self.error_state = false;
            self.fresh_entry = true;
            self.accumulator = None;
            self.pending_op = None;
            self.latched_fn = None;
        }
        match key {
            "shift" => self.shift_armed = !self.shift_armed,
            "ac" => self.reset(),
            "mode" => self.deg_mode = !self.deg_mode,
            "=" => self.equals(),
            "+" | "-" | "*" | "/" | "^" => self.two_operand(key),
            "nCr" | "nPr" | "Pol" | "Rec" | "root" => self.two_operand(key),
            "del" => {
                if !self.fresh_entry {
                    if self.entry.len() <= 1 {
                        self.entry = "0".into();
                    } else {
                        self.entry.pop();
                    }
                }
            }
            "neg" => {
                if let Some(rest) = self.entry.strip_prefix('-') {
                    self.entry = rest.to_string();
                } else {
                    self.entry = format!("-{}", self.entry);
                }
            }
            "." => {
                if self.fresh_entry {
                    self.entry = "0.".into();
                    self.fresh_entry = false;
                } else if !self.entry.contains('.') {
                    self.entry.push('.');
                }
            }
            "pi" => {
                self.entry = "3.14159265358979".into();
                self.fresh_entry = true;
            }
            "e" => {
                self.entry = "2.71828182845905".into();
                self.fresh_entry = true;
            }
            "ans" => {
                self.entry = format_num(self.ans);
                self.fresh_entry = false;
            }
            "theta" => {
                self.entry = format_num(self.polar_theta);
                self.fresh_entry = false;
            }
            "m+" => {
                self.memory += self.to_num();
                self.memory_set = true;
                self.fresh_entry = true;
            }
            "m-" => {
                self.memory -= self.to_num();
                self.memory_set = true;
                self.fresh_entry = true;
            }
            "rcl" => {
                if self.memory_set {
                    self.entry = format_num(self.memory);
                    self.fresh_entry = false;
                }
            }
            "mc" => {
                self.memory = 0.0;
                self.memory_set = false;
            }
            "exp" => {
                if !self.entry.contains('e') {
                    self.entry.push('e');
                    self.fresh_entry = false;
                }
            }
            "eng" => {
                let v = self.to_num();
                if v != 0.0 && v.is_finite() {
                    let exponent = (v.abs().log10() / 3.0).floor() * 3.0;
                    let mantissa = v / 10f64.powf(exponent);
                    self.entry = format!("{}e{}", format_num(mantissa), exponent as i64);
                    self.fresh_entry = true;
                }
            }
            "frac" => {
                if let Some((n, d)) = approximate_fraction(self.to_num()) {
                    self.entry = format!("{}/{}", n, d);
                    self.fresh_entry = true;
                }
            }
            "sqrt" | "x2" | "x3" | "inv" | "log" | "ln" | "sin" | "cos" | "tan" | "asin"
            | "acos" | "atan" | "fact" | "cbrt" => self.apply_unary(key),
            k if k.len() == 1 && k.chars().next().unwrap().is_ascii_digit() => {
                if self.fresh_entry {
                    self.entry = k.to_string();
                    self.fresh_entry = false;
                } else {
                    self.entry.push_str(k);
                }
            }
            _ => {}
        }
    }

    pub fn display(&self) -> String {
        let mode = if self.deg_mode { "D" } else { "R" };
        match (&self.accumulator, &self.pending_op) {
            (Some(a), Some(op)) => format!("[{} {} {}] {}", mode, format_num(*a), op, self.entry),
            _ => format!("[{}] {}", mode, self.entry),
        }
    }
}

fn approximate_fraction(v: f64) -> Option<(i64, i64)> {
    if !v.is_finite() {
        return None;
    }
    let sign = if v < 0.0 { -1 } else { 1 };
    let (mut h0, mut h1, mut k0, mut k1) = (0i64, 1i64, 1i64, 0i64);
    let mut x = v.abs();
    for _ in 0..64 {
        let a = x.floor() as i64;
        let h2 = a.checked_mul(h1)?.checked_add(h0)?;
        let k2 = a.checked_mul(k1)?.checked_add(k0)?;
        if k2 > 1_000_000 {
            return Some((sign * h1, k1));
        }
        h0 = h1;
        h1 = h2;
        k0 = k1;
        k1 = k2;
        let frac = x - a as f64;
        if frac < 1e-12 {
            return Some((sign * h1, k1));
        }
        x = 1.0 / frac;
    }
    Some((sign * h1, k1))
}

const WORD_KEYS: &[&str] = &[
    "asin", "acos", "atan", "sqrt", "cbrt", "fact", "shift", "mode", "theta", "hist", "frac",
    "eng", "exp", "ans", "rcl", "sin", "cos", "tan", "log", "ln", "inv", "neg", "del", "ncr",
    "npr", "root", "pol", "rec", "ac", "mc", "pi", "x2", "x3", "m+", "m-", "e",
];

fn canonical(word: &str) -> Option<String> {
    let w = word.to_ascii_lowercase();
    match w.as_str() {
        "ncr" => Some("nCr".into()),
        "npr" => Some("nPr".into()),
        "pol" => Some("Pol".into()),
        "rec" => Some("Rec".into()),
        _ if WORD_KEYS.contains(&w.as_str()) => Some(w),
        _ => None,
    }
}

/// Split a keystroke line into keys. Accepts spaced keys ("2 + 3 x 4 ="),
/// compact sequences ("2+3x4="), and function words ("sin 30 =", "sqrt9=").
/// This tokenises keystrokes only; it never parses an expression tree.
pub fn tokenise(line: &str) -> Vec<String> {
    let mut keys = Vec::new();
    let chars: Vec<char> = line.chars().collect();
    let mut i = 0;
    while i < chars.len() {
        let c = chars[i];
        if c.is_whitespace() || c == ',' {
            i += 1;
            continue;
        }
        if c.is_ascii_digit() || c == '.' {
            keys.push(c.to_string());
            i += 1;
            continue;
        }
        match c {
            '+' | '-' | '/' | '^' | '=' => {
                keys.push(c.to_string());
                i += 1;
            }
            '*' => {
                keys.push("*".into());
                i += 1;
            }
            'x' | 'X'
                if !(i + 1 < chars.len()
                    && (chars[i + 1] == '2' || chars[i + 1] == '3')
                    && (i == 0 || chars[i - 1].is_whitespace())) =>
            {
                keys.push("*".into());
                i += 1;
            }
            '×' => {
                keys.push("*".into());
                i += 1;
            }
            '÷' => {
                keys.push("/".into());
                i += 1;
            }
            '−' => {
                keys.push("-".into());
                i += 1;
            }
            'π' => {
                keys.push("pi".into());
                i += 1;
            }
            '√' => {
                keys.push("sqrt".into());
                i += 1;
            }
            '!' => {
                keys.push("fact".into());
                i += 1;
            }
            _ if c.is_ascii_alphabetic() => {
                let rest: String = chars[i..].iter().collect::<String>().to_ascii_lowercase();
                let mut matched: Option<&str> = None;
                for w in WORD_KEYS {
                    if rest.starts_with(w) && matched.map_or(true, |m| w.len() > m.len()) {
                        matched = Some(w);
                    }
                }
                match matched {
                    Some(w) => {
                        if let Some(k) = canonical(w) {
                            keys.push(k);
                        }
                        i += w.len();
                    }
                    None => {
                        i += 1;
                    }
                }
            }
            _ => i += 1,
        }
    }
    keys
}

pub fn run_keys(calc: &mut Calc, line: &str) -> String {
    for key in tokenise(line) {
        if key == "hist" {
            continue;
        }
        calc.press(&key);
    }
    calc.display()
}

const HELP: &str = "\
Vega Scientific 1.3.1 — keystroke calculator for Linux
No expression parser, no precedence: keys evaluate left to right.
  2+3x4=        -> 20   (not 14)

Usage:
  vega-calc                 interactive keystroke REPL
  vega-calc \"2+3x4=\"        run one keystroke sequence, print display
  echo \"sin 30 =\" | vega-calc   read keystroke lines from stdin

Keys: 0-9 . + - x / ^ = ac del neg sqrt x2 x3 inv log ln sin cos tan
      asin acos atan fact(!) pi e ans m+ m- rcl mc mode(DEG/RAD) shift
      ncr npr root pol rec theta eng exp frac hist quit
Shift: shift sin = asin, shift inv = factorial, shift ^ = x-root,
       shift ncr = nPr, shift pol = Rec, shift exp = pi, shift ans = e.
Unary keys latch when pressed before a number (sin 30 =) and apply
immediately after one (30 sin). Repeated = reapplies the last operation.
";

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    if args.iter().any(|a| a == "--help" || a == "-h") {
        print!("{}", HELP);
        return;
    }
    if args.iter().any(|a| a == "--version" || a == "-V") {
        println!("vega-calc 1.3.1");
        return;
    }
    let mut calc = Calc::default();
    if !args.is_empty() {
        println!("{}", run_keys(&mut calc, &args.join(" ")));
        return;
    }
    let stdin = io::stdin();
    let interactive = stdin.is_terminal();
    if interactive {
        println!("Vega Scientific 1.3.1 — keystrokes, left to right. Type 'help' or 'quit'.");
    }
    let mut lines = stdin.lock().lines();
    loop {
        if interactive {
            print!("vega {} > ", calc.display());
            let _ = io::stdout().flush();
        }
        match lines.next() {
            None => break,
            Some(Ok(line)) => {
                let t = line.trim().to_ascii_lowercase();
                if t == "quit" || t == "exit" {
                    break;
                }
                if t == "help" {
                    print!("{}", HELP);
                    continue;
                }
                if t == "hist" {
                    for (expr, res) in &calc.history {
                        println!("{} = {}", expr, res);
                    }
                    continue;
                }
                println!("{}", run_keys(&mut calc, &line));
            }
            Some(Err(_)) => break,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn run(line: &str) -> String {
        let mut c = Calc::default();
        run_keys(&mut c, line);
        c.entry
    }

    #[test]
    fn left_to_right_no_precedence() {
        assert_eq!(run("2+3x4="), "20");
        assert_eq!(run("2 + 3 x 4 ="), "20");
        assert_eq!(run("10-2x3="), "24");
    }
    #[test]
    fn basic_arithmetic() {
        assert_eq!(run("7+8="), "15");
        assert_eq!(run("7-10="), "-3");
        assert_eq!(run("6x7="), "42");
        assert_eq!(run("22/7="), "3.142857143");
        assert_eq!(run("2^10="), "1024");
    }
    #[test]
    fn repeated_equals() {
        assert_eq!(run("2+3==="), "11");
        assert_eq!(run("100/2==="), "12.5");
    }
    #[test]
    fn division_by_zero_errors_and_recovers() {
        assert_eq!(run("1/0="), "Math ERROR");
        assert_eq!(run("1/0=5+5="), "10");
    }
    #[test]
    fn trig_degrees_default() {
        assert_eq!(run("sin 30 ="), "0.5");
        assert_eq!(run("30 sin"), "0.5");
        assert_eq!(run("cos 60 ="), "0.5");
        assert_eq!(run("tan 45 ="), "1");
    }
    #[test]
    fn trig_radians_mode() {
        assert_eq!(run("mode 1.5707963268 sin"), "1");
    }
    #[test]
    fn inverse_trig_and_domain() {
        assert_eq!(run("asin 0.5 ="), "30");
        assert_eq!(run("shift sin 0.5 ="), "30");
        assert_eq!(run("asin 2 ="), "Math ERROR");
    }
    #[test]
    fn roots_powers_reciprocal() {
        assert_eq!(run("sqrt 9 ="), "3");
        assert_eq!(run("9 sqrt"), "3");
        assert_eq!(run("sqrt9="), "3");
        assert_eq!(run("5 x2"), "25");
        assert_eq!(run("2 x3"), "8");
        assert_eq!(run("4 inv"), "0.25");
        assert_eq!(run("0 inv"), "Math ERROR");
        assert_eq!(run("27 cbrt"), "3");
    }
    #[test]
    fn logs() {
        assert_eq!(run("log 1000 ="), "3");
        assert_eq!(run("ln e ="), "1");
        assert_eq!(run("log 0 ="), "Math ERROR");
    }
    #[test]
    fn factorial() {
        assert_eq!(run("5 fact"), "120");
        assert_eq!(run("5!"), "120");
        assert_eq!(run("shift inv 5 ="), "120");
        assert_eq!(run("1 neg fact"), "Math ERROR");
    }
    #[test]
    fn combinatorics() {
        assert_eq!(run("5 ncr 2 ="), "10");
        assert_eq!(run("5 npr 2 ="), "20");
        assert_eq!(run("2 ncr 5 ="), "Math ERROR");
    }
    #[test]
    fn nth_root() {
        assert_eq!(run("27 root 3 ="), "3");
        assert_eq!(run("27 shift ^ 3 ="), "3");
    }
    #[test]
    fn memory_and_ans() {
        assert_eq!(run("5 m+ ac rcl"), "5");
        assert_eq!(run("5 m+ 3 m+ rcl"), "8");
        assert_eq!(run("2+3= ans x 4 ="), "20");
        assert_eq!(run("5 m+ mc ac rcl"), "0");
    }
    #[test]
    fn ac_preserves_memory_and_mode() {
        assert_eq!(run("mode 5 m+ ac rcl"), "5");
    }
    #[test]
    fn constants() {
        assert_eq!(run("pi"), "3.14159265358979");
        assert_eq!(run("shift exp"), "3.14159265358979");
    }
    #[test]
    fn polar_rectangular() {
        let mut c = Calc::default();
        run_keys(&mut c, "3 pol 4 =");
        assert_eq!(c.entry, "5");
        run_keys(&mut c, "theta");
        assert_eq!(c.entry, "53.13010235");
        assert_eq!(run("5 rec 0 ="), "5");
    }
    #[test]
    fn fraction_and_eng() {
        assert_eq!(run("0.75 frac"), "3/4");
        assert_eq!(run("1234567 eng"), "1.234567e6");
    }
    #[test]
    fn strict_parsing() {
        assert_eq!(parse_entry("-"), None);
        assert_eq!(parse_entry("2e"), None);
        assert_eq!(parse_entry(""), Some(0.0));
        assert_eq!(parse_entry("3/4"), Some(0.75));
        assert_eq!(parse_entry("1/0"), None);
    }
    #[test]
    fn formatting() {
        assert_eq!(format_num(0.0), "0");
        assert_eq!(format_num(20.0), "20");
        assert_eq!(format_num(1.0 / 3.0), "0.3333333333");
        assert!(format_num(1e11).contains('e'));
    }
    #[test]
    fn del_and_neg() {
        assert_eq!(run("123 del"), "12");
        assert_eq!(run("5 neg"), "-5");
        assert_eq!(run("5 neg neg"), "5");
    }
    #[test]
    fn history_bounded() {
        let mut c = Calc::default();
        for _ in 0..60 {
            run_keys(&mut c, "1+1=");
        }
        assert!(c.history.len() <= 50);
    }
    #[test]
    fn chained_mixed() {
        // ((2+3) x 4) ^ 2 = 400, strictly left to right
        assert_eq!(run("2+3x4^2="), "400");
    }
}
