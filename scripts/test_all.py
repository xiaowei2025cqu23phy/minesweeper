#!/usr/bin/env python3
"""Run the scanmines test suites from one cross-platform entry point.

Examples:
    python scripts/test_all.py            # Python + Web + C++ logic
    python scripts/test_all.py --qt       # ... and build/run the Qt target
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MSYS_BIN = Path(r"C:\msys64\mingw64\bin")
MSYS_PREFIX = Path(r"C:\msys64\mingw64")


def _find(names: tuple[str, ...]) -> str | None:
    for name in names:
        found = shutil.which(name)
        if found:
            return found
    for name in names:
        candidate = MSYS_BIN / f"{name}.exe"
        if candidate.exists():
            return str(candidate)
    return None


def _run(label: str, command: list[str], *, cwd: Path = ROOT, env: dict | None = None) -> bool:
    print(f"\n==> {label}", flush=True)
    print("   " + subprocess.list2cmdline(command), flush=True)
    run_env = os.environ.copy()
    run_env.setdefault("PYTHONUTF8", "1")
    if env:
        run_env.update(env)
    try:
        result = subprocess.run(
            command,
            cwd=cwd,
            env=run_env,
            timeout=420,
            check=False,
        )
    except subprocess.TimeoutExpired:
        print(f"[FAIL] {label}: timed out after 420 seconds", flush=True)
        return False
    except OSError as exc:
        print(f"[FAIL] {label}: {exc}", flush=True)
        return False
    ok = result.returncode == 0
    print(f"[{'PASS' if ok else 'FAIL'}] {label}", flush=True)
    return ok


def run_python_tests() -> bool:
    return _run(
        "Python tests",
        [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-t", ".", "-v"],
    )


def run_web_tests() -> bool:
    node = _find(("node", "node.exe"))
    if not node:
        print("\n[SKIP] Web tests: Node.js was not found")
        return True
    return _run("Web logic tests", [node, str(ROOT / "tests" / "web_logic_test.js")])


def run_web_ui_tests() -> bool:
    node = _find(("node", "node.exe"))
    if not node:
        print("\n[SKIP] Web UI tests: Node.js was not found")
        return True
    return _run(
        "Web UI tests (real browser; auto-skips without Node 22+/browser)",
        [node, str(ROOT / "tests" / "web_ui_test.js")],
    )


def run_cpp_logic_tests() -> bool:
    compiler = _find(("g++", "g++.exe", "clang++", "clang++.exe"))
    if not compiler:
        print("\n[SKIP] C++ logic tests: no C++ compiler was found")
        return True
    with tempfile.TemporaryDirectory(prefix="scanmines-cpp-") as tmp:
        binary = Path(tmp) / ("game_logic_test.exe" if os.name == "nt" else "game_logic_test")
        compile_ok = _run(
            "Compile C++ logic tests",
            [
                compiler,
                "-std=c++17",
                "-O2",
                "-Wall",
                "-Wextra",
                str(ROOT / "tests" / "game_logic_test.cpp"),
                "-o",
                str(binary),
            ],
        )
        if not compile_ok:
            return False
        env = {"PATH": f"{MSYS_BIN}{os.pathsep}{os.environ.get('PATH', '')}"} if os.name == "nt" else None
        return _run("C++ logic tests", [str(binary)], env=env)


def run_contract_parity() -> bool:
    return _run(
        "Cross-language contract parity",
        [sys.executable, str(ROOT / "scripts" / "check_contract_parity.py")],
    )


def run_qt_build() -> bool:
    cmake = _find(("cmake", "cmake.exe"))
    ctest = _find(("ctest", "ctest.exe"))
    if not cmake or not ctest:
        print("\n[FAIL] Qt build: cmake/ctest was not found")
        return False

    source = ROOT / "cpp-minesweeper" / "qt-minesweeper"
    with tempfile.TemporaryDirectory(prefix="scanmines-qt-") as tmp:
        build = Path(tmp) / "build"
        configure = [
            cmake,
            "-S",
            str(source),
            "-B",
            str(build),
            "-DCMAKE_BUILD_TYPE=Release",
            "-DBUILD_TESTING=ON",
        ]
        if os.name == "nt":
            if not MSYS_PREFIX.exists():
                print("\n[FAIL] Qt build: expected MSYS2 Qt at C:\\msys64\\mingw64")
                return False
            configure += [
                "-G",
                "MinGW Makefiles",
                f"-DCMAKE_PREFIX_PATH={MSYS_PREFIX.as_posix()}",
            ]
        if not _run("Configure Qt project", configure):
            return False
        if not _run("Build Qt project and logic tests", [cmake, "--build", str(build), "--parallel", "4"]):
            return False
        env = {"QT_QPA_PLATFORM": "offscreen"}
        if os.name == "nt":
            env["PATH"] = f"{MSYS_BIN}{os.pathsep}{os.environ.get('PATH', '')}"
        return _run(
            "CTest (Qt + logic)",
            [ctest, "--test-dir", str(build), "--output-on-failure"],
            env=env,
        )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-python", action="store_true", help="skip Python tests")
    parser.add_argument("--skip-web", action="store_true", help="skip Node web tests")
    parser.add_argument("--skip-web-ui", action="store_true", help="skip the real-browser UI test")
    parser.add_argument("--skip-cpp", action="store_true", help="skip the direct g++ logic test")
    parser.add_argument("--skip-parity", action="store_true", help="skip cross-language rule scenarios")
    parser.add_argument("--qt", action="store_true", help="configure, build and ctest the Qt project")
    args = parser.parse_args()

    results: list[tuple[str, bool]] = []
    if not args.skip_python:
        results.append(("Python", run_python_tests()))
    if not args.skip_web:
        results.append(("Web", run_web_tests()))
        if not args.skip_web_ui:
            results.append(("Web UI", run_web_ui_tests()))
    if not args.skip_cpp:
        results.append(("C++ logic", run_cpp_logic_tests()))
    if not args.skip_parity:
        results.append(("Contract parity", run_contract_parity()))
    if args.qt:
        results.append(("Qt build", run_qt_build()))

    print("\n" + "=" * 50)
    for name, ok in results:
        print(f"{'PASS' if ok else 'FAIL'}  {name}")
    if not results:
        print("No test suite was selected.")
        return 2
    return 0 if all(ok for _, ok in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
