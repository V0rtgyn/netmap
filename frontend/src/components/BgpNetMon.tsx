import React, { useCallback, useState } from 'react';
import { apiGet, apiPost, apiDelete } from '../lib/api';
import { Network, Globe, Plus, Trash2, RefreshCw } from 'lucide-react';
import { KPICard } from './KPICard';

type BgpState = 'Established' | 'Idle' | 'Active' | 'Connect' | 'OpenSent' | 'OpenConfirm';

interface BgpSession {
  id: string;
  name: string;
  peer_ip: string;
  local_ip: string;
  local_asn: number;
  peer_asn: number;
  state: BgpState;
  uptime_sec: number;
  received_routes: number;
  advertised_routes: number;
  prefix_received: number;
  prefix_advertised: number;
  flap_count: number;
  last_event: number;
  created_at: number;
}

interface ListBgpSessionsResponse {
  count: number;
  sessions: BgpSession[];
}

interface CreateBgpSessionResponse {
  status: string;
  message?: string;
  session?: BgpSession;
}

interface DeleteBgpSessionResponse {
  status: string;
  message?: string;
}

const stateConfig: Record<BgpState, { label: string; color: string; bg: string; border: string }> = {
  Established: { label: 'ESTABLISHED', color: 'text-noc-ok', bg: 'bg-noc-ok/10', border: 'border-noc-ok/20' },
  Idle: { label: 'IDLE', color: 'text-noc-bad', bg: 'bg-noc-bad/10', border: 'border-noc-bad/20' },
  Active: { label: 'ACTIVE', color: 'text-noc-bad', bg: 'bg-noc-bad/10', border: 'border-noc-bad/20' },
  Connect: { label: 'CONNECT', color: 'text-noc-warn', bg: 'bg-noc-warn/10', border: 'border-noc-warn/20' },
  OpenSent: { label: 'OPEN SENT', color: 'text-noc-warn', bg: 'bg-noc-warn/10', border: 'border-noc-warn/20' },
  OpenConfirm: { label: 'OPEN CONFIRM', color: 'text-noc-warn', bg: 'bg-noc-warn/10', border: 'border-noc-warn/20' },
};

