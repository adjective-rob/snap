"""Stand-in for org.freedesktop.portal.Screenshot, so the portal path can be
tested without GNOME. Usage: portal_stub.py ok|deny|foreign SCREENSHOT_PATH"""
import shutil
import sys

import dbus
import dbus.mainloop.glib
import dbus.service
from gi.repository import GLib

MODE, SHOT = sys.argv[1], sys.argv[2]
REQUEST = "org.freedesktop.portal.Request"


class Portal(dbus.service.Object):
    @dbus.service.method("org.freedesktop.portal.Screenshot", in_signature="sa{sv}",
                         out_signature="o", sender_keyword="sender")
    def Screenshot(self, parent, options, sender=None):
        owner = sender.lstrip(":").replace(".", "_")
        path = f"/org/freedesktop/portal/desktop/request/{owner}/{options['handle_token']}"
        GLib.timeout_add(50, self.respond, path)
        return dbus.ObjectPath(path)

    def respond(self, path):
        code, results = 0, {}
        if MODE == "deny":
            code = 1
        elif MODE == "foreign":
            results["uri"] = "https://example.com/shot.png"
        else:
            shutil.copy(SHOT, SHOT + ".portal.png")
            results["uri"] = "file://" + SHOT + ".portal.png"
        msg = dbus.lowlevel.SignalMessage(path, REQUEST, "Response")
        msg.append(dbus.UInt32(code), dbus.Dictionary(results, signature="sv"), signature="ua{sv}")
        self.connection.send_message(msg)
        return False


dbus.mainloop.glib.DBusGMainLoop(set_as_default=True)
import dbus.lowlevel  # noqa: E402

bus = dbus.SessionBus()
name = dbus.service.BusName("org.freedesktop.portal.Desktop", bus)
Portal(bus, "/org/freedesktop/portal/desktop")
print("ready", flush=True)
GLib.MainLoop().run()
