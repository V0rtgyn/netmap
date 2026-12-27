import { useEffect, useState, useCallback } from 'react';

export type TopologyData = {
  nodes: Array<{
    id: string;
    type: string;
    label: string;
    data: Record<string, unknown>;
    position?: { x: number; y: number };
  }>;
  edges: Array<{
    id: string;
    source: string;
    target: string;
    label?: string;
    data: Record<string, unknown>;
  }>;
  updated_at?: string | null;
};

export function useTopologyWS(url: string = import.meta.env.VITE_WS_URL || 'ws://localhost:8000/ws/topology') {
  const [topology, setTopology] = useState<TopologyData | null>(null);
  const [connected, setConnected] = useState(false);

  const setTopologyCb = useCallback((data: unknown) => {
    setTopology(data as TopologyData);
  }, []);

  useEffect(() => {
    let ws: WebSocket | null = null;
    let reconnectTimer: ReturnType<typeof setTimeout> | null = null;

    const connect = () => {
      try {
        ws = new WebSocket(url);
        ws.onopen = () => {
          setConnected(true);
          if (reconnectTimer) { clearTimeout(reconnectTimer); reconnectTimer = null; }
        };
        ws.onmessage = (event) => {
          try {
            const data = JSON.parse(event.data);
            setTopologyCb(data);
          } catch (e) {
            console.warn('Gagal parse pesan WebSocket:', e);
          }
        };
        ws.onclose = () => {
          setConnected(false);
          ws = null;
          reconnectTimer = setTimeout(connect, 3000);
        };
        ws.onerror = () => {
          setConnected(false);
          ws?.close();
        };
      } catch (e) {
        setConnected(false);
        reconnectTimer = setTimeout(connect, 3000);
      }
    };

    connect();

    return () => {
      if (reconnectTimer) clearTimeout(reconnectTimer);
      ws?.close();
    };
  }, [url, setTopologyCb]);

  return { topology, connected };
}
