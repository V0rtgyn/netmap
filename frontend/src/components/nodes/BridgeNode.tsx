import React from 'react';
import type { Node } from '@xyflow/react';
import { Network, Link, Plus } from 'lucide-react';

interface BridgeNodeData {
  label: string;
  host: string;
  uplink: string;
  vlans?: number[];
  cidr?: string;
  source?: string;
}

export function BridgeNode({ data }: Node<BridgeNodeData>) {
  const vlans: number[] = data.vlans ?? [];
  return (
    <div className="w-56 p-4 rounded-xl border border-noc-border bg-noc-panel shadow-lg text-noc-text">
      <div className="flex items-start justify-between mb-2">
        <div className="flex items-center gap-2">
          <Network className="w-5 h-5 text-noc-muted" />
          <span className="font-semibold text-sm">{data.label || 'vmbr'}</span>
        </div>
      </div>

      <div className="space-y-2 text-xs">
        <div className="flex justify-between text-noc-muted">
          <span>Host</span>
          <span className="text-noc-text">{data.host || '-'}</span>
        </div>
        <div className="flex justify-between text-noc-muted">
          <span>Uplink</span>
          <span className="text-noc-text font-mono">{data.uplink || '-'}</span>
        </div>
        <div className="flex justify-between text-noc-muted">
          <span>CIDR</span>
          <span className="text-noc-text font-mono">{data.cidr || '-'}</span>
        </div>
      </div>

      <div className="mt-3">
        <div className="flex items-center gap-1 mb-1">
          <Plus className="w-3 h-3 text-noc-muted" />
          <span className="text-xs font-bold text-noc-text uppercase">VLAN Aktif</span>
        </div>
        <div className="flex flex-wrap gap-1.5">
          {vlans.length ? (
            vlans.map((v) => (
              <span key={v} className="px-2 py-0.5 rounded text-[10px] font-bold border border-noc-warn/40 bg-noc-warn/10 text-noc-warn">
                V{v}
              </span>
            ))
          ) : (
            <span className="text-[10px] text-noc-muted">Tanpa VLAN</span>
          )}
        </div>
      </div>
    </div>
  );
}
