import React from 'react';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import VideoGenerator from '../../pages/VideoGenerator';
import * as configApi from '../../api/config';
import * as videosApi from '../../api/videos';
import * as systemApi from '../../api/system';

jest.mock('../../hooks/useWebSocketProgress', () => ({
  useWebSocketProgress: () => ({ connected: false }),
}));

jest.mock('../../api/config', () => ({
  getConfig: jest.fn(),
}));

jest.mock('../../api/videos', () => ({
  startVideoGeneration: jest.fn(),
  cancelVideoGeneration: jest.fn(),
  clearVideoGenerationHistory: jest.fn(),
  getVideoGenerationHistory: jest.fn(),
  openResultsFolder: jest.fn(),
}));

jest.mock('../../api/system', () => ({
  getSystemPaths: jest.fn(),
  getSystemInfo: jest.fn(),
}));

describe('VideoGenerator Page', () => {
  beforeEach(() => {
    sessionStorage.clear();
    localStorage.clear();
    jest.clearAllMocks();
    videosApi.getVideoGenerationHistory.mockResolvedValue({ data: { total: 0, generations: [] } });
    videosApi.openResultsFolder.mockResolvedValue({ data: { path: 'C:\\VideoMaker2\\results' } });
    systemApi.getSystemPaths.mockResolvedValue({ data: { results_dir: '/tmp/results' } });
    systemApi.getSystemInfo.mockResolvedValue({
      data: { cpu: { total_cores: 8 }, ram: { available_gb: 16 } },
    });
  });

  test('disables Generate when required config is missing', async () => {
    configApi.getConfig.mockResolvedValue({
      data: {
        settings: {
          app: { times_to_run: 2 },
          reddit: { thread: { subreddit: '' } },
          background: { background_video: 'minecraft' },
          tts: { voice_choice: 'awspolly' },
        },
      },
    });

    render(
      <MemoryRouter>
        <VideoGenerator />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('Video Generator')).toBeInTheDocument();
    });

    expect(screen.getByText('Configuration Required')).toBeInTheDocument();

    const generateButton = screen.getByRole('button', { name: /generate videos/i });
    expect(generateButton).toBeDisabled();
  });

  test('starts generation when configured', async () => {
    configApi.getConfig.mockResolvedValue({
      data: {
        settings: {
          app: { times_to_run: 2 },
          reddit: { thread: { subreddit: 'AskReddit', post_id: '' } },
          background: { background_video: 'minecraft' },
          tts: { voice_choice: 'awspolly' },
        },
      },
    });

    videosApi.startVideoGeneration.mockResolvedValue({ data: { job_id: 'job-123', video_count: 2 } });

    render(
      <MemoryRouter>
        <VideoGenerator />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('Video Generator')).toBeInTheDocument();
    });

    const generateButton = screen.getByRole('button', { name: /generate videos/i });
    fireEvent.click(generateButton);

    await waitFor(() => {
      expect(videosApi.startVideoGeneration).toHaveBeenCalledWith({
        subreddit: 'AskReddit',
        post_id: null,
        video_count: 1,
        max_parallel: 1,
        encoding_profile: 'balanced',
      });
    });

    const stopButton = screen.getByRole('button', { name: /stop/i });
    await waitFor(() => expect(stopButton).not.toBeDisabled());
  });

  test('automatically uses safe parallel workers for multiple videos', async () => {
    configApi.getConfig.mockResolvedValue({
      data: {
        settings: {
          app: { times_to_run: 1 },
          reddit: { thread: { subreddit: 'AskReddit' } },
          background: { background_video: 'minecraft' },
          tts: { voice_choice: 'piper' },
        },
      },
    });
    videosApi.startVideoGeneration.mockResolvedValue({
      data: { job_id: 'parallel-job', video_count: 4 },
    });

    render(<MemoryRouter><VideoGenerator /></MemoryRouter>);
    await screen.findByText('Video Generator');

    fireEvent.change(screen.getByLabelText('Videos'), { target: { value: '4' } });
    await waitFor(() => expect(screen.getByLabelText('Parallel workers')).toHaveValue('4'));
    expect(screen.getByText(/up to 4 videos will generate at the same time/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /generate videos \(4\)/i }));
    await waitFor(() => expect(videosApi.startVideoGeneration).toHaveBeenCalledWith({
      subreddit: 'AskReddit',
      post_id: null,
      video_count: 4,
      max_parallel: 4,
      encoding_profile: 'balanced',
    }));
  });

  test('reconciles a restored job with the backend duration instead of keeping a stale timer', async () => {
    sessionStorage.setItem('videoGenerationState', JSON.stringify({
      jobId: 'completed-job',
      isRunning: true,
      videos: [{ index: 1, percentage: 10, status: 'processing' }],
      completedCount: 0,
      totalCount: 1,
      startTimeMs: Date.now() - (16 * 60 * 60 * 1000),
      elapsedMs: 16 * 60 * 60 * 1000,
      etaMs: null,
    }));
    configApi.getConfig.mockResolvedValue({
      data: {
        settings: {
          app: { times_to_run: 1 },
          reddit: { thread: { subreddit: 'AmItheAsshole' } },
          background: { background_video: 'minecraft' },
          tts: { voice_choice: 'piper' },
        },
      },
    });
    videosApi.getVideoGenerationHistory.mockResolvedValue({
      data: {
        total: 1,
        generations: [{
          id: 'completed-job',
          status: 'success',
          duration_ms: 112215,
          video_count: 1,
          completed_count: 1,
          videos: [{ percentage: 100, status: 'completed', message: 'Video completed' }],
        }],
      },
    });

    render(<MemoryRouter><VideoGenerator /></MemoryRouter>);

    expect(await screen.findByText(/Elapsed: 00:01:52/)).toBeInTheDocument();
    expect(screen.queryByText(/Elapsed: 16:/)).not.toBeInTheDocument();
    expect(sessionStorage.getItem('videoGenerationState')).toBeNull();
  });

  test('opens the results folder through the backend action', async () => {
    configApi.getConfig.mockResolvedValue({
      data: {
        settings: {
          app: { times_to_run: 1 },
          reddit: { thread: { subreddit: 'AmItheAsshole' } },
          background: { background_video: 'minecraft' },
          tts: { voice_choice: 'piper' },
        },
      },
    });

    render(<MemoryRouter><VideoGenerator /></MemoryRouter>);
    await screen.findByText('Video Generator');
    fireEvent.click(screen.getByRole('button', { name: /open results folder/i }));

    await waitFor(() => expect(videosApi.openResultsFolder).toHaveBeenCalledTimes(1));
    expect(await screen.findByText('Results Folder Opened')).toBeInTheDocument();
  });

  test('clears a persisted job that no longer exists in backend history', async () => {
    sessionStorage.setItem('videoGenerationState', JSON.stringify({
      jobId: 'orphaned-job',
      isRunning: true,
      videos: [{ index: 1, percentage: 0, status: 'processing', message: 'Old job' }],
      completedCount: 0,
      totalCount: 1,
      startTimeMs: Date.now() - (16 * 60 * 60 * 1000),
      elapsedMs: 16 * 60 * 60 * 1000,
      etaMs: null,
    }));
    configApi.getConfig.mockResolvedValue({
      data: {
        settings: {
          app: { times_to_run: 1 },
          reddit: { thread: { subreddit: 'AmItheAsshole' } },
          background: { background_video: 'minecraft' },
          tts: { voice_choice: 'piper' },
        },
      },
    });

    render(<MemoryRouter><VideoGenerator /></MemoryRouter>);

    expect(await screen.findByText('No generation in progress.')).toBeInTheDocument();
    expect(screen.getByText(/Elapsed: 00:00:00/)).toBeInTheDocument();
    expect(sessionStorage.getItem('videoGenerationState')).toBeNull();
  });
});
