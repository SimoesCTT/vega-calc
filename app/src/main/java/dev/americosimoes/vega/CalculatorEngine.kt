package dev.americosimoes.vega

import java.math.BigDecimal
import java.util.Locale
import kotlin.math.*

data class CalcHistoryEntry(
    val expression: String,
    val result: String,
    val numericResult: Double
)

data class CalcState(
    val entry: String = "0",
    val accumulator: Double? = null,
    val pendingOp: String? = null,
    val lastOp: String? = null,
    val lastOperand: Double = 0.0,
    val ans: Double = 0.0,
    val degMode: Boolean = true,
    val freshEntry: Boolean = true,
    val errorState: Boolean = false,
    val shiftArmed: Boolean = false,
    val latchedFn: String? = null,
    val fractionMode: Boolean = false,
    val fractionTriple: Triple<Long, Long, Long>? = null,
    val polarTheta: Double = 0.0,
    val memory: Double = 0.0,
    val memorySet: Boolean = false,
    val alphaArmed: Boolean = false,
    val storeArmed: Boolean = false,
    val variables: Map<String, Double> = emptyMap(),
    val statisticsMode: Boolean = false,
    val samples: List<Double> = emptyList(),
    val regressionMode: Boolean = false,
    val regressionSamples: List<Pair<Double, Double>> = emptyList(),
    val history: List<CalcHistoryEntry> = emptyList(),
    val historyVisible: Boolean = false
)


private const val MAX_STAT_SAMPLES = 5000

private fun resetCalculation(s: CalcState): CalcState = s.copy(
    entry = "0",
    accumulator = null,
    pendingOp = null,
    lastOp = null,
    lastOperand = 0.0,
    freshEntry = true,
    errorState = false,
    shiftArmed = false,
    latchedFn = null,
    fractionMode = false,
    fractionTriple = null,
    alphaArmed = false,
    storeArmed = false,
    historyVisible = false
)

fun buildTopLine(s: CalcState): String {
    val sb = StringBuilder()
    if (s.shiftArmed) sb.append("S ")
    if (s.fractionMode) sb.append("F ")
    if (s.latchedFn != null) sb.append("f ")
    if (s.memorySet) sb.append("M ")
    if (s.alphaArmed) sb.append("A ")
    if (s.storeArmed) sb.append("STO ")
    if (s.statisticsMode) sb.append(if (s.regressionMode) "REG:${s.regressionSamples.size} " else "SD:${s.samples.size} ")
    sb.append(if (s.degMode) "D" else "R")
    if (s.accumulator != null && s.pendingOp != null) {
        sb.append("  ").append(formatNum(s.accumulator))
        sb.append(" ").append(opSymbol(s.pendingOp))
    }
    return sb.toString()
}

private fun opSymbol(op: String) = when (op) {
    "+" -> "+"; "-" -> "−"; "*" -> "×"; "/" -> "÷"; "^" -> "^"
    "nCr" -> "C"; "nPr" -> "P"; "root" -> "ˣ√"; "Pol" -> "Pol"; "Rec" -> "Rec"; else -> op
}

