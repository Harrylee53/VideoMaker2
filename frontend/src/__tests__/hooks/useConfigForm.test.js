import { renderHook, act } from '@testing-library/react';
import { useConfigForm } from '../../hooks/useConfigForm';
import * as configApi from '../../api/config';

// Mock the API calls
jest.mock('../../api/config', () => ({
  getConfig: jest.fn(),
  updateConfigSection: jest.fn(),
}));

describe('useConfigForm hook - race condition fix', () => {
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
    configApi.updateConfigSection.mockResolvedValue({ data: { success: true } });
  });

  test('preserves concurrent modifications during save', async () => {
    const { result } = renderHook(() => useConfigForm());

    // Wait for initial config load
    await act(async () => {
      await new Promise(resolve => setTimeout(resolve, 100));
    });

    // Simulate user making changes to multiple sections
    act(() => {
      result.current.updateField('app', 'times_to_run', 10);
      result.current.updateField('tts', 'voice_choice', 'elevenlabs');
    });

    // Verify modifications are tracked
    expect(result.current.modified).toEqual({
      app: { times_to_run: true },
      tts: { voice_choice: true }
    });

    // Simulate saving only the 'app' section while 'tts' section has concurrent changes
    await act(async () => {
      await result.current.saveConfig('app');
    });

    // The fix should preserve the 'tts' modifications even after fetchConfig() is called
    expect(result.current.modified).toEqual({
      tts: { voice_choice: true }
    });
  });

  test('handles empty modified state correctly', async () => {
    const { result } = renderHook(() => useConfigForm());

    // Wait for initial config load
    await act(async () => {
      await new Promise(resolve => setTimeout(resolve, 100));
    });

    // No modifications made
    expect(result.current.modified).toEqual({});

    // Save without any modifications
    await act(async () => {
      await result.current.saveConfig();
    });

    // Should still be empty
    expect(result.current.modified).toEqual({});
  });
});
