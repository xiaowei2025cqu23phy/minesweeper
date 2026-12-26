#!/usr/bin/env python3
"""Run identical rule scenarios through Python, JavaScript and C++ engines."""

from __future__ import annotations

import difflib
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from minesweeper_core import MinesweeperCore  # noqa: E402


SCENARIOS = {
    "basic reveal, flag, chord": """
NEW 5 5 2
MINES 2 0 0 0 1
STATE
REVEAL 1 1
STATE
FLAG 0 0
FLAG 0 1
STATE
CHORD 1 1
STATE
""",
    "hint prefers a safe reveal over a flag": """
NEW 4 4 2
MINES 2 0 1 1 0
FLAG 0 1
REVEAL 1 1
REVEAL 0 0
REVEAL 0 2
STATE
HINT
""",
    "hint falls back to a certain flag": """
NEW 4 4 2
MINES 2 0 1 1 0
FLAG 0 1
REVEAL 1 1
REVEAL 0 0
STATE
HINT
UNDO
STATE
""",
    "undo after a win or a loss": """
NEW 3 3 1
MINES 1 2 2
STATE
REVEAL 0 0
STATE
UNDO
STATE
REVEAL 2 2
STATE
UNDO
STATE
""",
    "consecutive undo and empty history": """
NEW 4 4 2
MINES 2 0 0 0 1
REVEAL 1 1
FLAG 0 0
FLAG 0 1
UNDO
UNDO
STATE
UNDO
STATE
UNDO
UNDO
""",
    "tiny-board mine sync and rollback": """
NEW 2 2 99
STATE
HINT
REVEAL 0 0
STATE
UNDO
STATE
""",
    "invalid actions leave history untouched": """
NEW 5 5 2
MINES 2 0 0 0 1
REVEAL -1 0
REVEAL 5 5
FLAG 99 99
CHORD 4 4
UNDO
STATE
""",
    "pre-placement hint is deterministic": """
NEW 5 5 2
STATE
HINT
""",
    "chord with no hidden neighbours is a no-op": """
NEW 5 5 7
MINES 7 0 4 4 3 2 3 0 1 3 3 3 4 2 4
FLAG 0 4
FLAG 4 3
FLAG 2 3
FLAG 0 1
FLAG 3 3
FLAG 3 4
FLAG 2 4
REVEAL 0 2
REVEAL 3 1
REVEAL 1 1
REVEAL 4 0
REVEAL 4 1
REVEAL 1 0
REVEAL 3 0
REVEAL 1 3
REVEAL 2 0
REVEAL 4 4
STATE
CHORD 4 4
STATE
UNDO
STATE
""",
}


def _bit(value: bool) -> str:
    return "1" if value else "0"


def run_python(script: str) -> str:
    game: MinesweeperCore | None = None
    output: list[str] = []

    def state_line() -> str:
        assert game is not None
        mine_layout = "".join(
            _bit((r, c) in game.mine_positions)
            for r in range(game.rows)
            for c in range(game.cols)
        )
        board = ",".join(str(game.board[r][c]) for r in range(game.rows) for c in range(game.cols))
        revealed = "".join(_bit(v) for row in game.revealed for v in row)
        flagged = "".join(_bit(v) for row in game.flagged for v in row)
        hint = game.hint()
        hint_text = f"{hint['action']}@{hint['row']},{hint['col']}" if hint else "-"
        exploded = f"{game.exploded_mine[0]},{game.exploded_mine[1]}" if game.exploded_mine else "-"
        fields = [
            "STATE",
            f"rows={game.rows}",
            f"cols={game.cols}",
            f"mines={game.mines}",
            f"placed={_bit(game.mines_placed)}",
            f"minesLeft={game.mines_left()}",
            f"steps={game.steps}",
            f"revealedCount={game.revealed_count}",
            f"flaggedCount={game.flagged_count}",
            f"over={_bit(game.game_over)}",
            f"won={_bit(game.game_won)}",
            f"exploded={exploded}",
            f"mineLayout={mine_layout}",
            f"board={board}",
            f"revealedGrid={revealed}",
            f"flaggedGrid={flagged}",
            f"undo={_bit(game.can_undo())}",
            f"hint={hint_text}",
        ]
        return " ".join(fields)

    for raw_line in script.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        command = parts[0]
        nums = [int(x) for x in parts[1:]]
        if command == "NEW":
            game = MinesweeperCore(nums[0], nums[1], nums[2])
        elif command == "MINES":
            assert game is not None
            game.set_mines(list(zip(nums[1::2], nums[2::2])))
        elif command == "REVEAL":
            assert game is not None
            game.reveal(nums[0], nums[1])
        elif command == "FLAG":
            assert game is not None
            game.toggle_flag(nums[0], nums[1])
        elif command == "CHORD":
            assert game is not None
            game.chord(nums[0], nums[1])
        elif command == "HINT":
            assert game is not None
            hint = game.hint()
            output.append(
                f"HINT {hint['action']} {hint['row']} {hint['col']}" if hint else "HINT -"
            )
        elif command == "UNDO":
            assert game is not None
            output.append(f"UNDO {'true' if game.undo() else 'false'}")
        elif command == "STATE":
            output.append(state_line())
        else:
            raise ValueError(f"unknown command: {command}")
    return "\n".join(output) + "\n"


