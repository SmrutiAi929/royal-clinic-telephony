# Python Service - nohup & Background Process Guide

## 📌 Quick Answer: Does Ctrl+C Stop nohup?

**NO** - When you press `Ctrl+C` in a terminal where you started a `nohup` process:
- It only stops the **foreground** command (like `tail -f`)
- The **backgrounded nohup process continues running**
- The Python service keeps running and handling calls

---

## 🔄 Process Lifecycle

### Starting the Service
```bash
cd /opt/voiceagent
nohup ./start-python-telephony.sh > logs/python-telephony.log 2>&1 &
```

**What happens:**
1. `nohup` = "no hangup" - detaches process from terminal
2. `&` = runs in background
3. Process continues even if you:
   - Close the terminal window
   - Log out of SSH
   - Press Ctrl+C

### Checking if Service is Running
```bash
# Check Python process
ps aux | grep python3 | grep telephony

# Check port binding
sudo netstat -tlnp | grep 8080

# Get process ID
pgrep -f "python3 src/server/telephony-python/main.py"
```

### Stopping the Service
```bash
# Find the process
ps aux | grep python3 | grep telephony

# Kill by PID (replace 12345 with actual PID)
kill 12345

# Or force kill
kill -9 12345

# Or kill by name
pkill -f "python3 src/server/telephony-python/main.py"
```

---

## 📋 Logging Issue: Why Logs Show "nohup: ignoring input"

### The Problem
When you run:
```bash
nohup ./start-python-telephony.sh > logs/python-telephony.log 2>&1 &
```

The log file only shows:
```
nohup: ignoring input
```

### Why This Happens
1. `nohup` writes its own message to the file
2. Python's print statements are **buffered** by default
3. Logs don't appear until:
   - Buffer is full (~8KB)
   - Process exits
   - You explicitly flush

### Solution 1: Run Directly (Recommended for Testing)
```bash
cd /opt/voiceagent
source venv/bin/activate
export PYTHON_PORT=8080
python3 src/server/telephony-python/main.py
```

**Pros:**
- See logs immediately
- Easier to debug
- Ctrl+C stops service cleanly

**Cons:**
- Service stops when you close terminal
- Need to keep SSH session open

### Solution 2: Use Python Unbuffered Mode
Update `start-python-telephony.sh`:
```bash
#!/bin/bash
cd /opt/voiceagent
source venv/bin/activate
export PYTHON_PORT=8080
export PYTHONUNBUFFERED=1  # ← Add this line
exec python3 src/server/telephony-python/main.py
```

Then restart:
```bash
# Stop existing service
pkill -f "python3 src/server/telephony-python/main.py"

# Start with unbuffered output
nohup ./start-python-telephony.sh > logs/python-telephony.log 2>&1 &

# Watch logs (should now show output)
tail -f logs/python-telephony.log
```

### Solution 3: Use systemd (Production Recommended)
Create `/etc/systemd/system/voiceagent-telephony-python.service`:
```ini
[Unit]
Description=VoiceAgent Python Telephony Service
After=network.target

[Service]
Type=simple
User=info
WorkingDirectory=/opt/voiceagent
Environment="PYTHON_PORT=8080"
Environment="PYTHONUNBUFFERED=1"
ExecStart=/opt/voiceagent/venv/bin/python3 /opt/voiceagent/src/server/telephony-python/main.py
Restart=always
RestartSec=10
StandardOutput=append:/opt/voiceagent/logs/python-telephony.log
StandardError=append:/opt/voiceagent/logs/python-telephony-error.log

[Install]
WantedBy=multi-user.target
```

**Manage service:**
```bash
# Reload systemd
sudo systemctl daemon-reload

# Start service
sudo systemctl start voiceagent-telephony-python

# Enable auto-start on boot
sudo systemctl enable voiceagent-telephony-python

# Check status
sudo systemctl status voiceagent-telephony-python

# View logs
sudo journalctl -u voiceagent-telephony-python -f

# Stop service
sudo systemctl stop voiceagent-telephony-python
```

---

## 🎯 Recommended Setup for Production

### Option 1: Use Deployment Script (Easiest)
```bash
cd /opt/voiceagent
chmod +x deploy-python-telephony.sh
./deploy-python-telephony.sh
```

This script:
- Pulls latest code
- Installs dependencies
- Stops old service
- Starts with `PYTHONUNBUFFERED=1` for real-time logs
- Verifies service is running

### Option 2: Manual Deployment

#### Step 1: Pull latest code
```bash
cd /opt/voiceagent
git pull origin v4.3.5-python-librosa
```

