import client from './client';

export const getConfig = () => client.get('/config');

export const updateConfig = (section, data) => client.patch('/config', { section, data });

export const setCredentials = (platform, creds) => client.post(`/credentials/${platform}`, creds);

export const getCredentialsStatus = () => client.get('/credentials');
