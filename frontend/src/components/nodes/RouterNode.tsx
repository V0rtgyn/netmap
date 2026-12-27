import React from 'react';
import type { Node } from '@xyflow/react';
import { Wifi, RouterIcon, Activity, Minimize2, Maximize2 } from 'lucide-react';

interface RouterNodeData {
  label: string;
  ip: string;
  model: string;
  status: string;
  interface_count?: number;
  source?: string;
}

export function RouterNode({ data, selected }: Node<RouterNodeData>) {
  const status = (data.status || 'offline').toLowerCase();
  const isOnline = status === 'online' || status === 'up';
  const dotColor = isOnline ? 'bg-noc-ok' : 'bg-noc-muted';
  const borderColor = selected ? 'border-noc-warn' : 'border-noc-border';

  return (
    <div className={`w-60 p-4 rounded-xl border ${borderColor} bg-noc-panel shadow-lg text-noc-text border`}>
      <div className="flex items-start justify-between mb-3">
        <div className="flex items-center gap-2">
          <RouterIcon className="w-5 h-5 text-noc-muted" />
          <span className="font-semibold text-sm">{data.label || 'Router'}</span>
        </div>
        <div className="flex items-center gap-1.5">
          <span className={`w-2 h-2 rounded-full animate-pulse ${dotColor}`} />
          <span className={`text-[10px] font-bold uppercase tracking-wider ${isOnline ? 'text-noc-ok' : 'text-noc-muted'}`}>
            {isOnline ? 'online' : 'offline'}
          </span>
        </div>
      </div>

      <div className="space-y-2 text-xs">
        <div className="flex justify-between text-noc-muted">
          <span className="text-noc-muted">IP Manajemen</span>
          <span className="text-noc-text font-mono">{data.ip || '-'}</span>
        </div>
        <div className="flex justify-between text-noc-muted">
          <span className="text-noc-muted">Model</span>
          <span className="text-noc-text">{data.model || 'RouterOS'}</span>
        </div>
        <div className="flex justify-between text-noc-muted">
          <span className="text-noc-muted">Interface</span>
          <span className="text-noc-text">{data.interface_count ?? '-'}</span>
        </div>
      </div>

      <div className="mt-4 flex items-center gap-2 text-[10px] text-noc-muted border-t border-noc-border/50 pt-2">
        <Activity className="w-3 h-3" />
        <span>RouterOS v7 • Read-only</span>
      </div>
    </div>
  );
}
