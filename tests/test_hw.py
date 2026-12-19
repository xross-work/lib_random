# Copyright 2025-2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.
"""
Ring oscillator entropy test on hardware.

test_ro collects 1,000,000 bits from random_ro_get_bit() on the board and
writes them to a file, one bit per byte. The NIST SP 800-90B entropy
assessment tool (submodules/SP800-90B_EntropyAssessment, built in cpp/)
then checks that the bits behave as independent and identically
distributed, and estimates their min-entropy.

    pytest test_hw.py --adapter-id <xTAG adapter ID>
"""

import os
import re
import subprocess
from pathlib import Path

import pytest
from filelock import FileLock

import Pyxrun

TESTS_DIR = Path(__file__).resolve().parent
ANALYSER_DIR = TESTS_DIR.parent / "submodules" / "SP800-90B_EntropyAssessment" / "cpp"
ANALYSER = ANALYSER_DIR / "ea_iid"

# Minimum min-entropy per bit (H_original, the SP 800-90B most common value
# estimate). 0.95 fails a source whose more common bit value occurs more
# than about 51.7% of the time; an unbiased source gives about 0.996 with
# 1,000,000 samples. It guards against a broken or badly biased source; it
# is not a full-entropy claim. Not yet measured on hardware: tighten it once
# the measured values are known.
MIN_ENTROPY_PER_BIT = 0.95


def collect_bits(adapter_id, outfile):
    """Run test_ro on the board, writing the bits to outfile."""
    xe = TESTS_DIR / "test_ro" / "bin" / "test_ro.xe"
    assert xe.exists(), f"Cannot find {xe}; build the tests first"
    with FileLock(TESTS_DIR / "xrun.lock"):
        assert Pyxrun.run(xe, adapter_id=adapter_id, appargs=[str(outfile)], timeout=600), \
            "test_ro failed on the board"
    assert outfile.exists() and outfile.stat().st_size == 1000000, f"{outfile} incomplete"


def analyse(outfile):
    """Run the SP 800-90B IID assessment on the bits; return its output."""
    if not ANALYSER.exists():
        pytest.fail(f"Cannot find {ANALYSER}; build it with make in {ANALYSER_DIR}")
    env = dict(os.environ)
    env["LD_LIBRARY_PATH"] = os.pathsep.join(filter(None, [str(ANALYSER_DIR),
                                                           env.get("LD_LIBRARY_PATH")]))
    result = subprocess.run([str(ANALYSER), str(outfile)], cwd=ANALYSER_DIR, env=env,
                            capture_output=True, text=True, timeout=1800, check=True)
    print(result.stdout)
    return result.stdout


def test_ro_entropy_hw(adapter_id, tmp_path):
    outfile = tmp_path / "ro_bits.bin"
    collect_bits(adapter_id, outfile)
    output = analyse(outfile)

    assert "Warning" not in output
    assert "Passed chi square tests" in output
    assert "Passed length of longest repeated substring test" in output
    assert "Passed IID permutation tests" in output

    # The IID tests compare against the observed symbol probabilities, so a
    # biased source can pass them: check the entropy estimate too
    match = re.search(r"^H_original: ([0-9.]+)$", output, re.M)
    assert match, "No H_original in the assessment"
    print(f"Min-entropy: {match.group(1)} bits per bit (minimum {MIN_ENTROPY_PER_BIT})")
    assert float(match.group(1)) >= MIN_ENTROPY_PER_BIT, \
        f"Min-entropy {match.group(1)} bits per bit is below {MIN_ENTROPY_PER_BIT}"
