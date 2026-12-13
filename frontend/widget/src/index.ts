/**
 * TNC Chat Widget - Entry Point
 */

export { TNCChatWidget, WidgetConfig } from './tnc-widget';

// Auto-initialize if script is loaded with data attributes
if (typeof window !== 'undefined') {
  document.addEventListener('DOMContentLoaded', () => {
    const existingWidget = document.querySelector('tnc-chat-widget');
    
    // Only auto-create if no widget exists and auto-init is enabled
    if (!existingWidget && (window as any).TNC_WIDGET_AUTO_INIT) {
      const botId = (window as any).TNC_BOT_ID || '';
      const apiUrl = (window as any).TNC_API_URL || 'https://api.tnc.app';
      
      if (botId) {
        const widget = document.createElement('tnc-chat-widget') as any;
        widget.setAttribute('bot-id', botId);
        widget.setAttribute('api-url', apiUrl);
        document.body.appendChild(widget);
      }
    }
  });
}