#### Step 2: Start with nohup (with unbuffered output)
```bash
# Stop any existing processes
pkill -f "python3 src/server/telephony-python/main.py"
sudo fuser -k 8080/tcp

# Start fresh with PYTHONUNBUFFERED=1 for real-time logs
cd /opt/voiceagent
source venv/bin/activate
PYTHONUNBUFFERED=1 PYTHON_PORT=8080 nohup python3 src/server/telephony-python/main.py > logs/python-telephony.log 2>&1 &

# Get PID for reference
echo "PID: $!"
```

#### Step 3: Verify it's running
```bash
# Check process
ps aux | grep python3 | grep telephony

# Check port
sudo netstat -tlnp | grep 8080

# Watch logs
tail -f logs/python-telephony.log
```

#### Step 4: Watch logs (should show in real-time now!)
```bash
tail -f logs/python-telephony.log
```

#### Step 5: Test it
1. Make a test call to your Waybeo number
2. Watch logs for connection messages in real-time
3. Verify transcript is saved after hangup/transfer (only once, not duplicated!)

---

## 📊 Expected Log Output

### On Service Start
```
🐍 Python Telephony Service Configuration
============================================================
🌐 Server: ws://0.0.0.0:8080/ws
🤖 Model: gpt-realtime
🎵 Audio: 8000Hz ↔ 24000Hz (librosa)
...
✅ Server listening on ws://0.0.0.0:8080/ws
📞 Ready to accept calls!
```

### On Incoming Call
```
[dd76803c-...] 📞 New session created
[dd76803c-...] 🎬 Call started
[dd76803c-...] 🤖 Connected to VoiceAgent Realtime API
[dd76803c-...] 📤 Session configuration sent
```

### On Call End (Hangup)
```
[dd76803c-...] 📞 Call ended by client (event: close)
[dd76803c-...] 🔌 Connection closed normally
[dd76803c-...] 🤖 Closed OpenAI connection
[dd76803c-...] ⏱️  Total call duration: 45230ms
[dd76803c-...] 💾 Transcript saved
[dd76803c-...] 📄 Transcript saved: call_dd76803c_..._transcript.json
[dd76803c-...] 📋 Processing queue entry created: call_dd76803c_..._queue.json
[dd76803c-...] ✅ Session cleaned up
```

### On Transfer (No Duplicate Saves!)
```
[dd76803c-...] 🔄 Transfer call requested: data_collected
[dd76803c-...] 📞 Initiating Waybeo transfer (reason: data_collected)
[dd76803c-...] 📄 Transcript saved: call_dd76803c_..._transcript.json
[dd76803c-...] 📋 Processing queue entry created: call_dd76803c_..._queue.json
[dd76803c-...] 💾 Transcript saved before transfer
[dd76803c-...] ✅ Waybeo transfer successful
[dd76803c-...] 🤖 Closed OpenAI connection after transfer
[dd76803c-...] 🔌 Connection closed normally
[dd76803c-...] ⏱️  Total call duration: 71345ms
[dd76803c-...] ℹ️  Transcript already saved during transfer
[dd76803c-...] ✅ Session cleaned up
[dd76803c-...] 📞 Closed client connection after transfer
```

---

## 🔍 Troubleshooting

### Issue: No logs appearing
**Cause:** Python output buffering  
**Fix:** Add `export PYTHONUNBUFFERED=1` to start script

### Issue: Service not running after nohup
**Cause:** Port already in use  
**Fix:**
```bash
sudo fuser -k 8080/tcp
pkill -f "python3 src/server/telephony-python/main.py"
```

### Issue: Transcript not saving
**Cause:** Fixed in latest commit (a2c9812)  
**Fix:** Pull latest code and redeploy

### Issue: Can't find PID
**Use these commands:**
```bash
# Find by command
pgrep -af "python3.*telephony"

# Find by port
sudo lsof -i :8080

# Find by name
ps aux | grep -i telephony | grep python
```

---

## ✅ Quick Checklist

Before deploying:
- [ ] `venv` activated and dependencies installed
- [ ] `PYTHONUNBUFFERED=1` set in start script
- [ ] Port 8080 is free (or using 8081 with Nginx)
- [ ] `.env` has correct values
- [ ] `logs/` directory exists
- [ ] Test call works when running directly
- [ ] Transcript saves on hangup/transfer
- [ ] Service survives terminal close

---

## 📞 Support

If issues persist:
1. Run service directly (without nohup) to see immediate output
2. Check `/opt/voiceagent/logs/python-telephony.log`
3. Verify with `ps aux | grep python3 | grep telephony`
4. Ensure port is listening: `sudo netstat -tlnp | grep 8080`

