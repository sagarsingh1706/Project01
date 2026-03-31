#!/bin/bash

echo "🚀 Installing Build & Flash Tool Dependencies..."
echo "================================================"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Function to print colored output
print_status() {
    echo -e "${GREEN}✅ $1${NC}"
}

print_warning() {
    echo -e "${YELLOW}⚠️  $1${NC}"
}

print_error() {
    echo -e "${RED}❌ $1${NC}"
}

# Check if running as root
if [[ $EUID -eq 0 ]]; then
   print_error "Don't run this script as root! Run as normal user."
   exit 1
fi

# Update package list
echo "📦 Updating package list..."
sudo apt update

# Install system packages
echo "🔧 Installing system packages..."
sudo apt install -y python3 python3-pip firefox adb wget curl

if [ $? -eq 0 ]; then
    print_status "System packages installed"
else
    print_error "Failed to install system packages"
    exit 1
fi

# Install Python packages
echo "🐍 Installing Python packages..."
pip3 install --user PyQt5 selenium

if [ $? -eq 0 ]; then
    print_status "Python packages installed"
else
    print_error "Failed to install Python packages"
    exit 1
fi

# Install GeckoDriver
echo "🦎 Installing GeckoDriver..."
GECKODRIVER_VERSION="v0.33.0"
GECKODRIVER_URL="https://github.com/mozilla/geckodriver/releases/download/${GECKODRIVER_VERSION}/geckodriver-linux64.tar.gz"

# Create temp directory
TEMP_DIR=$(mktemp -d)
cd "$TEMP_DIR"

# Download and install geckodriver
wget -q "$GECKODRIVER_URL" -O geckodriver.tar.gz

if [ $? -eq 0 ]; then
    tar -xzf geckodriver.tar.gz
    sudo mv geckodriver /usr/local/bin/
    sudo chmod +x /usr/local/bin/geckodriver
    print_status "GeckoDriver installed to /usr/local/bin/"
else
    print_error "Failed to download GeckoDriver"
    exit 1
fi

# Cleanup
cd - > /dev/null
rm -rf "$TEMP_DIR"

# Verify installations
echo "🔍 Verifying installations..."

# Check Python packages
python3 -c "import PyQt5; print('PyQt5: OK')" 2>/dev/null
if [ $? -eq 0 ]; then
    print_status "PyQt5 verified"
else
    print_error "PyQt5 verification failed"
fi

python3 -c "import selenium; print('Selenium: OK')" 2>/dev/null
if [ $? -eq 0 ]; then
    print_status "Selenium verified"
else
    print_error "Selenium verification failed"
fi

# Check system tools
if command -v adb &> /dev/null; then
    ADB_VERSION=$(adb version | head -1)
    print_status "ADB verified: $ADB_VERSION"
else
    print_error "ADB not found"
fi

if command -v geckodriver &> /dev/null; then
    GECKO_VERSION=$(geckodriver --version | head -1)
    print_status "GeckoDriver verified: $GECKO_VERSION"
else
    print_error "GeckoDriver not found"
fi

if command -v firefox &> /dev/null; then
    print_status "Firefox browser verified"
else
    print_error "Firefox not found"
fi

echo ""
echo "🎉 Installation Complete!"
echo "================================================"
echo "📋 Summary:"
echo "   ✅ Python 3 and pip"
echo "   ✅ PyQt5 (GUI framework)"
echo "   ✅ Selenium (web automation)"
echo "   ✅ Firefox browser"
echo "   ✅ ADB (Android Debug Bridge)"
echo "   ✅ GeckoDriver (Firefox WebDriver)"
echo ""
echo "🚀 You can now run: python3 integrated_gui.py"
echo ""
print_warning "Note: You'll need Amazon VPN and credentials for downloading"
echo ""
