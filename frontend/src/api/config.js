import client from './client';

const apiLogger = {
  info: (...args) => console.log('[API] [INFO]', ...args),
  debug: (...args) => console.log('[API] [DEBUG]', ...args),
  error: (...args) => console.error('[API] [ERROR]', ...args),
};

export const getConfig = async () => {
  apiLogger.debug('GET /config');
  const response = await client.get('/config');
  apiLogger.debug('Config response:', response.data);
  return response;
};

export const updateConfig = async (section, data) => {
  apiLogger.debug('PATCH /config', { section, data });
  const response = await client.patch('/config', { section, data });
  apiLogger.debug('Config save response:', response.data);

  if (response?.data?.success === false) {
    apiLogger.error('Config save failed:', response.data);
    throw new Error(response.data?.message || 'Config save failed');
  }

  return response;
};

export const getConfigSection = (section) => {
  apiLogger.debug(`GET /config/sections/${section}`);
  return client.get(`/config/sections/${section}`);
};

export const updateConfigSection = async (section, data) => {
  apiLogger.debug(`POST /config/sections/${section}`, data);
  const response = await client.post(`/config/sections/${section}`, data);
  apiLogger.debug('Config save response:', response.data);

  if (response?.data?.success === false) {
    apiLogger.error('Config save failed:', response.data);
    throw new Error(response.data?.message || `Config save failed for section: ${section}`);
  }

  return response;
};

export const getProfiles = () => client.get('/config/profiles');

export const saveProfile = (name) => client.post(`/config/profiles/${name}`);

export const loadProfile = (name) => client.post(`/config/profiles/${name}/load`);

export const deleteProfile = (name) => client.delete(`/config/profiles/${name}`);

export const getCredentialStatus = () => client.get('/config/credentials');

// Backwards-compatible aliases used by older pages
export const getCredentialsStatus = () => getCredentialStatus();

export const updateCredentials = (platform, credentials) =>
  client.post(`/config/credentials/${platform}`, { credentials });

export const getPlatformAccounts = () => client.get('/config/accounts');

export const createPlatformAccount = (platform, payload) =>
  client.post(`/config/accounts/${platform}`, payload);

export const updatePlatformAccount = (platform, accountId, payload) =>
  client.put(`/config/accounts/${platform}/${encodeURIComponent(accountId)}`, payload);

export const setDefaultPlatformAccount = (platform, accountId) =>
  client.post(`/config/accounts/${platform}/${encodeURIComponent(accountId)}/default`);

export const validatePlatformAccount = (platform, accountId) =>
  client.post(`/config/accounts/${platform}/${encodeURIComponent(accountId)}/validate`);

export const deletePlatformAccount = (platform, accountId) =>
  client.delete(`/config/accounts/${platform}/${encodeURIComponent(accountId)}`);

// Backwards-compatible alias
export const setCredentials = (platform, credentials) => updateCredentials(platform, credentials);

export const importConfig = (content) => client.post('/config/import', { content });

export const exportConfig = () => client.post('/config/export');

export const validateConfig = () => client.post('/config/validate');

export const resetConfigSection = (section) => client.post(`/config/reset/${section}`);

export const testApiConnection = (service, payload) => client.post(`/config/test/${service}`, payload);

export const getEdgeTTSVoices = () => client.get('/config/voices/edge-tts');

export const getOpenRouterModels = () => client.get('/config/models/openrouter');

export const getConfigDefaults = () => client.get('/config/defaults');

export const getConfigHealth = () => client.get('/config/health');

export const reloadConfig = async () => {
  apiLogger.debug('GET /config (reload)');
  const response = await client.get('/config');
  apiLogger.debug('Config reload response:', response.data);
  return response;
};
