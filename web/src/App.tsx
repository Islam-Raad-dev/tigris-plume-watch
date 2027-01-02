import { BrowserRouter, Route, Routes } from 'react-router-dom';
import { OfflineBanner } from './components/ApiStatePanels';
import { AppShell } from './components/AppShell';
import { useOnlineStatus } from './hooks/useOnlineStatus';
import { AboutPage } from './pages/AboutPage';
import { EtaPage } from './pages/EtaPage';
import { EvidencePage } from './pages/EvidencePage';
import { HomePage } from './pages/HomePage';
import { NotFoundPage } from './pages/NotFoundPage';
import { ReplayPage } from './pages/ReplayPage';

export function AppRoutes() {
  const isOnline = useOnlineStatus();

  return (
    <AppShell topBanner={<OfflineBanner isOnline={isOnline} />}>
      <Routes>
        <Route path="/" element={<HomePage />} />
        <Route path="/evidence" element={<EvidencePage />} />
        <Route path="/evidence/:sceneId" element={<EvidencePage />} />
        <Route path="/replay" element={<ReplayPage />} />
        <Route path="/eta" element={<EtaPage />} />
        <Route path="/about" element={<AboutPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Routes>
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
