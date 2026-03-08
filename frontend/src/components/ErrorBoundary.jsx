import React from 'react';

export default class ErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, error: null };
  }

  static getDerivedStateFromError(error) {
    return { hasError: true, error };
  }

  componentDidCatch(error, info) {
    console.error('[ErrorBoundary]', error, info.componentStack);
  }

  render() {
    if (this.state.hasError) {
      return (
        <div style={{
          padding: '2rem',
          margin: '1rem',
          background: 'rgba(255,60,60,0.08)',
          border: '1px solid var(--accent, #ff3c3c)',
          borderRadius: '8px',
          color: '#ccc',
          fontFamily: 'monospace',
        }}>
          <h3 style={{ color: 'var(--accent, #ff3c3c)', margin: '0 0 0.5rem' }}>
            Component Error
          </h3>
          <p style={{ margin: '0 0 1rem', fontSize: '0.85rem' }}>
            {this.state.error?.message || 'An unexpected error occurred in this section.'}
          </p>
          <button
            onClick={() => this.setState({ hasError: false, error: null })}
            style={{
              padding: '0.4rem 1rem',
              background: 'var(--accent, #ff3c3c)',
              color: '#fff',
              border: 'none',
              borderRadius: '4px',
              cursor: 'pointer',
              fontSize: '0.8rem',
            }}
          >
            Retry
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}
