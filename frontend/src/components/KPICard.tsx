import React from 'react';
import { Activity, AlertCircle, CheckCircle, Wifi, Server, Layers } from 'lucide-react';

interface KPICardProps {
  label: string;
  value: string | number;
  sub?: string;
  icon: React.ReactNode;
  color: 'ok' | 'warn' | 'bad' | 'accent';
}

export function KPICard({ label, value, sub, icon, color }: KPICardProps) {
  const colorMap: Record<string, string> = {
    ok: 'text-noc-ok border-noc-ok/20 bg-noc-ok/5',
    warn: 'text-noc-warn border-noc-warn/20 bg-noc-warn/5',
    bad: 'text-noc-bad border-noc-bad/20 bg-noc-bad/5',
    accent: 'text-noc-accent border-noc-accent/20 bg-noc-accent/5',
  };

  return (
    <div className="glass-card rounded-xl p-4 border border-noc-border/50 noc-transition hover:border-noc-border/70">
      <div className="flex items-center justify-between mb-3">
        <div className={`w-8 h-8 rounded bg-noc-panel flex items-center justify-center ${colorMap[color]}`}>
          {icon}
        </div>
        <div className="ml-2">
          <p className="text-[10px] font-bold uppercase text-noc-muted">{label}</p>
          <p className="text-xl font-bold text-noc-text">{value}</p>
          {sub && <p className="text-[10px] text-noc-muted">{sub}</p>}
        </div>
      </div>
    </div>
  );
}

interface AlertItem {
  event: string;
  severity: string;
  device: string;
  message: string;
  timestamp: number;
}

interface AlertTickerProps {
  alerts: AlertItem[];
  muted: boolean;
}

const severityIcon = (severity: string) => {
  switch (severity) {
    case 'critical':
      return <AlertCircle className="w-3 h-3 text-noc-bad" />;
    case 'high':
    case 'warning':
      return <AlertCircle className="w-3 h-3 text-noc-warn" />;
    default:
      return <Activity className="w-3 h-3 text-noc-accent" />;
  }
};

const severityEmoji = (severity: string) => {
  switch (severity) {
    case 'critical':
      return '🚨';
    case 'high':
    case 'warning':
      return '⚠️';
    default:
      return 'ℹ️';
  }
};

const severityTextColor = (severity: string) => {
  switch (severity) {
    case 'critical':
      return 'text-noc-bad';
    case 'high':
    case 'warning':
      return 'text-noc-warn';
    default:
      return 'text-noc-accent';
  }
};

export function AlertTicker({ alerts, muted }: AlertTickerProps) {
  const visibleAlerts = alerts.slice(0, 6);

  if (muted || visibleAlerts.length === 0) return null;

  return (
    <div className="relative overflow-hidden h-8 border-b border-noc-border/30 bg-noc-panel/30 px-4 py-2 flex items-center gap-2 shrink-0">
      <div className="flex items-center gap-1.5 shrink-0">
        <AlertCircle className="w-3.5 h-3.5 text-noc-bad animate-pulse" />
        <span className="text-[10px] font-bold text-noc-muted uppercase tracking-wider">
          INCIDENT FEED
        </span>
      </div>
      <div className="flex items-center gap-1 animate-[marquee_12s_linear_infinite] min-w-full">
        {visibleAlerts.map((a, i) => (
          <span key={i} className="mx-2 text-xs flex items-center gap-1 whitespace-nowrap">
            {severityEmoji(a.severity)}
            <span className={`font-bold ${severityTextColor(a.severity)}`}>{a.device}</span>
            <span className="text-noc-muted">:</span>
            <span className="text-noc-text">{a.message}</span>
          </span>
        ))}
        <span className="mx-4 text-xs text-noc-muted font-bold uppercase tracking-wider">
          •
        </span>
        {visibleAlerts.map((a, i) => (
          <span key={`r-${i}`} className="mx-2 text-xs flex items-center gap-1 whitespace-nowrap">
            {severityEmoji(a.severity)}
            <span className={`font-bold ${severityTextColor(a.severity)}`}>{a.device}</span>
            <span className="text-noc-muted">:</span>
            <span className="text-noc-text">{a.message}</span>
          </span>
        ))}
      </div>
    </div>
  );
}

interface StatsRowProps {
  items: Array<{ label: string; value: string | number; color?: string }>;
}

export function StatsRow({ items }: StatsRowProps) {
  return (
    <div className="flex gap-4">
      {items.map((item, i) => (
        <div key={i} className="flex-1 glass-card rounded-xl p-3 border border-noc-border/50">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-[10px] font-bold uppercase text-noc-muted">{item.label}</p>
              <p className="text-sm font-bold text-noc-text">{item.value}</p>
            </div>
            <div className={`w-6 h-6 rounded bg-noc-panel flex items-center justify-center ${item.color === 'ok' ? 'text-noc-ok bg-noc-ok/5 border border-noc-ok/20' : item.color === 'warn' ? 'text-noc-warn bg-noc-warn/5 border border-noc-warn/20' : item.color === 'bad' ? 'text-noc-bad bg-noc-bad/5 border border-noc-bad/20' : 'text-noc-accent bg-noc-accent/5 border border-noc-accent/20'}`}>
              {item.label === 'Devices' ? <Server className="w-4 h-4" /> : item.label === 'Links' ? <Layers className="w-4 h-4" /> : item.label === 'Alerts' ? <AlertCircle className="w-4 h-4" /> : <Activity className="w-4 h-4" />}
            </div>
          </div>
        </div>
      ))}
    </div>
  );
}
