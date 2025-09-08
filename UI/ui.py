# This Python file uses the following encoding: utf-8
import sys
import os
import math
import time
import json
from PySide6.QtGui import QPixmap, QPainter, QColor, QBrush, QKeyEvent
from PySide6.QtCore import QTimer, Signal, Slot, Qt, QEvent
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

chat_log_file_path = ".\chat_log.json"


class ui(QWidget):
    user_asked = Signal(str, str, bool, str)

    # Sets up the UI
    def __init__(self, inputList, outputList, parent=None, on_enter=None):
        super().__init__(parent)

        self.ui = Ui_ui()
        self.ui.setupUi(self)
        self.ui.input.installEventFilter(self)
        self.inputList = inputList
        self.outputList = outputList
        self.on_enter = on_enter

        # Initializes variables
        self.isMuted = True
        self.isDeafened = True
        self.textInput = ""
        self.output = ""

        self.agent_last_response = ""
        self.agent_is_awake = True
        self.agent_in_use = False
        self.instance_id = datetime.now().strftime("%d-%m-%y %H:%M:%S") + " - " + str(random.randint(1000, 9999))
        self.sleep = True
        self.backend_text = ""
        self.inputDevice = ""
        self.outputDevice = ""

        self.default_radius = 80
        self.circle_radius = self.default_radius
        self.radius_frequency = 5
        self.max_radius = 150
        self.min_radius = 7

        # Connect signals to functions
        self.ui.mute.clicked.connect(self.toggle_mute)
        self.ui.deafen.clicked.connect(self.toggle_deafen)
        self.ui.sleepMode.clicked.connect(self.sleepModel)
        self.ui.audioInputs.currentIndexChanged.connect(self.on_audio_input_changed)
        self.ui.audioInputs.clear()
        self.ui.audioInputs.addItems(["None"] + inputList)

        # Connects to update_sleep_button to check and update the text to sleeping/awake every 200ms
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_ui_elements)
        self.timer.start(100)

        # Creates a timer to change the circles radius while the agent is talking
        self.radiusTimer = QTimer()
        self.timer.timeout.connect(self.update_radius)
        self.timer.start(10)

        self.set_state("sleeping")

    def set_voice_worker(self, worker, thread):
        self.voice_worker = worker
        self.voice_thread = thread
        self.voice_worker.mic_index = -1
    
    def on_audio_input_changed(self, index):
        self.inputDevice = index - 1
        self.update_mic_index()

    def update_mic_index(self):
        try:
            self.voice_worker.mic_index = self.inputDevice
        except AttributeError:
            pass

    # For the ai circle
    def set_state(self, state):
        self.state = state
        self.update()

    def update_volume(self, volume):
        self.volume = min(max(volume, 0.0), 100.0)

    def update_radius(self):
        voice_thread = self.voice_worker.voice_thread
        if not voice_thread or not voice_thread.is_alive():
            if self.state == "talking":
                print("CHANGED")
                self.set_state("listening")

        if self.state == "talking":
            # print(self.default_radius * (math.sin(time.time()) + 1) / 2)
            self.circle_radius = ((math.sin(time.time() * self.radius_frequency) + 1) * (self.max_radius - self.min_radius) / 2) + self.min_radius
            self.update()
        else:
            self.circle_radius = self.default_radius

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        # Sizes
        w = self.width()
        h = self.height()
        center = self.rect().center()
        base_radius = min(w, h) / 6
        bg_radius = base_radius * 2

        # Draw background circle (light gray)
        painter.setBrush(QColor("#E0E0E0"))
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(center, bg_radius, bg_radius)

        # Draw pulsating red circle (only when talking)
        # if self.state == "talking":
        #     painter.setBrush(QColor(255, 0, 0, 80))  # Transparent red
        #     painter.drawEllipse(center, self.circle_radius, self.circle_radius)

        # Draw central circle based on state
        color_map = {
            "sleeping": "#2E2E2E",  # Dark gray
            "listening": "#0080FF",  # Blue
            "talking": "#FF0000"    # Red
        }

        painter.setBrush(QColor(color_map.get(self.state, "#2E2E2E")))
        painter.drawEllipse(center, int(self.circle_radius), int(self.circle_radius))

    # functions here

    def eventFilter(self, obj, event):
        if obj == self.ui.input and event.type() == QEvent.KeyPress:
            if event.key() in (Qt.Key_Return, Qt.Key_Enter):
                if event.modifiers() != Qt.ShiftModifier:
                    self.getTextInput()  # directly call the function you want
                    return True  # suppress default enter/newline
        return super().eventFilter(obj, event)

    # for toggling mute
    def toggle_mute(self, clicked):
        self.isMuted = not self.isMuted
        self.voice_worker.set_muted(self.isMuted)
        self.update_ui_elements()
        return self.isMuted

    # Toggles deafen status
    def toggle_deafen(self, checked):
        self.isDeafened = not self.isDeafened
        self.voice_worker.set_deafened(self.isDeafened)
        self.update_ui_elements()
        return self.isDeafened
    
    def update_backend_text(self):
        if os.path.exists(chat_log_file_path):
            with open(chat_log_file_path, 'r') as f:
                all_logs = json.load(f)

            self.backend_text = str(all_logs[self.instance_id])
            self.update_ui_elements()

        self.update_ui_elements()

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
        self.update_backend_text()
        print(textInput)

    @Slot(str)
    def receive_model_response(self, response, is_invoked, is_awake):
        self.agent_in_use = False

        if is_invoked:
            self.agent_is_awake = is_awake

            if response:
                self.agent_last_response = response
                self.display_response(response)

                if not self.isDeafened:
                    self.voice_worker.speak_output(response)
                    self.set_state("talking")

    def handle_transcription(self, text):
        if not self.isMuted:
            self.ui.input.setText(self.ui.input.toPlainText() + text)

    def sleepModel(self, clicked):
        if  self.sleep == False:
            self.sleep = True
            self.set_state("sleeping")
            return self.sleep

        else:
            self.sleep = False
            self.set_state("listening")
            return self.sleep

    def set_input_device(self, device_name):
        self.intputDevice = device_name
        print(f"Selected input device: {device_name}")
        return self.intputDevice

    def set_output_device(self, device_name):
        self.outputDevice = device_name
        print(f"Selected output device: {device_name}")
        return self.outputDevice


    #constantly checks and updates stuff on the sleep button
    def update_ui_elements(self):
        if self.ui.showBEBox.isChecked() and self.ui.backendBox.toPlainText() != self.backend_text:
            self.ui.backendBox.setPlainText(self.backend_text)
        elif not self.ui.showBEBox.isChecked():
            self.ui.backendBox.setPlainText("")

        if self.sleep:
            self.ui.sleepMode.setText("Wake")


        else:
            self.ui.sleepMode.setText("Sleep")

            

        if self.isMuted:
            self.ui.mute.setText("Unmute")

        else:
            self.ui.mute.setText("Mute")

        

        if self.isDeafened:
            self.ui.deafen.setText("Undeafen")
        else:
            self.ui.deafen.setText("Deafen")
    



    
#lowkey so like the variables are here we just have to integrate it into main 
# then we can like write code to stop the listing or muting mic and deafening the sound and shii
#type shiii gurticus

if __name__ == "__main__":
    app = QApplication(sys.argv)
    widget = ui(["hi", "bye"], ["1", "2"])
    widget.show()
    sys.exit(app.exec())

    
