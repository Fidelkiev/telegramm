import { useState } from 'react'
import './Bots.css'

interface Bot {
  id: string
  name: string
  status: 'active' | 'paused'
  createdAt: string
}

function Bots() {
  const [bots, setBots] = useState<Bot[]>([])
  const [showAddModal, setShowAddModal] = useState(false)
  const [newBot, setNewBot] = useState({ name: '', token: '' })

  const handleAddBot = (e: React.FormEvent) => {
    e.preventDefault()
    // TODO: API call to add bot
    console.log('Adding bot:', newBot)
    setShowAddModal(false)
    setNewBot({ name: '', token: '' })
  }

  return (
    <div className="bots">
      <div className="page-header">
        <h2>Telegram Bots</h2>
        <button className="btn-primary" onClick={() => setShowAddModal(true)}>
          + Add Bot
        </button>
      </div>

      {bots.length === 0 ? (
        <div className="empty-state">
          <p>No bots yet. Add your first Telegram bot to get started.</p>
        </div>
      ) : (
        <div className="bots-list">
          {bots.map(bot => (
            <div key={bot.id} className="bot-card">
              <div className="bot-info">
                <h4>{bot.name}</h4>
                <span className={`status ${bot.status}`}>{bot.status}</span>
              </div>
              <div className="bot-actions">
                <button>Edit</button>
                <button className="danger">Delete</button>
              </div>
            </div>
          ))}
        </div>
      )}

      {showAddModal && (
        <div className="modal-overlay">
          <div className="modal">
            <h3>Add New Bot</h3>
            <form onSubmit={handleAddBot}>
              <div className="form-group">
                <label>Bot Name</label>
                <input
                  type="text"
                  value={newBot.name}
                  onChange={e => setNewBot({ ...newBot, name: e.target.value })}
                  placeholder="My Support Bot"
                  required
                />
              </div>
              <div className="form-group">
                <label>Telegram Bot Token</label>
                <input
                  type="password"
                  value={newBot.token}
                  onChange={e => setNewBot({ ...newBot, token: e.target.value })}
                  placeholder="123456789:ABC..."
                  required
                />
                <small>Get this from @BotFather on Telegram</small>
              </div>
              <div className="modal-actions">
                <button type="button" onClick={() => setShowAddModal(false)}>
                  Cancel
                </button>
                <button type="submit" className="btn-primary">
                  Add Bot
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}

export default Bots
