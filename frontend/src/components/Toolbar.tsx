import React from 'react';
import { Layout, Lock, RefreshCw, Filter, Search, Wifi } from 'lucide-react';

interface ToolbarProps {
  connected: boolean;
  onAutoArrange: () => void;
  onForceRefresh: () => void;
  onToggleLock: () => void;
  lockLayout: boolean;
}

export function Toolbar({
  connected,
  onAutoArrange,
  onForceRefresh,
  onToggleLock,
  lockLayout,
}: ToolbarProps) {
  return (
    <div className="px-4 py-3 border-b border-noc-border bg-noc-bg/80 backdrop-blur flex items-center justify-between gap-3">
      <div className="flex items-center gap-3">
        <div className="flex items-center gap-2">
          <Wifi className="w-5 h-5 text-noc-warn" />
          <span className="font-bold text-noc-text text-sm">NetMap Realtime</span>
          <span className={`px-2 py-0.5 rounded text-[10px] ${connected ? 'text-noc-ok bg-noc-ok/10 border border-noc-ok/20' : 'text-noc-muted bg-noc-border border border-noc-border`}`}>
            {connected ? 'Live' : 'Reconnecting...'}
          </span>
        </div>
      </div>

      <div className="flex items-center gap-2">
        <button
          onClick={onAutoArrange}
          disabled={lockLayout}
          className={`flex items-center gap-2 px-3 py-2 rounded text-sm border transition ${
            lockLayout ? 'border-noc-border text-noc-muted opacity-50' : 'border-noc-warn bg-noc-warn/10 text-noc-warn hover:bg-noc-warn/20'
          }`}
          title={lockLayout ? 'Buka kunci tata letak terlebih dahulu' : 'Susun otomatis dengan Dagre'}
        >
          <Layout className="w-4 h-4" /> Auto Arrange
        </button>
        <button
          onClick={onForceRefresh}
          className="flex items-center gap-2 px-3 py-2 rounded text-sm border border-noc-warn bg-noc-warn/10 text-noc-warn hover:bg-noc-warn/20 transition"
        >
          <RefreshCw className="w-4 h-4" /> Force Refresh
        </button>
        <button
          onClick={onToggleLock}
          className={`p-2 rounded border transition ${
            lockLayout ? 'border-noc-warn text-noc-warn bg-noc-warn/20' : 'border-noc-border text-noc-muted hover:text-noc-text'
          }`}
          title={lockLayout ? 'Buka kunci tata letak' : 'Kunci tata letak'}
        >
          <Lock className="w-4 h-4" />
        </button>
      </div>
    </div>
  );
}
