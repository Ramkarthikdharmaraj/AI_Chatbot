"use client";

import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import rehypeHighlight from "rehype-highlight";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

function cells(line: string): string[] {
  return line.trim().replace(/^\|/, "").replace(/\|$/, "").split("|").map(value => value.trim());
}

function numericTable(content: string): { label: string; value: number }[] | null {
  const lines = content.split("\n");
  for (let index = 0; index < lines.length - 3; index++) {
    if (!/^\s*\|?\s*:?-{3,}/.test(lines[index + 1])) continue;
    const headings = cells(lines[index]);
    if (headings.length < 2 || !lines[index].includes("|")) continue;
    const rows = [];
    for (let row = index + 2; row < lines.length && lines[row].includes("|"); row++) rows.push(cells(lines[row]));
    if (rows.length < 2 || rows.length > 12) continue;
    for (let column = 1; column < headings.length; column++) {
      const points = rows.map(row => {
        const raw = row[column]?.replace(/[,\s₹$€£%]/g, "") ?? "";
        return { label: row[0] ?? "", value: /^-?\d+(?:\.\d+)?$/.test(raw) ? Number(raw) : NaN };
      });
      if (points.every(point => point.label && Number.isFinite(point.value))) return points;
    }
  }
  return null;
}

export default function MessageContent({ content }: { content: string }) {
  const chart = numericTable(content);
  return <>
    <div className="markdown-body"><ReactMarkdown remarkPlugins={[remarkGfm]} rehypePlugins={[rehypeHighlight]} components={{
      table: ({ children }) => <div className="markdown-table-scroll"><table>{children}</table></div>,
      a: ({ href, children }) => href && /^https?:\/\//i.test(href)
        ? <a href={href} target="_blank" rel="noopener noreferrer">{children}</a> : <span>{children}</span>,
    }}>{content}</ReactMarkdown></div>
    {chart && <div className="message-chart" role="img" aria-label="Bar chart of the numeric values in the answer table">
      <strong>Visual summary</strong>
      <ResponsiveContainer width="100%" height={230}>
        <BarChart data={chart} margin={{ top: 12, right: 12, left: 0, bottom: 18 }}>
          <CartesianGrid strokeDasharray="3 3" vertical={false} />
          <XAxis dataKey="label" tick={{ fontSize: 10 }} interval={0} angle={-20} textAnchor="end" height={48} />
          <YAxis tick={{ fontSize: 10 }} width={45} />
          <Tooltip /><Bar dataKey="value" fill="#35b88b" radius={[5, 5, 0, 0]} />
        </BarChart>
      </ResponsiveContainer>
    </div>}
  </>;
}
