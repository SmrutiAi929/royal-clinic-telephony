# Port Configuration Guide: v4.4.2 Hybrid Release

**Date**: November 11, 2025  
**Branch**: `v4.4.2-hybrid-greeting`  
**Tag**: `v4.4.2-hybrid-live` (checkpoint)

---

## 📋 Naming Convention

### **Branch vs Tag:**
- **`v4.4.2-hybrid-greeting`** = Development branch name (where code lives)
- **`v4.4.2-hybrid-live`** = Production checkpoint tag (snapshot for production)

**Both refer to the same codebase** - the tag is just a checkpoint marker.

---

## 🔌 Port Configuration

### **How Port is Determined:**

The port is controlled by the `PYTHON_PORT` environment variable:

```bash
# Default (if PYTHON_PORT not set): 8080
# Can override with: PYTHON_PORT=8081
```

### **Current Default:**
- **Default Port**: `8080` (production)
- **Config Location**: `src/server/telephony-python/config.py` line 16

---

## 🚀 Usage Scenarios

### **Scenario 1: Production (Port 8080)**

**Use Case**: Live production deployment

```bash
# Checkout the branch
git checkout v4.4.2-hybrid-greeting
git pull origin v4.4.2-hybrid-greeting

# Start on port 8080 (default, no need to specify)
PYTHONUNBUFFERED=1 nohup python3 \
  src/server/telephony-python/main.py \
  > logs/python-telephony-8080.log 2>&1 &

# OR explicitly set port 8080
PYTHONUNBUFFERED=1 PYTHON_PORT=8080 nohup python3 \
  src/server/telephony-python/main.py \
  > logs/python-telephony-8080.log 2>&1 &
```

**WebSocket Endpoint**: `ws://0.0.0.0:8080/ws`

---

### **Scenario 2: Testing (Port 8081)**

**Use Case**: Parallel testing without affecting production

```bash
# Checkout the same branch
git checkout v4.4.2-hybrid-greeting
git pull origin v4.4.2-hybrid-greeting

# Start on port 8081 (explicitly set)
PYTHONUNBUFFERED=1 PYTHON_PORT=8081 nohup python3 \
  src/server/telephony-python/main.py \
  > logs/python-telephony-8081.log 2>&1 &
```

**WebSocket Endpoint**: `ws://0.0.0.0:8081/wsNew1`

---

## 🔄 Port-Specific Behavior

### **Port 8080 (Production)**
- **WebSocket Path**: `/ws`
- **Default**: Yes (if `PYTHON_PORT` not set)
- **Use Case**: Live production calls
- **Log File**: `logs/python-telephony-8080.log`

### **Port 8081 (Testing)**
- **WebSocket Path**: `/wsNew1`
- **Default**: No (must set `PYTHON_PORT=8081`)
- **Use Case**: Testing, parallel deployment
- **Log File**: `logs/python-telephony-8081.log`

---

## 📝 Summary

| Item | Value | Notes |
|------|-------|-------|
| **Branch Name** | `v4.4.2-hybrid-greeting` | Development branch |
| **Tag Name** | `v4.4.2-hybrid-live` | Production checkpoint |
| **Default Port** | `8080` | Production port |
| **Testing Port** | `8081` | Set via `PYTHON_PORT=8081` |
| **Port 8080 Path** | `/ws` | Production endpoint |
| **Port 8081 Path** | `/wsNew1` | Testing endpoint |

---

## ✅ Quick Reference

### **For Production (Port 8080):**
```bash
git checkout v4.4.2-hybrid-greeting
PYTHONUNBUFFERED=1 nohup python3 src/server/telephony-python/main.py > logs/python-telephony-8080.log 2>&1 &
```

### **For Testing (Port 8081):**
```bash
git checkout v4.4.2-hybrid-greeting
PYTHONUNBUFFERED=1 PYTHON_PORT=8081 nohup python3 src/server/telephony-python/main.py > logs/python-telephony-8081.log 2>&1 &
```

---

## 🎯 Answer to Your Question

**Q: So hybrid-live is for port 8080 and hybrid-greeting for port 8081?**

**A:** Not exactly. Here's the correct understanding:

- **`v4.4.2-hybrid-greeting`** = Branch name (same codebase for both ports)
- **`v4.4.2-hybrid-live`** = Tag name (checkpoint marker)

**Port is determined by `PYTHON_PORT` environment variable:**
- **Port 8080** = Default (production) - use for live deployment
- **Port 8081** = Testing (set `PYTHON_PORT=8081`) - use for parallel testing

**Same codebase, different ports based on environment variable.**

---

**Last Updated**: November 11, 2025

