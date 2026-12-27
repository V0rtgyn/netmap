#!/bin/bash
#
# create-ct-on-proxmox.sh
# Jalankan di PROXMOX HOST (node PVE) sebagai root.
# Membuat LXC CT baru untuk netmap-realtime.
#
# Jaringan:
#   eth0 -> vmbr1 (DHCP)          : manajemen + Cloudflare Tunnel (publik)
#   eth1 -> vmbr0 (virtual switch): intra/management Layer 2 di Proxmox Host
#
# vmbr0 di Proxmox Host harus sudah ada sebagai virtual switch (tanpa IP di host,
# bridge-ports none). CT terhubung ke switch ini untuk reachability ke
# MikroTik / Proxmox host lain dalam jaringan intra.
#
# Contoh:
#   CTID=200 HOSTNAME=netmap STORAGE=local-lvm \
#     INTRA_BRIDGE=vmbr0 INTRA_IP=dhcp \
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

# Interface intra -> virtual switch di Proxmox Host
INTRA_BRIDGE="${INTRA_BRIDGE:-vmbr0}"   # virtual switch (Linux Bridge, bridge-ports none)
INTRA_IP="${INTRA_IP:-dhcp}"            # DHCP atau static sesuai jaringan intra
INTRA_GATEWAY="${INTRA_GATEWAY:-}"      # opsional, biasanya kosong untuk switch L2 murni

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
echo "    eth0 -> bridge ${BRIDGE} (ip=${IP})  : manajemen + Cloudflare Tunnel"
echo "    eth1 -> bridge ${INTRA_BRIDGE} (ip=${INTRA_IP}) : intra virtual switch"

NET_ARGS="--net0 name=eth0,bridge=${BRIDGE},ip=${IP}"
if [ -n "${INTRA_BRIDGE}" ]; then
  if [ -n "${INTRA_GATEWAY}" ]; then
    NET_ARGS="${NET_ARGS} --net1 name=eth1,bridge=${INTRA_BRIDGE},ip=${INTRA_IP},gw=${INTRA_GATEWAY}"
  else
    NET_ARGS="${NET_ARGS} --net1 name=eth1,bridge=${INTRA_BRIDGE},ip=${INTRA_IP}"
  fi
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
echo "  eth0 (vmbr1/DHCP)       : manajemen + Cloudflare Tunnel"
echo "  eth1 (${INTRA_BRIDGE}/virtual switch) : intra Layer 2 di Proxmox Host"
echo ""
echo "Tunggu ~20-30 detik agar jaringan siap, lalu masuk ke CT:"
echo ""
echo "  pct exec ${CTID} bash"
echo ""
echo "Kemudian jalankan setup di dalam CT:"
echo "  bash /opt/netmap-realtime/deploy/setup-inside-ct.sh"
echo ""
echo "CATATAN PVE HOST (virtual switch vmbr0):"
echo "  Pastikan bridge ${INTRA_BRIDGE} sudah ada sebagai virtual switch:"
echo "    auto ${INTRA_BRIDGE}"
echo "    iface ${INTRA_BRIDGE} inet static"
echo "        address 172.72.4.1/24        # opsional, hanya jika host perlu IP di intra"
echo "        bridge-ports none"
echo "        bridge-stp off"
echo "        bridge-fd 0"
echo ""
echo "  Jika virtual switch murni (tanpa IP di host), gunakan bridge-ports none"
echo "  tanpa address, atau biarkan CT dapat IP via DHCP di jaringan intra."
echo "============================================================"
