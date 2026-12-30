"""Ensaio do lançador Tk com display virtual. Usa apenas exemplos sintéticos."""

import tempfile
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from unittest.mock import patch

from confere.launcher import Selection, _dialog, example


def widgets(parent):
    for widget in parent.winfo_children():
        yield widget
        yield from widgets(widget)


def check():
    root = tk.Tk()
    errors = []
    inputs = example("estoque")

    def select():
        try:
            controls = list(widgets(root))
            menu = next(w for w in controls if isinstance(w, ttk.Combobox))
            menu.current(1)
            pick = next(
                w for w in controls if isinstance(w, ttk.Button) and "Selecionar" in str(w["text"])
            )
            pick.invoke()  # Cancelar A mantém a janela.
            pick.invoke()  # Cancelar B também.
            pick.invoke()
        except Exception as exc:
            errors.append(exc)
        finally:
            root.quit()

    try:
        with (
            tempfile.TemporaryDirectory() as temp,
            patch.object(
                filedialog,
                "askopenfilename",
                side_effect=["", str(inputs[1]), "", str(inputs[1]), str(inputs[2])],
            ),
            patch.object(messagebox, "askokcancel", return_value=True) as confirm,
        ):
            root.after(20, select)
            chosen = _dialog(root, Path(temp) / "runs")
            assert not errors, errors
            assert chosen == Selection(inputs)
            confirm.assert_called_once()
            assert not list(Path(temp).iterdir())
    finally:
        root.destroy()
    print("Tk OK — cancelamento A e B, seleção e retenção temporária.")


if __name__ == "__main__":
    check()
