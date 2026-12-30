"""Seleção local. Nenhum caminho é recebido pelo navegador."""

import sys
import time
from dataclasses import dataclass
from pathlib import Path

from confere.domain.contracts import Profile
from confere.domain.jsonio import PROFILE_BYTES, read_contract
from confere.workbench import serve_workbench
from confere.workspace import Workspace

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
CASES = {
    "pedidos_notas": ("pedidos.csv", "notas.csv"),
    "estoque": ("contagem.csv", "sistema.csv"),
}


@dataclass(frozen=True)
class Selection:
    inputs: tuple[Path, Path, Path] | None = None
    keep: bool = False
    resume: str | None = None


def example(case: str) -> tuple[Path, Path, Path]:
    folder = EXAMPLES / case
    a, b = CASES[case]
    return folder / "profile.json", folder / a, folder / b


def choose_pair(path: Path, ask) -> tuple[Path, Path, Path] | None:
    profile = read_contract(Profile, path, max_bytes=PROFILE_BYTES)
    paths = []
    for label, layout in (("A", profile.left), ("B", profile.right)):
        fmt = layout.format.value
        chosen = ask(
            title=f"Fonte {label} · {profile.name}",
            filetypes=[(fmt.upper(), f"*.{fmt}"), ("Todos os arquivos", "*")],
        )
        if not chosen:
            return None
        if Path(chosen).suffix.lower() != "." + fmt:
            raise ValueError("Formato diferente do perfil")
        paths.append(Path(chosen))
    return path, paths[0], paths[1]


