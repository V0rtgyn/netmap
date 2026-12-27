import React from 'react';
import type { Node } from '@xyflow/react';
import { Server, Circle, Wifi, Barcode } from 'lucide-react';

interface VMNodeData {
  label: string;
  vmid: string;
  ip: string;
  mac: string;
  status: string;
  host: string;
  net?: Array<{ interface: string; config: string }>;
  source?: string;
}

export function VMNode({ data, selected }: Node<VMNodeData>) {
  const status = (data.status || 'unknown').toLowerCase();
  const isRunning = status === 'running';
  const dotColor = isRunning ? 'bg-noc-ok' : 'bg-noc-bad';
  const borderColor = selected ? 'border-noc-warn' : 'border-noc-border';

  // Ekstrak VLAN dari config net
  const vlanMatch = data.net?.[0]?.config.match(/tag=(\d+)/);
  const vlan = vlanMatch ? vlanMatch[1] : null;

  return (
    <div
      className={`w-52 p-3.5 rounded-xl border ${borderColor} bg-noc-panel shadow-lg text-noc-text border`}
      style={{ boxShadow: selected ? '0 0 0 3px rgba(234,179,8,0.25)' : undefined }}
    >
      <div className="flex items-start justify-between mb-2">
        <div className="flex items-center gap-2">
          <Server className="w-4 h-4 text-noc-muted" />
          <span className="font-semibold text-sm">{data.label || 'VM'}</span>
          <span className="px-1.5 py-0 rounded text-[10px] font-bold border border-noc-warn/40 bg-noc-warn/10 text-noc-warn">
            VM
          </span>
        </div>
        <div className="flex items-center gap-1.5">
          <span className={`w-2 h-2 rounded-full ${dotColor}`} />
          <span className={`text-[10px] font-bold uppercase tracking-wider ${isRunning ? 'text-noc-ok' : 'text-noc-bad'}`}>
            {isRunning ? 'running' : 'stopped'}
          </span>
        </div>
      </div>

      <div className="space-y-1.5 text-xs">
        <div className="flex items-center gap-2 text-noc-muted">
          <Wifi className="w-3 h-3" />
          <span className="font-mono">{data.vmid || '-'}</span>
        </div>
        <div className="flex items-center gap-2 text-noc-muted">
          <span className="font-mono">{data.ip || '-'}</span>
          {vlan && (
            <span className="px-1 py-0 rounded text-[10px] font-bold border border-noc-warn/40 bg-noc-warn/10 text-noc-warn">
              V{vlan}
            </span>
          )}
        </div>
        <div className="flex items-center gap-2 text-noc-muted">
          <Barcode className="w-3 h-3 opacity-60" />
          <span className="text-[10px] font-mono truncate">{data.mac || '-'}</span>
        </div>
      </div>
    </div>
  );
}
