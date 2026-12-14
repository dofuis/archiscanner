"""Visual components shared by the desktop screens."""
from PySide6.QtCore import QEasingCurve, Qt, QVariantAnimation
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QGraphicsDropShadowEffect, QPushButton


class AccentButton(QPushButton):
    def __init__(self, text, color, *, resting=0.0):
        super().__init__(text)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.color = QColor(color)
        self.glow = QGraphicsDropShadowEffect(self)
        self.glow.setOffset(0, 1)
        self.setGraphicsEffect(self.glow)
        self.animation = QVariantAnimation(self)
        self.animation.setDuration(175)
        self.animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.animation.valueChanged.connect(self.paint_glow)
        self.resting = resting
        self.amount = resting
        self.paint_glow(resting)

    def paint_glow(self, amount):
        # QVariantAnimation can deliver an empty QVariant as None on some
        # PySide6/Qt combinations. Keep the last valid animation value then.
        try:
            amount = float(amount)
        except (TypeError, ValueError):
            amount = self.amount if self.amount is not None else self.resting
        amount = max(0.0, min(1.0, amount))
        self.amount = amount
        color = QColor(self.color)
        color.setAlpha(round(115 * amount))
        self.glow.setColor(color)
        self.glow.setBlurRadius(3 + 14 * amount)

    def animate(self, end):
        self.animation.stop()
        self.animation.setStartValue(self.amount)
        self.animation.setEndValue(end)
        self.animation.start()

    def enterEvent(self, event):
        if self.isEnabled():
            self.animate(1.0)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.animate(self.resting)
        super().leaveEvent(event)
