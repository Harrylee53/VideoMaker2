import client from './client';

export const runDiagnostics = () => client.get('/diagnostics');

export const getSystemInfo = () => client.get('/system-info');
