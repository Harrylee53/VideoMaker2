import client from './client';

export const getSystemInfo = () => client.get('/system-info');
