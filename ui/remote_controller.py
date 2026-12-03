"""Owns the phone-remote server: starts and stops it with the setting and keeps the pairing token."""

from __future__ import annotations

import logging

from PySide6.QtCore import QObject, Signal

from app.config import Settings
from app.manager import DownloadManager
from app.remote_server import DEFAULT_PORT, GuiBridge, RemoteServer, lan_addresses, new_token

log = logging.getLogger("quanttum.remote")


class RemoteController(QObject):
    changed = Signal()

    def __init__(self, manager: DownloadManager, settings: Settings, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.settings = settings
        self.bridge = GuiBridge(self)
        self.server = RemoteServer(manager, settings, self.bridge)
        self.error = ""

    # -- state ---------------------------------------------------------------------------------
    @property
    def enabled(self) -> bool:
        return bool(self.settings.get("remote_enabled"))

    @property
    def running(self) -> bool:
        return self.server.running

    @property
    def port(self) -> int:
        return int(self.settings.get("remote_port") or DEFAULT_PORT)

    def links(self) -> list[str]:
        """Pairing links (one per network address of this computer); empty while the remote is off."""
        if not self.running:
            return []
        return [f"http://{ip}:{self.server.port}/?t={self.server.token}" for ip in lan_addresses()]

    # -- control -------------------------------------------------------------------------------
    def apply(self) -> None:
        """Make the server match the settings."""
        self.error = ""
        if not self.enabled:
            self.server.stop()
        else:
            token = str(self.settings.get("remote_token"))
            if not token:
                token = new_token()
                self.settings.set("remote_token", token)
            try:
                self.server.start(self.port, token)
            except OSError as exc:
                log.warning("Phone remote could not start: %s", exc)
                self.error = (f"Port {self.port} is already in use by another program. "
                              "Choose a different port below.")
        self.changed.emit()

    def set_enabled(self, on: bool) -> None:
        self.settings.set("remote_enabled", on)
        self.apply()

    def set_port(self, port: int) -> None:
        self.settings.set("remote_port", int(port))
        if self.enabled:
            self.apply()
        else:
            self.changed.emit()

    def reset_token(self) -> None:
        """New pairing code: every phone paired with the old one is disconnected."""
        self.settings.set("remote_token", new_token())
        if self.enabled:
            self.apply()
        else:
            self.changed.emit()

    def shutdown(self) -> None:
        self.server.stop()
