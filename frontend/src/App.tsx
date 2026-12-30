import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  ReactFlow,
  Controls,
  Background,
  useNodesState,
  useEdgesState,
  useReactFlow,
  addEdge,
  ConnectionMode,
  Node,
  Edge,
} from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import { dagreLayout } from './lib/flow';
import { useTopologyWS } from './lib/websocket';
import { Toolbar } from './components/Toolbar';
import { SidebarDetail } from './components/SidebarDetail';
import { RouterNode } from './components/nodes/RouterNode';
import { ProxmoxNode } from './components/nodes/ProxmoxNode';
import { BridgeNode } from './components/nodes/BridgeNode';
import { VMNode } from './components/nodes/VMNode';
import { LXCNode } from './components/nodes/LXCNode';
import { TrafficEdge } from './components/edges/TrafficEdge';
import { WebsiteMonitoring } from './components/WebsiteMonitoring';
import { BgpNetMon } from './components/BgpNetMon';
import { EndpointAgents } from './components/EndpointAgents';
import { DnsManager } from './components/DnsManager';
import { ConfigBackup } from './components/ConfigBackup';
import { SnmpMonitor } from './components/SnmpMonitor';
import { KPICard } from './components/KPICard';
import { Plus, Search, RefreshCw, Layout, Lock, Filter, Wifi, Monitor, LayoutGrid, Globe, Network, Activity, Server, Terminal } from 'lucide-react';

const nodeTypes: Record<string, React.ComponentType<any>> = {
  router: RouterNode,
  proxmox_host: ProxmoxNode,
  bridge: BridgeNode,
  vm: VMNode,
  lxc: LXCNode,
};

const edgeTypes: Record<string, React.ComponentType<any>> = {
  traffic: TrafficEdge,
};

type View =
  | 'topology'
  | 'website-monitoring'
  | 'bgp-netmon'
  | 'endpoint-agents'
  | 'dns-management'
  | 'config-backup'
  | 'snmp-monitor';

