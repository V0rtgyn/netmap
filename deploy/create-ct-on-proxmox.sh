#!/bin/bash
#
# create-ct-on-proxmox.sh
# Jalankan di PROXMOX HOST (node PVE) sebagai root.
# Membuat LXC CT baru untuk netmap-realtime.
#
# Jaringan:
#   eth0 -> vmbr1 (DHCP)          : manajemen + Cloudflare Tunnel (publik)
#   eth1 -> <INTRA_BRIDGE>        : intra Layer 2 via VIRTUAL SWITCH yang SUDAH ADA
#
# PENTING: Jangan buat virtual switch baru. Gunakan bridge yang sudah ada di
# Proxmox Host. Lihat daftar bridge terlebih dahulu:
#   ip bridge show        (atau di Proxmox UI: Network > Linux Bridges)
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

# Interface intra -> VIRTUAL SWITCH yang SUDAH ADA di Proxmox Host
INTRA_BRIDGE="${INTRA_BRIDGE:-}"   # WAJIB diisi, bridge yang sudah ada (contoh: vmbr0)
INTRA_IP="${INTRA_IP:-dhcp}"       # DHCP atau static sesuai jaringan intra
INTRA_GATEWAY="${INTRA_GATEWAY:-}" # opsional, biasanya kosong untuk switch L2 murni

DNS="${DNS:-1.1.1.1 8.8.8.8}"
MEMORY="${MEMORY:-2048}"
SWAP="${SWAP:-512}"
CORES="${CORES:-2}"
DISK="${DISK:-16}"

echo "============================================================"
echo "DAFTAR VIRTUAL SWITCH (BRIDGE) SUDAH ADA DI PROXMOX HOST:"
echo "------------------------------------------------------------"
ip bridge show 2>/dev/null | grep -E '^\d+:|master|state' || brctl show 2>/dev/null || true
echo "------------------------------------------------------------"
echo ""

# Validasi INTRA_BRIDGE
if [ -z "${INTRA_BRIDGE}" ]; then
  echo "[!] INTRA_BRIDGE harus diisi dengan nama virtual switch yang sudah ada."
  echo "    Contoh: INTRA_BRIDGE=vmbr0"
  echo "    Pilih salah satu bridge dari daftar di atas."
  exit 1
fi

# Validasi bahwa bridge tersebut benar-benar ada
if ! ip link show "${INTRA_BRIDGE}" >/dev/null 2>&1; then
  echo "[!] Bridge '${INTRA_BRIDGE}' TIDAK DITEMUKAN di Proxmox Host."
  echo "    Pilih bridge dari daftar di atas atau buat terlebih dahulu di Proxmox UI."
  exit 1
fi

echo "[+] Memeriksa CTID ${CTID}..."
if pct list | awk 'NR>1{print $1}' | grep -qw "^${CTID}$"; then
  echo "[!] CTID ${CTID} sudah digunakan. Pilih CTID lain."
  exit 1
fi

echo "[+] Membuat LXC CT id=${CTID} hostname=${HOSTNAME}..."
echo "    eth0 -> bridge ${BRIDGE} (ip=${IP})  : manajemen + Cloudflare Tunnel"
echo "    eth1 -> bridge ${INTRA_BRIDGE} (ip=${INTRA_IP}) : intra via virtual switch yang sudah ada"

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
echo "  eth0 (vmbr1/DHCP)        : manajemen + Cloudflare Tunnel"
echo "  eth1 (${INTRA_BRIDGE}) : intra via virtual switch yang sudah ada"
echo ""
echo "Tunggu ~20-30 detik agar jaringan siap, lalu masuk ke CT:"
echo ""
echo "  pct exec ${CTID} bash"
echo ""
echo "Kemudian jalankan setup di dalam CT:"
echo "  bash /opt/netmap-realtime/deploy/setup-inside-ct.sh"
echo ""
echo "CATATAN:"
echo "  - Tidak ada virtual switch baru yang dibuat."
echo "  - Pastikan '${INTRA_BRIDGE}' sudah terkonfigurasi sebagai virtual switch"
echo "    (Linux Bridge, bridge-ports none) di Proxmox Host sebelum menjalankan skrip ini."
echo "============================================================"
