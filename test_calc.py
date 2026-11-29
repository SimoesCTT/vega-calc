#!/usr/bin/env python3
"""Compatibility entry point for the Kotlin calculator-engine smoke tests."""
from pathlib import Path
import subprocess

root = Path(__file__).resolve().parent
subprocess.run([str(root / "scripts" / "test-engine.sh")], cwd=root, check=True)
