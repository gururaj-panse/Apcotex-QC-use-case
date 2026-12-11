import { Component, type ErrorInfo, type ReactNode } from 'react';
export class ErrorBoundary extends Component<{ children: ReactNode }, { error: boolean }> {
  state = { error: false };
  static getDerivedStateFromError() {
    return { error: true };
  }
  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error('Application rendering failed', error.name, info.componentStack);
  }
  render() {
    return this.state.error ? (
      <main className="fatal">
        <h1>The workspace could not be loaded</h1>
        <p>
          Reload to retry. If this continues, preserve your browser data and contact your
          administrator.
        </p>
        <button className="button primary" onClick={() => window.location.reload()}>
          Reload workspace
        </button>
      </main>
    ) : (
      this.props.children
    );
  }
}
