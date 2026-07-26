import React from 'react';
import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import Upload from '../../pages/Upload';
import { WorkflowProvider } from '../../context/WorkflowContext';
import * as configApi from '../../api/config';
import * as videosApi from '../../api/videos';
import * as uploadsApi from '../../api/uploads';

jest.mock('../../api/config', () => ({ getConfig: jest.fn(), getCredentialStatus: jest.fn() }));
jest.mock('../../api/videos', () => ({ getVideos: jest.fn(), createVideoFromUpload: jest.fn() }));
jest.mock('../../api/uploads', () => ({ queueUploads: jest.fn(), startWorkers: jest.fn() }));
jest.mock('../../components/PlatformPreview', () => () => <div>Preview</div>);

test('queueing is blocked when the selected platform has no credentials', async () => {
  configApi.getConfig.mockResolvedValue({ data: { settings: { upload: {} } } });
  configApi.getCredentialStatus.mockResolvedValue({ data: { credentials_configured: { youtube: false, facebook: false, instagram: false, tiktok: false } } });
  videosApi.getVideos.mockResolvedValue({ data: { videos: [{ id: 'video-1', filename: 'ready.mp4', source_folder: 'AskReddit', upload_status: 'never_uploaded' }] } });
  render(<MemoryRouter><WorkflowProvider><Upload /></WorkflowProvider></MemoryRouter>);
  fireEvent.click(screen.getByRole('button', { name: /video library/i }));
  expect(await screen.findByText('ready.mp4')).toBeInTheDocument();
  fireEvent.click(screen.getByText('ready.mp4'));
  expect(await screen.findByText(/no platforms connected/i)).toBeInTheDocument();
  expect(screen.getByRole('button', { name: /add 1 video to queue/i })).toBeDisabled();
  expect(uploadsApi.queueUploads).not.toHaveBeenCalled();
});
