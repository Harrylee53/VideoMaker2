import logger from './logger';

// Test the logger functionality
console.log('Testing logger in development mode...');

// Test different log levels
logger.debug('This is a debug message');
logger.info('This is an info message');
logger.warn('This is a warning message');
logger.error('This is an error message');

// Test with multiple arguments
logger.info('User', { id: 123, name: 'John Doe' }, 'logged in');
logger.error('Failed to load', 'config', 'file');

console.log('Logger test completed.');
