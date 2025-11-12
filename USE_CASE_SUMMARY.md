# Voice Agent System - Use Case Summary

**Version**: v4.4.2-hybrid-live  
**Status**: Production (Port 8080)  
**Date**: November 2025

---

## 🎯 **Primary Use Case**

**Mahindra Car Dealership Voice Agent** - An AI-powered voice assistant that handles incoming customer calls, collects lead information, and transfers qualified leads to human dealers.

---

## 📋 **Core Functionality**

### **1. Instant Greeting & Call Handling**
- **Cached Audio Greeting**: Pre-recorded English greeting plays instantly (<1 second) when call connects
- **Multilingual Support**: Automatically detects and responds in customer's language (Hindi, English, Marathi, Telugu, Tamil, Malayalam)
- **Language Detection**: Immediate language detection after greeting, no language announcements

### **2. Lead Data Collection**
Collects **3 critical data points** from each customer:
1. **Full Name** - Customer's complete name
2. **Car Model** - Specific Mahindra vehicle model of interest (e.g., Bolero, Scorpio, XUV700)
3. **Email ID** - Customer's email address for follow-up

### **3. Intelligent Conversation Flow**
- **Natural Conversation**: Responds intelligently to customer queries before asking for data
- **Confirmation Protocol**: Confirms each data point before moving to the next
- **Fast Response Times**: Responds within 0.2-0.3 seconds after customer finishes speaking
- **Indian Accent Consistency**: Maintains consistent Indian English accent throughout conversation

### **4. Call Transfer Protocol**
Transfers calls to human dealers in **2 scenarios**:
- **Scenario 1**: After collecting all 3 data points (Name + Car Model + Email)
- **Scenario 2**: Immediately if customer explicitly requests transfer (even without all data)

**Transfer Process**:
1. Agent speaks transfer message in customer's language
2. Transfers call via Waybeo API
3. Saves transcript and call data

---

## 🏗️ **Technical Architecture**

### **Voice Processing**
- **Telephony Service**: Python-based WebSocket server (Port 8080)
- **Voice API**: Google Gemini Live API (gemini-2.5-flash-preview-native-audio-09-2025)
- **Audio Processing**: librosa for high-quality audio conversion (8kHz ↔ 16kHz/24kHz)
- **VAD**: Built-in Gemini Voice Activity Detection

### **Data Processing Pipeline**
1. **Call Transcripts**: Saved to `data/transcripts/` after each call
2. **Queue Processor**: Node.js service processes transcripts asynchronously
3. **Data Extraction**: AI agent extracts structured data (Name, Car Model, Email)
4. **Webhook Delivery**: Sends data to Single Interface API (MySpotlight)

### **Webhook Integration**
- **Single Interface API**: Delivers complete lead data with `customer_name: "LakmeSalon"`
- **Waybeo Telephony**: Sends call status updates
- **Timeout Handling**: Proper AbortController-based timeouts (10 seconds)

---

## 📊 **Key Features**

### **Performance**
- ✅ Instant greeting (<1 second)
- ✅ Fast response times (0.2-0.3 seconds)
- ✅ Low latency audio processing
- ✅ Efficient queue-based processing

### **Reliability**
- ✅ Connection closure error handling
- ✅ Webhook timeout protection
- ✅ Transfer message verification
- ✅ Automatic retry logic for webhooks

### **User Experience**
- ✅ Multilingual support (6 languages)
- ✅ Natural conversation flow
- ✅ Consistent Indian accent
- ✅ Clear transfer messaging

---

## 🔄 **Call Flow**

```
1. Call Connects
   ↓
2. Cached Greeting Plays (<1 second)
   ↓
3. Language Detection (immediate)
   ↓
4. Natural Conversation Response
   ↓
5. Collect Name → Confirm → Collect Car Model → Confirm → Collect Email → Confirm
   ↓
6. Transfer Message Spoken
   ↓
7. Call Transferred to Dealer
   ↓
8. Transcript Saved & Processed
   ↓
9. Webhook Delivered to Single Interface API
```

---

## 📦 **Deployment**

- **Production Port**: 8080
- **Testing Port**: 8081
- **Branch Strategy**: 
  - `v4.4.2-hybrid-live` (Production)
  - `v4.4.2-hybrid-greeting` (Testing)
- **Services**: 
  - Python Telephony Service (PM2 or nohup)
  - Node.js Queue Processor (PM2)
  - Next.js Frontend (Port 3000)

---

## 🎯 **Business Value**

- **Automated Lead Qualification**: Reduces manual call handling
- **24/7 Availability**: Handles calls outside business hours
- **Consistent Experience**: Standardized greeting and data collection
- **Multilingual Support**: Serves diverse customer base
- **Data Quality**: Structured lead data for CRM integration
- **Efficient Routing**: Transfers only qualified leads to dealers

---

## 📝 **Current Status**

**Production Release**: v4.4.2-hybrid-live  
**Key Improvements**:
- Reduced response delay (0.2-0.3s)
- Transfer message verification
- Connection closure error handling
- Webhook timeout fixes
- LakmeSalon customer_name configuration

**Next Steps**: Monitor performance, collect feedback, iterate on improvements

---

*Last Updated: November 2025*

