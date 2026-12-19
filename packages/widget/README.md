# @huida/frontend-widget

A lightweight, embeddable AI Chat Widget built with Vue 3 and Web Components (Custom Elements).

## Features

- 🔌 **Embeddable**: Works on any website via a single `<script>` tag.
- 📦 **Shadow DOM**: Styles are encapsulated and won't conflict with the host page.
- 🎨 **Customizable**: Configurable API endpoint and contact URL.
- 🌐 **i18n**: Built-in internationalization support.

## Development

### Prerequisites

- Node.js >= 18
- pnpm >= 8

### Setup

```bash
pnpm install
```

### Run Development Server

Start the local development server with a demo page:

```bash
pnpm dev
```

This will start Vite at `http://localhost:5173/`. The widget will be mounted automatically on the demo page.

## Build

Build the widget for production (UMD format):

```bash
pnpm build
```

The output will be in the `dist` directory.

## Usage

### Via Script Tag

Include the built script in your HTML:

```html
<script src="path/to/ai-chat-widget.umd.js"></script>
<script>
  // Initialize the widget
  window.HuidaAiWidget.init({
    apiEndpoint: 'https://your-api.com/api/v1/chat',
    contactUrl: 'https://your-website.com/contact'
  });
</script>
```

### Configuration Options

| Option        | Type     | Default                             | Description                               |
| ------------- | -------- | ----------------------------------- | ----------------------------------------- |
| `apiEndpoint` | `string` | `http://localhost:3000/api/v1/chat` | The backend API URL for chat completions. |
| `contactSupport` | `object` | `undefined` | Contact support configuration. See below. |
| `tagName`     | `string` | `'ai-chat-widget'`                  | Custom element tag name to use.           |

`contactSupport.type` supports `text`, `img`, and `form`. `form` opens an inline contact form and submits the last 10 chat messages together with name, contact, message, page URL, and language to `POST {apiEndpoint}/contact`.

### Contact Support Configuration

Configure how the "Contact Human" feature behaves.

```javascript
window.HuidaAiWidget.init({
  // ...
  contactSupport: {
    type: 'form', // 'text' | 'img' | 'form'
    label: '联系我们'
  }
});
```

> **Note**: For backward compatibility, passing a string to `contactUrl` (or `contactSupport` directly) is still supported and treated as a 'link' type.
