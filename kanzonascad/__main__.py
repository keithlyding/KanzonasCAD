"""Start KanzonasCAD:  python -m kanzonascad [project.kzcad | drawing.dxf ...]
Self-test:  python -m kanzonascad --selftest selftest.log  (exit code 0 when every check passed)"""

import argparse
import os
import sys


def main(argv=None):
    ap = argparse.ArgumentParser(prog="kanzonascad")
    ap.add_argument("files", nargs="*")
    ap.add_argument("--selftest", metavar="LOG", help="run the self-test, write LOG, exit")
    args = ap.parse_args(argv)

    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication(sys.argv[:1])
    app.setApplicationName("KanzonasCAD")
    app.setOrganizationName("KanzonasCAD")
    from .theme import app_icon
    app.setWindowIcon(app_icon())

    if args.selftest:
        from .selftest import run
        return run(args.selftest)

    # (a crash or an error leaves a log in the data folder; the last run's, if it crashed,
    # is pointed to once the window is up)
    from . import crashlog, paths, __version__
    crashlog.install(paths.data_dir(), __version__)
    app.aboutToQuit.connect(crashlog.finish)
    from .main_window import MainWindow
    from . import filelock
    # (the lock notes of projects still open when it ends without closing them: taken away)
    app.aboutToQuit.connect(filelock.release_all)
    from . import gcpolicy
    # (what was set aside given back: collected before Qt is torn down, not during it)
    app.aboutToQuit.connect(gcpolicy.uninstall)
    win = MainWindow()
    # (the other copies running: an update closes them all; see instances.py)
    try:
        from .instances import Instances
        MainWindow.instances = Instances()
    except OSError as e:
        win.statusBar().showMessage("An update can't close other KanzonasCAD windows: %s" % e,
                                    10000)
    if MainWindow.instances is not None:
        MainWindow.instances.asked.connect(win.answer_close_for_update)
        app.aboutToQuit.connect(MainWindow.instances.stop)
    opened = False
    if win.reopen_on() and (MainWindow.instances is None or
                            not MainWindow.instances.running_others()):
        # (Options: the files open when it last closed; not when another copy has them)
        opened = win.reopen_last() > 0
    for f in args.files:
        if os.path.exists(f) and win.open_path(f) is not None:
            opened = True
    win.show()
    last_crash = crashlog.last_crash(paths.data_dir(), MainWindow.instances is not None and
                                     MainWindow.instances.running_others())
    if last_crash:
        crashlog.say_last(win, last_crash)
    if win.offer_recovery():
        opened = True
    if not opened:
        win.new_project()
    from PySide6.QtCore import QTimer
    QTimer.singleShot(5000, win.start_update_check)     # (once the window is up)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