def _find_tool(names: tuple[str, ...]) -> str | None:
    for name in names:
        found = shutil.which(name)
        if found:
            return found
    fallback = Path(r"C:\msys64\mingw64\bin")
    for name in names:
        candidate = fallback / (name if name.endswith(".exe") else f"{name}.exe")
        if candidate.exists():
            return str(candidate)
    return None


def _run_external(command: list[str], script: str) -> str:
    completed = subprocess.run(
        command,
        cwd=ROOT,
        input=script,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
        check=False,
    )
    if completed.returncode != 0:
        raise RuntimeError(
            f"command failed ({completed.returncode}): {' '.join(command)}\n{completed.stderr}"
        )
    return completed.stdout


def main() -> int:
    node = _find_tool(("node", "node.exe"))
    compiler = _find_tool(("g++", "g++.exe", "clang++", "clang++.exe"))
    if not node or not compiler:
        print("[SKIP] Contract parity needs Node.js and a C++ compiler.")
        return 0

    failures = 0
    with tempfile.TemporaryDirectory(prefix="scanmines-parity-") as tmp:
        binary = Path(tmp) / ("contract_runner.exe" if os.name == "nt" else "contract_runner")
        compile_result = subprocess.run(
            [
                compiler,
                "-std=c++17",
                "-O2",
                str(ROOT / "tests" / "contract_runner.cpp"),
                "-o",
                str(binary),
            ],
            cwd=ROOT,
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            timeout=120,
            check=False,
        )
        if compile_result.returncode != 0:
            print("[FAIL] Could not compile the C++ contract runner:")
            print(compile_result.stderr)
            return 1

        for name, script in SCENARIOS.items():
            try:
                outputs = {
                    "Python": run_python(script),
                    "JavaScript": _run_external(
                        [node, str(ROOT / "tests" / "contract_runner.js")], script
                    ),
                    "C++": _run_external([str(binary)], script),
                }
            except Exception as exc:
                failures += 1
                print(f"[FAIL] {name}: {exc}")
                continue
            reference = outputs["Python"]
            mismatches = [lang for lang, text in outputs.items() if text != reference]
            if mismatches:
                failures += 1
                print(f"[FAIL] {name}: differs for {', '.join(mismatches)}")
                for lang in mismatches:
                    print(f"--- Python vs {lang} ---")
                    print(
                        "".join(
                            difflib.unified_diff(
                                reference.splitlines(True),
                                outputs[lang].splitlines(True),
                                fromfile="Python",
                                tofile=lang,
                            )
                        )
                    )
            else:
                print(f"[PASS] {name}")

    if failures:
        print(f"\n{failures} of {len(SCENARIOS)} contract scenarios differ.")
        return 1
    print(f"\nAll {len(SCENARIOS)} contract scenarios agree across three engines.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
