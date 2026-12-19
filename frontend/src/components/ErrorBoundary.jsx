import { Component } from "react";

/** Shows a readable message instead of a blank page if a screen fails. The rest of the app keeps working. */
export default class ErrorBoundary extends Component {
  constructor(props) { super(props); this.state = { error: null }; }
  static getDerivedStateFromError(error) { return { error }; }
  componentDidCatch(error, info) { console.error("Screen failed:", error, info); }
  componentDidUpdate(prev) { if (prev.resetKey !== this.props.resetKey && this.state.error) this.setState({ error: null }); }
  render() {
    if (!this.state.error) return this.props.children;
    return (
      <div className="page">
        <div className="alert alert-error">
          <strong>This page could not load.</strong> Try another menu item, or reload the page. If it keeps happening, send the message below to support.
          <div className="small" style={{ marginTop: 6, fontFamily: "monospace" }}>{String(this.state.error?.message || this.state.error)}</div>
        </div>
        <button onClick={() => this.setState({ error: null })}>Try again</button>
      </div>
    );
  }
}
