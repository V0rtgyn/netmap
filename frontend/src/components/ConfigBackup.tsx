import React, { useCallback, useState } from 'react';
import { apiGet, apiPost, apiDelete } from '../lib/api';
import { Server, Activity, Plus, Trash2, RefreshCw, Save, AlertCircle } from 'lucide-react';
import { KPICard } from './KPICard';

type BackupStatus = 'success' | 'failed';

interface ConfigBackup {
  id: string;
  device_id: string;
  device_name: string;
  config_type: 'backup' | 'export';
  content: string;
  size_bytes: number;
  created_at: number;
  status: BackupStatus;
}

interface ListBackupsResponse {
  count: number;
  backups: ConfigBackup[];
}

interface CreateBackupResponse {
  status: string;
  message?: string;
  backup?: ConfigBackup;
}

interface DeleteResponse {
  status: string;
  message?: string;
}

interface RestoreResponse {
  status: string;
  message?: string;
  backup?: ConfigBackup;
}

const statusConfig: Record<BackupStatus, { label: string; color: string; bg: string; border: string }> = {
  success: { label: 'SUKSES', color: 'text-noc-ok', bg: 'bg-noc-ok/10', border: 'border-noc-ok/20' },
  failed: { label: 'GAGAL', color: 'text-noc-bad', bg: 'bg-noc-bad/10', border: 'border-noc-bad/20' },
};

const typeConfig: Record<'backup' | 'export', { label: string; color: string }> = {
  backup: { label: 'Backup', color: 'text-noc-accent' },
  export: { label: 'Export', color: 'text-noc-warn' },
};

