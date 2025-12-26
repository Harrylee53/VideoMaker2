import React from 'react';
import { Link } from 'react-router-dom';

const NotFound = () => {
  return (
    <div>
      <div className="page-header">
        <h1 className="page-title">404</h1>
        <p className="page-description">The page you are looking for does not exist.</p>
      </div>

      <div className="card">
        <div className="text-secondary" style={{ marginBottom: '16px' }}>
          Use the sidebar to navigate to an existing page.
        </div>
        <Link to="/" className="btn btn-primary">
          Go to Dashboard
        </Link>
      </div>
    </div>
  );
};

export default NotFound;
