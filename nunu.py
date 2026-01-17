import os
import sys
import threading
import queue
import time
from datetime import datetime
import base64
import io
import re

from groq import Groq
import pyperclip
from PIL import ImageGrab, Image
from dotenv import load_dotenv

load_dotenv()

# ===================== GUI CHECK =====================

GUI_AVAILABLE = False
GUI_ERROR = None

try:
    import tkinter as tk
    from tkinter import font as tkfont
    import customtkinter as ctk
    GUI_AVAILABLE = True
except ImportError as e:
    GUI_ERROR = str(e)
except Exception as e:
    GUI_ERROR = str(e)

# ===================== RICH CONSOLE (CLI) =====================

try:
    from rich.console import Console
    from rich.panel import Panel
    from rich.markdown import Markdown
    from rich.prompt import Prompt
    from rich.table import Table
    RICH_AVAILABLE = True
except ImportError:
    RICH_AVAILABLE = False


# ===================== CONFIG =====================

class NunuConfig:
    def __init__(self):
        self.api_key = os.getenv("GROQ_API_KEY")
        
        if not self.api_key:
            print("Error: GROQ_API_KEY not found in .env file")
            sys.exit(1)
        
        self.model_name = 'llama-3.3-70b-versatile'
        self.vision_model = 'meta-llama/llama-4-scout-17b-16e-instruct'
        self.max_tokens = 2000
        self.temperature = 0.7
        self.max_history = 20


# ===================== CONVERSATION (IN-MEMORY) =====================

class ConversationManager:
    def __init__(self, max_history: int = 20):
        self.max_history = max_history
        self.history = []
        self.session_start = datetime.now()
        
    def add_message(self, role: str, content: str):
        self.history.append({"role": role, "content": content})
        if len(self.history) > self.max_history * 2:
            self.history = self.history[-self.max_history * 2:]
    
    def get_history(self) -> list:
        return self.history[-self.max_history * 2:]
    
    def clear(self):
        self.history = []
        self.session_start = datetime.now()
    
    def export_history(self, filename: str = None) -> str:
        if not filename:
            filename = f"nunu_chat_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        
        with open(filename, 'w', encoding='utf-8') as f:
            f.write(f"Nunu Chat Export - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write("=" * 50 + "\n\n")
            for msg in self.history:
                role = "You" if msg["role"] == "user" else "Nunu"
                f.write(f"[{role}]\n{msg['content']}\n\n")
        
        return filename


# ===================== LIVE SCREEN CAPTURE =====================

class LiveScreenCapture:
    """Continuous live screen capture - NO MINIMIZE, real-time feed"""
    
    def __init__(self):
        self.running = False
        self.capture_thread = None
        self.lock = threading.Lock()
        
        # Current frame data
        self.current_base64 = None
        self.current_thumbnail = None  # PIL Image
        self.last_capture_time = None
        
        # Settings
        self.capture_interval = 0.5  # Capture every 500ms
        self.thumbnail_size = (320, 180)
        self.api_size = (1920, 1080)
    
    def start(self):
        """Start live capture thread"""
        if self.running:
            return
        
        self.running = True
        self.capture_thread = threading.Thread(target=self._capture_loop, daemon=True)
        self.capture_thread.start()
    
    def stop(self):
        """Stop live capture"""
        self.running = False
        if self.capture_thread:
            self.capture_thread.join(timeout=1.0)
            self.capture_thread = None
    
    def _capture_loop(self):
        """Background capture loop - runs continuously"""
        while self.running:
            try:
                # Capture screen
                screenshot = ImageGrab.grab()
                
                # Create base64 for API
                img_for_api = screenshot.copy()
                img_for_api.thumbnail(self.api_size, Image.Resampling.LANCZOS)
                
                buffered = io.BytesIO()
                img_for_api.save(buffered, format="JPEG", quality=85, optimize=True)
                img_base64 = base64.b64encode(buffered.getvalue()).decode('utf-8')
                
                # Create thumbnail for preview
                thumbnail = screenshot.copy()
                thumbnail.thumbnail(self.thumbnail_size, Image.Resampling.LANCZOS)
                
                # Update current frame (thread-safe)
                with self.lock:
                    self.current_base64 = img_base64
                    self.current_thumbnail = thumbnail
                    self.last_capture_time = datetime.now()
                
            except Exception as e:
                print(f"Capture error: {e}")
            
            # Wait before next capture
            time.sleep(self.capture_interval)
    
    def get_current_frame(self) -> tuple:
        """Get latest frame (base64, thumbnail PIL Image)"""
        with self.lock:
            return self.current_base64, self.current_thumbnail
    
    def get_base64(self) -> str:
        """Get only base64 of current frame"""
        with self.lock:
            return self.current_base64
    
    def get_thumbnail(self) -> Image.Image:
        """Get only thumbnail of current frame"""
        with self.lock:
            return self.current_thumbnail.copy() if self.current_thumbnail else None
    
    def is_active(self) -> bool:
        return self.running and self.current_base64 is not None


# ===================== GROQ API =====================

class GroqAPI:
    def __init__(self, config: NunuConfig, conversation: ConversationManager):
        self.client = Groq(api_key=config.api_key)
        self.config = config
        self.conversation = conversation
        
    def chat(self, user_message: str) -> str:
        self.conversation.add_message("user", user_message)
        
        messages = [
            {
                "role": "system",
                "content": """You are Nunu, an elite AI assistant. 
Your responses should be:
- Well-formatted with markdown (headers, lists, code blocks)
- Use code blocks with language tags for any code
- Use headers (## or ###) to organize long responses
- Use bullet points for lists
- Be helpful, friendly, and professional"""
            }
        ] + self.conversation.get_history()
        
        chat_completion = self.client.chat.completions.create(
            messages=messages,
            model=self.config.model_name,
            max_tokens=self.config.max_tokens,
            temperature=self.config.temperature,
        )
        
        response = chat_completion.choices[0].message.content
        self.conversation.add_message("assistant", response)
        
        return response
    
    def vision_chat(self, user_message: str, img_base64: str) -> str:
        prompt = user_message if user_message else "What do you see on this screen?"
        
        self.conversation.add_message("user", f"[Looking at screen] {prompt}")
        
        messages = [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{img_base64}"}}
                ]
            }
        ]
        
        chat_completion = self.client.chat.completions.create(
            messages=messages,
            model=self.config.vision_model,
            max_tokens=self.config.max_tokens,
            temperature=self.config.temperature,
        )
        
        response = chat_completion.choices[0].message.content
        self.conversation.add_message("assistant", response)
        
        return response


