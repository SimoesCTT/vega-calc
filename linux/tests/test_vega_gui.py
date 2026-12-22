"""Engine tests for the Vega 1.3.1 GUI: Android key labels, Android answers."""
import importlib.util
import os
import unittest

_HERE = os.path.dirname(os.path.abspath(__file__))
_SPEC = importlib.util.spec_from_file_location(
    "vega_gui", os.path.join(_HERE, "..", "gui", "vega-calc-gui.py"))
vega = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(vega)


def run(*keys):
    calc = vega.Calc()
    for key in keys:
        calc.press(key)
    return calc.entry


class VegaGuiEngineTest(unittest.TestCase):
    def test_version_and_layout(self):
        self.assertEqual(vega.VERSION, "1.3.1")
        self.assertEqual(len(vega.ROWS), 14)
        self.assertTrue(all(len(row) == 5 for row in vega.ROWS))
        self.assertEqual(vega.ROWS[0], ["SHIFT", "ALPHA", "MODE", "ON", "DEL"])
        self.assertEqual(vega.ROWS[-1], ["HIST", "LAST", "CLR H", "Ans", "AC"])

    def test_window_fits_screen_height(self):
        self.assertEqual(vega.fit_window_size(1920, 1080), (440, 892))
        w, h = vega.fit_window_size(1366, 768)
        self.assertLessEqual(h, 696)
        self.assertLess(w, 440)
        w, h = vega.fit_window_size(800, 600)
        self.assertLessEqual(h, 528)
        self.assertGreaterEqual(w, 300)

    def test_left_to_right_no_precedence(self):
        self.assertEqual(run("2", "+", "3", "×", "4", "="), "20")
        self.assertEqual(run("1", "0", "−", "2", "×", "3", "="), "24")

    def test_trig_and_shift_inverse(self):
        self.assertEqual(run("sin", "3", "0", "="), "0.5")
        self.assertEqual(run("SHIFT", "sin", "1", "="), "90")

    def test_roots_logs_powers(self):
        self.assertEqual(run("9", "√"), "3")
        self.assertEqual(run("log", "1", "0", "0", "0", "="), "3")
        self.assertEqual(run("5", "x²"), "25")
        self.assertEqual(run("2", "x³"), "8")

    def test_combinatorics(self):
        self.assertEqual(run("5", "nCr", "2", "="), "10")
        self.assertEqual(run("5", "SHIFT", "nCr", "2", "="), "20")

    def test_memory_ans_registers(self):
        self.assertEqual(run("5", "M+", "AC", "RCL"), "5")
        self.assertEqual(run("2", "+", "3", "=", "Ans", "×", "4", "="), "20")
        self.assertEqual(run("7", "STO", "A", "AC", "ALPHA", "A"), "7")

    def test_statistics(self):
        calc = vega.Calc()
        for key in ("STAT", "2", "DT", "4", "DT", "x̄"):
            calc.press(key)
        self.assertEqual(calc.entry, "3")

    def test_fraction_and_dms(self):
        self.assertEqual(run("1", "÷", "3", "=", "a b/c"), "1/3")
        self.assertEqual(run("1", ".", "5", "°′″"), "1°30'0\"")

    def test_error_and_recovery(self):
        self.assertEqual(run("1", "÷", "0", "="), "Math ERROR")
        self.assertEqual(run("1", "÷", "0", "=", "5", "+", "5", "="), "10")

    def test_history(self):
        calc = vega.Calc()
        for key in ("2", "+", "3", "=", "HIST"):
            calc.press(key)
        self.assertTrue(calc.history_visible)
        self.assertEqual(calc.history[-1][1], "5")


if __name__ == "__main__":
    unittest.main()
