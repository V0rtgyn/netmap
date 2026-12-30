import React, { useCallback, useState } from 'react';
import { apiGet, apiPost, apiDelete } from '../lib/api';
import { Server, Activity, Plus, Trash2, RefreshCw, ShieldAlert, Clock } from 'lucide-react';
import { KPICard } from './KPICard';

type AgentStatus = 'online' | 'offline';

interface EndpointAgent {
  id: string;
  hostname: string;
  os: string;
  os_version: string;
  ip: string;
  agent_version: string;
  last_heartbeat: number;
  status: AgentStatus;
  cve_count: number;
  critical_cve_count: number;
  high_cve_count: number;
  created_at: number;
}

interface ListEndpointsResponse {
  count: number;
  online: number;
  offline: number;
  total_cves: number;
  critical_cves: number;
  endpoints: EndpointAgent[];
}

interface CreateEndpointResponse {
  status: string;
  message?: string;
  endpoint?: EndpointAgent;
}

interface HeartbeatResponse {
  status: string;
  message?: string;
  endpoint?: EndpointAgent;
}

interface DeleteResponse {
  status: string;
  message?: string;
}

const statusConfig: Record<AgentStatus, { label: string; color: string; bg: string; border: string }> = {
  online: { label: 'ONLINE', color: 'text-noc-ok', bg: 'bg-noc-ok/10', border: 'border-noc-ok/20' },
  offline: { label: 'OFFLINE', color: 'text-noc-bad', bg: 'bg-noc-bad/10', border: 'border-noc-bad/20' },
};

const osIcon = (os: string) => {
  const o = os.toLowerCase();
  if (o.includes('linux')) return <Activity className="w-4 h-4 text-noc-accent" />;
  if (o.includes('windows')) return <Server className="w-4 h-4 text-noc-bad" />;
  if (o.includes('mac')) return <Activity className="w-4 h-4 text-noc-warn" />;
  return <Activity className="w-4 h-4 text-noc-muted" />;
};

const formatTime = (ts: number | null) => {
  if (!ts) return '-';
  return new Date(ts * 1000).toLocaleTimeString('id-ID', {
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  });
};

