# netmap-realtime

Visualisasi topologi jaringan **realtime** yang menggabungkan infrastruktur fisik (MikroTik RouterOS v7 & Switch) dan virtualisasi (Proxmox VE: Node, Linux Bridge `vmbr*`, VLAN tag, VM, dan LXC).

Dibangun dengan **FastAPI + WebSockets** (backend), **React + TypeScript + Vite + Tailwind + React Flow** (frontend), dan **Redis** (state & cache).

## Fitur utama

- **Multi-source discovery & correlation engine** — Proxmox VE + MikroTik RouterOS v7
- **Realtime telemetry** — throughput `rx/tx` (Mbps) dari delta counter byte setiap 3 detik, deteksi status link (up/down/degraded)
- **React Flow topologi interaktif** — custom node (dark-mode NOC), edge animasi aliran trafik, label throughput & port
- **Kontrol UI** — filter tipe node, pencarian nama/IP/MAC (auto-focus zoom), sidebar detail, lock layout, auto-arrange (Dagre), force refresh
- **Mock/Simulation Mode** — data simulasi realistis (2 router, 1 host Proxmox, 6 VM/LXC) tanpa kredensial asli
- **Docker Compose** — satu perintah untuk menjalankan backend + frontend + redis

## Struktur direktori

```
netmap-realtime/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI app + polling loop
│   │   ├── config.py            # Pydantic settings (.env)
│   │   ├── models.py            # Pydantic model topologi
│   │   ├── redis_client.py      # Helper Redis
│   │   ├── collectors/
│   │   │   ├── base.py
│   │   │   ├── proxmox.py       # Proxmox VE REST (read-only token)
│   │   │   ├── mikrotik.py      # MikroTik RouterOS v7 REST (read-only)
│   │   │   └── mock.py          # Simulasi data
│   │   ├── engine/
│   │   │   ├── correlator.py    # Pembangun graf & korelasi
│   │   │   └── metrics.py       # Kalkulasi throughput & status link
│   │   └── api/
│   │       ├── routes.py        # REST: /api/topology, /api/layout, /api/layout/reset
│   │       └── websocket.py     # WS: /ws/topology
│   ├── config/
│   │   └── devices.example.yaml # Contoh konfigurasi perangkat MikroTik
│   ├── Dockerfile
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── Dockerfile
│   ├── package.json
│   ├── vite.config.ts
│   ├── tailwind.config.js
│   ├── tsconfig.json
│   ├── index.html
│   └── src/
│       ├── App.tsx
│       ├── main.tsx
│       ├── index.css
│       ├── lib/flow.ts          # Auto-layout Dagre
│       ├── lib/websocket.ts     # Hook WebSocket
│       ├── components/
│       │   ├── nodes/           # RouterNode, ProxmoxNode, BridgeNode, VMNode, LXCNode
│       │   ├── edges/TrafficEdge.tsx
│       │   ├── SidebarDetail.tsx
│       │   └── Toolbar.tsx
│       └── ...
├── docker-compose.yml
├── .env.example
└── README.md
```

## Endpoint API

| Metode | Path | Keterangan |
|--------|------|------------|
| GET | `/health` | Health check |
| GET | `/api/topology` | Snapshot topologi `{nodes, edges, updated_at}` |
| WS | `/ws/topology` | Pembaruan realtime setiap 3 detik |
| POST | `/api/layout` | Simpan koordinat `{node_id, x, y}` ke Redis |
| POST | `/api/layout/reset` | Hapus koordinat tersimpan & auto-layout ulang |

## Langkah menjalankan

### 1. Siapkan environment

```bash
cp backend/.env.example backend/.env
# Edit backend/.env jika ingin mengonfigurasi Proxmox/MikroTik asli.
# Secara default MOCK_MODE=true, aplikasi siap diuji segera.
```

### 2. Jalankan dengan Docker Compose

```bash
docker compose up -d --build
```

- Backend API: http://localhost:8000
- Frontend UI: http://localhost:3000
- Redis: localhost:6379

### 3. Matikan

```bash
docker compose down
```

## Mock/Simulation Mode

Saat `MOCK_MODE=true`, backend menghasilkan data simulasi realistis tanpa perlu kredensial perangkat asli:

- 2 router MikroTik (`Router Pusat`, `Router Cabang`)
- 1 host Proxmox (`pve-1`) dengan `vmbr0` dan VLAN 10/20/30
- 3 VM (`web-01`, `db-01`, `backup-01`) dan 3 LXC (`app-01`, `mon-01`, `dev-01`)
- Trafik fluktuatif dan status link berubah secara acak

Buka http://localhost:3000 untuk langsung melihat topologi.

## Menggunakan perangkat asli (opsional)

### Proxmox VE — buat API Token read-only (pveum)

Pada node Proxmox (shell/CLI):

```bash
# 1. Buat user read-only
pveum useradd netmap@pve -comment "NetMap realtime read-only"

# 2. Buat role hanya-monitor (read-only)
pveum roleadd NetMap-ReadOnly -mon 1 -allocate 0 -modify 0 -perm 0

# 3. Berikan akses ke seluruh path /
pveum aclmod / -user netmap@pve -role NetMap-ReadOnly

# 4. Buat API Token
pveum user token add netmap@pve netmap
```

Hasilnya akan mencetak `value` (token secret). Isi `backend/.env`:

```env
PROXMOX_HOST=https://<ip-proxmox>:8006
PROXMOX_TOKEN_ID=netmap@pve!netmap
PROXMOX_TOKEN_SECRET=<value-dari-langkah-4>
PROXMOX_VERIFY_SSL=false   # true jika menggunakan sertifikat SSL resmi
MOCK_MODE=false
```

### MikroTik RouterOS v7 — user read-only API

Pada WinBox/WebFig / terminal RouterOS:

```bash
# Aktifkan layanan REST API
/ip service enable rest

# Buat user read-only (policy: read, test)
/user add name=netmap password=<ganti> group=read group=policy group=test

# Atau menggunakan API Token (RouterOS v7):
/user/audit
```

Isi `backend/config/devices.yaml` (salin dari `devices.example.yaml`):

```yaml
mikrotik:
  - id: router-1
    name: "Router Pusat"
    host: 192.168.1.1
    port: 80
    username: netmap
    password: <ganti>
    verify_ssl: false
```

Matikan `MOCK_MODE=false` di `backend/.env` lalu restart:

```bash
docker compose up -d --build
```

## Keamanan & ketahanan

- Semua koneksi ke Proxmox dan MikroTik **strictly read-only** (hanya GET / monitoring).
- Jika sebuah perangkat timeout/unreachable saat polling, collector menandainya `offline` dan melanjutkan polling perangkat lain (tidak crash).
- Posisi node yang digeser user disimpan ke Redis (`/api/layout`) sehingga tidak berantakan saat auto-refresh.
- `POST /api/layout/reset` menghapus koordinat dan memicu auto-layout ulang.

## Teknologi

- Backend: Python 3.12, FastAPI, asyncio, WebSockets, httpx, proxmoxer, redis, pyyaml
- Frontend: React 18, TypeScript, Vite, Tailwind CSS, @xyflow/react, dagre, lucide-react
- Cache/State: Redis 7

## Lisensi

MIT