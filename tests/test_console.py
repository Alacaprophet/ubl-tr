"""Windows'ta yönlendirilmiş çıktıda (cp1252) Türkçe karakterler çökmeye yol açmamalı."""

import os
import pathlib
import subprocess
import sys

import pytest

FIX = pathlib.Path(__file__).parent / "fixtures"


@pytest.mark.parametrize("args", [["ozet"], ["kontrol"], ["json"], ["html", "--basit"]])
def test_no_crash_with_legacy_code_page(args):
    env = dict(os.environ, PYTHONIOENCODING="cp1252", PYTHONUTF8="0")
    r = subprocess.run([sys.executable, "-m", "ubl_tr", *args, str(FIX / "satis.xml")], capture_output=True, env=env)
    out = r.stdout.decode("cp1252", errors="replace") + r.stderr.decode("cp1252", errors="replace")
    assert "Traceback" not in out, out


@pytest.mark.parametrize("args", [["--help"], ["kontrol", "--help"]])
def test_help_with_legacy_code_page(args):
    env = dict(os.environ, PYTHONIOENCODING="cp1252", PYTHONUTF8="0")
    r = subprocess.run([sys.executable, "-m", "ubl_tr", *args], capture_output=True, env=env)
    assert r.returncode == 0, r.stderr.decode("cp1252", errors="replace")
