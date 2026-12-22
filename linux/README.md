# Vega Scientific — Linux

Linux port of [Vega Scientific for Android](https://github.com/SimoesCTT/vega-calc),
the Casio fx-82MS-style scientific calculator by SimoesCTT (Americo Simoes).
Same calculation model. The CLI is dependency-free Rust; the desktop GUI
is standard-library Python/Tkinter driving the identical keystroke engine.
Version 1.3.1: GUI scales to fit the screen height (the fixed 892px
window overflowed laptop displays). 1.3.0 rebuilt the desktop GUI to match the Android original exactly
(14 rows x 5 keys, same colours, registers, statistics and regression).
1.2.0 added the first GUI; 1.1.0 shipped CLI only.

## The model

Vega is a **keystroke state machine**. There is no expression parser and no
algebraic precedence: chained operations evaluate immediately, left to right,
exactly as physical keys would.

```
$ vega-calc "2+3x4="
[D] 20
```

Not 14. That is the point.

## Usage

```bash
vega-calc-gui                # desktop keypad GUI (also in the app menu)
vega-calc                    # interactive keystroke REPL
vega-calc "sin 30 ="         # one keystroke sequence
echo "2+3x4=" | vega-calc    # keystroke lines from stdin
```

Keys: `0-9 . + - x / ^ = ac del neg sqrt x2 x3 inv log ln sin cos tan asin
acos atan fact(!) pi e ans m+ m- rcl mc mode shift ncr npr root pol rec
theta eng exp frac hist`

- Unary keys latch when pressed before a number (`sin 30 =`) and apply
  immediately after one (`30 sin`), as on the Android app.
- `shift sin` is asin, `shift inv` is factorial, `shift ^` is x-root,
  `shift ncr` is nPr, `shift pol` is Rec, `shift exp` is π, `shift ans` is e.
- Repeated `=` reapplies the last operation. `mode` toggles DEG/RAD.
- Memory (`m+`/`m-`/`rcl`/`mc`), Ans, polar/rectangular conversion with
  `theta` recall, fractions and engineering notation included.

## Install

Snap (once published by the author):

```bash
sudo snap install vega-calc
vega-calc                    # GUI; CLI is vega-calc.vega-calc-cli
```

openSUSE (author's OBS home project):

```bash
sudo zypper addrepo https://download.opensuse.org/repositories/home:/Albucasis/16.0/home:Albucasis.repo
sudo zypper refresh
sudo zypper install vega-calc
```

From source:

```bash
cargo build --release
./target/release/vega-calc "2+3x4="
```

## Android original

The Android app (Kotlin + Jetpack Compose) lives in the same repository:
https://github.com/SimoesCTT/vega-calc — APKs on its Releases page, also
published on itch.io and RuStore.

## Licence

Vega Calc Source-Available Licence 1.0 (see `LICENSE`). Individual use is
open; Linux distributions may not package or redistribute Vega Calc without
the author's prior written permission. The Snap Store package is published
by the author.
