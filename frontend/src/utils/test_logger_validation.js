import logger from './logger';

// Test valid log levels
const validLevels = ['trace', 'debug', 'info', 'warn', 'error', 'silent'];

// Test invalid log levels
const invalidLevels = ['invalid', 'verbose', 'critical', 'fatal', ''];

// Mock process.env for testing
const originalEnv = process.env;

describe('Logger Validation Tests', () => {
  beforeEach(() => {
    // Reset process.env to original state
    process.env = { ...originalEnv };
    // Clear any existing logger handlers
    jest.resetModules();
  });

  afterAll(() => {
    // Restore original environment
    process.env = originalEnv;
  });

  test('should accept valid log levels', () => {
    validLevels.forEach(level => {
      process.env.REACT_APP_LOG_LEVEL = level;
      process.env.NODE_ENV = 'development';

      // Re-import logger to get fresh instance
      const logger = require('./logger').default;

      // The logger should be set to the specified level
      expect(logger.getLevel()).toBe(level);
    });
  });

  test('should reject invalid log levels and fall back to default', () => {
    invalidLevels.forEach(level => {
      process.env.REACT_APP_LOG_LEVEL = level;
      process.env.NODE_ENV = 'development';

      // Re-import logger to get fresh instance
      const logger = require('./logger').default;

      // Should fall back to default 'debug' level for development
      expect(logger.getLevel()).toBe('debug');
    });
  });

  test('should use info level as default in production', () => {
    process.env.NODE_ENV = 'production';
    delete process.env.REACT_APP_LOG_LEVEL;

    // Re-import logger to get fresh instance
    const logger = require('./logger').default;

    // Should use 'info' level as default for production
    expect(logger.getLevel()).toBe('info');
  });
});
