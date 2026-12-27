import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  ReactFlow,
  Controls,
  Background,
  useNodesState,
  useEdgesState,
  addEdge,
  ConnectionMode,
  Node,
  Edge,
  Position,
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
import { Plus, Search, RefreshCw, Layout, Lock, Filter, Zebra, Wifi, Monitor, LayoutGrid } from 'lucide-react';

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

const nodeTypesList = [
  { value: 'all', label: 'Semua' },
  { value: 'router', label: 'Router / Switch' },
  { value: 'proxmox_host', label: 'Host Proxmox' },
  { value: 'bridge', label: 'Bridge / VLAN' },
  { value: 'vm', label: 'VM' },
  { value: 'lxc', label: 'LXC' },
];

export default function App() {
  const [nodes, setNodes, onNodesChange] = useNodesState([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState([]);
  const [filter, setFilter] = useState<string>('all');
  const [search, setSearch] = useState<string>('');
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [lockLayout, setLockLayout] = useState<boolean>(false);
  const [layoutPositions, setLayoutPositions] = useState<Record<string, { x: number; y: number }>>({});
  const [autoArrange, setAutoArrange] = useState<boolean>(false);
  const [forceRefresh, setForceRefresh] = useState<number>(0);
  const [sidebarNode, setSidebarNode] = useState<Node | null>(null);
  const [sidebarEdge, setSidebarEdge] = useState<Edge | null>(null);
  const { topology, connected } = useTopologyWS();

  const nodeTypesRef = useRef(nodeTypes);
  const edgeTypesRef = useRef(edgeTypes);

  // Terapkan filter & pencarian ke nodes yang ditampilkan
  const filteredNodes = useMemo(() => {
    if (!topology) return [];
    const q = search.toLowerCase();
    return topology.nodes.filter((n) => {
      const typeMatch = filter === 'all' || n.type === filter;
      const text = `${n.label} ${JSON.stringify(n.data)}`.toLowerCase();
      const searchMatch = !q || text.includes(q) || n.data.ip?.toString().toLowerCase().includes(q) || n.data.mac?.toString().toLowerCase().includes(q);
      return typeMatch && searchMatch;
    });
  }, [topology, filter, search]);

  // Sinkronisasi topology dari WebSocket -> nodes/edges state
  useEffect(() => {
    if (!topology) return;
    const nextNodes = topology.nodes.map((n) => ({
      id: n.id,
      type: n.type,
      position: n.position
        ? { x: n.position.x, y: n.position.y }
        : layoutPositions[n.id] ?? { x: 0, y: 0 },
      data: {
        label: n.label,
        ...n.data,
      },
    }));
    const nextEdges = topology.edges.map((e) => ({
      id: e.id,
      source: e.source,
      target: e.target,
      label: e.label ?? '',
      type: 'traffic',
      data: e.data,
      animated: true,
    }));
    setNodes(nextNodes);
    setEdges(nextEdges);
    // Simpan updated_at untuk referensi
  }, [topology, forceRefresh, layoutPositions, setNodes, setEdges]);

  // Auto arrange dengan Dagre
  const autoArrangeNodes = useCallback(() => {
    const arranged = dagreLayout(nodes, edges);
    const next: Record<string, { x: number; y: number }> = {};
    arranged.forEach((n) => {
      if (n.position) next[n.id] = n.position;
    });
    setLayoutPositions(next);
    setNodes(arranged.map((n) => ({ ...n, position: n.position })));
  }, [nodes, edges, setNodes, setLayoutPositions]);

  useEffect(() => {
    if (autoArrange) {
      autoArrangeNodes();
      setAutoArrange(false);
    }
  }, [autoArrange, autoArrangeNodes]);

  // Simpan layout ke backend saat node digeser
  const onNodeDragStop = useCallback(
    (event: any, node: Node) => {
      if (lockLayout) return;
      const pos = node.position;
      setLayoutPositions((prev) => ({ ...prev, [node.id]: pos }));
      fetch('/api/layout', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify([{ node_id: node.id, x: pos.x, y: pos.y }]),
      }).catch(() => {});
    },
    [lockLayout, setLayoutPositions]
  );

  const handleConnect = useCallback(
    (params: { source: string; target: string }) => {
      setEdges((eds) => addEdge({ ...params, type: 'traffic', animated: true, data: {} }, eds));
    },
    [setEdges]
  );

  const onInit = useCallback(
    (_instance: any) => {
      // Posisi awal: gunakan layout tersimpan jika ada, biarkan React Flow handle sisanya
    },
    []
  );

  const selectedNode = nodes.find((n) => n.id === selectedId);
  const selectedEdgeObj = edges.find((e) => e.id === selectedId);

  return (
    <div className="flex h-screen overflow-hidden">
      {/* Toolbar kiri */}
      <aside className="w-72 bg-noc-panel border-r border-noc-border flex flex-col z-20">
        <div className="p-4 border-b border-noc-border">
          <div className="flex items-center gap-2">
            <Wifi className="w-5 h-5 text-noc-warn" />
            <h1 className="font-bold text-noc-text text-sm tracking-wide">NetMap</h1>
            <span className={`ml-auto px-2 py-0.5 rounded text-xs ${connected ? 'text-noc-ok bg-noc-ok/10' : 'text-noc-muted bg-noc-border'}`}>
              {connected ? 'Live' : 'Reconnecting...'}
            </span>
          </div>
          <p className="text-xs text-noc-muted mt-1">Topologi jaringan realtime</p>
        </div>

        <div className="p-4 space-y-3">
          <div className="relative">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-noc-muted" />
            <input
              className="w-full pl-9 pr-3 py-2 bg-noc-bg border border-noc-border rounded text-sm text-noc-text focus:outline-none focus:ring-1 focus:ring-noc-warn"
              placeholder="Cari nama, IP, MAC…"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>

          <div className="flex items-center gap-2">
            <Filter className="w-4 h-4 text-noc-muted" />
            <select
              value={filter}
              onChange={(e) => setFilter(e.target.value)}
              className="flex-1 bg-noc-bg border border-noc-border rounded py-2 text-sm text-noc-text focus:outline-none focus:ring-1 focus:ring-noc-warn"
            >
              {nodeTypesList.map((t) => (
                <option key={t.value} value={t.value}>
                  {t.label}
                </option>
              ))}
            </select>
          </div>

          <div className="grid grid-cols-2 gap-2">
            <button
              onClick={() => setAutoArrange(true)}
              disabled={lockLayout}
              className={`flex items-center gap-2 py-2 rounded text-sm border transition ${
                lockLayout ? 'border-noc-border text-noc-muted opacity-50' : 'border-noc-warn bg-noc-warn/10 text-noc-warn'
              }`}
            >
              <Layout className="w-4 h-4" /> Auto Arrange
            </button>
            <button
              onClick={() => setForceRefresh((x) => x + 1)}
              className="flex items-center gap-2 py-2 rounded text-sm border border-noc-warn bg-noc-warn/10 text-noc-warn"
            >
              <RefreshCw className="w-4 h-4" /> Force Refresh
            </button>
          </div>

          <div className="flex items-center gap-2 py-2">
            <Lock className="w-4 h-4 text-noc-muted" />
            <span className="text-sm text-noc-text">Lock Layout</span>
            <button
              onClick={() => setLockLayout((v) => !v)}
              className={`ml-auto p-1.5 rounded border transition ${
                lockLayout ? 'border-noc-warn text-noc-warn bg-noc-warn/20' : 'border-noc-border text-noc-muted'
              }`}
              title={lockLayout ? 'Buka kunci tata letak' : 'Kunci tata letak'}
            >
              {lockLayout ? <Lock className="w-4 h-4 fill-current" /> : <Lock className="w-4 h-4" />}
            </button>
          </div>
        </div>
      </aside>

      {/* Area kerja React Flow */}
      <main className="flex-1 relative overflow-hidden">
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
          fitViewOnInit={true}
          panOnScroll={true}
          minZoom={0.3}
          maxZoom={2}
          defaultZoom={1}
        >
          <Controls position="top-right" />
          <Background variant="dots" gap={16} size={1} />
        </ReactFlow>

        {/* Overlay pencarian focus */}
        {search && (
          <div className="absolute bottom-4 right-4 bg-noc-panel border border-noc-border rounded-lg p-4 shadow-2xl z-30">
            <h3 className="text-xs font-bold text-noc-warn mb-2">Pencarian</h3>
            <p className="text-xs text-noc-text">Menampilkan {filteredNodes.length} node cocok</p>
            <button
              onClick={() => setSearch('')}
              className="mt-3 text-xs underline text-noc-muted hover:text-noc-text"
            >
              Hapus filter
            </button>
          </div>
        )}
      </main>

      {/* Sidebar detail kanan */}
      <SidebarDetail
        node={selectedNode ?? null}
        edge={selectedEdgeObj ?? null}
        onClose={() => {
          setSidebarNode(null);
          setSidebarEdge(null);
          setSelectedId(null);
        }}
      />
    </div>
  );
}
