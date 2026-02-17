import HeadlineCard from './HeadlineCard';

export default function SpotlightHeadline({ headline }) {
  if (!headline) return null;

  return (
    <div key={`${headline.url}-${headline.published}`} className="spotlight pulse-glow mb-3 rounded-xl border border-white/20 bg-white/10 p-2">
      <p className="mb-2 font-headline text-xs uppercase tracking-wider text-white/70">Impact Spotlight</p>
      <HeadlineCard headline={headline} highlight />
    </div>
  );
}
