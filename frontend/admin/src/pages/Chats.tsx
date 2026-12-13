import { useState } from 'react'
import './Chats.css'

interface Chat {
  id: string
  botName: string
  userName: string
  lastMessage: string
  updatedAt: string
  status: 'active' | 'closed'
}

function Chats() {
  const [chats, setChats] = useState<Chat[]>([])
  const [selectedChat, setSelectedChat] = useState<string | null>(null)
  const [filter, setFilter] = useState('all')

  const filteredChats = chats.filter(chat => {
    if (filter === 'all') return true
    return chat.status === filter
  })

  return (
    <div className="chats">
      <div className="page-header">
        <h2>Chat History</h2>
        <div className="filter-tabs">
          <button 
            className={filter === 'all' ? 'active' : ''}
            onClick={() => setFilter('all')}
          >
            All
          </button>
          <button 
            className={filter === 'active' ? 'active' : ''}
            onClick={() => setFilter('active')}
          >
            Active
          </button>
          <button 
            className={filter === 'closed' ? 'active' : ''}
            onClick={() => setFilter('closed')}
          >
            Closed
          </button>
        </div>
      </div>

      <div className="chats-container">
        {filteredChats.length === 0 ? (
          <div className="empty-state">
            <p>No chats found</p>
          </div>
        ) : (
          <div className="chats-list">
            {filteredChats.map(chat => (
              <div 
                key={chat.id}
                className={`chat-item ${selectedChat === chat.id ? 'selected' : ''}`}
                onClick={() => setSelectedChat(chat.id)}
              >
                <div className="chat-avatar">
                  {chat.userName.charAt(0).toUpperCase()}
                </div>
                <div className="chat-preview">
                  <div className="chat-header">
                    <h4>{chat.userName}</h4>
                    <span className="chat-time">
                      {new Date(chat.updatedAt).toLocaleDateString()}
                    </span>
                  </div>
                  <p className="chat-last-message">{chat.lastMessage}</p>
                  <span className="chat-bot">{chat.botName}</span>
                </div>
                <span className={`chat-status ${chat.status}`}></span>
              </div>
            ))}
          </div>
        )}

        {selectedChat && (
          <div className="chat-detail">
            <div className="chat-detail-header">
              <h3>Chat Details</h3>
              <button 
                className="close-detail"
                onClick={() => setSelectedChat(null)}
              >
                ×
              </button>
            </div>
            <div className="chat-messages">
              <p>Select a chat to view messages</p>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}

export default Chats
