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
          width={Math.round(size * 0.64)}
          height={Math.round(size * 0.64)}
          viewBox="0 0 48 48"
          fill="none"
          aria-hidden="true"
        >
          {/* Bluetooth rune */}
          <path
            d="M19 10v28l10-8.5-16-11M19 38l10-8.5-16-11"
            stroke="#ffffff"
            strokeWidth="3"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
          {/* Telemetry signal arcs */}
          <path
            d="M33.5 18a9 9 0 0 1 0 12"
            stroke="#ffffff"
            strokeWidth="2.6"
            strokeLinecap="round"
            opacity="0.92"
          />
          <path
            d="M38 13.5a15 15 0 0 1 0 21"
            stroke="#ffffff"
            strokeWidth="2.3"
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
