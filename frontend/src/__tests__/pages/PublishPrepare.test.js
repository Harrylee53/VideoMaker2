import React from 'react';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import PublishPrepare from '../../pages/PublishPrepare';
import { WorkflowProvider } from '../../context/WorkflowContext';
import * as configApi from '../../api/config';
import * as videosApi from '../../api/videos';
import * as uploadsApi from '../../api/uploads';

jest.mock('../../api/config', () => ({
  getCredentialStatus: jest.fn(),
  getPlatformAccounts: jest.fn(),
}));
jest.mock('../../api/videos', () => ({
  getVideoExplorer: jest.fn(),
  importVideoFile: jest.fn(),
}));
jest.mock('../../api/uploads', () => ({
  optimizePublishDetails: jest.fn(),
  queueUploads: jest.fn(),
  startWorkers: jest.fn(),
}));

const libraryResponse = {
  data: {
    videos: [{
      id: 'AskReddit:ready',
      filename: 'ready.mp4',
      source_folder: 'AskReddit',
      duration_formatted: '1:05',
      file_size_formatted: '12.4 MB',
      upload_status: 'never_uploaded',
    }],
    folders: [{ name: 'AskReddit', video_count: 1, total_size_formatted: '12.4 MB' }],
    pagination: { page: 1, total_pages: 1, total_count: 1 },
  },
};

beforeEach(() => {
  window.sessionStorage.clear();
  jest.clearAllMocks();
  videosApi.getVideoExplorer.mockResolvedValue(libraryResponse);
  configApi.getCredentialStatus.mockResolvedValue({ data: { credentials_configured: {} } });
  configApi.getPlatformAccounts.mockResolvedValue({ data: { accounts: {} } });
});

const renderPage = () => render(
  <MemoryRouter>
    <WorkflowProvider>
      <PublishPrepare />
    </WorkflowProvider>
  </MemoryRouter>
);

test('loads the indexed video library and supports explorer selection', async () => {
  renderPage();
  expect(await screen.findByLabelText('Select ready.mp4')).toBeInTheDocument();
  expect(screen.getAllByText('AskReddit').length).toBeGreaterThan(0);

  fireEvent.click(screen.getByLabelText('Select ready.mp4'));
  expect(screen.getByText('1 video selected')).toBeInTheDocument();
  expect(JSON.parse(window.sessionStorage.getItem('videomaker.workflow.v1')).selectedVideoIds)
    .toEqual(['AskReddit:ready']);
});

test('queues selected library videos through a configured account', async () => {
  configApi.getCredentialStatus.mockResolvedValue({ data: { credentials_configured: { tiktok: true } } });
  configApi.getPlatformAccounts.mockResolvedValue({
    data: { accounts: { tiktok: [{ id: 'main', name: 'Main account', configured: true, is_default: true }] } },
  });
  uploadsApi.queueUploads.mockResolvedValue({ jobs: [] });
  uploadsApi.startWorkers.mockResolvedValue({ success: true });
  renderPage();

  fireEvent.click(await screen.findByLabelText('Select ready.mp4'));
  fireEvent.click(screen.getByRole('button', { name: /tiktok ready to publish choose/i }));
  const queueButton = screen.getByRole('button', { name: 'Add 1 to queue' });
  expect(queueButton).toBeEnabled();
  fireEvent.click(queueButton);

  await waitFor(() => expect(uploadsApi.queueUploads).toHaveBeenCalledWith(expect.objectContaining({
    video_ids: ['AskReddit:ready'],
    platforms: ['tiktok'],
    accounts: { tiktok: 'main' },
  })));
  await waitFor(() => expect(uploadsApi.startWorkers).toHaveBeenCalledWith(1));
});

