import React from 'react';

const BleSenseLogo = ({ size = 40, showText = false, subtitle = '', className = '' }) => {
  return (
    <div
      className={`ble-sense-brand ${className}`.trim()}
      style={{
        display: 'inline-flex',
        alignItems: 'center',
        gap: showText ? '12px' : '0',
      }}
    >
      <div
        className="ble-sense-icon-badge"
        style={{
          width: `${size}px`,
          height: `${size}px`,
          borderRadius: `${Math.round(size * 0.28)}px`,
          background: 'linear-gradient(135deg, var(--accent-teal), var(--accent-violet))',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          flexShrink: 0,
          boxShadow: '0 8px 20px rgba(60, 213, 204, 0.25), 0 4px 12px rgba(139, 92, 246, 0.25)',
          border: '1px solid rgba(255, 255, 255, 0.22)',
        }}
      >
        <svg
          width={Math.round(size * 0.66)}
          height={Math.round(size * 0.66)}
          viewBox="0 0 32 32"
          fill="none"
          aria-hidden="true"
        >
          {/* Symmetric Bluetooth rune */}
          <path
            d="M7.5 10.5L18.5 21.5L13 27V5L18.5 10.5L7.5 21.5"
            stroke="#ffffff"
            strokeWidth="2.4"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
          {/* Telemetry signal waves */}
          <path
            d="M21.5 12.2a5.5 5.5 0 0 1 0 7.6"
            stroke="#ffffff"
            strokeWidth="2.1"
            strokeLinecap="round"
            opacity="0.92"
          />
          <path
            d="M24.5 9.2a9.6 9.6 0 0 1 0 13.6"
            stroke="#ffffff"
            strokeWidth="2"
            strokeLinecap="round"
            opacity="0.65"
          />
        </svg>
      </div>

      {showText && (
        <div style={{ display: 'flex', flexDirection: 'column', lineHeight: 1.15 }}>
          <span
            style={{
              fontSize: '1.22rem',
              fontWeight: 800,
              letterSpacing: '-0.4px',
              color: 'var(--text-main)',
              whiteSpace: 'nowrap',
            }}
          >
            BLE{' '}
            <span
              style={{
                background: 'linear-gradient(135deg, var(--accent-teal), var(--accent-violet))',
                WebkitBackgroundClip: 'text',
                WebkitTextFillColor: 'transparent',
              }}
            >
              Sense
            </span>
          </span>
          {subtitle && (
            <span
              style={{
                fontSize: '0.68rem',
                fontWeight: 600,
                letterSpacing: '0.08em',
                textTransform: 'uppercase',
                color: 'var(--text-secondary)',
                marginTop: '2px',
              }}
            >
              {subtitle}
            </span>
          )}
        </div>
      )}
    </div>
  );
};

export default BleSenseLogo;
