"""Engine tests for the Vega GUI: same keystrokes, same answers as the CLI."""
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
    def test_left_to_right_no_precedence(self):
        self.assertEqual(run("2", "+", "3", "*", "4", "="), "20")
        self.assertEqual(run("1", "0", "-", "2", "*", "3", "="), "24")
        self.assertEqual(run("2", "+", "3", "*", "4", "^", "2", "="), "400")

    def test_basic_and_repeated_equals(self):
        self.assertEqual(run("7", "+", "8", "="), "15")
        self.assertEqual(run("2", "2", "/", "7", "="), "3.142857143")
        self.assertEqual(run("2", "+", "3", "=", "=", "="), "11")

    def test_trig_degrees_and_shift(self):
        self.assertEqual(run("sin", "3", "0", "="), "0.5")
        self.assertEqual(run("3", "0", "sin"), "0.5")
        self.assertEqual(run("shift", "sin", "0", ".", "5", "="), "30")

    def test_roots_logs_factorial(self):
        self.assertEqual(run("sqrt", "9", "="), "3")
        self.assertEqual(run("shift", "x2", "9", "="), "3")
        self.assertEqual(run("log", "1", "0", "0", "0", "="), "3")
        self.assertEqual(run("5", "fact"), "120")
        self.assertEqual(run("shift", "inv", "5", "="), "120")

    def test_combinatorics_and_root(self):
        self.assertEqual(run("5", "nCr", "2", "="), "10")
        self.assertEqual(run("5", "shift", "nCr", "2", "="), "20")
        self.assertEqual(run("2", "7", "shift", "^", "3", "="), "3")

    def test_memory_ans_constants(self):
        self.assertEqual(run("5", "m+", "ac", "rcl"), "5")
        self.assertEqual(run("2", "+", "3", "=", "ans", "*", "4", "="), "20")
        self.assertEqual(run("shift", "exp"), "3.14159265358979")
        self.assertEqual(run("5", "m+", "shift", "M+", "ac", "rcl"), "0")

    def test_error_and_recovery(self):
        self.assertEqual(run("1", "/", "0", "="), "Math ERROR")
        self.assertEqual(run("1", "/", "0", "=", "5", "+", "5", "="), "10")

    def test_polar_fraction_eng(self):
        calc = vega.Calc()
        for key in ("3", "Pol", "4", "="):
            calc.press(key)
        self.assertEqual(calc.entry, "5")
        calc.press("theta")
        self.assertEqual(calc.entry, "53.13010235")
        self.assertEqual(run("0", ".", "7", "5", "frac"), "3/4")
        self.assertEqual(run("1", "2", "3", "4", "5", "6", "7", "eng"), "1.234567e6")

    def test_display_and_pending(self):
        calc = vega.Calc()
        for key in ("2", "+"):
            calc.press(key)
        self.assertEqual(calc.display(), "[D 2 +] 2")
        self.assertIn("DEG", calc.pending_text())


if __name__ == "__main__":
    unittest.main()
