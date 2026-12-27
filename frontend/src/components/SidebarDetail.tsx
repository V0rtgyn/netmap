import React from 'react';
import type { Node, Edge } from '@xyflow/react';
import { X, ChevronRight, Info, Activity, Network, Mac, Server, Layers } from 'lucide-react';

interface SidebarDetailProps {
  node: Node | null;
  edge: Edge | null;
  onClose: () => void;
}

export function SidebarDetail({ node, edge, onClose }: SidebarDetailProps) {
  const target = node ?? edge;
  if (!target) return null;

  return (
    <div className="fixed inset-0 z-50 flex">
      {/* Backdrop */}
      <div className="absolute inset-0 bg-black/60 backdrop-blur-sm" onClick={onClose} />

      {/* Drawer */}
      <div className="absolute right-0 top-0 bottom-0 w-full max-w-md bg-noc-panel border-l border-noc-border shadow-2xl flex flex-col z-50 transform transition-transform duration-300">
        <div className="px-5 py-4 border-b border-noc-border flex items-center justify-between">
          <h2 className="text-sm font-bold text-noc-text flex items-center gap-2">
            <Info className="w-4 h-4 text-noc-warn" />
            Detail {target.type === 'edge' ? 'Koneksi' : 'Node'}
          </h2>
          <button onClick={onClose} className="p-1.5 hover:bg-noc-bg/50 rounded text-noc-muted hover:text-noc-text">
            <X className="w-5 h-5" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-5 space-y-4">
          {target.type === 'edge' ? (
            <EdgeDetail edge={target as Edge} />
          ) : (
            <NodeDetail node={target as Node} />
          )}
        </div>

        <div className="px-5 py-3 border-t border-noc-border">
          <button
            onClick={onClose}
            className="w-full py-2 rounded border border-noc-warn bg-noc-warn/10 text-noc-warn font-medium hover:bg-noc-warn/20 transition"
          >
            Tutup detail
          </button>
        </div>
      </div>
    </div>
  );
}

function NodeDetail(node: Node) {
  const d: Record<string, unknown> = node.data || {};
  const rows: Array<{ label: string; value: React.ReactNode }> = [
    { label: 'ID', value: <span className="text-[10px] font-mono text-noc-muted">{node.id}</span> },
    { label: 'Tipe', value: <span className="text-[10px] uppercase font-bold text-noc-muted">{node.type}</span> },
    { label: 'Nama', value: <span className="font-medium">{d.label || '-'}</span> },
  ];

  if (d.ip) rows.push({ label: 'IP Address', value: <span className="font-mono">{d.ip}</span> });
  if (d.mac) rows.push({ label: 'MAC Address', value: <span className="font-mono text-[10px]">{d.mac}</span> });
  if (d.model) rows.push({ label: 'Model', value: <span>{d.model}</span> });
  if (d.cpu !== undefined) rows.push({ label: 'CPU', value: <span>{d.cpu}%</span> });
  if (d.ram_percent !== undefined) rows.push({ label: 'RAM', value: <span>{d.ram_percent}%</span> });
  if (d.vmid) rows.push({ label: 'VMID / CTID', value: <span className="font-mono">{d.vmid}</span> });
  if (d.host) rows.push({ label: 'Host Proxmox', value: <span>{d.host}</span> });
  if (d.status) rows.push({ label: 'Status', value: <span className={`font-bold ${d.status === 'running' || d.status === 'online' ? 'text-noc-ok' : 'text-noc-bad'}`}>{d.status}</span> });
  if (d.uplink) rows.push({ label: 'Uplink', value: <span className="font-mono">{d.uplink}</span> });

  if (d.vlans && Array.isArray(d.vlans) && d.vlans.length) {
    rows.push({
      label: 'VLAN Aktif',
      value: (
        <div className="flex flex-wrap gap-1.5">
          {(d.vlans as number[]).map((v) => (
            <span key={v} className="px-2 py-0.5 rounded text-[10px] font-bold border border-noc-warn/40 bg-noc-warn/10 text-noc-warn">
              V{v}
            </span>
          ))}
        </div>
      ),
    });
  }

  if (d.net && Array.isArray(d.net) && d.net.length) {
    rows.push({
      label: 'Interface',
      value: (
        <ul className="text-[10px] space-y-1 text-noc-muted">
          {(d.net as Array<{ interface: string; config: string }>).map((n, i) => (
            <li key={i} className="flex justify-between">
              <span className="font-mono">{n.interface}</span>
              <span className="truncate max-w-[140px]">{n.config}</span>
            </li>
          ))}
        </ul>
      ),
    });
  }

  return (
    <div className="space-y-3">
      <div className="grid grid-cols-2 gap-3">
        {rows.map((r, i) => (
          <div key={i} className="bg-noc-bg/20 rounded p-3 border border-noc-border/50">
            <div className="text-[10px] uppercase font-bold text-noc-muted mb-1">{r.label}</div>
            <div className="text-sm">{r.value}</div>
          </div>
        ))}
      </div>

      <div className="border-t border-noc-border/50 pt-3">
        <div className="flex items-center gap-2 mb-2">
          <Activity className="w-4 h-4 text-noc-muted" />
          <span className="text-xs font-bold text-noc-text uppercase">Mini Trafik (simulasi)</span>
        </div>
        <div className="h-24 bg-noc-bg rounded border border-noc-border/50 flex items-end gap-1 px-2">
          {[30, 70, 45, 90, 60, 120, 80, 150, 110, 200, 160, 95].map((v, i) => (
            <div key={i} className="w-full bg-noc-warn/30 rounded-t-sm" style={{ height: `${v}%` }} />
          ))}
        </div>
        <div className="flex justify-between text-[10px] text-noc-muted mt-1">
          <span>-5 menit</span>
          <span>Sekarang</span>
        </div>
      </div>
    </div>
  );
}

