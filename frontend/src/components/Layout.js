import React, { useEffect, useState } from 'react';
import Navbar from './Navbar';
import Sidebar from './Sidebar';

const Layout = ({ children, theme, onToggleTheme }) => {
  const [sidebarOpen, setSidebarOpen] = useState(false);

  const handleNavigate = () => {
    setSidebarOpen(false);
  };

  const toggleSidebar = () => {
    setSidebarOpen((prev) => !prev);
  };

  useEffect(() => {
    if (!sidebarOpen) return undefined;
    const closeOnEscape = (event) => {
      if (event.key === 'Escape') setSidebarOpen(false);
    };
    window.addEventListener('keydown', closeOnEscape);
    return () => window.removeEventListener('keydown', closeOnEscape);
  }, [sidebarOpen]);

  return (
    <div className="app-layout">
      <Navbar theme={theme} onToggleTheme={onToggleTheme} onToggleSidebar={toggleSidebar} sidebarOpen={sidebarOpen} />
      <div className="app-body">
        <Sidebar isOpen={sidebarOpen} onNavigate={handleNavigate} />
        {sidebarOpen && <button className="sidebar-overlay" type="button" aria-label="Close navigation" onClick={handleNavigate} />}
        <main className="app-content">{children}</main>
      </div>
    </div>
  );
};

export default Layout;
