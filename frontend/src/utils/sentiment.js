export const SENTIMENT_COLORS = {
  very_positive: '#00ff88',
  positive: '#44cc77',
  neutral: '#888888',
  negative: '#ff6644',
  very_negative: '#ff2200'
};

export function scoreToLabel(score = 0) {
  if (score > 0.6) return 'very_positive';
  if (score > 0.2) return 'positive';
  if (score < -0.6) return 'very_negative';
  if (score < -0.2) return 'negative';
  return 'neutral';
}

export function labelToBadge(label = 'neutral') {
  if (label === 'very_positive' || label === 'positive') return '😊 Positive';
  if (label === 'very_negative' || label === 'negative') return '😟 Negative';
  return '😐 Neutral';
}

export function labelToMoodText(label = 'neutral') {
  if (label === 'very_positive') return 'EUPHORIC';
  if (label === 'positive') return 'HOPEFUL';
  if (label === 'very_negative') return 'OVERWHELMED';
  if (label === 'negative') return 'ANXIOUS';
  return 'STEADY';
}

export function labelToReadable(label = 'neutral') {
  return label.replace('_', ' ');
}

export function sentimentColorFromScore(score = 0) {
  const label = scoreToLabel(score);
  return SENTIMENT_COLORS[label] || SENTIMENT_COLORS.neutral;
}

export function countryCodeToFlag(code = '') {
  const upper = (code || '').toUpperCase();
  if (upper.length !== 2) return '🏳️';
  return [...upper].map((char) => String.fromCodePoint(char.charCodeAt(0) + 127397)).join('');
}

export function timeAgo(isoDate) {
  const date = new Date(isoDate);
  if (Number.isNaN(date.getTime())) return 'just now';

  const diffMs = Date.now() - date.getTime();
  if (diffMs < 60_000) return 'just now';

  const mins = Math.floor(diffMs / 60_000);
  if (mins < 60) return `${mins}m ago`;

  const hours = Math.floor(mins / 60);
  if (hours < 24) return `${hours}h ago`;

  const days = Math.floor(hours / 24);
  return `${days}d ago`;
}

export function formatLocalTimestamp(isoDate) {
  const date = new Date(isoDate);
  if (Number.isNaN(date.getTime())) return 'loading...';
  return date.toLocaleString();
}
