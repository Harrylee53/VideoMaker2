import client from './client';

export const listCampaigns = () => client.get('/campaigns');
export const createCampaign = (payload) => client.post('/campaigns', payload);
export const runCampaign = (campaignId) => client.post(`/campaigns/${encodeURIComponent(campaignId)}/run`);
export const cancelCampaign = (campaignId) => client.post(`/campaigns/${encodeURIComponent(campaignId)}/cancel`);
export const deleteCampaign = (campaignId) => client.delete(`/campaigns/${encodeURIComponent(campaignId)}`);