export default function App() {
  const [nodes, setNodes, onNodesChange] = useNodesState<Node>([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState<Edge>([]);
  const reactFlowInstance = useReactFlow();
  const [filter, setFilter] = useState<string>('all');
  const [search, setSearch] = useState<string>('');
  const [vlanFilter, setVlanFilter] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [lockLayout, setLockLayout] = useState<boolean>(false);
  const [layoutPositions, setLayoutPositions] = useState<Record<string, { x: number; y: number }>>({});
  const [autoArrange, setAutoArrange] = useState<boolean>(false);
  const [forceRefresh, setForceRefresh] = useState<number>(0);
  const [sidebarNode, setSidebarNode] = useState<Node | null>(null);
  const [sidebarEdge, setSidebarEdge] = useState<Edge | null>(null);
  const [muted, setMuted] = useState<boolean>(false);
  const [view, setView] = useState<View>('topology');
  const { topology, connected } = useTopologyWS();

  const nodeTypesRef = useRef(nodeTypes);
  const edgeTypesRef = useRef(edgeTypes);

  const filteredNodes = useMemo(() => {
    if (!topology) return [];
    const q = search.toLowerCase();
    return nodes.filter((n) => {
      const typeMatch = filter === 'all' || n.type === filter;
      const text = `${n.data.label ?? ''} ${JSON.stringify(n.data)}`.toLowerCase();
      const searchMatch =
        !q ||
        text.includes(q) ||
        String(n.data.ip ?? '').toLowerCase().includes(q) ||
        String(n.data.mac ?? '').toLowerCase().includes(q);

      let vlanMatch = true;
      if (vlanFilter) {
        const vlans: number[] | undefined = n.data.vlans as number[] | undefined;
        vlanMatch = Array.isArray(vlans) && vlans.includes(Number(vlanFilter));
      }
      return typeMatch && searchMatch && vlanMatch;
    });
  }, [nodes, filter, search, vlanFilter]);

  useEffect(() => {
    if (!topology) return;
    const nextNodes: Node[] = topology.nodes.map((n) => ({
      id: n.id,
      type: n.type,
      position: n.position
        ? { x: n.position.x, y: n.position.y }
        : layoutPositions[n.id] ?? { x: 0, y: 0 },
      data: {
        label: n.label,
        ...n.data,
      },
    })) as Node[];
    const nextEdges: Edge[] = topology.edges.map((e) => ({
      id: e.id,
      source: e.source,
      target: e.target,
      label: e.label ?? '',
      type: 'traffic',
      data: e as Record<string, unknown>,
      animated: true,
    })) as Edge[];
    setNodes(nextNodes);
    setEdges(nextEdges);
  }, [topology, forceRefresh, layoutPositions, setNodes, setEdges]);

  const autoArrangeNodes = useCallback(() => {
    const arranged = dagreLayout(nodes, edges);
    const next: Record<string, { x: number; y: number }> = {};
    arranged.forEach((n) => {
      if (n.position) next[n.id] = n.position;
    });
    setLayoutPositions(next);
    setNodes(arranged.map((n) => ({ ...n, position: n.position! })) as Node[]);
  }, [nodes, edges, setNodes, setLayoutPositions]);

  useEffect(() => {
    if (autoArrange) {
      autoArrangeNodes();
      setAutoArrange(false);
    }
  }, [autoArrange, autoArrangeNodes]);

  const onNodeDragStop = useCallback(
    (event: any, node: Node) => {
      if (lockLayout) return;
      const pos = node.position;
      setLayoutPositions((prev) => ({ ...prev, [node.id]: pos }));
      fetch('/api/layout', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ [node.id]: { x: pos.x, y: pos.y } }),
      }).catch(() => {});
    },
    [lockLayout, setLayoutPositions]
  );

  const onZoomToSearch = useCallback(() => {
    if (!search || !reactFlowInstance) return;
    const q = search.toLowerCase();
    const target = filteredNodes.find(
      (n) =>
        String(n.data.label ?? '').toLowerCase().includes(q) ||
        String(n.data.ip ?? '').toLowerCase().includes(q) ||
        String(n.data.mac ?? '').toLowerCase().includes(q)
    );
    if (target) {
      reactFlowInstance.fitView({
        nodes: [target],
        duration: 600,
        padding: 0.2,
      });
      setSelectedId(target.id);
    }
  }, [search, reactFlowInstance, filteredNodes]);

  const handleConnect = useCallback(
    (params: { source: string; target: string }) => {
      setEdges((eds) =>
        addEdge({
          ...params,
          id: `e-${params.source}-${params.target}`,
          type: 'traffic',
          animated: true,
          data: {},
        }, eds)
      );
    },
    [setEdges]
  );

  const onInit = useCallback(
    (_instance: any) => {
    },
    []
  );

  const handleAutoArrange = useCallback(() => {
    setAutoArrange(true);
    fetch('/api/layout/reset', { method: 'POST' }).catch(() => {});
  }, []);

  const handleToggleMute = useCallback(async () => {
    try {
      const res = await fetch('/api/alerts/mute', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ mute: !muted }),
      });
      const data = await res.json();
      setMuted(!!data.muted);
    } catch (e) {
      setMuted((prev) => !prev);
    }
  }, [muted]);

  const handleTestAlert = useCallback(async () => {
    try {
      await fetch('/api/alerts/test', { method: 'POST' });
    } catch (e) {
      console.warn('Gagal kirim alert tes:', e);
    }
  }, []);

  const selectedNode = nodes.find((n) => n.id === selectedId);
  const selectedEdgeObj = edges.find((e) => e.id === selectedId);

  const renderView = () => {
    switch (view) {
      case 'topology': {
        return (
          <div className="flex-1 relative overflow-hidden">
            <ReactFlow
              nodes={filteredNodes}
              edges={edges}
              onNodesChange={onNodesChange}
              onEdgesChange={onEdgesChange}
              onConnect={handleConnect}
              onInit={onInit}
              onNodeDragStop={onNodeDragStop}
              onNodeClick={(_e, node) => {
                setSelectedId(node.id);
                setSidebarNode(node);
                setSidebarEdge(null);
              }}
              onEdgeClick={(_e, edge) => {
                setSelectedId(edge.id);
                setSidebarEdge(edge);
                setSidebarNode(null);
              }}
              nodeTypes={nodeTypesRef.current}
              edgeTypes={edgeTypesRef.current}
              connectionMode={ConnectionMode.Loose}
              panOnScroll={true}
              minZoom={0.3}
              maxZoom={2}
            >
              <Controls position="top-right" />
              <Background variant={('dots' as any)} gap={16} size={1} />
            </ReactFlow>
            {search && (
              <div className="absolute bottom-4 right-4 bg-noc-panel border border-noc-border rounded-lg p-4 shadow-2xl z-30 animate-in fade-in slide-in-from-right-4 duration-300">
                <h3 className="text-xs font-bold text-noc-warn mb-2 flex items-center gap-2">
                  <Search className="w-3 h-3" /> Pencarian
                </h3>
                <p className="text-xs text-noc-text">
                  Menampilkan <span className="font-bold text-noc-warn">{filteredNodes.length}</span> node cocok
                </p>
                <button
                  onClick={() => setSearch('')}
                  className="mt-3 text-xs underline text-noc-muted hover:text-noc-text"
                >
                  Hapus filter
                </button>
              </div>
            )}
          </div>
        );
      }
      case 'website-monitoring':
        return <WebsiteMonitoring />;
      case 'bgp-netmon':
        return <BgpNetMon />;
      case 'endpoint-agents':
        return <EndpointAgents />;
      case 'dns-management':
        return <DnsManager />;
      case 'config-backup':
        return <ConfigBackup />;
      case 'snmp-monitor':
        return <SnmpMonitor />;
      default:
        return null;
    }
  };

  return (
    <div className="flex h-screen overflow-hidden">
      {/* Sidebar kiri */}
      <aside className="w-56 bg-noc-panel border-r border-noc-border flex flex-col">
        <div className="flex items-center justify-between h-14 px-3 border-b border-noc-border">
          <div className="flex items-center gap-2">
            <Layout className="w-5 h-5 text-noc-accent" />
            <span className="font-bold text-noc-text text-sm tracking-wide">NetMap</span>
          </div>
        </div>
        <nav className="flex-1 py-4 overflow-y-auto">
          <div className="px-3 space-y-1">
            {[
              { label: 'Dashboard', icon: <Layout className="w-4 h-4" />, value: 'topology' as View },
              { label: 'Website Monitoring', icon: <Globe className="w-4 h-4" />, value: 'website-monitoring' as View },
              { label: 'BGP NetMon', icon: <Network className="w-4 h-4" />, value: 'bgp-netmon' as View },
              { label: 'Endpoint Agents', icon: <Activity className="w-4 h-4" />, value: 'endpoint-agents' as View },
              { label: 'DNS Management', icon: <Terminal className="w-4 h-4" />, value: 'dns-management' as View },
              { label: 'Config Backup', icon: <Server className="w-4 h-4" />, value: 'config-backup' as View },
              { label: 'SNMP Monitor', icon: <Wifi className="w-4 h-4" />, value: 'snmp-monitor' as View },
            ].map((item) => {
              const active = view === item.value;
              return (
                <button
                  key={item.value}
                  onClick={() => setView(item.value)}
                  className={`flex items-center gap-3 px-3 py-2 rounded-lg text-xs font-medium transition ${
                    active
                      ? 'bg-noc-bg/30 border-r-2 border-noc-accent text-noc-accent'
                      : 'text-noc-muted hover:bg-noc-bg/10 hover:text-noc-text'
                  }`}
                >
                  <div className="w-8 flex items-center">{item.icon}</div>
                  <span>{item.label}</span>
                </button>
              );
            })}
          </div>
        </nav>
      </aside>

      {/* Toolbar atas */}
      <Toolbar
        connected={connected}
        filter={filter}
        onFilterChange={setFilter}
        search={search}
        onSearchChange={setSearch}
        onZoomToSearch={onZoomToSearch}
        onAutoArrange={handleAutoArrange}
        onForceRefresh={() => setForceRefresh((x) => x + 1)}
        onToggleLock={() => setLockLayout((v) => !v)}
        lockLayout={lockLayout}
        vlanFilter={vlanFilter}
        onVlanFilterChange={setVlanFilter}
        muted={muted}
        onToggleMute={handleToggleMute}
        onTestAlert={handleTestAlert}
      />

      {/* Area kerja */}
      <main className="flex-1 relative overflow-hidden">
        {renderView()}
      </main>

      {/* Sidebar detail kanan */}
      {view === 'topology' && (
        <SidebarDetail
          node={selectedNode ?? null}
          edge={selectedEdgeObj ?? null}
          onClose={() => {
            setSidebarNode(null);
            setSidebarEdge(null);
            setSelectedId(null);
          }}
        />
      )}
    </div>
  );
}
