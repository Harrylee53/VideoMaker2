import React from 'react';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import Review from '../../pages/Review';
import { WorkflowProvider } from '../../context/WorkflowContext';
import * as videosApi from '../../api/videos';

jest.mock('../../api/videos', () => ({ getVideo: jest.fn() }));

describe('video review', () => {
  beforeEach(() => {
    window.sessionStorage.clear();
    videosApi.getVideo.mockResolvedValue({ data: { id: 'video-1', filename: 'clip.mp4', source_folder: 'AskReddit', created_at: '2026-07-15T12:00:00Z', duration_formatted: '0:42', file_size_bytes: 12582912, file_size_formatted: '12.0 MB', upload_status: 'never_uploaded' } });
  });

  test('plays the result and carries edited metadata into Publish', async () => {
    render(
      <MemoryRouter initialEntries={['/review/video-1']}>
        <WorkflowProvider>
          <Routes>
            <Route path="/review/:videoId" element={<Review />} />
            <Route path="/publish" element={<div>Publishing workspace</div>} />
          </Routes>
        </WorkflowProvider>
      </MemoryRouter>
    );
    expect(await screen.findByRole('heading', { name: 'clip.mp4' })).toBeInTheDocument();
    const player = screen.getByLabelText('Preview clip.mp4');
    expect(player).toHaveAttribute('src', '/results/AskReddit/clip.mp4');
    expect(screen.getByText('0:42')).toBeInTheDocument();
    expect(screen.getByText('12.0 MB')).toBeInTheDocument();
    expect(screen.getByText('never uploaded')).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Publish title'), { target: { value: 'A reviewed title' } });
    fireEvent.click(screen.getByRole('button', { name: /continue to publish/i }));
    expect(await screen.findByText('Publishing workspace')).toBeInTheDocument();
    await waitFor(() => expect(window.sessionStorage.getItem('videomaker.workflow.v1')).toContain('A reviewed title'));
    expect(window.sessionStorage.getItem('videomaker.workflow.v1')).toContain('video-1');
  });
});
