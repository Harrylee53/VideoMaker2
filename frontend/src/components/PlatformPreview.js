import React from 'react';
import { PLATFORMS } from '../utils/constants';

/**
 * Platform-specific preview component
 * Shows what a post would look like on each platform
 */

const YouTubePreview = ({ title, description, hashtags }) => {
  const fullDescription = description 
    ? `${description}\n\n${hashtags ? hashtags.split(',').map(t => `#${t.trim()}`).join(' ') : ''}`
    : (hashtags ? hashtags.split(',').map(t => `#${t.trim()}`).join(' ') : '');
    
  return (
    <div style={{
      background: '#fff',
      borderRadius: '12px',
      padding: '12px',
      border: '1px solid #e5e5e5',
      maxWidth: '100%'
    }}>
      {/* Thumbnail placeholder */}
      <div style={{
        background: 'linear-gradient(135deg, #ff0000 0%, #cc0000 100%)',
        borderRadius: '8px',
        height: '120px',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        marginBottom: '12px',
        color: 'white',
        fontSize: '2rem'
      }}>
        ▶
      </div>
      
      {/* Title */}
      <div style={{
        fontWeight: '600',
        fontSize: '0.95rem',
        marginBottom: '8px',
        color: '#0f0f0f',
        lineHeight: '1.3'
      }}>
        {title || 'Video Title'}
      </div>
      
      {/* Channel info */}
      <div style={{
        display: 'flex',
        alignItems: 'center',
        gap: '8px',
        marginBottom: '8px'
      }}>
        <div style={{
          width: '24px',
          height: '24px',
          borderRadius: '50%',
          background: '#606060'
        }} />
        <div style={{
          fontSize: '0.85rem',
          color: '#606060'
        }}>
          Your Channel
        </div>
      </div>
      
      {/* Description with hashtags */}
      {fullDescription && (
        <div style={{
          fontSize: '0.8rem',
          color: '#606060',
          whiteSpace: 'pre-wrap',
          maxHeight: '80px',
          overflow: 'hidden'
        }}>
          {fullDescription}
        </div>
      )}
    </div>
  );
};

const FacebookPreview = ({ title, description, hashtags }) => {
  const hashtagText = hashtags 
    ? hashtags.split(',').map(t => `#${t.trim()}`).join(' ') 
    : '';
    
  return (
    <div style={{
      background: '#fff',
      borderRadius: '8px',
      padding: '12px',
      border: '1px solid #ddd',
      maxWidth: '100%'
    }}>
      {/* User info header */}
      <div style={{
        display: 'flex',
        alignItems: 'center',
        gap: '10px',
        marginBottom: '12px'
      }}>
        <div style={{
          width: '40px',
          height: '40px',
          borderRadius: '50%',
          background: '#1877f2'
        }} />
        <div>
          <div style={{ fontWeight: '600', fontSize: '0.9rem' }}>Your Page</div>
          <div style={{ fontSize: '0.75rem', color: '#65676b' }}>Just now · 🌍</div>
        </div>
      </div>
      
      {/* Post content */}
      <div style={{ marginBottom: '12px' }}>
        {title && (
          <div style={{
            fontWeight: '600',
            fontSize: '1rem',
            marginBottom: '8px'
          }}>
            {title}
          </div>
        )}
        {description && (
          <div style={{
            fontSize: '0.9rem',
            color: '#1c1e21',
            marginBottom: '8px',
            whiteSpace: 'pre-wrap'
          }}>
            {description}
          </div>
        )}
        {hashtagText && (
          <div style={{
            fontSize: '0.85rem',
            color: '#1877f2'
          }}>
            {hashtagText}
          </div>
        )}
      </div>
      
      {/* Video placeholder */}
      <div style={{
        background: '#f0f2f5',
        borderRadius: '8px',
        height: '140px',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        color: '#65676b'
      }}>
        ▶ Video
      </div>
      
      {/* Action buttons */}
      <div style={{
        display: 'flex',
        justifyContent: 'space-around',
        paddingTop: '10px',
        borderTop: '1px solid #eee',
        marginTop: '10px'
      }}>
        {['Like', 'Comment', 'Share'].map(action => (
          <div key={action} style={{
            fontSize: '0.85rem',
            color: '#65676b',
            fontWeight: '500'
          }}>
            {action}
          </div>
        ))}
      </div>
    </div>
  );
};

