# This Python file uses the following encoding: utf-8
import sys
from PySide6.QtCore import QTimer, Signal, Slot
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDateEdit,
    QDateTimeEdit,
    QDial,
    QDoubleSpinBox,
    QFontComboBox,
    QLabel,
    QLCDNumber,
    QLineEdit,
    QMainWindow,
    QProgressBar,
    QPushButton,
    QRadioButton,
    QSlider,
    QSpinBox,
    QTimeEdit,
    QVBoxLayout,
    QWidget
)

# Important:
# You need to run the following command to generate the ui_form.py file
#     pyside6-uic form.ui -o ui_form.py, or
#     pyside2-uic form.ui -o ui_form.py
from .ui_form import Ui_ui

import random
from datetime import datetime


class ui(QWidget):
    user_asked = Signal(str, str, bool, str)

    # Sets up the UI
    def __init__(self):
        super().__init__()
        self.ui = Ui_ui()
        self.ui.setupUi(self)

        # Initializes variables
        self.isMuted = False
        self.isDeafened = False
        self.textInput = ""
        self.output = ""

        self.agent_last_response = ""
        self.agent_is_awake = True
        self.agent_in_use = False
        self.instance_id = datetime.now().strftime("%d-%m-%y %H:%M:%S") + " - " + str(random.randint(1000, 9999))

        # Connect signals to functions
        self.ui.mute.toggled.connect(self.toggle_mute)
        self.ui.deafen.toggled.connect(self.toggle_deafen)
        self.ui.sleepMode.clicked.connect(self.sleepModel)
        self.ui.enterButton.clicked.connect(self.getTextInput)

        # Connects to update_sleep_button to check and update the text to sleeping/awake every 200ms
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_sleep_button_text)
        self.timer.start(200)
        
    def set_voice_worker(self, worker, thread):
        self.voice_worker = worker
        self.voice_thread = thread

    # Toggles mute status
    def toggle_mute(self, checked):
        self.isMuted = checked
        self.voice_worker.set_muted(self.isMuted)

        if checked:
            self.ui.mute.setText("Unmute")
        else:
            self.ui.mute.setText("Mute")
        return self.isMuted

    # Toggles deafen status
    def toggle_deafen(self, checked):
        self.isDeafened = checked
        if checked:
            self.ui.deafen.setText("Undeafen")
        else:
            self.ui.deafen.setText("Deafen")
        return self.isDeafened

    def getTextInput(self):
        # Appends whatever is in the input box to ui's textInput
        textBoxText = self.ui.input.toPlainText()
        self.textInput += f"User: {textBoxText}\n"

        if not self.agent_in_use:
            self.agent_in_use = True
            self.user_asked.emit(textBoxText, self.agent_last_response, self.agent_is_awake, self.instance_id)
        
        # Clears the input box
        self.ui.input.clear()

    def display_response(self, textInput):
        self.ui.output.setText(textInput)
        print(textInput)

    @Slot(str)
    def receive_model_response(self, response, is_awake):
        self.agent_in_use = False

        self.agent_is_awake = is_awake

        if response:
            self.agent_last_response = response
            self.display_response(response)

    def handle_transcription(self, text):
        if not self.isMuted:
            self.ui.input.setText(self.ui.input.toPlainText() + text)

    def sleepModel(self, clicked):
        self.agent_is_awake = not self.agent_is_awake
        return self.agent_is_awake

    # Constantly checks if agent is asleep and updates the text on the sleep button
    def update_sleep_button_text(self):
        if self.agent_is_awake:
            self.ui.sleepMode.setText("Sleep")
        else:
            self.ui.sleepMode.setText("Wake")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    widget = ui()
    widget.show()
    sys.exit(app.exec())

    
