import React from 'react';
import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import Sidebar, { navItems } from '../components/Sidebar';
import SystemControls from '../components/SystemControls';
import { WorkflowProvider, useWorkflow } from '../context/WorkflowContext';
import { legacyRedirects } from '../App';
import * as systemApi from '../api/system';

jest.mock('../api/system', () => ({
  buildAndRestart: jest.fn(),
  shutdownServer: jest.fn(),
}));

jest.mock('../components/BuildProgressModal', () => () => null);

const WorkflowProbe = () => {
  const { workflow, setWorkflow } = useWorkflow();
  return <button onClick={() => setWorkflow({ selectedVideoIds: ['video-7'] })}>{workflow.selectedVideoIds.join(',') || 'empty'}</button>;
};

describe('guided workflow shell', () => {
  beforeEach(() => {
    window.sessionStorage.clear();
    jest.clearAllMocks();
  });

  test('primary navigation exposes exactly five product groups', () => {
    render(<MemoryRouter><Sidebar /></MemoryRouter>);
    expect(navItems.map((item) => item.label)).toEqual(['Create', 'Library', 'Publish', 'Assets', 'Settings']);
    navItems.forEach((item) => expect(screen.getByRole('link', { name: new RegExp(item.label, 'i') })).toBeInTheDocument());
    expect(screen.queryByText('System Logs')).not.toBeInTheDocument();
    expect(screen.queryByText('Shutdown')).not.toBeInTheDocument();
  });

  test('legacy URLs resolve to their guided workspace destination', () => {
    expect(legacyRedirects['/generate']).toBe('/create');
    expect(legacyRedirects['/upload']).toBe('/publish?tab=prepare');
    expect(legacyRedirects['/queue']).toBe('/publish?tab=queue');
    expect(legacyRedirects['/platforms']).toBe('/publish?tab=platforms');
    expect(legacyRedirects['/logs']).toBe('/settings/system?view=logs');
  });

  test('workflow selection is restored from session storage', () => {
    window.sessionStorage.setItem('videomaker.workflow.v1', JSON.stringify({ selectedVideoIds: ['restored-video'] }));
    render(<WorkflowProvider><WorkflowProbe /></WorkflowProvider>);
    expect(screen.getByRole('button')).toHaveTextContent('restored-video');
    fireEvent.click(screen.getByRole('button'));
    expect(window.sessionStorage.getItem('videomaker.workflow.v1')).toContain('video-7');
  });

  test('destructive system actions require confirmation', () => {
    const confirmation = jest.spyOn(window, 'confirm').mockReturnValue(false);
    render(<SystemControls />);
    fireEvent.click(screen.getByRole('button', { name: /shut down backend/i }));
    fireEvent.click(screen.getByRole('button', { name: /build and restart/i }));
    expect(confirmation).toHaveBeenCalledTimes(2);
    expect(systemApi.shutdownServer).not.toHaveBeenCalled();
    expect(systemApi.buildAndRestart).not.toHaveBeenCalled();
    confirmation.mockRestore();
  });
});