export function ConfigBackup() {
  const [backups, setBackups] = useState<ConfigBackup[]>([]);
  const [loading, setLoading] = useState<boolean>(false);
  const [newDeviceId, setNewDeviceId] = useState<string>('');
  const [newDeviceName, setNewDeviceName] = useState<string>('');
  const [newConfigType, setNewConfigType] = useState<'backup' | 'export'>('backup');
  const [newConfigContent, setNewConfigContent] = useState<string>('');
  const [selectedBackup, setSelectedBackup] = useState<ConfigBackup | null>(null);

  const fetchBackups = useCallback(async () => {
    setLoading(true);
    try {
      const res = await apiGet('/api/backup');
      const data = (await res.json()) as ListBackupsResponse;
      setBackups(data.backups ?? []);
    } catch (exc: unknown) {
      const err = exc as Error;
      console.warn('Gagal muat backup:', err.message ?? 'Gagal memuat backup');
    } finally {
      setLoading(false);
    }
  }, []);

  const handleAddBackup = useCallback(async () => {
    const deviceId = newDeviceId.trim();
    const deviceName = newDeviceName.trim();
    const content = newConfigContent.trim();
    if (!deviceId || !deviceName || !content) return;
    try {
      const res = await apiPost('/api/backup', {
        device_id: deviceId,
        device_name: deviceName,
        config_type: newConfigType,
        content,
      });
      const data = (await res.json()) as CreateBackupResponse;
      if (data.status === 'ok' && data.backup) {
        setNewDeviceId('');
        setNewDeviceName('');
        setNewConfigType('backup');
        setNewConfigContent('');
        await fetchBackups();
      } else {
        console.warn('Gagal tambah backup:', data.message);
      }
    } catch (exc: unknown) {
      const err = exc as Error;
      console.warn('Gagal tambah backup:', err.message ?? 'Gagal menambah backup');
    }
  }, [newDeviceId, newDeviceName, newConfigType, newConfigContent, fetchBackups]);

  const handleDeleteBackup = useCallback(async (id: string) => {
    if (!window.confirm('Hapus backup konfigurasi ini?')) return;
    try {
      const res = await apiDelete(`/api/backup/${id}`);
      const data = (await res.json()) as DeleteResponse;
      if (data.status === 'ok') {
        await fetchBackups();
        if (selectedBackup?.id === id) {
          setSelectedBackup(null);
        }
      } else {
        console.warn('Gagal hapus backup:', data.message);
      }
    } catch (exc: unknown) {
      const err = exc as Error;
      console.warn('Gagal hapus backup:', err.message ?? 'Gagal menghapus backup');
    }
  }, [selectedBackup, fetchBackups]);

  const handleRestoreBackup = useCallback(async (id: string) => {
    if (!window.confirm('Restore backup konfigurasi ini ke device?')) return;
    try {
      const res = await apiPost(`/api/backup/${id}/restore`);
      const data = (await res.json()) as RestoreResponse;
      if (data.status === 'ok') {
        console.log('Restore berhasil:', data.message);
      } else {
        console.warn('Gagal restore:', data.message);
      }
    } catch (exc: unknown) {
      const err = exc as Error;
      console.warn('Gagal restore:', err.message ?? 'Gagal restore backup');
    }
  }, []);

  const handleSelectBackup = useCallback((b: ConfigBackup) => {
    setSelectedBackup(b);
  }, []);

  const formatSize = (bytes: number) => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  };

  const formatTime = (ts: number | null) => {
    if (!ts) return '-';
    return new Date(ts * 1000).toLocaleString('id-ID', {
      day: '2-digit',
      month: '2-digit',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
  };

  const successCount = backups.filter((b) => b.status === 'success').length;
  const failedCount = backups.filter((b) => b.status === 'failed').length;
  const lastBackup = backups.length > 0 ? backups[0] : null;

  return (
    <div className="flex-1 p-6 bg-noc-bg/20 overflow-y-auto">
      <div className="flex flex-col lg:flex-row lg:items-start justify-between gap-6 mb-6">
        <div>
          <h2 className="text-sm font-bold text-noc-text mb-1">Configuration Backup</h2>
          <p className="text-xs text-noc-muted">
            Cadangan konfigurasi perangkat jaringan dengan version history.
          </p>
        </div>
        <div className="flex gap-2">
          <button
            onClick={fetchBackups}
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
          label="Total Backup"
          value={backups.length}
          icon={<Server className="w-4 h-4" />}
          color="accent"
        />
        <KPICard
          label="Sukses"
          value={successCount}
          icon={<Save className="w-4 h-4" />}
          color="ok"
        />
        <KPICard
          label="Gagal"
          value={failedCount}
          icon={<AlertCircle className="w-4 h-4" />}
          color="bad"
        />
        <KPICard
          label="Terakhir"
          value={lastBackup ? new Date(lastBackup.created_at * 1000).toLocaleDateString('id-ID', { day: '2-digit', month: '2-digit' }) : '-'}
          icon={<Activity className="w-4 h-4" />}
          color="warn"
        />
      </div>

      {/* Form tambah backup */}
      <div className="bg-noc-panel border border-noc-border rounded-lg p-4 mb-6">
        <h3 className="text-xs font-bold text-noc-text mb-3">Tambah Backup Konfigurasi Baru</h3>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          <div className="flex flex-col gap-1">
            <label className="text-[10px] font-bold text-noc-muted uppercase">Device ID</label>
            <input
              value={newDeviceId}
              onChange={(e) => setNewDeviceId(e.target.value)}
              placeholder="router-1"
              className="bg-noc-bg border border-noc-border rounded px-3 py-2 text-xs text-noc-text focus:border-noc-accent focus:outline-none"
            />
          </div>
          <div className="flex flex-col gap-1">
            <label className="text-[10px] font-bold text-noc-muted uppercase">Nama Device</label>
            <input
              value={newDeviceName}
              onChange={(e) => setNewDeviceName(e.target.value)}
              placeholder="Router Pusat"
              className="bg-noc-bg border border-noc-border rounded px-3 py-2 text-xs text-noc-text focus:border-noc-accent focus:outline-none"
            />
          </div>
          <div className="flex flex-col gap-1">
            <label className="text-[10px] font-bold text-noc-muted uppercase">Tipe</label>
            <select
              value={newConfigType}
              onChange={(e) => setNewConfigType(e.target.value as 'backup' | 'export')}
              className="bg-noc-bg border border-noc-border rounded px-3 py-2 text-xs text-noc-text focus:border-noc-accent focus:outline-none"
            >
              <option value="backup">Backup</option>
              <option value="export">Export</option>
            </select>
          </div>
          <div className="flex flex-col gap-1">
            <label className="text-[10px] font-bold text-noc-muted uppercase">Konten Konfigurasi</label>
            <textarea
              value={newConfigContent}
              onChange={(e) => setNewConfigContent(e.target.value)}
              placeholder="# Konfigurasi perangkat...\n"
              rows={3}
              className="bg-noc-bg border border-noc-border rounded px-3 py-2 text-xs text-noc-text font-mono focus:border-noc-accent focus:outline-none"
            />
          </div>
          <div className="flex items-end">
            <button
              onClick={handleAddBackup}
              disabled={loading || !newDeviceId.trim() || !newDeviceName.trim() || !newConfigContent.trim()}
              className="w-full bg-noc-accent hover:bg-noc-accent/90 text-noc-text text-xs font-bold px-4 py-2 rounded transition-colors disabled:opacity-50"
            >
              <Plus className="w-3 h-3 mr-2" /> Simpan Backup
            </button>
          </div>
        </div>
      </div>

      {/* Tabel backup */}
      <div className="bg-noc-panel border border-noc-border rounded-lg overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-[11px]">
            <thead>
              <tr className="bg-noc-bg/30 border-b border-noc-border">
                <th className="px-4 py-2 font-bold text-noc-muted uppercase">Device</th>
                <th className="px-4 py-2 font-bold text-noc-muted uppercase">Tipe</th>
                <th className="px-4 py-2 font-bold text-noc-muted uppercase text-center">Ukuran</th>
                <th className="px-4 py-2 font-bold text-noc-muted uppercase text-center">Status</th>
                <th className="px-4 py-2 font-bold text-noc-muted uppercase text-center">Dibuat</th>
                <th className="px-4 py-2 font-bold text-noc-muted uppercase text-center">Aksi</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-noc-border/30">
              {backups.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-8 text-center text-noc-muted">
                    Belum ada backup konfigurasi. Tambahkan backup di formulir di atas.
                  </td>
                </tr>
              ) : (
                backups.map((b) => {
                  const sc = statusConfig[b.status];
                  const tc = typeConfig[b.config_type];
                  const created = formatTime(b.created_at);
                  return (
                    <tr
                      key={b.id}
                      className="hover:bg-noc-bg/20 transition-colors cursor-pointer group"
                      onClick={() => handleSelectBackup(b)}
                    >
                      <td className="px-4 py-3 text-noc-text">
                        <div className="flex items-center gap-2">
                          <div className="w-6 h-6 rounded bg-noc-panel flex items-center justify-center border border-noc-border/50">
                            <Server className="w-3 h-3" />
                          </div>
                          <div>
                            <div className="font-medium text-noc-text">{b.device_name}</div>
                            <div className="text-[9px] text-noc-muted font-mono">{b.device_id}</div>
                          </div>
                        </div>
                      </td>
                      <td className="px-4 py-3 text-center">
                        <span className={`text-xs font-bold ${tc.color}`}>
                          {tc.label}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-center text-noc-text font-mono">
                        {formatSize(b.size_bytes)}
                      </td>
                      <td className="px-4 py-3 text-center">
                        <span className={`px-2 py-0.5 rounded text-xs font-bold ${sc.color} ${sc.bg} ${sc.border}`}>
                          {sc.label}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-center text-noc-muted">{created}</td>
                      <td className="px-4 py-3 text-center">
                        <div className="flex gap-1 justify-center">
                          <button
                            onClick={(e) => {
                              e.stopPropagation();
                              handleRestoreBackup(b.id);
                            }}
                            className="p-1 text-noc-muted hover:text-noc-accent"
                            title="Restore"
                          >
                            <Save className="w-3 h-3" />
                          </button>
                          <button
                            onClick={(e) => {
                              e.stopPropagation();
                              handleDeleteBackup(b.id);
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

      {/* Detail backup */}
      {selectedBackup && (
        <div className="mt-6 bg-noc-panel border border-noc-border rounded-lg overflow-hidden">
          <div className="px-4 py-3 border-b border-noc-border flex items-center justify-between">
            <div>
              <h3 className="text-xs font-bold text-noc-text">
                Detail Backup — {selectedBackup.device_name}
              </h3>
              <p className="text-[10px] text-noc-muted">
                {selectedBackup.device_id} &bull; {selectedBackup.config_type} &bull;
                {formatSize(selectedBackup.size_bytes)}
              </p>
            </div>
            <button
              onClick={() => setSelectedBackup(null)}
              className="text-xs text-noc-muted hover:text-noc-text underline"
            >
              Tutup
            </button>
          </div>
          <div className="p-4">
            <div className="mb-4">
              <label className="text-[10px] font-bold text-noc-muted uppercase mb-1">Konten Konfigurasi</label>
              <pre className="text-[10px] text-noc-muted overflow-x-auto bg-noc-bg rounded p-2 border border-noc-border/50">
                {selectedBackup.content}
              </pre>
            </div>
            <div className="flex gap-2">
              <button
                onClick={() => handleRestoreBackup(selectedBackup.id)}
                className="flex-1 bg-noc-accent hover:bg-noc-accent/90 text-noc-text text-xs font-bold px-4 py-2 rounded transition-colors"
              >
                <Save className="w-3 h-3 mr-2" /> Restore ke Device
              </button>
              <button
                onClick={() => handleDeleteBackup(selectedBackup.id)}
                className="px-4 py-2 text-noc-muted hover:text-noc-bad rounded transition-colors"
              >
                <Trash2 className="w-3 h-3" />
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
