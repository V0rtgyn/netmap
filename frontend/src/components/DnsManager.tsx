import React, { useCallback, useState } from 'react';
import { apiGet, apiPost, apiDelete } from '../lib/api';
import { Globe, Activity, Plus, Trash2, RefreshCw } from 'lucide-react';
import { KPICard } from './KPICard';

type DnsProvider = 'cloudflare' | 'powerdns';

type DnsRecordType = 'A' | 'AAAA' | 'CNAME' | 'MX' | 'TXT' | 'NS' | 'PTR' | 'SRV' | 'CAA';

interface DnsZone {
  id: string;
  name: string;
  provider: DnsProvider;
  description: string;
  created_at: number;
  record_count: number;
}

interface DnsRecord {
  id: string;
  zone_id: string;
  type: DnsRecordType;
  name: string;
  value: string;
  ttl: number;
  priority?: number;
  created_at: number;
}

interface ListZonesResponse {
  count: number;
  zones: DnsZone[];
}

interface CreateZoneResponse {
  status: string;
  message?: string;
  zone?: DnsZone;
}

interface ListRecordsResponse {
  zone_id: string;
  count: number;
  records: DnsRecord[];
}

interface CreateRecordResponse {
  status: string;
  message?: string;
  record?: DnsRecord;
}

interface DeleteResponse {
  status: string;
  message?: string;
}

const providerConfig: Record<DnsProvider, { label: string; color: string }> = {
  cloudflare: { label: 'Cloudflare', color: 'text-noc-accent' },
  powerdns: { label: 'PowerDNS', color: 'text-noc-warn' },
};

