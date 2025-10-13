#!/bin/bash
set -e

# Set display for Xvfb
export DISPLAY=:99
export DBUS_SESSION_BUS_ADDRESS=/dev/null

# Set Chrome and ChromeDriver paths
export CHROME_BIN=/usr/local/bin/chrome-linux64/chrome
export CHROMEDRIVER_PATH=/usr/local/bin/chromedriver-linux64/chromedriver

# Start Xvfb
Xvfb :99 -screen 0 1920x1080x16 &

# Wait for Xvfb
sleep 2

# Verify Chrome and ChromeDriver
if [ ! -f "$CHROME_BIN" ]; then
    echo "Chrome binary not found at $CHROME_BIN"
    exit 1
fi

if [ ! -f "$CHROMEDRIVER_PATH" ]; then
    echo "ChromeDriver not found at $CHROMEDRIVER_PATH"
    exit 1
fi

# Set permissions
chmod +x "$CHROME_BIN" "$CHROMEDRIVER_PATH"

# Print versions
echo "Chrome version: $($CHROME_BIN --version)"
echo "ChromeDriver version: $($CHROMEDRIVER_PATH --version)"

# Start the application
echo "Starting application with command: $@"
exec "$@"
