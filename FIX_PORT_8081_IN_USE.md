# Fix Port 8081 Already in Use

**Error**: `OSError: [Errno 98] error while attempting to bind on address ('0.0.0.0', 8081): address already in use`

---

## 🔍 **Step 1: Find What's Using Port 8081**

```bash
# Find process using port 8081
lsof -i :8081

# OR use netstat
netstat -tulpn | grep 8081

# OR use ss
ss -tulpn | grep 8081

# OR find by process name
ps aux | grep "PYTHON_PORT=8081" | grep -v grep
```

---

## 🛑 **Step 2: Kill the Process**

**Option A: Kill by PID (if you got PID from above commands)**
```bash
kill -9 <PID>
```

**Option B: Kill all Python processes on port 8081**
```bash
# More aggressive - kill all python processes that might be using 8081
pkill -9 -f "python3.*main.py.*8081"
pkill -9 -f "PYTHON_PORT=8081"
```

**Option C: Kill by process name pattern**
```bash
# Find and kill
ps aux | grep "python3.*main.py" | grep "8081" | awk '{print $2}' | xargs kill -9
```

---

## ✅ **Step 3: Verify Port is Free**

```bash
# Check if port is free now
lsof -i :8081
# Should show nothing

# OR
netstat -tulpn | grep 8081
# Should show nothing
```

---

## 🚀 **Step 4: Restart Service (Fixed Command)**

**Note**: You had a typo - "YTHONUNBUFFERED" instead of "PYTHONUNBUFFERED"

```bash
# Correct command:
PYTHONUNBUFFERED=1 PYTHON_PORT=8081 nohup python3 \
  src/server/telephony-python/main.py \
  > logs/python-telephony-8081.log 2>&1 &

# Get PID
echo "Hybrid agent PID: $!"

# Wait a moment
sleep 2

# Check logs
tail -f logs/python-telephony-8081.log
```

---

## 🔄 **Complete Fix Script**

```bash
# Stop any existing process
pkill -9 -f "PYTHON_PORT=8081"
pkill -9 -f "python3.*main.py.*8081"

# Wait a moment
sleep 2

# Verify port is free
lsof -i :8081
# Should show nothing

# Start service
cd /opt/voiceagent
PYTHONUNBUFFERED=1 PYTHON_PORT=8081 nohup python3 \
  src/server/telephony-python/main.py \
  > logs/python-telephony-8081.log 2>&1 &

# Get PID
PID=$!
echo "Hybrid agent started with PID: $PID"

# Wait for startup
sleep 3

# Check logs
tail -20 logs/python-telephony-8081.log
```

---

## 🐛 **If Still Not Working**

**Check if something else is using the port:**
```bash
# See all processes on port 8081
sudo lsof -i :8081

# Kill by PID
sudo kill -9 <PID>
```

**Check firewall/iptables:**
```bash
# Usually not needed, but check if port is blocked
sudo iptables -L -n | grep 8081
```

---

**Run the complete fix script above!** 🚀














