import React, { useCallback, useState } from 'react';
import { apiGet, apiPost, apiDelete } from '../lib/api';
import { Activity, Server, Plus, Trash2, RefreshCw, Wifi, Monitor } from 'lucide-react';
import { KPICard } from './KPICard';

type SnmpVersion = '1' | '2c' | '3';
type DeviceStatus = 'online' | 'offline';

interface SnmpDevice {
  id: string;
  name: string;
  host: string;
  community: string;
  version: SnmpVersion;
  status: DeviceStatus;
  cpu: number;
  ram: number;
  uptime: string;
  last_polled: number;
}

interface SnmpInterface {
  device_id: string;
  name: string;
  rx_bps: number;
  tx_bps: number;
  utilization_pct: number;
  status: 'up' | 'down';
}

interface ListDevicesResponse {
  count: number;
  devices: SnmpDevice[];
  interfaces: SnmpInterface[];
  error: string | null;
}

interface CreateDeviceResponse {
  status: string;
  message?: string;
  device?: SnmpDevice;
}

interface DeleteResponse {
  status: string;
  message?: string;
}

const statusConfig: Record<DeviceStatus, { label: string; color: string; bg: string; border: string }> = {
  online: { label: 'ONLINE', color: 'text-noc-ok', bg: 'bg-noc-ok/10', border: 'border-noc-ok/20' },
  offline: { label: 'OFFLINE', color: 'text-noc-bad', bg: 'bg-noc-bad/10', border: 'border-noc-bad/20' },
};

const versionConfig: Record<SnmpVersion, { label: string; color: string }> = {
  '1': { label: 'SNMPv1', color: 'text-noc-muted' },
  '2c': { label: 'SNMPv2c', color: 'text-noc-accent' },
  '3': { label: 'SNMPv3', color: 'text-noc-warn' },
};

