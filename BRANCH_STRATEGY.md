# Branch Strategy: v4.4.2 Hybrid Release

**Date**: November 11, 2025  
**Status**: ✅ Active

---

## 🌿 Branch Overview

### **Two Separate Branches:**

1. **`v4.4.2-hybrid-greeting`** = **Testing/Development Branch**
   - Default Port: `8081`
   - Use Case: Testing new features, development, parallel testing
   - WebSocket Path: `/wsNew1`

2. **`v4.4.2-hybrid-live`** = **Production/Live Branch**
   - Default Port: `8080`
   - Use Case: Live production deployment
   - WebSocket Path: `/ws`

---

## 📋 Branch Details

### **Branch: `v4.4.2-hybrid-greeting`** (Testing)

**Purpose**: Development and testing branch

**Configuration**:
- Default Port: `8081`
- WebSocket Path: `/wsNew1`
- Default Log: `logs/python-telephony-8081.log`

**Usage**:
```bash
# Checkout testing branch
git checkout v4.4.2-hybrid-greeting
git pull origin v4.4.2-hybrid-greeting

# Start on port 8081 (default, no PYTHON_PORT needed)
PYTHONUNBUFFERED=1 nohup python3 \
  src/server/telephony-python/main.py \
  > logs/python-telephony-8081.log 2>&1 &
```

**When to Use**:
- ✅ Testing new features
- ✅ Development work
- ✅ Parallel testing without affecting production
- ✅ Experimenting with changes

---

### **Branch: `v4.4.2-hybrid-live`** (Production)

**Purpose**: Stable production branch

**Configuration**:
- Default Port: `8080`
- WebSocket Path: `/ws`
- Default Log: `logs/python-telephony-8080.log`

**Usage**:
```bash
# Checkout production branch
git checkout v4.4.2-hybrid-live
git pull origin v4.4.2-hybrid-live

# Start on port 8080 (default, no PYTHON_PORT needed)
PYTHONUNBUFFERED=1 nohup python3 \
  src/server/telephony-python/main.py \
  > logs/python-telephony-8080.log 2>&1 &
```

**When to Use**:
- ✅ Live production deployment
- ✅ Stable release
- ✅ Production calls

---

## 🔄 Workflow

### **Development Flow:**

```
1. Work on v4.4.2-hybrid-greeting (testing branch)
   ↓
2. Test features on port 8081
   ↓
3. When stable, merge to v4.4.2-hybrid-live
   ↓
4. Deploy v4.4.2-hybrid-live to port 8080 (production)
```

### **Merging Testing → Production:**

```bash
# Switch to production branch
git checkout v4.4.2-hybrid-live

# Merge testing branch into production
git merge v4.4.2-hybrid-greeting

# Push production branch
git push origin v4.4.2-hybrid-live
```

---

## 📊 Comparison Table

| Feature | `v4.4.2-hybrid-greeting` | `v4.4.2-hybrid-live` |
|---------|-------------------------|---------------------|
| **Purpose** | Testing/Development | Production/Live |
| **Default Port** | 8081 | 8080 |
| **WebSocket Path** | `/wsNew1` | `/ws` |
| **Log File** | `python-telephony-8081.log` | `python-telephony-8080.log` |
| **Use Case** | New features, testing | Stable production |
| **Risk Level** | Low (testing) | High (production) |

---

## ✅ Quick Reference

### **For Testing (Port 8081):**
```bash
git checkout v4.4.2-hybrid-greeting
PYTHONUNBUFFERED=1 nohup python3 src/server/telephony-python/main.py > logs/python-telephony-8081.log 2>&1 &
```

### **For Production (Port 8080):**
```bash
git checkout v4.4.2-hybrid-live
PYTHONUNBUFFERED=1 nohup python3 src/server/telephony-python/main.py > logs/python-telephony-8080.log 2>&1 &
```

---

## 🎯 Benefits of This Strategy

1. **Clear Separation**: Testing and production are clearly separated
2. **No Confusion**: Each branch has its own default port
3. **Safe Testing**: Can test on 8081 without affecting production 8080
4. **Easy Deployment**: Production branch is always ready for deployment
5. **Version Control**: Can track what's in production vs testing

---

## 📝 Notes

- **Port Override**: Both branches can still override port using `PYTHON_PORT` env var
- **Same Codebase**: Both branches share the same codebase initially
- **Divergence**: As features are added to testing branch, they diverge until merged
- **Production Stability**: Production branch should only receive tested, stable changes

---

**Last Updated**: November 11, 2025
