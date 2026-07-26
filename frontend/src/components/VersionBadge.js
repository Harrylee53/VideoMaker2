import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { getSystemStatus } from '../api/system';

const formatBuildDate = (builtAt) => {
  if (!builtAt) return '';
  const date = new Date(builtAt);
  if (Number.isNaN(date.getTime())) return '';
  return new Intl.DateTimeFormat(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  }).format(date);
};

const VersionBadge = () => {
  const [build, setBuild] = useState(null);

  useEffect(() => {
    let mounted = true;
    getSystemStatus()
      .then(({ data }) => {
        if (mounted) setBuild(data);
      })
      .catch(() => {
        if (mounted) setBuild(null);
      });
    return () => { mounted = false; };
  }, []);

  if (!build) return null;

  const buildDate = formatBuildDate(build.built_at);
  const label = build.packaged
    ? `v${build.version} · ${build.build_id}`
    : `v${build.version} · source`;
  const title = build.packaged
    ? `Packaged edition${buildDate ? ` built ${buildDate}` : ''}`
    : 'Running from source code';

  return (
    <Link className="version-badge" to="/settings/system" title={title} aria-label={`${label}. Open system overview`}>
      {label}
    </Link>
  );
};

export default VersionBadge;
