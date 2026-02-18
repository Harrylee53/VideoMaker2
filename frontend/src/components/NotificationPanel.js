import React from 'react';
import { useNotifications } from '../context/NotificationContext';

// Format timestamp to relative time
const formatTimestamp = (timestamp) => {
  const now = new Date();
  const date = new Date(timestamp);
  const diffMs = now - date;
  const diffSec = Math.floor(diffMs / 1000);
  const diffMin = Math.floor(diffSec / 60);
  const diffHour = Math.floor(diffMin / 60);
  const diffDay = Math.floor(diffHour / 24);

  if (diffSec < 60) return 'Just now';
  if (diffMin < 60) return `${diffMin}m ago`;
  if (diffHour < 24) return `${diffHour}h ago`;
  if (diffDay < 7) return `${diffDay}d ago`;
  
  return date.toLocaleDateString();
};

// CheckIcon for success
const CheckIcon = () => (
  <svg
    xmlns="http://www.w3.org/2000/svg"
    width="16"
    height="16"
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    strokeWidth="2"
    strokeLinecap="round"
    strokeLinejoin="round"
  >
    <polyline points="20 6 9 17 4 12" />
  </svg>
);

// XIcon for error
const XIcon = () => (
  <svg
    xmlns="http://www.w3.org/2000/svg"
    width="16"
    height="16"
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    strokeWidth="2"
    strokeLinecap="round"
    strokeLinejoin="round"
  >
    <line x1="18" y1="6" x2="6" y2="18" />
    <line x1="6" y1="6" x2="18" y2="18" />
  </svg>
);

// InfoIcon for info
const InfoIcon = () => (
  <svg
    xmlns="http://www.w3.org/2000/svg"
    width="16"
    height="16"
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    strokeWidth="2"
    strokeLinecap="round"
    strokeLinejoin="round"
  >
    <circle cx="12" cy="12" r="10" />
    <line x1="12" y1="16" x2="12" y2="12" />
    <line x1="12" y1="8" x2="12.01" y2="8" />
  </svg>
);

const NotificationItem = ({ notification, onMarkAsRead, onRemove }) => {
  const { id, title, message, timestamp, read, type, success } = notification;

  const handleClick = () => {
    if (!read) {
      onMarkAsRead(id);
    }
  };

  const getTypeStyles = () => {
    if (type === 'success' || success === true) {
      return {
        icon: <CheckIcon />,
        iconClass: 'notification-icon-success',
        itemClass: 'notification-item-success',
      };
    }
    if (type === 'error' || success === false) {
      return {
        icon: <XIcon />,
        iconClass: 'notification-icon-error',
        itemClass: 'notification-item-error',
      };
    }
    return {
      icon: <InfoIcon />,
      iconClass: 'notification-icon-info',
      itemClass: 'notification-item-info',
    };
  };

  const typeStyles = getTypeStyles();

  return (
    <div
      className={`notification-item ${typeStyles.itemClass} ${!read ? 'notification-item-unread' : ''}`}
      onClick={handleClick}
      role="button"
      tabIndex={0}
      onKeyDown={(e) => e.key === 'Enter' && handleClick()}
    >
      <div className={`notification-item-icon ${typeStyles.iconClass}`}>
        {typeStyles.icon}
      </div>
      <div className="notification-item-content">
        <div className="notification-item-title">{title}</div>
        <div className="notification-item-message">{message}</div>
        <div className="notification-item-time">{formatTimestamp(timestamp)}</div>
      </div>
      <button
        className="notification-item-close"
        onClick={(e) => {
          e.stopPropagation();
          onRemove(id);
        }}
        aria-label="Remove notification"
      >
        <XIcon />
      </button>
    </div>
  );
};

const NotificationPanel = ({ onClose }) => {
  const {
    notifications,
    unreadCount,
    markAsRead,
    markAllAsRead,
    removeNotification,
    clearAll,
  } = useNotifications();

  return (
    <div className="notification-panel" role="dialog" aria-label="Notifications">
      <div className="notification-panel-header">
        <h3 className="notification-panel-title">
          Notifications
          {unreadCount > 0 && (
            <span className="notification-panel-count">({unreadCount} unread)</span>
          )}
        </h3>
        <div className="notification-panel-actions">
          {notifications.length > 0 && unreadCount > 0 && (
            <button
              className="btn btn-secondary btn-sm"
              onClick={markAllAsRead}
            >
              Mark all read
            </button>
          )}
          {notifications.length > 0 && (
            <button
              className="btn btn-secondary btn-sm"
              onClick={clearAll}
            >
              Clear all
            </button>
          )}
        </div>
      </div>

      <div className="notification-panel-content">
        {notifications.length === 0 ? (
          <div className="notification-panel-empty">
            <p>No notifications</p>
          </div>
        ) : (
          <div className="notification-list">
            {notifications.map((notification) => (
              <NotificationItem
                key={notification.id}
                notification={notification}
                onMarkAsRead={markAsRead}
                onRemove={removeNotification}
              />
            ))}
          </div>
        )}
      </div>
    </div>
  );
};

export default NotificationPanel;
