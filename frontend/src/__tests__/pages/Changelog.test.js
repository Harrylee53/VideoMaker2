import React from 'react';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import Changelog from '../../pages/Changelog';
import * as changelogApi from '../../api/changelogs';

jest.mock('../../api/changelogs', () => ({
  getChangelog: jest.fn(),
  getChangelogs: jest.fn(),
}));

beforeEach(() => {
  jest.clearAllMocks();
  changelogApi.getChangelogs.mockResolvedValue({
    data: {
      files: [
        { filename: '2026-07-19_PRODUCT_UPDATE.md', modified_date: '2026-07-19T12:00:00' },
        { filename: 'OLDER_TECHNICAL_NOTE.md', modified_date: '2026-04-05T12:00:00' },
      ],
    },
  });
  changelogApi.getChangelog.mockImplementation((filename) => Promise.resolve({
    data: {
      content: filename.startsWith('2026')
        ? '# Product update — 19 July 2026\n\n## Publish workspace rebuilt\n\n- The library now works.'
        : '# Older technical note',
    },
  }));
});

test('opens the latest product update before engineering archive notes', async () => {
  render(<Changelog />);

  expect(await screen.findByRole('heading', { name: "What's new" })).toBeInTheDocument();
  expect(await screen.findByRole('heading', { name: 'Product update — 19 July 2026' })).toBeInTheDocument();
  expect(screen.getByRole('heading', { name: 'Publish workspace rebuilt' })).toBeInTheDocument();
  expect(changelogApi.getChangelog).toHaveBeenCalledWith('2026-07-19_PRODUCT_UPDATE.md');
});

test('keeps older engineering notes searchable and readable', async () => {
  render(<Changelog />);
  await screen.findByRole('heading', { name: 'Product update — 19 July 2026' });

  fireEvent.change(screen.getByRole('searchbox', { name: 'Search engineering notes' }), {
    target: { value: 'older' },
  });
  fireEvent.click(screen.getByRole('button', { name: /Older Technical Note/i }));

  await waitFor(() => expect(changelogApi.getChangelog).toHaveBeenCalledWith('OLDER_TECHNICAL_NOTE.md'));
  expect(await screen.findByRole('heading', { name: 'Older technical note' })).toBeInTheDocument();
});

