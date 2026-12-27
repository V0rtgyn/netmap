#!/bin/bash
#
# create-ct-on-proxmox.sh
# Jalankan di PROXMOX HOST (node PVE) sebagai root.
# Membuat LXC CT baru untuk netmap-realtime.
#
# Jaringan:
#   eth0 -> vmbr1 (DHCP)          : manajemen + Cloudflare Tunnel (publik)
#   eth1 -> <INTRA_BRIDGE>        : intra/management ke subnet 172.72.4.0/24 di PVE host
#
# Contoh:
#   CTID=200 HOSTNAME=netmap STORAGE=local-lvm \
#     INTRA_BRIDGE=vmbr0 INTRA_IP=172.72.4.10/24 \
#     bash deploy/create-ct-on-proxmox.sh
#
set -euo pipefail

CTID="${CTID:-200}"
HOSTNAME="${HOSTNAME:-netmap}"
TEMPLATE="${TEMPLATE:-local:vztmpl/ubuntu-22.04-standard_22.04-1_amd64.tar.zst}"
STORAGE="${STORAGE:-local-lvm}"

# Interface utama (manajemen + Cloudflare Tunnel)
BRIDGE="${BRIDGE:-vmbr1}"
IP="${IP:-dhcp}"

# Interface intra (subnet 172.72.4.0/24 di Proxmox Host)
INTRA_BRIDGE="${INTRA_BRIDGE:-vmbr0}"   # bridge di PVE host yang sudah punya IP 172.72.4.1/24
INTRA_IP="${INTRA_IP:-172.72.4.10/24}"  # IP statis CT dalam subnet intra
INTRA_GATEWAY="${INTRA_GATEWAY:-172.72.4.1}"

DNS="${DNS:-1.1.1.1 8.8.8.8}"
MEMORY="${MEMORY:-2048}"
SWAP="${SWAP:-512}"
CORES="${CORES:-2}"
DISK="${DISK:-16}"

echo "[+] Memeriksa CTID ${CTID}..."
if pct list | awk 'NR>1{print $1}' | grep -qw "^${CTID}$"; then
  echo "[!] CTID ${CTID} sudah digunakan. Pilih CTID lain."
  exit 1
fi

echo "[+] Membuat LXC CT id=${CTID} hostname=${HOSTNAME}..."
echo "    eth0 -> bridge ${BRIDGE} (ip=${IP})"
echo "    eth1 -> bridge ${INTRA_BRIDGE} (ip=${INTRA_IP}, gw=${INTRA_GATEWAY})"

NET_ARGS="--net0 name=eth0,bridge=${BRIDGE},ip=${IP}"
if [ -n "${INTRA_BRIDGE}" ]; then
  NET_ARGS="${NET_ARGS} --net1 name=eth1,bridge=${INTRA_BRIDGE},ip=${INTRA_IP},gw=${INTRA_GATEWAY}"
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
echo "  eth0 (vmbr1/DHCP)  : manajemen + Cloudflare Tunnel"
echo "  eth1 (${INTRA_BRIDGE}) : ${INTRA_IP} (subnet 172.72.4.0/24)"
echo ""
echo "Tunggu ~20-30 detik agar jaringan siap, lalu masuk ke CT:"
echo ""
echo "  pct exec ${CTID} bash"
echo ""
echo "Kemudian jalankan setup di dalam CT:"
echo "  bash /opt/netmap-realtime/deploy/setup-inside-ct.sh"
echo ""
echo "CATATAN PVE HOST (jika bridge intra belum ada):"
echo "  Buat/konfigurni bridge ${INTRA_BRIDGE} dengan IP 172.72.4.1/24,"
echo "  contoh via /etc/network/interfaces atau Proxmox UI:"
echo "    auto ${INTRA_BRIDGE}"
echo "    iface ${INTRA_BRIDGE} inet static"
echo "        address 172.72.4.1/24"
echo "        bridge-ports none"
echo "        bridge-stp off"
echo "        bridge-fd 0"
echo "============================================================"
