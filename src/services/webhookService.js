const fs = require('fs');
const path = require('path');

/**
 * Webhook Service for delivering call results to external systems
 * 
 * Handles:
 * - Telephony vendor notifications (simple)
 * - Single Interface API integration (complete data)
 * - Error handling and retry logic
 * - Async delivery to avoid blocking call processing
 */

class WebhookService {
  constructor() {
    this.baseUrl = process.env.WEBHOOK_BASE_URL || 'https://singleinterfacews.pragyaa.ai';
    this.enabled = process.env.WEBHOOKS_ENABLED !== 'false'; // Default enabled
    this.retryAttempts = parseInt(process.env.WEBHOOK_RETRY_ATTEMPTS || '3');
    this.timeout = parseInt(process.env.WEBHOOK_TIMEOUT_MS || '10000');
  }

  /**
   * Transform results data into Single Interface API format (MySpotlight format)
   * Updated to match https://testing.myspotlight.co/api/voicebot-lead-save spec
   */
  transformToSingleInterfaceFormat(callId, resultData, transcriptData) {
    // 🚨 CRITICAL: Ensure callId consistency - use callId from transcriptData (from Waybeo start event)
    const waybeoCallId = transcriptData?.call_id || transcriptData?.ucid || callId;
    
    const startTime = transcriptData?.call_start_time ? 
      this.formatTimestamp(transcriptData.call_start_time) :
      this.formatTimestamp(new Date());
    
    const endTime = transcriptData?.call_end_time ? 
      this.formatTimestamp(transcriptData.call_end_time) :
      this.formatTimestamp(new Date());
    
    const duration = Math.round((transcriptData?.call_duration || 0) / 1000); // Convert to seconds
    
    // Extract store_code and customer_number from session data
    const storeCode = this.extractStoreCode(transcriptData);
    const customerNumber = this.extractCustomerNumber(transcriptData);
    
    // Determine dealer routing status and reason
    const routingInfo = this.determineDealerRouting(resultData, transcriptData);

    // Handle dropoff information
    const dropoffInfo = this.extractDropoffInfo(resultData, transcriptData);

    // Transform response data
    const responseData = this.transformResponseData(resultData, transcriptData);

    // Always use "LakmeSalon" as customer_name (per v4.4.2-hybrid-live requirement)
    // Note: The actual captured customer name is preserved in response_data["What's your name"]
    const customerName = "LakmeSalon";

    return {
      customer_name: customerName,  // Always "LakmeSalon" for v4.4.2-hybrid-live
      call_ref_id: waybeoCallId,  // Use consistent callId from Waybeo start event
      call_vendor: "Waybeo",
      recording_url: "", // No recording available currently
      start_time: startTime,
      end_time: endTime,
      duration: duration, // lowercase per MySpotlight spec
      store_code: storeCode, // lowercase per MySpotlight spec
      customer_number: customerNumber, // lowercase per MySpotlight spec
      language: {
        welcome: "english", // Always starts in English
        conversational: this.detectConversationalLanguage(transcriptData)
      },
      dealer_routing: {
        status: routingInfo.status,
        reason: routingInfo.reason,
        time: routingInfo.time
      },
      dropoff: dropoffInfo,
      response_data: responseData
    };
  }

  /**
   * Format timestamp to Single Interface format: YYYY-MM-DD HH:mm:ss (no milliseconds)
   * Converts UTC to IST (UTC+5:30)
   */
  formatTimestamp(timestamp) {
    const date = new Date(timestamp);
    
    // Convert UTC to IST (UTC+5:30)
    // Add IST offset in milliseconds
    const istOffsetMs = 5.5 * 60 * 60 * 1000; // 5 hours 30 minutes
    const istTimestamp = date.getTime() + istOffsetMs;
    const istDate = new Date(istTimestamp);
    
    // Extract IST components using UTC methods (since we've already added the offset)
    // The Date object now represents IST time internally
    const year = istDate.getUTCFullYear();
    const month = String(istDate.getUTCMonth() + 1).padStart(2, '0');
    const day = String(istDate.getUTCDate()).padStart(2, '0');
    const hours = String(istDate.getUTCHours()).padStart(2, '0');
    const minutes = String(istDate.getUTCMinutes()).padStart(2, '0');
    const seconds = String(istDate.getUTCSeconds()).padStart(2, '0');
    
    return `${year}-${month}-${day} ${hours}:${minutes}:${seconds}`;
  }

  /**
   * Extract Store_code from transcript data
   * Store code should be passed from telephony vendor in session metadata
   */
  extractStoreCode(transcriptData) {
    // Try to extract from multiple possible locations
    const storeCode = 
      transcriptData?.store_code || 
      transcriptData?.Store_code ||
      transcriptData?.metadata?.store_code ||
      transcriptData?.metadata?.Store_code ||
      10001; // Default store code if not provided
    
    return parseInt(storeCode);
  }

