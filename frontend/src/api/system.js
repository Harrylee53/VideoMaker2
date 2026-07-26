import client from './client';

export const getSystemInfo = () => client.get('/system-info');

export const runDiagnostics = () => client.get('/diagnostics');

export const runFullDiagnostics = (includeTests = true) => 
  client.get('/diagnostics/full', { params: { include_tests: includeTests } });

export const runTests = (testPath = null, markers = null) => {
  const params = {};
  if (testPath !== null) params.test_path = testPath;
  if (markers !== null) params.markers = markers;
  return client.get('/diagnostics/tests', { params });
};

export const shutdownServer = () => client.post('/system/shutdown', { confirm: true });

export const buildAndRestart = () => client.post('/system/build-restart', { confirm: true });

export const getSystemStatus = () => client.get('/system/status');

export const getSystemPaths = () => client.get('/system/paths');

export const backupUserData = () => client.post('/system/user-data/backup');

export const restoreUserData = (backupFile) => client.post('/system/user-data/restore', {
  backup_file: backupFile,
  confirm: true,
});
