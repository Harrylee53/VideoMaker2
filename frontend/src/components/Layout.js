import React, { useState } from 'react';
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

  return (
    <div className="app-layout">
      <Navbar theme={theme} onToggleTheme={onToggleTheme} onToggleSidebar={toggleSidebar} />
      <div className="app-body">
        <Sidebar isOpen={sidebarOpen} onNavigate={handleNavigate} />
        {sidebarOpen && <div className="sidebar-overlay" onClick={handleNavigate} />}
        <main className="app-content">{children}</main>
      </div>
    </div>
  );
};

export default Layout;
