import loglevel from 'loglevel';

// Create logger instance
const logger = loglevel.getLogger('app');

// Set log level based on environment
const setLogLevel = () => {
  // Default to 'info' level for production, 'debug' for development
  const defaultLevel = process.env.NODE_ENV === 'production' ? 'info' : 'debug';

  // Allow override via environment variable
  const envLevel = process.env.REACT_APP_LOG_LEVEL;

  // Validate envLevel against allowed log levels
  const allowedLevels = ['trace', 'debug', 'info', 'warn', 'error', 'silent'];
  let level = defaultLevel;

  if (envLevel) {
    if (allowedLevels.includes(envLevel)) {
      level = envLevel;
    } else {
      // Invalid log level provided, fall back to default and warn
      level = defaultLevel;
      logger.warn(`Invalid REACT_APP_LOG_LEVEL value: '${envLevel}'. Falling back to default level: ${defaultLevel}`);
    }
  }

  // Set the log level
  logger.setLevel(level);
};

// Add structured logging support
const originalFactory = logger.methodFactory;
logger.methodFactory = function (methodName, logLevel, loggerName) {
  const rawMethod = originalFactory(methodName, logLevel, loggerName);

  return function (...args) {
    // Add structured metadata
    const timestamp = new Date().toISOString();
    const logData = {
      timestamp,
      level: methodName.toUpperCase(),
      logger: loggerName,
      message: args.length === 1 ? args[0] : args,
    };

    // Check if we're in production environment
    const isProduction = process.env.NODE_ENV === 'production';

    if (isProduction) {
      // In production, use the object shape for structured logging
      rawMethod(logData);
    } else {
      // In development, pass structured fields as separate arguments for better readability
      rawMethod(`[${timestamp}] ${methodName.toUpperCase()}:`, ...args);
    }
  };
};

// Initialize logger with environment-based settings
setLogLevel();

// Add the initialization log after structured logging is configured
logger.info(`Logger initialized with level: ${logger.getLevel()}`);

// Export the configured logger
export default logger;
