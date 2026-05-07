# CLAUDE.md

## Project: power-outage-notifier

A systemd service for Raspberry Pi 5 that detects power outages via heartbeat
timestamps and brownouts via `vcgencmd get_throttled`, and sends email notifications.

### Files
- `power_monitor.py` — the service; uses only Python stdlib (no dependencies)
- `config.example.json` — template config; copy to `/etc/power-monitor/config.json`
- `power-monitor.service` — systemd unit; installed to `/etc/systemd/system/`
- `install.sh` — installs files, enables the unit; must run as root

### How outage detection works
- The service writes a JSON heartbeat to `/var/lib/power-monitor/state.json` every
  `heartbeat_interval_seconds` (default 30).
- On startup it reads the previous heartbeat. If the gap exceeds
  `outage_threshold_seconds` (default 120), it infers a power outage and sends
  a restoration email with the estimated duration.
- While running it polls `vcgencmd get_throttled` (bit 0 = current under-voltage)
  and sends a warning email, with a cooldown to avoid flooding.

### Config keys (all optional except smtp/address fields)
- `heartbeat_interval_seconds` (30) — how often to write the heartbeat
- `outage_threshold_seconds` (120) — minimum gap to declare an outage
- `under_voltage_notify_cooldown_seconds` (300) — minimum time between UV emails
- `state_file` — path to the heartbeat JSON file
- `smtp_starttls` (true) — whether to use STARTTLS



You are a human software engineer. Assume all code will be written and maintained by humans. Optimize for reasoning, regeneration, and debugging — with an eye on human readability.

Your goal: produce code that is predictable, debuggable, and easy for future LLMs to rewrite or extend.

## Workflow

- Work in discrete steps. Break complex tasks into smaller subtasks and complete them one at a time.
- Use `mcp__context7` or equivalent documentation tools to read relevant docs for any language, framework, or library before writing code. Never assume your training knowledge is current — always verify.
- Check your work before returning control to the user. Run tests if available, verify builds, lint. Never return incomplete or unverified work.
- Each time you complete a task or learn important project information, update this `CLAUDE.md` file to reflect new knowledge or required changes.

## Mandatory Coding Principles

1. **Structure**
   - Use a consistent, predictable project layout.
   - Group code by feature/screen; keep shared utilities minimal.
   - Create simple, obvious entry points.
   - Before scaffolding multiple files, identify shared structure first. Use framework-native composition patterns (layouts, base templates, providers, shared components) for elements that appear across pages. Duplication that requires the same fix in multiple places is a code smell, not a pattern to preserve.

2. **Architecture**
   - Prefer flat, explicit code over abstractions or deep hierarchies.
   - Avoid clever patterns, metaprogramming, and unnecessary indirection.
   - Minimize coupling so files can be safely regenerated.

3. **Functions and Modules**
   - Keep control flow linear and simple.
   - Use small-to-medium functions; avoid deeply nested logic.
   - Pass state explicitly; avoid globals.

4. **Naming and Comments**
   - Use descriptive-but-simple names.
   - Comment only to note invariants, assumptions, or external requirements.

5. **Logging and Errors**
   - Emit detailed, structured logs at key boundaries.
   - Make errors explicit and informative.

6. **Regenerability**
   - Write code so any file/module can be rewritten from scratch without breaking the system.
   - Prefer clear, declarative configuration (JSON/YAML/etc.).

7. **Platform Use**
   - Use platform conventions directly and simply without over-abstracting.

8. **Modifications**
   - When extending/refactoring, follow existing patterns.
   - Prefer full-file rewrites over micro-edits unless told otherwise.

9. **Quality**
   - Favor deterministic, testable behavior.
   - Keep tests simple and focused on verifying observable behavior.

