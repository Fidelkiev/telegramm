import { useState } from 'react'
import './Settings.css'

function Settings() {
  const [settings, setSettings] = useState({
    plan: 'starter',
    dailyTokenLimit: 10000,
    webhookSecret: '',
  })

  const handleSave = () => {
    // TODO: API call to save settings
    console.log('Saving settings:', settings)
  }

  return (
    <div className="settings">
      <div className="page-header">
        <h2>Settings</h2>
      </div>

      <div className="settings-form">
        <section className="settings-section">
          <h3>Plan & Billing</h3>
          <div className="form-group">
            <label>Current Plan</label>
            <select 
              value={settings.plan}
              onChange={e => setSettings({...settings, plan: e.target.value})}
            >
              <option value="starter">Starter</option>
              <option value="business">Business</option>
              <option value="enterprise">Enterprise</option>
            </select>
          </div>
          <div className="form-group">
            <label>Daily Token Limit</label>
            <input 
              type="number"
              value={settings.dailyTokenLimit}
              onChange={e => setSettings({...settings, dailyTokenLimit: parseInt(e.target.value)})}
            />
          </div>
        </section>

        <section className="settings-section">
          <h3>Security</h3>
          <div className="form-group">
            <label>Webhook Secret</label>
            <input 
              type="password"
              value={settings.webhookSecret}
              onChange={e => setSettings({...settings, webhookSecret: e.target.value})}
              placeholder="Generate a secure secret"
            />
            <small>Used to verify Telegram webhook requests</small>
          </div>
        </section>

        <section className="settings-section danger">
          <h3>Danger Zone</h3>
          <div className="danger-action">
            <div>
              <h4>Delete Account</h4>
              <p>Permanently delete all your data and bots</p>
            </div>
            <button className="btn-danger">Delete Account</button>
          </div>
        </section>

        <div className="form-actions">
          <button className="btn-primary" onClick={handleSave}>
            Save Changes
          </button>
        </div>
      </div>
    </div>
  )
}

export default Settings
