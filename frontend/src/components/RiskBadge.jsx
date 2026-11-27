import { RISK_STYLE } from '../api';

export default function RiskBadge({ level, withStatus = false }) {
  const s = RISK_STYLE[level];
  if (!s) return null;
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-semibold text-white ${s.bg}`}>
      <span className="h-1.5 w-1.5 rounded-full bg-white/90" />
      {level}
      {withStatus && <span className="font-normal opacity-90">· {s.status}</span>}
    </span>
  );
}
