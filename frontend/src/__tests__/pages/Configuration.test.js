import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import Configuration from '../../pages/Configuration';
import * as configApi from '../../api/config';

// Mock the API calls
jest.mock('../../api/config', () => ({
  getConfig: jest.fn(),
  updateConfigSection: jest.fn(),
  getProfiles: jest.fn(),
  getCredentialStatus: jest.fn(),
  exportConfig: jest.fn(),
  importConfig: jest.fn(),
  saveProfile: jest.fn(),
  loadProfile: jest.fn(),
}));

// Mock Modal component as it might depend on global styles/DOM
jest.mock('../../components/Modal', () => ({ children, isOpen, title, onClose }) => (
  isOpen ? (
    <div data-testid="modal">
      <h2>{title}</h2>
      <button onClick={onClose}>Close</button>
      {children}
    </div>
  ) : null
));

describe('Configuration Page', () => {
  const mockConfig = {
    data: {
      settings: {
        app: { times_to_run: 5, resolution_w: 1920, resolution_h: 1080 },
        tts: { voice_choice: 'tiktok', tts_lang: 'en', tts_speed: 1.0 },
      }
    }
  };

  beforeEach(() => {
    configApi.getConfig.mockResolvedValue(mockConfig);
    configApi.getCredentialStatus.mockResolvedValue({ data: { credentials_configured: {} } });
    configApi.getProfiles.mockResolvedValue({ data: ['profile1', 'profile2'] });
  });

  test('renders Configuration page and loads data', async () => {
    render(<Configuration />);
    
    expect(screen.getByText(/Loading.../i)).toBeInTheDocument();
    
    await waitFor(() => {
      expect(screen.getByText('Configuration')).toBeInTheDocument();
    });
    
    expect(screen.getByLabelText(/Times to Run/i)).toHaveValue(5);
    expect(screen.getAllByRole('button', { name: /App Settings/i }).length).toBeGreaterThan(0);
    expect(screen.getByRole('button', { name: /TTS Settings/i })).toBeInTheDocument();
  });

  test('handles field changes', async () => {
    render(<Configuration />);
    
    await waitFor(() => {
      expect(screen.getByLabelText(/Times to Run/i)).toBeInTheDocument();
    });
    
    const input = screen.getByLabelText(/Times to Run/i);
    fireEvent.change(input, { target: { value: '10' } });
    
    expect(input.value).toBe('10');
    expect(screen.getByRole('button', { name: /Save All$/i })).not.toBeDisabled();
  });

  test('saves configuration section', async () => {
    configApi.updateConfigSection.mockResolvedValue({ data: { success: true } });
    
    render(<Configuration />);
    
    await waitFor(() => {
      expect(screen.getByLabelText(/Times to Run/i)).toBeInTheDocument();
    });
    
    const input = screen.getByLabelText(/Times to Run/i);
    fireEvent.change(input, { target: { value: '10' } });
    
    const saveSectionBtn = screen.getByRole('button', { name: /Save APP SETTINGS/i });
    fireEvent.click(saveSectionBtn);
    fireEvent.click(screen.getByRole('button', { name: /Confirm/i }));
    
    await waitFor(() => {
      expect(configApi.updateConfigSection).toHaveBeenCalledWith('app', expect.objectContaining({ times_to_run: 10 }));
    });
  });

  test('keeps profile actions out of the basic settings editor', async () => {
    render(<Configuration />);
    
    await waitFor(() => {
      expect(screen.getByLabelText(/Times to Run/i)).toBeInTheDocument();
    });

    expect(screen.queryByRole('button', { name: /^Save Profile$/i })).not.toBeInTheDocument();
  });
});