export function BgpNetMon() {
  const [sessions, setSessions] = useState<BgpSession[]>([]);
  const [loading, setLoading] = useState<boolean>(false);
  const [newName, setNewName] = useState<string>('');
  const [newPeerIp, setNewPeerIp] = useState<string>('');
  const [newLocalIp, setNewLocalIp] = useState<string>('');
  const [newLocalAsn, setNewLocalAsn] = useState<string>('65001');
  const [newPeerAsn, setNewPeerAsn] = useState<string>('65002');

  const fetchSessions = useCallback(async () => {
    setLoading(true);
    try {
      const res = await apiGet('/api/bgp/sessions');
      const data = (await res.json()) as ListBgpSessionsResponse;
      setSessions(data.sessions ?? []);
    } catch (exc: unknown) {
      const err = exc as Error;
      console.warn('Gagal muat sesi BGP:', err.message ?? 'Gagal memuat sesi BGP');
    } finally {
      setLoading(false);
    }
  }, []);

  const handleAddSession = useCallback(async () => {
    try {
      const res = await apiPost('/api/bgp/sessions', {
        name: newName.trim() || newPeerIp,
        peer_ip: newPeerIp.trim(),
        local_ip: newLocalIp.trim(),
        local_asn: parseInt(newLocalAsn, 10) || 65001,
        peer_asn: parseInt(newPeerAsn, 10) || 65002,
      });
      const data = (await res.json()) as CreateBgpSessionResponse;
      if (data.status === 'ok' && data.session) {
        setNewName('');
        setNewPeerIp('');
        setNewLocalIp('');
        setNewLocalAsn('65001');
        setNewPeerAsn('65002');
        await fetchSessions();
      } else {
        console.warn('Gagal tambah sesi BGP:', data.message);
      }
    } catch (exc: unknown) {
      const err = exc as Error;
      console.warn('Gagal tambah sesi BGP:', err.message ?? 'Gagal menambah sesi BGP');
    }
  }, [newName, newPeerIp, newLocalIp, newLocalAsn, newPeerAsn, fetchSessions]);

  const handleDeleteSession = useCallback(async (id: string) => {
    if (!window.confirm('Hapus sesi BGP ini?')) return;
    try {
      const res = await apiDelete(`/api/bgp/sessions/${id}`);
      const data = (await res.json()) as DeleteBgpSessionResponse;
      if (data.status === 'ok') {
        await fetchSessions();
      } else {
        console.warn('Gagal hapus sesi BGP:', data.message);
      }
    } catch (exc: unknown) {
      const err = exc as Error;
      console.warn('Gagal hapus sesi BGP:', err.message ?? 'Gagal menghapus sesi BGP');
    }
  }, [fetchSessions]);

  const countByState = (state: BgpState) => sessions.filter((s) => s.state === state).length;
  const totalRoutes = sessions.reduce((sum, s) => sum + s.prefix_received + s.prefix_advertised, 0);
  const formattedUptime = (sec: number) => {
    const d = Math.floor(sec / 86400);
    const h = Math.floor((sec % 86400) / 3600);
    const m = Math.floor((sec % 3600) / 60);
    return d > 0 ? `${d}d ${h}h ${m}m` : h > 0 ? `${h}h ${m}m` : `${m}m`;
  };

  return (
    <div className="flex-1 p-6 bg-noc-bg/20 overflow-y-auto">
      <div className="flex flex-col lg:flex-row lg:items-start justify-between gap-6 mb-6">
        <div>
          <h2 className="text-sm font-bold text-noc-text mb-1">BGP NetMon</h2>
          <p className="text-xs text-noc-muted">
            Pemantauan sesi BGP: status neighbord, prefix diterima/dikirimkan, dan flap.
          </p>
        </div>
        <div className="flex gap-2">
          <button
            onClick={fetchSessions}
            disabled={loading}
            className="bg-noc-panel border border-noc-border rounded px-4 py-2 text-xs font-bold text-noc-text disabled:opacity-50 hover:bg-noc-bg/50 flex items-center gap-2"
          >
            <RefreshCw className="w-3 h-3" /> Segarkan
          </button>
        </div>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-6">
        <KPICard label="Total Sesi" value={sessions.length} icon={<Network className="w-4 h-4" />} color="accent" />
        <KPICard label="Established" value={countByState('Established')} icon={<span className="w-4 h-4 text-noc-ok">⬤</span>} color="ok" />
        <KPICard label="Down/Idle" value={countByState('Idle') + countByState('Active')} icon={<span className="w-4 h-4 text-noc-bad">⬤</span>} color="bad" />
        <KPICard label="Prefix Total" value={totalRoutes} icon={<Globe className="w-4 h-4" />} color="warn" />
      </div>

      <div className="bg-noc-panel border border-noc-border rounded-lg p-4 mb-6">
        <h3 className="text-xs font-bold text-noc-text mb-3">Tambah Sesi BGP Baru</h3>
        <div className="grid grid-cols-2 md:grid-cols-6 gap-3">
          <div className="flex flex-col gap-1">
            <label className="text-[10px] font-bold text-noc-muted uppercase">Nama</label>
            <input
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              placeholder="Nama sesi"
              className="bg-noc-bg border border-noc-border rounded px-3 py-2 text-xs text-noc-text focus:border-noc-accent focus:outline-none"
            />
          </div>
          <div className="flex flex-col gap-1">
            <label className="text-[10px] font-bold text-noc-muted uppercase">Peer IP</label>
            <input
              value={newPeerIp}
              onChange={(e) => setNewPeerIp(e.target.value)}
              placeholder="203.0.113.1"
              className="bg-noc-bg border border-noc-border rounded px-3 py-2 text-xs text-noc-text focus:border-noc-accent focus:outline-none"
            />
          </div>
          <div className="flex flex-col gap-1">
            <label className="text-[10px] font-bold text-noc-muted uppercase">Local IP</label>
            <input
              value={newLocalIp}
              onChange={(e) => setNewLocalIp(e.target.value)}
              placeholder="203.0.113.2"
              className="bg-noc-bg border border-noc-border rounded px-3 py-2 text-xs text-noc-text focus:border-noc-accent focus:outline-none"
            />
          </div>
          <div className="flex flex-col gap-1">
            <label className="text-[10px] font-bold text-noc-muted uppercase">Local ASN</label>
            <input
              value={newLocalAsn}
              onChange={(e) => setNewLocalAsn(e.target.value)}
              placeholder="65001"
              className="bg-noc-bg border border-noc-border rounded px-3 py-2 text-xs text-noc-text focus:border-noc-accent focus:outline-none"
            />
          </div>
          <div className="flex flex-col gap-1">
            <label className="text-[10px] font-bold text-noc-muted uppercase">Peer ASN</label>
            <input
              value={newPeerAsn}
              onChange={(e) => setNewPeerAsn(e.target.value)}
              placeholder="65002"
              className="bg-noc-bg border border-noc-border rounded px-3 py-2 text-xs text-noc-text focus:border-noc-accent focus:outline-none"
            />
          </div>
          <div className="flex items-end">
            <button
              onClick={handleAddSession}
              disabled={loading || !newPeerIp.trim()}
              className="w-full bg-noc-accent hover:bg-noc-accent/90 text-noc-text text-xs font-bold px-4 py-2 rounded transition-colors disabled:opacity-50"
            >
              <Plus className="w-3 h-3 mr-2" /> Tambah
            </button>
          </div>
        </div>
      </div>

      <div className="bg-noc-panel border border-noc-border rounded-lg overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-[11px]">
            <thead>
              <tr className="bg-noc-bg/30 border-b border-noc-border">
                <th className="px-4 py-2 font-bold text-noc-muted uppercase">Nama</th>
                <th className="px-4 py-2 font-bold text-noc-muted uppercase">Peer IP</th>
                <th className="px-4 py-2 font-bold text-noc-muted uppercase">Local IP</th>
                <th className="px-4 py-2 font-bold text-noc-muted uppercase text-center">ASN Lokal</th>
                <th className="px-4 py-2 font-bold text-noc-muted uppercase text-center">ASN Peer</th>
                <th className="px-4 py-2 font-bold text-noc-muted uppercase text-center">Status</th>
                <th className="px-4 py-2 font-bold text-noc-muted uppercase text-center">Uptime</th>
                <th className="px-4 py-2 font-bold text-noc-muted uppercase text-center">Prefix Rx</th>
                <th className="px-4 py-2 font-bold text-noc-muted uppercase text-center">Prefix Tx</th>
                <th className="px-4 py-2 font-bold text-noc-muted uppercase text-center">Flap</th>
                <th className="px-4 py-2 font-bold text-noc-muted uppercase text-center">Aksi</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-noc-border/30">
              {sessions.length === 0 ? (
                <tr>
                  <td colSpan={11} className="px-4 py-8 text-center text-noc-muted">
                    Belum ada sesi BGP yang dipantau.
                  </td>
                </tr>
              ) : (
                sessions.map((s) => {
                  const cfg = stateConfig[s.state];
                  const uptime = formattedUptime(s.uptime_sec);
                  return (
                    <tr key={s.id} className="hover:bg-noc-bg/20 transition-colors">
                      <td className="px-4 py-3 text-noc-text">{s.name}</td>
                      <td className="px-4 py-3 text-noc-text">{s.peer_ip}</td>
                      <td className="px-4 py-3 text-noc-text">{s.local_ip}</td>
                      <td className="px-4 py-3 text-center text-noc-text">{s.local_asn}</td>
                      <td className="px-4 py-3 text-center text-noc-text">{s.peer_asn}</td>
                      <td className="px-4 py-3 text-center">
                        <span className={`px-2 py-0.5 rounded text-xs font-bold ${cfg.color} ${cfg.bg} ${cfg.border}`}>
                          {cfg.label}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-center text-noc-muted">{uptime}</td>
                      <td className="px-4 py-3 text-center text-noc-text">{s.prefix_received}</td>
                      <td className="px-4 py-3 text-center text-noc-text">{s.prefix_advertised}</td>
                      <td className="px-4 py-3 text-center text-noc-text">{s.flap_count}</td>
                      <td className="px-4 py-3 text-center">
                        <button
                          onClick={() => handleDeleteSession(s.id)}
                          className="text-noc-muted hover:text-noc-bad p-1"
                        >
                          <Trash2 className="w-3 h-3" />
                        </button>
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
