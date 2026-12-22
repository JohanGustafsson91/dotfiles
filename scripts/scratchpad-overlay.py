#!/usr/bin/python3
import cairo
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Wnck", "3.0")
from gi.repository import Gtk, Wnck

screen = Wnck.Screen.get_default()
overlay = Gtk.Window(type=Gtk.WindowType.POPUP)
overlay.set_accept_focus(False)
overlay.set_visual(overlay.get_screen().get_rgba_visual())
overlay.set_app_paintable(True)
overlay.realize()
cutout = (0, 0, 0, 0)


def draw(window, cr):
    cr.set_source_rgba(0, 0, 0, 0.60)
    cr.set_operator(cairo.OPERATOR_SOURCE)
    cr.paint()
    cr.set_operator(cairo.OPERATOR_CLEAR)
    cr.rectangle(*cutout)
    cr.fill()


def position(window):
    global cutout
    if not overlay.get_screen().is_composited():
        overlay.hide()
        return

    x, y, width, height = window.get_geometry()
    display = overlay.get_display()
    monitor = display.get_monitor_at_point(x + width // 2, y + height // 2)
    rect = monitor.get_geometry()
    # Leave the 2 px i3 focus border visible around the client.
    cutout = (x - rect.x - 2, y - rect.y - 2, width + 4, height + 4)
    overlay.move(rect.x, rect.y)
    overlay.resize(rect.width, rect.height)
    overlay.queue_draw()
    overlay.show()
    overlay.input_shape_combine_region(cairo.Region())


def focus_changed(screen, previous):
    if previous and previous.get_class_instance_name() == "johan-codex":
        previous.disconnect_by_func(position)
    window = screen.get_active_window()
    if window and window.get_class_instance_name() == "johan-codex":
        window.connect("geometry-changed", position)
        position(window)
    else:
        overlay.hide()


def compositor_changed(*_):
    window = screen.get_active_window()
    if window and window.get_class_instance_name() == "johan-codex":
        position(window)


overlay.connect("draw", draw)
screen.connect("active-window-changed", focus_changed)
overlay.get_screen().connect("composited-changed", compositor_changed)
screen.force_update()
Gtk.main()
