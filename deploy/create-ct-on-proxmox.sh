#!/bin/bash
#
# create-ct-on-proxmox.sh
# Jalankan di PROXMOX HOST (node PVE) sebagai root.
# Membuat LXC CT baru untuk netmap-realtime.
#
# Contoh:
#   CTID=200 HOSTNAME=netmap STORAGE=local-lvm IP=192.168.1.50 GW=192.168.1.1 \
#     bash deploy/create-ct-on-proxmox.sh
#
set -euo pipefail

CTID="${CTID:-200}"
HOSTNAME="${HOSTNAME:-netmap}"
TEMPLATE="${TEMPLATE:-local:vztmpl/ubuntu-22.04-standard_22.04-1_amd64.tar.zst}"
STORAGE="${STORAGE:-local-lvm}"
BRIDGE="${BRIDGE:-vmbr0}"
IP="${IP:-dhcp}"
GATEWAY="${GATEWAY:-}"
DNS="${DNS:-1.1.1.1 8.8.8.8}"
MEMORY="${MEMORY:-2048}"
SWAP="${SWAP:-512}"
CORES="${CORES:-2}"
DISK="${DISK:-16}"

echo "[+] Memeriksa template LXC..."
if ! pct list | awk 'NR>1{print $1}' | grep -qw "^${CTID}$"; then
  :
fi
if pct list | awk 'NR>1{print $1}' | grep -qw "^${CTID}$"; then
  echo "[!] CTID ${CTID} sudah digunakan. Pilih CTID lain."
  exit 1
fi

echo "[+] Membuat LXC CT id=${CTID} hostname=${HOSTNAME}..."
pct create "${CTID}" "${TEMPLATE}" \
  --hostname "${HOSTNAME}" \
  --storage "${STORAGE}" \
  --memory "${MEMORY}" --swap "${SWAP}" \
  --cores "${CORES}" \
  --rootfs "${STORAGE}:${DISK}" \
  --net0 name=eth0,bridge="${BRIDGE},ip=${IP},gw=${GATEWAY}" \
  --nameserver "${DNS}" \
  --features nesting=1,keyctl=1 \
  --onboot 1 \
  --unprivileged 1

echo "[+] Menyalakan CT ${CTID}..."
pct start "${CTID}"

echo ""
echo "============================================================"
echo "CT ${CTID} (${HOSTNAME}) telah dibuat dan dihidupkan."
echo "Tunggu ~20-30 detik agar jaringan siap, lalu masuk ke CT:"
echo ""
echo "  pct exec ${CTID} bash"
echo ""
echo "Kemudian jalankan setup di dalam CT:"
echo "  bash /opt/netmap-realtime/deploy/setup-inside-ct.sh"
echo "============================================================"
