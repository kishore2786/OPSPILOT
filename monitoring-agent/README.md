# OPSPILOT Authorized Monitoring Agent

A transparent, opt-in Windows health monitoring agent that reports **only**:
- CPU usage (%)
- RAM usage (%, GB)
- Disk usage (%, GB)
- Hostname & OS version
- System uptime

It explicitly **never** performs keylogging, password/credential collection, webcam/microphone capture, screen recording, or covert surveillance.

## Usage

```powershell
C:\OPSPILOT\backend\.venv\Scripts\python.exe C:\OPSPILOT\monitoring-agent\agent.py `
  --authorize `
  --token "<ACCESS_TOKEN>" `
  --url "http://127.0.0.1:8000/api/v1/monitoring/heartbeat" `
  --interval 30
```

Add `--once` to send a single health snapshot and exit.
