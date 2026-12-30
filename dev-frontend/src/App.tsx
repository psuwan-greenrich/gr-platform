import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AppLayout } from './components/layout/AppLayout';
import { PlatformProvider } from './context/PlatformContext';
import { AlertsLogsPage } from './pages/AlertsLogsPage';
import { DeviceDetailPage } from './pages/DeviceDetailPage';
import { DeviceManagementPage } from './pages/DeviceManagementPage';
import { MapExplorerPage } from './pages/MapExplorerPage';
import { ReportsPage } from './pages/ReportsPage';
import { SettingsPage } from './pages/SettingsPage';

export function App() {
  return (
    <PlatformProvider>
      <BrowserRouter>
        <Routes>
          <Route element={<AppLayout />}>
            <Route path="/" element={<MapExplorerPage />} />
            <Route path="/devices" element={<DeviceManagementPage />} />
            <Route path="/devices/:deviceId" element={<DeviceDetailPage />} />
            <Route path="/reports" element={<ReportsPage />} />
            <Route path="/alerts" element={<AlertsLogsPage />} />
            <Route path="/settings" element={<SettingsPage />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </PlatformProvider>
  );
}

export default App;
