from PySide6.QtWidgets import QDialog, QLabel, QPushButton, QVBoxLayout, QProgressBar
from PySide6.QtCore import Qt


class LoadingDialog(QDialog):
    """The "Processing" window of a run, with a Cancel button.

    Cancel, Esc and closing the window ask the worker to stop; the window stays until the
    page calls finish(), so another run can't start on top of this one.
    """

    def __init__(self, message, worker, parent=None):
        super().__init__(parent)
        self.worker = worker
        self._finished = False
        self.setWindowTitle("Processing")
        self.setModal(True)
        self.setFixedSize(280, 122)

        layout = QVBoxLayout()
        layout.setContentsMargins(15, 15, 15, 15)
        layout.setSpacing(8)

        self.label = QLabel(message)
        self.label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.label)

        self.progress = QProgressBar()
        self.progress.setRange(0, 0)  # indeterminate
        self.progress.setFixedHeight(20)
        self.progress.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.progress)

        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.setAutoDefault(False)  # Enter doesn't cancel
        self.cancel_button.clicked.connect(self.reject)
        layout.addWidget(self.cancel_button, 0, Qt.AlignCenter)

        self.setLayout(layout)
        worker.saving.connect(self._on_saving)

    def reject(self) -> None:
        """Cancel, Esc or closing the window: stop the run, but keep the window until it has stopped."""
        if self._finished:
            super().reject()
        elif self.cancel_button.isEnabled() and self.worker.cancel():
            self.cancel_button.setEnabled(False)
            self.label.setText("Cancelling...")

    def _on_saving(self) -> None:
        self.cancel_button.setEnabled(False)
        self.label.setText("Saving...")

    def finish(self) -> None:
        """The run has ended: close the window."""
        self.worker.wait()  # its last signal comes just before the thread ends
        self._finished = True
        self.close()
