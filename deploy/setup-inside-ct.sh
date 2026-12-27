#!/bin/bash
#
# setup-inside-ct.sh
# Jalankan DI DALAM LXC CT (root) setelah create-ct-on-proxmox.sh.
# Menginstal Docker, clone repo, bangun stack, dan memandu Cloudflare Tunnel.
#
set -euo pipefail

REPO="https://github.com/V0rtgyn/netmap.git"
WORKDIR="/opt/netmap-realtime"
CT_HOSTNAME="netmap"
PUBLIC_HOST="netmap.alineanetwork.id"

echo "[+] Konfigurasi hostname..."
hostnamectl set-hostname "${CT_HOSTNAME}" || true
if ! grep -q "${CT_HOSTNAME}" /etc/hosts; then
  echo "127.0.1.1 ${CT_HOSTNAME} ${PUBLIC_HOST}" >> /etc/hosts
fi

echo "[+] Update paket & install dependensi..."
export DEBIAN_FRONTEND=noninteractive
apt-get update -y
apt-get install -y \
  curl wget gnupg lsb-release ca-certificates git \
  vim net-tools iptables iproute2

echo "[+] Install Docker (skrip resmi get.docker.com)..."
curl -fsSL https://get.docker.com | sh
usermod -aG docker root 2>/dev/null || true

echo "[+] Clone repository netmap-realtime..."
if [ ! -d "${WORKDIR}" ]; then
  git clone "${REPO}" "${WORKDIR}"
fi
cd "${WORKDIR}"

echo "[+] Buat .env produksi (sesuaikan Proxmox/MikroTik jika perlu)..."
cat > backend/.env <<EOF
# =============================================================================
# NetMap Realtime - Produksi di Proxmox CT (${PUBLIC_HOST})
# =============================================================================

# Set false jika sudah mengonfigurasi kredensial Proxmox & MikroTik asli.
MOCK_MODE=false

POLL_INTERVAL=3
APP_ENV=production

# Redis (service dalam docker-compose yang sama)
REDIS_URL=redis://redis:6379/0

# Path konfigurasi perangkat MikroTik (di-bind mount ke /app/config)
DEVICES_YAML_PATH=/app/config/devices.yaml

# =============================================================================
# Proxmox VE REST API Token read-only (kosongkan jika belum ada)
# Buat melalui pveum (lihat README.md)
# =============================================================================
PROXMOX_HOST=
PROXMOX_TOKEN_ID=
PROXMOX_TOKEN_SECRET=
PROXMOX_VERIFY_SSL=false
EOF

cat > config/devices.yaml <<EOF
# =============================================================================
# Konfigurasi perangkat MikroTik RouterOS v7 (read-only)
# Isi dengan router/switch asli Anda. Biarkan kosong jika belum ada.
# =============================================================================
mikrotik: []
EOF

echo "[+] Bangun & jalankan stack (backend, frontend, redis)..."
docker compose up -d --build

echo ""
echo "============================================================"
echo "STACK NETMAP TELAH BERJALAN DI LXC CT"
echo ""
echo "Backend API : http://$(hostname -I | awk '{print $1}'):8000"
echo "Frontend UI : http://$(hostname -I | awk '{print $1}'):3000"
echo "Redis       : localhost:6379"
echo ""
echo "Selanjutnya: pasang Cloudflare Tunnel agar ${PUBLIC_HOST} bisa diakses publik."
echo "Lihat: deploy/cloudflare-tunnel.md"
echo "============================================================"