fun press(s0: CalcState, key: String): CalcState {
    var s = s0

    // --- SHIFT arming ---
    if (s.shiftArmed && key != "SHIFT") {
        val target = shiftTarget(key)
        var n = s.copy(shiftArmed = false)
        if (target == null) return press(n, key)   // unshifted press
        return when (target) {
            "PI" -> n.copy(entry = "3.14159265358979", freshEntry = true)
            "E"  -> n.copy(entry = "2.71828182845905", freshEntry = true)
            "MC" -> n.copy(memory = 0.0, memorySet = false)
            "CLRREG" -> n.copy(variables = emptyMap(), storeArmed = false, alphaArmed = false)
            "CLRSTAT" -> n.copy(samples = emptyList(), regressionSamples = emptyList(), statisticsMode = true)
            "DC" -> toggleDc(n)
            "root" -> {
                if (n.pendingOp != null && !n.freshEntry) n = doEquals(n)
                n.copy(accumulator = n.toNum(), pendingOp = "root", freshEntry = true, latchedFn = null)
            }
            "nPr" -> {
                if (n.pendingOp != null && !n.freshEntry) n = doEquals(n)
                n.copy(accumulator = n.toNum(), pendingOp = "nPr", freshEntry = true, latchedFn = null)
            }
            "Rec" -> {
                if (n.pendingOp != null && !n.freshEntry) n = doEquals(n)
                n.copy(accumulator = n.toNum(), pendingOp = "Rec", freshEntry = true, latchedFn = null)
            }
            else -> applyUnaryKey(n, target)
        }
    }
    if (key == "SHIFT") return s.copy(shiftArmed = !s.shiftArmed)
    if (key == "ALPHA") return s.copy(alphaArmed = !s.alphaArmed, storeArmed = false)
    if (key == "STO") return s.copy(storeArmed = true, alphaArmed = false)
    if (key == "HIST") return s.copy(historyVisible = !s.historyVisible)
    if (key == "LAST") {
        val previous = s.history.lastOrNull() ?: return s
        return s.copy(
            entry = previous.result,
            ans = previous.numericResult,
            freshEntry = false,
            pendingOp = null,
            accumulator = null,
            lastOp = null,
            lastOperand = 0.0,
            errorState = false,
            historyVisible = false
        )
    }
    if (key == "CLR H") return s.copy(history = emptyList(), historyVisible = false)
    if (key == "STAT") return s.copy(statisticsMode = !s.statisticsMode, regressionMode = false)
    if (key == "REG") return s.copy(statisticsMode = true, regressionMode = !s.regressionMode)
    if (key == "ENG") {
        val value = s.toNum()
        if (value == 0.0 || !value.isFinite()) return s
        val exponent = floor(log10(abs(value)) / 3.0) * 3.0
        val mantissa = value / 10.0.pow(exponent)
        return s.copy(entry = "${formatNum(mantissa)}e${exponent.toInt()}", freshEntry = true)
    }
    if (key == "π") return s.copy(entry = "3.14159265358979", freshEntry = true)
    if (key == "e") return s.copy(entry = "2.71828182845905", freshEntry = true)
    if (key == "DT") {
        if (!s.statisticsMode) return s
        val value = s.toNum()
        if (!value.isFinite()) return s
        return if (s.regressionMode) {
            val y = s.variables["Y"] ?: return s
            s.copy(regressionSamples = (s.regressionSamples + (value to y)).takeLast(MAX_STAT_SAMPLES), freshEntry = true)
        } else s.copy(samples = (s.samples + value).takeLast(MAX_STAT_SAMPLES), freshEntry = true)
    }
    if (s.statisticsMode && s.regressionMode && key in listOf("a", "b", "r", "ŷ")) {
        val points = s.regressionSamples
        if (points.size < 2) return s.copy(entry = "Math ERROR", errorState = true, freshEntry = true)
        val meanX = points.map { it.first }.average()
        val meanY = points.map { it.second }.average()
        val sxx = points.sumOf { (it.first - meanX) * (it.first - meanX) }
        val syy = points.sumOf { (it.second - meanY) * (it.second - meanY) }
        val sxy = points.sumOf { (it.first - meanX) * (it.second - meanY) }
        if (sxx == 0.0 || syy == 0.0) return s.copy(entry = "Math ERROR", errorState = true, freshEntry = true)
        val slope = sxy / sxx
        val intercept = meanY - slope * meanX
        val correlation = sxy / sqrt(sxx * syy)
        val result = when (key) {
            "a" -> intercept
            "b" -> slope
            "r" -> correlation
            else -> intercept + slope * s.toNum()
        }
        return s.copy(entry = formatNum(result), ans = result, freshEntry = true)
    }

    if (s.statisticsMode && key in listOf("n", "x̄", "sx", "σx", "Σx")) {
        val values = s.samples
        if (values.isEmpty()) return s.copy(entry = "Math ERROR", errorState = true, freshEntry = true)
        val result = when (key) {
            "n" -> values.size.toDouble()
            "x̄" -> values.average()
            "Σx" -> values.sum()
            "σx" -> {
                val mean = values.average()
                sqrt(values.sumOf { (it - mean) * (it - mean) } / values.size)
            }
            else -> if (values.size < 2) Double.NaN else {
                val mean = values.average()
                sqrt(values.sumOf { (it - mean) * (it - mean) } / (values.size - 1))
            }
        }
        return if (!result.isFinite()) s.copy(entry = "Math ERROR", errorState = true, freshEntry = true)
        else s.copy(entry = formatNum(result), ans = result, freshEntry = true)
    }

    // --- alpha variable and store workflow ---
    if (key in listOf("A", "B", "C", "D", "E", "F", "X", "Y")) {
        return when {
            s.storeArmed -> s.copy(
                variables = s.variables + (key to s.toNum()),
                storeArmed = false,
                alphaArmed = false,
                freshEntry = true
            )
            s.alphaArmed -> {
                val value = s.variables[key] ?: return s.copy(alphaArmed = false)
                s.copy(entry = formatNum(value), freshEntry = false, alphaArmed = false)
            }
            else -> s
        }
    }

    // --- error recovery ---
    if (s.errorState && key != "AC" && key != "ON") {
        s = s.copy(entry = "0", errorState = false, freshEntry = true,
            accumulator = null, pendingOp = null, latchedFn = null,
            alphaArmed = false, storeArmed = false)
    }

    return when {
        key.length == 1 && key[0].isDigit() -> {
            if (s.freshEntry) s.copy(entry = key, freshEntry = false, fractionMode = false, fractionTriple = null)
            else s.copy(entry = s.entry + key, fractionMode = false, fractionTriple = null)
        }
        key == "." -> {
            if (s.freshEntry) s.copy(entry = "0.", freshEntry = false, fractionMode = false, fractionTriple = null)
            else if (!s.entry.contains('.')) s.copy(entry = s.entry + ".", fractionMode = false, fractionTriple = null)
            else s
        }
        key in listOf("+","−","×","÷","^") -> {
            val op = when(key) { "−" -> "-"; "×" -> "*"; "÷" -> "/"; else -> key }
            // apply latched unary first, if any
            if (s.latchedFn != null) s = applyLatchedToEntry(s)
            if (s.pendingOp != null) s = doEquals(s)
            if (s.errorState) s
            else s.copy(accumulator = s.toNum(), pendingOp = op, freshEntry = true, latchedFn = null, fractionMode = false)
        }
        key == "nCr" -> twoOperand(s, "nCr")
        key == "Pol" -> twoOperand(s, "Pol")
        key == "=" -> doEquals(s)
        key == "AC" || key == "ON" -> resetCalculation(s)
        key == "DEL" -> {
            if (s.freshEntry) s
            else if (s.entry.length <= 1) s.copy(entry = "0")
            else s.copy(entry = s.entry.dropLast(1))
        }
        key == "(−)" -> {
            if (s.entry.startsWith("-")) s.copy(entry = s.entry.substring(1))
            else s.copy(entry = "-${s.entry}")
        }
        key == "a b/c" -> toggleFraction(s)
        key == "°′″" -> toggleDms(s)
        key == "√" -> applyUnaryKey(s, "sqrt")
        key == "x²" -> applyUnaryKey(s, "x2")
        key == "x³" -> applyUnaryKey(s, "x3")
        key == "x⁻¹" -> applyUnaryKey(s, "inv")
        key == "log" -> applyUnaryKey(s, "log")
        key == "ln" -> applyUnaryKey(s, "ln")
        key == "sin" -> applyUnaryKey(s, "sin")
        key == "cos" -> applyUnaryKey(s, "cos")
        key == "tan" -> applyUnaryKey(s, "tan")
        key == "Ans" -> s.copy(entry = formatNum(s.ans), freshEntry = false)
        key == "M+" -> s.copy(memory = s.memory + s.toNum(), memorySet = true, freshEntry = true)
        key == "M-" -> s.copy(memory = s.memory - s.toNum(), memorySet = true, freshEntry = true)
        key == "RCL" -> if (s.memorySet) s.copy(entry = formatNum(s.memory), freshEntry = false) else s
        key == "×10ˣ" -> if (!s.entry.contains('e')) s.copy(entry = s.entry + "e", freshEntry = false) else s
        key == "MODE" -> s.copy(degMode = !s.degMode)
        else -> s
    }
}

