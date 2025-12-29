import client from './client';

export const getSystemInfo = () => client.get('/system-info');

export const runDiagnostics = () => client.get('/diagnostics');

export const shutdownServer = () => client.post('/system/shutdown', { confirm: true });

export const getSystemStatus = () => client.get('/system/status');

export const getSystemPaths = () => client.get('/system/paths');
