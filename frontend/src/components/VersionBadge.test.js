import React from 'react';
import { render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import VersionBadge from './VersionBadge';
import { getSystemStatus } from '../api/system';

jest.mock('../api/system', () => ({
  getSystemStatus: jest.fn(),
}));

test('shows the packaged version and unique build identifier', async () => {
  getSystemStatus.mockResolvedValue({
    data: {
      version: '3.3.0',
      build_id: '20260724.123456',
      built_at: '2026-07-24T12:34:56Z',
      packaged: true,
    },
  });

  render(<MemoryRouter><VersionBadge /></MemoryRouter>);

  await waitFor(() => expect(screen.getByText('v3.3.0 · 20260724.123456')).toBeInTheDocument());
  expect(screen.getByRole('link', { name: /open system overview/i })).toHaveAttribute('href', '/settings/system');
});

test('labels a development run as source', async () => {
  getSystemStatus.mockResolvedValue({
    data: { version: '3.3.0', build_id: 'source', built_at: null, packaged: false },
  });

  render(<MemoryRouter><VersionBadge /></MemoryRouter>);

  expect(await screen.findByText('v3.3.0 · source')).toBeInTheDocument();
});
