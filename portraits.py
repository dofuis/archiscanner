"""Lazy MetaMob portraits shared by scan rows and upload previews."""
import json
import re

from PySide6.QtCore import QObject, QUrl, Qt
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest
from PySide6.QtWidgets import QStyledItemDelegate, QStyleOptionViewItem

from metamob import BASE, monster_name_key
from model import DATA_DIR

PORTRAIT_ROLE = int(Qt.ItemDataRole.UserRole) + 1
FILES = re.compile(r"[a-zA-Z0-9_-]+\.(?:png|webp|jpg|jpeg)", re.I)
HOST = "https://www.metamob.fr"


class Portraits(QObject):
    def __init__(self, parent, cache=DATA_DIR / "portraits"):
        super().__init__(parent)
        self.network = QNetworkAccessManager(self)
        self.cache = cache
        self.files = {}
        self.icons = {}
        self.requested = set()
        self.token = ""
        self.revision = 0
        try:
            self.files = json.loads((cache / "index.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass

    def request(self, url, callback, *, authenticated=False):
        request = QNetworkRequest(QUrl(url))
        request.setTransferTimeout(12000)
        request.setAttribute(QNetworkRequest.Attribute.RedirectPolicyAttribute,
                             QNetworkRequest.RedirectPolicy.SameOriginRedirectPolicy)
        if authenticated:
            request.setRawHeader(b"Authorization", b"Bearer " + self.token.encode("ascii"))
        reply = self.network.get(request)

        def finish():
            try:
                if reply.error() == QNetworkReply.NetworkError.NoError:
                    callback(bytes(reply.readAll()))
                else:
                    callback(None)
            finally:
                reply.deleteLater()

        reply.finished.connect(finish)

    def load(self, token):
        if token == self.token:
            return
        self.token = token
        self.revision += 1
        self.load_page("type=3", 0, self.revision)
        self.load_page("type=2", 0, self.revision)

    def load_page(self, query, offset, revision):
        def finish(payload):
            if payload is None or revision != self.revision:
                return
            try:
                packet = json.loads(payload)
                records = packet["data"]
                for row in records:
                    image = row.get("image") or ""
                    if FILES.fullmatch(image):
                        self.files[monster_name_key(row["name"]["fr"])] = image
                self.cache.mkdir(parents=True, exist_ok=True)
                (self.cache / "index.json").write_text(json.dumps(self.files), encoding="utf-8")
                for view in self.parent().findChildren(PortraitDelegate):
                    view.parent().viewport().update()
                next_offset = offset + len(records)
                if records and next_offset < packet.get("pagination", {}).get("total", next_offset):
                    self.load_page(query, next_offset, revision)
            except (OSError, ValueError, KeyError, TypeError):
                return

        url = f"{BASE}/monsters?game_version=1&{query}&limit=200&offset={offset}"
        self.request(url, finish, authenticated=True)

    def icon(self, name):
        filename = self.files.get(monster_name_key(name), "")
        if not isinstance(filename, str) or not FILES.fullmatch(filename):
            return QIcon()
        if filename in self.icons:
            return self.icons[filename]
        local = self.cache / filename
        if local.is_file():
            return self.save_icon(filename, QPixmap(str(local)))
        if filename not in self.requested:
            self.requested.add(filename)

            def finish(payload):
                pixmap = QPixmap()
                if payload is None or not pixmap.loadFromData(payload):
                    return
                self.save_icon(filename, pixmap)
                try:
                    self.cache.mkdir(parents=True, exist_ok=True)
                    local.write_bytes(payload)
                except OSError:
                    pass
                for view in self.parent().findChildren(PortraitDelegate):
                    view.parent().viewport().update()

            self.request(f"{HOST}/img/monsters/{filename}", finish)
        return QIcon()

    def save_icon(self, filename, pixmap):
        icon = QIcon(pixmap.scaled(40, 40, Qt.AspectRatioMode.KeepAspectRatio,
                                   Qt.TransformationMode.SmoothTransformation))
        self.icons[filename] = icon
        return icon


class PortraitDelegate(QStyledItemDelegate):
    def __init__(self, view, portraits):
        super().__init__(view)
        self.portraits = portraits
        self.placeholder = QPixmap(30, 30)
        self.placeholder.fill(Qt.GlobalColor.transparent)

    def initStyleOption(self, option, index):
        super().initStyleOption(option, index)
        name = index.data(PORTRAIT_ROLE)
        if name:
            icon = self.portraits.icon(name)
            option.features |= QStyleOptionViewItem.ViewItemFeature.HasDecoration
            option.icon = icon if not icon.isNull() else QIcon(self.placeholder)
            option.decorationSize = self.parent().iconSize()
