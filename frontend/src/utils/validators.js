export const validateEmail = (email) => {
  const pattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
  return pattern.test(email);
};

export const validateUrl = (url) => {
  try {
    new URL(url);
    return true;
  } catch {
    return false;
  }
};

export const validateVideoFile = (file) => {
  const validTypes = ['video/mp4', 'video/avi', 'video/mov', 'video/wmv'];
  return file && validTypes.includes(file.type);
};

export const validateRequired = (value) => {
  return value !== null && value !== undefined && value !== '';
};
