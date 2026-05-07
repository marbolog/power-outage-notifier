# power-outage-notifier

A lightweight systemd service for **Raspberry Pi 5** that sends an email when a power outage is detected.

Because the Pi loses power during an outage, detection works in two complementary ways:

| Condition | Detection method | When the email is sent |
|---|---|---|
| Full power outage | Heartbeat timestamp gap on reboot | When the Pi comes back online |
| Brownout / under-voltage | `vcgencmd get_throttled` (bit 0) | While the Pi is running |

No extra hardware or Python packages required — stdlib only.

---

## How it works

1. The service writes a JSON heartbeat to a state file every N seconds (default 30 s).
2. On every startup it reads the previous heartbeat. If the gap exceeds the threshold (default 120 s), it infers that a power outage occurred and sends a **restoration email** with the estimated duration.
3. While running, it polls `vcgencmd get_throttled` each cycle. If the under-voltage bit is set, it sends a **warning email** (with a configurable cooldown to avoid flooding).

---

## Requirements

- Raspberry Pi running **Raspberry Pi OS** (or any systemd-based Linux)
- Python 3.7+ (pre-installed on Raspberry Pi OS)
- An SMTP account (Gmail with an [App Password](https://myaccount.google.com/apppasswords) works well)

---

## Installation

```bash
git clone https://github.com/marcello-bologna/power-outage-notifier.git
cd power-outage-notifier

# 1. Create your config
cp config.example.json config.json
nano config.json   # fill in SMTP credentials and email addresses

# 2. Install (copies files, enables the systemd unit)
sudo bash install.sh

# 3. Copy your config to the installed location
sudo cp config.json /etc/power-monitor/config.json

# 4. Start the service
sudo systemctl start power-monitor
sudo journalctl -fu power-monitor
```

---

## Configuration

`/etc/power-monitor/config.json`:

```json
{
  "smtp_host": "smtp.gmail.com",
  "smtp_port": 587,
  "smtp_starttls": true,
  "smtp_user": "your@gmail.com",
  "smtp_password": "your-app-password",
  "from_address": "your@gmail.com",
  "to_address": "notify@example.com",

  "heartbeat_interval_seconds": 30,
  "outage_threshold_seconds": 120,
  "under_voltage_notify_cooldown_seconds": 300,

  "state_file": "/var/lib/power-monitor/state.json"
}
```

| Key | Default | Description |
|---|---|---|
| `smtp_host` | — | SMTP server hostname |
| `smtp_port` | — | SMTP server port (587 for STARTTLS, 465 for SSL) |
| `smtp_starttls` | `true` | Use STARTTLS after connecting |
| `smtp_user` | — | SMTP login username (omit for unauthenticated relay) |
| `smtp_password` | — | SMTP login password / app password |
| `from_address` | — | Sender address in outgoing emails |
| `to_address` | — | Recipient address for notifications |
| `heartbeat_interval_seconds` | `30` | How often to write the heartbeat |
| `outage_threshold_seconds` | `120` | Minimum gap to declare an outage on startup |
| `under_voltage_notify_cooldown_seconds` | `300` | Minimum time between under-voltage emails |
| `state_file` | `/var/lib/power-monitor/state.json` | Path to the heartbeat state file |

### Gmail setup

1. Enable 2-factor authentication on your Google account.
2. Go to [myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords) and generate an app password.
3. Use that 16-character password as `smtp_password`.

---

## Simulating an outage

```bash
sudo systemctl stop power-monitor

# Write a heartbeat 10 minutes in the past
sudo python3 -c "import json; from datetime import datetime,timezone,timedelta; print(json.dumps({'last_heartbeat':(datetime.now(timezone.utc)-timedelta(minutes=10)).isoformat()}))" | sudo tee /var/lib/power-monitor/state.json

# Run the monitor once — it will detect the gap and send the email, then Ctrl-C
sudo python3 /opt/power-monitor/power_monitor.py

sudo systemctl start power-monitor
```

---

## Service management

```bash
sudo systemctl status power-monitor    # current state
sudo systemctl restart power-monitor   # restart
sudo journalctl -fu power-monitor      # follow logs
```

---

## File layout

```
/opt/power-monitor/power_monitor.py      # service script
/etc/power-monitor/config.json          # configuration
/var/lib/power-monitor/state.json       # heartbeat state (written at runtime)
/etc/systemd/system/power-monitor.service
```

---

## License

MIT
