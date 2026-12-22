# Vega Scientific 1.1.0


<!-- payhip-funnel -->
> **▶ Get Vega-Calc ready to use:** [Buy on Payhip — instant download](https://payhip.com/b/OXF5G?utm_source=github&utm_medium=readme&utm_campaign=vega-calc) · Support: amexsimoes@gmail.com
> Prefer building from source? This repo has you covered — see the install/build docs below.
<!-- /payhip-funnel -->

Vega is an Android scientific calculator with a Casio fx-82MS-inspired,
keystroke-driven interface and a register-based calculation model.

## 1.1.0 changes

- Tightened strict numeric parsing so an incomplete minus sign (`-`) is rejected instead of being treated as zero; the genuinely empty display remains zero.
- Reworked decimal-to-DMS rounding to use integer milliarcseconds before decomposition. Rounding now carries correctly across seconds, minutes, and degree boundaries.
- Expanded engine regression coverage for inverse-trigonometric domains, factorial/reciprocal boundaries, DEG/RAD sine behaviour, and DMS round trips.
- Retained persistent statistical datasets, the offline User Guide, and the Vega launcher identity.

## 1.0.0 changes

- Persisted one-variable statistics samples and linear-regression point pairs in app preferences so collected data survives app restarts.
- Added safe decoding for saved numeric datasets; malformed or non-finite entries are ignored rather than loaded into calculations.
- Bounded each statistics dataset to the latest 5,000 samples/pairs to prevent unbounded preference growth.
- Extended direct Kotlin engine smoke checks for the statistics mean, regression slope, and sample cap.
- Retained the offline in-app User Guide and the Vega launcher identity.

## 0.9.0 changes

- Made numeric-entry parsing strict. Incomplete scientific notation (such as `2e`), malformed fractions, zero denominators, invalid DMS values, and non-finite parsed values are rejected instead of silently becoming zero.
- Invalid numeric input now propagates to the calculator error path when an operation is attempted, preventing incorrect calculations from plausible-looking zero substitutions.
- Expanded the direct Kotlin engine smoke suite with parser-validity and malformed-input regression checks.
- Preserved the offline in-app User Guide and new Vega launcher identity from 0.8.0.
- Advanced the Android version to 0.9.0.

## 0.8.0 changes

- Added an in-app User Guide, opened from the HELP control in the calculator header. It explains operation entry, left-to-right evaluation, scientific functions, angle modes, fractions, coordinates, memory, registers, statistics, regression, engineering notation, history, and error recovery.
- Replaced the previous launcher artwork with a new Vega-themed astronomical calculator icon across legacy density assets and Android adaptive-icon resources.
- Updated the displayed app name to Vega Scientific and advanced the Android version to 0.8.0.

## 0.7.0 changes

- Extracted calculator state, formatting, key handling, and calculation operations
  from the Compose activity into `CalculatorEngine.kt`.
- Kept the engine free of Android and Compose dependencies. The Android UI now
  delegates key transitions to the same engine used by the JVM regression tests.
- Added JVM unit tests for arithmetic, left-to-right chained operations, repeated
  equals, division-by-zero errors, AC state preservation, and history bounds.
- Added `scripts/test-engine.sh` for compiling and running the engine smoke tests
  directly with `kotlinc`, without launching Android or downloading Gradle.
- Replaced the old standalone Python calculator simulation with a compatibility
  launcher that tests the actual production Kotlin engine.
- Preserved the 0.6.0 calculation history, persistent memory and registers,
  statistics, regression, DMS, fraction, and engineering-notation workflows.

## Calculation model

The engine is keystroke-driven and evaluates chained operations immediately from
left to right. It is not an algebraic-precedence expression parser: for example,
`2 + 3 × 4 =` produces `20`, not `14`.

## Linux (1.2.0)

`linux/` holds the Linux port: a desktop keypad GUI (`vega-calc-gui`,
Python/Tkinter, in the application menu) plus the dependency-free Rust
CLI (`vega-calc`), same keystroke engine, same left-to-right model.
See [`linux/README.md`](linux/README.md). Installs published by the
author: Snap Store (`sudo snap install vega-calc`, GUI by default, CLI
as `vega-calc.vega-calc-cli`) and the author's openSUSE OBS home
project (`home:Albucasis`, Leap 16.0 / Tumbleweed).

`LAST` recalls the latest successful result; selecting a history row restores that
result. Neither action reconstructs and re-executes the original key sequence.

## Engine tests

Run the pure Kotlin engine checks with:

```bash
./scripts/test-engine.sh
```

or use the compatibility entry point:

```bash
python3 test_calc.py
```

The smoke checks compile `CalculatorEngine.kt` directly with `kotlinc` and exercise the
same production key-transition function used by the Android screen. The five JUnit tests are included in the Android test source set; they were not run through Gradle in this environment. The 1.0.0
release reran all thirteen engine smoke checks successfully and parsed all Android XML
resource files successfully. They do not
verify Android packaging, Compose rendering, persistence across process death, or
device-specific behaviour.

## Android build

Open this directory in Android Studio and build the `app` module, or run:

```bash
./gradlew assembleDebug
```

Android compilation and emulator/device testing must still be performed in an
Android SDK environment. A 1.1.0 `assembleDebug` attempt could not start because
the Gradle wrapper could not resolve `services.gradle.org` (`UnknownHostException`).
This is an environment/network limitation; it is not a successful Android build.

## Verification status

- Pure Kotlin engine compilation: verified for this release.
- Engine smoke tests: verified; see the ten checks above.
- Gradle Android build: not verified in this environment.
- Emulator/device runtime: not verified.
- 0.8.0 UI source and launcher-resource structural checks: verified; Android UI compilation is not verified.

## In-app documentation

The User Guide is available from the `HELP ?` control in the calculator header. It is bundled with the app and works offline. The guide describes the current key workflows and explicitly documents left-to-right evaluation and the current compatibility limits.

## Install

- **APK from Releases:** download the APK attached to a release on the
  [Releases page](../../releases) and open it on your Android device
  (allow installation from your browser/file manager when prompted).
  CI-built APKs are unsigned (release build) or debug-signed (fallback) —
  no signing key is stored in CI — so sign with your own key before
  redistributing if needed.
- **Build from source:** requires JDK 17 and the Android SDK; run
  `./gradlew assembleDebug` (or `gradle assembleDebug` if no wrapper is
  present) and install `app/build/outputs/apk/debug/app-debug.apk`.
