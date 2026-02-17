import { useCallback, useEffect, useMemo, useState } from 'react';

const REFRESH_INTERVAL_MS = 5 * 60 * 1000;

function getApiBase() {
  const base = (import.meta.env.VITE_API_BASE_URL || '').trim();
  return base.endsWith('/') ? base.slice(0, -1) : base;
}

async function apiGet(path) {
  const base = getApiBase();
  const response = await fetch(`${base}${path}`);
  if (!response.ok) {
    throw new Error(`Request failed (${response.status}): ${path}`);
  }
  return response.json();
}

export function useMoodData() {
  const [globalMood, setGlobalMood] = useState(null);
  const [countries, setCountries] = useState([]);
  const [selectedCountryCode, setSelectedCountryCode] = useState(null);
  const [selectedCountry, setSelectedCountry] = useState(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState(null);

  const selectedCountryPath = useMemo(() => {
    if (!selectedCountryCode) return null;
    return `/api/country/${selectedCountryCode}`;
  }, [selectedCountryCode]);

  const fetchAll = useCallback(
    async ({ background = false } = {}) => {
      if (background) {
        setRefreshing(true);
      } else {
        setLoading(true);
      }

      try {
        setError(null);
        const [globalResponse, countriesResponse] = await Promise.all([
          apiGet('/api/global-mood'),
          apiGet('/api/countries')
        ]);

        setGlobalMood(globalResponse);
        setCountries(countriesResponse);

        if (selectedCountryPath) {
          try {
            const countryResponse = await apiGet(selectedCountryPath);
            setSelectedCountry(countryResponse);
          } catch {
            setSelectedCountry(null);
          }
        }
      } catch (err) {
        setError(err.message || 'Unable to load mood data');
      } finally {
        setLoading(false);
        setRefreshing(false);
      }
    },
    [selectedCountryPath]
  );

  const selectCountry = useCallback(async (countryCode) => {
    const normalizedCode = (countryCode || '').toUpperCase();
    if (!normalizedCode) return;

    setSelectedCountryCode(normalizedCode);
    setRefreshing(true);

    try {
      setError(null);
      const countryResponse = await apiGet(`/api/country/${normalizedCode}`);
      setSelectedCountry(countryResponse);
    } catch (err) {
      setSelectedCountry(null);
      setError(err.message || 'Unable to load selected country');
    } finally {
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    fetchAll();
    const intervalId = setInterval(() => {
      fetchAll({ background: true });
    }, REFRESH_INTERVAL_MS);

    return () => clearInterval(intervalId);
  }, [fetchAll]);

  return {
    globalMood,
    countries,
    selectedCountry,
    selectedCountryCode,
    selectCountry,
    loading,
    refreshing,
    error,
    refresh: fetchAll
  };
}
