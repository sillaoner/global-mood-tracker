import { useEffect, useMemo, useState } from 'react';
import GlobeView from './components/Globe';
import HeadlineFeed from './components/HeadlineFeed';
import TickerBar from './components/TickerBar';
import TopBar from './components/TopBar';
import { useMoodData } from './hooks/useMoodData';
import { countryCodeToFlag } from './utils/sentiment';

function FeedSkeleton() {
  return (
    <div className="space-y-3">
      {[...Array(6)].map((_, index) => (
        <div key={index} className="skeleton-card rounded-xl border border-white/10 p-3">
          <div className="skeleton mb-2 h-4 w-10/12 rounded" />
          <div className="skeleton mb-2 h-4 w-7/12 rounded" />
          <div className="skeleton h-3 w-5/12 rounded" />
        </div>
      ))}
    </div>
  );
}

export default function App() {
  const {
    globalMood,
    countries,
    selectedCountry,
    selectedCountryCode,
    selectCountry,
    loading,
    refreshing,
    error
  } = useMoodData();

  const [activeTab, setActiveTab] = useState('global');
  const [spotlightHeadline, setSpotlightHeadline] = useState(null);

  const globalHeadlines = globalMood?.top_headlines || [];
  const countryHeadlines = selectedCountry?.headlines || [];
  const activeHeadlines = activeTab === 'country' ? countryHeadlines : globalHeadlines;

  useEffect(() => {
    if (activeTab === 'country' && !selectedCountryCode) {
      setActiveTab('global');
    }
  }, [activeTab, selectedCountryCode]);

  useEffect(() => {
    const pickSpotlight = () => {
      const highImpact = activeHeadlines.filter((headline) => Math.abs(headline.score) > 0.7);
      if (!highImpact.length) {
        setSpotlightHeadline(null);
        return;
      }
      setSpotlightHeadline(highImpact[Math.floor(Math.random() * highImpact.length)]);
    };

    pickSpotlight();
    const intervalId = setInterval(pickSpotlight, 8000);
    return () => clearInterval(intervalId);
  }, [activeHeadlines]);

  const selectedTabLabel = useMemo(() => {
    if (!selectedCountryCode) return 'Select Country';
    if (!selectedCountry) return `${countryCodeToFlag(selectedCountryCode)} ${selectedCountryCode}`;
    return `${countryCodeToFlag(selectedCountry.country_code)} ${selectedCountry.country_name}`;
  }, [selectedCountry, selectedCountryCode]);

  const panelTitle = activeTab === 'country' ? selectedTabLabel : '🌍 Global';

  return (
    <div className="app-shell flex min-h-screen flex-col bg-moodBg text-white font-body">
      <TopBar globalMood={globalMood} refreshing={refreshing} />

      <main className="grid flex-1 grid-cols-1 gap-4 p-4 lg:grid-cols-5 lg:p-5">
        <section className="min-h-[360px] lg:col-span-3 lg:min-h-0">
          <GlobeView
            countries={countries}
            loading={loading}
            onCountrySelect={(code) => {
              setActiveTab('country');
              void selectCountry(code);
            }}
          />
        </section>

        <section className="flex min-h-[340px] flex-col rounded-2xl border border-white/10 bg-white/[0.03] p-3 lg:col-span-2 lg:min-h-0">
          <div className="mb-3 flex items-center gap-2">
            <button
              type="button"
              className={`rounded-full px-3 py-1.5 text-sm transition ${
                activeTab === 'global' ? 'bg-white text-black' : 'bg-white/10 text-white/70 hover:bg-white/20'
              }`}
              onClick={() => setActiveTab('global')}
            >
              🌍 Global
            </button>
            <button
              type="button"
              disabled={!selectedCountryCode}
              className={`rounded-full px-3 py-1.5 text-sm transition ${
                activeTab === 'country' ? 'bg-white text-black' : 'bg-white/10 text-white/70 hover:bg-white/20'
              } disabled:cursor-not-allowed disabled:opacity-40`}
              onClick={() => setActiveTab('country')}
            >
              {selectedTabLabel}
            </button>
            <span className="ml-auto text-xs uppercase tracking-wider text-white/45">{panelTitle}</span>
          </div>

          {error && (
            <div className="mb-3 rounded-lg border border-red-500/40 bg-red-500/10 px-3 py-2 text-xs text-red-200">
              {error}
            </div>
          )}

          {loading ? (
            <FeedSkeleton />
          ) : (
            <HeadlineFeed
              headlines={activeHeadlines}
              spotlightHeadline={spotlightHeadline}
              emptyMessage={
                activeTab === 'country'
                  ? 'Select a highlighted country on the globe to load local headlines.'
                  : 'No global headlines available right now.'
              }
            />
          )}
        </section>
      </main>

      <TickerBar headlines={globalHeadlines.slice(0, 24)} />
    </div>
  );
}
