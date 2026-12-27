import dagre from 'dagre';
import type { Node, Edge } from '@xyflow/react';

export interface NodeWithPosition extends Node {
  position?: { x: number; y: number };
}

/**
 * Jalankan auto-layout Dagre pada nodes/edges. Mengembalikan node dengan posisi baru.
 * Dirankir ke kanan (LR) agar topologi jaringan mudah dibaca dari kiri ke kanan.
 */
export function dagreLayout(nodes: NodeWithPosition[], edges: Edge[]): NodeWithPosition[] {
  const g = new dagre.graphlib.Graph().setGraph({
    rankdir: 'LR',
    nodesep: 60,
    ranksep: 100,
    marginx: 40,
    marginy: 40,
  });

  nodes.forEach((n) => {
    g.setNode(n.id, { width: 220, height: 90 });
  });

  edges.forEach((e) => {
    if (g.hasNode(e.source) && g.hasNode(e.target)) {
      g.setEdge(e.source, e.target);
    }
  });

  try {
    dagre.layout(g);
  } catch (e) {
    console.warn('Dagre layout gagal:', e);
    return nodes;
  }

  return nodes.map((n) => {
    const node = g.node(n.id);
    if (!node) return n;
    return { ...n, position: { x: node.x - 110, y: node.y - 45 } };
  });
}
