import React, { useCallback, useState } from 'react';
import { apiGet, apiPost, apiDelete } from '../lib/api';
import { Monitor, Globe, Plus, Trash2, RefreshCw } from 'lucide-react';
import { KPICard } from './KPICard';

type WebsiteStatus = 'up' | 'down' | 'degraded';

interface Website {
  id: string;
  name: string;
  url: string;
  status: WebsiteStatus;
  response_time_ms: number;
  http_status: number | null;
  error: string | null;
  last_checked: number;
  check_interval_sec: number;
  uptime_pct: number;
}

interface ListWebsitesResponse {
  count: number;
  websites: Website[];
}

interface CreateWebsiteResponse {
  status: string;
  message?: string;
  website?: Website;
}

interface DeleteWebsiteResponse {
  status: string;
  message?: string;
}

const statusConfig: Record<WebsiteStatus, { label: string; color: string; bg: string; border: string }> = {
  up: { label: 'UP', color: 'text-noc-ok', bg: 'bg-noc-ok/10', border: 'border-noc-ok/20' },
  down: { label: 'DOWN', color: 'text-noc-bad', bg: 'bg-noc-bad/10', border: 'border-noc-bad/20' },
  degraded: { label: 'DEGRADED', color: 'text-noc-warn', bg: 'bg-noc-warn/10', border: 'border-noc-warn/20' },
};