private fun shiftTarget(key: String): String? = when (key) {
    "x²" -> "sqrt"
    "x³" -> "cbrt"
    "√"  -> "cbrt"
    "log" -> "10x"
    "ln" -> "ex"
    "sin" -> "asin"
    "cos" -> "acos"
    "tan" -> "atan"
    "x⁻¹" -> "fact"
    "^" -> "root"
    "nCr" -> "nPr"
    "Pol" -> "Rec"
    "a b/c" -> "DC"
    "×10ˣ" -> "PI"
    "Ans" -> "E"
    "M+" -> "MC"
    "STO" -> "CLRREG"
    "STAT" -> "CLRSTAT"
    else -> null
}

// Apply unary function. If freshEntry is true (nothing typed yet), LATCH it.
// If freshEntry is false (user just typed a number), APPLY IMMEDIATELY (postfix).
private fun applyUnaryKey(s: CalcState, fn: String): CalcState {
    if (s.freshEntry) {
        // prefix / latched: arm the function, wait for operand
        return s.copy(latchedFn = fn, freshEntry = true)
    }
    // postfix: apply immediately to current entry
    val x = s.toNum()
    val r = evaluate(fn, x, s.degMode)
    return if (r == null || r.isNaN() || r.isInfinite())
        s.copy(entry = "Math ERROR", errorState = true, freshEntry = true)
    else {
        val resultState = s.copy(entry = formatNum(r), ans = r, freshEntry = true, latchedFn = null)
        withHistory(resultState, "${fn}(${formatNum(x)})", r)
    }
}

