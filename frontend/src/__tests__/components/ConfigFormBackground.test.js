import React from 'react';
import { fireEvent, render, screen } from '@testing-library/react';
import ConfigForm from '../../components/ConfigForm';

test('uses friendly dropdowns and selectable random pools for backgrounds', () => {
  const updateField = jest.fn();
  const props = {
    config: { background: { background_video: 'minecraft', background_audio: 'lofi', background_video_mode: 'single', background_audio_mode: 'single' } },
    updateField,
    saveConfig: jest.fn(),
    modified: {},
    isValid: () => true,
    activeSection: 'background',
    assetOptions: {
      videos: [{ key: 'minecraft', label: 'Minecraft', filename: 'minecraft.mp4', downloaded: true }, { key: 'gta', label: 'GTA', filename: 'gta.mp4', downloaded: true }],
      audios: [{ key: 'lofi', label: 'Lofi', filename: 'lofi.mp3', downloaded: true }],
    },
  };
  const { rerender } = render(<ConfigForm {...props} />);

  expect(screen.getByRole('combobox', { name: /Video/i })).toHaveDisplayValue('Minecraft');
  expect(screen.getByRole('combobox', { name: /Audio track/i })).toHaveDisplayValue('Lofi');
  fireEvent.change(screen.getAllByRole('combobox', { name: /Selection mode/i })[0], { target: { value: 'random_pool' } });
  expect(updateField).toHaveBeenCalledWith('background', 'background_video_mode', 'random_pool');

  rerender(<ConfigForm {...props} config={{ background: { ...props.config.background, background_video_mode: 'random_pool', background_video_pool: ['minecraft'] } }} />);
  fireEvent.click(screen.getByText('1 selected'));
  expect(screen.getByRole('checkbox', { name: /Minecraft/i })).toBeChecked();
  fireEvent.click(screen.getByRole('checkbox', { name: /GTA/i }));
  expect(updateField).toHaveBeenCalledWith('background', 'background_video_pool', ['minecraft', 'gta']);
});
