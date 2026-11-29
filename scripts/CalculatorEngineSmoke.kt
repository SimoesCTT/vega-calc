import dev.americosimoes.vega.*

private fun runKeys(vararg keys: String): CalcState = keys.fold(CalcState()) { state, key ->
    press(state, key)
}

private fun expect(label: String, actual: String, expected: String) {
    check(actual == expected) { "$label: expected '$expected', got '$actual'" }
    println("PASS $label -> $actual")
}

fun main() {
    expect("addition", runKeys("2", "+", "3", "=").entry, "5")
    expect("left-to-right chain", runKeys("2", "+", "3", "×", "4", "=").entry, "20")
    expect("repeated equals", runKeys("2", "+", "3", "=", "=").entry, "8")
    expect("division by zero", runKeys("8", "÷", "0", "=").entry, "Math ERROR")

    check(parseEntry("2e") == null && parseEntry("e3") == null && parseEntry("1.2e+") == null)
    println("PASS strict parser rejects incomplete scientific notation")
    check(parseEntry("5/0") == null && parseEntry("12°60'0\"") == null)
    println("PASS strict parser rejects zero denominator and invalid DMS")
    check(parseEntry("1.2e3") == 1200.0 && parseEntry("3/4") == 0.75)
    println("PASS strict parser accepts valid scientific notation and fractions")
    val malformed = CalcState(entry = "2e", accumulator = 5.0, pendingOp = "+", freshEntry = false)
    val malformedResult = press(malformed, "=")
    check(malformedResult.errorState && malformedResult.entry == "Math ERROR")
    println("PASS malformed entry cannot masquerade as zero")

    val seeded = CalcState(
        memory = 7.0,
        memorySet = true,
        variables = mapOf("A" to 12.0),
        samples = listOf(2.0, 4.0),
        history = listOf(CalcHistoryEntry("1 + 1", "2", 2.0))
    )
    val reset = press(seeded.copy(entry = "99", freshEntry = false), "AC")
    check(reset.entry == "0" && reset.memory == 7.0 && reset.variables["A"] == 12.0)
    check(reset.samples == listOf(2.0, 4.0) && reset.history.size == 1)
    println("PASS AC preserves memory, registers, samples and history")

    var history = CalcState()
    repeat(60) { index ->
        history = press(history.copy(entry = index.toString(), freshEntry = false), "+")
        history = press(history.copy(entry = "1", freshEntry = false), "=")
    }
    check(history.history.size == 50)
    println("PASS history remains bounded to 50 entries")

    var stats = CalcState(statisticsMode = true)
    stats = press(stats.copy(entry = "2", freshEntry = false), "DT")
    stats = press(stats.copy(entry = "4", freshEntry = false), "DT")
    stats = press(stats, "x̄")
    check(stats.entry == "3")
    println("PASS one-variable statistics mean")

    var regression = CalcState(statisticsMode = true, regressionMode = true, variables = mapOf("Y" to 5.0))
    regression = press(regression.copy(entry = "1", freshEntry = false), "DT")
    regression = press(regression.copy(entry = "2", freshEntry = false, variables = mapOf("Y" to 7.0)), "DT")
    regression = press(regression, "b")
    check(regression.entry == "2")
    println("PASS linear regression slope")

    var boundedStats = CalcState(statisticsMode = true)
    repeat(5010) { i -> boundedStats = press(boundedStats.copy(entry = i.toString(), freshEntry = false), "DT") }
    check(boundedStats.samples.size == 5000)
    println("PASS statistics sample storage bounded to 5,000")
}
