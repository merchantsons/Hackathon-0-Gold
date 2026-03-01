"""
ralph_wiggum_hook.py — Autonomous Multi-Step Task Loop (Gold Tier)
==================================================================
The "Ralph Wiggum" stop hook implements autonomous multi-step task
completion. Named after the pattern described in the hackathon spec:

  1. Orchestrator creates a task state file with a prompt
  2. Claude processes the task
  3. Claude tries to exit
  4. Stop hook checks: Is the task file in /Done?
     → YES: Allow exit (task complete)
     → NO:  Block exit, re-inject prompt, allow Claude to see its
             own previous output (loop continues)
  5. Repeat until complete OR max iterations reached

Two completion strategies (both supported):
  A. PROMISE-BASED (simple):
     Claude outputs <promise>TASK_COMPLETE</promise> in its response
  B. FILE MOVEMENT (advanced, Gold tier default):
     Stop hook detects when task file moves to /Done

This module provides:
  RalphWiggumLoop  — Core loop class (use programmatically)
  run_task()       — High-level convenience function
  CLI              — python ralph_wiggum_hook.py --task "..." --max 10

Usage as a stop hook (called by Claude Code's hook system):
  Configure in .claude/settings.json:
    {
      "hooks": {
        "Stop": [{"command": "python ralph_wiggum_hook.py --hook-mode"}]
      }
    }

Usage programmatically (from orchestrator):
  from ralph_wiggum_hook import run_task
  result = run_task(
      prompt="Process all files in /Needs_Action",
      task_name="process_inbox",
      max_iterations=10,
  )

Author: AI Employee Gold Tier — GIAIC Roll # 00037391
"""

import os
import sys
import json
import time
import signal
import logging
import argparse
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Optional

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except AttributeError:
        pass

# ─────────────────────────────────────────────────────────────────────────────
# CONFIGURATION
# ─────────────────────────────────────────────────────────────────────────────

VAULT_ROOT  = Path(__file__).parent / "AI_Employee_Vault"
DONE_DIR    = VAULT_ROOT / "Done"
LOGS_DIR    = VAULT_ROOT / "Logs"
PLANS_DIR   = VAULT_ROOT / "Plans"

HOOK_VERSION = "1.0.0"

DEV_MODE = os.environ.get("DEV_MODE", "false").lower() in ("true", "1", "yes")
DRY_RUN  = os.environ.get("DRY_RUN",  "false").lower() in ("true", "1", "yes")

DEFAULT_MAX_ITERATIONS = int(os.environ.get("RALPH_MAX_ITERATIONS", "10"))
DEFAULT_RETRY_DELAY    = int(os.environ.get("RALPH_RETRY_DELAY",    "3"))    # seconds

PROMISE_TAG   = "TASK_COMPLETE"
PROMISE_START = f"<promise>{PROMISE_TAG}</promise>"

# ─────────────────────────────────────────────────────────────────────────────
# LOGGING
# ─────────────────────────────────────────────────────────────────────────────

