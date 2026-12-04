"""一键跑验收用例并生成机器可读证据日志。

产出：
- docs/checks/unit.log：命令、每条用例名、passed 数、退出码；
- docs/checks/ac-states.log：固定字段 AC | 状态项 | 期望值 | 实测值 | 证据文件（手工维护）。

用法：python scripts/run_checks.py
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
CHECK_DIR = REPO_ROOT / "docs" / "checks"
CASE_PATTERN = re.compile(r"tests[\\/].*(PASSED|FAILED|ERROR|SKIPPED)")


def run_pytest() -> tuple[int, str]:
    """跑 pytest（-v），返回退出码与合并输出。"""
    command = [sys.executable, "-m", "pytest", "-v", "tests"]
    completed = subprocess.run(
        command, cwd=REPO_ROOT, capture_output=True, text=True,
        encoding="utf-8", errors="replace",
    )
    return completed.returncode, completed.stdout + completed.stderr


def write_unit_log(exit_code: int, output: str) -> None:
    """写 docs/checks/unit.log。"""
    CHECK_DIR.mkdir(parents=True, exist_ok=True)
    cases = [line.rstrip() for line in output.splitlines() if CASE_PATTERN.search(line)]
    passed = sum(1 for line in cases if "PASSED" in line)
    failed = sum(1 for line in cases if "FAILED" in line or "ERROR" in line)
    summary = [line.strip() for line in output.splitlines() if re.search(r"\d+ (passed|failed|error)", line)]
    lines = [
        "command: python -m pytest -v tests",
        f"python: {sys.version.split()[0]}",
        f"passed: {passed}",
        f"failed: {failed}",
        f"exit_code: {exit_code}",
    ]
    if summary:
        lines.append(f"summary: {summary[-1]}")
    lines.append("--- test cases ---")
    lines.extend(cases)
    lines.append("--- pytest output tail ---")
    lines.extend(output.splitlines()[-12:])
    (CHECK_DIR / "unit.log").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    """主流程。"""
    exit_code, output = run_pytest()
    write_unit_log(exit_code, output)
    tail = "\n".join(output.splitlines()[-12:])
    sys.stdout.buffer.write(tail.encode("utf-8", errors="replace"))
    sys.stdout.buffer.write(f"\nexit_code={exit_code}\n".encode("utf-8"))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
