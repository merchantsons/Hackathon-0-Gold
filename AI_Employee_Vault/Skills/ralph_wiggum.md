# Skill: RalphWiggumSkill (Gold Tier)

## Purpose
Implements the "Ralph Wiggum" autonomous multi-step task completion loop.
Drives the AI Employee to work continuously on a task until done — never
giving up until completion or max iterations reached.

## Class
`RalphWiggumSkill` in `claude_agent.py`

## Module
`ralph_wiggum_hook.py` — standalone loop manager + Claude Code stop hook

## How It Works

```
Orchestrator creates task state file with prompt
    ↓
Claude processes the task (iteration 1)
    ↓
Stop hook checks: Is task file in /Done?
    ↓
YES → Allow exit (task complete ✅)
NO  → Block exit, re-inject enriched prompt (loop continues)
    ↓
Repeat until complete OR max_iterations reached
    ↓
If max iterations: write escalation to /Needs_Action (human review)
```

## Two Completion Strategies

### 1. Promise-based (simple)
Claude outputs `<promise>TASK_COMPLETE</promise>` in its response.

### 2. File-movement (advanced, default)
Stop hook detects when a Done/ marker file appears:
`AI_Employee_Vault/Done/RW_DONE_<task_name>.md`

## Usage in Agent

```python
# Run a single task autonomously
result = RalphWiggumSkill.run_autonomous_task(
    prompt="Process all emails in Needs_Action and draft replies",
    task_name="process_inbox_20260222",
    max_iterations=10,
)

# Process entire Needs_Action inbox autonomously
result = RalphWiggumSkill.process_needs_action_autonomously()
```

## Claude Code Hook Configuration
Add to `.claude/settings.json`:
```json
{
  "hooks": {
    "Stop": [{
      "command": "python D:/path/to/Hackathon-0-Gold/ralph_wiggum_hook.py --hook-mode"
    }]
  }
}
```

## CLI

```batch
# Run a task autonomously
python ralph_wiggum_hook.py --task "Process all emails" --max 10

# Demo (DEV_MODE)
python ralph_wiggum_hook.py --demo

# List active tasks
python ralph_wiggum_hook.py --list-tasks

# Run as stop hook
python ralph_wiggum_hook.py --hook-mode
```

## Iteration Log
Each iteration is logged to:
`AI_Employee_Vault/Plans/RW_<task_name>_iter<N>.md`

## Environment Variables
```
RALPH_MAX_ITERATIONS=10    # Max loop iterations
RALPH_RETRY_DELAY=3        # Seconds between iterations
```

## Tier
Gold
