import { SENTIMENT_COLORS, countryCodeToFlag, labelToBadge, timeAgo } from '../utils/sentiment';

export default function HeadlineCard({ headline, highlight = false, index = 0 }) {
  const color = SENTIMENT_COLORS[headline.label] || SENTIMENT_COLORS.neutral;

  return (
    <a
      href={headline.url}
      target="_blank"
      rel="noreferrer"
      className={`headline-in block rounded-xl border border-white/10 bg-white/5 p-3 transition ${
        highlight ? 'shadow-[0_0_26px_rgba(255,255,255,0.24)]' : 'hover:bg-white/10'
      }`}
      style={{ animationDelay: `${Math.min(index, 10) * 45}ms` }}
    >
      <div className="flex gap-3">
        <div className="w-1 rounded-full" style={{ backgroundColor: color }} />

        <div className="min-w-0 flex-1">
          <p className="headline-title text-sm font-medium text-white">{headline.title}</p>

          <div className="mt-2 flex flex-wrap items-center gap-2 text-xs text-white/60">
            <span>{headline.source}</span>
            <span>{countryCodeToFlag(headline.country)}</span>
            <span>{timeAgo(headline.published)}</span>
            <span className="rounded-full px-2 py-0.5" style={{ backgroundColor: `${color}33`, color }}>
              {labelToBadge(headline.label)}
            </span>
          </div>
        </div>
      </div>
    </a>
  );
}
