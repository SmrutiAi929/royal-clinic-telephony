# Kill Process on Port 8081

**Found processes:**
- PID 9977: python3 src/server/telephony-python/main.py
- PID 27808: python3 src/server/telephony-python/main.py

---

## 🔍 **Step 1: Check Which Process is Using Port 8081**

```bash
# Check port 8081 (if netstat available)
netstat -tulpn | grep 8081

# OR use ss (usually available)
ss -tulpn | grep 8081

# OR check process environment to see which has PYTHON_PORT=8081
cat /proc/9977/environ | tr '\0' '\n' | grep PYTHON_PORT
cat /proc/27808/environ | tr '\0' '\n' | grep PYTHON_PORT
```

---

## 🛑 **Step 2: Kill the Process Using Port 8081**

**Option A: Kill by checking environment (most reliable)**
```bash
# Check which process has PYTHON_PORT=8081
cat /proc/9977/environ | tr '\0' '\n' | grep PYTHON_PORT
cat /proc/27808/environ | tr '\0' '\n' | grep PYTHON_PORT

# Kill the one that shows PYTHON_PORT=8081
kill -9 <PID_THAT_HAS_8081>
```

**Option B: Kill both and restart (safest)**
```bash
# Kill both processes
kill -9 9977 27808

# Wait
sleep 2

# Verify they're gone
ps aux | grep "python3.*main.py" | grep -v grep
# Should show nothing (or only PID 1161 which is different service)
```

---

## ✅ **Step 3: Verify Port is Free**

```bash
# Check port 8081
ss -tulpn | grep 8081
# Should show nothing

# OR
netstat -tulpn | grep 8081
# Should show nothing
```

---

## 🚀 **Step 4: Restart Hybrid Agent**

```bash
cd /opt/voiceagent

# Start hybrid agent on port 8081
PYTHONUNBUFFERED=1 PYTHON_PORT=8081 nohup python3 \
  src/server/telephony-python/main.py \
  > logs/python-telephony-8081.log 2>&1 &

# Get PID
echo "Hybrid agent PID: $!"

# Wait for startup
sleep 3

# Check logs
tail -30 logs/python-telephony-8081.log
```

---

## 🔄 **Complete One-Liner Fix**

```bash
# Kill both processes, wait, verify, restart
kill -9 9977 27808 && sleep 2 && \
ps aux | grep "python3.*main.py" | grep -v grep && \
cd /opt/voiceagent && \
PYTHONUNBUFFERED=1 PYTHON_PORT=8081 nohup python3 \
  src/server/telephony-python/main.py \
  > logs/python-telephony-8081.log 2>&1 & \
sleep 3 && \
tail -30 logs/python-telephony-8081.log
```

---

**Recommended: Use Option B (kill both and restart) - it's the safest approach!** 🚀