private fun applyLatchedToEntry(s: CalcState): CalcState {
    val fn = s.latchedFn ?: return s
    val r = evaluate(fn, s.toNum(), s.degMode)
    return if (r == null || r.isNaN() || r.isInfinite())
        s.copy(entry = "Math ERROR", errorState = true, freshEntry = true, latchedFn = null)
    else
        s.copy(entry = formatNum(r), freshEntry = true, latchedFn = null)
}

private fun evaluate(fn: String, x: Double, deg: Boolean): Double? = when (fn) {
    "sqrt" -> if (x < 0) null else sqrt(x)
    "cbrt" -> cbrt(x)
    "x2"   -> x * x
    "x3"   -> x * x * x
    "inv"  -> if (x == 0.0) null else 1.0 / x
    "log"  -> if (x <= 0) null else log10(x)
    "ln"   -> if (x <= 0) null else ln(x)
    "10x"  -> 10.0.pow(x)
    "ex"   -> exp(x)
    "sin"  -> sin(if (deg) Math.toRadians(x) else x)
    "cos"  -> cos(if (deg) Math.toRadians(x) else x)
    "tan"  -> tan(if (deg) Math.toRadians(x) else x)
    "asin" -> if (abs(x) > 1) null else (if (deg) Math.toDegrees(asin(x)) else asin(x))
    "acos" -> if (abs(x) > 1) null else (if (deg) Math.toDegrees(acos(x)) else acos(x))
    "atan" -> if (deg) Math.toDegrees(atan(x)) else atan(x)
    "fact" -> if (x < 0 || x != floor(x) || x > 170) null else {
        var r = 1.0; var i = x.toInt(); while (i > 1) { r *= i; i-- }; r
    }
    else -> null
}

