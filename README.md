# NUNU

![NUNU Logo](Logo.jpg)

Nunu is a powerful AI assistant with **real-time screen access** capabilities. Built with Python and powered by Groq's AI models, Nunu offers both CLI and GUI interfaces for seamless interaction with AI while maintaining live visual context of your screen.

## 🌟 Key Features

- ⚡ **Lightning-fast AI responses** - Powered by Groq's ultra-fast inference
- 🔴 **Live screen capture** - Real-time screen viewing without minimize or screenshots
- 💬 **Dual interface** - Choose between CLI or modern GUI
- 🎨 **Rich markdown rendering** - Beautifully formatted responses with code blocks, headers, and lists
- 📸 **Vision AI** - Analyze screenshots and understand visual content
- 💾 **Conversation memory** - Maintains context across 20 messages
- 📋 **Copy to clipboard** - Easy sharing of AI responses
- 📊 **Export conversations** - Save chat history to text files
- 🎯 **Always-on-top window** - Stay productive with pinned overlay mode
- 🖥️ **Cross-platform** - Works on Windows, macOS, and Linux

## 🛠️ Technology Stack

- **AI Model**: Llama 3.3 70B (text) & Llama 4 Scout 17B (vision)
- **API**: Groq Cloud API
- **GUI**: CustomTkinter with modern dark theme
- **CLI**: Rich library for enhanced terminal experience
- **Screen Capture**: PIL/Pillow for real-time image processing

## 📦 Installation

### Prerequisites

- Python 3.8 or higher
- Groq API key (get free credits from [Groq Console](https://console.groq.com))

### Step 1: Clone the Repository

```bash
git clone https://github.com/ompandey07/NUNU.git
cd NUNU
```

### Step 2: Install Dependencies

```bash
pip install -r requirements.txt
```

**Required packages:**
```
groq
rich
pyperclip
Pillow
python-dotenv
customtkinter
tkhtmlview
markdown
```

### Step 3: Configure Environment Variables

Create a `.env` file in the root directory:

```bash
# .env file
GROQ_API_KEY=your_api_key_here
```

**How to get your Groq API key:**
1. Visit [https://console.groq.com](https://console.groq.com)
2. Sign up for a free account
3. Navigate to API Keys section
4. Create a new API key
5. Copy and paste it into your `.env` file

> ⚠️ **Important**: Never commit your `.env` file to version control. It's already included in `.gitignore`.

## 🚀 Usage

### Launch Nunu

```bash
python nunu.py
```

You'll be presented with a menu to choose your preferred mode:

```
1. 🖥️ CLI Mode - Terminal interface
2. 🎨 GUI Mode - Live screen access with modern UI
3. ❌ Exit
```

### CLI Mode Commands

```
/screen [query]  - Analyze current screen
/copy           - Copy last response to clipboard
/new            - Start new conversation
/clear          - Clear terminal screen
/export         - Export conversation to file
/help           - Show all commands
/exit           - Quit Nunu
```

### GUI Mode Features

#### 💬 Chat Mode
- Normal conversational AI
- Markdown-formatted responses
- Code syntax highlighting
- Conversation history

#### 🔴 Live Screen Mode
- **Real-time screen viewing** - No minimize needed!
- **Live preview** - See what Nunu sees
- **Continuous capture** - Updates every 500ms
- **Always-on-top** - Pin window to stay visible
- Just ask about anything on your screen!

**Example queries in Live Screen mode:**
- "What's on my screen right now?"
- "Read the code visible in my editor"
- "Summarize this webpage"
- "What errors do you see?"
- "Help me understand this diagram"

## 🎯 Use Cases

### 👨‍💻 Developers
- Live code review and debugging
- Explain errors and stack traces
- Get coding suggestions based on visible code
- Real-time documentation lookup

### 📚 Students
- Homework help with visual context
- Explain diagrams and charts
- Research assistance
- Study guide generation

### 💼 Professionals
- Analyze reports and presentations
- Quick data insights
- Document summarization
- Email drafting assistance

### 🎨 Designers
- Design feedback and critiques
- Color palette suggestions
- Layout improvement ideas
- Accessibility checks

## ⚙️ Configuration

Edit `NunuConfig` class in `nunu.py` to customize:

```python
class NunuConfig:
    model_name = 'llama-3.3-70b-versatile'      # Text model
    vision_model = 'meta-llama/llama-4-scout-17b-16e-instruct'  # Vision model
    max_tokens = 2000                            # Response length
    temperature = 0.7                            # Creativity (0-1)
    max_history = 20                             # Conversation memory
```

## 🎨 GUI Customization

The GUI uses a modern dark theme with customizable colors in the `COLORS` dictionary:

```python
COLORS = {
    'accent_primary': "#8b5cf6",    # Purple accent
    'accent_secondary': "#a78bfa",  # Light purple
    'bg_dark': "#0a0a0f",          # Background
    # ... more colors
}
```

## 📋 System Requirements

- **OS**: Windows 10/11, macOS 10.14+, or Linux
- **RAM**: 4GB minimum (8GB recommended)
- **Python**: 3.8+
- **Internet**: Required for API calls

## 🔒 Privacy & Security

- All API calls are encrypted via HTTPS
- Screen captures are processed locally and sent directly to Groq
- No data is stored on external servers beyond API calls
- Conversation history is kept in memory only (not persisted)
- `.env` file keeps your API key secure

## 🤝 Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

1. Fork the repository
2. Create your feature branch (`git checkout -b feature/AmazingFeature`)
3. Commit your changes (`git commit -m 'Add some AmazingFeature'`)
4. Push to the branch (`git push origin feature/AmazingFeature`)
5. Open a Pull Request

## 📝 License

This project is licensed under the MIT License - see the [LICENSE](#) file for details.

## 🙏 Acknowledgments

- [Groq](https://groq.com) for ultra-fast AI inference
- [Meta](https://www.meta.com) for Llama models
- [CustomTkinter](https://github.com/TomSchimansky/CustomTkinter) for modern GUI framework
- [Rich](https://github.com/Textualize/rich) for beautiful terminal formatting

## 🐛 Known Issues

- GUI requires Tkinter to be installed (comes with most Python installations)
- Screen capture may be slower on high-resolution displays
- Linux users may need to install `python3-tk` separately

## 📬 Contact

**Om Pandey** - [@ompandey07](https://github.com/ompandey07)

Project Link: [https://github.com/ompandey07/NUNU](https://github.com/ompandey07/NUNU)

---

<div align="center">

**Made with ❤️ by Om Pandey**

⭐ Star this repo if you find it helpful!

</div>