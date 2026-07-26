import React from 'react';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import Autopilot from '../../pages/Autopilot';
import * as campaignsApi from '../../api/campaigns';
import * as configApi from '../../api/config';
import * as setupApi from '../../api/setup';
import client from '../../api/client';

jest.mock('../../api/campaigns', () => ({
  listCampaigns: jest.fn(), createCampaign: jest.fn(), runCampaign: jest.fn(), cancelCampaign: jest.fn(),
}));
jest.mock('../../api/config', () => ({ getPlatformAccounts: jest.fn() }));
jest.mock('../../api/setup', () => ({ getSetupStatus: jest.fn() }));
jest.mock('../../api/client', () => ({ get: jest.fn() }));

const renderPage = () => render(<MemoryRouter><Autopilot /></MemoryRouter>);

beforeEach(() => {
  window.localStorage.clear();
  jest.clearAllMocks();
  campaignsApi.listCampaigns.mockResolvedValue({ data: { campaigns: [] } });
  campaignsApi.createCampaign.mockResolvedValue({ data: { id: 'campaign-1' } });
  campaignsApi.runCampaign.mockResolvedValue({ data: { id: 'campaign-1', status: 'generating' } });
  configApi.getPlatformAccounts.mockResolvedValue({ data: { accounts: {
    youtube: [{ id: 'main', name: 'Main channel', configured: true, is_default: true }],
  } } });
  setupApi.getSetupStatus.mockResolvedValue({ data: { ready: true, capabilities: { create: true } } });
  client.get.mockResolvedValue({ data: { detected_gpu: 'nvidia', optimal_encoder: 'h264_nvenc' } });
});

test('shows a guided batch planner, quick presets, and NVIDIA readiness', async () => {
  renderPage();

  expect(await screen.findByRole('heading', { name: /plan weeks of videos/i })).toBeInTheDocument();
  expect(screen.getByText(/nvidia nvenc ready/i)).toBeInTheDocument();
  expect(screen.getByRole('button', { name: /generate 7 videos/i })).toBeEnabled();
  expect(screen.getByLabelText(/number of videos/i)).toHaveValue(7);

  fireEvent.click(screen.getByRole('button', { name: /4 weeks/i }));
  expect(screen.getByLabelText(/number of videos/i)).toHaveValue(28);
  expect(screen.getByText(/about 3.7 hours/i)).toBeInTheDocument();
  await waitFor(() => expect(JSON.parse(window.localStorage.getItem('videomaker2.autopilot.draft.v1')).video_count).toBe(28));
});

test('creates and starts a generate-only campaign in one action', async () => {
  renderPage();
  fireEvent.click(await screen.findByRole('button', { name: /generate 7 videos/i }));

  await waitFor(() => expect(campaignsApi.createCampaign).toHaveBeenCalledTimes(1));
  expect(campaignsApi.createCampaign.mock.calls[0][0]).toEqual(expect.objectContaining({
    name: 'Next week', subreddit: 'AskReddit', video_count: 7, platforms: [],
    hardware_acceleration: 'auto',
  }));
  await waitFor(() => expect(campaignsApi.runCampaign).toHaveBeenCalledWith('campaign-1'));
});

test('blocks a batch and points to setup when creation is not ready', async () => {
  setupApi.getSetupStatus.mockResolvedValue({ data: { ready: false, capabilities: { create: false } } });
  renderPage();

  expect(await screen.findByRole('alert')).toHaveTextContent(/finish setup/i);
  expect(screen.getByRole('link', { name: /finish setup/i })).toHaveAttribute('href', '/setup');
  expect(screen.getByRole('button', { name: /generate 7 videos/i })).toBeDisabled();
});

test('shows durable per-video progress for a running campaign', async () => {
  campaignsApi.listCampaigns.mockResolvedValue({ data: { campaigns: [{
    id: 'week-1', name: 'Launch week', status: 'generating', last_error: null,
    items: [
      { id: 'one', index: 1, status: 'ready', scheduled_at: '2026-07-20T09:00:00Z', video_id: 'first:video' },
      { id: 'two', index: 2, status: 'generating', scheduled_at: '2026-07-21T09:00:00Z', video_id: null },
    ],
  }] } });
  renderPage();

  expect(await screen.findByText('Launch week')).toBeInTheDocument();
  expect(screen.getByRole('progressbar', { name: /launch week progress/i })).toHaveAttribute('aria-valuenow', '50');
  expect(screen.getByText(/1\/2 videos prepared/i)).toBeInTheDocument();
  expect(screen.getByRole('button', { name: /cancel campaign/i })).toBeEnabled();
  expect(screen.getByRole('link', { name: /open generated videos/i })).toHaveAttribute('href', '/library');
});