# ===================== CLI MODE =====================

class NunuCLI:
    def __init__(self):
        if RICH_AVAILABLE:
            self.console = Console()
        self.last_response = ""
        
    def display_banner(self):
        if not RICH_AVAILABLE:
            print("\n=== NUNU AI ===\n")
            return
            
        banner = """[bold magenta]
    ███╗   ██╗██╗   ██╗███╗   ██╗██╗   ██╗
    ████╗  ██║██║   ██║████╗  ██║██║   ██║
    ██╔██╗ ██║██║   ██║██╔██╗ ██║██║   ██║
    ██║╚██╗██║██║   ██║██║╚██╗██║██║   ██║
    ██║ ╚████║╚██████╔╝██║ ╚████║╚██████╔╝
    ╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═══╝ ╚═════╝
[/]
[dim]             ⚡ Your Advanced AI Buddy ⚡[/]
"""
        self.console.print(banner)
    
    def display_commands(self):
        if not RICH_AVAILABLE:
            print("Commands: /exit, /clear, /new, /copy, /screen, /export, /help\n")
            return
            
        table = Table(show_header=True, header_style="bold cyan", border_style="dim")
        table.add_column("Command", style="cyan", width=15)
        table.add_column("Description", style="white")
        
        commands = [
            ("/exit", "Quit Nunu"),
            ("/clear", "Clear screen"),
            ("/new", "New conversation"),
            ("/copy", "Copy last response"),
            ("/screen [query]", "Analyze screen"),
            ("/export", "Export conversation"),
            ("/help", "Show commands"),
        ]
        
        for cmd, desc in commands:
            table.add_row(cmd, desc)
        
        self.console.print(table)
        self.console.print()
    
    def display_response(self, response: str):
        if not RICH_AVAILABLE:
            print(f"\n[NUNU]: {response}\n")
            self.last_response = response
            return
            
        try:
            md = Markdown(response)
            panel = Panel(md, title="[bold magenta]✨ NUNU[/]", border_style="magenta", padding=(1, 2))
        except:
            panel = Panel(response, title="[bold magenta]✨ NUNU[/]", border_style="magenta", padding=(1, 2))
        
        self.console.print(panel)
        self.console.print()
        self.last_response = response
    
    def clear_screen(self):
        os.system('cls' if os.name == 'nt' else 'clear')