export function SnmpMonitor() {
  const [devices, setDevices] = useState<SnmpDevice[]>([]);
  const [interfaces, setInterfaces] = useState<SnmpInterface[]>([]);
  const [loading, setLoading] = useState<boolean>(false);
  const [newHost, setNewHost] = useState<string>('');
  const [newCommunity, setNewCommunity] = useState<string>('public');
  const [newVersion, setNewVersion] = useState<SnmpVersion>('2c');
  const [selectedDevice, setSelectedDevice] = useState<SnmpDevice | null>(null);

  const fetchDevices = useCallback(async () => {
    setLoading(true);
    try {
      const res = await apiGet('/api/snmp/devices');
      const data = (await res.json()) as ListDevicesResponse;
      setDevices(data.devices ?? []);
      setInterfaces(data.interfaces ?? []);
    } catch (exc: unknown) {
      const err = exc as Error;
      console.warn('Gagal muat SNMP:', err.message ?? 'Gagal memuat data SNMP');
    } finally {
      setLoading(false);
    }
  }, []);

  const handleAddDevice = useCallback(async () => {
    const host = newHost.trim();
    if (!host) return;
    try {
      const res = await apiPost('/api/snmp/devices', {
        host,
        community: newCommunity,
        version: newVersion,
      });
      const data = (await res.json()) as CreateDeviceResponse;
      if (data.status === 'ok' && data.device) {
        setNewHost('');
        setNewCommunity('public');
        setNewVersion('2c');
        await fetchDevices();
      } else {
        console.warn('Gagal tambah device:', data.message);
      }
    } catch (exc: unknown) {
      const err = exc as Error;
      console.warn('Gagal tambah device:', err.message ?? 'Gagal menambah device');
    }
  }, [newHost, newCommunity, newVersion, fetchDevices]);

  const handleDeleteDevice = useCallback(async (id: string) => {
    if (!window.confirm('Hapus device SNMP ini?')) return;
    try {
      const res = await apiDelete(`/api/snmp/devices/${id}`);
      const data = (await res.json()) as DeleteResponse;
      if (data.status === 'ok') {
        await fetchDevices();
        if (selectedDevice?.id === id) {
          setSelectedDevice(null);
        }
      } else {
        console.warn('Gagal hapus device:', data.message);
      }
    } catch (exc: unknown) {
      const err = exc as Error;
      console.warn('Gagal hapus device:', err.message ?? 'Gagal menghapus device');
    }
  }, [selectedDevice, fetchDevices]);

  const handleSelectDevice = useCallback((d: SnmpDevice) => {
    setSelectedDevice(d);
  }, []);

  const formatUptime = (uptime: string) => {
    return uptime || '-';
  };

  const onlineCount = devices.filter((d) => d.status === 'online').length;
  const offlineCount = devices.filter((d) => d.status === 'offline').length;
  const avgCpu = devices.length > 0
    ? Math.round(devices.reduce((sum, d) => sum + d.cpu, 0) / devices.length)
    : 0;

  const deviceInterfaces = selectedDevice
    ? interfaces.filter((i) => i.device_id === selectedDevice.id)
    : [];

  return (
    <div className="flex-1 p-6 bg-noc-bg/20 overflow-y-auto">
      <div className="flex flex-col lg:flex-row lg:items-start justify-between gap-6 mb-6">
        <div>
          <h2 className="text-sm font-bold text-noc-text mb-1">SNMP Monitoring</h2>
          <p className="text-xs text-noc-muted">
            Pemantauan perangkat jaringan melalui SNMP v1/v2c/v3.
          </p>
        </div>
        <div className="flex gap-2">
          <button
            onClick={fetchDevices}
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
          label="Total Device"
          value={devices.length}
          icon={<Server className="w-4 h-4" />}
          color="accent"
        />
        <KPICard
          label="Online"
          value={onlineCount}
          icon={<Activity className="w-4 h-4" />}
          color="ok"
        />
        <KPICard
          label="Offline"
          value={offlineCount}
          icon={<Wifi className="w-4 h-4" />}
          color="bad"
        />
        <KPICard
          label="Avg CPU"
          value={`${avgCpu}%`}
          icon={<Monitor className="w-4 h-4" />}
          color="warn"
        />
      </div>

      {/* Form tambah device */}
      <div className="bg-noc-panel border border-noc-border rounded-lg p-4 mb-6">
        <h3 className="text-xs font-bold text-noc-text mb-3">Tambah Device SNMP Baru</h3>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          <div className="flex flex-col gap-1">
            <label className="text-[10px] font-bold text-noc-muted uppercase">Host / IP</label>
            <input
              value={newHost}
              onChange={(e) => setNewHost(e.target.value)}
              placeholder="192.168.1.1"
              className="bg-noc-bg border border-noc-border rounded px-3 py-2 text-xs text-noc-text focus:border-noc-accent focus:outline-none"
            />
          </div>
          <div className="flex flex-col gap-1">
            <label className="text-[10px] font-bold text-noc-muted uppercase">Community</label>
            <input
              value={newCommunity}
              onChange={(e) => setNewCommunity(e.target.value)}
              placeholder="public"
              className="bg-noc-bg border border-noc-border rounded px-3 py-2 text-xs text-noc-text focus:border-noc-accent focus:outline-none"
            />
          </div>
          <div className="flex flex-col gap-1">
            <label className="text-[10px] font-bold text-noc-muted uppercase">Versi</label>
            <select
              value={newVersion}
              onChange={(e) => setNewVersion(e.target.value as SnmpVersion)}
              className="bg-noc-bg border border-noc-border rounded px-3 py-2 text-xs text-noc-text focus:border-noc-accent focus:outline-none"
            >
              <option value="1">SNMPv1</option>
              <option value="2c">SNMPv2c</option>
              <option value="3">SNMPv3</option>
            </select>
          </div>
          <div className="flex items-end">
            <button
              onClick={handleAddDevice}
              disabled={loading || !newHost.trim()}
              className="w-full bg-noc-accent hover:bg-noc-accent/90 text-noc-text text-xs font-bold px-4 py-2 rounded transition-colors disabled:opacity-50"
            >
              <Plus className="w-3 h-3 mr-2" /> Tambah Device
            </button>
          </div>
        </div>
      </div>

      {/* Tabel device */}
      <div className="bg-noc-panel border border-noc-border rounded-lg overflow-hidden mb-6">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-[11px]">
            <thead>
              <tr className="bg-noc-bg/30 border-b border-noc-border">
                <th className="px-4 py-2 font-bold text-noc-muted uppercase">Nama</th>
                <th className="px-4 py-2 font-bold text-noc-muted uppercase">Host</th>
                <th className="px-4 py-2 font-bold text-noc-muted uppercase text-center">Versi</th>
                <th className="px-4 py-2 font-bold text-noc-muted uppercase text-center">CPU%</th>
                <th className="px-4 py-2 font-bold text-noc-muted uppercase text-center">RAM%</th>
                <th className="px-4 py-2 font-bold text-noc-muted uppercase text-center">Uptime</th>
                <th className="px-4 py-2 font-bold text-noc-muted uppercase text-center">Status</th>
                <th className="px-4 py-2 font-bold text-noc-muted uppercase text-center">Aksi</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-noc-border/30">
              {devices.length === 0 ? (
                <tr>
                  <td colSpan={8} className="px-4 py-8 text-center text-noc-muted">
                    Belum ada device SNMP. Tambahkan device di formulir di atas.
                  </td>
                </tr>
              ) : (
                devices.map((d) => {
                  const sc = statusConfig[d.status];
                  const vc = versionConfig[d.version];
                  return (
                    <tr
                      key={d.id}
                      className="hover:bg-noc-bg/20 transition-colors cursor-pointer group"
                      onClick={() => handleSelectDevice(d)}
                    >
                      <td className="px-4 py-3 text-noc-text">{d.name}</td>
                      <td className="px-4 py-3 font-mono text-noc-text">{d.host}</td>
                      <td className="px-4 py-3 text-center text-noc-text">{vc.label}</td>
                      <td className="px-4 py-3 text-center text-noc-text">{d.cpu}%</td>
                      <td className="px-4 py-3 text-center text-noc-text">{d.ram}%</td>
                      <td className="px-4 py-3 text-center text-noc-muted">{formatUptime(d.uptime)}</td>
                      <td className="px-4 py-3 text-center">
                        <span className={`px-2 py-0.5 rounded text-xs font-bold ${sc.color} ${sc.bg} ${sc.border}`}>
                          {sc.label}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-center">
                        <button
                          onClick={(e) => {
                            e.stopPropagation();
                            handleDeleteDevice(d.id);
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

      {/* Interface detail */}
      {selectedDevice && (
        <div className="bg-noc-panel border border-noc-border rounded-lg overflow-hidden">
          <div className="px-4 py-3 border-b border-noc-border flex items-center justify-between">
            <div>
              <h3 className="text-xs font-bold text-noc-text">
                Interface — {selectedDevice.name}
              </h3>
              <p className="text-[10px] text-noc-muted">
                {selectedDevice.host} &bull; {selectedDevice.version}
              </p>
            </div>
            <button
              onClick={() => setSelectedDevice(null)}
              className="text-xs text-noc-muted hover:text-noc-text underline"
            >
              Tutup
            </button>
          </div>
          <div className="p-4">
            <div className="overflow-x-auto max-h-64 overflow-y-auto">
              <table className="w-full text-left text-[11px]">
                <thead>
                  <tr className="bg-noc-bg/30 border-b border-noc-border">
                    <th className="px-4 py-2 font-bold text-noc-muted uppercase">Interface</th>
                    <th className="px-4 py-2 font-bold text-noc-muted uppercase text-center">RX bps</th>
                    <th className="px-4 py-2 font-bold text-noc-muted uppercase text-center">TX bps</th>
                    <th className="px-4 py-2 font-bold text-noc-muted uppercase text-center">Utilisasi</th>
                    <th className="px-4 py-2 font-bold text-noc-muted uppercase text-center">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-noc-border/30">
                  {deviceInterfaces.length === 0 ? (
                    <tr>
                      <td colSpan={5} className="px-4 py-6 text-center text-noc-muted">
                        Belum ada data interface.
                      </td>
                    </tr>
                  ) : (
                    deviceInterfaces.map((iface) => (
                      <tr key={iface.name}>
                        <td className="px-4 py-2 font-mono text-noc-text">{iface.name}</td>
                        <td className="px-4 py-2 text-center text-noc-text">{iface.rx_bps}</td>
                        <td className="px-4 py-2 text-center text-noc-text">{iface.tx_bps}</td>
                        <td className="px-4 py-2 text-center text-noc-text">{iface.utilization_pct}%</td>
                        <td className="px-4 py-2 text-center">
                          <span className={`text-xs font-bold ${iface.status === 'up' ? 'text-noc-ok' : 'text-noc-bad'}`}>
                            {iface.status.toUpperCase()}
                          </span>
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
