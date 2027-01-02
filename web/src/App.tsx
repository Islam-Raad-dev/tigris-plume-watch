import { lazy, Suspense } from 'react';
import { BrowserRouter, Route, Routes } from 'react-router-dom';
import { LoadingPanel, OfflineBanner } from './components/ApiStatePanels';
import { AppShell } from './components/AppShell';
import { useOnlineStatus } from './hooks/useOnlineStatus';
import { AboutPage } from './pages/AboutPage';
import { EtaPage } from './pages/EtaPage';
import { HomePage } from './pages/HomePage';
import { NotFoundPage } from './pages/NotFoundPage';

// Lazy-load heavier Evidence & Replay routes (and RiverMap lazily inside HomePage/ReplayPage) so lightweight routes never download Leaflet
const EvidencePage = lazy(() =>
  import('./pages/EvidencePage').then((m) => ({ default: m.EvidencePage })),
);
const ReplayPage = lazy(() =>
  import('./pages/ReplayPage').then((m) => ({ default: m.ReplayPage })),
);

function RouteLoadingFallback() {
  return (
    <div className="reading-page">
      <div className="reading-container">
        <LoadingPanel label="جارٍ تحميل الصفحة..." />
      </div>
    </div>
  );
}

export function AppRoutes() {
  const isOnline = useOnlineStatus();

  return (
    <AppShell topBanner={<OfflineBanner isOnline={isOnline} />}>
      <Suspense fallback={<RouteLoadingFallback />}>
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/evidence" element={<EvidencePage />} />
          <Route path="/evidence/:sceneId" element={<EvidencePage />} />
          <Route path="/replay" element={<ReplayPage />} />
          <Route path="/eta" element={<EtaPage />} />
          <Route path="/about" element={<AboutPage />} />
          <Route path="*" element={<NotFoundPage />} />
        </Routes>
      </Suspense>
    </AppShell>
  );
}

export function App() {
  return (
    <BrowserRouter>
      <AppRoutes />
    </BrowserRouter>
  );
}
