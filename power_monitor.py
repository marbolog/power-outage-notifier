#!/usr/bin/env python3
"""
Power outage notifier for Raspberry Pi 5.

Strategy:
- Writes a heartbeat timestamp to a state file every N seconds.
- On startup, reads the previous heartbeat. If the gap between last heartbeat
  and current time exceeds the configured threshold, a power outage is assumed
  and a restoration email is sent.
- While running, polls vcgencmd get_throttled for under-voltage conditions and
  sends a warning email (with cooldown to avoid flooding).
"""

import json
import logging
import os
import smtplib
import subprocess
import sys
import time
from datetime import datetime, timezone
from email.message import EmailMessage
from pathlib import Path


LOG_FORMAT = "%(asctime)s %(levelname)s %(message)s"
logging.basicConfig(level=logging.INFO, format=LOG_FORMAT, stream=sys.stdout)
log = logging.getLogger(__name__)


def load_config(path: str) -> dict:
    with open(path) as f:
        cfg = json.load(f)
    required = ["smtp_host", "smtp_port", "from_address", "to_address"]
    missing = [k for k in required if k not in cfg]
    if missing:
        raise ValueError(f"Missing required config keys: {missing}")
    return cfg


def send_email(config: dict, subject: str, body: str) -> None:
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = config["from_address"]
    msg["To"] = config["to_address"]
    msg.set_content(body)

    log.info("Sending email: subject=%r to=%s", subject, config["to_address"])
    with smtplib.SMTP(config["smtp_host"], config["smtp_port"]) as smtp:
        if config.get("smtp_starttls", True):
            smtp.starttls()
        if config.get("smtp_user"):
            smtp.login(config["smtp_user"], config["smtp_password"])
        smtp.send_message(msg)
    log.info("Email sent successfully")


def read_state(state_file: Path) -> dict:
    if not state_file.exists():
        return {}
    try:
        return json.loads(state_file.read_text())
    except Exception as e:
        log.warning("Could not read state file %s: %s", state_file, e)
        return {}


def write_heartbeat(state_file: Path) -> None:
    state_file.parent.mkdir(parents=True, exist_ok=True)
    state = {"last_heartbeat": datetime.now(timezone.utc).isoformat()}
    state_file.write_text(json.dumps(state))
    log.debug("Heartbeat written to %s", state_file)


def get_throttled_bits() -> int:
    """Returns the raw throttled bitmask from vcgencmd, or -1 on error."""
    try:
        result = subprocess.run(
            ["vcgencmd", "get_throttled"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        # output format: throttled=0x0  or  throttled=0x50000
        value_str = result.stdout.strip().split("=")[-1]
        return int(value_str, 16)
    except Exception as e:
        log.warning("vcgencmd get_throttled failed: %s", e)
        return -1


def is_under_voltage(bits: int) -> bool:
    # Bit 0: under-voltage is currently detected
    return bits >= 0 and bool(bits & 0x1)


def check_for_outage_on_startup(config: dict, state_file: Path) -> None:
    state = read_state(state_file)
    if not state:
        log.info("No previous state found — first run, skipping outage check")
        return

    last_heartbeat_str = state.get("last_heartbeat")
    if not last_heartbeat_str:
        log.info("No last_heartbeat in state — skipping outage check")
        return

    last_heartbeat = datetime.fromisoformat(last_heartbeat_str)
    now = datetime.now(timezone.utc)
    gap_seconds = (now - last_heartbeat).total_seconds()
    threshold = config.get("outage_threshold_seconds", 120)

    log.info(
        "Last heartbeat: %s (%.0f seconds ago, threshold=%ds)",
        last_heartbeat_str,
        gap_seconds,
        threshold,
    )

    if gap_seconds > threshold:
        restored_at = now.strftime("%Y-%m-%d %H:%M:%S UTC")
        outage_since = last_heartbeat.strftime("%Y-%m-%d %H:%M:%S UTC")
        duration_min = gap_seconds / 60

        subject = f"[Power Monitor] Power restored at {restored_at}"
        body = (
            f"Power has been restored on your Raspberry Pi.\n\n"
            f"Last heartbeat before outage : {outage_since}\n"
            f"Power restored at            : {restored_at}\n"
            f"Estimated outage duration    : {duration_min:.1f} minutes\n\n"
            f"Note: the actual outage started sometime after the last heartbeat.\n"
            f"Host: {os.uname().nodename}\n"
        )
        try:
            send_email(config, subject, body)
            log.info("Outage notification sent (gap=%.0fs)", gap_seconds)
        except Exception as e:
            log.error("Failed to send outage notification: %s", e)
    else:
        log.info("Gap %.0fs is within threshold — no outage inferred", gap_seconds)


def run_monitor_loop(config: dict, state_file: Path) -> None:
    heartbeat_interval = config.get("heartbeat_interval_seconds", 30)
    notify_cooldown = config.get("under_voltage_notify_cooldown_seconds", 300)

    under_voltage_active = False
    last_uv_notified_at = 0.0

    log.info("Entering monitor loop (interval=%ds)", heartbeat_interval)

    while True:
        time.sleep(heartbeat_interval)
        write_heartbeat(state_file)

        bits = get_throttled_bits()
        if bits == -1:
            continue

        currently_uv = is_under_voltage(bits)

        if currently_uv and not under_voltage_active:
            under_voltage_active = True
            now = time.time()
            if now - last_uv_notified_at > notify_cooldown:
                last_uv_notified_at = now
                ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
                subject = f"[Power Monitor] Under-voltage warning at {ts}"
                body = (
                    f"The Raspberry Pi is reporting an under-voltage condition.\n\n"
                    f"Detected at : {ts}\n"
                    f"vcgencmd    : throttled=0x{bits:x}\n\n"
                    f"This may indicate a weak power supply or a brownout. "
                    f"If power is completely lost, you will receive a restoration "
                    f"email when the Pi reboots.\n\n"
                    f"Host: {os.uname().nodename}\n"
                )
                try:
                    send_email(config, subject, body)
                except Exception as e:
                    log.error("Failed to send under-voltage notification: %s", e)
            else:
                log.info("Under-voltage suppressed (cooldown not expired)")

        elif not currently_uv and under_voltage_active:
            under_voltage_active = False
            log.info("Under-voltage condition cleared (throttled=0x%x)", bits)


def main() -> None:
    config_path = os.environ.get(
        "POWER_MONITOR_CONFIG", "/etc/power-monitor/config.json"
    )

    try:
        config = load_config(config_path)
    except FileNotFoundError:
        log.error("Config file not found: %s", config_path)
        sys.exit(1)
    except Exception as e:
        log.error("Failed to load config: %s", e)
        sys.exit(1)

    state_file = Path(config.get("state_file", "/var/lib/power-monitor/state.json"))

    log.info(
        "Power monitor starting — host=%s state_file=%s",
        os.uname().nodename,
        state_file,
    )

    check_for_outage_on_startup(config, state_file)
    write_heartbeat(state_file)
    run_monitor_loop(config, state_file)


if __name__ == "__main__":
    main()
