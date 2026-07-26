import React from 'react';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import Compilation from '../../pages/Compilation';
import * as compilationApi from '../../api/compilation';

jest.mock('../../api/compilation', () => ({
  cancelCompilation: jest.fn(),
  getAvailableVideos: jest.fn(),
  getCompilationConfig: jest.fn(),
  getCompilationProgress: jest.fn(),
  startCompilation: jest.fn(),
  startGeneratedCompilation: jest.fn(),
  updateCompilationConfig: jest.fn(),
}));

const videos = [
  { id: 'AskReddit/one.mp4', path: 'C:/results/AskReddit/one.mp4', filename: 'one.mp4', folder: 'AskReddit', created_at: '2026-07-19T10:00:00Z' },
  { id: 'AskReddit/two.mp4', path: 'C:/results/AskReddit/two.mp4', filename: 'two.mp4', folder: 'AskReddit', created_at: '2026-07-19T11:00:00Z' },
];

beforeEach(() => {
  jest.clearAllMocks();
  compilationApi.getAvailableVideos.mockResolvedValue({ data: videos });
  compilationApi.getCompilationConfig.mockResolvedValue({ data: { pause_seconds: 0.2, width: 1080, height: 1920, target_fps: 30, encoder_preset: 'fast', video_codec: 'libx264' } });
  compilationApi.updateCompilationConfig.mockResolvedValue({ data: {} });
  compilationApi.startGeneratedCompilation.mockResolvedValue({ data: { job_id: 'full-1', status: 'running', stage: 'generating', progress: 0 } });
  compilationApi.startCompilation.mockResolvedValue({ data: { job_id: 'library-1', status: 'running', stage: 'compiling', progress: 0 } });
  compilationApi.getCompilationProgress.mockResolvedValue({ data: { job_id: 'job', status: 'completed', stage: 'completed', progress: 100, output_path: 'compilation.mp4' } });
});

test('starts an automatic ten-video compilation', async () => {
  render(<Compilation />);
  fireEvent.click(await screen.findByRole('button', { name: /generate 10 videos & compile/i }));
  await waitFor(() => expect(compilationApi.startGeneratedCompilation).toHaveBeenCalledWith({ videoCount: 10, maxParallel: 1 }));
});

test('loads the library and compiles the selected video paths', async () => {
  render(<Compilation />);
  fireEvent.click(await screen.findByRole('button', { name: /choose from video library/i }));
  fireEvent.click(screen.getByText('one.mp4'));
  fireEvent.click(screen.getByText('two.mp4'));
  fireEvent.click(screen.getByRole('button', { name: /compile 2 selected videos/i }));

  await waitFor(() => expect(compilationApi.startCompilation).toHaveBeenCalledWith([
    'C:/results/AskReddit/one.mp4',
    'C:/results/AskReddit/two.mp4',
  ]));
});