private fun twoOperand(s0: CalcState, op: String): CalcState {
    var s = s0
    if (s.latchedFn != null) s = applyLatchedToEntry(s)
    if (s.pendingOp != null) s = doEquals(s)
    return s.copy(accumulator = s.toNum(), pendingOp = op, freshEntry = true, latchedFn = null, fractionMode = false)
}

private fun doEquals(s0: CalcState): CalcState {
    var s = s0
    if (s.latchedFn != null) s = applyLatchedToEntry(s)

    if (s.pendingOp == null && s.lastOp == null) {
        return s.copy(ans = s.toNum(), freshEntry = true)
    }
    if (s.pendingOp in listOf("nCr", "nPr")) {
        val n = s.accumulator ?: 0.0
        val r = s.toNum()
        if (n < 0 || r < 0 || r > n || n != floor(n) || r != floor(r) || n > 170)
            return s.copy(entry = "Math ERROR", errorState = true, freshEntry = true)
        val res = if (s.pendingOp == "nCr") comb(n.toInt(), r.toInt()) else perm(n.toInt(), r.toInt()).toDouble()
        val op = s.pendingOp!!
        val resultState = s.copy(entry = formatNum(res), ans = res,
            lastOp = op, lastOperand = r,
            pendingOp = null, accumulator = null, freshEntry = true)
        return withHistory(resultState, "${formatNum(n)} ${opSymbol(op)} ${formatNum(r)}", res)
    }
    if (s.pendingOp == "Pol") {
        val x = s.accumulator ?: 0.0
        val y = s.toNum()
        val r = hypot(x, y)
        var th = atan2(y, x); if (s.degMode) th = Math.toDegrees(th)
        val resultState = s.copy(entry = formatNum(r), ans = r, polarTheta = th,
            lastOp = null, lastOperand = 0.0,
            pendingOp = null, accumulator = null, freshEntry = true)
        return withHistory(resultState, "Pol(${formatNum(x)}, ${formatNum(y)})", r)
    }
    if (s.pendingOp == "Rec") {
        val r = s.accumulator ?: 0.0
        val theta = if (s.degMode) Math.toRadians(s.toNum()) else s.toNum()
        val x = r * cos(theta)
        val y = r * sin(theta)
        val resultState = s.copy(entry = formatNum(x), ans = x, polarTheta = y,
            lastOp = null, lastOperand = 0.0,
            pendingOp = null, accumulator = null, freshEntry = true)
        return withHistory(resultState, "Rec(${formatNum(r)}, ${formatNum(s.toNum())})", x)
    }
    if (s.pendingOp == "root") {
        val y = s.accumulator ?: 0.0
        val n = s.toNum()
        if (n == 0.0) return s.copy(entry = "Math ERROR", errorState = true, freshEntry = true)
        val res = if (y < 0.0 && n % 2.0 != 0.0) -((-y).pow(1.0 / n)) else y.pow(1.0 / n)
        return if (res.isNaN() || res.isInfinite())
            s.copy(entry = "Math ERROR", errorState = true, freshEntry = true)
        else {
            val resultState = s.copy(entry = formatNum(res), ans = res,
                lastOp = "root", lastOperand = n,
                pendingOp = null, accumulator = null, freshEntry = true)
            withHistory(resultState, "${formatNum(y)} root ${formatNum(n)}", res)
        }
    }
    if (s.pendingOp != null) {
        val a = s.accumulator ?: 0.0
        val b = s.toNum()
        val op = s.pendingOp!!
        val r = calc(a, b, op)
        return if (r == null || !r.isFinite())
            s.copy(entry = "Math ERROR", errorState = true, freshEntry = true)
        else {
            val resultState = s.copy(entry = formatNum(r), ans = r, lastOp = op, lastOperand = b,
                pendingOp = null, accumulator = null, freshEntry = true)
            withHistory(resultState, "${formatNum(a)} ${opSymbol(op)} ${formatNum(b)}", r)
        }
    }
    if (s.lastOp != null) {
        val a = s.toNum()
        val op = s.lastOp!!
        val r = calc(a, s.lastOperand, op)
        return if (r == null || !r.isFinite())
            s.copy(entry = "Math ERROR", errorState = true, freshEntry = true)
        else {
            val resultState = s.copy(entry = formatNum(r), ans = r, freshEntry = true)
            withHistory(resultState, "${formatNum(a)} ${opSymbol(op)} ${formatNum(s.lastOperand)}", r)
        }
    }
    return s
}

