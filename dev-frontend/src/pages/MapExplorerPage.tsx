import React from 'react';
import { FloatingKpiBar } from '../components/layout/FloatingKpiBar';
import { GoogleGeoMap } from '../components/map/GoogleGeoMap';
import { ProjectSiteCanvas } from '../components/map/ProjectSiteCanvas';
import { ThailandFallbackMap } from '../components/map/ThailandFallbackMap';
import { usePlatform } from '../context/PlatformContext';

export const MapExplorerPage: React.FC = () => {
  const { googleMapsApiKey, selection, drillLevel, mapViewMode, projects } =
    usePlatform();

  const selectedProject =
    selection.projectId && projects.find((p) => p.id === selection.projectId);

  const showFloorplan =
    drillLevel === 'PROJECT_SITE' &&
    mapViewMode === 'floorplan' &&
    Boolean(selectedProject);

  return (
    <div className="relative w-full h-full overflow-hidden">
      {/* Floating KPI Summary Bar */}
      <div className="absolute top-3.5 left-4 right-4 z-20 pointer-events-none">
        <FloatingKpiBar />
      </div>

      {/* Primary Viewport */}
      {showFloorplan && selectedProject ? (
        <ProjectSiteCanvas project={selectedProject} />
      ) : googleMapsApiKey ? (
        <GoogleGeoMap />
      ) : (
        <ThailandFallbackMap />
      )}
    </div>
  );
};
