import client from './client';

export const getSetupStatus = () => client.get('/setup/status');
