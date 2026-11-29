package dev.americosimoes.vega

import android.os.Bundle
import android.content.Context
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import org.json.JSONArray
import org.json.JSONObject
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent { CasioCalcApp() }
    }
}

@Composable
fun CasioCalcApp() {
    val context = LocalContext.current
    val registerPrefs = remember {
        context.getSharedPreferences("vega_registers", Context.MODE_PRIVATE)
    }
    var showUserGuide by remember { mutableStateOf(false) }
    var state by remember {
        mutableStateOf(
            CalcState(
                memory = registerPrefs.getString("memory", "0")?.toDoubleOrNull() ?: 0.0,
                memorySet = registerPrefs.getBoolean("memory_set", false),
                variables = listOf("A", "B", "C", "D", "E", "F", "X", "Y")
                    .mapNotNull { key ->
                        registerPrefs.getString("var_$key", null)?.toDoubleOrNull()?.let { key to it }
                    }.toMap(),
                history = decodeHistory(registerPrefs.getString("history", null)),
                samples = decodeDoubles(registerPrefs.getString("stat_samples", null)),
                regressionSamples = decodePairs(registerPrefs.getString("reg_samples", null))
            )
        )
    }
    LaunchedEffect(state.memory, state.memorySet, state.variables) {
        registerPrefs.edit().apply {
            putString("memory", state.memory.toString())
            putBoolean("memory_set", state.memorySet)
            listOf("A", "B", "C", "D", "E", "F", "X", "Y").forEach { key ->
                val value = state.variables[key]
                if (value == null) remove("var_$key") else putString("var_$key", value.toString())
            }
        }.apply()
    }
    LaunchedEffect(state.history) {
        registerPrefs.edit().putString("history", encodeHistory(state.history)).apply()
    }
    LaunchedEffect(state.samples, state.regressionSamples) {
        registerPrefs.edit()
            .putString("stat_samples", encodeDoubles(state.samples))
            .putString("reg_samples", encodePairs(state.regressionSamples))
            .apply()
    }
    val configuration = LocalConfiguration.current
    val compact = configuration.screenWidthDp < 380
    val bg = Color(0xFF202321)
    val body = Color(0xFF343A36)
    val lcd = Color(0xFFC9D6A6)
    val lcdText = Color(0xFF172016)
    val keyNum = Color(0xFF454B47)
    val keyFn = Color(0xFF626A64)
    val keyOp = Color(0xFFE18A32)
    val keyAc = Color(0xFFB94A45)
    val rows = listOf(
        listOf("SHIFT", "ALPHA", "MODE", "ON", "DEL"),
        listOf("x⁻¹", "nCr", "Pol", "x³", "+"),
        listOf("a b/c", "√", "x²", "^", "−"),
        listOf("log", "ln", "(−)", "°′″", "×"),
        listOf("sin", "cos", "tan", "M+", "M-"),
        listOf("7", "8", "9", "AC", "×10ˣ"),
        listOf("4", "5", "6", "=", "RCL"),
        listOf("1", "2", "3", "0", "."),
        listOf("A", "B", "C", "D", "E"),
        listOf("F", "X", "Y", "STO", "RCL"),
        listOf("STAT", "DT", "n", "x̄", "sx"),
        listOf("ENG", "π", "e", "σx", "Σx"),
        listOf("REG", "a", "b", "r", "ŷ"),
        listOf("HIST", "LAST", "CLR H", "Ans", "AC")
    )
    Column(
        modifier = Modifier.fillMaxSize().background(bg).padding(horizontal = 12.dp, vertical = 10.dp),
        verticalArrangement = Arrangement.spacedBy(9.dp)
    ) {
        Column(modifier = Modifier.fillMaxWidth().background(body, RoundedCornerShape(18.dp)).padding(10.dp)) {
            Row(modifier = Modifier.fillMaxWidth().padding(horizontal = 4.dp, vertical = 2.dp),
                horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                Text("VEGA", color = Color(0xFFE5E8E4), fontSize = 12.sp, fontWeight = FontWeight.Bold, letterSpacing = 2.sp)
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text("SCIENTIFIC", color = Color(0xFFB9C0BA), fontSize = 9.sp, letterSpacing = 1.5.sp)
                    Text("HELP  ?", color = Color(0xFF8EDBFF), fontSize = 10.sp, fontWeight = FontWeight.Bold,
                        modifier = Modifier.clickable { showUserGuide = true }.padding(horizontal = 6.dp, vertical = 4.dp))
                }
            }
            Column(modifier = Modifier.fillMaxWidth().height(if (compact) 104.dp else 118.dp)
                .background(lcd, RoundedCornerShape(7.dp)).padding(horizontal = 12.dp, vertical = 8.dp)) {
                Text(buildTopLine(state), fontFamily = FontFamily.Monospace, fontSize = 11.sp, color = lcdText, maxLines = 1)
                Spacer(Modifier.weight(1f))
                Text(state.entry, fontFamily = FontFamily.Monospace,
                    fontSize = if (state.entry.length > 13) 23.sp else 31.sp,
                    fontWeight = FontWeight.Medium, color = lcdText, textAlign = TextAlign.End,
                    modifier = Modifier.fillMaxWidth(), maxLines = 1)
            }
        }
        if (state.historyVisible) {
            Column(
                modifier = Modifier.fillMaxWidth()
                    .background(Color(0xFF303832), RoundedCornerShape(10.dp))
                    .padding(horizontal = 10.dp, vertical = 6.dp)
            ) {
                Text("CALCULATION HISTORY", color = Color(0xFFE1E7DF), fontSize = 9.sp,
                    fontWeight = FontWeight.Bold, letterSpacing = 1.sp)
                if (state.history.isEmpty()) {
                    Text("No calculations yet", color = Color(0xFFB9C0BA), fontSize = 11.sp)
                } else {
                    state.history.takeLast(4).asReversed().forEach { item ->
                        Row(
                            modifier = Modifier.fillMaxWidth()
                                .clickable {
                                    state = state.copy(
                                        entry = item.result,
                                        ans = item.numericResult,
                                        freshEntry = false,
                                        historyVisible = false,
                                        pendingOp = null,
                                        accumulator = null,
                                        lastOp = null,
                                        lastOperand = 0.0,
                                        errorState = false
                                    )
                                }
                                .padding(vertical = 3.dp),
                            horizontalArrangement = Arrangement.SpaceBetween
                        ) {
                            Text(item.expression, color = Color(0xFFB9C0BA), fontSize = 10.sp,
                                modifier = Modifier.weight(1f), maxLines = 1)
                            Text(item.result, color = Color(0xFFE8F0D8), fontSize = 11.sp,
                                fontWeight = FontWeight.SemiBold)
                        }
                    }
                }
            }
        }
        Column(modifier = Modifier.weight(1f).fillMaxWidth().background(Color(0xFF292E2B), RoundedCornerShape(18.dp))
            .padding(if (compact) 6.dp else 8.dp)
            .verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(5.dp)) {
            rows.forEach { row ->
                Row(modifier = Modifier.height(if (compact) 38.dp else 43.dp).fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(5.dp)) {
                    row.forEach { label ->
                        val isNum = label.firstOrNull()?.isDigit() == true || label == "."
                        val isOp = label in listOf("+", "−", "×", "÷", "=", "^")
                        val isAc = label in listOf("AC", "ON")
                        val color = when { isAc -> keyAc; isOp -> keyOp; isNum -> keyNum; else -> keyFn }
                        Button(onClick = { state = press(state, label) }, modifier = Modifier.weight(1f).fillMaxHeight(),
                            shape = RoundedCornerShape(if (isNum) 9.dp else 7.dp),
                            elevation = ButtonDefaults.buttonElevation(defaultElevation = 2.dp, pressedElevation = 0.dp),
                            colors = ButtonDefaults.buttonColors(containerColor = color, contentColor = Color.White),
                            contentPadding = PaddingValues(horizontal = 1.dp, vertical = 0.dp)) {
                            Text(label, fontSize = when { label.length > 4 -> 9.sp; label.length > 2 -> 10.sp; else -> if (compact) 12.sp else 14.sp },
                                fontWeight = if (isNum || isOp) FontWeight.SemiBold else FontWeight.Medium, maxLines = 1)
                        }
                    }
                }
            }
        }
        Text("DEG/RAD · SHIFT functions · register-based operation", color = Color(0xFF9BA39D),
            fontSize = 9.sp, textAlign = TextAlign.Center, modifier = Modifier.fillMaxWidth())
    }
    if (showUserGuide) VegaUserGuide(onDismiss = { showUserGuide = false })
}

