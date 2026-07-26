import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import VideoLibrary from '../../pages/VideoLibrary';
import * as videosApi from '../../api/videos';

jest.mock('../../api/videos');

const libraryResponse = {
  videos: [
    {
      id: 'stories:example',
      filename: 'example.mp4',
      source_folder: 'stories',
      modified_at: '2026-07-19T09:00:00Z',
      duration_formatted: '0:42',
      file_size_formatted: '12 MB',
      upload_status: 'never_uploaded',
    },
  ],
  folders: [{ name: 'stories', video_count: 1 }],
  pagination: { page: 1, total_pages: 1, total_count: 1 },
};

beforeEach(() => {
  jest.clearAllMocks();
  videosApi.getVideoExplorer.mockResolvedValue({ data: libraryResponse });
});

test('renders a paged file list and creates a player only after Preview is chosen', async () => {
  render(<MemoryRouter><VideoLibrary /></MemoryRouter>);

  expect(await screen.findByText('example.mp4')).toBeInTheDocument();
  expect(videosApi.getVideoExplorer).toHaveBeenCalledWith(expect.objectContaining({ page: 1, per_page: 24 }));
  expect(screen.queryByLabelText('Preview example.mp4')).not.toBeInTheDocument();

  fireEvent.click(screen.getByRole('button', { name: 'Preview' }));
  const player = await screen.findByLabelText('Preview example.mp4');
  await waitFor(() => expect(player).toBeInTheDocument());
  expect(player).toHaveAttribute('preload', 'metadata');
});
