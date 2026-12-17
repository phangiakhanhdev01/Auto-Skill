import tkinter as tk


def destroy_tk_root(root):
    """Cancel Tcl timers before destroying the Python callbacks they reference."""
    try:
        callbacks = root.tk.call("after", "info")
        for callback in root.tk.splitlist(callbacks):
            root.after_cancel(callback)
        root.destroy()
    except tk.TclError:
        # A test may already have closed the application.
        pass