@Composable
private fun VegaUserGuide(onDismiss: () -> Unit) {
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text("Vega Scientific · User Guide") },
        text = {
            Column(Modifier.heightIn(max = 520.dp).verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                GuideSection("Getting started", "Tap the number keys to enter a value. Choose an operation, enter the next value, then tap =. AC or ON clears the active calculation and starts a fresh entry. DEL removes the last typed character.")
                GuideSection("How calculations work", "Vega uses immediate, left-to-right chained evaluation rather than algebraic operator precedence. For example, 2 + 3 × 4 = gives 20. The current keypad does not provide grouped-expression parsing; Vega does not parse a full typed expression. A result is also stored as Ans.")
                GuideSection("Basic and scientific keys", "+, −, ×, ÷ and ^ perform arithmetic. x⁻¹, √, x² and x³ perform reciprocal, square root, square and cube. log and ln are base-10 and natural logarithms. sin, cos and tan use the current angle mode. SHIFT accesses the secondary function printed for a key, including inverse trig, cube root, factorial, 10ˣ and eˣ. nCr calculates combinations; SHIFT + nCr selects permutations. SHIFT + ^ starts an nth-root calculation.")
                GuideSection("Angle mode and constants", "MODE switches between DEG and RAD. π and e enter the corresponding constants. SHIFT + ×10ˣ enters π; SHIFT + Ans enters e. The °′″ key converts between decimal degrees and degrees–minutes–seconds where supported.")
                GuideSection("Fractions and coordinates", "a b/c toggles fraction display/conversion. SHIFT + a b/c performs the decimal/fraction conversion function. Pol accepts two operands for a polar-style magnitude operation; SHIFT + Pol selects the rectangular conversion workflow. Check the displayed result before using it in another calculation.")
                GuideSection("Memory and named registers", "M+ adds the displayed value to independent calculator memory; M− subtracts it. RCL recalls memory. SHIFT + M+ clears memory. To save a value in a named register, tap STO then one of A–F, X or Y. ALPHA then a register recalls it. SHIFT + STO clears named registers. Memory and registers persist between launches.")
                GuideSection("Statistics", "Statistical samples are saved between launches. Tap STAT to enter or leave one-variable statistics mode. Enter a sample and tap DT to add it. n gives the sample count, x̄ the mean, sx the sample standard deviation, σx the population standard deviation, and Σx the sum. SHIFT + STAT clears collected statistical data. Up to 5,000 recent samples or regression pairs are retained.")
                GuideSection("Linear regression", "Regression pairs are saved between launches. Tap REG to enable regression mode. Store each y-value in register Y, enter the matching x-value, then tap DT to add the pair. With at least two valid points, a returns the intercept, b the slope, r the correlation coefficient, and ŷ evaluates the fitted line at the current x-value.")
                GuideSection("Engineering notation", "ENG converts the current non-zero value to engineering notation using an exponent that is a multiple of three. ×10ˣ lets you type an exponent directly.")
                GuideSection("History and answers", "HIST shows recent calculations; tap a row to restore its result. LAST recalls the most recent successful result. CLR H clears history. Ans recalls the current answer. History is limited to the latest 50 entries and is saved between launches. Restoring a result does not replay the original key sequence.")
                GuideSection("Errors and limitations", "An invalid operation (for example, division by zero or a function outside its domain) displays Math ERROR. Tap a new key or AC/ON to recover. Chained operations are evaluated as entered, left to right. Vega is inspired by classic scientific calculators but does not claim complete fx-82MS compatibility.")
            }
        },
        confirmButton = { TextButton(onClick = onDismiss) { Text("Close") } }
    )
}

