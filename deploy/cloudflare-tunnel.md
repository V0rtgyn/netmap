# Cloudflare Tunnel untuk netmap.alineanetwork.id

Frontend React Flow dijalankan pada port `3000` di dalam LXC CT.  
Cloudflare Tunnel akan memproxymu hostname publik `netmap.alineanetwork.id` 
ke `http://localhost:3000` (LXC CT di bridge `vmbr1`, DHCP).

Interface intra `eth1` terhubung ke **virtual switch yang SUDAH ADA** di Proxmox Host
(Linux Bridge, misalnya `vmbr0`, Layer 2 murni). Tidak ada virtual switch baru
yang dibuat — gunakan bridge yang sudah terkonfigurasi.

Digunakan untuk management Layer 2 ke MikroTik / Proxmox host lain dalam
jaringan intra. CT bisa mengambil IP via DHCP atau static sesuai jaringan intra.

Sebelum menjalankan `create-ct-on-proxmox.sh`, cek dulu bridge yang ada:
  ip bridge show

## Opsi A: Token (palampat / non-interaktif, disarankan untuk CT)

1. Masuk ke Cloudflare Dashboard → **Zero Trust** → **Networks** → **Tunnels**.
2. Buat tunnel baru (nama misalnya `netmap-lxc`).
3. Setelah tunnel dibuat, pilih **Configure** → **cloudflared (token)** → salin **token**.
4. Di dalam LXC CT (root):

```bash
# Install cloudflared
ARCH=$(dpkg --print-architecture)
wget -q https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-${ARCH}.deb -O /tmp/cloudflared.deb
dpkg -i /tmp/cloudflared.deb || apt-get install -y -f

# Pasang sebagai service dengan token (ganti <TOKEN> asli Anda)
cloudflared service install <TOKEN>

# Mulai service
systemctl enable --now cloudflared
```

5. Kembali ke dashboard Cloudflare, pada tunnel tersebut:
   - **Public hostname** → Tambahkan:
     - Subdomain: `netmap`
     - Domain: `alineanetwork.id`
     - Service: `http://localhost:3000`
   - Simpan.

DNS akan otomatis dibuat (`netmap.alineanetwork.id` → Cloudflare) dan traffic 
diproxy ke LXC CT melalui tunnel (tidak perlu port forwarding / IP publik).

## Opsi B: Config file (interaktif, via `cloudflared tunnel login`)

```bash
cloudflared tunnel login          # pilih domain alineanetwork.id
cloudflared tunnel create netmap
cloudflared tunnel route dns netmap netmap.alineanetwork.id
```

Buat `/etc/cloudflared/config.yml`:

```yaml
tunnel: <tunnel-id>
credentials-file: /etc/cloudflared/<tunnel-id>.json

ingress:
  - hostname: netmap.alineanetwork.id
    service: http://localhost:3000
  - service: http_status:404
```

Jalankan:

```bash
cloudflared service install
systemctl enable --now cloudflared
```

## Verifikasi

```bash
curl -I https://netmap.alineanetwork.id
```

Harusnya kembali `HTTP/2 200` atau `302` (tergantung SSL/edge).

## Catatan LXC + Docker

Karena Docker berjalan di dalam LXC, pastikan CT dibuat dengan fitur:
```
--features nesting=1,keyctl=1
```

Jika Docker di dalam LXC gagal start, coba gunakan CT **privileged** atau 
tambahkan pada konfigurasi CT Proxmox:

```
features: nesting=1
lxc.cgroup.devices.allow: a
lxc.cap.drop: 
```

## Troubleshooting

- Lihat log backend: `docker compose logs -f backend`
- Lihat log frontend: `docker compose logs -f frontend`
- Lihat log cloudflared: `journalctl -u cloudflared -f`
- Pastikan port 3000/8000 tidak bentrok dengan service lain di LXC.
