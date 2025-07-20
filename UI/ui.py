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


class ui(QWidget):
    user_asked = Signal(str)

    # Sets up UI
    def __init__(self):
        super().__init__()
        self.ui = Ui_ui()
        self.ui.setupUi(self)

        # Initializes variables
        self.isMuted = False
        self.isDeafened = False
        self.textInput = ""
        self.output = ""
        self.sleep = False

        self.agent_last_response = ""
        self.agent_is_awake = True

        # Connect signals to functions
        self.ui.mute.toggled.connect(self.toggle_mute)
        self.ui.deafen.toggled.connect(self.toggle_deafen)
        self.ui.sleepMode.clicked.connect(self.sleepModel)
        self.ui.enterButton.clicked.connect(self.getTextInput)

        # Connects to update_sleep_button to check and update the text to sleeping/awake every 200ms
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_sleep_button_text)
        self.timer.start(200)
        
    # Toggles mute status
    def toggle_mute(self, checked):
        self.isMuted = checked
        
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
        # Sets ui's textInput as whatever is in the input box
        textBoxText = self.ui.input.toPlainText()
        self.textInput += f"User: {textBoxText}\n"
        self.user_asked.emit(textBoxText)

        #calls the textOutputer function with the textInput as an arg
        self.ui.input.clear()
        #clears the box

        # invoked, self.agent_last_response, self.agent_is_awake = talk_to_agent(textBoxText, self.agent_last_response, self.agent_is_awake)
        # print(self.agent_last_response)


    @Slot(str)
    def textOutputer(self, textInput):
        self.ui.output.setText(textInput)
        print(textInput)
        #prints the textInput to the output box

    def sleepModel(self, clicked):
        if  self.sleep == False:
            self.sleep = True
            return self.sleep
        else:
            self.sleep = False
            return self.sleep
        # is a clicky button that toggles sleep mode

    #constantly checks and updates the text on the sleep button
    def update_sleep_button_text(self):
        if self.sleep:
            self.ui.sleepMode.setText("Wake")
        else:
            self.ui.sleepMode.setText("Sleep")
    
#lowkey so like the variables are here we just have to integrate it into main 
# then we can like write code to stop the listing or muting mic and deafening the sound and shii
#type shiii gurticus

if __name__ == "__main__":
    app = QApplication(sys.argv)
    widget = ui()
    widget.show()
    sys.exit(app.exec())

    