@Composable
private fun GuideSection(title: String, body: String) {
    Column(verticalArrangement = Arrangement.spacedBy(3.dp)) {
        Text(title, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.primary)
        Text(body, style = MaterialTheme.typography.bodySmall)
    }
}

private fun encodeHistory(items: List<CalcHistoryEntry>): String {
    val array = JSONArray()
    items.takeLast(50).forEach { item ->
        array.put(JSONObject().apply {
            put("expression", item.expression)
            put("result", item.result)
            put("value", item.numericResult)
        })
    }
    return array.toString()
}

private fun decodeHistory(raw: String?): List<CalcHistoryEntry> {
    if (raw.isNullOrBlank()) return emptyList()
    return try {
        val array = JSONArray(raw)
        (0 until array.length()).mapNotNull { index ->
            val item = array.optJSONObject(index) ?: return@mapNotNull null
            val expression = item.optString("expression")
            val result = item.optString("result")
            val value = item.optDouble("value", Double.NaN)
            if (expression.isBlank() || result.isBlank() || !value.isFinite()) null
            else CalcHistoryEntry(expression, result, value)
        }.takeLast(50)
    } catch (_: Exception) {
        emptyList()
    }
}


private fun encodeDoubles(values: List<Double>): String = JSONArray().apply {
    values.takeLast(5000).forEach { put(it) }
}.toString()

private fun decodeDoubles(raw: String?): List<Double> {
    if (raw.isNullOrBlank()) return emptyList()
    return try {
        val array = JSONArray(raw)
        (0 until array.length()).mapNotNull { i ->
            array.optDouble(i, Double.NaN).takeIf { it.isFinite() }
        }.takeLast(5000)
    } catch (_: Exception) { emptyList() }
}

private fun encodePairs(values: List<Pair<Double, Double>>): String = JSONArray().apply {
    values.takeLast(5000).forEach { (x, y) ->
        put(JSONArray().put(x).put(y))
    }
}.toString()

private fun decodePairs(raw: String?): List<Pair<Double, Double>> {
    if (raw.isNullOrBlank()) return emptyList()
    return try {
        val array = JSONArray(raw)
        (0 until array.length()).mapNotNull { i ->
            val pair = array.optJSONArray(i) ?: return@mapNotNull null
            if (pair.length() != 2) return@mapNotNull null
            val x = pair.optDouble(0, Double.NaN)
            val y = pair.optDouble(1, Double.NaN)
            if (x.isFinite() && y.isFinite()) x to y else null
        }.takeLast(5000)
    } catch (_: Exception) { emptyList() }
}
