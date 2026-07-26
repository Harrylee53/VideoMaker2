import React from 'react';
import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import Settings from '../../pages/Settings';
import * as configApi from '../../api/config';
import * as setupApi from '../../api/setup';

jest.mock('../../pages/Configuration', () => ({ initialSection }) => <div>{initialSection} configuration</div>);
jest.mock('../../pages/SettingsProfiles', () => () => <div>Profiles workspace</div>);
jest.mock('../../pages/SettingsSystemOverview', () => () => <div>System overview workspace</div>);
jest.mock('../../pages/Logs', () => () => <div>Logs workspace</div>);
jest.mock('../../pages/Diagnostics', () => () => <div>Diagnostics workspace</div>);
jest.mock('../../pages/Changelog', () => () => <div>Changelog workspace</div>);
jest.mock('../../api/config', () => ({ getCredentialStatus: jest.fn(), getPlatformAccounts: jest.fn() }));
jest.mock('../../api/setup', () => ({ getSetupStatus: jest.fn() }));

const renderSettings = (entry) => render(
  <MemoryRouter initialEntries={[entry]}>
    <Routes>
      <Route path="/settings" element={<Settings />} />
      <Route path="/settings/system" element={<Settings forceSystem />} />
    </Routes>
  </MemoryRouter>,
);

beforeEach(() => {
  jest.clearAllMocks();
  configApi.getCredentialStatus.mockResolvedValue({ data: { credentials_configured: { tiktok: true } } });
  configApi.getPlatformAccounts.mockResolvedValue({ data: { accounts: { tiktok: [] } } });
  setupApi.getSetupStatus.mockResolvedValue({
    data: {
      steps: [
        { id: 'storage', label: 'Results storage', configured: true, message: '', target: '/setup?step=storage' },
        { id: 'reddit_credentials', label: 'Reddit credentials', configured: true, message: '', target: '/setup?step=reddit-credentials' },
        { id: 'tts', label: 'Voice', configured: true, message: '', target: '/setup?step=voice' },
        { id: 'background', label: 'Background', configured: true, message: '', target: '/setup?step=background' },
      ],
    },
  });
});

test('uses one grouped navigator and switches settings without nested tab bars', async () => {
  renderSettings('/settings?tab=basic');
  expect(screen.getByRole('navigation', { name: 'Settings navigation' })).toBeInTheDocument();
  expect(screen.queryByRole('tablist')).not.toBeInTheDocument();
  expect(screen.getByText('basic configuration')).toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: /Profiles Save and switch configurations/i }));
  expect(await screen.findByText('Profiles workspace')).toBeInTheDocument();
  expect(screen.getByRole('heading', { name: 'Profiles' })).toBeInTheDocument();
});

test('credentials is a status hub and no longer duplicates publishing account forms', async () => {
  renderSettings('/settings?tab=credentials');
  expect(await screen.findByText('Connections and credentials')).toBeInTheDocument();
  expect(screen.getByText('Credential detected; account setup required')).toBeInTheDocument();
  expect(screen.getByRole('link', { name: 'Manage publishing accounts' })).toHaveAttribute('href', '/publish?tab=platforms');
  expect(screen.queryByRole('button', { name: 'Add account' })).not.toBeInTheDocument();
  expect(screen.queryByText(/Ready Videos/)).not.toBeInTheDocument();
});

test('legacy system URLs select the matching item in the same navigator', () => {
  renderSettings('/settings/system?view=logs');
  expect(screen.getByText('Logs workspace')).toBeInTheDocument();
  expect(screen.getByRole('button', { name: /Logs Live application activity/i })).toHaveAttribute('aria-current', 'page');
  expect(screen.queryByRole('tablist')).not.toBeInTheDocument();
});