class NunuCLIMode:
    def __init__(self):
        self.config = NunuConfig()
        self.conversation = ConversationManager(self.config.max_history)
        self.api = GroqAPI(self.config, self.conversation)
        self.ui = NunuCLI()
        self.screen_capture = LiveScreenCapture()
        
    def handle_command(self, command: str, args: str) -> bool:
        if command == "/exit":
            self.screen_capture.stop()
            if RICH_AVAILABLE:
                self.ui.console.print("\n[bold magenta]Goodbye! 👋[/]\n")
            else:
                print("\nGoodbye!\n")
            return False
        
        elif command == "/clear":
            self.ui.clear_screen()
            self.ui.display_banner()
            self.ui.display_commands()
        
        elif command == "/help":
            self.ui.display_commands()
        
        elif command == "/new":
            self.conversation.clear()
            if RICH_AVAILABLE:
                self.ui.console.print("[green]✓[/] New conversation started\n")
            else:
                print("New conversation started\n")
        
        elif command == "/copy":
            if self.ui.last_response:
                try:
                    pyperclip.copy(self.ui.last_response)
                    if RICH_AVAILABLE:
                        self.ui.console.print("[green]✓[/] Copied!\n")
                    else:
                        print("Copied!\n")
                except:
                    print("Copy failed\n")
        
        elif command == "/screen":
            # Start live capture if not running
            if not self.screen_capture.running:
                self.screen_capture.start()
                time.sleep(0.6)  # Wait for first frame
            
            img = self.screen_capture.get_base64()
            if img:
                if RICH_AVAILABLE:
                    with self.ui.console.status("[bold magenta]🔴 Analyzing live screen...", spinner="dots"):
                        response = self.api.vision_chat(args, img)
                else:
                    print("Analyzing live screen...")
                    response = self.api.vision_chat(args, img)
                self.ui.display_response(response)
            else:
                print("Screen capture not ready\n")
        
        elif command == "/export":
            filename = self.conversation.export_history()
            if RICH_AVAILABLE:
                self.ui.console.print(f"[green]✓[/] Exported: {filename}\n")
            else:
                print(f"Exported: {filename}\n")
        
        else:
            print(f"Unknown command: {command}\n")
        
        return True
    
    def run(self):
        self.ui.clear_screen()
        self.ui.display_banner()
        self.ui.display_commands()
        
        while True:
            try:
                if RICH_AVAILABLE:
                    user_input = Prompt.ask("[bold magenta]›[/]").strip()
                else:
                    user_input = input("> ").strip()
                
                if not user_input:
                    continue
                
                if user_input.startswith("/"):
                    parts = user_input.split(maxsplit=1)
                    command = parts[0].lower()
                    args = parts[1] if len(parts) > 1 else ""
                    
                    if not self.handle_command(command, args):
                        break
                    continue
                
                if RICH_AVAILABLE:
                    self.ui.console.print()
                    with self.ui.console.status("[bold magenta]🤔 Thinking...", spinner="dots"):
                        response = self.api.chat(user_input)
                else:
                    print("\nThinking...")
                    response = self.api.chat(user_input)
                    
                self.ui.display_response(response)
                
            except KeyboardInterrupt:
                print("\nUse /exit to quit\n")
            except Exception as e:
                print(f"Error: {e}\n")


# ===================== GUI MODE =====================

