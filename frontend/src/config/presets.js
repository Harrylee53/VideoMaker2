export const CONFIG_PRESETS = {
  beginner: {
    name: 'Beginner',
    description: 'Simplified interface with essential settings only. Perfect for first-time users.',
    hiddenSections: ['ffmpeg', 'video_quality', 'audio_mixing', 'ai_text', 'playwright', 'gpu'],
    defaults: {
      app: {
        times_to_run: 1,
        storymode: true,
        storymode_max_length: 3000,
      },
      tts: {
        voice_choice: 'googletranslate',
        tts_lang: 'en',
      },
      background: {
        background_audio_volume: 0.15,
      },
      compilations: {
        target_fps: 30,
        encoder_preset: 'medium',
      },
    },
    rawEditing: false,
  },
  advanced: {
    name: 'Advanced',
    description: 'Full access to all settings with recommended defaults for quality output.',
    hiddenSections: [],
    defaults: {
      app: {
        times_to_run: 1,
        storymode: true,
        storymode_max_length: 5000,
        theme: 'default',
        allow_nsfw: false,
      },
      tts: {
        voice_choice: 'googletranslate',
        tts_lang: 'en',
        elevenlabs_voice: 'default',
        tiktok_voice: 'en_us_ghostface',
      },
      background: {
        background_audio: 'minecraft.mp3',
        background_audio_volume: 0.15,
        background_thumbnail: false,
      },
      compilations: {
        target_fps: 30,
        encoder_preset: 'medium',
        zoom: 1.0,
      },
      video_quality: {
        output: {
          resolution: '1080x1920',
          fps: 30,
        },
        quality: {
          crf: 23,
        },
      },
      audio_mixing: {
        mixing: {
          ducking: true,
          normalize: true,
        },
      },
      ffmpeg: {
        hardware: {
          encoder: 'auto',
        },
        encoding: {
          preset: 'medium',
          crf: 23,
        },
      },
      ai_text: {
        ai_translation: false,
        ai_translation_language: 'en',
      },
      playwright: {
        headless: true,
        slow_mo: 0,
      },
      gpu: {
        use_gpu: false,
      },
    },
    rawEditing: false,
  },
  expert: {
    name: 'Expert',
    description: 'Unrestricted access with raw config editing enabled for maximum control.',
    hiddenSections: [],
    defaults: {
      app: {
        times_to_run: 1,
        storymode: true,
        storymode_max_length: 10000,
        theme: 'default',
        allow_nsfw: true,
        proxy: null,
        reddit_id: null,
      },
      tts: {
        voice_choice: 'googletranslate',
        tts_lang: 'en',
        elevenlabs_voice: 'default',
        elevenlabs_model: 'eleven_monolingual_v1',
        tiktok_voice: 'en_us_ghostface',
        aws_polly_voice: 'Joey',
        stream_elements_voice: 'Brian',
      },
      background: {
        background_audio: 'minecraft.mp3',
        background_audio_volume: 0.15,
        background_thumbnail: true,
        background_thumbnail_font_size: 64,
        background_thumbnail_font_family: 'arial',
        background_thumbnail_font_color: '#ffffff',
      },
      compilations: {
        target_fps: 60,
        encoder_preset: 'fast',
        zoom: 1.0,
        max_duration: 60,
      },
      video_quality: {
        output: {
          resolution: '1080x1920',
          fps: 60,
        },
        quality: {
          crf: 20,
        },
      },
      audio_mixing: {
        mixing: {
          ducking: true,
          normalize: true,
          loudness: -16,
        },
      },
      ffmpeg: {
        hardware: {
          encoder: 'nvidia',
        },
        encoding: {
          preset: 'fast',
          crf: 20,
        },
      },
      ai_text: {
        ai_translation: true,
        ai_translation_language: 'en',
        ai_model: 'gpt-4',
      },
      playwright: {
        headless: true,
        slow_mo: 0,
        timeout: 30000,
      },
      gpu: {
        use_gpu: true,
        gpu_device: 0,
      },
    },
    rawEditing: true,
  },
};

export function applyPreset(presetName, currentConfig) {
  const preset = CONFIG_PRESETS[presetName];
  if (!preset) {
    return currentConfig;
  }

  const merged = { ...currentConfig };

  for (const [section, values] of Object.entries(preset.defaults)) {
    if (!merged[section]) {
      merged[section] = {};
    }
    for (const [key, value] of Object.entries(values)) {
      if (typeof value === 'object' && value !== null && !Array.isArray(value)) {
        merged[section][key] = { ...merged[section][key], ...value };
      } else if (merged[section][key] === undefined) {
        merged[section][key] = value;
      }
    }
  }

  return merged;
}
