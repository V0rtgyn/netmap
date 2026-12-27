#!/bin/bash
#
# create-ct-on-proxmox.sh
# Jalankan di PROXMOX HOST (node PVE) sebagai root.
# Membuat LXC CT baru untuk netmap-realtime.
#
# Contoh (vmbr1 + DHCP, dengan intra vmbr0):
#   CTID=200 HOSTNAME=netmap STORAGE=local-lvm BRIDGE=vmbr1 IP=dhcp \
#     INTRA_BRIDGE=vmbr0 INTRA_IP=dhcp \
#     bash deploy/create-ct-on-proxmox.sh
#
set -euo pipefail

CTID="${CTID:-200}"
HOSTNAME="${HOSTNAME:-netmap}"
TEMPLATE="${TEMPLATE:-local:vztmpl/ubuntu-22.04-standard_22.04-1_amd64.tar.zst}"
STORAGE="${STORAGE:-local-lvm}"
BRIDGE="${BRIDGE:-vmbr1}"
IP="${IP:-dhcp}"
GATEWAY="${GATEWAY:-}"
DNS="${DNS:-1.1.1.1 8.8.8.8}"

# Interface tambahan (intra) untuk jaringan internal/management
INTRA_BRIDGE="${INTRA_BRIDGE:-}"   # contoh: vmbr0
INTRA_IP="${INTRA_IP:-dhcp}"       # contoh: 10.0.0.50/24 atau dhcp
INTRA_GATEWAY="${INTRA_GATEWAY:-}"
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
NET_ARGS="--net0 name=eth0,bridge=${BRIDGE},ip=${IP}"
if [ -n "${INTRA_BRIDGE}" ]; then
  NET_ARGS="${NET_ARGS} --net1 name=eth1,bridge=${INTRA_BRIDGE},ip=${INTRA_IP}"
  echo "[+] Interface intra ditambahkan: eth1 -> bridge ${INTRA_BRIDGE} (ip=${INTRA_IP})"
fi

pct create "${CTID}" "${TEMPLATE}" \
  --hostname "${HOSTNAME}" \
  --storage "${STORAGE}" \
  --memory "${MEMORY}" --swap "${SWAP}" \
  --cores "${CORES}" \
  --rootfs "${STORAGE}:${DISK}" \
  ${NET_ARGS} \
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
