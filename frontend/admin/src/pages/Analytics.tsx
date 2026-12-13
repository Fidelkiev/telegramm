import './Analytics.css'

function Analytics() {
  return (
    <div className="analytics">
      <div className="page-header">
        <h2>Analytics</h2>
      </div>

      <div className="analytics-grid">
        <div className="analytics-card">
          <h3>Messages Over Time</h3>
          <div className="chart-placeholder">
            <p>Chart will be displayed here</p>
          </div>
        </div>

        <div className="analytics-card">
          <h3>Cost Breakdown</h3>
          <div className="stats-list">
            <div className="stat-row">
              <span>LLM Requests</span>
              <strong>$0.00</strong>
            </div>
            <div className="stat-row">
              <span>Embeddings</span>
              <strong>$0.00</strong>
            </div>
            <div className="stat-row">
              <span>Storage</span>
              <strong>$0.00</strong>
            </div>
          </div>
        </div>

        <div className="analytics-card wide">
          <h3>Top Questions</h3>
          <div className="top-questions">
            <p>No data available yet</p>
          </div>
        </div>

        <div className="analytics-card">
          <h3>RAGAS Metrics</h3>
          <div className="metrics-list">
            <div className="metric">
              <span>Faithfulness</span>
              <strong>--</strong>
            </div>
            <div className="metric">
              <span>Answer Relevance</span>
              <strong>--</strong>
            </div>
            <div className="metric">
              <span>Context Precision</span>
              <strong>--</strong>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}

export default Analytics
