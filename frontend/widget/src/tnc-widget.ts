/**
 * TNC Chat Widget Web Component
 * Shadow DOM encapsulation for style isolation
 */

import styles from './styles.css';

interface Message {
  id: string;
  role: 'user' | 'bot';
  content: string;
  timestamp: Date;
}

interface WidgetConfig {
  botId: string;
  apiUrl: string;
  position?: 'bottom-right' | 'bottom-left';
  primaryColor?: string;
  welcomeMessage?: string;
  botName?: string;
  botAvatar?: string;
}

class TNCChatWidget extends HTMLElement {
  private shadow: ShadowRoot;
  private config: WidgetConfig;
  private messages: Message[] = [];
  private isOpen = false;
  private isAuthenticated = false;
  private isTyping = false;
  private messageId = 0;

  static get observedAttributes() {
    return ['bot-id', 'api-url', 'position', 'primary-color'];
  }

  constructor() {
    super();
    this.shadow = this.attachShadow({ mode: 'open' });
    
    // Default config
    this.config = {
      botId: '',
      apiUrl: 'https://api.tnc.app',
      position: 'bottom-right',
      primaryColor: '#0088cc',
      welcomeMessage: 'Привет! Чем могу помочь?',
      botName: 'TNC Bot',
      botAvatar: '🤖'
    };
  }

  connectedCallback() {
    this.loadConfig();
    this.render();
    this.attachEventListeners();
    
    // Check auth status
    this.checkAuth();
  }

  attributeChangedCallback(name: string, oldValue: string, newValue: string) {
    if (oldValue !== newValue) {
      this.loadConfig();
      if (this.shadow.innerHTML) {
        this.render();
      }
    }
  }

  private loadConfig() {
    this.config = {
      botId: this.getAttribute('bot-id') || this.config.botId,
      apiUrl: this.getAttribute('api-url') || this.config.apiUrl,
      position: (this.getAttribute('position') as any) || this.config.position,
      primaryColor: this.getAttribute('primary-color') || this.config.primaryColor,
      welcomeMessage: this.getAttribute('welcome-message') || this.config.welcomeMessage,
      botName: this.getAttribute('bot-name') || this.config.botName,
      botAvatar: this.getAttribute('bot-avatar') || this.config.botAvatar
    };
  }

  private render() {
    const position = this.config.position === 'bottom-left' 
      ? 'left: 20px;' 
      : 'right: 20px;';

    this.shadow.innerHTML = `
      <style>
        ${styles}
        :host {
          --tnc-primary: ${this.config.primaryColor};
        }
        .widget-container {
          ${position}
        }
      </style>
      
      <div class="widget-container">
        <!-- Chat Window -->
        <div class="chat-window ${this.isOpen ? '' : 'hidden'}" role="dialog" aria-label="Chat window">
          ${this.isAuthenticated ? this.renderChat() : this.renderAuth()}
        </div>
        
        <!-- Toggle Button -->
        <button class="toggle-btn ${this.isOpen ? 'hidden' : ''}" aria-label="Open chat">
          <span>${this.config.botAvatar}</span>
          <span class="unread-badge" style="display: none;">0</span>
        </button>
      </div>
    `;
  }

  private renderChat(): string {
    return `
      <div class="chat-header">
        <div class="chat-header-info">
          <div class="bot-avatar">${this.config.botAvatar}</div>
          <div>
            <div class="bot-name">${this.config.botName}</div>
            <div class="bot-status">
              <span class="status-dot"></span>
              <span>Online</span>
            </div>
          </div>
        </div>
        <button class="close-btn" aria-label="Close chat">×</button>
      </div>
      
      <div class="chat-messages" role="log" aria-live="polite">
        ${this.messages.map(msg => this.renderMessage(msg)).join('')}
        ${this.isTyping ? this.renderTyping() : ''}
      </div>
      
      <div class="chat-input">
        <input 
          type="text" 
          placeholder="Напишите сообщение..." 
          aria-label="Message input"
          maxlength="1000"
        />
        <button class="send-btn" aria-label="Send message">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <line x1="22" y1="2" x2="11" y2="13"></line>
            <polygon points="22 2 15 22 11 13 2 9 22 2"></polygon>
          </svg>
        </button>
      </div>
    `;
  }

  private renderAuth(): string {
    return `
      <div class="auth-screen">
        <div class="bot-avatar" style="width: 64px; height: 64px; font-size: 32px; margin-bottom: 16px;">
          ${this.config.botAvatar}
        </div>
        <h3>${this.config.botName}</h3>
        <p>Авторизуйтесь через Telegram для начала чата</p>
        <button class="telegram-btn" onclick="window.open('https://t.me/${this.config.botName}', '_blank')">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor">
            <path d="M9.78 18.65l.28-4.23 7.68-6.92c.34-.31-.07-.46-.52-.19L7.74 13.3 3.64 12c-.88-.25-.89-.86.2-1.27l15.97-6.16c.73-.33 1.43.18 1.15 1.3l-2.72 12.81c-.19.91-.74 1.13-1.5.71L12.6 16.3l-1.99 1.93c-.23.23-.42.42-.83.42z"/>
          </svg>
          Открыть в Telegram
        </button>
      </div>
    `;
  }

