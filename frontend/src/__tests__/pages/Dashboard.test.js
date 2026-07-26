import React from 'react';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import Dashboard from '../../pages/Dashboard';
import * as setupApi from '../../api/setup';
import * as videosApi from '../../api/videos';
import * as uploadsApi from '../../api/uploads';

jest.mock('../../api/setup', () => ({ getSetupStatus: jest.fn() }));
jest.mock('../../api/videos', () => ({ getVideoExplorer: jest.fn() }));
jest.mock('../../api/uploads', () => ({ getUploadStatus: jest.fn() }));

test('first run recommends required Setup before Create', async () => {
  setupApi.getSetupStatus.mockResolvedValue({ data: { ready: false, steps: [{ required: true, configured: false }], capabilities: {} } });
  videosApi.getVideoExplorer.mockResolvedValue({ data: { videos: [] } });
  uploadsApi.getUploadStatus.mockResolvedValue({ jobs: [], statistics: {}, running: false, workers_alive: 0 });
  render(<MemoryRouter><Dashboard /></MemoryRouter>);
  const nextAction = await screen.findByRole('link', { name: /finish required setup/i });
  expect(nextAction).toHaveAttribute('href', '/setup');
  expect(screen.getByText(/1 required steps remain/i)).toBeInTheDocument();
  expect(videosApi.getVideoExplorer).toHaveBeenCalledWith({
    page: 1,
    per_page: 5,
    sort_by: 'modified_at',
    sort_order: 'desc',
  });
});