  /**
   * Extract Customer_number from transcript data
   * Customer number should be the DID (dialed number) or caller ID from telephony vendor
   */
  extractCustomerNumber(transcriptData) {
    // Try to extract from multiple possible locations
    const customerNumber = 
      transcriptData?.customer_number ||
      transcriptData?.Customer_number ||
      transcriptData?.caller_id ||
      transcriptData?.did ||
      transcriptData?.phone_number ||
      transcriptData?.metadata?.customer_number ||
      transcriptData?.metadata?.did ||
      null; // Use null instead of default to detect if value was found
    
    // If no customer number found, return default
    if (!customerNumber) {
      return 9999999999;
    }
    
    // Ensure it's a number (remove any non-digit characters)
    const cleaned = String(customerNumber).replace(/\D/g, '');
    
    // Check for empty string explicitly (not just falsy)
    if (cleaned === '') {
      return 9999999999;
    }
    
    // Parse integer and check for NaN explicitly
    const parsed = parseInt(cleaned, 10);
    return isNaN(parsed) ? 9999999999 : parsed;
  }

  /**
   * Determine dealer routing status and reason
   */
  determineDealerRouting(resultData, transcriptData) {
    const conversation = transcriptData?.conversation || [];
    const overallStatus = resultData.extracted_data?.overall_status || 'incomplete';
    const dataPoints = resultData.extracted_data?.data_points || {};
    
    // Check if customer explicitly requested to speak to dealer
    const customerRequestedDealer = this.didCustomerRequestDealer(conversation);
    
    // Check if agent decided to route due to understanding issues
    const hadUnderstandingIssues = this.hadUnderstandingIssues(resultData, conversation);
    
    // Determine routing status and reason
    let status = false;
    let reason = "";
    let time = "";
    
    if (customerRequestedDealer.requested) {
      // Customer specifically asked to talk to dealer
      status = true;
      reason = "User decided";
      time = customerRequestedDealer.timestamp;
    } else if (overallStatus === 'complete') {
      // All data collected successfully - route to dealer
      status = true;
      reason = "call completed";
      time = transcriptData?.end_time ? 
        this.formatTimestamp(transcriptData.end_time) : "";
    } else if (hadUnderstandingIssues.hadIssues) {
      // Unable to understand customer responses
      status = true;
      reason = "Unable to understand answers";
      time = hadUnderstandingIssues.timestamp;
    } else if (overallStatus === 'partial') {
      // Some data collected but incomplete
      status = false;
      reason = "Partial data collected - call ended";
      time = "";
    } else {
      // No data collected or call failed
      status = false;
      reason = "No data collected - call failed";
      time = "";
    }
    
    return { status, reason, time };
  }

  /**
   * Check if customer explicitly requested to speak to a dealer
   */
  didCustomerRequestDealer(conversation) {
    const userMessages = conversation.filter(entry => entry.speaker === 'user');
    
    const dealerRequestPatterns = [
      /\b(dealer|agent|person|human|representative|sales|executive)\b/i,
      /\b(talk to|speak to|connect me|transfer me)\b/i,
      /\b(someone|anybody|koi|kisi se)\b/i,
      /\b(vyakti|insaan|dealer se|sales se)\b/i // Hindi patterns
    ];
    
    for (const message of userMessages) {
      const text = message.text.toLowerCase();
      const hasMultiplePatterns = dealerRequestPatterns.filter(pattern => pattern.test(text)).length >= 2;
      
      if (hasMultiplePatterns) {
        return {
          requested: true,
          timestamp: this.formatTimestamp(message.timestamp)
        };
      }
    }
    
    return { requested: false, timestamp: "" };
  }

