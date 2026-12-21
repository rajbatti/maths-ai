"""
Stage 3: Sandboxed SymPy Verification — Critical Zero-Hallucination Gate (Section 5.1).
Executes sympy_verification_code inside an isolated, network-disabled Docker container
(or strict restricted subprocess in local dev) with a 3-second CPU timeout.
"""

from __future__ import annotations

import ast
import os
import subprocess
import sys
from dataclasses import dataclass

FORBIDDEN_IMPORTS = {
    "os", "sys", "subprocess", "socket", "urllib", "http", "requests", "httpx",
    "shutil", "pathlib", "ctypes", "multiprocessing", "threading", "pickle",
}
FORBIDDEN_CALLS = {"open", "eval", "exec", "__import__", "compile", "input"}


@dataclass(frozen=True)
class VerificationResult:
    passed: bool
    computed_output: str
    expected_output: str
    error: str | None = None
    mode: str = "subprocess"


def static_safety_check(code: str) -> str | None:
    """AST guard preventing unsafe imports/calls before execution."""
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        return f"SyntaxError: {exc.msg}"

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root = alias.name.split(".")[0]
                if root in FORBIDDEN_IMPORTS:
                    return f"Forbidden import: {root}"
        elif isinstance(node, ast.ImportFrom):
            root = (node.module or "").split(".")[0]
            if root in FORBIDDEN_IMPORTS:
                return f"Forbidden import: {root}"
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id in FORBIDDEN_CALLS:
                return f"Forbidden builtin call: {node.func.id}"
    return None


def verify_with_sympy(
    code: str,
    expected_value: str,
    timeout_sec: float = 3.0,
    use_docker: bool | None = None,
) -> VerificationResult:
    """
    Runs code with a strict 3-second timeout and checks exact normalized stdout match.
    """
    safety_err = static_safety_check(code)
    if safety_err:
        return VerificationResult(
            passed=False,
            computed_output="",
            expected_output=expected_value.strip(),
            error=safety_err,
            mode="ast_guard",
        )

    docker_enabled = (
        use_docker if use_docker is not None else os.getenv("USE_DOCKER_SANDBOX", "false").lower() == "true"
    )
    image = os.getenv("SYMPY_DOCKER_IMAGE", "mathsai-sympy-sandbox:latest")

    if docker_enabled:
        cmd = [
            "docker", "run", "--rm",
            "--network=none",
            "--memory=256m",
            "--cpus=0.5",
            "--pids-limit=32",
            image,
            code,
        ]
        mode = "docker_sandbox"
    else:
        cmd = [sys.executable, "-I", "-c", code]
        mode = "isolated_subprocess"

    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout_sec,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return VerificationResult(
            passed=False,
            computed_output="",
            expected_output=expected_value.strip(),
            error=f"Timeout after {timeout_sec}s",
            mode=mode,
        )

    if proc.returncode != 0:
        return VerificationResult(
            passed=False,
            computed_output=proc.stdout.strip(),
            expected_output=expected_value.strip(),
            error=proc.stderr.strip() or f"Exit code {proc.returncode}",
            mode=mode,
        )

    computed = proc.stdout.strip()
    expected = expected_value.strip()
    passed = computed == expected
    return VerificationResult(
        passed=passed,
        computed_output=computed,
        expected_output=expected,
        error=None if passed else f"Mismatch: computed '{computed}' != expected '{expected}'",
        mode=mode,
    )
