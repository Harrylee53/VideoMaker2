import React, { useEffect } from 'react';
import { BrowserRouter, Routes, Route } from 'react-router-dom';
import Layout from './components/Layout';
import Dashboard from './pages/Dashboard';
import VideoGenerator from './pages/VideoGenerator';
import VideoGeneration from './pages/VideoGeneration';
import VideoLibrary from './pages/VideoLibrary';
import Upload from './pages/Upload';
import UploadMockup from './pages/UploadMockup';
import Platforms from './pages/Platforms';
import Configuration from './pages/Configuration';
import Queue from './pages/Queue';
import Logs from './pages/Logs';
import Changelog from './pages/Changelog';
import Diagnostics from './pages/Diagnostics';
import BackgroundVideos from './pages/BackgroundVideos';
import MusicManagement from './pages/MusicManagement';
import Compilation from './pages/Compilation';
import ResultsViewer from './pages/ResultsViewer';
import NotFound from './pages/NotFound';
import { useTheme } from './hooks/useTheme';
import { NotificationProvider } from './context/NotificationContext';
import './App.css';

const App = () => {
  const { theme, toggleTheme } = useTheme();

  useEffect(() => {
    // Placeholder for future global initialization (auth/user state, API bootstrapping)
  }, []);

  return (
    <BrowserRouter>
      <NotificationProvider>
        <Layout theme={theme} onToggleTheme={toggleTheme}>
          <Routes>
            <Route path="/" element={<Dashboard />} />
            <Route path="/generate" element={<VideoGenerator />} />
            <Route path="/generate/legacy" element={<VideoGeneration />} />
            <Route path="/library" element={<VideoLibrary />} />
            <Route path="/upload" element={<UploadMockup />} />
            <Route path="/platforms" element={<Platforms />} />
            <Route path="/config" element={<Configuration />} />
            <Route path="/backgrounds" element={<BackgroundVideos />} />
            <Route path="/music" element={<MusicManagement />} />
            <Route path="/compilation" element={<Compilation />} />
            <Route path="/queue" element={<Queue />} />
            <Route path="/logs" element={<Logs />} />
            <Route path="/changelog" element={<Changelog />} />
            <Route path="/diagnostics" element={<Diagnostics />} />
            <Route path="/results-viewer" element={<ResultsViewer />} />
            <Route path="*" element={<NotFound />} />
          </Routes>
        </Layout>
      </NotificationProvider>
    </BrowserRouter>
  );
};

export default App;