  /**
   * Check if there were understanding issues during the conversation
   */
  hadUnderstandingIssues(resultData, conversation) {
    const qaCount = resultData.call_analytics?.question_answer_pairs?.length || 0;
    const totalAttempts = Object.values(resultData.extracted_data?.data_points || {})
      .reduce((sum, point) => sum + (point.attempts || 0), 0);
    
    // High reattempt ratio indicates understanding issues
    const avgAttempts = qaCount > 0 ? totalAttempts / qaCount : 0;
    
    // Look for assistant messages indicating confusion
    const assistantMessages = conversation.filter(entry => entry.speaker === 'assistant');
    const confusionPatterns = [
      /\b(sorry|pardon|didn't understand|can you repeat|samjha nahi)\b/i,
      /\b(please say again|one more time|repeat|phir se)\b/i
    ];
    
    let confusionCount = 0;
    let lastConfusionTime = "";
    
    for (const message of assistantMessages) {
      const hasConfusion = confusionPatterns.some(pattern => pattern.test(message.text));
      if (hasConfusion) {
        confusionCount++;
        lastConfusionTime = this.formatTimestamp(message.timestamp);
      }
    }
    
    // Consider understanding issues if high reattempts OR multiple confusion indicators
    const hadIssues = avgAttempts > 2 || confusionCount >= 2;
    
    return {
      hadIssues,
      timestamp: lastConfusionTime || ""
    };
  }

  /**
   * Extract dropoff information from call data
   */
  extractDropoffInfo(resultData, transcriptData) {
    const dropoffPoint = resultData.call_analytics?.drop_off_point;
    
    // If no explicit dropoff point, determine from conversation flow
    if (!dropoffPoint) {
      const dropoffInfo = this.inferDropoffFromConversation(resultData, transcriptData);
      return dropoffInfo;
    }

    // Map internal dropoff events to Single Interface actions
    // Supports: ivr, name, model, email, qq1, qq2 (qualifying questions)
    const actionMap = {
      'name_request': 'name',
      'model_request': 'model', 
      'email_request': 'email',
      'qualifying_question_1': 'qq1',
      'qualifying_question_2': 'qq2',
      'qq1': 'qq1',
      'qq2': 'qq2',
      'greeting': 'ivr',
      'initial_greeting': 'ivr',
      'welcome': 'ivr'
    };

    return {
      time: this.formatTimestamp(dropoffPoint.timestamp),
      action: actionMap[dropoffPoint.lastEvent] || dropoffPoint.lastEvent || ""
    };
  }

  /**
   * Infer dropoff stage from conversation and captured data
   */
  inferDropoffFromConversation(resultData, transcriptData) {
    const dataPoints = resultData.extracted_data?.data_points || {};
    const conversation = transcriptData?.conversation || [];
    const overallStatus = resultData.extracted_data?.overall_status;
    
    // If call completed successfully, no dropoff
    if (overallStatus === 'complete') {
      return { time: "", action: "" };
    }

    // Find the last assistant message to determine what question was being asked
    const lastAssistantMessage = conversation
      .filter(entry => entry.speaker === 'assistant')
      .pop();

    let dropoffAction = "";
    let dropoffTime = "";

    if (lastAssistantMessage) {
      dropoffTime = this.formatTimestamp(lastAssistantMessage.timestamp);
      
      // Determine dropoff stage based on what data we have and what was being asked
      if (!dataPoints.full_name?.value) {
        dropoffAction = "name";
      } else if (!dataPoints.car_model?.value) {
        dropoffAction = "model";
      } else if (!dataPoints.email_id?.value) {
        dropoffAction = "email";
      } else {
        // Check the last question being asked
        const questionText = lastAssistantMessage.text.toLowerCase();
        if (questionText.includes('name') || questionText.includes('naam')) {
          dropoffAction = "name";
        } else if (questionText.includes('model') || questionText.includes('car') || questionText.includes('vehicle')) {
          dropoffAction = "model";
        } else if (questionText.includes('email') || questionText.includes('mail')) {
          dropoffAction = "email";
        } else if (questionText.includes('qualifying') || questionText.includes('qq1')) {
          dropoffAction = "qq1";
        } else if (questionText.includes('qq2')) {
          dropoffAction = "qq2";
        } else {
          dropoffAction = "ivr";
        }
      }
    } else {
      // Very early dropoff - during IVR/greeting
      dropoffAction = "ivr";
      dropoffTime = transcriptData?.start_time || "";
    }

    return {
      time: dropoffTime,
      action: dropoffAction
    };
  }

  /**
   * Detect the conversational language based on user responses
   * 
   * Detection priority:
   * 1. Use conversation_language from transcript (if set by Python code)
   * 2. Unicode script detection (most reliable - Devanagari, Telugu, etc.)
   * 3. Word pattern matching (fallback, requires multiple matches to avoid false positives)
   */
  detectConversationalLanguage(transcriptData) {
    // First, check if conversation_language is already detected in transcript
    if (transcriptData?.conversation_language) {
      console.log(`[Language Detection] Using transcript conversation_language: ${transcriptData.conversation_language}`);
      // Log the actual user messages to debug why it's detecting Hindi
      const conversation = transcriptData?.conversation || [];
      const userMessages = conversation
        .filter(entry => entry.speaker === 'user')
        .map(entry => entry.text);
      console.log(`[Language Detection] User messages count: ${userMessages.length}, Sample: ${userMessages.slice(0, 3).join(' | ')}`);
      return transcriptData.conversation_language;
    }
    
    // Fallback to pattern-based detection
    const conversation = transcriptData?.conversation || [];
    
    // Get user messages (customer responses) - keep original case for Unicode detection
    const userMessages = conversation
      .filter(entry => entry.speaker === 'user')
      .map(entry => entry.text);

    if (userMessages.length === 0) {
      console.log(`[Language Detection] No user messages found, defaulting to English`);
      return "english"; // Default if no user messages
    }

    // Combine all user text for analysis
    const allUserText = userMessages.join(' ');

    // STEP 1: Unicode script detection (most reliable - checked FIRST)
    // This matches the Python detection logic in main.py - require 30% threshold
    // Increased from 20% to 30% to be more conservative and avoid false Hindi detection
    const scriptPatterns = {
      hindi: /[\u0900-\u097F]/,      // Devanagari (Hindi/Marathi)
      telugu: /[\u0C00-\u0C7F]/,     // Telugu
      tamil: /[\u0B80-\u0BFF]/,      // Tamil
      malayalam: /[\u0D00-\u0D7F]/,  // Malayalam
      kannada: /[\u0C80-\u0CFF]/,    // Kannada
      gujarati: /[\u0A80-\u0AFF]/,   // Gujarati
      punjabi: /[\u0A00-\u0A7F]/     // Punjabi
    };

    // Count script characters and require 30% threshold (same as Python)
    // This prevents false positives from spelling English words in Devanagari or mixed conversations
    const totalChars = allUserText.length;
    const THRESHOLD_PERCENT = 30;
    
    if (totalChars > 0) {
      // Debug logging to help diagnose detection issues
      console.log(`[Language Detection] Analyzing ${totalChars} total characters from ${userMessages.length} user messages`);
      
      for (const [language, pattern] of Object.entries(scriptPatterns)) {
        const scriptChars = (allUserText.match(pattern) || []).length;
        const scriptPercent = (scriptChars / totalChars) * 100;
        
        // CRITICAL: Only return language if percentage is >= threshold
        // This prevents false positives from a few Devanagari characters in English text
        if (scriptPercent >= THRESHOLD_PERCENT) {
          console.log(`[Language Detection] Unicode script detected: ${language} (${scriptPercent.toFixed(1)}% ${language} script, ${scriptChars}/${totalChars} chars) - Above ${THRESHOLD_PERCENT}% threshold`);
          return language;
        } else if (scriptChars > 0) {
          console.log(`[Language Detection] Found ${scriptChars} ${language} script chars but only ${scriptPercent.toFixed(1)}% (below ${THRESHOLD_PERCENT}% threshold) - skipping`);
        }
      }
      
      // Log sample text for debugging
      console.log(`[Language Detection] Sample user text (first 200 chars): ${allUserText.substring(0, 200)}`);
    }

    // STEP 2: Word pattern matching (fallback - only if no Unicode script found)
    // This is less reliable, so we require multiple word matches to avoid false positives
    const wordPatterns = {
      hindi: [
        // Strong Hindi indicators (require multiple matches)
        /\b(haan|nahin|nahi)\b/i,           // Yes/No
        /\b(main|mera|meri|mera|tumhara|aapka)\b/i,  // Pronouns
        /\b(hai|hoon|hain|tha|thi)\b/i,    // Verbs
        /\b(kya|kaise|kab|kaha|kyun)\b/i,   // Question words
        /\b(acha|theek|bilkul|zaroor)\b/i,  // Common words
        /\b(namaste|namaskar)\b/i           // Greetings
      ],
      tamil: [
        /\b(illa|irukku|naan|enna|epdi|eppadi|vanakkam)\b/i
      ],
      telugu: [
        /\b(ledu|nenu|namaskaram|cheppandi|kavali|undhi)\b/i
      ],
      kannada: [
        /\b(illa|ide|naanu|yaava|hege|namaskara)\b/i
      ],
      gujarati: [
        /\b(nathi|chhe|hun|shu|kevi|namaste)\b/i
      ],
      punjabi: [
        /\b(nahi|hai|main|ki|kive|sat sri akal)\b/i
      ]
    };

    // Count pattern matches for each language
    const languageMatchCounts = {};
    for (const language of Object.keys(wordPatterns)) {
      languageMatchCounts[language] = 0;
    }

    // Count matches across all messages
    // Track which messages match which languages
    const messageLanguageMatches = {};
    for (let i = 0; i < userMessages.length; i++) {
      messageLanguageMatches[i] = {};
    }

    userMessages.forEach((message, messageIndex) => {
      const messageLower = message.toLowerCase();
      
      for (const [language, patterns] of Object.entries(wordPatterns)) {
        // Count how many patterns match in this message
        const matchCount = patterns.filter(pattern => pattern.test(messageLower)).length;
        if (matchCount > 0) {
          languageMatchCounts[language] += matchCount;
          messageLanguageMatches[messageIndex][language] = matchCount;
        }
      }
    });

    // Count how many messages contain each language (for percentage calculation)
    const languageMessageCounts = {};
    for (const language of Object.keys(wordPatterns)) {
      languageMessageCounts[language] = 0;
    }

    for (const messageIndex in messageLanguageMatches) {
      const matches = messageLanguageMatches[messageIndex];
      for (const language in matches) {
        if (matches[language] > 0) {
          languageMessageCounts[language] = (languageMessageCounts[language] || 0) + 1;
        }
      }
    }

    // Calculate percentage of messages in each language
    const totalMessages = userMessages.length; // Fix: totalMessages was undefined
    const languagePercentages = {};
    for (const [language, count] of Object.entries(languageMessageCounts)) {
      languagePercentages[language] = totalMessages > 0 ? (count / totalMessages) * 100 : 0;
    }

    // Find languages with >= 75% of messages
    const languagesAboveThreshold = Object.entries(languagePercentages)
      .filter(([lang, percent]) => percent >= 75)
      .sort((a, b) => b[1] - a[1]); // Sort by percentage descending

    if (languagesAboveThreshold.length > 0) {
      // If multiple languages are >= 75%, return both (comma-separated)
      if (languagesAboveThreshold.length > 1) {
        const languages = languagesAboveThreshold.map(([lang]) => lang).join(',');
        console.log(`[Language Detection] Multiple languages >= 75%: ${languages}`);
        return languages;
      } else {
        const [language, percentage] = languagesAboveThreshold[0];
        console.log(`[Language Detection] ${language}: ${percentage.toFixed(1)}% (${languageMessageCounts[language]}/${totalMessages} messages) - Above 75% threshold`);
        return language;
      }
    }

    // If no language >= 75%, find the dominant one
    const dominantLanguage = Object.entries(languagePercentages)
      .reduce((a, b) => a[1] > b[1] ? a : b, ['english', 0]);

    const [language, percentage] = dominantLanguage;

    // Require at least 75% of messages to classify as regional language
    // This prevents false positives from mixed conversations
    const THRESHOLD = 75;
    
    if (percentage >= THRESHOLD) {
      console.log(`[Language Detection] ${language}: ${percentage.toFixed(1)}% (${languageMessageCounts[language]}/${totalMessages} messages) - Above ${THRESHOLD}% threshold`);
      return language;
    } else {
      console.log(`[Language Detection] Highest: ${language} at ${percentage.toFixed(1)}% (${languageMessageCounts[language]}/${totalMessages} messages) - Below ${THRESHOLD}% threshold, defaulting to English`);
      return "english";
    }
  }

  /**
   * Normalize car model names to standard format
   * Fixes issues like "380" -> "3XO", "3xo" -> "3XO", etc.
   */
  normalizeCarModel(modelName) {
    if (!modelName || typeof modelName !== 'string') {
      return modelName;
    }
    
    const normalized = modelName.trim();
    
    // Normalize 3XO variations
    if (/^380$/i.test(normalized) || /^3xo$/i.test(normalized)) {
      return "3XO";
    }
    
    // Normalize Scorpio misspellings (Scopio -> Scorpio)
    if (/^scopio$/i.test(normalized)) {
      return "Scorpio";
    }
    
    // Normalize BE6E variations
    if (/^be6e$/i.test(normalized)) {
      return "BE6E";
    }
    
    // Normalize XEV 9E variations - CRITICAL: XEV 9E is the correct EV model, NOT XUV 9E
    // If customer says "XUV 9E", they likely mean "XEV 9E" (the Mahindra EV model)
    if (/^xev\s*9e$/i.test(normalized) || /^xev9e$/i.test(normalized) || /^xuv\s*9e$/i.test(normalized) || /^xuv9e$/i.test(normalized)) {
      return "XEV 9E";
    }
    
    // Handle "mini truck" or "minitruck" - these are not Mahindra models, but capture as-is
    // The agent should have redirected, but if captured, normalize to "Mini Truck"
    if (/^mini\s*truck$/i.test(normalized) || /^minitruck$/i.test(normalized)) {
      return "Mini Truck";
    }
    
    // Return original if no normalization needed
    return normalized;
  }

  /**
   * Transform response data into Single Interface format
   */
  transformResponseData(resultData, transcriptData) {
    const responseData = [];
    const dataPoints = resultData.extracted_data?.data_points || {};
    
    // Name field
    if (dataPoints.full_name || this.wasAttempted('full_name', resultData)) {
      responseData.push({
        key_label: "What's your name",
        key_value: "name",
        key_response: dataPoints.full_name?.value || "",
        attempts: dataPoints.full_name?.attempts || 0,
        attempts_details: this.extractAttemptDetails('full_name', transcriptData),
        remarks: dataPoints.full_name?.status || "not_attempted"
      });
    }

    // Car model field - normalize model name
    if (dataPoints.car_model || this.wasAttempted('car_model', resultData)) {
      const rawModel = dataPoints.car_model?.value || "";
      const normalizedModel = this.normalizeCarModel(rawModel);
      
      responseData.push({
        key_label: "Which model you are looking for",
        key_value: "model", 
        key_response: normalizedModel,
        attempts: dataPoints.car_model?.attempts || 0,
        attempts_details: this.extractAttemptDetails('car_model', transcriptData),
        remarks: dataPoints.car_model?.status || "not_attempted"
      });
    }

    // Email field - ensure email is properly extracted
    if (dataPoints.email_id || this.wasAttempted('email_id', resultData)) {
      let emailValue = dataPoints.email_id?.value || "";
      
      // If email is empty but was attempted, try to extract from conversation
      if (!emailValue && transcriptData?.conversation) {
        emailValue = this.extractEmailFromConversation(transcriptData.conversation);
      }
      
      responseData.push({
        key_label: "What is your email id",
        key_value: "email",
        key_response: emailValue,
        attempts: dataPoints.email_id?.attempts || 0,
        attempts_details: this.extractAttemptDetails('email_id', transcriptData),
        remarks: dataPoints.email_id?.status || "not_attempted"
      });
    }

    return responseData;
  }

  /**
   * Extract email from conversation if not captured in data points
   */
  extractEmailFromConversation(conversation) {
    if (!conversation || !Array.isArray(conversation)) {
      return "";
    }
    
    // Look for email patterns in user messages
    const emailPattern = /([A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,})/i;
    
    for (const entry of conversation) {
      if (entry.speaker === 'user' && entry.text) {
        const match = entry.text.match(emailPattern);
        if (match) {
          return match[1];
        }
      }
    }
    
    return "";
  }

  /**
   * Check if a data point was attempted during the call
   */
  wasAttempted(dataType, resultData) {
    const attemptedParams = resultData.call_analytics?.parameters_attempted || [];
    return attemptedParams.includes(dataType);
  }

  /**
   * Extract attempt details with timestamps from conversation
   */
  extractAttemptDetails(dataType, transcriptData) {
    const attempts = [];
    const qaList = transcriptData?.conversation || [];
    
    // Simple implementation - look for Q&A pairs related to this data type
    let sequence = 1;
    for (let i = 0; i < qaList.length - 1; i++) {
      const question = qaList[i];
      const answer = qaList[i + 1];
      
      if (question.speaker === 'assistant' && answer.speaker === 'user') {
        const isRelevant = this.isQuestionRelevant(question.text, dataType);
        
        if (isRelevant) {
          attempts.push({
            start_time: this.formatTimestamp(question.timestamp),
            end_time: this.formatTimestamp(answer.timestamp),
            sequence: sequence++
          });
        }
      }
    }
    
    return attempts.length > 0 ? attempts : [];
  }

  /**
   * Check if a question is relevant to a specific data type
   */
  isQuestionRelevant(questionText, dataType) {
    const patterns = {
      'full_name': /name|your name|what.*name|naam/i,
      'car_model': /model|car|vehicle|gaadi|which.*looking/i,
      'email_id': /email|mail|email.*id|mail.*id/i
    };
    
    return patterns[dataType]?.test(questionText) || false;
  }

  /**
   * Transform data to Waybeo telephony format
   * Only sends: bot_reference_id, call_id, and data_capture_status
   */
  transformToWaybeoFormat(callId, resultData, transcriptData) {
    // 🚨 CRITICAL: Ensure callId consistency
    // Use callId from transcriptData if available (from Waybeo start event), otherwise use provided callId
    const waybeoCallId = transcriptData?.call_id || transcriptData?.ucid || callId;
    
    // Map internal status to telephony vendor status
    const overallStatus = resultData.extracted_data?.overall_status || 'incomplete';
    let dataCaptureStatus = 'none';
    
    if (overallStatus === 'complete') {
      dataCaptureStatus = 'complete';
    } else if (overallStatus === 'partial') {
      dataCaptureStatus = 'partial';
    }
    
    return {
      callId: waybeoCallId,  // Use consistent callId from Waybeo start event
      command: "data_record",
      parameters: [
        {
          key: "bot_reference_id",
          value: `bot_${waybeoCallId}`
        },
        {
          key: "data_capture_status",
          value: dataCaptureStatus
        }
      ]
    };
  }

  /**
   * Deliver webhook to telephony vendor (Waybeo format)
   */
  async deliverTelephonyWebhook(callId, resultData, transcriptData) {
    if (!this.enabled) {
      console.log(`[${callId}] 📞 Telephony webhook disabled by config`);
      return;
    }

    // Check if Waybeo endpoint is configured
    const waybeoEndpoint = process.env.WAYBEO_WEBHOOK_URL || 'https://pbx-uat.waybeo.com/bot-call';
    const waybeoToken = process.env.WAYBEO_AUTH_TOKEN;
    
    if (!waybeoToken) {
      console.warn(`[${callId}] ⚠️ Waybeo auth token not configured - skipping telephony webhook`);
      return;
    }

    // Transform to Waybeo format
    const payload = this.transformToWaybeoFormat(callId, resultData, transcriptData);

    // 🔍 DEBUG: Log the complete Waybeo payload
    console.log(`[${callId}] ═══════════════════════════════════════════════════`);
    console.log(`[${callId}] 🔍 WAYBEO WEBHOOK PAYLOAD (Complete):`);
    console.log(`[${callId}] ═══════════════════════════════════════════════════`);
    console.log(JSON.stringify(payload, null, 2));
    console.log(`[${callId}] ═══════════════════════════════════════════════════`);

    try {
      const response = await this.makeWaybeoWebhookRequest(waybeoEndpoint, payload, waybeoToken);
      console.log(`[${callId}] 📞 Waybeo webhook delivered successfully:`, response.status);
      console.log(`[${callId}] 📊 Data capture status sent: ${payload.parameters.find(p => p.key === 'data_capture_status')?.value}`);
    } catch (error) {
      console.error(`[${callId}] ❌ Waybeo webhook failed:`, error.message);
    }
  }

  /**
   * Deliver webhook to Single Interface (MySpotlight API format)
   * POST to: https://testing.myspotlight.co/api/voicebot-lead-save
   */
  async deliverSingleInterfaceWebhook(callId, resultData, transcriptData) {
    if (!this.enabled) {
      console.log(`[${callId}] 🎯 Single Interface webhook disabled by config`);
      return;
    }

    // Get MySpotlight endpoint and auth token from environment
    const mySpotlightUrl = process.env.MYSPOTLIGHT_WEBHOOK_URL || 'https://testing.myspotlight.co/api/voicebot-lead-save';
    const mySpotlightToken = process.env.MYSPOTLIGHT_AUTH_TOKEN || 'ZVFPa2dYSFhpNzczdzQzZVdFdnd2WHVJVXMzSjhmc29HeGIwUWxvbnYxaz0=';

    const payload = this.transformToSingleInterfaceFormat(callId, resultData, transcriptData);

    // 🔍 DEBUG: Log the complete MySpotlight payload
    console.log(`[${callId}] ═══════════════════════════════════════════════════`);
    console.log(`[${callId}] 🔍 MYSPOTLIGHT WEBHOOK PAYLOAD (Complete):`);
    console.log(`[${callId}] ═══════════════════════════════════════════════════`);
    console.log(JSON.stringify(payload, null, 2));
    console.log(`[${callId}] ═══════════════════════════════════════════════════`);

    try {
      // Use Bearer token authentication like Waybeo
      const response = await this.makeMySpotlightWebhookRequest(mySpotlightUrl, payload, mySpotlightToken);
      console.log(`[${callId}] 🎯 MySpotlight webhook delivered successfully:`, response.status);
      
      // Log summary of delivered data
      console.log(`[${callId}] 📊 Delivered: ${payload.response_data.length} data points, duration: ${payload.duration}s`);
    } catch (error) {
      console.error(`[${callId}] ❌ MySpotlight webhook failed:`, error.message);
    }
  }

  /**
   * Make HTTP request to Waybeo with Bearer token authentication
   */
  async makeWaybeoWebhookRequest(url, payload, authToken, attempt = 1) {
    try {
      // Use dynamic import for fetch in Node.js
      const { default: fetch } = await import('node-fetch');
      
      // Create AbortController for timeout (node-fetch v3 requires this)
      const controller = new AbortController();
      const timeoutId = setTimeout(() => controller.abort(), this.timeout);
      
      try {
        const response = await fetch(url, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'Authorization': `Bearer ${authToken}`,
            'User-Agent': 'VoiceAgent-Waybeo/2.0'
          },
          body: JSON.stringify(payload),
          signal: controller.signal
        });

        clearTimeout(timeoutId);

        if (!response.ok) {
          const errorText = await response.text();
          throw new Error(`HTTP ${response.status}: ${response.statusText} - ${errorText}`);
        }

        return response;
      } catch (fetchError) {
        clearTimeout(timeoutId);
        if (fetchError.name === 'AbortError') {
          throw new Error(`Request timeout after ${this.timeout}ms`);
        }
        throw fetchError;
      }
    } catch (error) {
      if (attempt < this.retryAttempts) {
        console.log(`🔄 Waybeo webhook retry ${attempt + 1}/${this.retryAttempts}`);
        await this.delay(1000 * attempt); // Exponential backoff
        return this.makeWaybeoWebhookRequest(url, payload, authToken, attempt + 1);
      }
      throw error;
    }
  }

  /**
   * Make HTTP request to MySpotlight with Bearer token authentication
   */
  async makeMySpotlightWebhookRequest(url, payload, authToken, attempt = 1) {
    try {
      // Use dynamic import for fetch in Node.js
      const { default: fetch } = await import('node-fetch');
      
      // Create AbortController for timeout (node-fetch v3 requires this)
      const controller = new AbortController();
      const timeoutId = setTimeout(() => controller.abort(), this.timeout);
      
      try {
        const response = await fetch(url, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'Authorization': `Bearer ${authToken}`,
            'User-Agent': 'VoiceAgent-MySpotlight/1.0'
          },
          body: JSON.stringify(payload),
          signal: controller.signal
        });

        clearTimeout(timeoutId);

        if (!response.ok) {
          const errorText = await response.text();
          throw new Error(`HTTP ${response.status}: ${response.statusText} - ${errorText}`);
        }

        return response;
      } catch (fetchError) {
        clearTimeout(timeoutId);
        if (fetchError.name === 'AbortError') {
          throw new Error(`Request timeout after ${this.timeout}ms`);
        }
        throw fetchError;
      }
    } catch (error) {
      if (attempt < this.retryAttempts) {
        console.log(`🔄 MySpotlight webhook retry ${attempt + 1}/${this.retryAttempts}`);
        await this.delay(1000 * attempt); // Exponential backoff
        return this.makeMySpotlightWebhookRequest(url, payload, authToken, attempt + 1);
      }
      throw error;
    }
  }

  /**
   * Make HTTP request with retry logic
   */
  async makeWebhookRequest(url, payload, attempt = 1) {
    try {
      // Use dynamic import for fetch in Node.js
      const { default: fetch } = await import('node-fetch');
      
      // Create AbortController for timeout (node-fetch v3 requires this)
      const controller = new AbortController();
      const timeoutId = setTimeout(() => controller.abort(), this.timeout);
      
      try {
        const response = await fetch(url, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'User-Agent': 'VoiceAgent-Webhook/1.0'
          },
          body: JSON.stringify(payload),
          signal: controller.signal
        });

        clearTimeout(timeoutId);

        if (!response.ok) {
          throw new Error(`HTTP ${response.status}: ${response.statusText}`);
        }

        return response;
      } catch (fetchError) {
        clearTimeout(timeoutId);
        if (fetchError.name === 'AbortError') {
          throw new Error(`Request timeout after ${this.timeout}ms`);
        }
        throw fetchError;
      }
    } catch (error) {
      if (attempt < this.retryAttempts) {
        console.log(`🔄 Webhook retry ${attempt + 1}/${this.retryAttempts} for ${url}`);
        await this.delay(1000 * attempt); // Exponential backoff
        return this.makeWebhookRequest(url, payload, attempt + 1);
      }
      throw error;
    }
  }

  /**
   * Utility: delay function
   */
  delay(ms) {
    return new Promise(resolve => setTimeout(resolve, ms));
  }

  /**
   * Process both webhooks for a completed call
   */
  async processWebhooks(callId, resultData, transcriptData) {
    console.log(`[${callId}] 🚀 Processing webhooks...`);
    
    try {
      // Deliver both webhooks in parallel (non-blocking)
      const promises = [
        this.deliverTelephonyWebhook(callId, resultData, transcriptData),
        this.deliverSingleInterfaceWebhook(callId, resultData, transcriptData)
      ];

      // Don't await - let webhooks execute in background
      Promise.allSettled(promises).then(results => {
        const successes = results.filter(r => r.status === 'fulfilled').length;
        const failures = results.filter(r => r.status === 'rejected').length;
        console.log(`[${callId}] 📡 Webhook summary: ${successes} delivered, ${failures} failed`);
      });

    } catch (error) {
      console.error(`[${callId}] ❌ Webhook processing error:`, error);
    }
  }
}

module.exports = WebhookService;


