import React, { useEffect } from 'react';
import {
  APIProvider,
  AdvancedMarker,
  Map,
  useMap,
} from '@vis.gl/react-google-maps';
import { Building2, Zap } from 'lucide-react';
import { usePlatform } from '../../context/PlatformContext';
import {
  THAILAND_CENTER,
  getClustersForLevel,
  getFilteredProjects,
  getZoomForLevel,
} from '../../data/mockIIoTData';
import type { GeoClusterNode } from '../../types/iiot';

const MapCameraController: React.FC<{
  targetLat: number;
  targetLng: number;
  targetZoom: number;
}> = ({ targetLat, targetLng, targetZoom }) => {
  const map = useMap();

  useEffect(() => {
    if (!map) return;
    map.panTo({ lat: targetLat, lng: targetLng });
    map.setZoom(targetZoom);
  }, [map, targetLat, targetLng, targetZoom]);

  return null;
};

const ClusterMarkerBadge: React.FC<{
  cluster: GeoClusterNode;
  onClick: () => void;
}> = ({ cluster, onClick }) => {
  const ringClass =
    cluster.status === 'CRITICAL'
      ? 'border-rose-500 ring-rose-500/30'
      : cluster.status === 'WARNING'
      ? 'border-amber-500 ring-amber-500/30'
      : 'border-emerald-500 ring-emerald-500/30';

  const badgeBg =
    cluster.status === 'CRITICAL'
      ? 'bg-rose-500'
      : cluster.status === 'WARNING'
      ? 'bg-amber-500'
      : 'bg-emerald-500';

  return (
    <button
      type="button"
      onClick={onClick}
      className="group relative flex flex-col items-center cursor-pointer focus:outline-none"
    >
      <div
        className={`flex items-center gap-2 px-3 py-1.5 rounded-full bg-slate-900/95 text-white border-2 ring-4 shadow-xl transition-transform duration-150 group-hover:scale-105 ${ringClass}`}
      >
        <span
          className={`w-5 h-5 rounded-full ${badgeBg} text-white text-[11px] font-bold flex items-center justify-center`}
        >
          {cluster.projectCount}
        </span>
        <div className="text-left leading-tight pr-1">
          <div className="text-[11px] font-bold whitespace-nowrap">{cluster.label}</div>
          <div className="text-[9px] text-slate-300 font-mono">
            {cluster.totalPowerKw.toLocaleString()} kW • {cluster.onlineDevices}/{cluster.totalDevices} online
          </div>
        </div>
      </div>
      <div className="w-2.5 h-2.5 -mt-1.5 rotate-45 bg-slate-900 border-r border-b border-slate-700" />
    </button>
  );
};

export const GoogleGeoMap: React.FC = () => {
  const {
    googleMapsApiKey,
    projects,
    selection,
    setSelection,
    drillLevel,
    mapViewMode,
    setMapViewMode,
    theme,
    t,
  } = usePlatform();

  const clusters = getClustersForLevel(projects, selection);
  const filtered = getFilteredProjects(projects, selection);

  const targetZoom = getZoomForLevel(drillLevel);
  const targetLat =
    drillLevel === 'COUNTRY'
      ? THAILAND_CENTER.lat
      : filtered.length > 0
      ? filtered.reduce((s, p) => s + p.lat, 0) / filtered.length
      : THAILAND_CENTER.lat;
  const targetLng =
    drillLevel === 'COUNTRY'
      ? THAILAND_CENTER.lng
      : filtered.length > 0
      ? filtered.reduce((s, p) => s + p.lng, 0) / filtered.length
      : THAILAND_CENTER.lng;

  const mapTypeId =
    mapViewMode === 'satellite'
      ? 'hybrid'
      : mapViewMode === 'terrain'
      ? 'terrain'
      : 'roadmap';

  const selectedProject =
    selection.projectId && projects.find((p) => p.id === selection.projectId);

  return (
    <div className="relative w-full h-full">
      <APIProvider apiKey={googleMapsApiKey}>
        <Map
          defaultCenter={THAILAND_CENTER}
          defaultZoom={6}
          mapId="GREENRICH_IIOT_MAP"
          mapTypeId={mapTypeId}
          colorScheme={theme === 'dark' ? 'DARK' : 'LIGHT'}
          disableDefaultUI={false}
          gestureHandling="greedy"
          className="w-full h-full"
        >
          <MapCameraController
            targetLat={targetLat}
            targetLng={targetLng}
            targetZoom={targetZoom}
          />

          {clusters.map((cluster) => (
            <AdvancedMarker
              key={cluster.id}
              position={{ lat: cluster.lat, lng: cluster.lng }}
              onClick={() => setSelection(cluster.selection)}
            >
              <ClusterMarkerBadge
                cluster={cluster}
                onClick={() => setSelection(cluster.selection)}
              />
            </AdvancedMarker>
          ))}

          {selectedProject && (
            <AdvancedMarker
              position={{ lat: selectedProject.lat, lng: selectedProject.lng }}
              onClick={() => setMapViewMode('floorplan')}
            >
              <button
                type="button"
                onClick={() => setMapViewMode('floorplan')}
                className="flex items-center gap-2 px-3 py-2 rounded-xl bg-emerald-600 text-white border-2 border-emerald-300 shadow-2xl hover:bg-emerald-500 transition-transform hover:scale-105"
              >
                <Zap className="w-4 h-4" />
                <div className="text-left leading-tight">
                  <div className="text-xs font-bold">{selectedProject.name}</div>
                  <div className="text-[10px] opacity-90 flex items-center gap-1">
                    <Building2 className="w-3 h-3" /> {t.map.enterFloorplan}
                  </div>
                </div>
              </button>
            </AdvancedMarker>
          )}
        </Map>
      </APIProvider>

      {selectedProject && (
        <div className="absolute bottom-5 right-5 z-20">
          <button
            onClick={() => setMapViewMode('floorplan')}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-emerald-500 hover:bg-emerald-600 text-white text-xs font-bold shadow-xl transition-all"
          >
            <Building2 className="w-4 h-4" />
            <span>{t.map.enterFloorplan}</span>
          </button>
        </div>
      )}
    </div>
  );
};
