import React from 'react';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import Setup from '../../pages/Setup';
import * as setupApi from '../../api/setup';
import * as configApi from '../../api/config';

jest.mock('../../api/setup', () => ({ getSetupStatus: jest.fn() }));
jest.mock('../../api/config', () => ({
  getConfig: jest.fn(),
  updateConfigSection: jest.fn(),
  updateCredentials: jest.fn(),
}));

const status = {
  ready: false,
  first_run: true,
  capabilities: { create: false, preview: true, publish: { youtube: false } },
  steps: [
    { id: 'storage', label: 'Results storage', required: true, configured: true, message: 'Storage ready.' },
    { id: 'reddit_credentials', label: 'Reddit credentials', required: true, configured: false, message: 'Add credentials.' },
    { id: 'publishing', label: 'Publishing accounts', required: false, configured: false, message: 'Optional.' },
  ],
};

describe('first-run Setup', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    setupApi.getSetupStatus.mockResolvedValue({ data: status });
    configApi.getConfig.mockResolvedValue({ data: { settings: {} } });
    configApi.updateCredentials.mockResolvedValue({ data: { success: true } });
  });

  test('loads credential fields empty and treats publishing as optional', async () => {
    render(<MemoryRouter><Setup /></MemoryRouter>);
    expect(await screen.findByRole('heading', { name: /finish required setup/i })).toBeInTheDocument();
    expect(screen.getByText('Optional')).toBeInTheDocument();
    expect(screen.getByLabelText('Client secret')).toHaveValue('');
    expect(screen.getByLabelText('Password')).toHaveValue('');
    expect(configApi.getConfig).toHaveBeenCalledTimes(1);
  });

  test('writes credentials once and clears every secret input', async () => {
    render(<MemoryRouter><Setup /></MemoryRouter>);
    await screen.findByLabelText('Client ID');
    fireEvent.change(screen.getByLabelText('Client ID'), { target: { value: 'client-id' } });
    fireEvent.change(screen.getByLabelText('Client secret'), { target: { value: 'client-secret' } });
    fireEvent.change(screen.getByLabelText('Username'), { target: { value: 'creator' } });
    fireEvent.change(screen.getByLabelText('Password'), { target: { value: 'password-value' } });
    fireEvent.click(screen.getByRole('button', { name: /save credentials/i }));
    await waitFor(() => expect(configApi.updateCredentials).toHaveBeenCalledWith('reddit', expect.objectContaining({ client_secret: 'client-secret', password: 'password-value' })));
    await waitFor(() => expect(screen.getByLabelText('Client secret')).toHaveValue(''));
    expect(screen.getByLabelText('Password')).toHaveValue('');
  });

  test('does not ask for Reddit credentials again once they are configured', async () => {
    setupApi.getSetupStatus.mockResolvedValue({
      data: {
        ...status,
        steps: status.steps.map((step) => (
          step.id === 'reddit_credentials' ? { ...step, configured: true } : step
        )),
      },
    });

    render(<MemoryRouter><Setup /></MemoryRouter>);

    expect(await screen.findByText(/saved and will be loaded automatically/i)).toBeInTheDocument();
    expect(screen.queryByLabelText('Client secret')).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /replace credentials/i }));
    expect(screen.getByLabelText('Client secret')).toHaveValue('');
  });
});
