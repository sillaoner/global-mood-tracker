import { useMemo } from 'react';
import HeadlineCard from './HeadlineCard';
import SpotlightHeadline from './SpotlightHeadline';

export default function HeadlineFeed({ headlines = [], spotlightHeadline, emptyMessage = 'No headlines yet.' }) {
  const orderedHeadlines = useMemo(() => {
    return [...headlines].sort((a, b) => new Date(b.published) - new Date(a.published));
  }, [headlines]);

  return (
    <div className="flex min-h-0 flex-1 flex-col overflow-hidden">
      <SpotlightHeadline headline={spotlightHeadline} />

      {!orderedHeadlines.length ? (
        <div className="flex flex-1 items-center justify-center rounded-xl border border-dashed border-white/15 bg-black/20 px-4 text-center text-sm text-white/50">
          {emptyMessage}
        </div>
      ) : (
        <div className="custom-scroll flex-1 space-y-2 overflow-y-auto pr-1">
          {orderedHeadlines.map((headline, index) => (
            <HeadlineCard key={`${headline.url}-${index}`} headline={headline} index={index} />
          ))}
        </div>
      )}
    </div>
  );
}
