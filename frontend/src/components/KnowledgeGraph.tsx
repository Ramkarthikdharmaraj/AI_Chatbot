"use client";

import { useMemo, useState } from "react";
import { Analytics } from "@/lib/api";

type Node = Analytics["graph"]["nodes"][number];

export default function KnowledgeGraph({ graph }: { graph: Analytics["graph"] }) {
  const [selected, setSelected] = useState<Node | null>(null);
  const layout = useMemo(() => {
    const docs = graph.nodes.filter(node => node.kind === "document").slice(0, 4);
    const positions = new Map<string, { x: number; y: number }>();
    docs.forEach((doc, index) => {
      const y = 55 + index * 76;
      positions.set(doc.id, { x: 130, y });
      graph.edges.filter(edge => edge.source === doc.id).slice(0, 3).forEach((edge, sectionIndex, all) => {
        positions.set(edge.target, { x: 425, y: y + (sectionIndex - (all.length - 1) / 2) * 21 });
      });
    });
    return { nodes: graph.nodes.filter(node => positions.has(node.id)),
      edges: graph.edges.filter(edge => positions.has(edge.source) && positions.has(edge.target)), positions };
  }, [graph]);

  if (layout.nodes.length === 0) return <div className="empty-chart">Upload documents to see how their sections connect.</div>;
  return <div className="graph-wrap">
    <svg viewBox="0 0 640 350" role="img" aria-label="Interactive graph connecting documents to their sections">
      <defs><linearGradient id="graphLine" x1="0" x2="1"><stop stopColor="#52c9a6" stopOpacity=".8" /><stop offset="1" stopColor="#8d8cf7" stopOpacity=".5" /></linearGradient></defs>
      {layout.edges.map(edge => {
        const start = layout.positions.get(edge.source)!;
        const end = layout.positions.get(edge.target)!;
        const highlighted = selected === null || selected.id === edge.source || selected.id === edge.target;
        return <path key={`${edge.source}-${edge.target}`} d={`M ${start.x + 29} ${start.y} C 265 ${start.y}, 270 ${end.y}, ${end.x - 14} ${end.y}`}
          stroke="url(#graphLine)" strokeWidth={highlighted ? 1.7 : 1} opacity={highlighted ? .85 : .2} fill="none" />;
      })}
      {layout.nodes.map(node => {
        const point = layout.positions.get(node.id)!;
        const doc = node.kind === "document";
        const highlighted = selected === null || selected.id === node.id || graph.edges.some(edge =>
          (edge.source === selected?.id && edge.target === node.id) || (edge.target === selected?.id && edge.source === node.id));
        return <g key={node.id} role="button" tabIndex={0} aria-label={`${doc ? "Document" : "Section"}: ${node.label}`}
          onClick={() => setSelected(node)} onKeyDown={event => { if (event.key === "Enter" || event.key === " ") { event.preventDefault(); setSelected(node); } }}
          className="graph-node" opacity={highlighted ? 1 : .35}>
          <circle cx={point.x} cy={point.y} r={doc ? 25 : 9} fill={doc ? "#1baf89" : "#9a96f7"} fillOpacity={doc ? .18 : .22} />
          <circle cx={point.x} cy={point.y} r={doc ? 13 : 5} fill={doc ? "#30c99c" : "#aaa6ff"} />
          <text x={doc ? point.x + 35 : point.x + 18} y={point.y + 4} className="graph-text">
            {node.label.length > 24 ? `${node.label.slice(0, 22)}…` : node.label}
          </text>
        </g>;
      })}
    </svg>
    <div className="graph-detail">{selected ? <><span className="graph-detail-dot" />
      <strong>{selected.label}</strong><span>{selected.kind === "document" ? `${selected.weight} indexed chunks` : "Document section"}</span></>
      : <span>Select a node to explore the map</span>}</div>
  </div>;
}
