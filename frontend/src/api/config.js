import client from './client';

export const getConfig = () => client.get('/config');

export const updateConfig = (section, data) => client.patch('/config', { section, data });

export const getConfigSection = (section) => client.get(`/config/${section}`);

export const updateConfigSection = (section, data) => client.post(`/config/${section}`, data);

export const getProfiles = () => client.get('/config/profiles');

export const saveProfile = (name) => client.post(`/config/profiles/${name}`);

export const loadProfile = (name) => client.post(`/config/profiles/${name}/load`);

export const deleteProfile = (name) => client.delete(`/config/profiles/${name}`);

export const getCredentialStatus = () => client.get('/credentials');

// Backwards-compatible aliases used by older pages
export const getCredentialsStatus = () => getCredentialStatus();

export const updateCredentials = (platform, credentials) => client.post(`/credentials/${platform}`, { credentials });

// Backwards-compatible alias
export const setCredentials = (platform, credentials) => updateCredentials(platform, credentials);

export const importConfig = (content) => client.post('/config/import', { content });

export const exportConfig = () => client.post('/config/export');

export const validateConfig = () => client.post('/config/validate');

export const reloadConfig = () => client.get('/config'); // Same as getConfig but semantically different in UI
