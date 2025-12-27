import { useEffect, useCallback } from 'react';
import { useLocalStorage } from './useLocalStorage';
import { THEME } from '../utils/constants';

export const useTheme = () => {
  const [theme, setTheme] = useLocalStorage('vm2-theme', THEME.LIGHT);

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
  }, [theme]);

  const toggleTheme = useCallback(() => {
    setTheme((prev) => (prev === THEME.DARK ? THEME.LIGHT : THEME.DARK));
  }, [setTheme]);

  return { theme, setTheme, toggleTheme };
};