LOGS_DIR.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)-8s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[
        logging.FileHandler(LOGS_DIR / "ralph_wiggum.log", encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger("RalphWiggum")


# ═════════════════════════════════════════════════════════════════════════════
# TASK STATE FILE
# ═════════════════════════════════════════════════════════════════════════════

class TaskState:
    """
    Manages the lifecycle of a Ralph Wiggum task state file.

    State file lives at:  /Vault/Logs/rw_state_<task_name>.json

    Schema:
      {
        "task_name":   string,
        "prompt":      string,
        "status":      "running" | "complete" | "failed" | "max_iterations",
        "iteration":   int,
        "max_iterations": int,
        "created_at":  ISO datetime,
        "updated_at":  ISO datetime,
        "output_file": path to Done/ marker,
        "history":     [{"iteration": n, "timestamp": ..., "output_preview": ...}]
      }
    """

    def __init__(self, task_name: str, prompt: str,
                 max_iterations: int = DEFAULT_MAX_ITERATIONS):
        self.task_name      = task_name
        self.prompt         = prompt
        self.max_iterations = max_iterations
        self.state_file     = LOGS_DIR / f"rw_state_{task_name}.json"
        self.output_marker  = DONE_DIR / f"RW_DONE_{task_name}.md"
        self._data: dict    = {}
        self._load_or_create()

    def _load_or_create(self):
        if self.state_file.exists():
            try:
                self._data = json.loads(self.state_file.read_text(encoding="utf-8"))
                logger.info(f"TaskState: loaded existing state for '{self.task_name}' "
                            f"(iteration {self._data.get('iteration', 0)})")
                return
            except Exception:
                pass
        # Create fresh
        self._data = {
            "task_name":      self.task_name,
            "prompt":         self.prompt,
            "status":         "running",
            "iteration":      0,
            "max_iterations": self.max_iterations,
            "created_at":     datetime.now().isoformat(),
            "updated_at":     datetime.now().isoformat(),
            "output_marker":  str(self.output_marker),
            "history":        [],
        }
        self._save()
        logger.info(f"TaskState: created new task '{self.task_name}'")

    def _save(self):
        self._data["updated_at"] = datetime.now().isoformat()
        try:
            self.state_file.write_text(json.dumps(self._data, indent=2), encoding="utf-8")
        except Exception as exc:
            logger.warning(f"TaskState save failed: {exc}")

    @property
    def iteration(self) -> int:
        return self._data.get("iteration", 0)

    @property
    def status(self) -> str:
        return self._data.get("status", "running")

    def increment_iteration(self, output_preview: str = ""):
        self._data["iteration"] = self.iteration + 1
        self._data["history"].append({
            "iteration":      self._data["iteration"],
            "timestamp":      datetime.now().isoformat(),
            "output_preview": output_preview[:200],
        })
        self._save()

    def mark_complete(self, reason: str = "task_complete"):
        self._data["status"] = "complete"
        self._data["completed_at"] = datetime.now().isoformat()
        self._data["completion_reason"] = reason
        self._save()
        # Write completion marker in /Done
        DONE_DIR.mkdir(parents=True, exist_ok=True)
        self.output_marker.write_text(
            f"---\nstatus: complete\ntask: {self.task_name}\n"
            f"completed: {datetime.now().isoformat()}\nreason: {reason}\n---\n\n"
            f"Task '{self.task_name}' completed after {self.iteration} iteration(s).\n",
            encoding="utf-8",
        )
        logger.info(f"TaskState: '{self.task_name}' marked complete ({reason})")

    def mark_failed(self, reason: str = "max_iterations"):
        self._data["status"] = reason
        self._save()
        logger.warning(f"TaskState: '{self.task_name}' failed ({reason})")

    def is_complete_by_file(self) -> bool:
        """Check if any file with task_name prefix appeared in /Done."""
        if self.output_marker.exists():
            return True
        # Also check for any .md in Done/ containing task_name
        if DONE_DIR.exists():
            for f in DONE_DIR.iterdir():
                if self.task_name.lower() in f.name.lower() and f.is_file():
                    return True
        return False

    def is_complete_by_promise(self, output_text: str) -> bool:
        """Check if Claude output contains the promise tag."""
        return PROMISE_START in output_text or PROMISE_TAG in output_text

    def cleanup(self):
        """Remove state file after completion."""
        try:
            self.state_file.unlink(missing_ok=True)
        except Exception:
            pass


# ═════════════════════════════════════════════════════════════════════════════
# RALPH WIGGUM LOOP
# ═════════════════════════════════════════════════════════════════════════════

class RalphWiggumLoop:
    """
    Autonomous multi-step task completion loop.

    Drives the Claude agent script until the task is declared complete
    (either via promise tag in output OR file movement to /Done).

    Each iteration:
      1. Builds an enriched prompt (original + previous output context)
      2. Runs the Claude agent with the prompt
      3. Checks completion signals
      4. If not done: increments iteration and loops
      5. If done: writes Done/ marker and exits
    """

    def __init__(self, task_name: str, prompt: str,
                 max_iterations: int = DEFAULT_MAX_ITERATIONS,
                 completion_strategy: str = "file",  # "file" | "promise" | "both"
                 agent_script: str = "claude_agent.py",
                 retry_delay: int = DEFAULT_RETRY_DELAY):
        self.state              = TaskState(task_name, prompt, max_iterations)
        self.prompt             = prompt
        self.completion_strategy = completion_strategy
        self.agent_script       = Path(__file__).parent / agent_script
        self.retry_delay        = retry_delay
        self._previous_output   = ""

    def run(self) -> dict:
        """
        Execute the Ralph Wiggum loop.
        Returns a result dict with status, iterations, and completion_reason.
        """
        logger.info(f"[RalphWiggum] Starting loop: task='{self.state.task_name}' "
                    f"max={self.state.max_iterations} strategy={self.completion_strategy}")

        if self.state.is_complete_by_file():
            logger.info("[RalphWiggum] Task already complete (found in /Done)")
            return self._result("already_complete", 0)

        for iteration in range(1, self.state.max_iterations + 1):
            logger.info(f"[RalphWiggum] ── Iteration {iteration}/{self.state.max_iterations} ──")

            # Build enriched prompt
            enriched_prompt = self._build_prompt(iteration)

            # Run the agent
            output, success = self._run_agent(enriched_prompt, iteration)
            self.state.increment_iteration(output[:200])
            self._previous_output = output

            # Write iteration log to vault
            self._write_iteration_log(iteration, enriched_prompt, output, success)

            # Check completion
            complete, reason = self._check_completion(output, success)
            if complete:
                self.state.mark_complete(reason)
                logger.info(f"[RalphWiggum] COMPLETE after {iteration} iteration(s): {reason}")
                return self._result(reason, iteration)

            # Not complete — check if max iterations reached
            if iteration >= self.state.max_iterations:
                self.state.mark_failed("max_iterations")
                logger.warning(f"[RalphWiggum] MAX ITERATIONS ({self.state.max_iterations}) reached")
                self._write_escalation_to_vault(iteration)
                return self._result("max_iterations_reached", iteration)

            # Pause before next iteration
            logger.info(f"[RalphWiggum] Not complete. Retrying in {self.retry_delay}s…")
            time.sleep(self.retry_delay)

        return self._result("loop_exhausted", self.state.max_iterations)

    def _build_prompt(self, iteration: int) -> str:
        """Enrich the original prompt with iteration context."""
        if iteration == 1:
            return self.prompt

        context = (
            f"\n\n[RALPH WIGGUM — Iteration {iteration}/{self.state.max_iterations}]\n"
            f"Previous attempt output (last 500 chars):\n"
            f"```\n{self._previous_output[-500:]}\n```\n\n"
            f"The task is NOT yet complete. Continue from where you left off.\n"
            f"When done, output: {PROMISE_START}\n"
        )
        return self.prompt + context

    def _run_agent(self, prompt: str, iteration: int) -> tuple[str, bool]:
        """
        Run claude_agent.py with the prompt.
        Returns (output_text, success_bool).
        """
        if DRY_RUN:
            logger.info(f"  [DRY_RUN] Would run agent (iteration {iteration})")
            return f"[DRY_RUN] Iteration {iteration} — {PROMISE_START}", True

        if DEV_MODE:
            # Simulate task completion on iteration 2
            if iteration >= 2:
                return f"[DEV_MODE] Task completed successfully. {PROMISE_START}", True
            return f"[DEV_MODE] Processing... iteration {iteration}", True

        cmd = [sys.executable, str(self.agent_script)]
        # Write prompt to a temp file so we can pass it cleanly
        prompt_file = LOGS_DIR / f"rw_prompt_{self.state.task_name}.txt"
        try:
            prompt_file.write_text(prompt, encoding="utf-8")
            cmd += ["--ralph-prompt", str(prompt_file)]
        except Exception:
            pass

        try:
            result = subprocess.run(
                cmd,
                cwd=Path(__file__).parent,
                capture_output=True,
                text=True,
                timeout=300,  # 5 min per iteration
                encoding="utf-8",
                errors="replace",
            )
            output = (result.stdout + result.stderr).strip()
            return output, result.returncode == 0
        except subprocess.TimeoutExpired:
            logger.warning(f"  Iteration {iteration} timed out")
            return "TIMEOUT", False
        except Exception as exc:
            logger.error(f"  Agent error: {exc}")
            return str(exc), False
        finally:
            try:
                prompt_file.unlink(missing_ok=True)
            except Exception:
                pass

    def _check_completion(self, output: str, agent_success: bool) -> tuple[bool, str]:
        """
        Check if the task is done.
        Returns (is_complete, reason).
        """
        # File-based completion
        if self.completion_strategy in ("file", "both"):
            if self.state.is_complete_by_file():
                return True, "file_moved_to_done"

        # Promise-based completion
        if self.completion_strategy in ("promise", "both"):
            if self.state.is_complete_by_promise(output):
                return True, "promise_tag_found"

        # Fallback: if agent succeeded and strategy is "promise", check output
        if agent_success and PROMISE_TAG in output:
            return True, "promise_tag_found"

        return False, "not_complete"

    def _write_iteration_log(self, iteration: int, prompt: str,
                              output: str, success: bool):
        """Write per-iteration log to Plans/ for audit."""
        PLANS_DIR.mkdir(parents=True, exist_ok=True)
        log_path = PLANS_DIR / f"RW_{self.state.task_name}_iter{iteration}.md"
        content = (
            f"---\n"
            f"type: ralph_wiggum_iteration\n"
            f"task: {self.state.task_name}\n"
            f"iteration: {iteration}\n"
            f"timestamp: {datetime.now().isoformat()}\n"
            f"success: {success}\n"
            f"---\n\n"
            f"## Prompt\n```\n{prompt[:500]}\n```\n\n"
            f"## Output\n```\n{output[:500]}\n```\n"
        )
        try:
            log_path.write_text(content, encoding="utf-8")
        except Exception:
            pass

    def _write_escalation_to_vault(self, iterations: int):
        """Write an escalation notice to Needs_Action/ when max iterations hit."""
        needs_action = VAULT_ROOT / "Needs_Action"
        needs_action.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        fp = needs_action / f"ESCALATION_RW_{self.state.task_name}_{ts}.md"
        content = (
            f"---\ntype: escalation\npriority: high\n"
            f"task: {self.state.task_name}\niterations: {iterations}\n"
            f"timestamp: {datetime.now().isoformat()}\nstatus: pending\n---\n\n"
            f"# Escalation: Task Incomplete After {iterations} Iterations\n\n"
            f"**Task:** `{self.state.task_name}`\n\n"
            f"**Prompt:** {self.prompt[:200]}…\n\n"
            f"**Iterations attempted:** {iterations}/{self.state.max_iterations}\n\n"
            f"## Action Required\n"
            f"Human review needed. The AI Employee could not complete this task autonomously.\n"
        )
        try:
            fp.write_text(content, encoding="utf-8")
            logger.info(f"Escalation written: {fp}")
        except Exception as exc:
            logger.warning(f"Could not write escalation: {exc}")

    _COMPLETE_REASONS = frozenset({
        "task_complete", "file_moved_to_done", "promise_tag_found",
        "already_complete", "complete",
    })

    def _result(self, reason: str, iterations: int) -> dict:
        is_complete = (
            reason in self._COMPLETE_REASONS
            or "complete" in reason
            or "done" in reason
        )
        return {
            "task_name":  self.state.task_name,
            "status":     "complete" if is_complete else "incomplete",
            "reason":     reason,
            "iterations": iterations,
            "timestamp":  datetime.now().isoformat(),
        }


# ═════════════════════════════════════════════════════════════════════════════
# HOOK MODE  (called by Claude Code's Stop hook)
# ═════════════════════════════════════════════════════════════════════════════

def run_hook_mode():
    """
    Called by Claude Code as a Stop hook.
    Reads the active task from the state file.
    Returns exit code 0 → allow Claude to stop.
    Returns exit code 2 → block stop, re-inject prompt.
    """
    # Find the most recent running task
    state_files = sorted(LOGS_DIR.glob("rw_state_*.json"),
                          key=lambda f: f.stat().st_mtime, reverse=True)
    if not state_files:
        # No active task — allow exit
        sys.exit(0)

    state_file = state_files[0]
    try:
        data = json.loads(state_file.read_text(encoding="utf-8"))
    except Exception:
        sys.exit(0)

    if data.get("status") != "running":
        sys.exit(0)  # Task done — allow exit

    task_name  = data.get("task_name", "unknown")
    iteration  = data.get("iteration", 0)
    max_iters  = data.get("max_iterations", DEFAULT_MAX_ITERATIONS)
    prompt     = data.get("prompt", "")

    # Check if max iterations reached
    if iteration >= max_iters:
        logger.warning(f"[Hook] Max iterations ({max_iters}) reached for '{task_name}'")
        sys.exit(0)  # Allow exit with warning

    # Check file completion
    done_marker = DONE_DIR / f"RW_DONE_{task_name}.md"
    if done_marker.exists():
        logger.info(f"[Hook] Task '{task_name}' complete (found in /Done)")
        data["status"] = "complete"
        state_file.write_text(json.dumps(data, indent=2), encoding="utf-8")
        sys.exit(0)  # Allow exit

    # Task not done — re-inject prompt
    next_iteration = iteration + 1
    re_inject = (
        f"{prompt}\n\n"
        f"[RALPH WIGGUM — Re-injection {next_iteration}/{max_iters}]\n"
        f"Continue working until the task is complete.\n"
        f"When done, output: {PROMISE_START}\n"
    )

    logger.info(f"[Hook] Blocking exit for '{task_name}' — injecting iteration {next_iteration}")
    print(re_inject, flush=True)

    # Update iteration count
    data["iteration"] = next_iteration
    data["updated_at"] = datetime.now().isoformat()
    state_file.write_text(json.dumps(data, indent=2), encoding="utf-8")

    sys.exit(2)  # Non-zero → Claude Code blocks exit and re-runs with stdout as new prompt


# ═════════════════════════════════════════════════════════════════════════════
# CONVENIENCE FUNCTION
# ═════════════════════════════════════════════════════════════════════════════

def run_task(prompt: str, task_name: str = None, max_iterations: int = None,
             completion_strategy: str = "both") -> dict:
    """
    High-level function: create and run a Ralph Wiggum loop for a task.

    Args:
      prompt:               The task instruction for Claude
      task_name:            Unique identifier (auto-generated if None)
      max_iterations:       Override default max iterations
      completion_strategy:  "file", "promise", or "both"

    Returns:
      dict with status, iterations, reason, timestamp
    """
    if task_name is None:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        task_name = f"task_{ts}"
    if max_iterations is None:
        max_iterations = DEFAULT_MAX_ITERATIONS

    loop = RalphWiggumLoop(
        task_name            = task_name,
        prompt               = prompt,
        max_iterations       = max_iterations,
        completion_strategy  = completion_strategy,
    )
    return loop.run()


# ═════════════════════════════════════════════════════════════════════════════
# CLI
# ═════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Ralph Wiggum — Autonomous Multi-Step Task Loop (Gold Tier)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Run a task with automatic looping
  python ralph_wiggum_hook.py --task "Process all emails in Needs_Action" --max 5

  # Run as Claude Code stop hook (called internally)
  python ralph_wiggum_hook.py --hook-mode

  # Demo (no Claude required)
  python ralph_wiggum_hook.py --demo
        """,
    )
    parser.add_argument("--task", metavar="PROMPT",
                        help="Task prompt to run autonomously")
    parser.add_argument("--name", metavar="TASK_NAME",
                        help="Task identifier (default: auto-generated)")
    parser.add_argument("--max", type=int, default=DEFAULT_MAX_ITERATIONS,
                        help=f"Max iterations (default: {DEFAULT_MAX_ITERATIONS})")
    parser.add_argument("--strategy", choices=["file", "promise", "both"],
                        default="both", help="Completion detection strategy")
    parser.add_argument("--hook-mode", action="store_true",
                        help="Run as Claude Code stop hook")
    parser.add_argument("--demo", action="store_true",
                        help="Run a demonstration (DEV_MODE)")
    parser.add_argument("--list-tasks", action="store_true",
                        help="List all active/recent task states")
    args = parser.parse_args()

    if args.hook_mode:
        run_hook_mode()

    elif args.demo:
        os.environ["DEV_MODE"] = "true"
        DEV_MODE = True
        print(f"\n{'='*60}")
        print(f" Ralph Wiggum Loop v{HOOK_VERSION} — Demo")
        print(f"{'='*60}\n")
        result = run_task(
            prompt="Process all pending tasks in /Needs_Action and move them to /Done",
            task_name="demo_task",
            max_iterations=3,
            completion_strategy="promise",
        )
        print(f"\nResult: {json.dumps(result, indent=2)}")

    elif args.list_tasks:
        state_files = sorted(LOGS_DIR.glob("rw_state_*.json"),
                              key=lambda f: f.stat().st_mtime, reverse=True)
        if not state_files:
            print("No active task states found.")
        else:
            print(f"\n{'Task Name':<30} {'Status':<15} {'Itr':<5} {'Updated'}")
            print("-" * 70)
            for sf in state_files[:20]:
                try:
                    d = json.loads(sf.read_text(encoding="utf-8"))
                    print(f"{d.get('task_name','?'):<30} "
                          f"{d.get('status','?'):<15} "
                          f"{d.get('iteration',0):<5} "
                          f"{d.get('updated_at','?')[:19]}")
                except Exception:
                    print(f"  {sf.name}: (unreadable)")

    elif args.task:
        result = run_task(
            prompt=args.task,
            task_name=args.name,
            max_iterations=args.max,
            completion_strategy=args.strategy,
        )
        print(f"\nTask result: {json.dumps(result, indent=2)}")
        sys.exit(0 if result["status"] == "complete" else 1)

    else:
        parser.print_help()
