import { SENTIMENT_COLORS } from '../utils/sentiment';

export default function TickerBar({ headlines = [] }) {
  if (!headlines.length) {
    return (
      <footer className="border-t border-white/10 bg-black/45 px-4 py-2 text-xs text-white/50">
        Waiting for incoming global headlines...
      </footer>
    );
  }

  const trackItems = [...headlines, ...headlines];

  return (
    <footer className="ticker-wrap relative border-t border-white/10 bg-black/45 py-2">
      <div className="ticker-track">
        {trackItems.map((headline, index) => {
          const color = SENTIMENT_COLORS[headline.label] || SENTIMENT_COLORS.neutral;
          return (
            <a
              key={`${headline.url}-${index}`}
              href={headline.url}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-2 px-5 text-sm text-white/85 hover:text-white"
            >
              <span className="h-2 w-2 rounded-full" style={{ backgroundColor: color }} />
              <span className="max-w-[44ch] truncate">{headline.title}</span>
            </a>
          );
        })}
      </div>
    </footer>
  );
}