export function DnsManager() {
  const [zones, setZones] = useState<DnsZone[]>([]);
  const [loading, setLoading] = useState<boolean>(false);
  const [newZoneName, setNewZoneName] = useState<string>('');
  const [newZoneProvider, setNewZoneProvider] = useState<DnsProvider>('cloudflare');
  const [newZoneDesc, setNewZoneDesc] = useState<string>('');
  const [selectedZone, setSelectedZone] = useState<DnsZone | null>(null);
  const [records, setRecords] = useState<DnsRecord[]>([]);
  const [newRecordType, setNewRecordType] = useState<DnsRecordType>('A');
  const [newRecordName, setNewRecordName] = useState<string>('');
  const [newRecordValue, setNewRecordValue] = useState<string>('');
  const [newRecordTtl, setNewRecordTtl] = useState<string>('300');

  const fetchZones = useCallback(async () => {
    setLoading(true);
    try {
      const res = await apiGet('/api/dns/zones');
      const data = (await res.json()) as ListZonesResponse;
      setZones(data.zones ?? []);
    } catch (exc: unknown) {
      const err = exc as Error;
      console.warn('Gagal muat zona DNS:', err.message ?? 'Gagal memuat zona DNS');
    } finally {
      setLoading(false);
    }
  }, []);

  const handleAddZone = useCallback(async () => {
    const name = newZoneName.trim();
    if (!name) return;
    try {
      const res = await apiPost('/api/dns/zones', {
        name,
        provider: newZoneProvider,
        description: newZoneDesc,
      });
      const data = (await res.json()) as CreateZoneResponse;
      if (data.status === 'ok' && data.zone) {
        setNewZoneName('');
        setNewZoneProvider('cloudflare');
        setNewZoneDesc('');
        await fetchZones();
      } else {
        console.warn('Gagal tambah zona:', data.message);
      }
    } catch (exc: unknown) {
      const err = exc as Error;
      console.warn('Gagal tambah zona:', err.message ?? 'Gagal menambah zona');
    }
  }, [newZoneName, newZoneProvider, newZoneDesc, fetchZones]);

  const handleDeleteZone = useCallback(async (id: string) => {
    if (!window.confirm('Hapus zona DNS beserta semua record-nya?')) return;
    try {
      const res = await apiDelete(`/api/dns/zones/${id}`);
      const data = (await res.json()) as DeleteResponse;
      if (data.status === 'ok') {
        await fetchZones();
        if (selectedZone?.id === id) {
          setSelectedZone(null);
          setRecords([]);
        }
      } else {
        console.warn('Gagal hapus zona:', data.message);
      }
    } catch (exc: unknown) {
      const err = exc as Error;
      console.warn('Gagal hapus zona:', err.message ?? 'Gagal menghapus zona');
    }
  }, [selectedZone, fetchZones]);

  const handleSelectZone = useCallback((z: DnsZone) => {
    setSelectedZone(z);
    setRecords([]);
  }, []);

  const fetchRecords = useCallback(async () => {
    if (!selectedZone) return;
    try {
      const res = await apiGet(`/api/dns/zones/${selectedZone.id}/records?limit=50`);
      const data = (await res.json()) as ListRecordsResponse;
      setRecords(data.records ?? []);
    } catch (exc: unknown) {
      const err = exc as Error;
      console.warn('Gagal muat record DNS:', err.message ?? 'Gagal memuat record DNS');
    }
  }, [selectedZone]);

  const handleAddRecord = useCallback(async () => {
    const name = newRecordName.trim();
    const value = newRecordValue.trim();
    if (!name || !value || !selectedZone) return;
    try {
      const res = await apiPost(`/api/dns/zones/${selectedZone.id}/records`, {
        type: newRecordType,
        name,
        value,
        ttl: parseInt(newRecordTtl, 10) || 300,
      });
      const data = (await res.json()) as CreateRecordResponse;
      if (data.status === 'ok' && data.record) {
        setNewRecordType('A');
        setNewRecordName('');
        setNewRecordValue('');
        setNewRecordTtl('300');
        await fetchRecords();
      } else {
        console.warn('Gagal tambah record:', data.message);
      }
    } catch (exc: unknown) {
      const err = exc as Error;
      console.warn('Gagal tambah record:', err.message ?? 'Gagal menambah record');
    }
  }, [newRecordType, newRecordName, newRecordValue, newRecordTtl, selectedZone, fetchRecords]);

  const handleDeleteRecord = useCallback(async (recordId: string) => {
    if (!selectedZone) return;
    if (!window.confirm(`Hapus record ${recordId}?`)) return;
    try {
      const res = await apiDelete(`/api/dns/zones/${selectedZone.id}/records/${recordId}`);
      const data = (await res.json()) as DeleteResponse;
      if (data.status === 'ok') {
        await fetchRecords();
      } else {
        console.warn('Gagal hapus record:', data.message);
      }
    } catch (exc: unknown) {
      const err = exc as Error;
      console.warn('Gagal hapus record:', err.message ?? 'Gagal menghapus record');
    }
  }, [selectedZone, fetchRecords]);

  const cloudflareCount = zones.filter((z) => z.provider === 'cloudflare').length;
  const powerdnsCount = zones.filter((z) => z.provider === 'powerdns').length;
  const totalRecords = zones.reduce((sum, z) => sum + z.record_count, 0);

  return (
    <div className="flex-1 p-6 bg-noc-bg/20 overflow-y-auto">
      <div className="flex flex-col lg:flex-row lg:items-start justify-between gap-6 mb-6">
        <div>
          <h2 className="text-sm font-bold text-noc-text mb-1">DNS Management</h2>
          <p className="text-xs text-noc-muted">
            Manajemen zona dan record DNS untuk Cloudflare & PowerDNS.
          </p>
        </div>
        <div className="flex gap-2">
          <button
            onClick={fetchZones}
            disabled={loading}
            className="bg-noc-panel border border-noc-border rounded px-4 py-2 text-xs font-bold text-noc-text disabled:opacity-50 hover:bg-noc-bg/50 flex items-center gap-2"
          >
            <RefreshCw className="w-3 h-3" /> Segarkan
          </button>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-6">
        <KPICard
          label="Total Zona"
          value={zones.length}
          icon={<Globe className="w-4 h-4" />}
          color="accent"
        />
        <KPICard
          label="Cloudflare"
          value={cloudflareCount}
          icon={<span className="w-4 h-4 text-noc-accent">☁</span>}
          color="accent"
        />
        <KPICard
          label="PowerDNS"
          value={powerdnsCount}
          icon={<span className="w-4 h-4 text-noc-warn">☁</span>}
          color="warn"
        />
        <KPICard
          label="Total Record"
          value={totalRecords}
          icon={<Activity className="w-4 h-4" />}
          color="warn"
        />
      </div>

      {/* Form tambah zona */}
      <div className="bg-noc-panel border border-noc-border rounded-lg p-4 mb-6">
        <h3 className="text-xs font-bold text-noc-text mb-3">Tambah Zona DNS Baru</h3>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          <div className="flex flex-col gap-1">
            <label className="text-[10px] font-bold text-noc-muted uppercase">Nama Zona</label>
            <input
              value={newZoneName}
              onChange={(e) => setNewZoneName(e.target.value)}
              placeholder="example.com"
              className="bg-noc-bg border border-noc-border rounded px-3 py-2 text-xs text-noc-text focus:border-noc-accent focus:outline-none"
            />
          </div>
          <div className="flex flex-col gap-1">
            <label className="text-[10px] font-bold text-noc-muted uppercase">Provider</label>
            <select
              value={newZoneProvider}
              onChange={(e) => setNewZoneProvider(e.target.value as DnsProvider)}
              className="bg-noc-bg border border-noc-border rounded px-3 py-2 text-xs text-noc-text focus:border-noc-accent focus:outline-none"
            >
              <option value="cloudflare">Cloudflare</option>
              <option value="powerdns">PowerDNS</option>
            </select>
          </div>
          <div className="flex flex-col gap-1">
            <label className="text-[10px] font-bold text-noc-muted uppercase">Deskripsi</label>
            <input
              value={newZoneDesc}
              onChange={(e) => setNewZoneDesc(e.target.value)}
              placeholder="Deskripsi zona"
              className="bg-noc-bg border border-noc-border rounded px-3 py-2 text-xs text-noc-text focus:border-noc-accent focus:outline-none"
            />
          </div>
          <div className="flex items-end">
            <button
              onClick={handleAddZone}
              disabled={loading || !newZoneName.trim()}
              className="w-full bg-noc-accent hover:bg-noc-accent/90 text-noc-text text-xs font-bold px-4 py-2 rounded transition-colors disabled:opacity-50"
            >
              <Plus className="w-3 h-3 mr-2" /> Tambah Zona
            </button>
          </div>
        </div>
      </div>

      {/* Tabel zona */}
      <div className="bg-noc-panel border border-noc-border rounded-lg overflow-hidden mb-6">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-[11px]">
            <thead>
              <tr className="bg-noc-bg/30 border-b border-noc-border">
                <th className="px-4 py-2 font-bold text-noc-muted uppercase">Nama Zona</th>
                <th className="px-4 py-2 font-bold text-noc-muted uppercase">Provider</th>
                <th className="px-4 py-2 font-bold text-noc-muted uppercase text-center">Record</th>
                <th className="px-4 py-2 font-bold text-noc-muted uppercase text-center">Dibuat</th>
                <th className="px-4 py-2 font-bold text-noc-muted uppercase text-center">Aksi</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-noc-border/30">
              {zones.length === 0 ? (
                <tr>
                  <td colSpan={5} className="px-4 py-8 text-center text-noc-muted">
                    Belum ada zona DNS. Tambahkan zona di formulir di atas.
                  </td>
                </tr>
              ) : (
                zones.map((z) => {
                  const pc = providerConfig[z.provider];
                  const created = new Date(z.created_at * 1000).toLocaleDateString('id-ID', {
                    day: '2-digit',
                    month: '2-digit',
                    year: 'numeric',
                  });
                  return (
                    <tr
                      key={z.id}
                      className="hover:bg-noc-bg/20 transition-colors cursor-pointer group"
                      onClick={() => handleSelectZone(z)}
                    >
                      <td className="px-4 py-3 text-noc-text">{z.name}</td>
                      <td className="px-4 py-3 text-center">
                        <span className={`text-xs font-bold ${pc.color}`}>
                          {pc.label}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-center text-noc-text">{z.record_count}</td>
                      <td className="px-4 py-3 text-center text-noc-muted">{created}</td>
                      <td className="px-4 py-3 text-center">
                        <button
                          onClick={(e) => {
                            e.stopPropagation();
                            handleDeleteZone(z.id);
                          }}
                          className="text-noc-muted hover:text-noc-bad p-1"
                          title="Hapus"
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

      {/* Detail record */}
      {selectedZone && (
        <div className="bg-noc-panel border border-noc-border rounded-lg overflow-hidden">
          <div className="px-4 py-3 border-b border-noc-border flex items-center justify-between">
            <div>
              <h3 className="text-xs font-bold text-noc-text">
                Record DNS — {selectedZone.name}
              </h3>
              <p className="text-[10px] text-noc-muted">
                {selectedZone.provider} &bull; {selectedZone.record_count} record
              </p>
            </div>
            <button
              onClick={() => {
                setSelectedZone(null);
                setRecords([]);
              }}
              className="text-xs text-noc-muted hover:text-noc-text underline"
            >
              Tutup
            </button>
          </div>
          <div className="p-4">
            <div className="flex flex-col md:flex-row md:items-start justify-between gap-4 mb-4">
              <div className="flex flex-col gap-1">
                <label className="text-[10px] font-bold text-noc-muted uppercase">Tipe</label>
                <select
                  value={newRecordType}
                  onChange={(e) => setNewRecordType(e.target.value as DnsRecordType)}
                  className="bg-noc-bg border border-noc-border rounded px-3 py-2 text-xs text-noc-text focus:border-noc-accent focus:outline-none"
                >
                  <option value="A">A</option>
                  <option value="AAAA">AAAA</option>
                  <option value="CNAME">CNAME</option>
                  <option value="MX">MX</option>
                  <option value="TXT">TXT</option>
                  <option value="NS">NS</option>
                  <option value="PTR">PTR</option>
                  <option value="SRV">SRV</option>
                  <option value="CAA">CAA</option>
                </select>
              </div>
              <div className="flex flex-col gap-1">
                <label className="text-[10px] font-bold text-noc-muted uppercase">Nama</label>
                <input
                  value={newRecordName}
                  onChange={(e) => setNewRecordName(e.target.value)}
                  placeholder="www"
                  className="bg-noc-bg border border-noc-border rounded px-3 py-2 text-xs text-noc-text focus:border-noc-accent focus:outline-none"
                />
              </div>
              <div className="flex flex-col gap-1">
                <label className="text-[10px] font-bold text-noc-muted uppercase">Nilai</label>
                <input
                  value={newRecordValue}
                  onChange={(e) => setNewRecordValue(e.target.value)}
                  placeholder="192.168.1.1"
                  className="bg-noc-bg border border-noc-border rounded px-3 py-2 text-xs text-noc-text focus:border-noc-accent focus:outline-none"
                />
              </div>
              <div className="flex flex-col gap-1">
                <label className="text-[10px] font-bold text-noc-muted uppercase">TTL (detik)</label>
                <input
                  value={newRecordTtl}
                  onChange={(e) => setNewRecordTtl(e.target.value)}
                  placeholder="300"
                  className="bg-noc-bg border border-noc-border rounded px-3 py-2 text-xs text-noc-text focus:border-noc-accent focus:outline-none"
                />
              </div>
              <div className="flex items-end">
                <button
                  onClick={handleAddRecord}
                  disabled={!newRecordName.trim() || !newRecordValue.trim() || !selectedZone}
                  className="w-full bg-noc-accent hover:bg-noc-accent/90 text-noc-text text-xs font-bold px-4 py-2 rounded transition-colors disabled:opacity-50"
                >
                  <Plus className="w-3 h-3 mr-2" /> Tambah Record
                </button>
              </div>
            </div>
            <div className="overflow-x-auto max-h-64 overflow-y-auto">
              <table className="w-full text-left text-[11px]">
                <thead>
                  <tr className="bg-noc-bg/30 border-b border-noc-border">
                    <th className="px-4 py-2 font-bold text-noc-muted uppercase">Tipe</th>
                    <th className="px-4 py-2 font-bold text-noc-muted uppercase">Nama</th>
                    <th className="px-4 py-2 font-bold text-noc-muted uppercase">Nilai</th>
                    <th className="px-4 py-2 font-bold text-noc-muted uppercase text-center">TTL</th>
                    <th className="px-4 py-2 font-bold text-noc-muted uppercase text-center">Aksi</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-noc-border/30">
                  {records.length === 0 ? (
                    <tr>
                      <td colSpan={5} className="px-4 py-6 text-center text-noc-muted">
                        Belum ada record DNS. Tambahkan record di formulir di atas.
                      </td>
                    </tr>
                  ) : (
                    records.map((r) => (
                      <tr key={r.id}>
                        <td className="px-4 py-2 font-mono text-noc-text">{r.type}</td>
                        <td className="px-4 py-2 text-noc-text truncate max-w-xs" title={r.name}>
                          {r.name}
                        </td>
                        <td className="px-4 py-2 font-mono text-noc-text truncate max-w-xs" title={r.value}>
                          {r.value}
                        </td>
                        <td className="px-4 py-2 text-center text-noc-text">{r.ttl}</td>
                        <td className="px-4 py-2 text-center">
                          <button
                            onClick={() => handleDeleteRecord(r.id)}
                            className="p-1 text-noc-muted hover:text-noc-bad"
                            title="Hapus"
                          >
                            <Trash2 className="w-3 h-3" />
                          </button>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
