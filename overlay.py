"""The two transparent topmost windows."""
from PySide6.QtCore import QEvent, QPoint, QRect, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget

FLAGS = (Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint |
         Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowDoesNotAcceptFocus)


class Area(QWidget):
    def __init__(self, geometry, color):
        super().__init__(None, FLAGS | Qt.WindowType.WindowTransparentForInput)
        self.color = QColor(color)
        self.editing = False
        self.drag = None
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setMouseTracking(True)
        self.setMinimumSize(40, 18)
        self.setGeometry(*geometry)

    def set_editing(self, editing):
        geometry = self.geometry()
        self.editing = editing
        self.drag = None
        self.setWindowFlags(FLAGS if editing else FLAGS | Qt.WindowType.WindowTransparentForInput)
        self.setGeometry(geometry)
        self.show()
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        tint = QColor(self.color)
        tint.setAlpha(36 if self.editing else 0)
        painter.fillRect(self.rect(), tint)
        painter.setPen(QPen(self.color, 2))
        painter.drawRect(self.rect().adjusted(1, 1, -1, -1))
        if self.editing:
            for point in (self.rect().topLeft(), self.rect().topRight(),
                          self.rect().bottomLeft(), self.rect().bottomRight()):
                painter.fillRect(QRect(point - QPoint(4, 4), point + QPoint(4, 4)), self.color)

    def sides(self, point):
        x = -1 if point.x() < 8 else 1 if point.x() >= self.width() - 8 else 0
        y = -1 if point.y() < 8 else 1 if point.y() >= self.height() - 8 else 0
        return x, y

    def mousePressEvent(self, event):
        if self.editing and event.button() == Qt.MouseButton.LeftButton:
            self.drag = (event.globalPosition().toPoint(), self.geometry(),
                         self.sides(event.position().toPoint()))

    def mouseMoveEvent(self, event):
        if not self.editing:
            return
        if not self.drag:
            x, y = self.sides(event.position().toPoint())
            cursors = Qt.CursorShape
            cursor = (cursors.SizeFDiagCursor if x == y else cursors.SizeBDiagCursor) if x and y else (
                cursors.SizeHorCursor if x else cursors.SizeVerCursor if y else cursors.SizeAllCursor
            )
            self.setCursor(cursor)
            return
        origin, geometry, (x, y) = self.drag
        delta = event.globalPosition().toPoint() - origin
        bounds = QRect(geometry)
        if not (x or y):
            bounds.translate(delta)
        if x == -1:
            bounds.setLeft(min(geometry.left() + delta.x(), geometry.right() - self.minimumWidth() + 1))
        if x == 1:
            bounds.setRight(max(geometry.right() + delta.x(), geometry.left() + self.minimumWidth() - 1))
        if y == -1:
            bounds.setTop(min(geometry.top() + delta.y(), geometry.bottom() - self.minimumHeight() + 1))
        if y == 1:
            bounds.setBottom(max(geometry.bottom() + delta.y(), geometry.top() + self.minimumHeight() - 1))
        self.setGeometry(bounds)

    def mouseReleaseEvent(self, event):
        self.drag = None
