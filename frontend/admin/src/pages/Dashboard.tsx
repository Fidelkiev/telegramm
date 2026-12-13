import './Dashboard.css'

function Dashboard() {
  return (
    <div className="dashboard">
      <h2>Dashboard</h2>
      <div className="stats-grid">
        <div className="stat-card">
          <h3>Total Messages</h3>
          <p className="stat-value">0</p>
        </div>
        <div className="stat-card">
          <h3>Active Bots</h3>
          <p className="stat-value">0</p>
        </div>
        <div className="stat-card">
          <h3>Documents</h3>
          <p className="stat-value">0</p>
        </div>
        <div className="stat-card">
          <h3>Cost (This Month)</h3>
          <p className="stat-value">$0.00</p>
        </div>
      </div>
      
      <div className="recent-activity">
        <h3>Recent Activity</h3>
        <p>No recent activity</p>
      </div>
    </div>
  )
}

export default Dashboard
