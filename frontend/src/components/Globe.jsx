import { useEffect, useMemo, useRef, useState } from 'react';
import Globe from 'react-globe.gl';
import { SENTIMENT_COLORS } from '../utils/sentiment';

const WORLD_GEOJSON =
  'https://raw.githubusercontent.com/vasturiano/react-globe.gl/master/example/datasets/ne_110m_admin_0_countries.geojson';

async function fetchJsonOrThrow(url) {
  const response = await fetch(url, {
    headers: {
      Accept: 'application/json'
    }
  });

  const contentType = (response.headers.get('content-type') || '').toLowerCase();
  const isJson = contentType.includes('application/json') || contentType.includes('application/geo+json');

  if (!response.ok) {
    throw new Error(`GeoJSON request failed (${response.status})`);
  }

  if (!isJson) {
    throw new Error(`GeoJSON request returned non-JSON content-type: ${contentType || 'unknown'}`);
  }

  return response.json();
}

function hexToRgba(hex, alpha) {
  const value = hex.replace('#', '');
  const intValue = Number.parseInt(value, 16);
  const r = (intValue >> 16) & 255;
  const g = (intValue >> 8) & 255;
  const b = intValue & 255;
  return `rgba(${r}, ${g}, ${b}, ${alpha})`;
}

function featureToIsoCode(feature) {
  const props = feature?.properties || {};
  const code = (props.ISO_A2 || props.ISO_A2_EH || '').toUpperCase();
  if (!code || code === '-99' || code.length !== 2) return null;
  return code;
}

export default function GlobeView({ countries = [], onCountrySelect, loading = false }) {
  const containerRef = useRef(null);
  const globeRef = useRef(null);

  const [dimensions, setDimensions] = useState({ width: 900, height: 580 });
  const [polygons, setPolygons] = useState([]);
  const [geoLoading, setGeoLoading] = useState(true);
  const [hoveredFeature, setHoveredFeature] = useState(null);

  const moodByCode = useMemo(() => {
    return countries.reduce((acc, item) => {
      acc[item.country_code] = item;
      return acc;
    }, {});
  }, [countries]);

  useEffect(() => {
    if (!containerRef.current) return;

    const observer = new ResizeObserver((entries) => {
      const rect = entries[0]?.contentRect;
      if (!rect) return;
      setDimensions({
        width: Math.max(320, Math.floor(rect.width)),
        height: Math.max(320, Math.floor(rect.height))
      });
    });

    observer.observe(containerRef.current);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    let active = true;
    setGeoLoading(true);

    fetchJsonOrThrow(WORLD_GEOJSON)
      .then((geoJson) => {
        if (!active) return;
        setPolygons(geoJson.features || []);
      })
      .catch(() => {
        if (!active) return;
        setPolygons([]);
      })
      .finally(() => {
        if (active) {
          setGeoLoading(false);
        }
      });

    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (!globeRef.current) return;

    const controls = globeRef.current.controls();
    controls.autoRotate = true;
    controls.autoRotateSpeed = 0.25;
    controls.enableDamping = true;
    controls.dampingFactor = 0.08;
  }, [dimensions]);

  const polygonCapColor = (feature) => {
    const code = featureToIsoCode(feature);
    if (!code || !moodByCode[code]) {
      return 'rgba(136,136,136,0.24)';
    }

    const label = moodByCode[code].label;
    const base = SENTIMENT_COLORS[label] || SENTIMENT_COLORS.neutral;
    return hexToRgba(base, feature === hoveredFeature ? 0.9 : 0.7);
  };

  const polygonLabel = (feature) => {
    const code = featureToIsoCode(feature);
    const countryName = feature?.properties?.ADMIN || code || 'Unknown';
    if (!code || !moodByCode[code]) {
      return `<b>${countryName}</b><br/>No recent headlines`;
    }

    const mood = moodByCode[code];
    const preview = (mood.top_headline || '').slice(0, 110);
    return `<b>${mood.country_name}</b><br/>Mood: ${mood.label}<br/>${preview}`;
  };

  return (
    <div
      ref={containerRef}
      className="relative h-full min-h-[360px] w-full overflow-hidden rounded-2xl border border-white/10 bg-[radial-gradient(circle_at_20%_15%,#1f2d46_0%,#0a0a0f_45%,#050509_100%)]"
    >
      <div className="stars pointer-events-none absolute inset-0" />

      {(loading || geoLoading) && (
        <div className="absolute inset-0 z-20 flex items-center justify-center bg-black/25 backdrop-blur-[1px]">
          <div className="skeleton h-5 w-40 rounded" />
        </div>
      )}

      <Globe
        ref={globeRef}
        width={dimensions.width}
        height={dimensions.height}
        globeImageUrl="//unpkg.com/three-globe/example/img/earth-night.jpg"
        bumpImageUrl="//unpkg.com/three-globe/example/img/earth-topology.png"
        backgroundColor="rgba(0,0,0,0)"
        polygonsData={polygons}
        polygonAltitude={(feature) => (feature === hoveredFeature ? 0.02 : 0.007)}
        polygonCapColor={polygonCapColor}
        polygonSideColor={() => 'rgba(255,255,255,0.06)'}
        polygonStrokeColor={() => 'rgba(255,255,255,0.14)'}
        polygonsTransitionDuration={250}
        polygonLabel={polygonLabel}
        onPolygonHover={(feature) => {
          setHoveredFeature(feature || null);
          if (!globeRef.current) return;
          globeRef.current.controls().autoRotate = !feature;
        }}
        onPolygonClick={(feature) => {
          const code = featureToIsoCode(feature);
          if (!code || !moodByCode[code]) return;
          onCountrySelect(code);
        }}
      />

      <div className="pointer-events-none absolute bottom-3 left-3 flex items-center gap-3 rounded-full border border-white/10 bg-black/40 px-3 py-1 text-[11px] uppercase tracking-wider text-white/65">
        <span className="inline-flex items-center gap-1">
          <i className="h-2 w-2 rounded-full" style={{ backgroundColor: '#ff2200' }} /> Neg
        </span>
        <span className="inline-flex items-center gap-1">
          <i className="h-2 w-2 rounded-full" style={{ backgroundColor: '#888888' }} /> Neutral
        </span>
        <span className="inline-flex items-center gap-1">
          <i className="h-2 w-2 rounded-full" style={{ backgroundColor: '#00ff88' }} /> Pos
        </span>
      </div>
    </div>
  );
}