private fun withHistory(
    state: CalcState,
    expression: String,
    result: Double
): CalcState {
    val item = CalcHistoryEntry(expression, formatNum(result), result)
    return state.copy(history = (state.history + item).takeLast(50))
}

private fun calc(a: Double, b: Double, op: String): Double? = when (op) {
    "+" -> a + b
    "-" -> a - b
    "*" -> a * b
    "/" -> if (b == 0.0) null else a / b
    "^" -> a.pow(b)
    "nCr" -> if (a < 0 || b < 0 || b > a || a != floor(a) || b != floor(b) || a > 170) null
        else comb(a.toInt(), b.toInt())
    "nPr" -> if (a < 0 || b < 0 || b > a || a != floor(a) || b != floor(b) || a > 170) null
        else perm(a.toInt(), b.toInt()).toDouble()
    "root" -> if (b == 0.0) null
        else if (a < 0.0 && b % 2.0 != 0.0) -((-a).pow(1.0 / b)) else a.pow(1.0 / b)
    "Pol" -> hypot(a, b)
    else -> null
}

private fun comb(n: Int, r: Int): Double {
    if (r < 0 || r > n) return 0.0
    var res = 1.0
    for (i in 1..r) res = res * (n - i + 1) / i
    return res
}
private fun perm(n: Int, r: Int): Double {
    if (r < 0 || r > n) return 0.0
    var res = 1.0
    for (i in 0 until r) res *= (n - i)
    return res
}

private fun toggleDms(s: CalcState): CalcState {
    val raw = s.entry
    if (raw.contains('°')) {
        val match = Regex("""^(-?\d+)°(\d+)'(\d+(?:\.\d+)?)"$""").matchEntire(raw)
            ?: return s
        val degreesText = match.groupValues[1]
        val degrees = degreesText.toDoubleOrNull() ?: return s
        val minutes = match.groupValues[2].toDoubleOrNull() ?: return s
        val seconds = match.groupValues[3].toDoubleOrNull() ?: return s
        if (minutes >= 60.0 || seconds >= 60.0) return s
        val sign = if (degreesText.startsWith("-")) -1.0 else 1.0
        val decimal = sign * (abs(degrees) + minutes / 60.0 + seconds / 3600.0)
        return s.copy(entry = formatNum(decimal), freshEntry = true)
    }
    val value = s.toNum()
    if (!value.isFinite() || abs(value) > Long.MAX_VALUE.toDouble() / 3_600_000.0) return s
    val sign = if (value < 0.0) "-" else ""
    // Round once at milliarcsecond precision, then decompose. This naturally
    // carries 59.9995 seconds into the next minute (and 59 minutes into degrees).
    val totalMilliSeconds = (abs(value) * 3_600_000.0).roundToLong()
    val degrees = (totalMilliSeconds / 3_600_000L).toInt()
    val minuteRemainder = totalMilliSeconds % 3_600_000L
    val minutes = (minuteRemainder / 60_000L).toInt()
    val seconds = (minuteRemainder % 60_000L) / 1000.0
    val secondsText = BigDecimal.valueOf(seconds).setScale(3, java.math.RoundingMode.HALF_UP)
        .stripTrailingZeros().toPlainString()
    return s.copy(entry = "$sign$degrees°${minutes}'${secondsText}\"",
        freshEntry = true)
}

private fun toggleFraction(s: CalcState): CalcState {
    val v = s.toNum()
    val f = approximateFraction(v) ?: return s
    val (num, den) = f
    return s.copy(entry = "$num/$den", fractionMode = true, freshEntry = true,
        fractionTriple = Triple(num / den, abs(num % den), den))
}

