import { useCallback, useEffect, useMemo, useState } from 'react';

const REFRESH_INTERVAL_MS = 5 * 60 * 1000;
const API_PREFIX = '/api/';

function getApiBase() {
  let base = (import.meta.env.VITE_API_BASE_URL || '').trim();
  if (!base) {
    if (!import.meta.env.DEV) {
      throw new Error('VITE_API_BASE_URL is required in production for API requests.');
    }
    return '';
  }

  if (base.endsWith('/')) {
    base = base.slice(0, -1);
  }

  if (base.toLowerCase().endsWith('/api')) {
    base = base.slice(0, -4);
  }

  return base;
}

function ensureApiPath(path) {
  if (typeof path !== 'string' || !path.startsWith(API_PREFIX)) {
    throw new Error(`Blocked non-API request path: ${String(path)}`);
  }
}

function parseErrorDetail(payload) {
  if (!payload) return null;
  if (typeof payload.detail === 'string') return payload.detail;
  if (Array.isArray(payload.detail)) return JSON.stringify(payload.detail);
  if (typeof payload.message === 'string') return payload.message;
  return null;
}

async function apiGet(path) {
  ensureApiPath(path);
  const base = getApiBase();
  const response = await fetch(`${base}${path}`, {
    headers: {
      Accept: 'application/json'
    }
  });

  const contentType = (response.headers.get('content-type') || '').toLowerCase();
  const isJson = contentType.includes('application/json');

  if (!response.ok) {
    if (isJson) {
      let payload = null;
      try {
        payload = await response.json();
      } catch {
        // Keep a generic status-based error if parsing fails.
      }
      const detail = parseErrorDetail(payload);
      throw new Error(detail ? `API ${response.status}: ${detail}` : `API ${response.status}: ${path}`);
    }

    const body = (await response.text()).slice(0, 120).replace(/\s+/g, ' ').trim();
    throw new Error(`API ${response.status}: non-JSON response for ${path}${body ? ` (${body})` : ''}`);
  }

  if (!isJson) {
    const body = (await response.text()).slice(0, 120).replace(/\s+/g, ' ').trim();
    throw new Error(
      `Expected JSON but received '${contentType || 'unknown'}' for ${path}${body ? ` (${body})` : ''}`
    );
  }

  try {
    return await response.json();
  } catch {
    throw new Error(`Invalid JSON response for ${path}`);
  }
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
    return `/api/country/${encodeURIComponent(selectedCountryCode)}`;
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
      const countryResponse = await apiGet(`/api/country/${encodeURIComponent(normalizedCode)}`);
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
