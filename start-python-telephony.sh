#!/bin/bash

# Activate Python virtual environment and start telephony service
# This script ensures the venv is properly activated before running Python

set -e  # Exit on any error

echo "🐍 Starting Python Telephony Service..."

# Navigate to project directory
cd /opt/voiceagent

# Activate virtual environment
source /opt/voiceagent/venv/bin/activate

# Export PYTHONUNBUFFERED for real-time logging
export PYTHONUNBUFFERED=1

# Run the Python telephony service
python3 src/server/telephony-python/main.py

