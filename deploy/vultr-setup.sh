#!/bin/bash
# Vultr VPS Setup Script for JobAgent
# ====================================
# Run this script on a fresh Ubuntu 24.04 VPS
#
# Usage:
#   ssh root@<vultr-ip>
#   curl -sSL <raw-url-to-this-script> | bash
#   # OR
#   bash vultr-setup.sh

set -e  # Exit on any error

echo "=========================================="
echo "JobAgent VPS Setup"
echo "=========================================="

# Update system
echo "[1/6] Updating system packages..."
apt-get update
apt-get upgrade -y

# Install Docker
echo "[2/6] Installing Docker..."
if ! command -v docker &> /dev/null; then
    curl -fsSL https://get.docker.com | sh
    systemctl enable docker
    systemctl start docker
else
    echo "Docker already installed"
fi

# Install Docker Compose plugin
echo "[3/6] Installing Docker Compose..."
if ! docker compose version &> /dev/null; then
    apt-get install -y docker-compose-plugin
else
    echo "Docker Compose already installed"
fi

# Configure firewall
echo "[4/6] Configuring UFW firewall..."
apt-get install -y ufw
ufw default deny incoming
ufw default allow outgoing
ufw allow 22/tcp    # SSH
ufw allow 80/tcp    # HTTP
ufw allow 443/tcp   # HTTPS
ufw --force enable

# Create app directory
echo "[5/6] Creating application directory..."
mkdir -p /opt/jobagent
cd /opt/jobagent

# Create data directory for SQLite persistence
mkdir -p data

echo "[6/6] Setup complete!"
echo ""
echo "=========================================="
echo "Next Steps:"
echo "=========================================="
echo ""
echo "1. Copy project files to VPS:"
echo "   scp -r apps/agents/* root@<vultr-ip>:/opt/jobagent/"
echo ""
echo "2. Configure environment:"
echo "   cd /opt/jobagent"
echo "   cp .env.production.example .env"
echo "   nano .env  # Add your secrets"
echo ""
echo "3. Set your domain in .env:"
echo "   DOMAIN=jobs.notoriouscsvdemo.com"
echo ""
echo "4. Start services:"
echo "   docker compose -f docker-compose.prod.yml up -d"
echo ""
echo "5. Check logs:"
echo "   docker compose -f docker-compose.prod.yml logs -f"
echo ""
echo "6. Set Telegram webhook:"
echo "   curl -X POST https://jobs.notoriouscsvdemo.com/api/v1/telegram/set-webhook"
echo ""
echo "=========================================="