test('generates SEO details and an automatic publishing plan', async () => {
  uploadsApi.optimizePublishDetails.mockResolvedValue({
    recommendations: [{
      video_id: 'AskReddit:ready',
      title: 'The Reddit Story Everyone Is Talking About',
      description: 'A detailed Reddit story with useful context. Watch to the end and comment with what you would do. Subscribe for more narrated stories. #RedditStories #Storytime #Reddit',
      tags: ['reddit stories', 'storytime', 'askreddit', 'reddit narration', 'real stories'],
      scheduled_time: '2099-07-21T18:00:00+01:00',
    }],
    schedule: {
      timezone: 'Europe/London',
      candidates: [
        { scheduled_time: '2099-07-21T18:00:00+01:00', label: 'Tuesday at 18:00', score: 96, reason: 'A strong midweek benchmark' },
        { scheduled_time: '2099-07-23T18:00:00+01:00', label: 'Thursday at 18:00', score: 94, reason: 'A strong late-week benchmark' },
      ],
      note: 'Timing helps early viewership but does not guarantee long-term performance.',
    },
  });
  renderPage();

  fireEvent.click(await screen.findByLabelText('Select ready.mp4'));
  fireEvent.click(screen.getByRole('button', { name: /generate seo details/i }));

  expect(await screen.findByDisplayValue('The Reddit Story Everyone Is Talking About')).toBeInTheDocument();
  expect(screen.getByRole('radio', { name: /automatically choose the best time/i })).toBeChecked();
  expect(screen.getByText(/96\/100 fit/i)).toBeInTheDocument();
  expect(uploadsApi.optimizePublishDetails).toHaveBeenCalledWith(expect.objectContaining({
    video_ids: ['AskReddit:ready'],
  }));
});

test('reviews and queues separate generated details for multiple videos', async () => {
  videosApi.getVideoExplorer.mockResolvedValue({
    data: {
      ...libraryResponse.data,
      videos: [
        libraryResponse.data.videos[0],
        { ...libraryResponse.data.videos[0], id: 'AskReddit:second', filename: 'second.mp4' },
      ],
      pagination: { page: 1, total_pages: 1, total_count: 2 },
    },
  });
  configApi.getPlatformAccounts.mockResolvedValue({
    data: { accounts: { youtube: [{ id: 'main', name: 'Main', configured: true, is_default: true }] } },
  });
  uploadsApi.optimizePublishDetails.mockResolvedValue({
    recommendations: [
      { video_id: 'AskReddit:ready', title: 'First generated title for a Reddit story', description: 'First detailed description. Comment below and subscribe for more. #RedditStories #Storytime', tags: ['reddit', 'storytime', 'askreddit', 'stories', 'narration'], scheduled_time: '2099-07-21T18:00:00+01:00' },
      { video_id: 'AskReddit:second', title: 'Second generated title for a Reddit story', description: 'Second detailed description. Comment below and subscribe for more. #RedditStories #Storytime', tags: ['reddit', 'storytime', 'askreddit', 'stories', 'narration'], scheduled_time: '2099-07-23T18:00:00+01:00' },
    ],
    schedule: { timezone: 'Europe/London', candidates: [{ score: 96, reason: 'Strong benchmark' }], note: 'Timing is a benchmark.' },
  });
  uploadsApi.queueUploads.mockResolvedValue({ jobs: [] });
  uploadsApi.startWorkers.mockResolvedValue({ success: true });
  renderPage();

  fireEvent.click(await screen.findByLabelText('Select ready.mp4'));
  fireEvent.click(screen.getByLabelText('Select second.mp4'));
  fireEvent.click(screen.getByRole('button', { name: /generate seo details/i }));

  expect(await screen.findByText('2 video packages')).toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: /2 second.mp4/i }));
  const secondTitle = await screen.findByDisplayValue('Second generated title for a Reddit story');
  fireEvent.change(secondTitle, { target: { value: 'Edited second video title with clear Reddit topic' } });
  fireEvent.click(screen.getByRole('button', { name: /youtube ready to publish choose/i }));
  fireEvent.click(screen.getByRole('button', { name: 'Add 2 to queue' }));

  await waitFor(() => expect(uploadsApi.queueUploads).toHaveBeenCalledWith(expect.objectContaining({
    metadata_by_video: {
      'AskReddit:ready': expect.objectContaining({ title: 'First generated title for a Reddit story' }),
      'AskReddit:second': expect.objectContaining({ title: 'Edited second video title with clear Reddit topic' }),
    },
    scheduled_times: {
      'AskReddit:ready': '2099-07-21T18:00:00+01:00',
      'AskReddit:second': '2099-07-23T18:00:00+01:00',
    },
  })));
});
