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
  getVideoGenerationHistory: jest.fn(),
}));

jest.mock('../../api/system', () => ({
  getSystemPaths: jest.fn(),
}));

describe('VideoGenerator Page', () => {
  beforeEach(() => {
    videosApi.getVideoGenerationHistory.mockResolvedValue({ data: { total: 0, generations: [] } });
    systemApi.getSystemPaths.mockResolvedValue({ data: { results_dir: '/tmp/results' } });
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
      });
    });

    const stopButton = screen.getByRole('button', { name: /stop/i });
    expect(stopButton).not.toBeDisabled();
  });
});
