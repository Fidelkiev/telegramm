/**
 * TNC Chat Widget - Web Component
 * Универсальный виджет чата для встраивания на сайты клиентов
 */

class TNCWidget extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: 'open' });
    this.isOpen = false;
    this.messages = [];
    this.botId = null;
    this.apiUrl = null;
  }

  static get observedAttributes() {
    return ['bot-id', 'api-url', 'position', 'theme'];
  }

  connectedCallback() {
    this.botId = this.getAttribute('bot-id') || 'default';
    this.apiUrl = this.getAttribute('api-url') || 'http://localhost:8000';
    this.position = this.getAttribute('position') || 'bottom-right';
    this.theme = this.getAttribute('theme') || 'light';

    this.render();
    this.attachEventListeners();
  }

  render() {
    const positionStyles = this.getPositionStyles();
    const themeStyles = this.getThemeStyles();

    this.shadowRoot.innerHTML = `
      <style>
        :host {
          --tnc-primary: ${themeStyles.primary};
          --tnc-bg: ${themeStyles.bg};
          --tnc-text: ${themeStyles.text};
          --tnc-border: ${themeStyles.border};
          --tnc-shadow: rgba(0, 0, 0, 0.1);
          
          font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
        }

        * {
          box-sizing: border-box;
          margin: 0;
          padding: 0;
        }

        .widget-container {
          position: fixed;
          ${positionStyles}
          z-index: 9999;
        }

        .chat-button {
          width: 56px;
          height: 56px;
          border-radius: 50%;
          background: var(--tnc-primary);
          border: none;
          cursor: pointer;
          display: flex;
          align-items: center;
          justify-content: center;
          box-shadow: 0 4px 12px var(--tnc-shadow);
          transition: transform 0.2s, box-shadow 0.2s;
        }

        .chat-button:hover {
          transform: scale(1.05);
          box-shadow: 0 6px 20px var(--tnc-shadow);
        }

        .chat-button svg {
          width: 24px;
          height: 24px;
          fill: white;
        }

        .chat-window {
          position: absolute;
          bottom: 70px;
          ${this.position.includes('right') ? 'right: 0;' : 'left: 0;'}
          width: 380px;
          height: 500px;
          background: var(--tnc-bg);
          border-radius: 16px;
          box-shadow: 0 8px 32px var(--tnc-shadow);
          display: none;
          flex-direction: column;
          overflow: hidden;
          border: 1px solid var(--tnc-border);
        }

        .chat-window.open {
          display: flex;
        }

        .chat-header {
          padding: 16px 20px;
          background: var(--tnc-primary);
          color: white;
          display: flex;
          align-items: center;
          justify-content: space-between;
        }

        .chat-header h3 {
          font-size: 16px;
          font-weight: 600;
        }

        .close-btn {
          background: none;
          border: none;
          color: white;
          cursor: pointer;
          font-size: 20px;
          width: 24px;
          height: 24px;
          display: flex;
          align-items: center;
          justify-content: center;
        }

        .chat-messages {
          flex: 1;
          overflow-y: auto;
          padding: 16px;
          display: flex;
          flex-direction: column;
          gap: 12px;
        }

        .message {
          max-width: 80%;
          padding: 12px 16px;
          border-radius: 16px;
          font-size: 14px;
          line-height: 1.5;
          word-wrap: break-word;
        }

        .message.user {
          align-self: flex-end;
          background: var(--tnc-primary);
          color: white;
          border-bottom-right-radius: 4px;
        }

        .message.bot {
          align-self: flex-start;
          background: #f0f0f0;
          color: var(--tnc-text);
          border-bottom-left-radius: 4px;
        }

        .typing-indicator {
          display: none;
          align-self: flex-start;
          padding: 12px 16px;
          background: #f0f0f0;
          border-radius: 16px;
          border-bottom-left-radius: 4px;
        }

        .typing-indicator.active {
          display: flex;
          gap: 4px;
        }

        .typing-indicator span {
          width: 8px;
          height: 8px;
          background: #999;
          border-radius: 50%;
          animation: typing 1.4s infinite;
        }

        .typing-indicator span:nth-child(2) { animation-delay: 0.2s; }
        .typing-indicator span:nth-child(3) { animation-delay: 0.4s; }

        @keyframes typing {
          0%, 60%, 100% { transform: translateY(0); }
          30% { transform: translateY(-10px); }
        }

        .chat-input-container {
          padding: 16px;
          border-top: 1px solid var(--tnc-border);
          display: flex;
          gap: 12px;
        }

        .chat-input {
          flex: 1;
          padding: 12px 16px;
          border: 1px solid var(--tnc-border);
          border-radius: 24px;
          font-size: 14px;
          outline: none;
          background: var(--tnc-bg);
          color: var(--tnc-text);
        }

        .chat-input:focus {
          border-color: var(--tnc-primary);
        }

        .send-btn {
          width: 40px;
          height: 40px;
          border-radius: 50%;
          background: var(--tnc-primary);
          border: none;
          cursor: pointer;
          display: flex;
          align-items: center;
          justify-content: center;
        }

        .send-btn svg {
          width: 18px;
          height: 18px;
          fill: white;
        }

        .send-btn:disabled {
          opacity: 0.5;
          cursor: not-allowed;
        }

        .operator-btn {
          padding: 8px 12px;
          background: transparent;
          border: 1px solid rgba(255,255,255,0.3);
          color: white;
          border-radius: 16px;
          font-size: 12px;
          cursor: pointer;
        }

        .disclaimer {
          padding: 8px 16px;
          font-size: 11px;
          color: #666;
          text-align: center;
          background: #fafafa;
          border-top: 1px solid var(--tnc-border);
        }

        @media (max-width: 480px) {
          .chat-window {
            position: fixed;
            bottom: 0;
            left: 0;
            right: 0;
            width: 100%;
            height: 80vh;
            border-radius: 16px 16px 0 0;
          }
        }
      </style>

      <div class="widget-container">
        <button class="chat-button" aria-label="Open chat">
          <svg viewBox="0 0 24 24">
            <path d="M20 2H4c-1.1 0-2 .9-2 2v18l4-4h14c1.1 0 2-.9 2-2V4c0-1.1-.9-2-2-2z"/>
          </svg>
        </button>

        <div class="chat-window">
          <div class="chat-header">
            <h3>Chat Support</h3>
            <button class="operator-btn">Operator</button>
            <button class="close-btn" aria-label="Close chat">×</button>
          </div>

          <div class="chat-messages">
            <div class="message bot">Hello! How can I help you today?</div>
          </div>

          <div class="typing-indicator">
            <span></span>
            <span></span>
            <span></span>
          </div>

          <div class="chat-input-container">
            <input 
              type="text" 
              class="chat-input" 
              placeholder="Type your message..."
              maxlength="1000"
            />
            <button class="send-btn" aria-label="Send message" disabled>
              <svg viewBox="0 0 24 24">
                <path d="M2.01 21L23 12 2.01 3 2 10l15 2-15 2z"/>
              </svg>
            </button>
          </div>

          <div class="disclaimer">
            AI-generated responses may not always be accurate. 
            <a href="#" style="color: var(--tnc-primary);">See details</a>
          </div>
        </div>
      </div>
    `;
  }

  getPositionStyles() {
    const positions = {
      'bottom-right': 'bottom: 20px; right: 20px;',
      'bottom-left': 'bottom: 20px; left: 20px;',
    };
    return positions[this.position] || positions['bottom-right'];
  }

  getThemeStyles() {
    const themes = {
      light: {
        primary: '#2563eb',
        bg: '#ffffff',
        text: '#1f2937',
        border: '#e5e7eb',
      },
      dark: {
        primary: '#3b82f6',
        bg: '#1f2937',
        text: '#f9fafb',
        border: '#374151',
      },
    };
    return themes[this.theme] || themes.light;
  }

  attachEventListeners() {
    const chatButton = this.shadowRoot.querySelector('.chat-button');
    const closeBtn = this.shadowRoot.querySelector('.close-btn');
    const chatWindow = this.shadowRoot.querySelector('.chat-window');
    const input = this.shadowRoot.querySelector('.chat-input');
    const sendBtn = this.shadowRoot.querySelector('.send-btn');
    const operatorBtn = this.shadowRoot.querySelector('.operator-btn');

    chatButton.addEventListener('click', () => this.toggleChat());
    closeBtn.addEventListener('click', () => this.closeChat());
    operatorBtn.addEventListener('click', () => this.requestOperator());

    sendBtn.addEventListener('click', () => this.sendMessage());
    input.addEventListener('keypress', (e) => {
      if (e.key === 'Enter') this.sendMessage();
    });
    input.addEventListener('input', (e) => {
      sendBtn.disabled = !e.target.value.trim();
    });
  }

  toggleChat() {
    this.isOpen = !this.isOpen;
    const chatWindow = this.shadowRoot.querySelector('.chat-window');
    chatWindow.classList.toggle('open', this.isOpen);
    
    if (this.isOpen) {
      this.dispatchEvent(new CustomEvent('tnc:open', { bubbles: true }));
    }
  }

  closeChat() {
    this.isOpen = false;
    const chatWindow = this.shadowRoot.querySelector('.chat-window');
    chatWindow.classList.remove('open');
    this.dispatchEvent(new CustomEvent('tnc:close', { bubbles: true }));
  }

  async sendMessage() {
    const input = this.shadowRoot.querySelector('.chat-input');
    const message = input.value.trim();
    if (!message) return;

    // Add user message
    this.addMessage(message, 'user');
    input.value = '';
    
    // Dispatch event for analytics
    this.dispatchEvent(new CustomEvent('tnc:message-sent', { 
      bubbles: true,
      detail: { message }
    }));

    // Show typing
    this.showTyping(true);

    try {
      // Call API
      const response = await fetch(`${this.apiUrl}/api/v1/chats/send`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message }),
      });

      const data = await response.json();
      
      this.showTyping(false);
      
      if (data.content) {
        this.addMessage(data.content, 'bot');
      }
    } catch (error) {
      this.showTyping(false);
      this.addMessage('Sorry, I encountered an error. Please try again.', 'bot');
      console.error('Chat error:', error);
    }
  }

  addMessage(text, role) {
    const messagesContainer = this.shadowRoot.querySelector('.chat-messages');
    const messageDiv = document.createElement('div');
    messageDiv.className = `message ${role}`;
    messageDiv.textContent = text;
    messagesContainer.appendChild(messageDiv);
    messagesContainer.scrollTop = messagesContainer.scrollHeight;
  }

  showTyping(show) {
    const indicator = this.shadowRoot.querySelector('.typing-indicator');
    indicator.classList.toggle('active', show);
  }

  requestOperator() {
    this.addMessage('Connecting you to a human operator...', 'bot');
    // Dispatch event for operator handoff
    this.dispatchEvent(new CustomEvent('tnc:operator-requested', { bubbles: true }));
  }
}

// Register custom element
customElements.define('tnc-widget', TNCWidget);

// Auto-initialize widgets with data attributes
document.addEventListener('DOMContentLoaded', () => {
  const existingWidgets = document.querySelectorAll('tnc-widget');
  if (existingWidgets.length === 0) {
    // Auto-create widget if configured via data attributes
    const script = document.currentScript;
    if (script && script.dataset.autoInit) {
      const widget = document.createElement('tnc-widget');
      widget.setAttribute('bot-id', script.dataset.botId || 'default');
      widget.setAttribute('api-url', script.dataset.apiUrl || '');
      widget.setAttribute('position', script.dataset.position || 'bottom-right');
      document.body.appendChild(widget);
    }
  }
});

// Export for module usage
if (typeof module !== 'undefined' && module.exports) {
  module.exports = TNCWidget;
}
