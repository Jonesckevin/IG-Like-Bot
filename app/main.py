"""
Instagram Automation GUI - Qt Version
Automatically like and comment on posts from specified users
"""
import sys
import os
import threading
import urllib.request
try:
    import tomllib  # Python 3.11+
except ImportError:
    import tomli as tomllib
import tomli_w
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                             QHBoxLayout, QLabel, QLineEdit, QPushButton, 
                             QTextEdit, QTextBrowser, QSpinBox, QCheckBox, QComboBox,
                             QGroupBox, QMessageBox, QPlainTextEdit, QDialog,
                             QDateEdit, QRadioButton, QButtonGroup, QSplitter,
                             QGraphicsOpacityEffect)
from PyQt5.QtCore import Qt, pyqtSignal, QObject, QMetaObject, Q_ARG, QDate, QPropertyAnimation, QEasingCurve, QByteArray
from PyQt5.QtGui import QFont, QTextCursor, QIcon, QPixmap
from PyQt5.QtSvg import QSvgWidget
from instagram_bot import InstagramBot


class ChallengeDialog(QDialog):
    """Dialog for Instagram challenge verification"""
    def __init__(self, challenge_type="email", parent=None):
        super().__init__(parent)
        self.setWindowTitle("Instagram Verification Required")
        self.setModal(True)
        self.setMinimumWidth(400)
        
        layout = QVBoxLayout()
        
        # Icon and message
        message = QLabel(f"🔐 Instagram requires {challenge_type} verification")
        message.setStyleSheet("font-size: 14px; font-weight: bold; padding: 10px;")
        layout.addWidget(message)
        
        # Instructions
        if challenge_type == "email":
            instructions = QLabel(
                "Please check your email for a verification code from Instagram.\n"
                "Enter the code below:"
            )
        else:
            instructions = QLabel(
                "Please check your phone for a verification code from Instagram.\n"
                "Enter the code below:"
            )
        instructions.setWordWrap(True)
        instructions.setStyleSheet("padding: 10px;")
        layout.addWidget(instructions)
        
        # Code input
        self.code_input = QLineEdit()
        self.code_input.setPlaceholderText("Enter verification code")
        self.code_input.setStyleSheet("padding: 8px; font-size: 14px;")
        layout.addWidget(self.code_input)
        
        # Buttons
        button_layout = QHBoxLayout()
        self.submit_btn = QPushButton("✓ Submit")
        self.submit_btn.clicked.connect(self.accept)
        self.submit_btn.setStyleSheet("background-color: #27ae60; color: white; padding: 8px 20px;")
        
        self.cancel_btn = QPushButton("✗ Cancel")
        self.cancel_btn.clicked.connect(self.reject)
        self.cancel_btn.setStyleSheet("background-color: #e74c3c; color: white; padding: 8px 20px;")
        
        button_layout.addWidget(self.cancel_btn)
        button_layout.addWidget(self.submit_btn)
        layout.addLayout(button_layout)
        
        self.setLayout(layout)
    
    def get_code(self):
        """Return the entered code"""
        return self.code_input.text().strip()


class LogSignals(QObject):
    """Signals for thread-safe logging"""
    log_message = pyqtSignal(str)
    login_success = pyqtSignal(str)       # username
    login_failed = pyqtSignal()
    update_accounts = pyqtSignal()        # Signal to reload account dropdown
    challenge_required = pyqtSignal(str)  # Challenge type (email/sms)
    post_preview_update = pyqtSignal(str) # Post preview HTML


