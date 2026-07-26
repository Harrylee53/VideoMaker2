import React from 'react';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import Help from '../../pages/Help';
import { getAllPlatforms, getPlatformPrerequisites } from '../../utils/platformTutorials';

test('provides a complete quick-start, Autopilot, NVIDIA, and publishing tutorial', () => {
  render(<MemoryRouter><Help /></MemoryRouter>);

  expect(screen.getByRole('heading', { name: /learn the complete workflow/i })).toBeInTheDocument();
  expect(screen.getByRole('heading', { name: /quick-start tutorial/i })).toBeInTheDocument();
  expect(screen.getByRole('heading', { name: /autopilot: plan weeks/i })).toBeInTheDocument();
  expect(screen.getByRole('heading', { name: /nvidia rendering/i })).toBeInTheDocument();
  expect(screen.getByRole('heading', { name: /publishing safely/i })).toBeInTheDocument();
  expect(screen.getByRole('link', { name: /start an autopilot plan/i })).toHaveAttribute('href', '/create?mode=autopilot');
});

test('includes all four platform guides and resolves Instagram prerequisites', () => {
  render(<MemoryRouter><Help /></MemoryRouter>);

  expect(getAllPlatforms()).toEqual(['youtube', 'tiktok', 'instagram', 'facebook']);
  ['YouTube', 'TikTok', 'Instagram', 'Facebook'].forEach((platform) => {
    expect(screen.getByRole('heading', { name: platform })).toBeInTheDocument();
  });
  expect(getPlatformPrerequisites('instagram')).toEqual(expect.objectContaining({ platform: 'facebook' }));
  expect(getPlatformPrerequisites('youtube')).toBeNull();
});