  private renderMessage(msg: Message): string {
    const time = msg.timestamp.toLocaleTimeString('ru-RU', { hour: '2-digit', minute: '2-digit' });
    return `
      <div class="message ${msg.role}" data-id="${msg.id}">
        ${this.escapeHtml(msg.content)}
        <div class="message-time">${time}</div>
      </div>
    `;
  }

  private renderTyping(): string {
    return `
      <div class="typing-indicator" aria-label="Bot is typing">
        <span></span>
        <span></span>
        <span></span>
      </div>
    `;
  }

  private escapeHtml(text: string): string {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
  }

  private attachEventListeners() {
    // Toggle button
    const toggleBtn = this.shadow.querySelector('.toggle-btn');
    toggleBtn?.addEventListener('click', () => this.toggleChat());

    // Close button
    const closeBtn = this.shadow.querySelector('.close-btn');
    closeBtn?.addEventListener('click', () => this.toggleChat());

    // Send button
    const sendBtn = this.shadow.querySelector('.send-btn');
    sendBtn?.addEventListener('click', () => this.sendMessage());

    // Enter key
    const input = this.shadow.querySelector('input');
    input?.addEventListener('keypress', (e) => {
      if (e.key === 'Enter') {
        this.sendMessage();
      }
    });
  }

  private toggleChat() {
    this.isOpen = !this.isOpen;
    this.render();
    this.attachEventListeners();

    if (this.isOpen && this.messages.length === 0) {
      // Add welcome message
      this.addMessage({
        id: `welcome`,
        role: 'bot',
        content: this.config.welcomeMessage || 'Привет! Чем могу помочь?',
        timestamp: new Date()
      });
    }
  }

  private async sendMessage() {
    const input = this.shadow.querySelector('input') as HTMLInputElement;
    const text = input?.value.trim();

    if (!text) return;

    // Clear input
    input.value = '';
    input.disabled = true;

    // Add user message
    const userMsg: Message = {
      id: `msg-${++this.messageId}`,
      role: 'user',
      content: text,
      timestamp: new Date()
    };
    this.addMessage(userMsg);

    // Show typing
    this.isTyping = true;
    this.render();
    this.attachEventListeners();

    try {
      // Send to API
      const response = await this.sendToAPI(text);
      
      // Add bot response
      const botMsg: Message = {
        id: `msg-${++this.messageId}`,
        role: 'bot',
        content: response,
        timestamp: new Date()
      };
      this.addMessage(botMsg);
    } catch (error) {
      const botMsg: Message = {
        id: `msg-${++this.messageId}`,
        role: 'bot',
        content: 'Извините, произошла ошибка. Попробуйте позже.',
        timestamp: new Date()
      };
      this.addMessage(botMsg);
    } finally {
      this.isTyping = false;
      this.render();
      this.attachEventListeners();
    }
  }

  private addMessage(msg: Message) {
    this.messages.push(msg);
    this.render();
    this.attachEventListeners();
    this.scrollToBottom();
  }

  private scrollToBottom() {
    const messages = this.shadow.querySelector('.chat-messages');
    if (messages) {
      messages.scrollTop = messages.scrollHeight;
    }
  }

  private async sendToAPI(text: string): Promise<string> {
    const response = await fetch(`${this.config.apiUrl}/api/v1/widget/chat`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-Bot-ID': this.config.botId
      },
      body: JSON.stringify({ message: text })
    });

    if (!response.ok) {
      throw new Error('API error');
    }

    const data = await response.json();
    return data.response || 'Извините, не удалось обработать запрос.';
  }

  private async checkAuth() {
    // Check if user has valid session
    try {
      const response = await fetch(`${this.config.apiUrl}/api/v1/widget/auth/check`, {
        method: 'GET',
        headers: {
          'X-Bot-ID': this.config.botId
        },
        credentials: 'include'
      });

      this.isAuthenticated = response.ok;
    } catch {
      this.isAuthenticated = false;
    }
  }

  // Public API
  public open() {
    if (!this.isOpen) {
      this.toggleChat();
    }
  }

  public close() {
    if (this.isOpen) {
      this.toggleChat();
    }
  }

  public setConfig(config: Partial<WidgetConfig>) {
    this.config = { ...this.config, ...config };
    this.render();
    this.attachEventListeners();
  }
}

// Define custom element
customElements.define('tnc-chat-widget', TNCChatWidget);

export { TNCChatWidget, WidgetConfig };