if GUI_AVAILABLE:
    
    COLORS = {
        'bg_dark': "#0a0a0f",
        'bg_primary': "#12121a",
        'bg_secondary': "#1a1a28",
        'bg_tertiary': "#252536",
        'accent_primary': "#8b5cf6",
        'accent_secondary': "#a78bfa",
        'accent_hover': "#7c3aed",
        'success': "#10b981",
        'warning': "#f59e0b",
        'error': "#ef4444",
        'text_primary': "#f8fafc",
        'text_secondary': "#94a3b8",
        'text_muted': "#64748b",
        'user_bubble': "#4c1d95",
        'ai_bubble': "#1e1e2e",
        'code_bg': "#0d0d14",
        'border': "#2e2e42",
        'screen_active': "#10b981",
        'live_red': "#ef4444"
    }


    class RichTextMessage(ctk.CTkFrame):
        def __init__(self, master, content: str, role: str, **kwargs):
            super().__init__(master, **kwargs)
            
            is_user = role == "user"
            
            self.configure(
                fg_color=COLORS['user_bubble'] if is_user else COLORS['ai_bubble'],
                corner_radius=16,
                border_width=1,
                border_color=COLORS['accent_primary'] if is_user else COLORS['border']
            )
            
            header_frame = ctk.CTkFrame(self, fg_color="transparent")
            header_frame.pack(fill="x", padx=16, pady=(12, 6))
            
            icon = "👤" if is_user else "✨"
            name = "You" if is_user else "Nunu AI"
            
            ctk.CTkLabel(header_frame, text=icon, font=("Segoe UI Emoji", 16),
                        text_color=COLORS['text_primary']).pack(side="left")
            
            ctk.CTkLabel(header_frame, text=name, font=("Segoe UI", 12, "bold"),
                        text_color=COLORS['accent_secondary'] if is_user else COLORS['accent_primary']
                        ).pack(side="left", padx=(8, 0))
            
            ctk.CTkLabel(header_frame, text=datetime.now().strftime("%H:%M"),
                        font=("Segoe UI", 10), text_color=COLORS['text_muted']).pack(side="right")
            
            content_frame = ctk.CTkFrame(self, fg_color="transparent")
            content_frame.pack(fill="x", padx=16, pady=(0, 12))
            
            self._render_content(content_frame, content)
        
        def _render_content(self, parent, content: str):
            lines = content.split('\n')
            code_buffer = []
            in_code = False
            code_lang = ""
            
            for line in lines:
                if line.strip().startswith('```'):
                    if in_code:
                        self._add_code_block(parent, '\n'.join(code_buffer), code_lang)
                        code_buffer = []
                        in_code = False
                        code_lang = ""
                    else:
                        in_code = True
                        code_lang = line.strip()[3:].strip()
                    continue
                
                if in_code:
                    code_buffer.append(line)
                    continue
                
                if line.startswith('### '):
                    self._add_header(parent, line[4:], 3)
                elif line.startswith('## '):
                    self._add_header(parent, line[3:], 2)
                elif line.startswith('# '):
                    self._add_header(parent, line[2:], 1)
                elif line.strip().startswith(('- ', '* ', '• ')):
                    self._add_bullet(parent, line.strip()[2:])
                elif re.match(r'^\d+\.\s', line.strip()):
                    match = re.match(r'^(\d+)\.\s(.+)', line.strip())
                    if match:
                        self._add_numbered(parent, match.group(1), match.group(2))
                elif line.strip():
                    self._add_text(parent, line)
                else:
                    ctk.CTkFrame(parent, fg_color="transparent", height=4).pack(fill="x")
        
        def _add_header(self, parent, text: str, level: int):
            sizes = {1: 17, 2: 15, 3: 13}
            colors = {1: COLORS['accent_primary'], 2: COLORS['accent_secondary'], 3: COLORS['text_primary']}
            icons = {1: "◆ ", 2: "▸ ", 3: "• "}
            
            ctk.CTkLabel(parent, text=icons.get(level, "") + text,
                        font=("Segoe UI", sizes.get(level, 13), "bold"),
                        text_color=colors.get(level, COLORS['text_primary']),
                        anchor="w", justify="left", wraplength=380).pack(fill="x", pady=(6, 2))
        
        def _add_bullet(self, parent, text: str):
            frame = ctk.CTkFrame(parent, fg_color="transparent")
            frame.pack(fill="x", pady=1)
            ctk.CTkLabel(frame, text="  •", font=("Segoe UI", 12),
                        text_color=COLORS['accent_primary'], width=24).pack(side="left")
            ctk.CTkLabel(frame, text=self._clean(text), font=("Segoe UI", 12),
                        text_color=COLORS['text_primary'], anchor="w",
                        justify="left", wraplength=350).pack(side="left", fill="x", expand=True)
        
        def _add_numbered(self, parent, num: str, text: str):
            frame = ctk.CTkFrame(parent, fg_color="transparent")
            frame.pack(fill="x", pady=1)
            ctk.CTkLabel(frame, text=f"  {num}.", font=("Segoe UI", 12, "bold"),
                        text_color=COLORS['accent_secondary'], width=28).pack(side="left")
            ctk.CTkLabel(frame, text=self._clean(text), font=("Segoe UI", 12),
                        text_color=COLORS['text_primary'], anchor="w",
                        justify="left", wraplength=345).pack(side="left", fill="x", expand=True)
        
        def _add_text(self, parent, text: str):
            ctk.CTkLabel(parent, text=self._clean(text), font=("Segoe UI", 12),
                        text_color=COLORS['text_primary'], anchor="w",
                        justify="left", wraplength=380).pack(fill="x", pady=1)
        
        def _add_code_block(self, parent, code: str, lang: str):
            container = ctk.CTkFrame(parent, fg_color=COLORS['code_bg'],
                                    corner_radius=10, border_width=1,
                                    border_color=COLORS['border'])
            container.pack(fill="x", pady=6)
            
            if lang:
                header = ctk.CTkFrame(container, fg_color=COLORS['bg_tertiary'], corner_radius=6)
                header.pack(fill="x", padx=3, pady=3)
                ctk.CTkLabel(header, text=f"  {lang.upper()}", font=("Consolas", 10, "bold"),
                            text_color=COLORS['accent_primary']).pack(side="left", pady=4)
                ctk.CTkButton(header, text="📋", width=28, height=22,
                             font=("Segoe UI Emoji", 10), fg_color="transparent",
                             hover_color=COLORS['bg_secondary'],
                             command=lambda: self._copy(code)).pack(side="right", padx=4, pady=2)
            
            ctk.CTkLabel(container, text=code, font=("Consolas", 11),
                        text_color=COLORS['success'], anchor="w",
                        justify="left", wraplength=360).pack(fill="x", padx=12, pady=(4 if lang else 10, 10))
        
        def _clean(self, text: str) -> str:
            text = re.sub(r'`([^`]+)`', r'[\1]', text)
            text = re.sub(r'\*\*([^*]+)\*\*', r'\1', text)
            text = re.sub(r'\*([^*]+)\*', r'\1', text)
            return text
        
        def _copy(self, code: str):
            try:
                pyperclip.copy(code)
            except:
                pass


    class ThinkingAnimation(ctk.CTkFrame):
        def __init__(self, master, **kwargs):
            super().__init__(master, **kwargs)
            self.configure(fg_color=COLORS['ai_bubble'], corner_radius=16,
                          border_width=1, border_color=COLORS['border'])
            
            inner = ctk.CTkFrame(self, fg_color="transparent")
            inner.pack(padx=20, pady=14)
            
            ctk.CTkLabel(inner, text="✨", font=("Segoe UI Emoji", 16)).pack(side="left")
            self.label = ctk.CTkLabel(inner, text="Thinking", font=("Segoe UI", 13),
                                     text_color=COLORS['accent_primary'])
            self.label.pack(side="left", padx=(10, 0))
            self.dots_label = ctk.CTkLabel(inner, text="", font=("Segoe UI", 13),
                                          text_color=COLORS['accent_primary'], width=30)
            self.dots_label.pack(side="left")
            self.dots = 0
            self.running = False
        
        def start(self):
            self.running = True
            self._tick()
        
        def stop(self):
            self.running = False
        
        def _tick(self):
            if not self.running:
                return
            self.dots = (self.dots + 1) % 4
            self.dots_label.configure(text="." * self.dots)
            self.after(350, self._tick)


    class ChatScrollArea(ctk.CTkFrame):
        def __init__(self, master, **kwargs):
            super().__init__(master, **kwargs)
            self.configure(fg_color=COLORS['bg_primary'])
            
            self.canvas = tk.Canvas(self, bg=COLORS['bg_primary'],
                                   highlightthickness=0, borderwidth=0)
            self.scrollbar = ctk.CTkScrollbar(self, orientation="vertical",
                                             command=self.canvas.yview,
                                             fg_color=COLORS['bg_secondary'],
                                             button_color=COLORS['accent_primary'],
                                             button_hover_color=COLORS['accent_secondary'],
                                             width=12)
            
            self.messages_frame = ctk.CTkFrame(self.canvas, fg_color=COLORS['bg_primary'])
            self.canvas_window = self.canvas.create_window((0, 0), window=self.messages_frame, anchor="nw")
            self.canvas.configure(yscrollcommand=self.scrollbar.set)
            
            self.scrollbar.pack(side="right", fill="y", padx=(0, 2), pady=2)
            self.canvas.pack(side="left", fill="both", expand=True, padx=2, pady=2)
            
            self.messages_frame.bind("<Configure>", self._on_frame_config)
            self.canvas.bind("<Configure>", self._on_canvas_config)
            self.canvas.bind("<Enter>", self._bind_wheel)
            self.canvas.bind("<Leave>", self._unbind_wheel)
            
            self.messages = []
            self.thinking = None
        
        def _on_frame_config(self, event):
            self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        
        def _on_canvas_config(self, event):
            self.canvas.itemconfig(self.canvas_window, width=event.width - 4)
        
        def _bind_wheel(self, event):
            self.canvas.bind_all("<MouseWheel>", self._on_wheel)
            self.canvas.bind_all("<Button-4>", self._on_wheel)
            self.canvas.bind_all("<Button-5>", self._on_wheel)
        
        def _unbind_wheel(self, event):
            self.canvas.unbind_all("<MouseWheel>")
            self.canvas.unbind_all("<Button-4>")
            self.canvas.unbind_all("<Button-5>")
        
        def _on_wheel(self, event):
            if event.num == 4:
                self.canvas.yview_scroll(-1, "units")
            elif event.num == 5:
                self.canvas.yview_scroll(1, "units")
            elif event.delta:
                self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        
        def add_message(self, content: str, role: str):
            msg = RichTextMessage(self.messages_frame, content, role)
            msg.pack(fill="x", pady=8, padx=10)
            self.messages.append(msg)
            self.canvas.update_idletasks()
            self.canvas.yview_moveto(1.0)
        
        def show_thinking(self):
            self.thinking = ThinkingAnimation(self.messages_frame)
            self.thinking.pack(fill="x", pady=8, padx=10)
            self.thinking.start()
            self.canvas.update_idletasks()
            self.canvas.yview_moveto(1.0)
        
        def hide_thinking(self):
            if self.thinking:
                self.thinking.stop()
                self.thinking.destroy()
                self.thinking = None
        
        def clear_all(self):
            for msg in self.messages:
                msg.destroy()
            self.messages = []


    class NunuGUI(ctk.CTk):
        """Main GUI - LIVE REAL-TIME SCREEN ACCESS - Never Minimizes"""
        
        def __init__(self):
            super().__init__()
            
            self.config = NunuConfig()
            self.conversation = ConversationManager(self.config.max_history)
            self.api = GroqAPI(self.config, self.conversation)
            self.last_response = ""
            
            # LIVE screen capture
            self.live_capture = LiveScreenCapture()
            
            # State
            self.current_mode = "chat"
            self.message_queue = queue.Queue()
            self.is_processing = False
            self.always_on_top = True
            self.live_preview_active = False
            
            # CTkImage reference (prevents garbage collection)
            self.preview_ctk_image = None
            
            # Window setup
            self.title("✨ Nunu AI - Live Screen")
            self.geometry("540x850")
            self.minsize(480, 650)
            self.attributes('-topmost', True)
            self.attributes('-alpha', 0.97)  # Slightly transparent so you can see behind
            
            ctk.set_appearance_mode("dark")
            self.configure(fg_color=COLORS['bg_dark'])
            
            self._build_ui()
            self._process_queue()
            
            # Handle window close
            self.protocol("WM_DELETE_WINDOW", self._on_close)
        
        def _on_close(self):
            """Clean shutdown"""
            self.live_capture.stop()
            self.destroy()
        
        def _build_ui(self):
            # Main container
            self.main = ctk.CTkFrame(self, fg_color="transparent")
            self.main.pack(fill="both", expand=True, padx=12, pady=12)
            
            # ===== HEADER =====
            header = ctk.CTkFrame(self.main, fg_color=COLORS['bg_secondary'],
                                 corner_radius=14, height=60,
                                 border_width=1, border_color=COLORS['border'])
            header.pack(fill="x")
            header.pack_propagate(False)
            
            logo_frame = ctk.CTkFrame(header, fg_color="transparent")
            logo_frame.pack(side="left", padx=14, pady=10)
            ctk.CTkLabel(logo_frame, text="✨", font=("Segoe UI Emoji", 22)).pack(side="left")
            ctk.CTkLabel(logo_frame, text="NUNU", font=("Segoe UI", 20, "bold"),
                        text_color=COLORS['accent_primary']).pack(side="left", padx=(6, 0))
            
            controls = ctk.CTkFrame(header, fg_color="transparent")
            controls.pack(side="right", padx=14, pady=10)
            
            # Pin button (always on top)
            self.pin_btn = ctk.CTkButton(controls, text="📌", width=36, height=36,
                                        font=("Segoe UI Emoji", 14),
                                        fg_color=COLORS['accent_primary'],
                                        hover_color=COLORS['accent_hover'],
                                        corner_radius=10, command=self._toggle_pin)
            self.pin_btn.pack(side="left", padx=(0, 6))
            
            # New chat
            ctk.CTkButton(controls, text="✚", width=36, height=36,
                         font=("Segoe UI", 14, "bold"),
                         fg_color=COLORS['bg_tertiary'],
                         hover_color=COLORS['accent_hover'],
                         corner_radius=10, command=self._new_chat).pack(side="left", padx=(0, 6))
            
            # Mode selector
            self.mode_var = ctk.StringVar(value="💬 Chat")
            ctk.CTkOptionMenu(controls, variable=self.mode_var,
                             values=["💬 Chat", "🔴 Live Screen"],
                             width=130, height=36, font=("Segoe UI", 12),
                             fg_color=COLORS['bg_tertiary'],
                             button_color=COLORS['accent_primary'],
                             button_hover_color=COLORS['accent_hover'],
                             dropdown_fg_color=COLORS['bg_tertiary'],
                             dropdown_hover_color=COLORS['bg_secondary'],
                             corner_radius=10, command=self._mode_changed).pack(side="left")
            
            # ===== LIVE SCREEN PANEL =====
            self.screen_panel = ctk.CTkFrame(self.main, fg_color=COLORS['bg_tertiary'],
                                            corner_radius=12, border_width=2,
                                            border_color=COLORS['live_red'])
            
            # Screen panel header with LIVE indicator
            screen_header = ctk.CTkFrame(self.screen_panel, fg_color="transparent")
            screen_header.pack(fill="x", padx=12, pady=(10, 5))
            
            # Live indicator (blinking dot)
            self.live_dot = ctk.CTkLabel(screen_header, text="🔴", font=("Segoe UI Emoji", 14))
            self.live_dot.pack(side="left")
            
            self.screen_status_label = ctk.CTkLabel(screen_header, text=" LIVE - Screen Access",
                                                   font=("Segoe UI", 13, "bold"),
                                                   text_color=COLORS['live_red'])
            self.screen_status_label.pack(side="left")
            
            # FPS indicator
            self.fps_label = ctk.CTkLabel(screen_header, text="", 
                                         font=("Segoe UI", 10),
                                         text_color=COLORS['text_muted'])
            self.fps_label.pack(side="right")
            
            # Live preview container
            self.preview_frame = ctk.CTkFrame(self.screen_panel, fg_color=COLORS['bg_dark'],
                                             corner_radius=10, height=160)
            self.preview_frame.pack(fill="x", padx=12, pady=(5, 5))
            self.preview_frame.pack_propagate(False)
            
            # Preview label (shows live feed)
            self.preview_label = ctk.CTkLabel(self.preview_frame, 
                                             text="Starting live feed...",
                                             font=("Segoe UI", 11), 
                                             text_color=COLORS['text_muted'])
            self.preview_label.pack(expand=True)
            
            # Info text
            self.screen_info = ctk.CTkLabel(self.screen_panel, 
                                           text="💡 I see your screen in real-time! Just ask about anything visible.",
                                           font=("Segoe UI", 10), text_color=COLORS['text_muted'],
                                           wraplength=480)
            self.screen_info.pack(pady=(0, 10))
            
            # ===== CHAT AREA =====
            self.chat_container = ctk.CTkFrame(self.main, fg_color=COLORS['bg_secondary'],
                                              corner_radius=14, border_width=1,
                                              border_color=COLORS['border'])
            self.chat_container.pack(fill="both", expand=True, pady=10)
            
            self.chat_area = ChatScrollArea(self.chat_container)
            self.chat_area.pack(fill="both", expand=True, padx=4, pady=4)
            
            self.chat_area.add_message(
                "# 👋 Welcome to Nunu AI!\n\n"
                "I'm your AI assistant with **LIVE screen access**!\n\n"
                "## Modes:\n"
                "- **💬 Chat** - Normal conversation\n"
                "- **🔴 Live Screen** - Real-time screen viewing!\n\n"
                "### Live Screen Mode:\n"
                "- I continuously see your screen\n"
                "- No minimize, no screenshots\n"
                "- Just ask about what you're doing!\n"
                "- Window stays on top always\n\n"
                "*Switch to Live Screen mode to start!*",
                "assistant"
            )
            
            # ===== INPUT AREA =====
            input_container = ctk.CTkFrame(self.main, fg_color=COLORS['bg_secondary'],
                                          corner_radius=14, height=65,
                                          border_width=1, border_color=COLORS['border'])
            input_container.pack(fill="x")
            input_container.pack_propagate(False)
            
            input_inner = ctk.CTkFrame(input_container, fg_color="transparent")
            input_inner.pack(fill="both", expand=True, padx=10, pady=10)
            
            self.input_entry = ctk.CTkEntry(input_inner, placeholder_text="Ask about your screen...",
                                           font=("Segoe UI", 13), fg_color=COLORS['bg_tertiary'],
                                           border_color=COLORS['accent_primary'], border_width=2,
                                           corner_radius=12, height=44)
            self.input_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
            self.input_entry.bind("<Return>", lambda e: self._send())
            
            self.send_btn = ctk.CTkButton(input_inner, text="➤", width=48, height=44,
                                         font=("Segoe UI", 18),
                                         fg_color=COLORS['accent_primary'],
                                         hover_color=COLORS['accent_hover'],
                                         corner_radius=12, command=self._send)
            self.send_btn.pack(side="right")
        
        def _toggle_pin(self):
            """Toggle always-on-top"""
            self.always_on_top = not self.always_on_top
            self.attributes('-topmost', self.always_on_top)
            self.pin_btn.configure(fg_color=COLORS['accent_primary'] if self.always_on_top 
                                  else COLORS['bg_tertiary'])
        
        def _mode_changed(self, choice):
            """Handle mode switch"""
            if "Live" in choice:
                self.current_mode = "screen"
                
                # Show screen panel
                self.screen_panel.pack(fill="x", pady=(10, 0), after=self.main.winfo_children()[0])
                
                # Start live capture
                self.live_capture.start()
                self.live_preview_active = True
                self._update_live_preview()
                self._blink_live_dot()
                
                self.chat_area.add_message(
                    "🔴 **Live Screen Mode Active!**\n\n"
                    "I can now see your screen in real-time. The preview shows what I see.\n\n"
                    "Just ask me anything about what's on your screen!",
                    "assistant"
                )
            else:
                self.current_mode = "chat"
                self.live_preview_active = False
                self.screen_panel.pack_forget()
                # Don't stop capture - keep it running in case user switches back
        
        def _update_live_preview(self):
            """Update the preview with live screen - runs every 500ms"""
            if not self.live_preview_active:
                return
            
            try:
                thumbnail = self.live_capture.get_thumbnail()
                if thumbnail:
                    # Create CTkImage (proper way - no warning!)
                    self.preview_ctk_image = ctk.CTkImage(
                        light_image=thumbnail,
                        dark_image=thumbnail,
                        size=(320, 180)
                    )
                    self.preview_label.configure(image=self.preview_ctk_image, text="")
                    
                    # Update FPS indicator
                    self.fps_label.configure(text=f"Live • {datetime.now().strftime('%H:%M:%S')}")
                    
            except Exception as e:
                self.preview_label.configure(text=f"Preview error: {e}")
            
            # Schedule next update
            if self.live_preview_active:
                self.after(500, self._update_live_preview)
        
        def _blink_live_dot(self):
            """Blink the live indicator"""
            if not self.live_preview_active:
                self.live_dot.configure(text="🔴")
                return
            
            current = self.live_dot.cget("text")
            self.live_dot.configure(text="⚫" if current == "🔴" else "🔴")
            
            self.after(800, self._blink_live_dot)
        
        def _send(self):
            """Send message - NEVER minimizes, uses live screen"""
            if self.is_processing:
                return
            
            msg = self.input_entry.get().strip()
            if not msg:
                return
            
            self.input_entry.delete(0, "end")
            self.chat_area.add_message(msg, "user")
            self.chat_area.show_thinking()
            self.is_processing = True
            
            if self.current_mode == "screen" and self.live_capture.is_active():
                # Use current live frame - NO minimize needed!
                current_frame = self.live_capture.get_base64()
                if current_frame:
                    threading.Thread(target=self._do_vision, args=(msg, current_frame), daemon=True).start()
                else:
                    self.message_queue.put(("error", "No screen frame available"))
            else:
                # Regular chat
                threading.Thread(target=self._do_chat, args=(msg,), daemon=True).start()
        
        def _do_chat(self, msg):
            """Background thread for regular chat"""
            try:
                response = self.api.chat(msg)
                self.last_response = response
                self.message_queue.put(("ok", response))
            except Exception as e:
                self.message_queue.put(("error", str(e)))
        
        def _do_vision(self, msg, frame_base64):
            """Background thread for vision chat - uses provided frame"""
            try:
                response = self.api.vision_chat(msg, frame_base64)
                self.last_response = response
                self.message_queue.put(("ok", response))
            except Exception as e:
                self.message_queue.put(("error", str(e)))
        
        def _process_queue(self):
            """Process responses from background threads"""
            try:
                while True:
                    status, content = self.message_queue.get_nowait()
                    self.chat_area.hide_thinking()
                    self.is_processing = False
                    
                    if status == "ok":
                        self.chat_area.add_message(content, "assistant")
                    else:
                        self.chat_area.add_message(f"❌ **Error:** {content}", "assistant")
            except queue.Empty:
                pass
            self.after(100, self._process_queue)
        
        def _new_chat(self):
            """Start new conversation"""
            self.conversation.clear()
            self.chat_area.clear_all()
            
            self.chat_area.add_message(
                "# 🔄 New Conversation\n\n"
                f"Ready! Currently in **{'Live Screen' if self.current_mode == 'screen' else 'Chat'}** mode.\n\n"
                "What would you like to discuss?",
                "assistant"
            )