private fun toggleDc(s: CalcState): CalcState {
    val f = s.fractionTriple ?: return s
    val (whole, num, den) = f
    val signedRemainder = if (whole < 0L) -num else num
    return if (s.fractionMode)
        s.copy(entry = "${whole * den + signedRemainder}/$den", fractionMode = false)
    else
        s.copy(entry = if (whole != 0L) "$whole⌐$num/$den" else "${whole * den + signedRemainder}/$den", fractionMode = true)
}

private fun approximateFraction(v: Double, maxDen: Long = 1_000_000): Pair<Long, Long>? {
    val sign = if (v < 0) -1 else 1
    var h0 = 0L; var h1 = 1L; var k0 = 1L; var k1 = 0L
    var x = abs(v)
    repeat(64) {
        val a = floor(x).toLong()
        val h2 = a * h1 + h0; val k2 = a * k1 + k0
        if (k2 > maxDen) return Pair(sign * h1, k1)
        h0 = h1; h1 = h2; k0 = k1; k1 = k2
        val frac = x - a
        if (frac < 1e-12) return Pair(sign * h1, k1)
        x = 1.0 / frac
    }
    return Pair(sign * h1, k1)
}

/** Strictly parse the calculator's displayed numeric formats. Invalid or incomplete
 * entries return null; they are never silently converted to zero. */
fun parseEntry(rawEntry: String): Double? {
    val raw = rawEntry.trim()
    if (raw.isEmpty()) return 0.0
    if (raw == "-") return null
    if (raw.contains('°')) {
        val match = Regex("""^(-?\d+)°(\d+)'(\d+(?:\.\d+)?)"$""").matchEntire(raw)
            ?: return null
        val degreesText = match.groupValues[1]
        val degrees = degreesText.toDoubleOrNull() ?: return null
        val minutes = match.groupValues[2].toDoubleOrNull() ?: return null
        val seconds = match.groupValues[3].toDoubleOrNull() ?: return null
        if (minutes >= 60.0 || seconds >= 60.0) return null
        val sign = if (degreesText.startsWith("-")) -1.0 else 1.0
        return sign * (abs(degrees) + minutes / 60.0 + seconds / 3600.0)
    }
    if (raw.contains('⌐')) {
        val parts = raw.split('⌐', limit = 2)
        if (parts.size != 2) return null
        val whole = parts[0].toDoubleOrNull() ?: return null
        val fraction = parts[1].split('/', limit = 2)
        if (fraction.size != 2) return null
        val numerator = fraction[0].toDoubleOrNull() ?: return null
        val denominator = fraction[1].toDoubleOrNull() ?: return null
        if (denominator == 0.0) return null
        val sign = if (whole < 0.0) -1.0 else 1.0
        return whole + sign * abs(numerator / denominator)
    }
    if (raw.contains('/')) {
        val parts = raw.split('/', limit = 2)
        if (parts.size != 2) return null
        val numerator = parts[0].toDoubleOrNull() ?: return null
        val denominator = parts[1].toDoubleOrNull() ?: return null
        if (denominator == 0.0) return null
        return numerator / denominator
    }
    // Kotlin's numeric parser validates the entire exponent, rejecting "2e", "e3", etc.
    return raw.toDoubleOrNull()?.takeIf { it.isFinite() }
}

private fun CalcState.toNum(): Double = parseEntry(entry) ?: Double.NaN

private fun formatNum(v: Double): String {
    if (v.isNaN() || v.isInfinite()) return "Math ERROR"
    if (v == 0.0) return "0"
    if (abs(v) >= 1e10 || (abs(v) < 1e-9 && v != 0.0)) return String.format(Locale.US, "%.9e", v)
    if (v == v.toLong().toDouble()) return v.toLong().toString()
    return BigDecimal.valueOf(v).round(java.math.MathContext(10))
        .stripTrailingZeros().toPlainString()
}
