import React from 'react';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import Platforms from '../../pages/Platforms';
import * as configApi from '../../api/config';

jest.mock('../../api/config', () => ({
  createPlatformAccount: jest.fn(),
  deletePlatformAccount: jest.fn(),
  getCredentialStatus: jest.fn(),
  getPlatformAccounts: jest.fn(),
  setDefaultPlatformAccount: jest.fn(),
  updateConfig: jest.fn(),
  updatePlatformAccount: jest.fn(),
  validatePlatformAccount: jest.fn(),
}));

beforeEach(() => {
  jest.clearAllMocks();
  configApi.getCredentialStatus.mockResolvedValue({ data: { credentials_configured: {} } });
  configApi.getPlatformAccounts.mockResolvedValue({ data: { accounts: {} } });
});

const renderPage = () => render(<MemoryRouter><Platforms /></MemoryRouter>);

test('shows credential-only platforms as incomplete and removes duplicate publishing tools', async () => {
  configApi.getCredentialStatus.mockResolvedValue({
    data: { credentials_configured: { tiktok: true } },
  });
  renderPage();

  expect(await screen.findByText('Finish your publishing account setup')).toBeInTheDocument();
  expect(screen.getByText(/TikTok has standalone credentials/)).toBeInTheDocument();
  expect(screen.getByLabelText('Publishing readiness summary')).toHaveTextContent('0of 4 platforms ready');
  expect(screen.queryByText(/Ready Videos/)).not.toBeInTheDocument();
  expect(screen.queryByRole('button', { name: /Add to Queue/i })).not.toBeInTheDocument();
  expect(screen.queryByText('Upload to:')).not.toBeInTheDocument();
});

test('shows named accounts as ready and can test their connection', async () => {
  configApi.getCredentialStatus.mockResolvedValue({
    data: { credentials_configured: { tiktok: true } },
  });
  configApi.getPlatformAccounts.mockResolvedValue({
    data: {
      accounts: {
        tiktok: [{ id: 'main', name: 'Main TikTok', configured: true, is_default: true }],
      },
    },
  });
  configApi.validatePlatformAccount.mockResolvedValue({ data: { message: 'Account is ready' } });
  renderPage();

  expect(await screen.findByText('Main TikTok')).toBeInTheDocument();
  expect(screen.getByLabelText('Publishing readiness summary')).toHaveTextContent('1of 4 platforms ready');
  fireEvent.click(screen.getByRole('button', { name: 'Test' }));
  await waitFor(() => expect(configApi.validatePlatformAccount).toHaveBeenCalledWith('tiktok', 'main'));
  expect(await screen.findByText('Connection successful')).toBeInTheDocument();
});