# ===================== MAIN =====================

def show_menu():
    if RICH_AVAILABLE:
        console = Console()
        console.clear()
        
        banner = """[bold magenta]
    ███╗   ██╗██╗   ██╗███╗   ██╗██╗   ██╗
    ████╗  ██║██║   ██║████╗  ██║██║   ██║
    ██╔██╗ ██║██║   ██║██╔██╗ ██║██║   ██║
    ██║╚██╗██║██║   ██║██║╚██╗██║██║   ██║
    ██║ ╚████║╚██████╔╝██║ ╚████║╚██████╔╝
    ╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═══╝ ╚═════╝
[/]
[dim]        ⚡ Advanced AI with Live Screen ⚡[/]
"""
        console.print(banner)
        console.print()
        
        table = Table(show_header=True, header_style="bold cyan",
                     border_style="dim", title="[bold white]✨ Select Mode[/]")
        table.add_column("Option", style="cyan", width=8, justify="center")
        table.add_column("Mode", style="white", width=15)
        table.add_column("Description", style="dim")
        
        table.add_row("1", "🖥️ CLI", "Terminal interface")
        table.add_row("2", "🎨 GUI (Live)", "Live screen access!")
        table.add_row("3", "❌ Exit", "Close Nunu")
        
        console.print(table)
        console.print()
        
        if GUI_AVAILABLE:
            console.print("[green]✓[/] GUI with live screen available\n")
        else:
            console.print(f"[yellow]⚠[/] GUI unavailable: {GUI_ERROR}\n")
        
        return Prompt.ask("[cyan]Choice[/]", choices=["1", "2", "3"], default="2")
    else:
        print("\n=== NUNU AI ===")
        print("1. CLI Mode")
        print("2. GUI Mode (Live Screen)") 
        print("3. Exit\n")
        return input("Choice [1/2/3]: ").strip() or "2"


def main():
    choice = show_menu()
    
    if choice == "1":
        NunuCLIMode().run()
    elif choice == "2":
        if GUI_AVAILABLE:
            app = NunuGUI()
            app.mainloop()
        else:
            print(f"\nGUI Error: {GUI_ERROR}")
            print("Using CLI...\n")
            time.sleep(1)
            NunuCLIMode().run()
    else:
        print("\nGoodbye! 👋\n")


if __name__ == "__main__":
    main()