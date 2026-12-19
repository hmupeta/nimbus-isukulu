/** Small, dependency-free charts. Colours follow the product palette. */
const PAL = ["#2F5597", "#F5B700", "#059669", "#be123c", "#7c3aed", "#0891b2", "#64748b"];

export function BarChart({ data, valueKey = "value", labelKey = "label", height = 220, max, unit = "" }) {
  const top = max ?? Math.max(1, ...data.map((d) => Number(d[valueKey]) || 0));
  const w = Math.max(360, data.length * 64), pad = 34, bw = (w - pad * 2) / Math.max(1, data.length) * 0.62;
  return (
    <svg viewBox={`0 0 ${w} ${height + 46}`} width="100%" role="img" aria-label="Bar chart">
      {[0, 0.25, 0.5, 0.75, 1].map((t) => (
        <g key={t}><line x1={pad} x2={w - pad / 2} y1={height - t * height + 10} y2={height - t * height + 10} stroke="#eef2f7" />
          <text x={pad - 6} y={height - t * height + 14} fontSize="10" textAnchor="end" fill="#94a3b8">{Math.round(top * t)}</text></g>
      ))}
      {data.map((d, i) => {
        const v = Number(d[valueKey]) || 0, h = (v / top) * height, x = pad + i * ((w - pad * 2) / data.length) + 6;
        return (
          <g key={i}>
            <rect x={x} y={height - h + 10} width={bw} height={Math.max(h, 0)} rx="6" fill={PAL[i % PAL.length]} opacity="0.92"><title>{`${d[labelKey]}: ${v}${unit}`}</title></rect>
            <text x={x + bw / 2} y={height - h + 4} fontSize="11" textAnchor="middle" fill="#334155" fontWeight="600">{v}{unit}</text>
            <text x={x + bw / 2} y={height + 30} fontSize="11" textAnchor="middle" fill="#64748b">{String(d[labelKey]).slice(0, 12)}</text>
          </g>
        );
      })}
    </svg>
  );
}

export function LineChart({ data, xKey = "label", yKey = "value", height = 200 }) {
  const pts = data.filter((d) => d[yKey] != null);
  const w = Math.max(360, data.length * 70), pad = 36;
  if (pts.length === 0) return <p className="muted">No data yet.</p>;
  const x = (i) => pad + (i * (w - pad * 2)) / Math.max(1, data.length - 1);
  const y = (v) => height - (Number(v) / 100) * height + 12;
  const path = data.map((d, i) => (d[yKey] == null ? null : `${i === 0 ? "M" : "L"}${x(i)},${y(d[yKey])}`)).filter(Boolean).join(" ");
  return (
    <svg viewBox={`0 0 ${w} ${height + 50}`} width="100%" role="img" aria-label="Line chart">
      {[0, 50, 100].map((t) => <g key={t}><line x1={pad} x2={w - pad / 2} y1={y(t)} y2={y(t)} stroke="#eef2f7" /><text x={pad - 6} y={y(t) + 4} fontSize="10" textAnchor="end" fill="#94a3b8">{t}%</text></g>)}
      <path d={path} fill="none" stroke="#2F5597" strokeWidth="3" strokeLinejoin="round" strokeLinecap="round" />
      {data.map((d, i) => d[yKey] == null ? null : (
        <g key={i}><circle cx={x(i)} cy={y(d[yKey])} r="5" fill="#fff" stroke="#2F5597" strokeWidth="2.5"><title>{`${d[xKey]}: ${d[yKey]}%`}</title></circle>
          <text x={x(i)} y={height + 32} fontSize="10" textAnchor="middle" fill="#64748b">{String(d[xKey]).slice(5)}</text></g>
      ))}
    </svg>
  );
}

export function Donut({ parts, size = 170 }) {
  const total = parts.reduce((s, p) => s + p.value, 0) || 1;
  let acc = 0; const r = 60, c = 2 * Math.PI * r;
  return (
    <div className="donut-wrap">
      <svg width={size} height={size} viewBox="0 0 160 160" role="img" aria-label="Breakdown">
        <circle cx="80" cy="80" r={r} fill="none" stroke="#f1f5f9" strokeWidth="22" />
        {parts.map((p, i) => { const len = (p.value / total) * c; const el = <circle key={i} cx="80" cy="80" r={r} fill="none" stroke={PAL[i % PAL.length]} strokeWidth="22" strokeDasharray={`${len} ${c - len}`} strokeDashoffset={-acc} transform="rotate(-90 80 80)"><title>{`${p.label}: ${p.value}`}</title></circle>; acc += len; return el; })}
        <text x="80" y="84" textAnchor="middle" fontSize="20" fontWeight="700" fill="#0f172a">{total === 1 && parts.every((p) => p.value === 0) ? 0 : parts.reduce((s, p) => s + p.value, 0)}</text>
      </svg>
      <ul className="legend">{parts.map((p, i) => <li key={i}><span style={{ background: PAL[i % PAL.length] }} />{p.label} <b>{p.value}</b></li>)}</ul>
    </div>
  );
}
