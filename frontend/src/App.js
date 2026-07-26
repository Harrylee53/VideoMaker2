import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import Layout from './components/Layout';
import Dashboard from './pages/Dashboard';
import Setup from './pages/Setup';
import Create from './pages/Create';
import Review from './pages/Review';
import VideoGeneration from './pages/VideoGeneration';
import VideoLibrary from './pages/VideoLibrary';
import Publish from './pages/Publish';
import Assets from './pages/Assets';
import Settings from './pages/Settings';
import ResultsViewer from './pages/ResultsViewer';
import NotFound from './pages/NotFound';
import Help from './pages/Help';
import { useTheme } from './hooks/useTheme';
import { NotificationProvider } from './context/NotificationContext';
import { WorkflowProvider } from './context/WorkflowContext';
import './App.css';
import './styles/workflow.css';

export const legacyRedirects = {
  '/generate': '/create',
  '/upload': '/publish?tab=prepare',
  '/queue': '/publish?tab=queue',
  '/platforms': '/publish?tab=platforms',
  '/backgrounds': '/assets?tab=backgrounds',
  '/music': '/assets?tab=music',
  '/config': '/settings',
  '/logs': '/settings/system?view=logs',
  '/diagnostics': '/settings/system?view=diagnostics',
  '/changelog': '/settings/system?view=changelog',
  '/build': '/settings/system',
  '/restart': '/settings/system',
  '/shutdown': '/settings/system',
};

const App = () => {
  const { theme, toggleTheme } = useTheme();
  return (
    <BrowserRouter>
      <NotificationProvider>
        <WorkflowProvider>
          <Layout theme={theme} onToggleTheme={toggleTheme}>
            <Routes>
              <Route path="/" element={<Dashboard />} />
              <Route path="/setup" element={<Setup />} />
              <Route path="/create" element={<Create />} />
              <Route path="/autopilot" element={<Navigate replace to="/create?mode=autopilot" />} />
              <Route path="/review/:videoId" element={<Review />} />
              <Route path="/library" element={<VideoLibrary />} />
              <Route path="/publish" element={<Publish />} />
              <Route path="/assets" element={<Assets />} />
              <Route path="/settings" element={<Settings />} />
              <Route path="/settings/system" element={<Settings forceSystem />} />
              <Route path="/help" element={<Help />} />
              <Route path="/generate/legacy" element={<VideoGeneration />} />
              <Route path="/results-viewer" element={<ResultsViewer />} />
              {Object.entries(legacyRedirects).map(([from, to]) => <Route key={from} path={from} element={<Navigate replace to={to} />} />)}
              <Route path="*" element={<NotFound />} />
            </Routes>
          </Layout>
        </WorkflowProvider>
      </NotificationProvider>
    </BrowserRouter>
  );
};

export default App;