export function EndpointAgents() {
  const [endpoints, setEndpoints] = useState<EndpointAgent[]>([]);
  const [loading, setLoading] = useState<boolean>(false);
  const [newHostname, setNewHostname] = useState<string>('');
  const [newOs, setNewOs] = useState<string>('linux');
  const [newOsVersion, setNewOsVersion] = useState<string>('');
  const [newIp, setNewIp] = useState<string>('');

  const fetchEndpoints = useCallback(async () => {
    setLoading(true);
    try {
      const res = await apiGet('/api/endpoints');
      const data = (await res.json()) as ListEndpointsResponse;
      setEndpoints(data.endpoints ?? []);
    } catch (exc: unknown) {
      const err = exc as Error;
      console.warn('Gagal muat endpoint:', err.message ?? 'Gagal memuat endpoint');
    } finally {
      setLoading(false);
    }
  }, []);

  const handleAddEndpoint = useCallback(async () => {
    const hostname = newHostname.trim();
    if (!hostname) return;
    try {
      const res = await apiPost('/api/endpoints', {
        hostname,
        os: newOs,
        os_version: newOsVersion,
        ip: newIp,
        agent_version: '1.0.0',
      });
      const data = (await res.json()) as CreateEndpointResponse;
      if (data.status === 'ok' && data.endpoint) {
        setNewHostname('');
        setNewOs('linux');
        setNewOsVersion('');
        setNewIp('');
        await fetchEndpoints();
      } else {
        console.warn('Gagal tambah endpoint:', data.message);
      }
    } catch (exc: unknown) {
      const err = exc as Error;
      console.warn('Gagal tambah endpoint:', err.message ?? 'Gagal menambah endpoint');
    }
  }, [newHostname, newOs, newOsVersion, newIp, fetchEndpoints]);

  const handleHeartbeat = useCallback(async (id: string) => {
    try {
      const res = await apiPost(`/api/endpoints/${id}/heartbeat`);
      const data = (await res.json()) as HeartbeatResponse;
      if (data.status === 'ok') {
        await fetchEndpoints();
      } else {
        console.warn('Gagal heartbeat:', data.message);
      }
    } catch (exc: unknown) {
      const err = exc as Error;
      console.warn('Gagal heartbeat:', err.message ?? 'Gagal mengirim heartbeat');
    }
  }, [fetchEndpoints]);

  const handleDeleteEndpoint = useCallback(async (id: string) => {
    if (!window.confirm('Hapus endpoint ini?')) return;
    try {
      const res = await apiDelete(`/api/endpoints/${id}`);
      const data = (await res.json()) as DeleteResponse;
      if (data.status === 'ok') {
        await fetchEndpoints();
      } else {
        console.warn('Gagal hapus endpoint:', data.message);
      }
    } catch (exc: unknown) {
      const err = exc as Error;
      console.warn('Gagal hapus endpoint:', err.message ?? 'Gagal menghapus endpoint');
    }
  }, [fetchEndpoints]);

  const onlineCount = endpoints.filter((e) => e.status === 'online').length;
  const offlineCount = endpoints.filter((e) => e.status === 'offline').length;
  const totalCves = endpoints.reduce((sum, e) => sum + e.cve_count, 0);
  const criticalCves = endpoints.reduce((sum, e) => sum + e.critical_cve_count, 0);

  return (
    <div className="flex-1 p-6 bg-noc-bg/20 overflow-y-auto">
      <div className="flex flex-col lg:flex-row lg:items-start justify-between gap-6 mb-6">
        <div>
          <h2 className="text-sm font-bold text-noc-text mb-1">Endpoint Agents</h2>
          <p className="text-xs text-noc-muted">
            Pendaftaran agent Multi-OS dan audit CVE per endpoint.
          </p>
        </div>
        <div className="flex gap-2">
          <button
            onClick={fetchEndpoints}
            disabled={loading}
            className="bg-noc-panel border border-noc-border rounded px-4 py-2 text-xs font-bold text-noc-text disabled:opacity-50 hover:bg-noc-bg/50 flex items-center gap-2"
          >
            <RefreshCw className="w-3 h-3" /> Segarkan
          </button>
        </div>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-5 gap-3 mb-6">
        <KPICard label="Total Agent" value={endpoints.length} icon={<Server className="w-4 h-4" />} color="accent" />
        <KPICard label="Online" value={onlineCount} icon={<Activity className="w-4 h-4" />} color="ok" />
        <KPICard label="Offline" value={offlineCount} icon={<ShieldAlert className="w-4 h-4" />} color="bad" />
        <KPICard label="Total CVE" value={totalCves} icon={<ShieldAlert className="w-4 h-4" />} color="warn" />
        <KPICard label="CVE Critical" value={criticalCves} icon={<ShieldAlert className="w-4 h-4" />} color="bad" />
      </div>

      <div className="bg-noc-panel border border-noc-border rounded-lg p-4 mb-6">
        <h3 className="text-xs font-bold text-noc-text mb-3">Daftarkan Endpoint Agent Baru</h3>
        <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
          <div className="flex flex-col gap-1">
            <label className="text-[10px] font-bold text-noc-muted uppercase">Hostname</label>
            <input
              value={newHostname}
              onChange={(e) => setNewHostname(e.target.value)}
              placeholder="web-01"
              className="bg-noc-bg border border-noc-border rounded px-3 py-2 text-xs text-noc-text focus:border-noc-accent focus:outline-none"
            />
          </div>
          <div className="flex flex-col gap-1">
            <label className="text-[10px] font-bold text-noc-muted uppercase">OS</label>
            <select
              value={newOs}
              onChange={(e) => setNewOs(e.target.value)}
              className="bg-noc-bg border border-noc-border rounded px-3 py-2 text-xs text-noc-text focus:border-noc-accent focus:outline-none"
            >
              <option value="linux">Linux</option>
              <option value="windows">Windows</option>
              <option value="macos">macOS</option>
              <option value="unix">Unix</option>
              <option value="other">Lainnya</option>
            </select>
          </div>
          <div className="flex flex-col gap-1">
            <label className="text-[10px] font-bold text-noc-muted uppercase">Versi OS</label>
            <input
              value={newOsVersion}
              onChange={(e) => setNewOsVersion(e.target.value)}
              placeholder="Ubuntu 22.04"
              className="bg-noc-bg border border-noc-border rounded px-3 py-2 text-xs text-noc-text focus:border-noc-accent focus:outline-none"
            />
          </div>
          <div className="flex flex-col gap-1">
            <label className="text-[10px] font-bold text-noc-muted uppercase">IP Address</label>
            <input
              value={newIp}
              onChange={(e) => setNewIp(e.target.value)}
              placeholder="192.168.10.10"
              className="bg-noc-bg border border-noc-border rounded px-3 py-2 text-xs text-noc-text focus:border-noc-accent focus:outline-none"
            />
          </div>
          <div className="flex items-end">
            <button
              onClick={handleAddEndpoint}
              disabled={loading || !newHostname.trim()}
              className="w-full bg-noc-accent hover:bg-noc-accent/90 text-noc-text text-xs font-bold px-4 py-2 rounded transition-colors disabled:opacity-50"
            >
              <Plus className="w-3 h-3 mr-2" /> Daftarkan
            </button>
          </div>
        </div>
      </div>

      <div className="bg-noc-panel border border-noc-border rounded-lg overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-[11px]">
            <thead>
              <tr className="bg-noc-bg/30 border-b border-noc-border">
                <th className="px-4 py-2 font-bold text-noc-muted uppercase">Hostname</th>
                <th className="px-4 py-2 font-bold text-noc-muted uppercase">OS</th>
                <th className="px-4 py-2 font-bold text-noc-muted uppercase">IP</th>
                <th className="px-4 py-2 font-bold text-noc-muted uppercase text-center">Status</th>
                <th className="px-4 py-2 font-bold text-noc-muted uppercase text-center">Terakhir Detak Jantung</th>
                <th className="px-4 py-2 font-bold text-noc-muted uppercase text-center">CVE</th>
                <th className="px-4 py-2 font-bold text-noc-muted uppercase text-center">Critical</th>
                <th className="px-4 py-2 font-bold text-noc-muted uppercase text-center">Aksi</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-noc-border/30">
              {endpoints.length === 0 ? (
                <tr>
                  <td colSpan={8} className="px-4 py-8 text-center text-noc-muted">
                    Belum ada endpoint agent yang terdaftar.
                  </td>
                </tr>
              ) : (
                endpoints.map((e) => {
                  const cfg = statusConfig[e.status];
                  return (
                    <tr key={e.id} className="hover:bg-noc-bg/20 transition-colors">
                      <td className="px-4 py-3 text-noc-text">
                        <div className="flex items-center gap-2">
                          <div className="w-6 h-6 rounded bg-noc-panel flex items-center justify-center border border-noc-border/50">
                            {osIcon(e.os)}
                          </div>
                          <div>
                            <div className="font-medium text-noc-text">{e.hostname}</div>
                            <div className="text-[9px] text-noc-muted font-mono">{e.ip}</div>
                          </div>
                        </div>
                      </td>
                      <td className="px-4 py-3 text-noc-text truncate max-w-xs" title={`${e.os} ${e.os_version}`}>
                        {e.os}
                      </td>
                      <td className="px-4 py-3 font-mono text-noc-text">{e.ip || '-'}</td>
                      <td className="px-4 py-3 text-center">
                        <span className={`px-2 py-0.5 rounded text-xs font-bold ${cfg.color} ${cfg.bg} ${cfg.border}`}>
                          {cfg.label}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-center text-noc-muted">{formatTime(e.last_heartbeat)}</td>
                      <td className="px-4 py-3 text-center text-noc-text">{e.cve_count}</td>
                      <td className="px-4 py-3 text-center">
                        <span className={`text-xs font-bold ${e.critical_cve_count > 0 ? 'text-noc-bad' : 'text-noc-muted'}`}>
                          {e.critical_cve_count}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-center">
                        <div className="flex gap-1 justify-center">
                          <button
                            onClick={(ev) => {
                              ev.stopPropagation();
                              handleHeartbeat(e.id);
                            }}
                            className="p-1 text-noc-muted hover:text-noc-accent"
                            title="Heartbeat"
                          >
                            <Clock className="w-3 h-3" />
                          </button>
                          <button
                            onClick={(ev) => {
                              ev.stopPropagation();
                              handleDeleteEndpoint(e.id);
                            }}
                            className="p-1 text-noc-muted hover:text-noc-bad"
                            title="Hapus"
                          >
                            <Trash2 className="w-3 h-3" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
