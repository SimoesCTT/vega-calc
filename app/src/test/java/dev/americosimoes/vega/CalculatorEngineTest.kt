package dev.americosimoes.vega

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class CalculatorEngineTest {
    private fun run(vararg keys: String): CalcState = keys.fold(CalcState()) { state, key ->
        press(state, key)
    }

    @Test fun binaryAdditionRecordsHistoryAndAns() {
        val state = run("2", "+", "3", "=")
        assertEquals("5", state.entry)
        assertEquals(5.0, state.ans, 0.0)
        assertEquals(1, state.history.size)
        assertEquals("2 + 3", state.history.single().expression)
    }

    @Test fun chainedOperationsRemainLeftToRight() {
        val state = run("2", "+", "3", "×", "4", "=")
        assertEquals("20", state.entry)
    }

    @Test fun repeatedEqualsReusesLastOperand() {
        val state = run("2", "+", "3", "=", "=")
        assertEquals("8", state.entry)
        assertEquals(2, state.history.size)
    }

    @Test fun divideByZeroEntersErrorState() {
        val state = run("8", "÷", "0", "=")
        assertEquals("Math ERROR", state.entry)
        assertTrue(state.errorState)
    }

    @Test fun acPreservesMemoryRegistersSamplesAndHistory() {
        val seeded = CalcState(
            memory = 7.0,
            memorySet = true,
            variables = mapOf("A" to 12.0),
            samples = listOf(2.0, 4.0),
            history = listOf(CalcHistoryEntry("1 + 1", "2", 2.0))
        )
        val reset = press(seeded.copy(entry = "99", freshEntry = false), "AC")
        assertEquals("0", reset.entry)
        assertEquals(7.0, reset.memory, 0.0)
        assertEquals(12.0, reset.variables["A"]!!, 0.0)
        assertEquals(listOf(2.0, 4.0), reset.samples)
        assertEquals(1, reset.history.size)
    }

    @Test fun failedOperationDoesNotSilentlyContinue() {
        val failed = run("1", "÷", "0", "=")
        val next = press(failed, "2")
        assertEquals("2", next.entry)
        assertFalse(next.errorState)
        assertEquals(null, next.pendingOp)
    }

    @Test fun historyIsBoundedToFiftyEntries() {
        var state = CalcState()
        repeat(55) { i ->
            state = press(state.copy(entry = i.toString(), freshEntry = false), "+")
            state = press(state.copy(entry = "1", freshEntry = false), "=")
        }
        assertTrue(state.history.size <= 50)
    }

    @Test fun strictParserRejectsIncompleteScientificNotation() {
        assertEquals(null, parseEntry("2e"))
        assertEquals(null, parseEntry("e3"))
        assertEquals(null, parseEntry("1.2e+"))
    }

    @Test fun strictParserRejectsZeroDenominatorAndInvalidDms() {
        assertEquals(null, parseEntry("5/0"))
        assertEquals(null, parseEntry("12°60'0\""))
        assertEquals(null, parseEntry("12°10'60\""))
    }

    @Test fun strictParserAcceptsScientificNotationAndFractions() {
        assertEquals(1200.0, parseEntry("1.2e3")!!, 1e-12)
        assertEquals(0.75, parseEntry("3/4")!!, 1e-12)
        assertEquals(-1.5, parseEntry("-1⌐1/2")!!, 1e-12)
    }

    @Test fun malformedEntryCannotMasqueradeAsZeroDuringCalculation() {
        val malformed = CalcState(entry = "2e", accumulator = 5.0, pendingOp = "+", freshEntry = false)
        val result = press(malformed, "=")
        assertTrue(result.errorState)
        assertEquals("Math ERROR", result.entry)
    }


    @Test fun incompleteMinusIsRejectedByStrictParser() {
        assertEquals(null, parseEntry("-"))
        assertEquals(0.0, parseEntry("")!!, 0.0)
    }

    @Test fun inverseTrigFunctionsRespectAngleModeAndDomain() {
        val asinDeg = press(CalcState(entry = "0.5", freshEntry = false), "SHIFT")
            .let { press(it, "sin") }
        assertEquals("30", asinDeg.entry)
        val invalid = press(CalcState(entry = "2", freshEntry = false), "SHIFT")
            .let { press(it, "sin") }
        assertTrue(invalid.errorState)
        assertEquals("Math ERROR", invalid.entry)
    }

    @Test fun factorialAndReciprocalEnforceDomains() {
        val fact = press(CalcState(entry = "5", freshEntry = false), "SHIFT")
            .let { press(it, "x⁻¹") }
        assertEquals("120", fact.entry)
        val reciprocalZero = press(CalcState(entry = "0", freshEntry = false), "x⁻¹")
        assertTrue(reciprocalZero.errorState)
    }

    @Test fun dmsRoundingCarriesAcrossMinuteBoundary() {
        val converted = press(CalcState(entry = "12.0166665556", freshEntry = false), "°′″")
        assertEquals("12°1'0\"", converted.entry)
        val back = press(converted, "°′″")
        assertEquals(12.0166665556, parseEntry(back.entry)!!, 2e-7)
    }

    @Test fun degreeAndRadianModesProduceExpectedSine() {
        val degrees = press(CalcState(entry = "30", freshEntry = false), "sin")
        assertEquals(0.5, parseEntry(degrees.entry)!!, 1e-9)
        val radians = press(CalcState(entry = "1.5707963267948966", freshEntry = false, degMode = false), "sin")
        assertEquals(1.0, parseEntry(radians.entry)!!, 1e-9)
    }

}
