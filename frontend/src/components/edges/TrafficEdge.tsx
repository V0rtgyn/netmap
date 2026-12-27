import React, { useEffect, useRef, useState } from 'react';
import type { Edge } from '@xyflow/react';

interface TrafficEdgeData {
  rx_mbps?: number;
  tx_mbps?: number;
  link_status?: string;
  utilization_percent?: number;
  source_port?: string;
  target_port?: string;
}

type TrafficEdgeProps = Edge & { data: TrafficEdgeData };

export function TrafficEdge({ id, source, target, sourcePosition, targetPosition, data, selected }: TrafficEdgeProps) {
  const [pathLength, setPathLength] = useState(0);
  const [dotPos, setDotPos] = useState({ x: 0, y: 0 });
  const pathRef = useRef<SVGPathElement | null>(null);

  useEffect(() => {
    if (!pathRef.current) return;
    const len = pathRef.current.getTotalLength();
    setPathLength(len);
    let p = 0;
    const raf = () => {
      if (!pathRef.current) return;
      p = (p + 1.5) % 100;
      const pt = pathRef.current.getPointAtLength((p / 100) * len);
      setDotPos({ x: pt.x, y: pt.y });
      requestAnimationFrame(raf);
    };
    requestAnimationFrame(raf);
  }, [pathLength]);

  const status = (data.link_status || 'up').toLowerCase();
  const util = data.utilization_percent ?? 0;
  const isDown = status === 'down';
  const isDegraded = status === 'degraded' || util > 75;

  let stroke: string;
  let dasharray: string;
  if (isDown) {
    stroke = '#ef4444';
    dasharray = '7,7';
  } else if (isDegraded) {
    stroke = '#eab308';
    dasharray = '10,4';
  } else {
    stroke = '#22c55e';
    dasharray = '5,3';
  }

  const x1 = sourcePosition.x;
  const y1 = sourcePosition.y;
  const x2 = targetPosition.x;
  const y2 = targetPosition.y;
  const midX = (x1 + x2) / 2;
  const midY = (y1 + y2) / 2;
  const d = `M ${x1} ${y1} C ${midX} ${y1}, ${midX} ${y2}, ${x2} ${y2}`;

  const rx = data.rx_mbps ?? 0;
  const tx = data.tx_mbps ?? 0;
  const fmt = (v: number) => (v >= 1000 ? `${(v / 1000).toFixed(1)} Gbps` : `${v.toFixed(1)} Mbps`);

  return (
    <svg
      className="w-full h-full"
      style={{ overflow: 'visible', pointerEvents: selected ? 'auto' : 'none' }}
      width="100%"
      height="100%"
    >
      <defs>
        <marker
          id={`arrow-${id}`}
          viewBox="0 0 10 10"
          refX="9"
          refY="5"
          markerWidth="7"
          markerHeight="7"
          orient="auto-start-reverse"
        >
          <path d="M 0 0 L 10 5 L 0 10 z" fill={stroke} />
        </marker>
      </defs>

      {/* Garis koneksi */}
      <path
        ref={pathRef}
        id={`path-${id}`}
        d={d}
        fill="none"
        stroke={stroke}
        strokeWidth={selected ? 3 : 2}
        strokeDasharray={dasharray}
        style={{
          strokeDashoffset: isDown ? 0 : -20,
          animation: isDown ? 'none' : 'dashflow 2s linear infinite',
        }}
        markerEnd={`url(#arrow-${id})`}
      />

      {/* Titik aliran trafik */}
      {pathLength > 0 && !isDown && (
        <circle
          cx={dotPos.x}
          cy={dotPos.y}
          r={3.5}
          fill={stroke}
          className="drop-shadow-[0_0_6px_rgba(34,197,94,0.8)]"
        />
      )}

      {/* Label throughput di tengah */}
      <text
        x={midX}
        y={midY - 8}
        textAnchor="middle"
        fontSize="10"
        fill={selected ? stroke : '#94a3b8'}
        fontWeight="600"
        pointerEvents="none"
      >
        ↓ {fmt(rx)} / ↑ {fmt(tx)}
      </text>

      {/* Label port di ujung garis */}
      <text x={x1} y={y1 - 6} textAnchor="middle" fontSize="9" fill="#64748b" pointerEvents="none">
        {data.source_port || ''}
      </text>
      <text x={x2} y={y2 + 16} textAnchor="middle" fontSize="9" fill="#64748b" pointerEvents="none">
        {data.target_port || ''}
      </text>
    </svg>
  );
}
