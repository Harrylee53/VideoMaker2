import client from './client';

export const getConfig = () => client.get('/config');

export const updateConfig = (data) => client.patch('/config', data);

export const setCredentials = (platform, creds) => client.post(`/credentials/${platform}`, creds);

export const getCredentialsStatus = () => client.get('/credentials');