class InstagramBotGUI(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Instagram Auto Like & Comment Bot - Qt Edition")
        
        # Set window icon
        icon_path = os.path.join(os.path.dirname(__file__), "MV.svg")
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))
        
        # Config file - use absolute path
        script_dir = os.path.dirname(os.path.abspath(__file__))
        self.config_file = os.path.join(os.path.dirname(script_dir), "credentials.toml")
        self.config = self.load_config()
        
        # Set window size from config
        ui_state = self.config.get("ui_state", {})
        width = ui_state.get("window_width", 770)
        height = ui_state.get("window_height", 900)
        self.setGeometry(100, 100, width, height)
        
        # Create GUI first (before bot instance)
        self.init_ui()
        
        # Bot instance - created after GUI is initialized
        self.log_signals = LogSignals()
        self.log_signals.log_message.connect(self.append_log, Qt.QueuedConnection)
        self.log_signals.login_success.connect(self.on_login_success, Qt.QueuedConnection)
        self.log_signals.login_failed.connect(self.on_login_failed, Qt.QueuedConnection)
        self.log_signals.update_accounts.connect(self.update_account_dropdown, Qt.QueuedConnection)
        self.log_signals.challenge_required.connect(self.show_challenge_dialog, Qt.QueuedConnection)
        self.log_signals.post_preview_update.connect(self.update_post_preview, Qt.QueuedConnection)
        self.bot = InstagramBot(log_callback=self.thread_safe_log, challenge_callback=self.thread_safe_challenge,
                                post_callback=self.thread_safe_post_update)
        self.bot_thread = None
        self.challenge_code = None  # Store challenge code from dialog
        
        # Theme management
        self.current_theme = self.config.get("theme", "midnight")
        self.themes = {
            "midnight": self.get_midnight_theme(),
            "light": self.get_light_theme(),
            "dark_blue": self.get_dark_blue_theme(),
            "vampire": self.get_vampire_theme()
        }
        
        self.load_saved_settings()
        
        # Connect UI elements to auto-save
        self.connect_auto_save_signals()
        
        # Apply theme
        self.apply_theme(self.current_theme)
        
        # Auto-login on startup if last username has saved credentials
        self.auto_login_on_startup()
        
    def init_ui(self):
        """Initialize the UI"""
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        main_layout.setSpacing(10)
        
        # ===== Top Row: Account and Advanced Filtering Side by Side with Horizontal Splitter =====
        # Create horizontal splitter for account and advanced filtering
        self.top_splitter = QSplitter(Qt.Horizontal)
        
        # === Left: Account Section ===
        account_group = QGroupBox("Instagram Account")
        account_layout = QVBoxLayout()
        
        # Saved accounts row
        saved_row = QHBoxLayout()
        saved_row.addWidget(QLabel("Saved Accounts:"))
        self.account_combo = QComboBox()
        self.account_combo.setMinimumWidth(200)
        self.account_combo.currentTextChanged.connect(self.on_account_selected)
        self.account_combo.setToolTip("Select a previously saved Instagram account to automatically load credentials")
        saved_row.addWidget(self.account_combo)
        
        self.delete_account_btn = QPushButton("Delete Account")
        self.delete_account_btn.clicked.connect(self.delete_account)
        self.delete_account_btn.setMaximumWidth(120)
        self.delete_account_btn.setToolTip("Remove the selected account from saved accounts")
        saved_row.addWidget(self.delete_account_btn)
        account_layout.addLayout(saved_row)
        
        # Username row
        username_row = QHBoxLayout()
        username_row.addWidget(QLabel("Username:"))
        self.username_entry = QLineEdit()
        self.username_entry.setPlaceholderText("Enter Instagram username")
        self.username_entry.setToolTip("Your Instagram username (without @ symbol)")
        username_row.addWidget(self.username_entry)
        account_layout.addLayout(username_row)
        
        # Password row
        password_row = QHBoxLayout()
        password_row.addWidget(QLabel("Password:"))
        self.password_entry = QLineEdit()
        self.password_entry.setEchoMode(QLineEdit.Password)
        self.password_entry.setPlaceholderText("Enter Instagram password")
        self.password_entry.setToolTip("Your Instagram password (will be stored securely if 'Save account' is checked)")
        password_row.addWidget(self.password_entry)
        account_layout.addLayout(password_row)
        
        # Save account and login row
        login_row = QHBoxLayout()
        self.save_account_check = QCheckBox("Save account credentials")
        self.save_account_check.setChecked(True)  # Default to true for auto-login feature
        self.save_account_check.setToolTip("Save username and password locally for quick login next time")
        login_row.addWidget(self.save_account_check)
        login_row.addStretch()
        
        self.login_btn = QPushButton("🔐 Login")
        self.login_btn.clicked.connect(self.login)
        self.login_btn.setMinimumWidth(120)
        self.login_btn.setToolTip("Log in to Instagram with the provided credentials")
        login_row.addWidget(self.login_btn)
        account_layout.addLayout(login_row)
        
        account_group.setLayout(account_layout)
        self.top_splitter.addWidget(account_group)
        
        # === Right: Advanced Settings Section ===
        advanced_group = QGroupBox("Advanced Settings")
        advanced_layout = QVBoxLayout()
        
        # Date range row
        date_row = QHBoxLayout()
        date_row.addWidget(QLabel("From:"))
        self.from_date = QDateEdit()
        self.from_date.setDate(QDate.currentDate().addDays(-30))
        self.from_date.setCalendarPopup(True)
        self.from_date.setDisplayFormat("yyyy-MM-dd")
        self.from_date.setMaximumWidth(120)
        self.from_date.setToolTip("Start date for filtering posts (only posts after this date will be processed)")
        date_row.addWidget(self.from_date)
        
        date_row.addWidget(QLabel("To:"))
        self.to_date = QDateEdit()
        self.to_date.setDate(QDate.currentDate())
        self.to_date.setCalendarPopup(True)
        self.to_date.setDisplayFormat("yyyy-MM-dd")
        self.to_date.setMaximumWidth(120)
        self.to_date.setToolTip("End date for filtering posts (only posts before this date will be processed)")
        date_row.addWidget(self.to_date)
        
        self.use_current_time = QCheckBox("Now")
        self.use_current_time.setChecked(True)
        self.use_current_time.stateChanged.connect(self.toggle_to_date)
        self.use_current_time.setToolTip("Use current time as the end date (automatically updates to present)")
        date_row.addWidget(self.use_current_time)
        advanced_layout.addLayout(date_row)
        
        # Post selection row
        post_sel_row = QHBoxLayout()
        post_sel_row.addWidget(QLabel("Check:"))
        self.posts_to_check_spin = QSpinBox()
        self.posts_to_check_spin.setRange(1, 50)
        self.posts_to_check_spin.setValue(10)
        self.posts_to_check_spin.setMaximumWidth(60)
        self.posts_to_check_spin.setToolTip("How many recent posts to retrieve and check from each user's profile")
        post_sel_row.addWidget(self.posts_to_check_spin)
        post_sel_row.addWidget(QLabel("posts"))
        advanced_layout.addLayout(post_sel_row)
        
        # Selection order row
        order_row = QHBoxLayout()
        self.selection_group = QButtonGroup()
        self.newest_radio = QRadioButton("Newest")
        self.newest_radio.setChecked(True)
        self.selection_group.addButton(self.newest_radio)
        self.newest_radio.setToolTip("Select and interact with the newest posts first")
        order_row.addWidget(self.newest_radio)
        
        self.oldest_radio = QRadioButton("Oldest")
        self.selection_group.addButton(self.oldest_radio)
        self.oldest_radio.setToolTip("Select and interact with the oldest posts first (within date range)")
        order_row.addWidget(self.oldest_radio)
        
        self.random_radio = QRadioButton("Random")
        self.selection_group.addButton(self.random_radio)
        self.random_radio.setToolTip("Randomly select posts to interact with (more natural behavior)")
        order_row.addWidget(self.random_radio)
        advanced_layout.addLayout(order_row)
        
        # Interval and posts per user settings (side by side)
        interval_posts_row = QHBoxLayout()
        interval_posts_row.addWidget(QLabel("Interval (min):"))
        self.interval_spin = QSpinBox()
        self.interval_spin.setRange(1, 1440)
        self.interval_spin.setValue(30)
        self.interval_spin.setMinimumWidth(60)
        self.interval_spin.setMaximumWidth(80)
        self.interval_spin.setToolTip("How often to check for new posts (in minutes). Bot will run every X minutes.")
        interval_posts_row.addWidget(self.interval_spin)
        interval_posts_row.addSpacing(15)
        
        interval_posts_row.addWidget(QLabel("Posts/user:"))
        self.posts_count_spin = QSpinBox()
        self.posts_count_spin.setRange(1, 10)
        self.posts_count_spin.setValue(3)
        self.posts_count_spin.setMinimumWidth(60)
        self.posts_count_spin.setMaximumWidth(80)
        self.posts_count_spin.setToolTip("Maximum number of posts to like/comment on per user during each cycle")
        interval_posts_row.addWidget(self.posts_count_spin)
        interval_posts_row.addStretch()
        advanced_layout.addLayout(interval_posts_row)
        
        advanced_group.setLayout(advanced_layout)
        self.top_splitter.addWidget(advanced_group)
        
        # Set initial sizes for horizontal splitter (55% account, 45% filtering)
        self.top_splitter.setSizes([425, 325])
        
        main_layout.addWidget(self.top_splitter)
        
        # ===== Create Vertical Splitter for Settings and Activity Log =====
        self.vertical_splitter = QSplitter(Qt.Vertical)
        
        # ===== Settings Section =====
        settings_group = QGroupBox("Bot Settings")
        settings_layout = QVBoxLayout()
        
        # Target users
        target_label = QLabel("Target Users (one per line):")
        settings_layout.addWidget(target_label)
        self.target_users_text = QTextEdit()
        self.target_users_text.setMaximumHeight(100)
        self.target_users_text.setPlaceholderText("username1\nusername2\nusername3")
        self.target_users_text.setToolTip("Enter Instagram usernames to monitor (one per line, without @ symbol)")
        settings_layout.addWidget(self.target_users_text)
        
        # Checkboxes
        check_row = QHBoxLayout()
        self.like_posts_check = QCheckBox("Like posts")
        self.like_posts_check.setChecked(True)
        self.like_posts_check.setToolTip("Automatically like posts from target users")
        check_row.addWidget(self.like_posts_check)
        
        self.comment_posts_check = QCheckBox("Comment on posts")
        self.comment_posts_check.stateChanged.connect(self.toggle_comment_settings)
        self.comment_posts_check.setToolTip("Automatically comment on posts from target users (enable to add comments)")
        check_row.addWidget(self.comment_posts_check)
        check_row.addStretch()
        settings_layout.addLayout(check_row)
        
        # Comment text
        comment_label = QLabel("Comment text (separate with | for random):")
        settings_layout.addWidget(comment_label)
        self.comment_text = QTextEdit()
        self.comment_text.setMaximumHeight(70)
        self.comment_text.setPlaceholderText("Nice post! 👍|Great content! 🔥|Love this! ❤️")
        self.comment_text.setEnabled(False)
        self.comment_text.setToolTip("Comments to post (use | to separate multiple comments for random selection)")
        settings_layout.addWidget(self.comment_text)
        
        settings_group.setLayout(settings_layout)
        
        # Store settings widgets for enable/disable
        self.settings_widgets = [
            self.target_users_text, self.interval_spin, self.posts_count_spin,
            self.like_posts_check, self.comment_posts_check, self.comment_text,
            self.from_date, self.to_date, self.use_current_time,
            self.posts_to_check_spin, self.newest_radio, self.oldest_radio, self.random_radio
        ]
        
        # Create a container widget for settings and controls
        settings_container = QWidget()
        settings_container_layout = QVBoxLayout(settings_container)
        settings_container_layout.setContentsMargins(0, 0, 0, 0)
        settings_container_layout.addWidget(settings_group)
        
        # ===== Control Section =====
        control_layout = QHBoxLayout()
        
        # Theme selector
        self.theme_btn = QPushButton("🎨 Theme")
        self.theme_btn.clicked.connect(self.cycle_theme)
        self.theme_btn.setMinimumWidth(100)
        self.theme_btn.setToolTip("Cycle through available visual themes (Midnight, Light, Dark Blue, Vampire)")
        control_layout.addWidget(self.theme_btn)
        
        self.status_label = QLabel("Status: Not logged in")
        self.status_label.setStyleSheet("color: #e74c3c; font-weight: bold;")
        control_layout.addWidget(self.status_label)
        control_layout.addStretch()
        
        # GitHub text label (clickable)
        self.github_text = QLabel("GitHub")
        self.github_text.setStyleSheet("font-weight: bold; padding-right: 5px;")
        self.github_text.setToolTip("Visit GitHub repository")
        self.github_text.setCursor(Qt.PointingHandCursor)
        self.github_text.mousePressEvent = lambda event: self.open_github()
        control_layout.addWidget(self.github_text)
        
        # GitHub link with SVG logo
        self.github_widget = QSvgWidget()
        self.github_widget.setFixedSize(32, 32)
        self.github_widget.setToolTip("Visit GitHub repository")
        self.github_widget.setCursor(Qt.PointingHandCursor)
        self.github_widget.mousePressEvent = lambda event: self.open_github()
        control_layout.addWidget(self.github_widget)
        
        self.activate_btn = QPushButton("▶ Activate Bot")
        self.activate_btn.clicked.connect(self.activate_bot)
        self.activate_btn.setEnabled(False)
        self.activate_btn.setMinimumWidth(140)
        self.activate_btn.setStyleSheet("background-color: #27ae60; color: white; font-weight: bold; padding: 8px;")
        self.activate_btn.setToolTip("Start the bot to automatically like and comment on posts at set intervals")
        control_layout.addWidget(self.activate_btn)
        
        self.deactivate_btn = QPushButton("Deactivate Bot")
        self.deactivate_btn.clicked.connect(self.deactivate_bot)
        self.deactivate_btn.setEnabled(False)
        self.deactivate_btn.setMinimumWidth(140)
        self.deactivate_btn.setStyleSheet("background-color: #e74c3c; color: white; font-weight: bold; padding: 8px;")
        self.deactivate_btn.setToolTip("Stop the bot from running automated actions")
        control_layout.addWidget(self.deactivate_btn)
        
        self.clear_log_btn = QPushButton("Clear Log")
        self.clear_log_btn.clicked.connect(self.clear_log)
        self.clear_log_btn.setMinimumWidth(100)
        self.clear_log_btn.setToolTip("Clear all messages from the activity log")
        control_layout.addWidget(self.clear_log_btn)
        
        # File logging checkbox
        self.log_to_file_checkbox = QCheckBox("Log to File")
        self.log_to_file_checkbox.setToolTip("Enable logging all activity to a local file (bot_activity.log)")
        self.log_to_file_checkbox.stateChanged.connect(self.toggle_file_logging)
        control_layout.addWidget(self.log_to_file_checkbox)

        # Add simple click animations to primary buttons (after creation)
        for btn in [self.login_btn, self.activate_btn, self.deactivate_btn, self.clear_log_btn]:
            effect = QGraphicsOpacityEffect(btn)
            btn.setGraphicsEffect(effect)
            anim = QPropertyAnimation(effect, b"opacity", self)
            anim.setDuration(160)
            anim.setStartValue(1.0)
            anim.setKeyValueAt(0.5, 0.5)
            anim.setEndValue(1.0)
            anim.setEasingCurve(QEasingCurve.InOutQuad)
            btn.pressed.connect(lambda a=anim: a.start())
        
        settings_container_layout.addLayout(control_layout)
        
        # Add settings container to vertical splitter
        self.vertical_splitter.addWidget(settings_container)
        
        # ===== Log Section with Post Preview (Resizable) =====
        log_group = QGroupBox("Activity Log")
        log_main_layout = QVBoxLayout()
        
        # Create horizontal splitter for resizable panels
        self.log_preview_splitter = QSplitter(Qt.Horizontal)
        
        # Left: Activity log
        self.log_text = QPlainTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setFont(QFont("Consolas", 9))
        self.log_preview_splitter.addWidget(self.log_text)
        
        # Right: Post preview widget
        preview_widget = QWidget()
        preview_layout = QVBoxLayout(preview_widget)
        preview_layout.setContentsMargins(5, 5, 5, 5)
        
        preview_label = QLabel("Current Post")
        preview_label.setStyleSheet("font-weight: bold;")
        preview_layout.addWidget(preview_label)
        
        # Post image/video thumbnail
        self.post_image_label = QLabel()
        self.post_image_label.setMinimumWidth(200)
        self.post_image_label.setMinimumHeight(200)
        self.post_image_label.setScaledContents(True)
        self.post_image_label.setAlignment(Qt.AlignCenter)
        self.post_image_label.setStyleSheet("border: 1px solid #666; background-color: #1a1a1a;")
        preview_layout.addWidget(self.post_image_label)
        
        # Post details text with clickable links
        self.post_preview = QTextBrowser()
        self.post_preview.setOpenExternalLinks(True)
        self.post_preview.setOpenLinks(True)
        self.post_preview.setPlaceholderText("Post details will\nappear here...")
        self.post_preview.setStyleSheet("QTextBrowser { background: #1a1a1a; border: 1px solid #333; }")
        preview_layout.addWidget(self.post_preview)
        
        self.log_preview_splitter.addWidget(preview_widget)
        
        # Set initial sizes (75% log, 25% preview)
        self.log_preview_splitter.setSizes([750, 250])
        self.log_preview_splitter.setStretchFactor(0, 3)
        self.log_preview_splitter.setStretchFactor(1, 1)
        
        log_main_layout.addWidget(self.log_preview_splitter)
        log_group.setLayout(log_main_layout)
        
        # Add log section to vertical splitter
        self.vertical_splitter.addWidget(log_group)
        
        # Set initial sizes for vertical splitter (47% settings, 53% log)
        self.vertical_splitter.setSizes([335, 375])
        
        # Add vertical splitter to main layout
        main_layout.addWidget(self.vertical_splitter)
        
        # Connect splitters to save positions when changed
        self.top_splitter.splitterMoved.connect(self.save_splitter_positions)
        self.vertical_splitter.splitterMoved.connect(self.save_splitter_positions)
        self.log_preview_splitter.splitterMoved.connect(self.save_splitter_positions)
        
        # Restore splitter positions from config
        self.restore_splitter_positions()
    
    def save_splitter_positions(self):
        """Save splitter positions to config"""
        if "ui_state" not in self.config:
            self.config["ui_state"] = {}
        
        # Save top (horizontal) splitter position
        self.config["ui_state"]["top_splitter_sizes"] = self.top_splitter.sizes()
        
        # Save vertical splitter position
        self.config["ui_state"]["vertical_splitter_sizes"] = self.vertical_splitter.sizes()
        
        # Save log/preview splitter position
        self.config["ui_state"]["log_preview_splitter_sizes"] = self.log_preview_splitter.sizes()
        
        self.save_config()
    
    def restore_splitter_positions(self):
        """Restore splitter positions from config"""
        ui_state = self.config.get("ui_state", {})
        
        # Restore top (horizontal) splitter
        if "top_splitter_sizes" in ui_state:
            sizes = ui_state["top_splitter_sizes"]
            if isinstance(sizes, list) and len(sizes) == 2:
                self.top_splitter.setSizes(sizes)
        
        # Restore vertical splitter
        if "vertical_splitter_sizes" in ui_state:
            sizes = ui_state["vertical_splitter_sizes"]
            if isinstance(sizes, list) and len(sizes) == 2:
                self.vertical_splitter.setSizes(sizes)
        
        # Restore log/preview splitter
        if "log_preview_splitter_sizes" in ui_state:
            sizes = ui_state["log_preview_splitter_sizes"]
            if isinstance(sizes, list) and len(sizes) == 2:
                self.log_preview_splitter.setSizes(sizes)
    
    def get_midnight_theme(self):
        """Midnight theme - dark with purple accents"""
        return """
            QMainWindow {
                background-color: #0d0d0d;
            }
            QGroupBox {
                font-weight: bold;
                border: 2px solid #6b46c1;
                border-radius: 5px;
                margin-top: 10px;
                padding-top: 10px;
                background-color: #1a1a1a;
                color: #e0e0e0;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px 0 5px;
                color: #a78bfa;
            }
            QLineEdit, QTextEdit, QSpinBox, QComboBox, QPlainTextEdit, QDateEdit {
                border: 1px solid #4a4a4a;
                border-radius: 3px;
                padding: 5px;
                background-color: #2a2a2a;
                color: #e0e0e0;
            }
            QLineEdit:focus, QTextEdit:focus, QSpinBox:focus, QComboBox:focus, QDateEdit:focus {
                border: 2px solid #8b5cf6;
            }
            QLineEdit:disabled, QTextEdit:disabled, QSpinBox:disabled, QComboBox:disabled, 
            QDateEdit:disabled, QPlainTextEdit:disabled {
                background-color: #1a1a1a;
                color: #555555;
                border: 1px solid #333333;
            }
            QPushButton {
                background-color: #7c3aed;
                color: white;
                border: none;
                border-radius: 3px;
                padding: 6px 12px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #6d28d9;
            }
            QPushButton:pressed {
                background-color: #5b21b6;
            }
            QPushButton:disabled {
                background-color: #4a4a4a;
                color: #808080;
            }
            QLabel {
                color: #d0d0d0;
            }
            QLabel:disabled {
                color: #666666;
            }
            QCheckBox {
                color: #e0e0e0;
                font-weight: 500;
            }
            QCheckBox:disabled {
                color: #555555;
            }
            QRadioButton:disabled {
                color: #555555;
            }
            QCheckBox::indicator {
                width: 18px;
                height: 18px;
                border: 2px solid #6b46c1;
                border-radius: 3px;
                background-color: #2a2a2a;
            }
            QCheckBox::indicator:checked {
                background-color: #7c3aed;
                border-color: #7c3aed;
            }
            QCheckBox::indicator:disabled {
                background-color: #1a1a1a;
                border-color: #333333;
            }
            QRadioButton {
                color: #e0e0e0;
            }
            QRadioButton::indicator {
                width: 16px;
                height: 16px;
                border: 2px solid #6b46c1;
                border-radius: 8px;
                background-color: #2a2a2a;
            }
            QRadioButton::indicator:checked {
                background-color: #7c3aed;
                border-color: #7c3aed;
            }
            QRadioButton::indicator:disabled {
                background-color: #1a1a1a;
                border-color: #333333;
            }
            QSpinBox::up-button, QSpinBox::down-button, QDateEdit::up-button, QDateEdit::down-button {
                background-color: #6b46c1;
                border: none;
                width: 16px;
            }
            QSpinBox::up-button:hover, QSpinBox::down-button:hover,
            QDateEdit::up-button:hover, QDateEdit::down-button:hover {
                background-color: #7c3aed;
            }
            QSpinBox::up-arrow, QDateEdit::up-arrow {
                image: none;
                border: none;
                width: 0px;
                height: 0px;
                border-left: 5px solid transparent;
                border-right: 5px solid transparent;
                border-bottom: 6px solid white;
                margin: 2px;
            }
            QSpinBox::down-arrow, QDateEdit::down-arrow {
                image: none;
                border: none;
                width: 0px;
                height: 0px;
                border-left: 5px solid transparent;
                border-right: 5px solid transparent;
                border-top: 6px solid white;
                margin: 2px;
            }
            QComboBox::drop-down {
                border-left: 1px solid #6b46c1;
                background-color: #6b46c1;
                width: 20px;
            }
            QComboBox::down-arrow {
                image: none;
                border: none;
                width: 0px;
                height: 0px;
                border-left: 5px solid transparent;
                border-right: 5px solid transparent;
                border-top: 6px solid white;
                margin: 4px;
            }
            QComboBox QAbstractItemView {
                background-color: #2a2a2a;
                color: #e0e0e0;
                selection-background-color: #7c3aed;
                border: 1px solid #6b46c1;
            }
            QMessageBox {
                background-color: white;
            }
            QMessageBox QLabel {
                color: black;
                background-color: white;
            }
            QMessageBox QPushButton {
                background-color: #7c3aed;
                color: white;
                min-width: 80px;
            }
        """
    
    def get_light_theme(self):
        """Light theme - clean and bright"""
        return """
            QMainWindow {
                background-color: #f5f5f5;
            }
            QGroupBox {
                font-weight: bold;
                border: 2px solid #d0d0d0;
                border-radius: 5px;
                margin-top: 10px;
                padding-top: 10px;
                background-color: white;
                color: #2c3e50;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px 0 5px;
                color: #5a67d8;
            }
            QLineEdit, QTextEdit, QSpinBox, QComboBox, QPlainTextEdit, QDateEdit {
                border: 1px solid #cbd5e0;
                border-radius: 3px;
                padding: 5px;
                background-color: white;
                color: #2d3748;
            }
            QLineEdit:focus, QTextEdit:focus, QSpinBox:focus, QComboBox:focus, QDateEdit:focus {
                border: 2px solid #5a67d8;
            }
            QPushButton {
                background-color: #5a67d8;
                color: white;
                border: none;
                border-radius: 3px;
                padding: 6px 12px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #4c51bf;
            }
            QPushButton:pressed {
                background-color: #434190;
            }
            QPushButton:disabled {
                background-color: #cbd5e0;
                color: #a0aec0;
            }
            QLabel {
                color: #2c3e50;
            }
            QCheckBox {
                color: #1a202c;
                font-weight: 500;
            }
            QCheckBox::indicator {
                width: 18px;
                height: 18px;
                border: 2px solid #5a67d8;
                border-radius: 3px;
                background-color: white;
            }
            QCheckBox::indicator:checked {
                background-color: #5a67d8;
                border-color: #5a67d8;
            }
            QRadioButton {
                color: #1a202c;
            }
            QRadioButton::indicator {
                width: 16px;
                height: 16px;
                border: 2px solid #5a67d8;
                border-radius: 8px;
                background-color: white;
            }
            QRadioButton::indicator:checked {
                background-color: #5a67d8;
                border-color: #5a67d8;
            }
            QSpinBox::up-button, QSpinBox::down-button, QDateEdit::up-button, QDateEdit::down-button {
                background-color: #5a67d8;
                border: none;
                width: 16px;
            }
            QSpinBox::up-button:hover, QSpinBox::down-button:hover,
            QDateEdit::up-button:hover, QDateEdit::down-button:hover {
                background-color: #4c51bf;
            }
            QSpinBox::up-arrow, QDateEdit::up-arrow {
                width: 0px;
                height: 0px;
                border-left: 5px solid transparent;
                border-right: 5px solid transparent;
                border-bottom: 6px solid white;
            }
            QSpinBox::down-arrow, QDateEdit::down-arrow {
                width: 0px;
                height: 0px;
                border-left: 5px solid transparent;
                border-right: 5px solid transparent;
                border-top: 6px solid white;
            }
            QComboBox::drop-down {
                border-left: 1px solid #5a67d8;
                background-color: #5a67d8;
                width: 20px;
            }
            QComboBox::down-arrow {
                width: 0px;
                height: 0px;
                border-left: 5px solid transparent;
                border-right: 5px solid transparent;
                border-top: 6px solid white;
            }
            QComboBox QAbstractItemView {
                background-color: white;
                color: #2d3748;
                selection-background-color: #5a67d8;
                border: 1px solid #5a67d8;
            }
            QMessageBox {
                background-color: white;
            }
            QMessageBox QLabel {
                color: black;
                background-color: white;
            }
            QMessageBox QPushButton {
                background-color: #5a67d8;
                color: white;
                min-width: 80px;
            }
        """
    
    def get_dark_blue_theme(self):
        """Dark blue theme - ocean depths"""
        return """
            QMainWindow { background-color: #0a1929; }
            QGroupBox {
                font-weight: bold; border: 2px solid #1e3a5f; border-radius: 5px;
                margin-top: 10px; padding-top: 10px; background-color: #132f4c; color: #b2d4f5;
            }
            QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 5px; color: #66b2ff; }
            QLineEdit, QTextEdit, QSpinBox, QComboBox, QPlainTextEdit, QDateEdit {
                border: 1px solid #1e3a5f; border-radius: 3px; padding: 5px;
                background-color: #1a2938; color: #e0e0e0;
            }
            QLineEdit:focus, QTextEdit:focus, QSpinBox:focus, QComboBox:focus, QDateEdit:focus { border: 2px solid #3399ff; }
            QPushButton {
                background-color: #0066cc; color: white; border: none; border-radius: 3px;
                padding: 6px 12px; font-weight: bold;
            }
            QPushButton:hover { background-color: #0052a3; }
            QPushButton:pressed { background-color: #003d7a; }
            QPushButton:disabled { background-color: #1e3a5f; color: #5a7a9a; }
            QLabel { color: #b2d4f5; }
            QCheckBox { color: #c8e1f8; font-weight: 500; }
            QCheckBox::indicator { width: 18px; height: 18px; border: 2px solid #1e3a5f; border-radius: 3px; background-color: #1a2938; }
            QCheckBox::indicator:checked { background-color: #0066cc; border-color: #0066cc; }
            QRadioButton { color: #c8e1f8; }
            QRadioButton::indicator { width: 16px; height: 16px; border: 2px solid #1e3a5f; border-radius: 8px; background-color: #1a2938; }
            QRadioButton::indicator:checked { background-color: #0066cc; border-color: #0066cc; }
            QSpinBox::up-button, QSpinBox::down-button, QDateEdit::up-button, QDateEdit::down-button { background-color: #1e3a5f; border: none; width: 16px; }
            QSpinBox::up-button:hover, QSpinBox::down-button:hover, QDateEdit::up-button:hover, QDateEdit::down-button:hover { background-color: #0066cc; }
            QSpinBox::up-arrow, QDateEdit::up-arrow { width: 0; height: 0; border-left: 5px solid transparent; border-right: 5px solid transparent; border-bottom: 6px solid white; }
            QSpinBox::down-arrow, QDateEdit::down-arrow { width: 0; height: 0; border-left: 5px solid transparent; border-right: 5px solid transparent; border-top: 6px solid white; }
            QComboBox::drop-down { border-left: 1px solid #1e3a5f; background-color: #1e3a5f; width: 20px; }
            QComboBox::down-arrow { width: 0; height: 0; border-left: 5px solid transparent; border-right: 5px solid transparent; border-top: 6px solid white; }
            QComboBox QAbstractItemView { background-color: #1a2938; color: #e0e0e0; selection-background-color: #0066cc; border: 1px solid #1e3a5f; }
            QMessageBox { background-color: white; }
            QMessageBox QLabel { color: black; background-color: white; }
            QMessageBox QPushButton { background-color: #0066cc; color: white; min-width: 80px; }
        """
    
    def get_vampire_theme(self):
        """Vampire theme - dark red gothic"""
        return """
            QMainWindow { background-color: #0d0404; }
            QGroupBox {
                font-weight: bold; border: 2px solid #5c1a1a; border-radius: 5px;
                margin-top: 10px; padding-top: 10px; background-color: #1a0808; color: #f5d5d5;
            }
            QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 5px; color: #ff6b6b; }
            QLineEdit, QTextEdit, QSpinBox, QComboBox, QPlainTextEdit, QDateEdit {
                border: 1px solid #4a1515; border-radius: 3px; padding: 5px;
                background-color: #2a0f0f; color: #e8d0d0;
            }
            QLineEdit:focus, QTextEdit:focus, QSpinBox:focus, QComboBox:focus, QDateEdit:focus { border: 2px solid #c92a2a; }
            QPushButton {
                background-color: #a61e1e; color: white; border: none; border-radius: 3px;
                padding: 6px 12px; font-weight: bold;
            }
            QPushButton:hover { background-color: #8b1818; }
            QPushButton:pressed { background-color: #6e1212; }
            QPushButton:disabled { background-color: #3a1010; color: #6a4a4a; }
            QLabel { color: #e8d0d0; }
            QCheckBox { color: #f0d8d8; font-weight: 500; }
            QCheckBox::indicator { width: 18px; height: 18px; border: 2px solid #5c1a1a; border-radius: 3px; background-color: #2a0f0f; }
            QCheckBox::indicator:checked { background-color: #a61e1e; border-color: #a61e1e; }
            QRadioButton { color: #f0d8d8; }
            QRadioButton::indicator { width: 16px; height: 16px; border: 2px solid #5c1a1a; border-radius: 8px; background-color: #2a0f0f; }
            QRadioButton::indicator:checked { background-color: #a61e1e; border-color: #a61e1e; }
            QSpinBox::up-button, QSpinBox::down-button, QDateEdit::up-button, QDateEdit::down-button { background-color: #5c1a1a; border: none; width: 16px; }
            QSpinBox::up-button:hover, QSpinBox::down-button:hover, QDateEdit::up-button:hover, QDateEdit::down-button:hover { background-color: #a61e1e; }
            QSpinBox::up-arrow, QDateEdit::up-arrow { width: 0; height: 0; border-left: 5px solid transparent; border-right: 5px solid transparent; border-bottom: 6px solid white; }
            QSpinBox::down-arrow, QDateEdit::down-arrow { width: 0; height: 0; border-left: 5px solid transparent; border-right: 5px solid transparent; border-top: 6px solid white; }
            QComboBox::drop-down { border-left: 1px solid #5c1a1a; background-color: #5c1a1a; width: 20px; }
            QComboBox::down-arrow { width: 0; height: 0; border-left: 5px solid transparent; border-right: 5px solid transparent; border-top: 6px solid white; }
            QComboBox QAbstractItemView { background-color: #2a0f0f; color: #e8d0d0; selection-background-color: #a61e1e; border: 1px solid #5c1a1a; }
            QMessageBox { background-color: white; }
            QMessageBox QLabel { color: black; background-color: white; }
            QMessageBox QPushButton { background-color: #a61e1e; color: white; min-width: 80px; }
        """
    
    def apply_theme(self, theme_name):
        """Apply the selected theme"""
        if theme_name in self.themes:
            self.setStyleSheet(self.themes[theme_name])
            self.current_theme = theme_name
            self.update_setting("theme", None, theme_name)  # Special case for top-level setting
            
            # Update GitHub logo with theme accent color
            theme_colors = {
                "midnight": "#a78bfa",     # Purple accent
                "light": "#3b82f6",        # Blue accent
                "dark_blue": "#60a5fa",    # Light blue accent
                "vampire": "#f87171"       # Red accent
            }
            if hasattr(self, 'github_widget'):
                self.update_github_logo(theme_colors.get(theme_name, "#a78bfa"))
    
    def cycle_theme(self):
        """Cycle through available themes"""
        theme_list = list(self.themes.keys())
        current_index = theme_list.index(self.current_theme)
        next_index = (current_index + 1) % len(theme_list)
        next_theme = theme_list[next_index]
        
        self.apply_theme(next_theme)
        
        theme_names = {
            "midnight": "Midnight",
            "light": "Light",
            "dark_blue": "Dark Blue",
            "vampire": "Vampire"
        }
        self.thread_safe_log(f"Theme changed to: {theme_names[next_theme]}")
    
    def apply_stylesheet(self):
        """Apply modern stylesheet (deprecated - use apply_theme instead)"""
        self.apply_theme(self.current_theme)
    
    def open_github(self):
        """Open GitHub repository in browser"""
        import webbrowser
        webbrowser.open("https://github.com/jonesckevin/IG-Like-Bot")
    
    def update_github_logo(self, color):
        """Update GitHub logo with theme accent color"""
        github_svg = f'''<?xml version="1.0" encoding="UTF-8"?>
        <svg width="32" height="32" viewBox="0 0 16 16" fill="{color}" xmlns="http://www.w3.org/2000/svg">
            <path d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0 1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0016 8c0-4.42-3.58-8-8-8z"/>
        </svg>
        '''
        self.github_widget.load(QByteArray(github_svg.encode()))
    
    @staticmethod
    def create_default_toml_config():
        """Create a default TOML configuration with all available settings"""
        return {
            "theme": "midnight",
            "logging": {
                "enabled": False,
                "log_file": "bot_activity.log",
                "max_size_mb": 10
            },
            "accounts": {},
            "settings": {
                "target_users": [],
                "interval": 30,
                "posts_count": 3,
                "like_posts": True,
                "comment_posts": False,
                "comment_text": "Nice post! 👍|Great content! 🔥|Love this! ❤️",
                "save_account": True,
                "from_date": "30_days_ago",  # Will be computed
                "to_date": "current",
                "use_current_time": True,
                "posts_to_check": 10,
                "selection_order": "newest"  # newest, oldest, random
            },
            "ui_state": {
                "window_width": 1000,
                "window_height": 750,
                "last_username": ""
            }
        }
    
    def load_config(self):
        """Load configuration from TOML file"""
        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, 'rb') as f:
                    config = tomllib.load(f)
                    
                # Merge with defaults to ensure all sections exist
                default_config = self.create_default_toml_config()
                if "logging" not in config:
                    config["logging"] = default_config["logging"]
                    
                return config
            except Exception as e:
                print(f"Error loading config: {e}")
                return self.create_default_toml_config()
        else:
            # Create default config if file doesn't exist
            default_config = self.create_default_toml_config()
            self.save_config_data(default_config)
            return default_config
    
    def save_config(self):
        """Save current configuration to TOML file"""
        self.save_config_data(self.config)
    
    def save_config_data(self, config_data):
        """Save configuration data to TOML file"""
        try:
            with open(self.config_file, 'wb') as f:
                tomli_w.dump(config_data, f)
        except Exception as e:
            if hasattr(self, 'thread_safe_log'):
                self.thread_safe_log(f"Error saving config: {e}")
            else:
                print(f"Error saving config: {e}")
    
    def update_setting(self, category, key, value):
        """Update a single setting and save to TOML immediately"""
        if key is None:
            # Top-level setting (like theme)
            self.config[category] = value
        else:
            # Nested setting
            if category not in self.config:
                self.config[category] = {}
            self.config[category][key] = value
        self.save_config()
    
    def load_saved_settings(self):
        """Load saved settings into GUI"""
        # Update account combo
        accounts = list(self.config.get("accounts", {}).keys())
        self.account_combo.clear()
        self.account_combo.addItems(accounts)
        
        # Load last used settings
        settings = self.config.get("settings", {})
        if settings:
            if "target_users" in settings:
                # Block signals to prevent auto-save during load
                self.target_users_text.blockSignals(True)
                self.target_users_text.setText("\n".join(settings["target_users"]))
                self.target_users_text.blockSignals(False)
            if "interval" in settings:
                self.interval_spin.setValue(settings["interval"])
            if "posts_count" in settings:
                self.posts_count_spin.setValue(settings["posts_count"])
            if "like_posts" in settings:
                self.like_posts_check.setChecked(settings["like_posts"])
            if "comment_posts" in settings:
                self.comment_posts_check.setChecked(settings["comment_posts"])
            if "comment_text" in settings:
                # Block signals to prevent auto-save during load
                self.comment_text.blockSignals(True)
                self.comment_text.setText(settings["comment_text"])
                self.comment_text.blockSignals(False)
            if "use_current_time" in settings:
                self.use_current_time.setChecked(settings["use_current_time"])
            if "posts_to_check" in settings:
                self.posts_to_check_spin.setValue(settings["posts_to_check"])
            
            # Load date settings
            if "from_date" in settings:
                self.from_date.blockSignals(True)
                self.from_date.setDate(QDate.fromString(settings["from_date"], "yyyy-MM-dd"))
                self.from_date.blockSignals(False)
            if "to_date" in settings:
                self.to_date.blockSignals(True)
                self.to_date.setDate(QDate.fromString(settings["to_date"], "yyyy-MM-dd"))
                self.to_date.blockSignals(False)
            
            # Load selection order
            if "selection_order" in settings:
                # Block signals to prevent auto-save during load
                self.newest_radio.blockSignals(True)
                self.oldest_radio.blockSignals(True)
                self.random_radio.blockSignals(True)
                
                order = settings["selection_order"]
                if order == "newest":
                    self.newest_radio.setChecked(True)
                elif order == "oldest":
                    self.oldest_radio.setChecked(True)
                elif order == "random":
                    self.random_radio.setChecked(True)
                
                self.newest_radio.blockSignals(False)
                self.oldest_radio.blockSignals(False)
                self.random_radio.blockSignals(False)
        
        # Load logging settings
        logging_config = self.config.get("logging", {})
        if logging_config.get("enabled", False):
            self.log_to_file_checkbox.setChecked(True)
        
        self.toggle_comment_settings()
    
    def connect_auto_save_signals(self):
        """Connect UI elements to auto-save their values when changed"""
        # Settings auto-save
        self.interval_spin.valueChanged.connect(
            lambda v: self.update_setting("settings", "interval", v)
        )
        self.posts_count_spin.valueChanged.connect(
            lambda v: self.update_setting("settings", "posts_count", v)
        )
        self.like_posts_check.stateChanged.connect(
            lambda: self.update_setting("settings", "like_posts", self.like_posts_check.isChecked())
        )
        self.comment_posts_check.stateChanged.connect(
            lambda: self.update_setting("settings", "comment_posts", self.comment_posts_check.isChecked())
        )
        self.save_account_check.stateChanged.connect(
            lambda: self.update_setting("settings", "save_account", self.save_account_check.isChecked())
        )
        self.use_current_time.stateChanged.connect(
            lambda: self.update_setting("settings", "use_current_time", self.use_current_time.isChecked())
        )
        self.posts_to_check_spin.valueChanged.connect(
            lambda v: self.update_setting("settings", "posts_to_check", v)
        )
        
        # Radio button auto-save for selection order
        self.newest_radio.toggled.connect(lambda checked: self.save_selection_order() if checked else None)
        self.oldest_radio.toggled.connect(lambda checked: self.save_selection_order() if checked else None)
        self.random_radio.toggled.connect(lambda checked: self.save_selection_order() if checked else None)
        
        # Date auto-save
        self.from_date.dateChanged.connect(self.save_from_date)
        self.to_date.dateChanged.connect(self.save_to_date)
        
        # Text area auto-save
        self.target_users_text.textChanged.connect(self.save_target_users)
        self.comment_text.textChanged.connect(self.save_comment_text)
    
    def save_from_date(self):
        """Save from date to config when changed"""
        date_str = self.from_date.date().toString("yyyy-MM-dd")
        self.update_setting("settings", "from_date", date_str)
    
    def save_to_date(self):
        """Save to date to config when changed"""
        date_str = self.to_date.date().toString("yyyy-MM-dd")
        self.update_setting("settings", "to_date", date_str)
    
    def save_target_users(self):
        """Save target users to config when text is changed"""
        text = self.target_users_text.toPlainText()
        users = [line.strip() for line in text.split('\n') if line.strip()]
        self.update_setting("settings", "target_users", users)
    
    def save_comment_text(self):
        """Save comment text to config when text is changed"""
        text = self.comment_text.toPlainText()
        self.update_setting("settings", "comment_text", text)
    
    def save_selection_order(self):
        """Save selection order (newest/oldest/random) to config when changed"""
        if self.newest_radio.isChecked():
            order = "newest"
        elif self.oldest_radio.isChecked():
            order = "oldest"
        else:
            order = "random"
        self.update_setting("settings", "selection_order", order)
    
    def auto_login_on_startup(self):
        """Auto-login on startup if credentials exist"""
        # Get last logged in username
        ui_state = self.config.get("ui_state", {})
        last_username = ui_state.get("last_username", "")
        
        # Try to find an account with saved credentials
        if last_username and last_username in self.config.get("accounts", {}):
            account = self.config["accounts"][last_username]
            password = account.get("password", "")
            
            if password:
                # Set the account in dropdown
                index = self.account_combo.findText(last_username)
                if index >= 0:
                    self.account_combo.setCurrentIndex(index)
                # The on_account_selected will trigger auto-login
                self.thread_safe_log(f"🔄 Auto-login with last used account: {last_username}")
        else:
            # No last username, try to auto-login with first account that has password
            accounts = self.config.get("accounts", {})
            for username, account in accounts.items():
                password = account.get("password", "")
                if password:
                    index = self.account_combo.findText(username)
                    if index >= 0:
                        self.account_combo.setCurrentIndex(index)
                    self.thread_safe_log(f"🔄 Auto-login with saved account: {username}")
                    break
    
    def on_account_selected(self, account_name):
        """Handle account selection from combo box and auto-login with saved credentials"""
        if account_name and account_name in self.config["accounts"]:
            account = self.config["accounts"][account_name]
            username = account["username"]
            self.username_entry.setText(username)
            password = account.get("password", "")
            self.password_entry.setText(password)
            
            # Auto-login if we have saved password
            if password:
                self.thread_safe_log(f"Saved credentials found for {username}, logging in...")
                self.login_btn.setEnabled(False)
                self.login_btn.setText("Logging in...")
                
                def auto_login_thread():
                    if self.bot.login(username, password):
                        self.log_signals.login_success.emit(username)
                    else:
                        self.log_signals.login_failed.emit()
                
                threading.Thread(target=auto_login_thread, daemon=True).start()
            else:
                # No password saved, user needs to enter it
                self.thread_safe_log(f"Account {username} selected. Please enter password and login.")
    
    def delete_account(self):
        """Delete selected account from saved accounts"""
        account_name = self.account_combo.currentText()
        if account_name and account_name in self.config["accounts"]:
            reply = QMessageBox.question(self, "Confirm Delete", 
                                        f"Delete account '{account_name}'?",
                                        QMessageBox.Yes | QMessageBox.No)
            if reply == QMessageBox.Yes:
                # Delete from config
                del self.config["accounts"][account_name]
                self.save_config()
                
                # Delete associated session file
                script_dir = os.path.dirname(os.path.abspath(__file__))
                sessions_dir = os.path.join(os.path.dirname(script_dir), "sessions")
                session_file = os.path.join(sessions_dir, f"{account_name}.toml")
                if os.path.exists(session_file):
                    try:
                        os.remove(session_file)
                        self.thread_safe_log(f"Deleted session file for: {account_name}")
                    except Exception as e:
                        self.thread_safe_log(f"Warning: Could not delete session file: {e}")
                
                self.load_saved_settings()
                self.thread_safe_log(f"Deleted account: {account_name}")
    
    def toggle_comment_settings(self):
        """Enable/disable comment text based on checkbox"""
        enabled = self.comment_posts_check.isChecked()
        self.comment_text.setEnabled(enabled)
        # Auto-save comment posts setting
        if hasattr(self, 'config'):  # Check if config is initialized
            self.update_setting("settings", "comment_posts", enabled)
    
    def toggle_to_date(self):
        """Enable/disable To Date based on 'Use current time' checkbox"""
        use_current = self.use_current_time.isChecked()
        self.to_date.setEnabled(not use_current)
        # Only update to current date if the checkbox was just checked
        # This preserves the user's selected date when unchecking
    
    def thread_safe_challenge(self, challenge_type="email"):
        """Thread-safe challenge callback"""
        self.log_signals.challenge_required.emit(challenge_type)
        # Wait for user input (this will block the thread until dialog is closed)
        import time
        timeout = 120  # 2 minutes timeout
        elapsed = 0
        while self.challenge_code is None and elapsed < timeout:
            time.sleep(0.5)
            elapsed += 0.5
        
        code = self.challenge_code
        self.challenge_code = None  # Reset
        return code
    
    def show_challenge_dialog(self, challenge_type):
        """Show challenge dialog (runs on main thread)"""
        dialog = ChallengeDialog(challenge_type, self)
        if dialog.exec_() == QDialog.Accepted:
            self.challenge_code = dialog.get_code()
            self.thread_safe_log(f"Verification code entered: {self.challenge_code[:2]}***")
        else:
            self.challenge_code = None
            self.thread_safe_log("Verification cancelled by user")
    
    def login(self):
        """Login to Instagram"""
        from datetime import datetime
        
        username = self.username_entry.text().strip()
        password = self.password_entry.text().strip()
        
        if not username or not password:
            QMessageBox.critical(self, "Error", "Please enter username and password")
            return
        
        # Disable login button during login
        self.login_btn.setEnabled(False)
        self.login_btn.setText("Logging in...")
        
        def login_thread():
            if self.bot.login(username, password):
                # Save account if checkbox is checked
                if self.save_account_check.isChecked():
                    if "accounts" not in self.config:
                        self.config["accounts"] = {}
                    
                    # Check if account already exists
                    if username not in self.config["accounts"]:
                        # New account - set created_date
                        self.config["accounts"][username] = {
                            "username": username,
                            "password": password,
                            "created_date": datetime.now().isoformat()
                        }
                    else:
                        # Existing account - update password and last_modified_date
                        self.config["accounts"][username]["password"] = password
                    
                    # Always update last_modified_date on login
                    self.config["accounts"][username]["last_modified_date"] = datetime.now().isoformat()
                    
                    self.save_config()
                    # Signal to update accounts dropdown
                    self.log_signals.update_accounts.emit()
                
                # Emit success signal to update UI on main thread
                self.log_signals.login_success.emit(username)
            else:
                # Emit failed signal to update UI on main thread
                self.log_signals.login_failed.emit()
        
        threading.Thread(target=login_thread, daemon=True).start()
    
    def on_login_success(self, username):
        """Handle successful login (called on main thread)"""
        self.status_label.setText(f"Status: Logged in as {username}")
        self.status_label.setStyleSheet("color: #27ae60; font-weight: bold;")
        self.activate_btn.setEnabled(True)
        self.login_btn.setEnabled(True)
        self.login_btn.setText("🔐 Login")
        self.thread_safe_log(f"✓ Successfully logged in as {username}")
        self.thread_safe_log(f"✓ Credentials saved for auto-login on next startup")
    
    def on_login_failed(self):
        """Handle failed login (called on main thread)"""
        self.status_label.setText("Status: Login failed")
        self.status_label.setStyleSheet("color: #e74c3c; font-weight: bold;")
        self.login_btn.setEnabled(True)
        self.login_btn.setText("🔐 Login")
    
    def update_account_dropdown(self):
        """Update account dropdown with saved accounts (called on main thread)"""
        accounts = list(self.config.get("accounts", {}).keys())
        current_text = self.account_combo.currentText()
        self.account_combo.clear()
        self.account_combo.addItems(accounts)
        # Try to restore selection
        index = self.account_combo.findText(current_text)
        if index >= 0:
            self.account_combo.setCurrentIndex(index)
    
    def activate_bot(self):
        """Activate the bot"""
        # Get target users
        target_users_input = self.target_users_text.toPlainText().strip()
        target_users = [user.strip() for user in target_users_input.split("\n") if user.strip()]
        
        if not target_users:
            QMessageBox.critical(self, "Error", "Please enter at least one target user")
            return
        
        if not self.bot.current_username:
            QMessageBox.critical(self, "Error", "Please login first")
            return
        
        # Get date range settings
        from_date = self.from_date.date().toPyDate()
        to_date = self.to_date.date().toPyDate() if not self.use_current_time.isChecked() else None
        
        # Get post selection settings
        posts_to_check = self.posts_to_check_spin.value()
        
        # Get selection order
        if self.newest_radio.isChecked():
            selection_order = "newest"
        elif self.oldest_radio.isChecked():
            selection_order = "oldest"
        else:
            selection_order = "random"
        
        # Save current settings
        self.config["settings"] = {
            "target_users": target_users,
            "interval": self.interval_spin.value(),
            "posts_count": self.posts_count_spin.value(),
            "like_posts": self.like_posts_check.isChecked(),
            "comment_posts": self.comment_posts_check.isChecked(),
            "comment_text": self.comment_text.toPlainText().strip(),
            "from_date": from_date.isoformat(),
            "to_date": to_date.isoformat() if to_date else "current",
            "use_current_time": self.use_current_time.isChecked(),
            "posts_to_check": posts_to_check,
            "selection_order": selection_order
        }
        self.save_config()
        
        # Get settings
        interval = self.interval_spin.value()
        posts_count = self.posts_count_spin.value()
        like_posts = self.like_posts_check.isChecked()
        comment_posts = self.comment_posts_check.isChecked()
        comment_text = self.comment_text.toPlainText().strip() if comment_posts else None
        
        # Update UI
        self.activate_btn.setEnabled(False)   # Greyed while active
        self.deactivate_btn.setEnabled(True)  # Active during run
        self.login_btn.setEnabled(False)
        
        # Disable and grey out all settings
        for widget in self.settings_widgets:
            widget.setEnabled(False)
        
        # Start bot in separate thread
        self.bot_thread = threading.Thread(
            target=self.bot.run_automation,
            args=(target_users, interval, like_posts, comment_posts, comment_text, posts_count, 
                    from_date, to_date, posts_to_check, selection_order),
            daemon=True
        )
        self.bot_thread.start()
    
    def deactivate_bot(self):
        """Deactivate the bot"""
        self.bot.stop_automation()
        
        # Update UI
        self.activate_btn.setEnabled(True)    # Re-enable when stopped
        self.deactivate_btn.setEnabled(False) # Grey while inactive
        self.login_btn.setEnabled(True)
        
        # Re-enable all settings
        for widget in self.settings_widgets:
            widget.setEnabled(True)
        # Re-check comment text enable state
        self.toggle_comment_settings()
    
    def thread_safe_log(self, message):
        """Thread-safe logging"""
        self.log_signals.log_message.emit(message)
    
    def thread_safe_post_update(self, post_info):
        """Thread-safe post preview update"""
        self.log_signals.post_preview_update.emit(post_info)
    
    def update_post_preview(self, post_info):
        """Update the post preview area with image (runs on main thread)"""
        try:
            import json
            post_data = json.loads(post_info)
            
            # Update HTML content
            self.post_preview.setHtml(post_data['html'])
            
            # Download and display image
            image_url = post_data.get('image_url')
            if image_url:
                try:
                    # Download image
                    data = urllib.request.urlopen(image_url, timeout=5).read()
                    pixmap = QPixmap()
                    pixmap.loadFromData(data)
                    
                    # Scale to fit
                    scaled_pixmap = pixmap.scaled(250, 250, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                    self.post_image_label.setPixmap(scaled_pixmap)
                except Exception as e:
                    self.post_image_label.setText(f"Image\nload\nfailed")
                    print(f"Failed to load image: {e}")
            else:
                self.post_image_label.setText("No\nimage\navailable")
        except json.JSONDecodeError:
            # Fallback for old format (plain HTML string)
            self.post_preview.setHtml(post_info)
            self.post_image_label.clear()
    
    def append_log(self, message):
        """Append message to log (must be called from main thread)"""
        # Move cursor to end and insert text
        self.log_text.moveCursor(QTextCursor.End)
        self.log_text.insertPlainText(message + "\n")
        # Scroll to bottom
        scrollbar = self.log_text.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())
        
        # Write to file if logging is enabled
        if self.config.get("logging", {}).get("enabled", False):
            self.write_to_log_file(message)
    
    def write_to_log_file(self, message):
        """Write log message to file with rotation"""
        try:
            import datetime
            script_dir = os.path.dirname(os.path.abspath(__file__))
            log_file = self.config.get("logging", {}).get("log_file", "bot_activity.log")
            log_path = os.path.join(os.path.dirname(script_dir), log_file)
            max_size_mb = self.config.get("logging", {}).get("max_size_mb", 10)
            max_size_bytes = max_size_mb * 1024 * 1024
            
            # Check if file needs rotation
            if os.path.exists(log_path) and os.path.getsize(log_path) > max_size_bytes:
                # Rotate log file
                timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
                backup_path = log_path.replace(".log", f"_{timestamp}.log")
                os.rename(log_path, backup_path)
            
            # Write to log file with timestamp
            timestamp = datetime.datetime.now().strftime("[%Y-%m-%d %H:%M:%S]")
            with open(log_path, "a", encoding="utf-8") as f:
                f.write(f"{timestamp} {message}\n")
        except Exception as e:
            print(f"Failed to write to log file: {e}")
    
    def clear_log(self):
        """Clear the log"""
        self.log_text.clear()
    
    def toggle_file_logging(self, state):
        """Toggle file logging on/off"""
        enabled = state == Qt.Checked
        if "logging" not in self.config:
            self.config["logging"] = {}
        self.config["logging"]["enabled"] = enabled
        self.save_config()
        
        status = "enabled" if enabled else "disabled"
        self.thread_safe_log(f"📝 File logging {status}")
        
        if enabled:
            script_dir = os.path.dirname(os.path.abspath(__file__))
            log_file = self.config.get("logging", {}).get("log_file", "bot_activity.log")
            log_path = os.path.join(os.path.dirname(script_dir), log_file)
            self.thread_safe_log(f"📄 Log file: {log_path}")
    
    def closeEvent(self, event):
        """Handle window close event - save UI state and cleanup"""
        import shutil
        
        # Save window size
        if "ui_state" not in self.config:
            self.config["ui_state"] = {}
        self.config["ui_state"]["window_width"] = self.width()
        self.config["ui_state"]["window_height"] = self.height()
        
        # Save splitter positions
        self.config["ui_state"]["top_splitter_sizes"] = self.top_splitter.sizes()
        self.config["ui_state"]["vertical_splitter_sizes"] = self.vertical_splitter.sizes()
        self.config["ui_state"]["log_preview_splitter_sizes"] = self.log_preview_splitter.sizes()
        
        # Save target users and comment text before closing
        target_users_input = self.target_users_text.toPlainText().strip()
        target_users = [user.strip() for user in target_users_input.split("\n") if user.strip()]
        if target_users:
            self.config["settings"]["target_users"] = target_users
        
        comment_text = self.comment_text.toPlainText().strip()
        if comment_text:
            self.config["settings"]["comment_text"] = comment_text
        
        self.save_config()
        
        # Delete sessions folder when application closes
        script_dir = os.path.dirname(os.path.abspath(__file__))
        sessions_folder = os.path.join(os.path.dirname(script_dir), "sessions")
        
        if os.path.exists(sessions_folder):
            try:
                shutil.rmtree(sessions_folder)
                print(f"✓ Sessions folder deleted: {sessions_folder}")
            except Exception as e:
                print(f"⚠️ Could not delete sessions folder: {e}")
        
        # Delete __pycache__ folders when application closes
        project_root = os.path.dirname(script_dir)
        for root, dirs, files in os.walk(project_root):
            if "__pycache__" in dirs:
                pycache_path = os.path.join(root, "__pycache__")
                try:
                    shutil.rmtree(pycache_path)
                    print(f"✓ __pycache__ deleted: {pycache_path}")
                except Exception as e:
                    print(f"⚠️ Could not delete __pycache__: {e}")
        
        # Accept the close event
        event.accept()
    
    def resizeEvent(self, event):
        """Handle window resize event - save window size immediately"""
        super().resizeEvent(event)
        
        # Save window size to config
        if hasattr(self, 'config') and "ui_state" in self.config:
            self.config["ui_state"]["window_width"] = self.width()
            self.config["ui_state"]["window_height"] = self.height()
            self.save_config()

        
        event.accept()


def main():
    app = QApplication(sys.argv)
    app.setStyle('Fusion')  # Modern look
    window = InstagramBotGUI()
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
