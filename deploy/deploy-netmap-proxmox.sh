#!/bin/bash
#
# deploy-netmap-proxmox.sh
# Skrip pendekatan satu baris: menampilkan langkah deploy lengkap.
# Jalankan create-ct-on-proxmox.sh di Proxmox Host, lalu setup-inside-ct.sh di CT.
#
set -euo pipefail

echo "=== NETMAP-REALTIME DEPLOYMENT UNTUK PROXMOX CT ==="
echo ""
echo "Hostname target: netmap.alineanetwork.id"
echo ""
echo "LANGKAH 1 - Di PROXMOX HOST (root):"
echo ""
echo "  CTID=200 HOSTNAME=netmap STORAGE=local-lvm BRIDGE=vmbr1 IP=dhcp \\"
echo "    DNS='1.1.1.1 8.8.8.8' \\"
echo "    bash deploy/create-ct-on-proxmox.sh"
echo ""
echo "# Dengan interface intra (vmbr0):"
echo "  CTID=200 HOSTNAME=netmap STORAGE=local-lvm BRIDGE=vmbr1 IP=dhcp \\"
echo "    INTRA_BRIDGE=vmbr0 INTRA_IP=dhcp \\"
echo "    DNS='1.1.1.1 8.8.8.8' \\"
echo "    bash deploy/create-ct-on-proxmox.sh"
echo ""
echo "LANGKAH 2 - Di DALAM LXC CT (root, setelah pct exec <CTID> bash):"
echo ""
echo "  bash /opt/netmap-realtime/deploy/setup-inside-ct.sh"
echo ""
echo "LANGKAH 3 - Cloudflare Tunnel:"
echo ""
echo "  Buka deploy/cloudflare-tunnel.md dan ikuti Opsi A atau B."
echo ""
echo "LANGKAH 4 - Akses:"
echo ""
echo "  https://netmap.alineanetwork.id"
echo ""