function EdgeDetail(edge: Edge) {
  const d: Record<string, unknown> = edge.data || {};
  const fmt = (v: number) => (v >= 1000 ? `${(v / 1000).toFixed(1)} Gbps` : `${v.toFixed(1)} Mbps`);
  const rx = d.rx_mbps ?? 0;
  const tx = d.tx_mbps ?? 0;

  return (
    <div className="space-y-3">
      <div className="grid grid-cols-2 gap-3">
        <div className="bg-noc-bg/20 rounded p-3 border border-noc-border/50">
          <div className="text-[10px] uppercase font-bold text-noc-muted mb-1">Sumber</div>
          <div className="text-sm font-mono">{edge.source}</div>
        </div>
        <div className="bg-noc-bg/20 rounded p-3 border border-noc-border/50">
          <div className="text-[10px] uppercase font-bold text-noc-muted mb-1">Tujuan</div>
          <div className="text-sm font-mono">{edge.target}</div>
        </div>
        <div className="bg-noc-bg/20 rounded p-3 border border-noc-border/50">
          <div className="text-[10px] uppercase font-bold text-noc-muted mb-1">Status</div>
          <div className={`text-sm font-bold ${d.link_status === 'down' ? 'text-noc-bad' : d.link_status === 'degraded' ? 'text-noc-warn' : 'text-noc-ok'}`}>
            {d.link_status || 'up'}
          </div>
        </div>
        <div className="bg-noc-bg/20 rounded p-3 border border-noc-border/50">
          <div className="text-[10px] uppercase font-bold text-noc-muted mb-1">Utilisasi</div>
          <div className="text-sm font-mono">{d.utilization_percent ?? 0}%</div>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3">
        <div className="bg-noc-bg/20 rounded p-3 border border-noc-border/50">
          <div className="text-[10px] uppercase font-bold text-noc-muted mb-1">↓ Download</div>
          <div className="text-sm font-mono text-noc-ok">{fmt(rx)}</div>
        </div>
        <div className="bg-noc-bg/20 rounded p-3 border border-noc-border/50">
          <div className="text-[10px] uppercase font-bold text-noc-muted mb-1">↑ Upload</div>
          <div className="text-sm font-mono text-noc-warn">{fmt(tx)}</div>
        </div>
      </div>

      {d.source_port && (
        <div className="bg-noc-bg/20 rounded p-3 border border-noc-border/50">
          <div className="text-[10px] uppercase font-bold text-noc-muted mb-1">Port Sumber</div>
          <div className="text-sm font-mono">{d.source_port}</div>
        </div>
      )}
      {d.target_port && (
        <div className="bg-noc-bg/20 rounded p-3 border border-noc-border/50">
          <div className="text-[10px] uppercase font-bold text-noc-muted mb-1">Port Tujuan</div>
          <div className="text-sm font-mono">{d.target_port}</div>
        </div>
      )}
    </div>
  );
}
