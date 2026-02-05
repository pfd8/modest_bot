#!/bin/bash

# GW2 Discord Bot Startup Script

echo "==================================="
echo "  Guild Wars 2 Discord Bot"
echo "==================================="
echo ""

# Check if config.json exists
if [ ! -f "config.json" ]; then
    echo "ERROR: config.json not found!"
    echo "Please create config.json from the template and add your bot token."
    exit 1
fi

# Check if Python is installed
if ! command -v python3 &> /dev/null; then
    echo "ERROR: Python 3 is not installed!"
    echo "Please install Python 3.9 or higher."
    exit 1
fi

# Check if virtual environment exists
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
fi

# Activate virtual environment
echo "Activating virtual environment..."
source venv/bin/activate

# Install/update dependencies
echo "Installing dependencies..."
pip install -q --upgrade pip
pip install -q -r requirements.txt

# Run the bot
echo ""
echo "Starting bot..."
echo "Press Ctrl+C to stop"
echo ""

python bot.py