const InstagramPreview = ({ title, hashtags }) => {
  const hashtagText = hashtags 
    ? hashtags.split(',').map(t => `#${t.trim()}`).join(' ') 
    : '';
    
  return (
    <div style={{
      background: '#fff',
      borderRadius: '8px',
      padding: '0',
      border: '1px solid #dbdbdb',
      maxWidth: '100%',
      overflow: 'hidden'
    }}>
      {/* Header */}
      <div style={{
        display: 'flex',
        alignItems: 'center',
        gap: '10px',
        padding: '10px 12px',
        borderBottom: '1px solid #efefef'
      }}>
        <div style={{
          width: '28px',
          height: '28px',
          borderRadius: '50%',
          background: 'linear-gradient(45deg, #f09433, #e6683c, #dc2743, #cc2366, #bc1888)'
        }} />
        <div style={{ fontWeight: '600', fontSize: '0.85rem' }}>your_account</div>
      </div>
      
      {/* Video/Image placeholder */}
      <div style={{
        background: '#fafafa',
        height: '180px',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        color: '#999'
      }}>
        📷 / 🎬
      </div>
      
      {/* Action bar */}
      <div style={{
        padding: '8px 12px',
        display: 'flex',
        gap: '16px'
      }}>
        <span>❤️</span>
        <span>💬</span>
        <span>➤</span>
      </div>
      
      {/* Caption */}
      <div style={{
        padding: '0 12px 12px',
        fontSize: '0.85rem'
      }}>
        <span style={{ fontWeight: '600', marginRight: '6px' }}>your_account</span>
        {title && <span>{title}</span>}
        {hashtagText && (
          <div style={{ color: '#00376b', marginTop: '4px' }}>
            {hashtagText}
          </div>
        )}
      </div>
    </div>
  );
};

const TikTokPreview = ({ title, description, hashtags }) => {
  const hashtagText = hashtags 
    ? hashtags.split(',').map(t => `#${t.trim()}`).join(' ') 
    : '';
    
  return (
    <div style={{
      background: '#000',
      borderRadius: '8px',
      padding: '0',
      border: '1px solid #333',
      maxWidth: '100%',
      overflow: 'hidden',
      color: '#fff'
    }}>
      {/* Video placeholder */}
      <div style={{
        height: '220px',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        color: '#fff',
        fontSize: '2rem'
      }}>
        🎵
      </div>
      
      {/* Side actions */}
      <div style={{
        position: 'absolute',
        right: '10px',
        top: '50%',
        transform: 'translateY(-60px)',
        display: 'flex',
        flexDirection: 'column',
        gap: '16px',
        alignItems: 'center'
      }}>
        {['❤️', '💬', '↪️', '➤'].map((icon, i) => (
          <div key={i} style={{ fontSize: '1.4rem' }}>{icon}</div>
        ))}
      </div>
      
      {/* Caption overlay */}
      <div style={{
        position: 'absolute',
        bottom: '40px',
        left: '10px',
        right: '50px',
        fontSize: '0.85rem'
      }}>
        {title && (
          <div style={{ fontWeight: '600', marginBottom: '4px' }}>
            @{title}
          </div>
        )}
        <div style={{ marginBottom: '4px' }}>
          {description || 'Description...'}
        </div>
        {hashtagText && (
          <div style={{ color: '#fff' }}>
            {hashtagText}
          </div>
        )}
      </div>
    </div>
  );
};

/**
 * Main PlatformPreview component
 * Renders preview for selected platforms
 */
const PlatformPreview = ({ platform, title, description, hashtags }) => {
  const platformConfigs = {
    [PLATFORMS.YOUTUBE]: {
      component: YouTubePreview,
      icon: '▶️',
      label: 'YouTube'
    },
    [PLATFORMS.FACEBOOK]: {
      component: FacebookPreview,
      icon: '📘',
      label: 'Facebook'
    },
    [PLATFORMS.INSTAGRAM]: {
      component: InstagramPreview,
      icon: '📸',
      label: 'Instagram'
    },
    [PLATFORMS.TIKTOK]: {
      component: TikTokPreview,
      icon: '🎵',
      label: 'TikTok'
    }
  };

  const config = platformConfigs[platform];
  if (!config) return null;

  const Component = config.component;

  return (
    <div style={{
      border: '1px solid var(--border-color)',
      borderRadius: 'var(--radius-md)',
      padding: '12px',
      background: 'var(--bg-secondary)'
    }}>
      <div style={{
        display: 'flex',
        alignItems: 'center',
        gap: '6px',
        marginBottom: '10px',
        fontWeight: '600',
        fontSize: '0.9rem'
      }}>
        <span>{config.icon}</span>
        <span>{config.label}</span>
      </div>
      <Component 
        title={title} 
        description={description} 
        hashtags={hashtags} 
      />
    </div>
  );
};

export default PlatformPreview;
