import { SENTIMENT_COLORS, formatLocalTimestamp, labelToMoodText } from '../utils/sentiment';

export default function TopBar({ globalMood, refreshing = false }) {
  const label = globalMood?.global_label || 'neutral';
  const color = SENTIMENT_COLORS[label] || SENTIMENT_COLORS.neutral;
  const moodText = labelToMoodText(label);
  const stale = Boolean(globalMood?.is_stale);

  return (
    <header className="w-full border-b border-white/10 px-5 py-3 md:px-8 md:py-4">
      <div className="flex flex-col gap-2 md:flex-row md:items-center md:justify-between">
        <h1 className="font-headline text-xl tracking-[0.35em] text-white md:text-2xl">WORLD PULSE</h1>

        <div className="flex flex-col gap-1 text-sm md:items-end">
          <div className="flex items-center gap-2 text-white/90">
            <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: color }} />
            <span>
              🌍 Today the world feels: <strong className="font-headline tracking-wider">{moodText}</strong>
            </span>
            {refreshing && <span className="text-xs text-white/50">refreshing...</span>}
          </div>

          <span className="text-xs text-white/55">
            Last updated: {formatLocalTimestamp(globalMood?.last_updated)}
            {stale ? ' (stale cache)' : ''}
          </span>
        </div>
      </div>
    </header>
  );
}