def _dialog(root, workspace: Path) -> Selection | None:
    from tkinter import BooleanVar, StringVar, filedialog, messagebox, ttk

    root.title("Confere · Sessão local")
    root.resizable(True, False)
    root.columnconfigure(0, weight=1)
    panel = ttk.Frame(root, padding=22)
    panel.grid(sticky="ew")
    panel.columnconfigure(0, weight=1)
    result = None
    keep = BooleanVar(root, False)
    info = StringVar(root, "Escolha um perfil antes de abrir suas duas fontes.")
    catalog = {}
    for key in CASES:
        path = example(key)[0]
        model = read_contract(Profile, path, max_bytes=PROFILE_BYTES)
        catalog[f"{model.name} · v{model.version}"] = key
    custom = "Outro perfil JSON…"
    menu = ttk.Combobox(panel, width=56, state="readonly", values=[*catalog, custom])
    menu.current(0)

    def finish(selection):
        nonlocal result
        result = selection
        root.quit()

    def pick(demo=False):
        key = catalog.get(menu.get())
        try:
            if key is None:
                name = filedialog.askopenfilename(
                    parent=root, title="Perfil local", filetypes=[("Perfil JSON", "*.json")]
                )
                if not name:
                    return
                path = Path(name)
            else:
                path = example(key)[0]
            if demo and key is None:
                return
            inputs = example(key) if demo else choose_pair(path, filedialog.askopenfilename)
            if inputs is None:
                return
            profile, left, right = inputs
            model = read_contract(Profile, profile, max_bytes=PROFILE_BYTES)
        except (OSError, ValueError, RecursionError):
            info.set("Verifique o perfil JSON e os formatos das fontes A e B.")
            return
        retention = (
            "Guardar por 24 h, com limpeza na próxima abertura."
            if keep.get()
            else ("Descartar ao encerrar normalmente com Ctrl+C.")
        )
        if messagebox.askokcancel(
            "Conferir seleção",
            f"{model.name} · v{model.version}\n\nA · {left.name}\nB · {right.name}\n\n"
            f"{retention}\nAbra o link exibido no terminal para validar os arquivos.",
            parent=root,
        ):
            finish(Selection(inputs, keep.get()))

    ttk.Label(panel, text="Nova conferência", font="TkHeadingFont").grid(sticky="w")
    menu.grid(sticky="ew", pady=10)
    ttk.Checkbutton(
        panel, variable=keep, text="Guardar resultado e decisões neste computador"
    ).grid(sticky="w")
    ttk.Label(
        panel,
        text="Sem esta opção, Ctrl+C descarta a sessão. Históricos salvos são\n"
        "limpos na primeira abertura após 24 h da criação.",
    ).grid(sticky="w", pady=6)
    actions = ttk.Frame(panel)
    actions.grid(sticky="w", pady=6)
    ttk.Button(actions, text="Selecionar A e B…", command=pick).pack(side="left")
    demo_button = ttk.Button(actions, text="Usar arquivos de exemplo", command=lambda: pick(True))
    demo_button.pack(side="left", padx=8)
    menu.bind(
        "<<ComboboxSelected>>",
        lambda _: demo_button.configure(state="disabled" if menu.get() == custom else "normal"),
    )
    ttk.Label(panel, textvariable=info, wraplength=450).grid(sticky="w", pady=6)
    ttk.Separator(panel).grid(sticky="ew", pady=10)
    ttk.Label(panel, text="Histórico local", font="TkHeadingFont").grid(sticky="w")
    listing = ttk.Combobox(panel, state="readonly", width=62)
    listing.grid(sticky="ew", pady=8)
    runs = []

    def refresh():
        runs.clear()
        if workspace.exists():
            with Workspace(workspace) as store:
                store.purge_expired()
                runs.extend(sorted(store.list(), key=lambda x: -x["created_unix"]))
        labels = []
        for item in runs:
            status = "Salva" if item["retained"] else "Incompleta"
            labels.append(
                f"{item['run_id'][:8]} · {status} · {item['created_local']} · limpar após "
                f"{item['cleanup_local']}"
            )
        listing.configure(values=labels)
        listing.set(labels[0] if labels else "Nenhuma execução")
        for button in (resume, remove):
            button.configure(state="normal" if labels else "disabled")

    def manage(delete=False):
        if listing.current() < 0:
            return
        item = runs[listing.current()]
        run_id = item["run_id"]
        if delete:
            if messagebox.askyesno(
                "Excluir histórico",
                f"Excluir o resultado e as decisões da execução {run_id}?",
                default="no",
                parent=root,
            ):
                try:
                    with Workspace(workspace) as store:
                        store.remove(run_id)
                    refresh()
                except (ValueError, OSError):
                    info.set("Não foi possível excluir. Reabra o histórico e verifique a sessão.")
        elif item["retained"] and item["cleanup_unix"] > time.time():
            finish(Selection(resume=run_id))
        else:
            info.set("Uma execução incompleta ou expirada não pode ser reaberta.")

    footer = ttk.Frame(panel)
    footer.grid(sticky="ew")
    resume = ttk.Button(footer, text="Reabrir", command=manage)
    resume.pack(side="left")
    remove = ttk.Button(footer, text="Excluir…", command=lambda: manage(True))
    remove.pack(side="left", padx=8)
    ttk.Button(footer, text="Sair", command=root.quit).pack(side="right")
    refresh()
    root.protocol("WM_DELETE_WINDOW", root.quit)
    root.bind("<Escape>", lambda _: root.quit())
    menu.focus_set()
    root.mainloop()
    return result


def launch(workspace: Path, port: int, demo: str | None) -> int:
    if demo:
        selection = Selection(example(demo))
    else:
        try:
            import tkinter
        except ImportError:
            selection = None
        else:
            try:
                root = tkinter.Tk()
            except tkinter.TclError:
                selection = None
            else:
                try:
                    selection = _dialog(root, workspace)
                finally:
                    root.destroy()
                if selection is None:
                    return 0
        if selection is None:
            print(
                "Interface gráfica indisponível. Use python -m confere iniciar --demo pedidos_notas"
                " ou python -m confere workbench --help.",
                file=sys.stderr,
            )
            return 1
    serve_workbench(workspace, selection.inputs, selection.resume, selection.keep, port)
    return 0
