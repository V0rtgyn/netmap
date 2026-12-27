import React from 'react';
import type { Node } from '@xyflow/react';
import { Monitor, Server, Cpu, Memory, Maximize2 } from 'lucide-react';

interface ProxmoxNodeData {
  label: string;
  ip: string;
  cpu: number;
  ram_percent: number;
  ram_used: number;
  ram_total: number;
  status: string;
  vms_count?: number;
  lxc_count?: number;
  source?: string;
}

function bar(pct: number, color: string) {
  return (
    <div className="w-full h-1.5 bg-noc-bg rounded overflow-hidden">
      <div
        className={`h-full ${color} transition-all duration-500`}
        style={{ width: `${Math.max(pct, 0)}%` }}
      />
    </div>
  );
}

export function ProxmoxNode({ data }: Node<ProxmoxNodeData>) {
  const status = (data.status || 'offline').toLowerCase();
  const isOnline = status === 'online';
  const dotColor = isOnline ? 'bg-noc-ok' : 'bg-noc-muted';
  const usedGB = ((data.ram_used || 0) / 1024 ** 3).toFixed(1);
  const totalGB = ((data.ram_total || 0) / 1024 ** 3).toFixed(1);

  return (
    <div className="w-60 p-4 rounded-xl border border-noc-border bg-noc-panel shadow-lg text-noc-text">
      <div className="flex items-start justify-between mb-2">
        <div className="flex items-center gap-2">
          <Monitor className="w-5 h-5 text-noc-muted" />
          <span className="font-semibold text-sm">{data.label || 'Proxmox Host'}</span>
        </div>
        <div className="flex items-center gap-1.5">
          <span className={`w-2 h-2 rounded-full ${dotColor}`} />
          <span className={`text-[10px] font-bold uppercase tracking-wider ${isOnline ? 'text-noc-ok' : 'text-noc-muted'}`}>
            {isOnline ? 'online' : 'offline'}
          </span>
        </div>
      </div>

      <div className="space-y-3 text-xs">
        <div>
          <div className="flex justify-between mb-1">
            <span className="text-noc-muted">CPU</span>
            <span className="text-noc-text">{data.cpu ?? 0}%</span>
          </div>
          {bar(data.cpu ?? 0, 'bg-noc-warn')}
        </div>
        <div>
          <div className="flex justify-between mb-1">
            <span className="text-noc-muted">RAM</span>
            <span className="text-noc-text">{data.ram_percent ?? 0}%</span>
          </div>
          {bar(data.ram_percent ?? 0, 'bg-noc-ok')}
          <div className="flex justify-between text-[10px] text-noc-muted mt-1">
            <span>{usedGB} / {totalGB} GB</span>
          </div>
        </div>
        <div className="grid grid-cols-2 gap-2 text-center p-1.5 bg-noc-bg/30 rounded">
          <div>
            <div className="text-[10px] text-noc-muted">VM</div>
            <div className="text-xs font-bold">{data.vms_count ?? 0}</div>
          </div>
          <div>
            <div className="text-[10px] text-noc-muted">LXC</div>
            <div className="text-xs font-bold">{data.lxc_count ?? 0}</div>
          </div>
        </div>
      </div>

      <div className="mt-3 flex items-center gap-1 text-[10px] text-noc-muted border-t border-noc-border/50 pt-2">
        <Server className="w-3 h-3" />
        <span>Proxmox VE • API Token read-only</span>
      </div>
    </div>
  );
}
