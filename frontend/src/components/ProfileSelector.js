import React, { useState, useEffect } from 'react';
import { getProfiles, deleteProfile } from '../api/config';

const ProfileSelector = ({ onSelect, onCancel }) => {
  const [profiles, setProfiles] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchProfiles();
  }, []);

  const fetchProfiles = async () => {
    try {
      const response = await getProfiles();
      setProfiles(response.data || []);
    } catch (error) {
      console.error('Failed to fetch profiles:', error);
    } finally {
      setLoading(false);
    }
  };

  const handleDelete = async (e, name) => {
    e.stopPropagation();
    if (window.confirm(`Are you sure you want to delete profile "${name}"?`)) {
      try {
        await deleteProfile(name);
        fetchProfiles();
      } catch (error) {
        console.error('Failed to delete profile:', error);
      }
    }
  };

  if (loading) return <div>Loading profiles...</div>;

  return (
    <div className="list-group">
      {profiles.length === 0 ? (
        <div className="text-center p-3 text-muted">No profiles found</div>
      ) : (
        profiles.map((profile) => (
          <button
            key={profile}
            type="button"
            className="list-group-item list-group-item-action d-flex justify-content-between align-items-center"
            onClick={() => onSelect(profile)}
          >
            {profile}
            <span 
              className="btn btn-sm btn-outline-danger"
              onClick={(e) => handleDelete(e, profile)}
            >
              Delete
            </span>
          </button>
        ))
      )}
    </div>
  );
};

export default ProfileSelector;