export function WebsiteMonitoring() {
  const [websites, setWebsites] = useState<Website[]>([]);
  const [loading, setLoading] = useState<boolean>(false);
  const [newUrl, setNewUrl] = useState<string>('');
  const [newName, setNewName] = useState<string>('');
  const [newInterval, setNewInterval] = useState<string>('60');
  const [selectedWebsite, setSelectedWebsite] = useState<Website | null>(null);

  const fetchWebsites = useCallback(async () => {
    setLoading(true);
    try {
      const res = await apiGet('/api/websites');
      const data = (await res.json()) as ListWebsitesResponse;
      setWebsites(data.websites ?? []);
    } catch (exc: unknown) {
      const err = exc as Error;
      console.warn('Gagal muat website:', err.message ?? 'Gagal memuat website');
    } finally {
      setLoading(false);
    }
  }, []);

  const handleAddWebsite = useCallback(async () => {
    const url = newUrl.trim();
    if (!url) return;
    try {
      const res = await apiPost('/api/websites', {
        url,
        name: newName.trim() || url,
        check_interval_sec: parseInt(newInterval, 10) || 60,
      });
      const data = (await res.json()) as CreateWebsiteResponse;
      if (data.status === 'ok' && data.website) {
        setNewUrl('');
        setNewName('');
        setNewInterval('60');
        await fetchWebsites();
      } else {
        console.warn('Gagal tambah website:', data.message);
      }
    } catch (exc: unknown) {
      const err = exc as Error;
      console.warn('Gagal tambah website:', err.message ?? 'Gagal menambah website');
    }
  }, [newUrl, newName, newInterval, fetchWebsites]);

  const handleDeleteWebsite = useCallback(async (id: string) => {
    if (!window.confirm('Hapus website ini dari daftar pemantauan?')) return;
    try {
      const res = await apiDelete(`/api/websites/${id}`);
      const data = (await res.json()) as DeleteWebsiteResponse;
      if (data.status === 'ok') {
        await fetchWebsites();
        if (selectedWebsite?.id === id) {
          setSelectedWebsite(null);
        }
      } else {
        console.warn('Gagal hapus website:', data.message);
      }
    } catch (exc: unknown) {
      const err = exc as Error;
      console.warn('Gagal hapus website:', err.message ?? 'Gagal menghapus website');
    }
  }, [selectedWebsite, fetchWebsites]);

  const handleSelectWebsite = useCallback((w: Website) => {
    setSelectedWebsite(w);
  }, []);

  const countByStatus = (status: WebsiteStatus) => websites.filter((w) => w.status === status).length;
  const avgResponseTime =
    websites.length > 0
      ? Math.round(websites.reduce((sum, w) => sum + w.response_time_ms, 0) / websites.length)
      : 0;

  return (
    <div className="flex-1 p-6 bg-noc-bg/20 overflow-y-auto">
      <div className="flex flex-col lg:flex-row lg:items-start justify-between gap-6 mb-6">
        <div>
          <h2 className="text-sm font-bold text-noc-text mb-1">Website Monitoring</h2>
          <p className="text-xs text-noc-muted">
            Pemantauan uptime dan waktu respons situs web secara berkala.
          </p>
        </div>
        <div className="flex gap-2">
          <button
            onClick={fetchWebsites}
            disabled={loading}
            className="bg-noc-panel border border-noc-border rounded px-4 py-2 text-xs font-bold text-noc-text disabled:opacity-50 hover:bg-noc-bg/50 flex items-center gap-2"
          >
            <RefreshCw className="w-3 h-3" /> Segarkan
          </button>
        </div>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-6">
        <KPICard label="Total Website" value={websites.length} icon={<Globe className="w-4 h-4" />} color="accent" />
        <KPICard label="UP" value={countByStatus('up')} icon={<span className="w-4 h-4 text-noc-ok">⬤</span>} color="ok" />
        <KPICard label="DOWN" value={countByStatus('down')} icon={<span className="w-4 h-4 text-noc-bad">⬤</span>} color="bad" />
        <KPICard label="Avg Respons" value={`${avgResponseTime} ms`} icon={<Monitor className="w-4 h-4" />} color="warn" />
      </div>

      <div className="bg-noc-panel border border-noc-border rounded-lg p-4 mb-6">
        <h3 className="text-xs font-bold text-noc-text mb-3">Tambah Website Baru</h3>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          <div className="flex flex-col gap-1">
            <label className="text-[10px] font-bold text-noc-muted uppercase">URL</label>
            <input
              value={newUrl}
              onChange={(e) => setNewUrl(e.target.value)}
              placeholder="https://example.com"
              className="bg-noc-bg border border-noc-border rounded px-3 py-2 text-xs text-noc-text focus:border-noc-accent focus:outline-none"
            />
          </div>
          <div className="flex flex-col gap-1">
            <label className="text-[10px] font-bold text-noc-muted uppercase">Nama</label>
            <input
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              placeholder="Nama situs"
              className="bg-noc-bg border border-noc-border rounded px-3 py-2 text-xs text-noc-text focus:border-noc-accent focus:outline-none"
            />
          </div>
          <div className="flex flex-col gap-1">
            <label className="text-[10px] font-bold text-noc-muted uppercase">Interval (detik)</label>
            <input
              value={newInterval}
              onChange={(e) => setNewInterval(e.target.value)}
              placeholder="60"
              className="bg-noc-bg border border-noc-border rounded px-3 py-2 text-xs text-noc-text focus:border-noc-accent focus:outline-none"
            />
          </div>
          <div className="flex items-end">
            <button
              onClick={handleAddWebsite}
              disabled={loading || !newUrl.trim()}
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
                <th className="px-4 py-2 font-bold text-noc-muted uppercase">URL</th>
                <th className="px-4 py-2 font-bold text-noc-muted uppercase text-center">Status</th>
                <th className="px-4 py-2 font-bold text-noc-muted uppercase text-center">Respons</th>
                <th className="px-4 py-2 font-bold text-noc-muted uppercase text-center">HTTP</th>
                <th className="px-4 py-2 font-bold text-noc-muted uppercase text-center">Uptime</th>
                <th className="px-4 py-2 font-bold text-noc-muted uppercase text-center">Aksi</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-noc-border/30">
              {websites.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-4 py-8 text-center text-noc-muted">
                    Belum ada website yang dipantau.
                  </td>
                </tr>
              ) : (
                websites.map((w) => {
                  const cfg = statusConfig[w.status];
                  return (
                    <tr
                      key={w.id}
                      className="hover:bg-noc-bg/20 transition-colors cursor-pointer group"
                      onClick={() => handleSelectWebsite(w)}
                    >
                      <td className="px-4 py-3 text-noc-text">{w.name}</td>
                      <td className="px-4 py-3 text-noc-text truncate max-w-xs" title={w.url}>
                        {w.url}
                      </td>
                      <td className="px-4 py-3 text-center">
                        <span className={`px-2 py-0.5 rounded text-xs font-bold ${cfg.color} ${cfg.bg} ${cfg.border}`}>
                          {cfg.label}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-center text-noc-text">{w.response_time_ms} ms</td>
                      <td className="px-4 py-3 text-center text-noc-text">
                        {w.http_status !== null ? w.http_status : '-'}
                      </td>
                      <td className="px-4 py-3 text-center text-noc-text">{w.uptime_pct.toFixed(1)}%</td>
                      <td className="px-4 py-3 text-center">
                        <button
                          onClick={(e) => {
                            e.stopPropagation();
                            handleDeleteWebsite(w.id);
                          }}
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
